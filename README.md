# Snitch Sans

A font that highlights personal data as you type: addresses, names, emails, phone numbers and IDs. No JavaScript, no model at runtime. All detection is OpenType substitution rules inside a 218 KB WOFF2.

Inspired by [Geist Auto](https://geist-auto.sam.ink), [Slop Sans](https://x.com/michael_chomsky/status/2135554079753711864) and [Geist Mono Highlight](https://geist-mono-highlight.vercel.app). Letterforms are [Geist](https://github.com/vercel/geist-font).

To try it, open `docs/index.html`.

```css
@font-face { font-family: "Snitch Sans"; src: url("SnitchSans-Regular.woff2"); }
textarea { font-family: "Snitch Sans"; }
@media (prefers-color-scheme: dark) { textarea { font-palette: dark; } }
```

| Feature | Effect |
|---|---|
| `calt` (on by default) | highlight |
| `ss01` | solid bars instead of highlights |
| `ss02` `ss03` `ss04` `ss05` | turn off addresses, people, contact, identifiers |

**`ss01` is not redaction.** The original text is still there and copies out unchanged.

## How it works

1. Fixed formats (email, phone, IBAN, card, SSN, IP) are matched character by character.
2. Every word, number and punctuation mark gets an invisible zero-width glyph in front of it. Which glyph depends on what the token looks like: first name, city, street suffix, house number, postcode and so on. An 18,500-entry lexicon, word shapes and endings like `-straße` decide.
3. About 2,500 context rules read only those invisible glyphs. OpenType lookup flags skip the letters, so `NUMBER WORD STREET` matches words of any length, including street names no list contains.
4. Letters after a tagged marker switch to coloured versions of themselves.

It is hand-written rules plus word lists, not a trained model. The rules are in [`src/rules.py`](src/rules.py), the lexicon in [`src/words.py`](src/words.py).

## Results

Real addresses from OpenStreetMap, each distinct street once, placed in a sentence. A hit means every character was highlighted.

| | Streets | Street + number | Full address | Street name alone |
|---|--:|--:|--:|--:|
| US (Philadelphia, Portland, New Orleans) | 515 | 98.4% | 96.6% | 80.8% |
| UK (Leeds, Bournemouth) | 328 | 91.5% | 94.9% | 51.8% |
| Germany (Dresden, Nürnberg, Braunschweig) | 739 | 91.7% | 98.3% | 64.4% |

These cities were not used while writing the rules, with one exception. The first run on them scored German full addresses at 48%, because "Nürnberg" was read as a street type ("-berg"). That was fixed afterwards, so the 98.3% is not a blind score. Before the fix, German street + number was 91.9%.

Results on cities that did shape the rules: Austria 97–98%, France 93–96%, Netherlands 80–89%, Italy 89% (street + number). Spain and Switzerland are covered only by hand-written cases, because the address downloads failed.

On about 25,000 tokens of English web text, 91.7% of the words painted as a person were labelled as one, but only 49% of all person words were found. Names outside the US, UK and Western European lists are often missed. 2.2 words per 1,000 were painted as an address, some of them real addresses.

## Limits

- **Not a compliance tool.** It misses things and it flags things that are fine.
- Browsers shape each visual line separately, so an address that wraps can lose part of its highlight.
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

## Licences

The font is under the [SIL Open Font License](OFL.txt). City names come from [GeoNames](https://www.geonames.org) (CC BY 4.0), personal names from [Faker](https://github.com/joke2k/faker) (MIT), common words from [Peter Norvig's word counts](https://norvig.com/ngrams/) (MIT). Test addresses in `tests/data` are © OpenStreetMap contributors (ODbL).
