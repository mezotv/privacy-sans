# Privacy Sans

A font that underlines personal data as you type: addresses, names, emails, phone numbers, IDs, dates, secrets and URLs. No JavaScript, no model at runtime. All detection is OpenType substitution rules inside a 447 KB WOFF2.

Inspired by [Geist Auto](https://geist-auto.sam.ink), [Slop Sans](https://x.com/michael_chomsky/status/2135554079753711864) and [Geist Mono Highlight](https://geist-mono-highlight.vercel.app). Letterforms are [Geist](https://github.com/vercel/geist-font).

There are two fonts, both on the [releases page](https://github.com/mezotv/privacy-sans/releases):

- **Privacy Sans** underlines what it finds.
- **Privacy Sans Redacted** covers it with solid bars.

To try it, open `docs/index.html`.

```css
@font-face { font-family: "Privacy Sans"; src: url("PrivacySans-Regular.woff2"); }
textarea { font-family: "Privacy Sans"; }
@media (prefers-color-scheme: dark) { textarea { font-palette: dark; } }
```

| Feature | Effect |
|---|---|
| `calt` (on by default) | coloured underline |
| `ss01` | solid bars instead of underlines (always on in Privacy Sans Redacted) |
| `ss02` `ss03` `ss04` `ss05` | turn off addresses, people, contact, identifiers |
| `ss06` `ss07` `ss08` | turn off dates, secrets, URLs |

**The bars are not real redaction.** The original text is still there: it copies out unchanged, and switching to another font shows it. Even in a screenshot, each bar is as wide as the letters it covers, and anything the font misses stays readable. To share something safely, delete the text.

## How it works

1. Fixed formats (email, phone, IBAN, card, SSN, IP, date, URL, known API key prefixes) are matched character by character. So are values after a keyword, such as `Password: Rainbow@2025` or `customer ID is CUS092831`.
   - Social security numbers: `536-22-8145` and masked ones like `***-**-8145` anywhere; `536 22 8145`, `536228145` and "last four of SSN: 8145" only with the label. German `65 170839 J 003` anywhere, without spaces only after a label such as "SV-Nummer".
   - IP addresses: only valid public ones. `256.1.1.1` stays clean, and so do localhost, private networks (`192.168.…`, `10.…`, `172.16–31.…`, `fe80:`, `fd…`), subnet masks, and URLs that point to them.
2. Every word, number and punctuation mark gets an invisible zero-width glyph in front of it. Which glyph depends on what the token looks like: first name, city, street suffix, house number, postcode and so on. A 35,500-entry lexicon, word shapes and endings like `-straße` decide.
3. About 2,800 context rules read only those invisible glyphs. OpenType lookup flags skip the letters, so `NUMBER WORD STREET` matches words of any length, including street names no list contains.
4. Letters after a tagged marker switch to underlined versions of themselves.

Everything except names is hand-written, in [`src/rules.py`](src/rules.py) and [`src/words.py`](src/words.py). Names also get a small distilled model.

### The distilled part

[OpenAI Privacy Filter](https://huggingface.co/openai/privacy-filter) labelled about 100,000 lines of English and German web text. Another 20,000 lines come from the training split of [Nemotron-PII](https://huggingface.co/datasets/nvidia/Nemotron-PII), with its own labels. From these the font learned:

- which words and word endings behave like names, and which words tend to stand next to one ("brother", "photographer", "wrote")
- a decision tree over the invisible tokens, three to the left and three to the right

Each path through the tree is exactly one OpenType context rule, so nothing is lost in the conversion. 127 paths ship in the font. Most add a name; the rest remove one the hand-written rules got wrong.

| Person names, unseen English web text | Found | Correct |
|---|--:|--:|
| Hand-written rules only | 53.8% | 90.5% |
| **With the distilled tagger (shipped)** | **56.4%** | **89.4%** |
| Privacy Filter itself | 54.0% | 78.1% |

Privacy Filter is built to find *private* people, while this test counts every person, public figures included, so the comparison is not entirely fair to it. It was also run with plain per-token decoding, not its recommended span decoder.

Addresses were not distilled: on 250 streets each from the US, UK and Germany, Privacy Filter fully caught 55–61%, the rules 92–96%.

## Results

### Against Nemotron-PII

11,000 lines from the test split, scored word by word. The lines are synthetic and mostly US. The font was tuned on the training split and this split was scored once the rules were finished. 325 of the lines also occur in the tuning sample.

"Found" is the share of labelled words the font underlined in any colour. "Agreed" is the share of underlined words that carry any label.

| | Found | Agreed |
|---|--:|--:|
| **Font, against the true labels** | **92.2%** | **97.9%** |
| Privacy Filter, against the true labels | 77.1% | 94.9% |
| Font, against Privacy Filter's answers | 86.5% | 78.2% |

| Against the true labels | Font found | Font right colour | Privacy Filter found |
|---|--:|--:|--:|
| Email | 99% | 98% (with phone) | 97% |
| Phone | 96% | | 78% |
| Secret | 93% | 98% | 64% |
| Date | 96% | 99% | 87% |
| Account, ID | 95% | 97% | 93% |
| Address | 80% | 100% | 86% |
| Person | 83% | 90% | 93% |
| URL | 86% | 99% | 21% |

Every URL the font missed points to a private IP address, which it leaves alone on purpose. Before that rule it found 94.5% overall and 100% of URLs.

Privacy Filter is better on addresses and people here. City, state, postcode, country, time and user name are not scored, because the font and the data set treat them differently.

**Ordinary web text looks much worse:** on 11,000 unseen English and German lines the font found 55% of what Privacy Filter marked, and Privacy Filter agreed with 39% of what the font marked. Most of the disagreement is names of public figures, which Privacy Filter skips on purpose.

### Street addresses

Real addresses from OpenStreetMap, each distinct street once, placed in a sentence. A hit means every character was underlined.

| | Streets | Street + number | Full address | Street name alone |
|---|--:|--:|--:|--:|
| US (Philadelphia, Portland, New Orleans) | 515 | 98.4% | 96.6% | 81.0% |
| UK (Leeds, Bournemouth) | 328 | 92.1% | 94.9% | 51.8% |
| Germany (Dresden, Nürnberg, Braunschweig) | 739 | 91.7% | 98.1% | 64.4% |

These cities were not used while writing the rules, with one exception. The first run on them scored German full addresses at 48%, because "Nürnberg" was read as a street type ("-berg"). That was fixed afterwards, so the 98.1% is not a blind score. Before the fix, German street + number was 91.9%.

Results on cities that did shape the rules: Austria 97–98%, France 93–96%, Netherlands 80–89%, Italy 89% (street + number). Spain and Switzerland are covered only by hand-written cases, because the address downloads failed.

On about 25,000 tokens of English web text, 89.4% of the words marked as a person were labelled as one, but only 56% of all person words were found. Names outside the US, UK and Western European lists are often missed. 2.1 words per 1,000 were marked as an address, some of them real addresses.

### Company legal notices and privacy policies

66 live pages, December 2026, against an answer key Claude wrote by reading the text before any system ran. Every street line, postcode line, name, phone number and email counts. A hit means every character was underlined.

Set A (40 pages, among them Eight Sleep, Apple, Airbnb, Siemens, SAP, Telekom, SPIEGEL) was used to fix the rules. Set B (26 pages, among them Bosch, Haribo, Heise, Shopify, Canva, Cloudflare) was scored before anyone looked at what the font missed there.

| | Addresses | People | Phone and email |
|---|--:|--:|--:|
| **Set B, blind** (after fixing on set A) | **80%** | **94%** | **89%** |
| Set B, before any fixes | 62% | 89% | 82% |
| Set B, now (no longer blind) | 86% | 96% | 98% |
| Set A, before any fixes | 77% | 88% | 94% |
| Set A, now | 92% | 95% | 100% |
| Privacy Filter, set A | 20% | 93% | 30% |
| Privacy Filter, set B | 12% | 90% | 46% |

The blind address score splits into 90% on German, Austrian and Swiss pages and 69% on English ones, where most misses are offices in Asia, Latin America and Portugal. Privacy Filter is trained to leave business contact details alone, so its low address and contact scores here are largely by design.

The key was corrected afterwards where a system had found something real that it lacked, and all rows use the corrected key. The pages are not in this repository because they contain other people's text and names.

## Limits

- **Not a compliance tool.** It misses things and it flags things that are fine.
- Browsers shape each visual line separately, so an address that wraps can lose part of its underline.
- Street names without a typical ending ("88 Deansgate") are only caught when a city or postcode follows.
- Companies with a first name for a name ("Otto", "Emma") are underlined as people unless GmbH, Inc or similar follows.
- A real person and a public figure look the same to it. So do Wall Street and your street.
- Dates and URLs are underlined whether or not they are personal. `ss06` and `ss08` turn them off.
- A secret is only caught after a keyword ("password:", "API key") or with a known prefix (`sk-`, `ghp_`, `eyJ`).
- Apps without COLR colour font support show plain text.

## Build and test

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python src/build.py
.venv/bin/python tests/cases.py             # 221 hand-written cases, both fonts
.venv/bin/python tests/coretext.py          # macOS only, needs hb-shape
.venv/bin/python tests/fetch_data.py        # prose is not committed; slow, uses Overpass
.venv/bin/python tests/evaluate.py final -v # or: dev, held
.venv/bin/python tests/nemotron.py prep DIR # DIR holds train.parquet and test.parquet from nvidia/Nemotron-PII
.venv/bin/python tests/nemotron.py test DIR # needs pyarrow; run "label DIR" first to compare with Privacy Filter
```

To retrain the name tagger (about 20 minutes on an M5), install `distill/requirements.txt`, then:

```sh
python distill/sample.py en datasets/HuggingFaceFW/fineweb/sample/10BT/000_00000.parquet 160000
python distill/sample.py de datasets/HuggingFaceFW/fineweb-2/data/deu_Latn/test/000_00000.parquet 90000
python distill/label.py                               # writes distill/labels.jsonl
python distill/train.py words distill/labels.jsonl
NO_STUDENT=1 python src/build.py
python distill/train.py tree distill/labels.jsonl DIR/extra.jsonl
python src/build.py
```

## Licences

The font is under the [SIL Open Font License](OFL.txt). City and town names come from [GeoNames](https://www.geonames.org) (CC BY 4.0), personal names from [Faker](https://github.com/joke2k/faker) (MIT) and the 1990 US Census (public domain), common words from [Peter Norvig's word counts](https://norvig.com/ngrams/) (MIT). Test addresses in `tests/data` are © OpenStreetMap contributors (ODbL). The name tagger was distilled from OpenAI Privacy Filter (Apache 2.0) using text from [FineWeb](https://huggingface.co/datasets/HuggingFaceFW/fineweb) and FineWeb-2 (ODC-By), plus training lines from NVIDIA's [Nemotron-PII](https://huggingface.co/datasets/nvidia/Nemotron-PII) (CC BY 4.0).
