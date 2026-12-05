#!/usr/bin/env python3
"""Convert the TITUS Buddhist Sanskrit HTML texts into readable Markdown.

The aim is a text a person can read as it stands: headings, paragraphs and verses, with the
layout rules in readable.py. TITUS's page, line and reference labels and its encoding marks are
left out; section and verse numbers are kept. The edition's footnotes and other editorial notes
become Markdown footnotes.

Set TITUS_BASE to read the pages from somewhere else (for example a local mirror); the
source_url written into the files always names TITUS.
"""

from __future__ import annotations

from difflib import SequenceMatcher
from html.parser import HTMLParser
from pathlib import Path
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request

import readable

SOURCE_URL = "https://titus.uni-frankfurt.de/texte/etcs/ind/aind/bskt"
BASE_URL = os.environ.get("TITUS_BASE", SOURCE_URL).rstrip("/")

# (TITUS id, page prefix, title)
TEXTS = [
    ("bcar", "bcar", "Buddhacarita"),
    ("lankavat", "lanka", "Laṅkāvatārasūtra"),
    ("cps", "cps", "Catuṣpariṣatsūtra"),
    ("divyavad", "divya", "Divyāvadāna"),
    ("sardulak", "sardu", "Śārdūlakarṇāvadāna"),
    ("udanav", "udana", "Udānavarga"),
    ("ajitasen", "ajita", "Ajitasenavyākaraṇam"),
    ("bhaisajy", "bhais", "Bhaiṣajyaguruvaiḍūryaprabharājasūtra"),
    ("ekadasa", "ekada", "Ekādaśamukham"),
    ("hayagriv", "hayag", "Hayagrīvavidyā"),
    ("mahadevi", "mahad", "Āryaśrīmahādevīvyākaraṇam"),
    ("sannipat", "sanni", "Mahāsannipātaratnaketusūtram"),
    ("sarvatat", "sarva", "Sarvatathāgatādhiṣṭhānasattvāvalokabuddhakṣetrasandarśanavyūham"),
]

# sardu001 and sardu002 each hold a whole part of the Śārdūlakarṇāvadāna. The later pages
# (sardu003 onwards) are an older paragraph-by-paragraph copy of the same two parts.
PAGE_LIMIT = {"sardulak": 2}

# Texts whose footnote numbers start again with every chapter. TITUS labels the chapters of
# these notes "Page of ed.".
NOTES_BY_CHAPTER = {"lankavat"}

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "texts" / "romanized"

COPYRIGHT = (
    "TITUS Project, Johann Wolfgang Goethe-Universität Frankfurt am Main. "
    "Digitized text provided for scholarly research."
)

TEXT_ID = re.compile(r"iosb([mpc])(lq|l|s)([ab])?(\d+)$")
LABEL_ID = re.compile(r"h[2-6]$")
ANCHOR = re.compile("\x01(\\d+)\x01")


# Characters that TITUS's pages give wrongly (all in the apparatus of the Laṅkāvatārasūtra): a null
# for ṝ ("srotṝṇāṃ", "nṝṇāṃ"), a control character for the apostrophe, and "Â" for the degree sign
# that marks an abbreviated word.
BAD_CHARACTERS = str.maketrans({"\x00": "ṝ", "\x06": "'", "Â": "°"})

