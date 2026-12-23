"""Real-address recall and real-prose false positives.  evaluate.py [dev|held|final] [-v]"""
import collections, json, pathlib, random, sys
from shape import tags, spans, ROOT
DATA = ROOT / "tests/data"
split = next((s for s in ("final", "held") if s in sys.argv), "dev"); verbose = "-v" in sys.argv; N = 60 if "-vv" in sys.argv else 14; verbose |= N == 60
NUMFIRST = {"us", "uk", "fr"}
SENT = {"us": "Please ship it to {} before Friday.", "uk": "We moved to {} last year.", "de": "Ich wohne in der {} und freue mich.", "at": "Bitte an {} schicken.", "ch": "Bitte an {} schicken.",
        "fr": "Nous habitons au {} depuis mai.", "nl": "Wij wonen op {} sinds vorig jaar.", "es": "Vivimos en {} desde mayo.", "it": "Abitiamo in {} da maggio."}
def load(c): return json.loads((DATA / f"{split}-{c}.json").read_text())
def fmt(c, r):
    n, s, z, t, st = r; line = f"{n} {s}" if c in NUMFIRST else f"{s} {n}"; full = None
    if z and t: full = {"us": f"{line}, {t}, {st} {z}" if st else None, "uk": f"{line}, {t} {z}"}.get(c, f"{line}, {z} {t}")
    return line, full
print(f"{split} split: every distinct street once, inside a sentence")
print(f"{'':4}{'streets':>8}{'name+number':>13}{'full address':>14}{'street alone':>14}")
tot = collections.Counter()
for c in SENT:
    if not (DATA / f"{split}-{c}.json").exists(): continue
    rows = load(c)
    if not rows: continue
    random.seed(7); random.shuffle(rows); by = {}
    for r in rows:
        if any(ch.isdigit() for ch in r[0]) and len(r[0]) < 8 and not set(";,") & set("".join(r)): by.setdefault(r[1], r)  # skips OSM "12;14" list syntax
    hit = collections.Counter(); n = collections.Counter(); miss = []
    for r in by.values():
        for kind, a in zip(("line", "full", "alone"), (*fmt(c, r), r[1])):
            if not a: continue
            text = SENT[c].format(a); i = text.index(a); n[kind] += 1
            good = "-" not in tags(text)[i:i + len(a)]
            hit[kind] += good
            if not good and kind != "alone": miss.append((kind, a, spans(text)))
    tot.update({k + "h": v for k, v in hit.items()}); tot.update(n)
    p = lambda k: f"{100 * hit[k] / n[k]:.1f}%" if n[k] else "-"
    print(f"{c:4}{len(by):>8}{p('line'):>13}{p('full'):>14}{p('alone'):>14}")
    if verbose: random.shuffle(miss); [print("    ", *m) for m in miss[:N]]
p = lambda k: f"{100 * tot[k + 'h'] / tot[k]:.1f}%"
print(f"{'all':4}{tot['line']:>8}{p('line'):>13}{p('full'):>14}{p('alone'):>14}")

# ---- prose with human entity labels (Universal NER, English Web Treebank)
sents, cur = [], []
for l in (DATA / f"ewt-{'test' if split != 'dev' else 'dev'}.iob2").read_text().splitlines():
    if l.startswith("# text = "): text = l[9:]
    elif not l.strip():
        if cur: sents.append((text, cur)); cur = []
    elif l[0] != "#": c = l.split("\t"); cur.append((c[1], c[2]))
st = collections.Counter(); fps = collections.defaultdict(list); misses = []
for text, toks in sents:
    t = tags(text); pos = 0; gold = []; words = len(toks); st["tokens"] += words
    lab = ["O"] * len(text)
    for w, tag in toks:
        i = text.find(w, pos)
        if i < 0: continue
        pos = i + len(w)
        for j in range(i, pos): lab[j] = tag[2:] if tag != "O" else "O"
        if tag.endswith("PER"): st["per"] += 1; hit = t[i] in "p"; st["perhit"] += hit; (misses.append(w) if not hit else None)
        if t[i] == "p": st["ptok"] += 1; st["ptokok"] += tag.endswith("PER"); (fps["person"].append((w, text[max(0, i - 25):pos + 25])) if not tag.endswith("PER") else None)
        if t[i] == "a": st["atok"] += 1; fps["address"].append((w, text[max(0, i - 25):pos + 25]))
        if t[i] in "ci": st["ctok"] += 1; fps["ci"].append((w, text[max(0, i - 15):pos + 15]))
print(f"\nEnglish web prose, {len(sents)} sentences, {st['tokens']} tokens")
print(f"  person tokens: recall {100 * st['perhit'] / st['per']:.1f}%  precision {100 * st['ptokok'] / max(1, st['ptok']):.1f}%")
print(f"  painted as address: {st['atok']} tokens ({1000 * st['atok'] / st['tokens']:.2f} per 1000), contact/identifier: {st['ctok']}")
if verbose:
    for k, v in fps.items(): print(" ", k); random.shuffle(v); [print("     ", *x, sep=" | ") for x in v[:45]]
    print("  missed", collections.Counter(misses).most_common(50))
g = [l[9:] for l in (DATA / "de-prose.txt").read_text().splitlines()]; a = [(s, x) for s in g for x in spans(s)]
c = collections.Counter(k for _, (k, _) in a)
print(f"German prose, {len(g)} sentences: spans painted {dict(c)}")
if verbose: random.shuffle(a); [print("     ", *x) for _, x in a[:60]]
