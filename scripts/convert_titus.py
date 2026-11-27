#!/usr/bin/env python3
"""Fetch and convert TITUS Buddhist Sanskrit HTML texts into MEOBTIS Markdown files."""

from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
import re
import sys
import urllib.error
import urllib.request

BASE_URL = "https://titus.uni-frankfurt.de/texte/etcs/ind/aind/bskt"

TEXTS = [
    ("bcar", "bcar/bcar.htm", "bcar", "Buddhacarita"),
    ("lankavat", "lankavat/lanka.htm", "lanka", "Laṅkāvatārasūtra"),
    ("cps", "cps/cps.htm", "cps", "Catuṣpariṣatsūtra"),
    ("divyavad", "divyavad/divya.htm", "divya", "Divyāvadāna"),
    ("sardulak", "sardulak/sardu.htm", "sardu", "Śārdūlakarṇāvadāna"),
    ("udanav", "udanav/udana.htm", "udana", "Udānavarga"),
    ("ajitasen", "ajitasen/ajita.htm", "ajita", "Ajitasenavyākaraṇam"),
    ("bhaisajy", "bhaisajy/bhais.htm", "bhais", "Bhaiṣajyaguruvaiḍūryaprabharājasūtra"),
    ("ekadasa", "ekadasa/ekada.htm", "ekada", "Ekādaśamukham"),
    ("hayagriv", "hayagriv/hayag.htm", "hayag", "Hayagrīvavidyā"),
    ("mahadevi", "mahadevi/mahad.htm", "mahad", "Āryaśrīmahādevīvyākaraṇam"),
    ("sannipat", "sannipat/sanni.htm", "sanni", "Mahāsannipātaratnaketusūtram"),
    ("sarvatat", "sarvatat/sarva.htm", "sarva", "Sarvatathāgatādhiṣṭhānasattvāvalokabuddhakṣetrasandarśanavyūham"),
]

OUT_DIR = Path(__file__).resolve().parent.parent / "texts" / "romanized"