# Slips in TITUS's pages that are corrected here: file -> (as TITUS has it, corrected, times).
SOURCE_FIXES = {
    "cps": [("ḥrtya", "hṛtya", 4)],
    "divyavad": [
        ("## 8\\. Supiryāvadāna", "## 8\\. Supriyāvadāna", 1),
        ("Meṇḍhakagṛhaptivibhūti", "Meṇḍhakagṛhapativibhūti", 1),
        ("## 25\\. Sa gharakṣitāvadānam", "## 25\\. Saṅgharakṣitāvadānam", 1),
        # the same passage in TITUS's own Śārdūlakarṇāvadāna reads "bahv-ṛcānām ete"
        ("ba ṛ??? cānāmete", "bahvṛcānāmete", 1),
    ],
    "sardulak": [("kalpitaṃ yath | \ufffd |", "kalpitaṃ yathā |", 1)],
    "udanav": [
        ("śīlam1athāpi", "śīlam athāpi", 1),
        ("etaṃ1 ", "etaṃ ", 1),
        ("## 6\\. śīlavarga", "## 6\\. Śīlavarga", 1),
        ("## 10\\. śraddhavarga", "## 10\\. Śraddhavarga", 1),
        ("## 11\\. śramaṇavarga", "## 11\\. Śramaṇavarga", 1),
        ("## 22\\. Srutavarga", "## 22\\. Śrutavarga", 1),
    ],
}


def without_paragraph_marks(content: str) -> str:
    """TITUS marks the place where a numbered paragraph of the Śārdūlakarṇāvadāna begins with "(27)".
    The mark is left out where the paragraph has its heading, which carries the number."""
    numbers = set(re.findall(r"(?m)^### (\d+)$", content))

    def clean(line: str) -> str:
        if line.startswith("[^"):
            return line
        line = re.sub(r"^\((\d+)\) ", lambda m: "" if m[1] in numbers else m[0], line)
        return re.sub(r" \((\d+)\)(?= |$)", lambda m: "" if m[1] in numbers else m[0], line)

    return "\n".join(clean(line) for line in content.split("\n"))


def corrected(name: str, content: str) -> str:
    for old, new, times in SOURCE_FIXES.get(name, ()):
        if content.count(old) != times:
            print(f"WARNING: {name}: {old!r} found {content.count(old)} times, not {times}", file=sys.stderr)
        content = content.replace(old, new)
    if name == "sardulak":
        content = without_paragraph_marks(content)
    left = sorted(set(re.findall("[\x00-\x08\x0b-\x1f\ufffd]", content)))
    if left:
        print(f"WARNING: {name}: unreadable characters remain: {left!r}", file=sys.stderr)
    return content


