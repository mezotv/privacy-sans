# PII Sans

A font that underlines personal data as you type: addresses, names, emails, phone numbers and IDs. No JavaScript, no model at runtime. All detection is OpenType substitution rules inside a 280 KB WOFF2.

Inspired by [Geist Auto](https://geist-auto.sam.ink), [Slop Sans](https://x.com/michael_chomsky/status/2135554079753711864) and [Geist Mono Highlight](https://geist-mono-highlight.vercel.app). Letterforms are [Geist](https://github.com/vercel/geist-font).

To try it, open `docs/index.html`.

```css
@font-face { font-family: "PII Sans"; src: url("PIISans-Regular.woff2"); }
textarea { font-family: "PII Sans"; }
@media (prefers-color-scheme: dark) { textarea { font-palette: dark; } }
```

| Feature | Effect |
|---|---|
| `calt` (on by default) | coloured underline |
| `ss01` | solid bars instead of underlines |
| `ss02` `ss03` `ss04` `ss05` | turn off addresses, people, contact, identifiers |

**`ss01` is not redaction.** The original text is still there and copies out unchanged.

## How it works

1. Fixed formats (email, phone, IBAN, card, SSN, IP) are matched character by character.
2. Every word, number and punctuation mark gets an invisible zero-width glyph in front of it. Which glyph depends on what the token looks like: first name, city, street suffix, house number, postcode and so on. An 18,500-entry lexicon, word shapes and endings like `-straße` decide.
3. About 2,500 context rules read only those invisible glyphs. OpenType lookup flags skip the letters, so `NUMBER WORD STREET` matches words of any length, including street names no list contains.
4. Letters after a tagged marker switch to underlined versions of themselves.

The address, contact and ID rules are hand-written, in [`src/rules.py`](src/rules.py) and [`src/words.py`](src/words.py). Names also get a small distilled model.

### The distilled part

[OpenAI Privacy Filter](https://huggingface.co/openai/privacy-filter) labelled about 100,000 lines of English and German web text. From those labels the font learned:

- which words and word endings behave like names, and which words tend to stand next to one ("brother", "photographer", "wrote")
- a decision tree over the invisible tokens, three to the left and three to the right

Each path through the tree is exactly one OpenType context rule, so nothing is lost in the conversion. The 86 paths that say "name" ship in the font. The student can add names but not remove any.

| Person names, unseen English web text | Found | Correct |
|---|--:|--:|
| Hand-written rules only | 49.3% | 91.7% |
| **With the distilled tagger (shipped)** | **52.6%** | **90.5%** |
| Privacy Filter itself | 54.0% | 78.1% |

Privacy Filter is built to find *private* people, while this test counts every person, public figures included, so the comparison is not entirely fair to it. It was also run with plain per-token decoding, not its recommended span decoder.

Addresses were not distilled: on 250 streets each from the US, UK and Germany, Privacy Filter fully caught 55–61%, the rules 92–96%.

## Results

Real addresses from OpenStreetMap, each distinct street once, placed in a sentence. A hit means every character was underlined.

| | Streets | Street + number | Full address | Street name alone |
|---|--:|--:|--:|--:|
| US (Philadelphia, Portland, New Orleans) | 515 | 98.4% | 96.6% | 80.8% |
| UK (Leeds, Bournemouth) | 328 | 91.5% | 94.9% | 51.8% |
| Germany (Dresden, Nürnberg, Braunschweig) | 739 | 91.7% | 98.3% | 64.4% |

These cities were not used while writing the rules, with one exception. The first run on them scored German full addresses at 48%, because "Nürnberg" was read as a street type ("-berg"). That was fixed afterwards, so the 98.3% is not a blind score. Before the fix, German street + number was 91.9%.

Results on cities that did shape the rules: Austria 97–98%, France 93–96%, Netherlands 80–89%, Italy 89% (street + number). Spain and Switzerland are covered only by hand-written cases, because the address downloads failed.

On about 25,000 tokens of English web text, 90.5% of the words marked as a person were labelled as one, but only 53% of all person words were found. Names outside the US, UK and Western European lists are often missed. 2.2 words per 1,000 were marked as an address, some of them real addresses.

## Limits

- **Not a compliance tool.** It misses things and it flags things that are fine.
- Browsers shape each visual line separately, so an address that wraps can lose part of its underline.
- Street names without a typical ending ("88 Deansgate") are only caught when a city or postcode follows.
- A real person and a public figure look the same to it. So do Wall Street and your street.
- Apps without COLR colour font support show plain text.

## Build and test

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python src/build.py
.venv/bin/python tests/cases.py             # 95 hand-written cases
.venv/bin/python tests/fetch_data.py        # prose is not committed; slow, uses Overpass
.venv/bin/python tests/evaluate.py final -v # or: dev, held
```

To retrain the name tagger (about 20 minutes on an M5), install `distill/requirements.txt`, then:

```sh
python distill/sample.py en datasets/HuggingFaceFW/fineweb/sample/10BT/000_00000.parquet 160000
python distill/sample.py de datasets/HuggingFaceFW/fineweb-2/data/deu_Latn/test/000_00000.parquet 90000
python distill/label.py                               # writes distill/labels.jsonl
python distill/train.py words distill/labels.jsonl
NO_STUDENT=1 python src/build.py
python distill/train.py tree distill/labels.jsonl
python src/build.py
```

## Licences

The font is under the [SIL Open Font License](OFL.txt). City names come from [GeoNames](https://www.geonames.org) (CC BY 4.0), personal names from [Faker](https://github.com/joke2k/faker) (MIT), common words from [Peter Norvig's word counts](https://norvig.com/ngrams/) (MIT). Test addresses in `tests/data` are © OpenStreetMap contributors (ODbL). The name tagger was distilled from OpenAI Privacy Filter (Apache 2.0) using text from [FineWeb](https://huggingface.co/datasets/HuggingFaceFW/fineweb) and FineWeb-2 (ODC-By).
