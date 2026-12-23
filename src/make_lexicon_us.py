"""Adds lexicon/first_us.txt from the 1990 US Census name lists.
Its surnames and rarer first names were tried too: they marked more wrong words in real text than right ones.
Usage: make_lexicon_us.py <dist.female.first> <dist.male.first> <German .conllu>"""
import sys, pathlib
LEX = pathlib.Path(__file__).parent.parent / "lexicon"
load = lambda n: {w.lower() for w in (LEX / f"{n}.txt").read_text(encoding="utf8").split("\n")[:-1]}
rank = lambda f: [l.split()[0].lower() for l in open(f)]
english = {w.strip().lower() for w in open("/usr/share/dict/words") if w[0].islower()}
german = {c[1].lower() for l in open(sys.argv[3], encoding="utf8") if (c := l.split("\t")) and len(c) > 3 and c[3] != "PROPN"}
words = english | german | load("common"); places = load("city") | load("city_at_ch") | load("town")
have = load("first") | load("last")
f, m = map(rank, sys.argv[1:3])
top = {n for n in f[:1500] + m[:700] if len(n) > 2} - have - words - places
(LEX / "first_us.txt").write_text("\n".join(sorted(n.capitalize() for n in top)) + "\n"); print(len(top))