def fetch(url: str) -> str | None:
    req = urllib.request.Request(url, headers={"User-Agent": "MEOBTIS-TITUS-Converter/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def normalize_iast(text: str) -> str:
    # TITUS encodes aspirated stops with superscript U+02B0 (ʰ).
    text = text.replace("\u02b0", "h")
    # Replace non-breaking spaces with regular spaces.
    text = text.replace("\u00a0", " ")
    return text


class TitusPageParser(HTMLParser):
    def __init__(self, is_first: bool) -> None:
        super().__init__(convert_charrefs=True)
        self.is_first = is_first
        self.skip_depth = 0
        self.in_center_header = False
        self.span_stack: list[str] = []
        self.in_sup = False

        self.header_lines: list[str] = []
        self.bib_lines: list[str] = []
        self.descr_lines: list[str] = []
        self.body_tokens: list[str] = []
        self._cur_header_buf: list[str] = []
        self._cur_span_id = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if t in ("script", "style", "head", "title"):
            self.skip_depth += 1
            return
        if self.skip_depth:
            return

        if t == "div" and attr_map.get("align", "").lower() == "center":
            self.in_center_header = True
            return

        if t == "span":
            sid = attr_map.get("id", "").lower()
            self.span_stack.append(sid)
            self._cur_span_id = sid
            if not self.in_center_header:
                if sid == "h2":
                    self.body_tokens.append("\n\n## ")
                elif sid == "h3":
                    self.body_tokens.append("\n**")
                elif sid == "h4":
                    self.body_tokens.append(" **")
                elif sid == "h6":
                    self.skip_depth += 1
        elif t == "br":
            if self.in_center_header:
                self._flush_header_buf()
            else:
                self.body_tokens.append("\n")
        elif t == "sup":
            self.in_sup = True
            if not self.in_center_header:
                self.body_tokens.append("^")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("script", "style", "head", "title"):
            if self.skip_depth > 0:
                self.skip_depth -= 1
            return
        if t == "span":
            sid = self.span_stack.pop() if self.span_stack else ""
            if sid == "h6" and self.skip_depth > 0:
                self.skip_depth -= 1
                return
            if self.skip_depth:
                return
            if not self.in_center_header:
                if sid == "h3":
                    self.body_tokens.append("** ")
                elif sid == "h4":
                    self.body_tokens.append("** ")
            self._cur_span_id = self.span_stack[-1] if self.span_stack else ""
        elif t == "div" and self.in_center_header:
            self._flush_header_buf()
            self.in_center_header = False
        elif t == "sup":
            self.in_sup = False

    def handle_data(self, data: str) -> None:
        if self.skip_depth:
            return
        if self.in_center_header:
            self._cur_header_buf.append(data)
            return
        self.body_tokens.append(data)

    def _flush_header_buf(self) -> None:
        line = normalize_iast("".join(self._cur_header_buf))
        line = re.sub(r"\s+", " ", line).strip()
        self._cur_header_buf.clear()
        if not line or line == "TITUS" or line.startswith("Text:"):
            return
        if self._cur_span_id == "bibliogr":
            self.bib_lines.append(line)
        elif self._cur_span_id == "textdescr":
            self.descr_lines.append(line)
        else:
            self.header_lines.append(line)


def clean_body(raw_tokens: list[str]) -> str:
    text = normalize_iast("".join(raw_tokens))
    # Remove trailing copyright footer if present on any page.
    text = re.sub(r"Copyright\s+TITUS Project.*", "", text, flags=re.DOTALL)
    # Clean spaces around newlines and collapse >2 blank lines.
    lines = []
    for line in text.splitlines():
        line = re.sub(r"[ \t]+", " ", line).strip()
        # Clean bold markers like "**Division: 1 **" -> "**Division: 1**"
        line = re.sub(r"\*\*([^*]+?)\s+\*\*", r"**\1**", line)
        lines.append(line)
    joined = "\n".join(lines)
    joined = re.sub(r"\n{3,}", "\n\n", joined)
    return joined.strip()


def yaml_quote(s: str) -> str:
    escaped = s.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def convert_text(titus_id: str, entry_path: str, prefix: str, title: str) -> None:
    folder = entry_path.split("/")[0]
    pages: list[str] = []
    meta_bib: list[str] = []
    meta_descr: list[str] = []

    idx = 1
    while True:
        url = f"{BASE_URL}/{folder}/{prefix}{idx:03d}.htm"
        html = fetch(url)
        if html is None:
            break
        parser = TitusPageParser(is_first=(idx == 1))
        parser.feed(html)
        if idx == 1:
            meta_bib = parser.bib_lines
            meta_descr = parser.descr_lines
        body = clean_body(parser.body_tokens)
        if body:
            pages.append(body)
        idx += 1

    if not pages:
        print(f"WARNING: no pages fetched for {titus_id}", file=sys.stderr)
        return

    source_url = f"{BASE_URL}/{entry_path}"
    source_edition = " ".join(meta_bib).strip()
    contributors = " ".join(meta_descr).strip()

    fm_lines = [
        "---",
        f"title: {yaml_quote(title)}",
        f"titus_id: {titus_id}",
        "script: iast",
        "language: sa",
        "buddhist: true",
        "plain: true",
        f"source_url: {source_url}",
    ]
    if source_edition:
        fm_lines.append(f"source_edition: {yaml_quote(source_edition)}")
    if contributors:
        fm_lines.append(f"contributors: {yaml_quote(contributors)}")
    fm_lines.append(
        'copyright: "TITUS Project, Johann Wolfgang Goethe-Universität Frankfurt am Main. Digitized text provided for scholarly research."'
    )
    fm_lines.append("---")

    out_path = OUT_DIR / f"{titus_id}.md"
    content = "\n".join(fm_lines) + f"\n\n# {title}\n\n" + "\n\n".join(pages) + "\n"
    out_path.write_text(content, encoding="utf-8")
    print(f"Wrote {out_path.name} ({idx - 1} pages, {len(content)} bytes)")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for titus_id, entry_path, prefix, title in TEXTS:
        convert_text(titus_id, entry_path, prefix, title)


if __name__ == "__main__":
    main()
