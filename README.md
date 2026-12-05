# titus

Markdown editions of Buddhist Sanskrit texts from the **TITUS** project (*Thesaurus Indogermanischer Text- und Sprachmaterialien*, Goethe-Universität Frankfurt am Main, <https://titus.uni-frankfurt.de/texte/texte2.htm#buskt>), for the [MEOBTIS](https://meobtis.github.io) index of Buddhist texts in Sanskrit.

## Texts

| Text | File | TITUS ID |
|---|---|---|
| Buddhacarita (Johnston) | [texts/romanized/bcar.md](texts/romanized/bcar.md) | `bcar` |
| Buddhacarita (Cowell) | [texts/romanized/bcar-cowell.md](texts/romanized/bcar-cowell.md) | `bcar` |
| Laṅkāvatārasūtra | [texts/romanized/lankavat.md](texts/romanized/lankavat.md) | `lankavat` |
| Catuṣpariṣatsūtra | [texts/romanized/cps.md](texts/romanized/cps.md) | `cps` |
| Divyāvadāna | [texts/romanized/divyavad.md](texts/romanized/divyavad.md) | `divyavad` |
| Śārdūlakarṇāvadāna | [texts/romanized/sardulak.md](texts/romanized/sardulak.md) | `sardulak` |
| Udānavarga | [texts/romanized/udanav.md](texts/romanized/udanav.md) | `udanav` |
| Ajitasenavyākaraṇam | [texts/romanized/ajitasen.md](texts/romanized/ajitasen.md) | `ajitasen` |
| Bhaiṣajyaguruvaiḍūryaprabharājasūtra | [texts/romanized/bhaisajy.md](texts/romanized/bhaisajy.md) | `bhaisajy` |
| Ekādaśamukham | [texts/romanized/ekadasa.md](texts/romanized/ekadasa.md) | `ekadasa` |
| Hayagrīvavidyā | [texts/romanized/hayagriv.md](texts/romanized/hayagriv.md) | `hayagriv` |
| Āryaśrīmahādevīvyākaraṇam | [texts/romanized/mahadevi.md](texts/romanized/mahadevi.md) | `mahadevi` |
| Mahāsannipātaratnaketusūtram | [texts/romanized/sannipat.md](texts/romanized/sannipat.md) | `sannipat` |
| Sarvatathāgatādhiṣṭhānasattvāvalokabuddhakṣetrasandarśanavyūham | [texts/romanized/sarvatat.md](texts/romanized/sarvatat.md) | `sarvatat` |

## Markdown layout

The files are written to be read as they stand, in the same way in every MEOBTIS source repository:

- A title, headings for chapters and sections, one paragraph per line, and one verse line per line with a blank line
  between stanzas.
- Section and verse numbers are kept. Line numbers, printed page numbers and manuscript folio numbers are left out;
  cite from the printed edition or the source.
- Words divided at a line end are joined.
- Ordinary Markdown: signs in the text that Markdown would read as markup are escaped with a backslash.

## Conversion

Each file in `texts/romanized/` is made from the UTF-8 HTML pages on TITUS by `scripts/convert_titus.py` (all texts:
`python3 scripts/convert_titus.py`; some: `python3 scripts/convert_titus.py udanav bcar`). The layout rules are in
`scripts/readable.py`. Specific to TITUS:

- Kept: chapters, the numbered sections of the Catuṣpariṣatsūtra (`E.1`, `1.1` …), the numbered paragraphs of the
  Śārdūlakarṇāvadāna and verse numbers. Where TITUS gives a verse number only as a label, it is written at the end of
  the verse (`|| 1 ||`, in place of a single closing danda).
- Left out as well: sentence and half-verse labels, and note numbers for which TITUS has no note.
- Left out too: the marks "(27)" showing where a numbered paragraph of the Śārdūlakarṇāvadāna begins, where the
  paragraph has its heading.
- Slips in TITUS's pages are corrected and listed in the script (`BAD_CHARACTERS`, `SOURCE_FIXES`): unreadable
  characters in the Laṅkāvatāra apparatus, misspelt headings, two stray note numbers in the Udānavarga, a dot set
  under the wrong letter in the Catuṣpariṣatsūtra, one unreadable word in a Śārdūlakarṇāvadāna verse (read
  `yathā`, as in the GRETIL text) and "ba ṛ??? cānāmete" in Divyāvadāna 33 (read `bahvṛcānāmete`, as in the same
  passage of TITUS's Śārdūlakarṇāvadāna).
- The edition's footnotes, and notes and parallels entered by TITUS, are Markdown footnotes.
- Long prose without paragraphing in TITUS is broken after a sentence; those breaks are not the edition's.
- Superscript `ʰ` is written `h` (`bh`, `dh`, `th`), `r̥` and `l̥` are written `ṛ` and `ḷ`, avagraha is `'`, and dandas
  are `|` and `||`. TITUS's `+` and `^` signs between words or vowels are removed. Editors' brackets `( ) [ ] { }`
  are kept.
- Buddhacarita: `bcar.md` is Johnston's text, with marked passages from Cowell where TITUS gives no Johnston text.
  `bcar-cowell.md` is Cowell's. TITUS's second version of each line, with sandhi undone and compounds divided, is not
  included.
- Śārdūlakarṇāvadāna: TITUS serves the text twice (two pages holding the two parts, then an older
  paragraph-by-paragraph copy); only the first is used.
- YAML front matter records the printed edition, data-entry credits and TITUS source link.
