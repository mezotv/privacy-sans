"""Regenerates lexicon/*.txt. Usage: make_lexicon.py <cities15000.txt> <count_1w.txt>"""
import sys, re, pathlib
from importlib import import_module
OUT = pathlib.Path(__file__).parent.parent / "lexicon"
ok = re.compile(r"^[^\W\d_][^\W\d_'’-]*(?:[-'’][^\W\d_]+)*$")
def flat(x): return list(x) if x else []
first, last = set(), set()
for loc in "en_US en_GB de_DE fr_FR es_ES it_IT nl_NL".split():
    P = import_module("faker.providers.person." + loc).Provider
    for k in ("first_names", "first_names_male", "first_names_female"): first |= set(flat(getattr(P, k, [])))
    last |= set(flat(getattr(P, "last_names", [])))
first = {n for n in first if ok.match(n) and len(n) > 1}
last = {n for n in last if ok.match(n) and len(n) > 1}
city, alp, big = set(), set(), set()
for line in open(sys.argv[1], encoding="utf8"):
    c = line.split("\t")
    if c[8] not in "US GB DE AT CH FR ES IT NL".split(): continue
    names = {c[1], c[2]} | ({a for a in c[3].split(",") if a in ("Wien", "München", "Köln", "Zürich", "Genève", "Genf", "Nürnberg", "Den Haag")})
    names |= {m.group(1) for n in names if (m := re.match(r"^(\S+) (?:am|an der|im|in der|upon|sur|del|de|di) ", n))}
    for n in names:
        if ok.match(n) and len(n) > 2: (alp if c[8] in ("AT", "CH") else city).add(n); (big.add(n) if int(c[14]) >= 150000 else None)
rank = [l.split("\t")[0] for l in open(sys.argv[2])][:20000]
web2 = {w.strip() for w in open("/usr/share/dict/words") if w[0].islower()}
common = [w for w in rank[:6000] if w in web2 and len(w) > 1]
sys.path.insert(0, str(OUT.parent / "src")); from words import SUFFIXES
weak = tuple(w for w, k in SUFFIXES.items() if k == "W")
notstreet = {w for w in [l.split("\t")[0] for l in open(sys.argv[2])][:60000] if w.endswith(weak) and len(w) > 4 and w not in weak and (w in web2 or w.endswith("ering") or w.rstrip("ing") + "e" in web2)}
for name, data in dict(first=first, last=last, city=city, city_at_ch=alp, city_big=big, not_streets=notstreet, common=common).items():
    (OUT / f"{name}.txt").write_text("\n".join(sorted(data)) + "\n"); print(name, len(data))
