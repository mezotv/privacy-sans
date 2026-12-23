"""Distils OpenAI Privacy Filter's person labels into the font.

  train.py words LABELS   learn word buckets on one half of the data -> lexicon/learned.txt
  train.py tree LABELS    learn the context tree on the other half   -> src/student.json
LABELS is jsonl: [language, line, one label character per character ("p" = person)].
Build with NO_STUDENT=1 between the two, so the tree sees the new buckets.
"""
import collections, json, pathlib, re, sys, multiprocessing as mp
import numpy as np
ROOT = pathlib.Path(__file__).parent.parent; sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "src")]
W = re.compile(r"[^\W\d_]+(?:[-'’][^\W\d_]+)*")
MAXLEAF, ADD, DROP = 900, .5, .08   # chosen on the dev split: add a name at 50% and above, remove one at 8% and below
def load(half): return [json.loads(l) for i, l in enumerate(open(sys.argv[2])) if (i // 50) % 2 == half] + ([json.loads(l) for f in sys.argv[3:] for l in open(f)] if half else [])
def maj(t, a, b): return t[a:b].count("p") * 2 > b - a

def words():
    n, me, nxt, prv, low = (collections.Counter() for _ in range(5))
    for _, s, t in load(0):
        m = [(x.group(), maj(t, *x.span()), x.span()) for x in W.finditer(s)]
        for i, (w, p, sp) in enumerate(m):
            if w.lower().endswith(("'s", "’s")): w = w[:-2]
            k = (w.lower(), w[0].isupper()); n[k] += 1; me[k] += p
            if i + 1 < len(m): nxt[k] += m[i + 1][1] and not p
            if i: prv[k] += m[i - 1][1] and not p
    out = {}
    for (w, cap), c in n.items():
        k = (w, cap); r = me[k] / c
        if len(w) < 2 or (cap and n[(w, False)] > c): continue        # judged by its usual casing
        if not cap and n[(w, True)] >= c: continue
        if cap and c >= 3 and r >= .7: out[w] = "N"
        elif cap and c >= 4 and r >= .3: out[w] = "M"
        elif c >= 5 and nxt[k] / c >= .25: out[w] = "B"
        elif c >= 5 and prv[k] / c >= .25: out[w] = "F"
        elif cap and c >= 5 and r <= .04: out[w] = "Z"
    (ROOT / "lexicon/learned.txt").write_text("".join(f"{w}\t{b}\n" for w, b in sorted(out.items())))
    # endings of capitalised words that no list knows
    from words import WORDS
    known = {w for w, _ in WORDS} | set(out); pos, tot = collections.Counter(), collections.Counter()
    for (w, cap), c in n.items():
        if not cap or w in known or len(w) < 4 or n[(w, False)] > c or not w.isalpha(): continue
        r = me[(w, cap)] / c
        for k in (2, 3, 4):
            if len(w) > k: tot[w[-k:]] += 1; pos[w[-k:]] += r
    mean = sum(pos.values()) / max(1, sum(tot.values())); keep = {}
    rate = lambda e: (pos[e] + 4 * mean) / (tot[e] + 4)
    for e in sorted(tot, key=len):
        if tot[e] < 8: continue
        b = "n" if rate(e) >= max(.45, 2 * mean) else "z" if rate(e) <= mean / 3 else "m"
        parent = next((keep[e[i:]] for i in range(1, len(e) - 1) if e[i:] in keep), "m")
        if b != parent: keep[e] = b
    (ROOT / "lexicon/learned_endings.txt").write_text("".join(f"{e}\t{b}\n" for e, b in sorted(keep.items())))
    print("endings", collections.Counter(keep.values()), "base rate", round(mean, 3), [e for e in keep if keep[e] == "n"][:40])
    print(collections.Counter(out.values())); 
    for b in "NMBFZ": print(b, " ".join([w for w in out if out[w] == b][:30]))

CENTER = "CAP STOP INIT INITD FN FNA FNX FC SN SC CITY ACITY DIR CPRE CW CWX STNAME PART FUNC GS GSX GSN GSV STX TITLE DRX AVE LANE SFXW DOT VCITY FN2 JAN CC NQ NW NK GSWN".split()
def observe(row):
    """Token stream of a line as the font sees it: mark names, and the teacher's verdict per token."""
    from shape import glyphs
    _, s, t = row; g = glyphs(s); toks = []
    for i, (name, c, _) in enumerate(g):
        if name.startswith("_") and name.split(".")[0] not in ("_SIL", "_BOS", "_EOS") and not name.startswith("_SUF"): toks.append((name, c))
    ends = [c for _, c in toks[1:]] + [len(s)]
    return [(n, maj(t, c, c + len(s[c:e].rstrip()))) for (n, c), e in zip(toks, ends)]

def tree():
    from sklearn.tree import DecisionTreeClassifier
    from scipy.sparse import csr_matrix
    with mp.Pool(8) as p: L = p.map(observe, load(1), chunksize=200)
    names = ["_BOS", "_EOS"] + sorted({n for l in L for n, _ in l}); ix = {n: i for i, n in enumerate(names)}
    base = lambda n: re.split(r"[~.]", n)[0]; plain = lambda n: n.split(".")[0]
    # Every feature is a set of tokens at one position. Left neighbours show final tags, right ones the hand rules' tags.
    sets = [{i} for i in range(len(names))]
    for f in (base, lambda n: n.split("~")[1].split(".")[0] if "~" in n else None, lambda n: n.split(".")[1] if "." in n else None):
        for v in sorted({f(n) for n in names} - {None}): sets.append({ix[n] for n in names if f(n) == v})
    sets = [set(x) for x in dict.fromkeys(map(frozenset, sets))]
    K = range(-3, 4); F = [(k, st) for k in K for st in sets]
    of = collections.defaultdict(list)
    for j, (k, st) in enumerate(F):
        for i in st: of[(k, i)].append(j)
    # rows
    can = {i for n, i in ix.items() if base(n)[1:] in CENTER and (n.count(".") == 0 or n.endswith(".p"))}
    def final(n, y): return ix.get(plain(n) + ".p" if y else plain(n), ix[n]) if n.split(".")[-1] not in "aci" or "." not in n else ix[n]
    flat = [[ix[n] for n, _ in l] for l in L]; Y = [[int(y) for _, y in l] for l in L]
    train = [i for i in range(len(L)) if i % 10]; test = [i for i in range(len(L)) if i % 10 == 0]
    def rows(ids, left):
        R, y, where = [], [], []
        for q in ids:
            f = [0] * 3 + flat[q] + [1] * 3; l = [0] * 3 + [final(names[i], v) if i in can else i for i, v in zip(flat[q], left[q])]
            for c in range(len(flat[q])):
                if flat[q][c] in can: R.append(l[c:c + 3] + f[c + 3:c + 7]); y.append(Y[q][c]); where.append((q, c))
        ind = []; ptr = [0]
        for r in R:
            for k, i in zip(K, r): ind += of[(k, i)]
            ptr.append(len(ind))
        return csr_matrix((np.ones(len(ind), np.float32), ind, ptr), (len(R), len(F))), np.array(y), where
    left = Y
    for rnd in range(3):   # retrain with the student's own left context so it learns to live with its mistakes
        X, y, where = rows(train, left)
        clf = DecisionTreeClassifier(max_leaf_nodes=MAXLEAF, min_samples_leaf=8, random_state=0).fit(X, y)
        pr = clf.predict_proba(X)[:, 1] > .5; left = [list(v) for v in Y]
        for (q, c), v in zip(where, pr): left[q][c] = int(v)
        print("round", rnd, "rows", len(y), "agreement", round((pr == y).mean(), 4), "leaves", clf.get_n_leaves(), flush=True)
    X, y, wh = rows(test, Y); h = np.array([names[flat[a][b]].endswith(".p") for a, b in wh]); print(f"hand rules vs teacher: recall {(h & (y == 1)).sum() / y.sum():.3f} precision {(h & (y == 1)).sum() / h.sum():.3f}")
    q = clf.predict_proba(X)[:, 1]
    for th in (.4, .5, .6, .7): v = q > th; print(f"held-out vs teacher @{th}: recall {(v & (y == 1)).sum() / y.sum():.3f} precision {(v & (y == 1)).sum() / v.sum():.3f}")
    json.dump(dict(names=names, sets=[sorted(s) for s in sets], K=list(K), can=sorted(can), left=clf.tree_.children_left.tolist(), right=clf.tree_.children_right.tolist(),
              feature=clf.tree_.feature.tolist(), p=[float(v[0][1] / v[0].sum()) for v in clf.tree_.value]), open(ROOT / "distill/tree.json", "w"))
    compile_rules()

def compile_rules(add=ADD, drop=DROP):
    T = json.load(open(ROOT / "distill/tree.json")); names, K = T["names"], T["K"]; U = frozenset(range(len(names))); ns = len(T["sets"]); sets = [frozenset(s) for s in T["sets"]]
    tagged = frozenset(i for i in T["can"] if names[i].endswith(".p")); clean = frozenset(T["can"]) - tagged; rules = []
    def verdicts(n):
        if T["left"][n] < 0: return {1 if T["p"][n] >= add else -1 if T["p"][n] <= drop else 0}
        return verdicts(T["left"][n]) | verdicts(T["right"][n])
    def walk(n, at):
        if any(not v for v in at.values()): return
        v = verdicts(n)
        if len(v) == 1:
            v = v.pop(); me = at.get(0, U) & (clean if v == 1 else tagged)
            if v and me: rules.append({"on": v == 1, "at": {str(k): sorted(x) for k, x in {**at, 0: me}.items() if x != U}})
            return
        j = T["feature"][n]; k, st = K[j // ns], sets[j % ns]; cur = at.get(k, U)
        walk(T["left"][n], {**at, k: cur - st}); walk(T["right"][n], {**at, k: cur & st})
    walk(0, {0: frozenset(T["can"])})
    pathlib.Path(sys.argv[4] if sys.argv[1] == "compile" and len(sys.argv) > 4 else ROOT / "src/student.json").write_text(json.dumps({"tokens": names, "rules": rules})); print(len(rules), "rules", sum(r["on"] for r in rules), "add")
if __name__ == "__main__":
    if sys.argv[1] == "compile": compile_rules(float(sys.argv[2]), float(sys.argv[3]))
    else: dict(words=words, tree=tree)[sys.argv[1]]()
