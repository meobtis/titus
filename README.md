# titus

Markdown editions of Buddhist Sanskrit texts from the **TITUS** project (*Thesaurus Indogermanischer Text- und Sprachmaterialien*, Goethe-Universität Frankfurt am Main, <https://titus.uni-frankfurt.de/texte/texte2.htm#buskt>), for the [MEOBTIS](https://meobtis.github.io) index of Buddhist texts in Sanskrit.

## Texts

| Text | File | TITUS ID |
|---|---|---|
| Buddhacarita | [texts/romanized/bcar.md](texts/romanized/bcar.md) | `bcar` |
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

## Conversion

Each file in `texts/romanized/` is converted from the UTF-8 HTML pages on TITUS by `scripts/convert_titus.py`:

- YAML front matter preserves the printed edition, data-entry credits, and TITUS source link.
- Aspirated consonants encoded with superscript `ʰ` (`U+02B0`) in TITUS are normalized to standard IAST (`bh`, `dh`, `th`, etc.).
- Files are marked `plain: true` because critical/diplomatic markings (`( )`, `[ ]`, `*`, `+`, `/`) are preserved as printed.