def fetch(url: str) -> str | None:
    req = urllib.request.Request(url, headers={"User-Agent": "text-converter/1.0"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                page = resp.read().decode("utf-8", errors="replace")
                if "\ufffd" in page:
                    print(f"WARNING: {url}: {page.count(chr(0xfffd))} bytes that are not UTF-8", file=sys.stderr)
                return page
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if attempt == 3:
                raise
        except OSError:  # no answer, or the connection dropped
            if attempt == 3:
                raise
        time.sleep(2 * (attempt + 1))
    return None


# ---------------------------------------------------------------------------------------------
# Reading a page


class PageParser(HTMLParser):
    """Splits a page into the lines TITUS prints, each a list of (span id, superscript, text)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.spans: list[str] = []
        self.skip = 0
        self.sup = 0
        self.lines: list[list[list]] = [[]]

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "title"):
            self.skip += 1
        elif tag == "br":
            self.lines.append([])
        elif tag == "span":
            self.spans.append(dict(attrs).get("id", "") or "")
        elif tag == "sup":
            self.sup += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "title"):
            self.skip = max(0, self.skip - 1)
        elif tag == "span" and self.spans:
            self.spans.pop()
        elif tag == "sup":
            self.sup = max(0, self.sup - 1)

    def handle_data(self, data):
        if self.skip:
            return
        text = re.sub(r"\s+", " ", data)
        line = self.lines[-1]
        if not text.strip():
            if line:
                line[-1][2] += text
            return
        sid = next((s for s in reversed(self.spans) if s), "").lower()
        sup = self.sup > 0
        if line and line[-1][0] == sid and line[-1][1] == sup:
            line[-1][2] += text
        else:
            line.append([sid, sup, text])


def read_pages(titus_id: str, prefix: str):
    index = 1
    while index <= PAGE_LIMIT.get(titus_id, 10**6):
        html = fetch(f"{BASE_URL}/{titus_id}/{prefix}{index:03d}.htm")
        if html is None:
            return
        parser = PageParser()
        parser.feed(html)
        parser.close()
        yield parser.lines
        index += 1


# ---------------------------------------------------------------------------------------------
# Characters


def letters(text: str) -> str:
    """TITUS's character conventions, rewritten in ordinary IAST."""
    text = text.translate(BAD_CHARACTERS)
    text = text.replace(" ", " ").replace("ʰ", "h")
    text = unicodedata.normalize("NFD", text)
    for ring, plain in (
        ("r̥̄", "ṝ"),
        ("R̥̄", "Ṝ"),
        ("r̥", "ṛ"),
        ("R̥", "Ṛ"),
        ("l̥", "ḷ"),
        ("L̥", "Ḷ"),
    ):
        text = text.replace(ring, plain)
    return unicodedata.normalize("NFC", text)


def sanskrit(titus_id: str, text: str) -> str:
    text = letters(text).replace("՚", "'").replace("ʽ", "'")
    if titus_id == "cps":
        text = re.sub(r"\(\d+\.[a-z\d]+\)", "", text)  # page and line of the edition
        text = re.sub(r"(?<=[^\W\d_])\d+|(?<=\))\d+", "", text)  # note numbers
    if titus_id == "divyavad":
        text = re.sub(r"<\d+>", "", text)  # numbers marking places in the source file
    # "+" and "^" mark where TITUS separates words or resolves a vowel; they are not text.
    text = re.sub(r"\+(?=[^\W\d_]|')", "", text)
    text = re.sub(r"(?<=[^\W\d_])\+(?=\s)", "", text)
    text = re.sub(r"(?<=[^\W\d_])\^(?=[^\W\d_])", "", text)
    text = text.replace("_", " ")
    return dandas(text.replace("//", "||").replace("/", "|"))


def dandas(text: str) -> str:
    text = text.replace("\\\\", "||").replace("\\", "|")
    text = re.sub(r"\s*(\|\||\|)\s*", r" \1 ", text)
    text = re.sub(r"\|\| \|\|", "|| ||", text)
    text = re.sub(r"([(\[]) (?=\|)", r"\1", text)
    text = re.sub(r"(?<=\|) (?=[)\]])", "", text)
    return text


def tidy(text: str) -> str:
    return re.sub(r" {2,}", " ", text).strip()


def bare(text: str) -> str:
    return tidy(ANCHOR.sub("", text))


# ---------------------------------------------------------------------------------------------
# Building the document


def ends_sentence(text: str) -> bool:
    return bool(re.search(r"([|.:;?!)\]]|\d)$", bare(text)))


def ends_stanza(text: str) -> bool:
    return bool(re.search(r"\|\|( \(?\d+(\.\d+)?( \|{1,2})?\)?)?$", bare(text)))


def numbered(line: str, number: str) -> str:
    """The last line of a verse, with the verse's number added if the text does not print one."""
    if re.search(r"\d[A-Za-z]?[\s|)\]]*$", bare(line)):
        return line
    if bare(line).endswith("||"):
        return f"{line} {number} ||"
    return re.sub(r"( \|)?((?:\s|\x01\d+\x01)*)$", rf" || {number} ||\2", line, count=1)


def attach(text: str) -> str:
    """Set each footnote mark against the word before it."""
    marks = r"((?:\x01\d+\x01)+)"
    text = re.sub(rf"(?<=\S)\s+{marks}(?=\S)", r"\1 ", text)
    return re.sub(rf"(?<=\S)\s+{marks}", r"\1", text)


class Document:
    def __init__(self) -> None:
        self.blocks: list[str] = []
        self.kind = ""
        self.lines: list[str] = []
        self.variants: list[str] = []
        self.anchors: list[dict] = []  # footnote marks, by the sentinel standing for them in the text
        self.notes: dict[str, list[str]] = {}  # editorial notes entered in the text: label -> rows
        self.pending: list[str] = []  # such notes waiting for the next verse or paragraph
        self.carried = ""  # footnote marks met before the text they belong to
        self.number = ""  # the number of the verse being collected, if TITUS gives it only as a label

    def anchor(self, chapter: str, number: str) -> str:
        self.anchors.append({"chapter": chapter, "number": number, "label": ""})
        return f"\x01{len(self.anchors) - 1}\x01"

    def note(self, text: str) -> None:
        """An editorial note, to be footnoted at the next verse or paragraph."""
        if text and text not in self.pending:
            self.pending.append(text)

    def take_pending(self) -> str:
        marks = ""
        for text in self.pending:
            label = f"e{len(self.notes) + 1}"
            self.notes[label] = [text]
            self.anchors.append({"chapter": "", "number": "", "label": label})
            marks += f"\x01{len(self.anchors) - 1}\x01"
        self.pending = []
        return marks

    def flush(self) -> None:
        if self.kind == "prose" and self.lines:
            text = attach(readable.join_wrapped(self.lines))
            parts = [p for p in readable.paragraphs(text) if bare(p)]
            if parts:
                parts[-1] += self.take_pending()
            self.blocks += [readable.escape(tidy(p)) for p in parts]
        elif self.kind == "verse":
            if self.number and self.lines:
                self.lines[-1] = numbered(self.lines[-1], self.number)
            self.number = ""
            for group, label in ((self.lines, ""), (self.variants, "*Variant:*")):
                rows = [readable.escape(tidy(attach(line))) for line in group if bare(line)]
                if rows:
                    if label:
                        rows.insert(0, label)
                    else:
                        rows[-1] += self.take_pending()
                    self.blocks.append(readable.verse(rows))
        self.kind, self.lines, self.variants = "", [], []

    def add(self, kind: str, text: str, variant: bool = False) -> None:
        if not bare(text):
            # A footnote mark on its own belongs to what came before it, or to what comes next.
            if self.lines or self.variants:
                (self.lines or self.variants)[-1] += text.strip()
            else:
                self.carried += text.strip()
            return
        if self.kind != kind:
            self.flush()
            self.kind = kind
        (self.variants if variant else self.lines).append(tidy(text) + self.carried)
        self.carried = ""

    def block(self, markdown: str) -> None:
        self.flush()
        self.blocks.append(markdown)

    def heading(self, text: str, level: int = 2) -> None:
        self.block("#" * level + " " + readable.escape(tidy(attach(text))))

    def section_title(self, text: str) -> None:
        """A section title. One that opens a numbered paragraph shares its heading."""
        last = self.blocks[-1] if self.blocks and not self.lines else ""
        if re.fullmatch(r"### \d+", last):
            self.blocks[-1] += f". {readable.escape(tidy(attach(text)))}"
        else:
            self.heading(text, 3)

    def line_of_its_own(self, text: str) -> None:
        self.flush()
        if bare(text):
            self.blocks.append(readable.escape(tidy(attach(text))) + self.take_pending())

    def finished(self, definitions: dict[str, list[str]]) -> list[str]:
        """The blocks with their footnote marks written in, followed by the footnotes."""
        used: dict[str, None] = {}

        def mark(match: re.Match) -> str:
            anchor = self.anchors[int(match.group(1))]
            label = anchor["label"]
            if label not in definitions:
                return ""
            used[label] = None
            return f"[^{label}]"

        blocks = []
        for block in self.blocks:
            block = ANCHOR.sub(mark, block)
            # A mark followed by "(" or ":" must not read as a link or a definition.
            blocks.append(re.sub(r"(\[\^[^\]]+\])([(:])", r"\1\\\2", block))
        blocks += [footnote(label, definitions[label]) for label in used]
        unplaced = [label for label in definitions if label not in used]
        if unplaced:
            blocks.append("## Notes without a place in the text")
            blocks.append(
                "\n".join(f"- **{label}** " + "  \n  ".join(map(readable.escape, definitions[label])) for label in unplaced)
            )
        return blocks


def footnote(label: str, rows: list[str]) -> str:
    return f"[^{label}]: " + "  \n    ".join(readable.escape(row) for row in rows)


def label_of(segments: list) -> list[tuple[str, str, str]]:
    found = []
    for sid, _, text in segments:
        if LABEL_ID.match(sid):
            name, _, value = text.partition(":")
            found.append((sid, name.strip(), value.strip()))
    return found


def body_of(doc: Document, titus_id: str, segments: list, chapter: str) -> list[tuple[str, str, str]]:
    """The text on one line as (kind, layer, text) groups, footnote marks included."""
    groups: list[list] = []
    marked = False
    leading = ""  # marks standing before the first word of the line
    for sid, sup, text in segments:
        if sid == "fn":
            marked = True
            if groups and text != text.rstrip():
                groups[-1][2] += " "
            continue
        match = TEXT_ID.match(sid)
        if sup:
            number = re.search(r"\d+", text)
            rest = re.sub(r"[\d^*]", "", text)
            if marked and number:
                rest = doc.anchor(chapter, number.group()) + rest
                marked = False
            if groups:
                groups[-1][2] += rest
            else:
                leading += rest
            continue
        if not match:
            continue
        kind = {"m": "verse", "p": "prose", "c": "title"}[match.group(1)]
        layer = (match.group(2) + (match.group(3) or ""), match.group(4))
        if groups and groups[-1][0] == kind and groups[-1][1] == layer:
            groups[-1][2] += text
        else:
            groups.append([kind, layer, text])
    if leading:
        if groups:
            groups[0][2] = leading + groups[0][2]
        else:
            groups.append(["", ("", ""), leading])
    return [(kind, layer, sanskrit(titus_id, text)) for kind, layer, text in groups]


class Notes:
    """The printed footnotes, from the pages TITUS labels "Notes"."""

    def __init__(self, titus_id: str) -> None:
        self.titus_id = titus_id
        self.page = ""
        self.number = ""
        self.rows: list[str] = [""]
        self.found: list[tuple[str, str, list[str]]] = []

    def close(self) -> None:
        rows = [tidy(r) for r in self.rows if tidy(r)]
        if rows:
            self.found.append((self.page, self.number, rows))
        self.number, self.rows = "", [""]

    def line(self, segments: list) -> None:
        for sid, name, value in label_of(segments):
            if name.startswith("Page"):
                self.close()
                self.page = value
            elif name.startswith("Line"):
                self.close()
                self.number = value
        for sid, sup, text in segments:
            if sid == "fn":
                if sup:
                    self.close()
                continue
            if sid.startswith("iosb"):
                self.rows[-1] += sanskrit(self.titus_id, text)
            elif sid.startswith("io"):  # English, Tibetan and Pāli in the notes
                self.rows[-1] += dandas(letters(text))
        self.rows.append("")


def convert_general(titus_id: str, pages) -> tuple[Document, Notes]:
    doc = Document()
    notes = Notes(titus_id)
    in_notes = False
    chapter = None
    pending_chapter = None  # Divyāvadāna: the title line follows the chapter number
    stanza = None
    variant = False

    for lines in pages:
        started = False  # blank lines at the head of a part do not break a paragraph
        blank = False
        for segments in lines:
            labels = label_of(segments)
            for sid, name, value in labels:
                if sid == "h2" and value.startswith("Note"):
                    doc.flush()
                    in_notes = True
                elif sid == "h2":
                    in_notes = False
            if in_notes:
                notes.line(segments)
                continue

            if blank and started and any(s[0].startswith(("iosb", "h")) for s in segments):
                if doc.kind == "prose" and doc.lines and ends_sentence(doc.lines[-1]):
                    doc.flush()
                elif doc.kind == "verse" and titus_id != "udanav":
                    doc.flush()
                blank = False
            if not any(s[0] for s in segments):
                blank = True

            for sid, name, value in labels:
                if sid == "h2":
                    if name == "Varga" and titus_id == "cps":
                        chapter = value
                        doc.heading(f"Section {value}")
                    elif name == "Varga":
                        chapter = value
                        doc.flush()
                    elif name == "Chapter" and titus_id == "divyavad":
                        if value != chapter:
                            chapter = pending_chapter = value
                            doc.flush()
                    elif name == "Chapter" and titus_id != "sardulak" and value != chapter:
                        chapter = value
                        doc.heading("Introduction" if value.startswith("Intr") else f"Chapter {value}")
                elif name == "Subchapter":
                    doc.heading(f"Part {value}")
                elif name == "Strophe":
                    doc.flush()
                    if titus_id == "sarvatat":
                        doc.number = value
                elif titus_id == "cps" and name == "Division":
                    doc.heading(f"{chapter}.{value}", 3)
                elif titus_id == "cps" and name == "Verse" and value == "a":
                    doc.flush()
                elif titus_id == "udanav" and name == "Verse":
                    doc.flush()
                    if re.match(r"\d", value):
                        doc.number = value
                elif titus_id == "udanav" and name == "Halfverse":
                    variant = value.endswith("V")
                elif titus_id == "sardulak" and name == "Paragraph":
                    doc.heading(value, 3)
                    stanza = None
                elif titus_id == "sardulak" and name == "Verse":
                    number = re.match(r"(\d+)[a-z]", value)
                    if number and number.group(1) != stanza:
                        doc.flush()
                    if number:
                        doc.number = number.group(1)
                    stanza = number.group(1) if number else None

            for sid, sup, text in segments:
                if sid == "subtitle":
                    title = tidy(letters(text))
                    if titus_id == "hayagriv" and doc.blocks and doc.blocks[-1].startswith("## "):
                        doc.blocks[-1] += f": {title}"
                elif sid.startswith("ioc") and not sup:
                    note = tidy(letters(text))
                    if titus_id == "udanav":
                        # A parallel stands before the verse it belongs to.
                        for ref in re.findall(r"DP_?\s?[\d,]+", note):
                            doc.flush()
                            doc.note(f"Dhammapada {re.sub(r'^DP_?', '', ref).strip()}")
                    elif titus_id in ("cps", "bhaisajy") and re.search(r"[^\W\d_]", note):
                        note = note.strip("<>;() ")
                        doc.block(f"*[{note.rstrip('>;. ')}]*")
                    elif titus_id == "divyavad" and sid == "ioc12" and re.search(r"[^\W\d_]", note):
                        doc.note(note)

            for kind, layer, text in body_of(doc, titus_id, segments, chapter or ""):
                if not bare(text):
                    doc.add(doc.kind or kind, text)
                    continue
                started = True
                if kind == "title":
                    if titus_id == "udanav" and layer[1] == "22":
                        doc.heading(f"{chapter}. {bare(text)}")
                    elif titus_id == "sardulak" and not bare(text).startswith("oṃ "):
                        doc.section_title(text)
                    else:
                        doc.line_of_its_own(text)
                elif titus_id == "divyavad" and layer == ("lb", "16") and pending_chapter:
                    title = re.sub(r"[\s|]+$", "", bare(text))
                    title = re.sub(r"^\d+\s*", "", title)
                    doc.heading(f"{pending_chapter}. {title[:1].upper()}{title[1:]}")
                    pending_chapter = None
                elif titus_id == "divyavad" and layer[0] == "lb":
                    doc.line_of_its_own(text)
                elif kind == "verse":
                    doc.add("verse", text, variant)
                    if ends_stanza(text) and titus_id not in ("udanav", "sardulak"):
                        doc.flush()
                else:
                    doc.add("prose", text)
        # A part may end in the middle of a paragraph; stanzas never run on.
        if doc.kind == "verse" and doc.lines and ends_stanza(doc.lines[-1]):
            doc.flush()

    doc.flush()
    notes.close()
    return doc, notes


def convert_buddhacarita(pages) -> tuple[Document, Document]:
    """The Buddhacarita is given in two editions line by line: Johnston ("b") and Cowell ("a").
    TITUS's third and fourth layers, the same words with sandhi undone, are not copied."""
    johnston, cowell = Document(), Document()
    block: dict = {}
    refs = {"canto": "", "J": "", "C": ""}
    borrowing = False

    def reset() -> None:
        block.clear()
        block.update({(kind, edition): [] for kind in ("verse", "title") for edition in "ab"})

    def without_analysis(rows: list[str]) -> list[str]:
        """A few lines of the analysed layer ("~" marks) are tagged as text: leave out those
        that repeat the line before them, and drop the mark elsewhere."""
        kept: list[str] = []
        for row in rows:
            if "~" in row:
                if kept and SequenceMatcher(None, kept[-1], row.replace("~", "")).ratio() > 0.6:
                    continue
                row = tidy(row.replace("~", ""))
            kept.append(row)
        return kept

    def emit(doc: Document, kind: str, rows: list[str], number: str) -> None:
        rows = without_analysis(rows)
        if kind == "title":
            doc.line_of_its_own(readable.join_wrapped(rows))
        else:
            doc.flush()
            for row in rows:
                doc.add("verse", row)
            doc.number = number
            doc.flush()

    def close() -> None:
        nonlocal borrowing
        for kind in ("verse", "title"):
            own, other = block[(kind, "b")], block[(kind, "a")]
            johnston_number, cowell_number = (
                f"{refs['canto']}.{refs[edition]}" if refs[edition] else "" for edition in "JC"
            )
            if other:
                emit(cowell, kind, other, cowell_number)
            if own:
                if borrowing:
                    johnston.block("*[Johnston's text resumes.]*")
                    borrowing = False
                emit(johnston, kind, own, johnston_number)
            elif other:
                if not borrowing:
                    johnston.block("*[The following is from Cowell's edition: TITUS gives no text of Johnston's here.]*")
                    borrowing = True
                emit(johnston, kind, other, cowell_number)
        reset()

    reset()
    for lines in pages:
        for segments in lines:
            for sid, name, value in label_of(segments):
                if name == "Ucchvasa":
                    close()
                    borrowing = False
                    refs.update(canto=value, J="", C="")
                    title = "Colophon" if value.startswith("Col") else f"Canto {value}"
                    johnston.heading(title)
                    cowell.heading(title)
                elif name.startswith("Strophe"):
                    if any(block.values()):
                        close()
                    edition = "J" if name.endswith("EHJ") else "C"
                    if edition == "J":
                        refs["C"] = ""
                    refs[edition] = value
            for sid, sup, text in segments:
                if sid.startswith("ioc") and not sup:
                    note = tidy(letters(text))
                    if not re.search(r"[^\W\d_]", note):
                        continue
                    johnston.note(note)
                    cowell.note(note)
            for kind, layer, text in body_of(johnston, "bcar", segments, ""):
                code = layer[0]
                if code[:-1] == "s" or not bare(text):
                    continue
                kind = "title" if kind == "title" else "verse"
                block[(kind, code[-1])].append(bare(text))
    close()
    johnston.flush()
    cowell.flush()
    return johnston, cowell


# ---------------------------------------------------------------------------------------------
# Writing files


def metadata(first_page) -> tuple[str, str]:
    found = {"bibliogr": [], "textdescr": []}
    for segments in first_page:
        for sid, _, text in segments:
            if sid in found:
                found[sid].append(tidy(letters(text)))
    edition = " ".join(found["bibliogr"])
    people = " ".join(found["textdescr"])
    # Drop the words that introduced the editions, which are listed separately.
    people = re.sub(r"^.*?(?=\b(electronically prepared|digitized)\b)", "", people)
    return edition, people


def front_matter(titus_id: str, name: str, title: str, meta: tuple[str, str]) -> dict:
    """`name` is the file's own id, which differs where one TITUS text gives two files."""
    edition, people = meta
    if titus_id == "bcar":  # the title page names Johnston's edition, then Cowell's
        johnston, found, cowell = edition.partition(" Edward B. Cowell, ")
        if found:
            cowell = f"Edward B. Cowell, {cowell}"
            edition = cowell if name == "bcar-cowell" else f"{johnston}; secondary text passages: {cowell}"
    prefix = {text[0]: text[1] for text in TEXTS}[titus_id]
    fields = {
        "title": title,
        "titus_id": name,
        "script": "iast",
        "language": "sa",
        "buddhist": True,
        "source_url": f"{SOURCE_URL}/{titus_id}/{prefix}.htm",
        "source_edition": edition,
        "contributors": people,
        "copyright": COPYRIGHT,
    }
    return {key: value for key, value in fields.items() if value != ""}


def document(fields: dict, blocks: list[str]) -> str:
    """As `readable.document`, but the front matter is always JSON-quoted (which is YAML too), so that the headers do
    not change with whether PyYAML happens to be installed."""
    header = "".join(f"{key}: {json.dumps(value, ensure_ascii=False)}\n" for key, value in fields.items())
    text = "\n\n".join(block.rstrip("\n") for block in blocks if block.strip())
    return f"---\n{header}---\n\n# {readable.escape(fields['title'])}\n\n{text}\n"


def write(name: str, fields: dict, blocks: list[str]) -> None:
    path = OUT_DIR / f"{name}.md"
    content = corrected(name, document(fields, blocks))
    path.write_text(content, encoding="utf-8")
    print(f"Wrote {path.relative_to(ROOT)} ({len(content.encode())} bytes)")


def footnote_definitions(titus_id: str, doc: Document, notes: Notes) -> dict[str, list[str]]:
    """The edition's footnotes by label, and the label of each mark in the text."""
    by_chapter = titus_id in NOTES_BY_CHAPTER
    definitions: dict[str, list[str]] = {}
    for chapter, number, rows in notes.found:
        label = f"{chapter}-{number}" if by_chapter else number or f"n{len(definitions) + 1}"
        definitions.setdefault(label, []).extend(rows)
    for anchor in doc.anchors:
        if not anchor["label"]:
            anchor["label"] = f"{anchor['chapter']}-{anchor['number']}" if by_chapter else anchor["number"]
    if notes.found:
        marked = {anchor["label"] for anchor in doc.anchors}
        print(f"  {titus_id}: {len(definitions)} footnotes, {len(set(definitions) - marked)} without a mark in the text")
    return definitions


def convert_text(titus_id: str, prefix: str, title: str) -> None:
    pages = list(read_pages(titus_id, prefix))
    if not pages:
        print(f"WARNING: no pages fetched for {titus_id}", file=sys.stderr)
        return
    meta = metadata(pages[0])

    if titus_id == "bcar":
        johnston, cowell = convert_buddhacarita(pages)
        for doc, name, file_title in (
            (johnston, "bcar", title),
            (cowell, "bcar-cowell", f"{title} (Cowell's edition)"),
        ):
            write(name, front_matter(titus_id, name, file_title, meta), doc.finished(doc.notes))
        return

    doc, notes = convert_general(titus_id, pages)
    definitions = {**footnote_definitions(titus_id, doc, notes), **doc.notes}
    write(titus_id, front_matter(titus_id, titus_id, title, meta), doc.finished(definitions))


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    wanted = set(sys.argv[1:])
    for titus_id, prefix, title in TEXTS:
        if not wanted or titus_id in wanted:
            convert_text(titus_id, prefix, title)


if __name__ == "__main__":
    main()
