"""Scores the font on Nemotron-PII (nvidia/Nemotron-PII, CC BY 4.0), word by word.

nemotron.py prep DIR           reads DIR/train.parquet and DIR/test.parquet, writes train.json, test.json and extra.jsonl (tagger training lines)
nemotron.py label DIR          adds Privacy Filter's answers (needs distill/requirements.txt)
nemotron.py dev|test DIR [n]   scores; n prints that many misses and false hits per type

Found:  labelled words the font underlined in any colour.  Agreed: underlined words that are labelled at all.
Right:  underlined words whose colour matches.  City, state, postcode, country, time and user name are not scored against the true labels.
"""
import sys, json, re, ast, random, collections, pathlib, multiprocessing as mp
ROOT = pathlib.Path(__file__).parent.parent; sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "distill")]
NAME = dict(e="email", t="phone", s="secret", d="date", i="account/id", a="address", p="person", u="url")
MAP = dict(street_address="a", first_name="p", last_name="p", email="e", phone_number="t", fax_number="t", date="d", date_time="d", date_of_birth="d", url="u",
           password="s", api_key="s", pin="s", cvv="s", http_cookie="s")
MAP |= dict.fromkeys("account_number customer_id employee_id credit_debit_card ssn bank_routing_number medical_record_number health_plan_beneficiary_number certificate_license_number license_plate vehicle_identifier biometric_identifier tax_id swift_bic unique_id ipv4 ipv6 mac_address device_identifier".split(), "i")
MAP |= dict.fromkeys("city state county postcode country coordinate time user_name".split(), "?")

def lines(row, labels, longest):
    t = row["text"]; lab = ["-"] * len(t); i = 0
    for x in ast.literal_eval(row["spans"]) if isinstance(row["spans"], str) else row["spans"]:
        if c := labels.get(x["label"]): lab[x["start"]:x["end"]] = c * (x["end"] - x["start"])
    for l in t.split("\n"):
        yield l, "".join(lab[i:i + len(l)]); i += len(l) + 1

def rows(d, split, seed):
    import pyarrow.parquet as pq
    r = pq.read_table(d / f"{split}.parquet", columns=["text", "spans"]).to_pylist(); random.Random(seed).shuffle(r); return r

def prep(d):
    held = set()
    for split, want in (("train", 6000), ("test", 11000)):
        out = {}
        for r in rows(d, split, 7):
            for l, g in lines(r, MAP, 600):
                if 4 <= len(l) <= 600: out.setdefault(l, g)
            if len(out) >= want: break
        out = list(out.items())[:want]; held |= {l for l, _ in out}; (d / f"{split}.json").write_text(json.dumps(out)); print(split, len(out))
    out = {}
    for r in rows(d, "train", 8):
        for l, g in lines(r, dict(first_name="p", last_name="p"), 400):
            if 4 <= len(l) <= 400 and l not in held: out.setdefault(l, re.sub(r"(?<=p)-(?=p)", "p", g) if "p-p" in g else g)
        if len(out) >= 20000: break
    (d / "extra.jsonl").write_text("".join(json.dumps(["en", l, g]) + "\n" for l, g in out.items())); print("extra", len(out))

def label(d):
    import teacher
    for split in ("train", "test"):
        (d / f"{split}-pf.json").write_text(json.dumps(teacher.label([l for l, _ in json.loads((d / f"{split}.json").read_text())], 20000)))

def go(chunk):
    from shape import tags
    return [tags(s) for s, _ in chunk]

top = lambda t, m: collections.Counter(t[m.start():m.end()]).most_common(1)[0][0]
def table(truth, font, name, n=0):
    found, total, hit, right = (collections.Counter() for _ in range(4)); miss, bad = collections.defaultdict(list), collections.defaultdict(list)
    for (s, t), g in zip(truth, font):
        for m in re.finditer(r"\w+", s):
            a, b = top(t, m), top(g, m); show = f"{s[max(0, m.start() - 30):m.start()]}[[{m.group()}]]{s[m.end():m.end() + 15]}"
            if a in NAME:
                total[a] += 1; found[a] += b != "-"
                if b == "-": miss[a].append(show)
            if b != "-" and a != "?":
                ok = a in "et" if b == "c" else a == b; hit[b] += 1; right[b] += ok; right["any"] += a != "-"
                if not ok: bad[b].append(show)
    print(f"{name}: found {sum(found.values()) / sum(total.values()):.1%}, agreed {right['any'] / sum(hit.values()):.1%}")
    print("   found", *(f"{NAME[c]} {found[c] / max(1, total[c]):.0%}" for c in NAME)); print("   right", *(f"{c} {right[c] / max(1, hit[c]):.0%}" for c in "csdiapu"))
    for lab, x in (("MISS", miss), ("FALSE", bad)):
        for c in x if n else (): print(lab, c, len(x[c]), *random.Random(0).sample(x[c], min(n, len(x[c]))), sep="\n     ")

if __name__ == "__main__":
    cmd, d = sys.argv[1], pathlib.Path(sys.argv[2])
    if cmd in ("prep", "label"): sys.exit(dict(prep=prep, label=label)[cmd](d))
    split = dict(dev="train", test="test")[cmd]; T = json.loads((d / f"{split}.json").read_text()); F = [None] * len(T); n = int(sys.argv[3]) if len(sys.argv) > 3 else 0
    with mp.Pool(8) as p:
        for i, r in enumerate(p.map(go, [T[i::8] for i in range(8)])): F[i::8] = r
    table(T, F, "font vs true labels", n)
    if (pf := d / f"{split}-pf.json").exists():
        L = [s for s, _ in T]; P = ["".join(("e" if "@" in s[max(0, i - 40):i + 40] else "t") if c == "c" else c for i, c in enumerate(t)) for s, t in zip(L, json.loads(pf.read_text()))]
        table(T, P, "Privacy Filter vs true labels"); table(list(zip(L, P)), F, "font vs Privacy Filter")
