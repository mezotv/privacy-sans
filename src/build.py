"""Privacy Sans: compiles a PII tagger into OpenType GSUB lookups.

Nothing here runs at display time. The output is a plain TTF/WOFF2 whose shaping
rules do the work, in this order:

  1. Character patterns   email, phone, IBAN, card, SSN ...  -> underlined glyphs
  2. Tokenise             every word/number/punctuation gets one zero-width MARK glyph
                          in front of it, whose identity is the token class
  3. Classify             lexicon + word shape + suffix ("-straße") choose the class
  4. Tag                  context rules over the mark stream only. Lookup flags make the
                          shaper skip all letters, so a rule spans words of any length
  5. Paint                letters copy the tag of their mark by becoming COLR glyphs
"""
import os, sys
if os.environ.get("PYTHONHASHSEED") != "0":   # set order decides how tables pack; pin it so builds are reproducible
    os.execve(sys.executable, [sys.executable, *sys.argv], {**os.environ, "PYTHONHASHSEED": "0"})
import itertools, json, os, pathlib, re, sys
from fontTools import subset
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib.tables._g_l_y_f import Glyph
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.colorLib.builder import buildCOLR, buildCPAL
from words import WORDS, EXACT, SUFFIXES
from rules import CLASSES, RULES, LATE

from words import ENDINGS, LEARNED
ROOT = pathlib.Path(__file__).parent.parent
BASIC = CLASSES
LOWER = "LOW FUNC PART CWX GADJ".split()
BUCKETS = set(LEARNED.values())
used = {(c, LEARNED[w]) for (w, _), c in WORDS.items() if w in LEARNED} | {("CAP", b) for b in BUCKETS | set(ENDINGS.values()) - {"m"}} | {("LOW", b) for b in BUCKETS}
VARIANTS = {c: [c] + sorted(f"{c}~{b}" for x, b in used if x == c) for c in BASIC}
CLASSES = [v for c in BASIC for v in VARIANTS[c]]
CATS = {"a": "address", "p": "person", "c": "contact", "i": "identifier", "d": "date", "s": "secret", "u": "url"}
TAGS = "apcid"   # categories the token rules can assign; secrets and URLs are matched by character
LIGHT = {"a": "#E07B00", "p": "#2F5BEA", "c": "#0B8F4D", "i": "#D81E46", "d": "#0E859E", "s": "#9333EA", "u": "#6B7280"}
DARK = {"a": "#FFA83D", "p": "#86A6FF", "c": "#4ADE8C", "i": "#FF7F98", "d": "#4CC9E0", "s": "#C58BFF", "u": "#A9B0BD"}

# ---------------------------------------------------------------- base font
font = TTFont(ROOT / "src/Geist-Regular.ttf")
chars = set(range(0x20, 0x7F)) | set(range(0xA0, 0x180)) | {0x1E9E, 0x2013, 0x2014, 0x2018, 0x2019, 0x201A, 0x201C, 0x201D, 0x201E, 0x2022, 0x2026, 0x20AC, 0x2116, 0x2190, 0x2192, 0x2713, 0x2122}
o = subset.Options(); o.layout_features = ["kern"]; o.glyph_names = True; o.name_IDs = ["*"]; o.notdef_outline = True; o.hinting = False
s = subset.Subsetter(o); s.populate(unicodes=chars); s.subset(font)
cmap = font.getBestCmap()
order = list(font.getGlyphOrder()); BASE = [g for g in cmap.values()]; BASE = list(dict.fromkeys(BASE))
glyf, hmtx = font["glyf"], font["hmtx"]
G = lambda ch: cmap[ord(ch)]
def GS(st): return {cmap[ord(c)] for c in st if ord(c) in cmap}

def empty(): x = Glyph(); x.numberOfContours = 0; return x
def add(name, glyph, adv, lsb=0):
    order.append(name); glyf.glyphs[name] = glyph; hmtx[name] = (adv, lsb)
def alias(name, base):
    if not glyf[base].numberOfContours: return add(name, empty(), *hmtx[base])
    pen = TTGlyphPen({base: None}); pen.addComponent(base, (1, 0, 0, 1, 0, 0)); add(name, pen.glyph(), *hmtx[base])
def rect(name, w, y0, y1, adv, bleed=0):
    pen = TTGlyphPen(None); pen.moveTo((0, y0)); pen.lineTo((0, y1)); pen.lineTo((w + bleed, y1)); pen.lineTo((w + bleed, y0)); pen.closePath()
    add(name, pen.glyph(), adv)

LETTER = {c: cmap[c] for c in cmap if chr(c).isalpha() and c not in (0xAA, 0xBA)}
UP = {g for c, g in LETTER.items() if chr(c).isupper()}
LO = {g for c, g in LETTER.items() if not chr(c).isupper()}
D = GS("0123456789"); L = UP | LO; W = L | D
AUP = GS("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
fin = lambda g: g + ".fin"
FIN = {fin(g) for g in W}
for g in sorted(W): alias(fin(g), g)
JOIN = GS("-–'’/.,:")
for g in sorted(JOIN): alias(g + ".j", g)
J = {g + ".j" for g in JOIN}
APS = set()
for g in sorted(GS("'’")): alias(g + ".ap", g); APS.add(g + ".ap")
SEPS = GS(" -–/.()[]\u00a0")
NP = 8
P = [{f"{g}.p{n}" for g in D | SEPS | GS("+")} for n in range(NP + 1)]
for n in range(NP + 1):
    for g in sorted(D | SEPS | GS("+")): alias(f"{g}.p{n}", g)
E = GS("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789") | L
VIS = {cmap[c] for c in range(0x21, 0x7F)}
# states: end of a secret / ID keyword, first character of its value
KS, KI, KP, KN, K4, VS, VI, VP, VN = "kS", "kI", "kP", "kN", "k4", "vS", "vI", "vP", "vN"
LCH = GS(" \u00a0:=#*|`\"'([{,-<>_/") | GS("abcdefghijklmnopqrstuvwxyz")   # may stand between keyword and value
for k_ in (KS, KI, KP, KN, K4):
    for g in sorted(E | GS(".") | LCH): alias(f"{g}.{k_}", g)
for g in sorted(E): alias(g + ".ws", g)                                      # first letter of a word
for n in range(1, 5):
    for g in sorted(D | GS(".")): alias(f"{g}.o{n}", g)                      # nth number of an IPv4 address
for g in sorted(D): alias(g + ".oc", g)                                      # first digit of a number from 0 to 255
for g in sorted(GS("0123456789abcdefABCDEF:")): alias(g + ".lan", g)          # inside a private IPv6 address
for k_ in (VS, VI, VP, VN):
    for g in sorted(VIS): alias(f"{g}.{k_}", g)
HL = {k: {f"{g}.{k}" for g in BASE} for k in CATS}
ALLHL = set().union(*HL.values())
for k in CATS:
    for g in BASE: alias(f"{g}.{k}", g)
for w in sorted({hmtx[g][0] for g in BASE}):
    rect(f"_ul{w}", w, -215, -140, w, 40); rect(f"_bar{w}", w, -170, 880, w, 60)
SUFM = ["_SUFS", "_SUFW", "_SUFN", "_SUFV", "_SUFF", "_SUFn", "_SUFz", "_SUFm"]; SIL = ["_SIL"]
for c in CLASSES:
    for k in ["", *TAGS]: add(f"_{c}{'.' + k if k else ''}", empty(), 0)
for m in SUFM + SIL: add(m, empty(), 0)
EDGE = ["_BOS", "_EOS"]
for m in EDGE: add(m, empty(), 0)
LOUD = set(EDGE) | {f"_{c}{'.' + k if k else ''}" for c in CLASSES for k in ["", *TAGS]}
MARKS = LOUD | set(SUFM) | set(SIL)
gid = {}

# ---------------------------------------------------------------- GSUB helpers
lookups, top = [], []
def cov(gs, cls=ot.Coverage):
    c = cls(); c.glyphs = sorted(gs, key=gid.__getitem__); return c
def new(typ, subs, flag=0, mfs=None, feature="calt"):
    lk = ot.Lookup(); lk.LookupType = typ; lk.LookupFlag = flag; lk.SubTable = subs; lk.SubTableCount = len(subs)
    if mfs is not None: lk.MarkFilteringSet = mfs; lk.LookupFlag |= 0x10
    lookups.append(lk)
    if feature: top.append((feature, len(lookups) - 1))
    return len(lookups) - 1
def single(m, feature=None):
    t = ot.SingleSubst(); t.mapping = dict(m); return new(1, [t], feature=feature)
def multiple(m):
    t = ot.MultipleSubst(); t.mapping = {k: list(v) for k, v in m.items()}; return new(2, [t], feature=None)
def recs(actions):
    out = []
    for i, lk in actions:
        r = ot.SubstLookupRecord(); r.SequenceIndex = i; r.LookupListIndex = lk; out.append(r)
    return out
def ctx(back, inp, look, actions=()):   # back: nearest token first
    t = ot.ChainContextSubst(); t.Format = 3
    t.BacktrackCoverage = [cov(x) for x in back]; t.InputCoverage = [cov(x) for x in inp]; t.LookAheadCoverage = [cov(x) for x in look]
    t.BacktrackGlyphCount, t.InputGlyphCount, t.LookAheadGlyphCount = len(back), len(inp), len(look)
    t.SubstLookupRecord = recs(actions); t.SubstCount = len(t.SubstLookupRecord); return t
def reverse(inp, look, mapping):
    t = ot.ReverseChainSingleSubst(); t.Format = 1; t.Coverage = cov(inp)
    t.BacktrackCoverage = []; t.LookAheadCoverage = [cov(x) for x in look]; t.BacktrackGlyphCount = 0; t.LookAheadGlyphCount = len(look)
    t.Substitute = [mapping[g] for g in t.Coverage.glyphs]; t.GlyphCount = len(t.Substitute); return t

gid.update({g: i for i, g in enumerate(order)})
src_of = lambda k: {**{g: f"{g}.{k}" for g in BASE}, **{fin(g): f"{g}.{k}" for g in W}, **{g + ".j": f"{g}.{k}" for g in JOIN},
                    **{g + ".ap": f"{g}.{k}" for g in GS("'’")}, **{f"{g}.p{n}": f"{g}.{k}" for n in range(NP + 1) for g in D | SEPS | GS("+")},
                    **{g + ".oc": f"{g}.{k}" for g in D}, **{f"{g}.{v}": f"{g}.{k}" for g in VIS for v in (VS, VI, VP, VN)}}
PAINT = {k: single(src_of(k)) for k in CATS}

# ---------------------------------------------------------------- 1. character patterns
anycase = lambda w: [GS(c.lower() + c.upper()) for c in w]
CLOSE = GS(".,;:!?)]}*`'")
def spread(k, body, final=CLOSE):
    """Grow a painted run to the right over body; closing punctuation only joins when more follows."""
    new(6, [ctx([HL[k]], [body - final], [], [(0, PAINT[k])]), *[ctx([HL[k]], [final], [final] * n + [body - final], [(0, PAINT[k])]) for n in (0, 1)]])
# cookies: "name=value; Path=/"
# URLs with a scheme or www.
UCH = VIS - GS('"<>|`*\\')  | L
LOCAL = [anycase("localhost"), anycase("127.") + [D], anycase("0.0.0.0"), anycase("10.") + [D] * 1, anycase("192.168."), anycase("[::1]")] + [anycase("172.") + [GS(a), GS(b), GS(".")] for a, b in (("1", "6789"), ("2", "0123456789"), ("3", "01"))]
new(6, [ctx([E], [E], [])] + [ctx([], [GS("hH")], anycase(w[1:]) + h) for w in ("https://", "http://") for h in LOCAL] + [ctx([], [GS(w[0].lower() + w[0].upper())], anycase(w[1:]) + [E], [(0, PAINT["u"])]) for w in ("https://", "http://", "ftp://", "sftp://", "ssh://", "www.")])
spread("u", UCH)

# Secrets. Well-known key prefixes first, then "password: value" where the value has a digit or symbol.
SCH = VIS - GS('"<>|`,')
new(6, [ctx([SCH], [GS(";")], [GS(" ")] + [GS(x) for x in w], [(0, PAINT["s"])]) for w in ("Path=", "HttpOnly", "Secure;", "Expires=", "Max-Age=", "Domain=", "SameSite=")])
new(8, [reverse(SCH, [HL["s"]], src_of("s"))])
new(6, [ctx([E | GS("-_/")], [E], [])] + [ctx([], [GS(w[0])], [GS(c) for c in w[1:]] + [E | GS("-_")] * n, [(0, PAINT["s"])]) for w, n in
    [("sk-", 12), ("sk_", 10), ("pk_", 10), ("rk_", 10), ("ghp_", 12), ("gho_", 12), ("ghs_", 12), ("github_pat_", 8), ("glpat-", 8), ("xoxb-", 8), ("xoxp-", 8), ("AKIA", 12), ("AIza", 12), ("eyJ", 12), ("npm_", 12), ("hf_", 12), ("api_", 10), ("whsec_", 8)]])
def keywords(words, state):
    """One rule per keyword: word starts are marked first, so no rule needs a guard."""
    ws = single({g: g + ".ws" for g in E}); WS = {g + ".ws" for g in E}; either = lambda st: st | {g + ".ws" for g in st & E} | {f"{g}.{state}" for g in st & E}   # "ssn" inside "ssn no."
    m = single({**{g: f"{g}.{state}" for g in E | GS(".")}, **{g + ".ws": f"{g}.{state}" for g in E}}); subs = []
    new(6, [ctx([E | WS], [E], []), ctx([], [E], [], [(0, ws)])])
    for w in sorted(words, key=len, reverse=True):
        q = [GS(" _-\u00a0") if c == " " else either(GS(c.lower() + c.upper())) for c in w]; q[0] = q[0] & WS
        if w[-1] == "." and w[:-1] in words: subs.append(ctx(q[-3::-1], q[-2:], [], [(0, m), (1, m)]))   # "no." must win over "no"
        else: subs += [ctx(q[-2::-1], [q[-1]], [], [(0, m)])]
    new(6, subs); single({g + ".ws": g for g in E}, "calt")
JOINW = "user guest patient customer employee member client account associated will can now here look looks this in used is of was as to be the would which such like following number value reads ist lautet for at with your my his her their a an set and has been not yet known listed issued id no numbers".split()
def values(state, start, body):
    """Carry the keyword state across "is", ":", "** |" and so on until a value starts."""
    K_ = {f"{g}.{state}" for g in E | GS(".")}; lk = lambda st: {f"{g}.{state}" for g in st & LCH}
    let = GS("abcdefghijklmnopqrstuvwxyz"); punct_ = LCH - let; go = single({g: f"{g}.{state}" for g in LCH}); v = single({g: f"{g}.{start}" for g in VIS})
    subs = [ctx([K_ | lk(LCH)], [punct_], [], [(0, go)])]
    subs += [ctx([lk(punct_)], [GS(w[0])], [GS(c) for c in w[1:]] + [LCH - let], [(0, go)]) for w in sorted(JOINW, key=len, reverse=True)]
    subs += [ctx([lk(let), lk(let | punct_)], [let], [], [(0, go)]), ctx([lk(punct_)], [body], [], [(0, v)])]
    new(6, subs)
    single({f"{g}.{state}": g for g in E | GS(".") | LCH}, "calt")
SECRET = """passwords|pins|cookies|session cookie|password|passwd|passphrase|passcode|pass code|pwd|pin|pin code|api key|apikey|api token|access token|auth token|bearer|secret|secret key|client secret|private key|access key|token|cvv|cvc|cvv code|security code|otp|cookie|passwort|kennwort|zugangscode|geheimzahl|tan|temporary password|verification code|confirmation code|access code"""
keywords(SECRET.split("|"), KS); values(KS, VS, E | GS("!@$%^&~+"))
v_ = {f"{g}.vS" for g in VIS}; strong = D | (SCH & GS("!@#$%^&=~+?")) ; notyet = SCH - strong
new(6, [ctx([], [{f"{g}.vS" for g in strong}], [SCH, SCH], [(0, PAINT["s"])])] + [ctx([], [v_], [notyet] * n + [strong] + [SCH] * max(0, 1 - n), [(0, PAINT["s"])]) for n in range(0, 24)])
new(6, [ctx([], [{f"{g}.vS" for g in VIS}], [], [(0, single({f"{g}.vS": g for g in VIS}))])])
new(6, [ctx([HL["s"]], [SCH - CLOSE], [], [(0, PAINT["s"])]), ctx([HL["s"]], [GS("!?")], [], [(0, PAINT["s"])]), *[ctx([HL["s"]], [CLOSE], [CLOSE] * n + [SCH - CLOSE], [(0, PAINT["s"])]) for n in (0, 1)],
        # cookie attributes
        ctx([HL["s"]], [GS(",")], [GS(" "), D, D, GS(" "), UP, LO, LO, GS(" "), D, D, D, D], [(0, PAINT["s"])]),
        *[ctx([{f"{g}.s" for g in p_}], [GS(q_)], z_, [(0, PAINT["s"])]) for p_, q_, z_ in ((GS(","), " ", [D, D, GS(" "), UP, LO, LO]), (D, " ", [UP, LO, LO, GS(" "), D, D, D, D]), (LO, " ", [D, D, D, D, GS(" "), D, D, GS(":")]), (D, " ", [D, D, GS(":"), D, D, GS(":")]), (D, " ", [GS("G"), GS("M"), GS("T")]))],
        *[c for w in ("Path", "Http", "Secu", "Same", "Expi", "Max-", "Doma") for c in (ctx([HL["s"]], [GS(";")], [GS(" ")] + [GS(x) | {G(x) + ".s"} for x in w], [(0, PAINT["s"])]), ctx([{G(";") + ".s"}], [GS(" ")], [GS(x) | {G(x) + ".s"} for x in w], [(0, PAINT["s"])]))]])

# Identifiers named by a keyword: "Account number: C92861457"
IDS = [f"{a} {b}" for a in "account|customer|client|employee|staff|member|membership|patient|record|medical record|routing|policy|beneficiary|license|licence|certificate|passport|tax|card|case|order|transaction|reference|tracking|claim|user|device|vehicle|badge|student|driver|insurance|invoice|unique|biometric|registration|plate|identification|identity".split("|") for b in "number|no|no.|id|identifier|id number".split("|")]
IDS += "mrn|vin|ein|tin|itin|iban|bic|swift|swift code|swift bic|bic code|license plate|licence plate|plate|routing|credit card|debit card|credit debit card|imei|kundennummer|kontonummer|steuernummer|ust id|ust idnr.|ust idnr|personalnummer|ausweisnummer|versicherungsnummer|rechnungsnummer|bestellnummer|vertragsnummer|mitgliedsnummer|kennzeichen|vat id|vat number".split("|")
ICH = GS("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_/"); IST = ICH - GS("-_/")

PLATE = "license plate|licence plate|plate number|license plate number|licence plate number|number plate|registration plate|plate|kennzeichen|beneficiary number|credit card|debit card|credit debit card|credit card number|card number|debit card number".split("|")
IDS = [w for w in IDS if w not in PLATE]
w_ = {f"{g}.vI" for g in VIS}; wd = {f"{g}.vI" for g in D}
keywords(PLATE, KP); values(KP, VP, IST); XS = AUP | D; vp = {f"{g}.vP" for g in VIS}; vpx = {f"{g}.vP" for g in XS}
# National numbers. Masked US ones need no label: "***-**-8145"
MASK = GS("*#•xX"); num = lambda q: [{"d": D, " ": GS(" \u00a0"), "-": GS("-–. \u00a0"), "m": MASK, "*": GS("*•")}[c] for c in q]
whole = lambda q: [ctx([], q, [W]), ctx([], q, [GS("-."), D]), ctx([], q, [], [(i, PAINT["i"]) for i in range(len(q))])]
new(6, [ctx([W | MASK | GS("-")], [MASK], [])] + [c for q in ("mmm-mm-dddd", "*****dddd") for c in whole(num(q))])
# the last four digits, only where the text says that is what they are
LAST = [f"{n} of {y}{z}" for n in ("four", "4", "digits") for y in ("", "my ", "your ", "the ", "their ") for z in ("ssn", "social security number")]
LAST += [f"{z} {y}" for z in ("ssn", "security number") for y in ("ending", "ends", "last four", "last 4", "(last four", "(last 4")]
keywords(LAST, K4); k4 = {f"{g}.k4" for g in E}
AFTER = [[GS(c) for c in reversed(x)] + [k4] for x in (" ", ": ", ":", " is ", " are ", " = ", " in ", " with ", " digits ", " digits: ", " digits): ", "): ", ") ", ") is ")]
new(6, [ctx(b, [D] * 4, [W]) for b in AFTER] + [ctx(b, [D] * 4, [], [(i, PAINT["i"]) for i in range(4)]) for b in AFTER])
single({f"{g}.k4": g for g in E | GS(".")}, "calt")
# spaced ones only after a label: US 536 22 8145, German tax ID 12 345 678 901, Austrian 1237 010180
keywords("ssn|ssn no|ssn no.|social security number|social security no|social security no.|social security|sozialversicherungsnummer|sozialversicherungsnr|sozialversicherungsnr.|rentenversicherungsnummer|sv nummer|sv nr|sv nr.|svnr|svnr.|rv nummer|steuer id|steuer idnr|steuer idnr.|steueridentifikationsnummer|steuerliche identifikationsnummer".split("|"), KN); values(KN, VN, IST)
new(6, [c for q in ("ddd-dd-dddd", "dd ddd ddd ddd", "dddd dddddd", "dddd dd dd dd") for c in whole([{f"{g}.vN" for g in D}] + num(q)[1:])])
keywords(IDS, KI); values(KI, VI, IST)
YMD = [D, D, D, GS("-/"), D, D, GS("-/")]; hyph = GS("-")
PL = [[a, b, c] for a in range(1, 5) for b in range(1, 5) for c in (3, 2, 1, 0)]
new(6, [ctx([], [vpx], [XS] * (a - 1) + [GS(" \u00a0")] + [XS] * b + ([GS(" \u00a0")] + [XS] * c if c else []) + [end], [(i, PAINT["i"]) for i in range(1)]) for a, b, c in PL for end in [set(BASE) - W]]
    + [ctx([], [vpx], [XS] * (a - 1) + [GS(" \u00a0")] + [XS] * b + ([GS(" \u00a0")] + [XS] * c if c else []), [(0, PAINT["i"])]) for a, b, c in ((3, 3, 0), (3, 4, 0), (4, 3, 0), (2, 2, 3), (3, 2, 2), (3, 3, 3), (4, 4, 0))]
    + [ctx([{f"{g}.i" for g in XS}], [GS(" \u00a0")], [XS] * 2, [(0, PAINT["i"])])]
    + [ctx([{f"{g}.i" for g in XS}], [GS(" \u00a0")], [XS] + [set(BASE) - W], [(0, PAINT["i"])])]
    + [ctx([{f"{g}.i" for g in GS(" \u00a0") | XS}], [XS], [], [(0, PAINT["i"])])]
    + [ctx([], [vp], [], [(0, single({f"{g}.vP": f"{g}.vI" for g in VIS}))])])
new(6, [ctx([], [{f"{g}.vN" for g in VIS}], [], [(0, single({f"{g}.vN": f"{g}.vI" for g in VIS}))])])   # anything else is treated like other IDs
new(6, [ctx([], [wd], [D, D, D, hyph, D, D, hyph, D, D, D], [(0, PAINT["i"])]), ctx([], [wd], YMD, []), ctx([], [wd], [D, D, hyph, D, D, D, hyph, D, D, D, D], []),   # dates and phone numbers
        ctx([], [wd], [ICH] * 4, [(0, PAINT["i"])])] + [ctx([], [w_], [ICH] * n + [D] + [ICH] * max(0, 3 - n), [(0, PAINT["i"])]) for n in range(0, 16)])
new(6, [ctx([], [w_], [], [(0, single({f"{g}.vI": g for g in VIS}))])])
new(6, [ctx([HL["i"]], [IST], [], [(0, PAINT["i"])]), ctx([HL["i"]], [GS("-_/")], [IST], [(0, PAINT["i"])])])

# IDs that need no keyword: "BIO-5731629480", vehicle numbers
new(6, [ctx([W | GS("-_/")], [W], [])] + [ctx([], [AUP], [AUP] * n + [hyph] + [D] * 6, [(0, PAINT["i"])]) for n in (1, 2, 3)] + [ctx([], [XS], [XS] * 12 + [D] * 4 + [e_], [(0, PAINT["i"])]) for e_ in [set(BASE) - W]] + [ctx([], [XS], [XS] * 17, []), ctx([], [XS], [XS] * 12 + [D] * 4, [(0, PAINT["i"])])])
new(6, [ctx([HL["i"]], [IST], [], [(0, PAINT["i"])]), ctx([HL["i"]], [GS("-_/")], [IST], [(0, PAINT["i"])])])

# IPv6 and MAC addresses: hex groups with at least three colons. UUIDs and long hashes.
HEX = GS("0123456789abcdefABCDEF"); CO = GS(":")
lan = single({g: g + ".lan" for g in HEX | CO}); H4 = [GS("fF"), GS("cCdD"), HEX, HEX, CO]   # fe80::/10 and fc00::/7 are private
new(6, [ctx([{g + ".lan" for g in HEX | CO}], [HEX | CO], [], [(0, lan)]), ctx([E | CO], [HEX], []), ctx([], [GS("fF")], [GS("eE"), GS("89abAB"), HEX, CO], [(0, lan)]), ctx([], H4[:1], H4[1:], [(0, lan)])])
new(6, [ctx([HEX], [CO], [HEX] * a + [CO] + [HEX] * b + [CO], [(0, PAINT["i"])]) for a in range(1, 5) for b in range(0, 5)] + [ctx([HEX], [CO], [CO] + [HEX] * b + [CO], [(0, PAINT["i"])]) for b in range(1, 5)])
new(6, [ctx([HL["i"]], [HEX], [], [(0, PAINT["i"])]), ctx([HL["i"]], [CO], [HEX | CO], [(0, PAINT["i"])])]); new(8, [reverse(HEX | CO, [{f"{g}.i" for g in HEX | CO}], src_of("i"))])
new(6, [ctx([E], [E], []), ctx([], [HEX], [HEX] * 7 + [hyph] + [HEX] * 4 + [hyph] + [HEX] * 4 + [hyph], [(0, PAINT["i"])]), ctx([], [HEX], [HEX] * 31, [(0, PAINT["i"])])])
new(6, [ctx([HL["i"]], [HEX], [], [(0, PAINT["i"])]), ctx([HL["i"]], [hyph], [HEX], [(0, PAINT["i"])])])

single({g + ".lan": g for g in HEX | CO}, "calt")

# ISO timestamps; plain dates are tokens
iso = [D] * 4 + [GS("-")] + [D] * 2 + [GS("-")] + [D] * 2 + [GS("T")] + [D] * 2 + [CO] + [D] * 2
new(6, [ctx([E | GS("-")], [D], []), ctx([], iso, [], [(i, PAINT["d"]) for i in range(len(iso))])])
sl_ = GS("/"); us = [D, D, sl_, D, D, sl_, D, D, D, D]
new(6, [ctx([E | GS("/")], [D], []), ctx([], us + [GS("-–")] + us, [], [(i, PAINT["d"]) for i in range(21)]),
        ctx([], [GS("12"), GS("90"), D, D, GS("01"), D, GS("0123"), D], [W], []), ctx([], [GS("12"), GS("90"), D, D, GS("01"), D, GS("0123"), D], [], [(i, PAINT["d"]) for i in range(8)])])
new(6, [ctx([HL["d"]], [D | GS("Z")], [], [(0, PAINT["d"])]), ctx([HL["d"]], [GS(":.+-")], [D], [(0, PAINT["d"])])])

el, dm = E | GS("._%+-"), E | GS(".-")
new(6, [ctx([el], [GS("@")], [dm] * n + [GS(".")] + [L] * 2, [(0, PAINT["c"])]) for n in range(1, 31)])
new(6, [ctx([HL["c"]], [E], [], [(0, PAINT["c"])]), ctx([HL["c"]], [GS(".-")], [E], [(0, PAINT["c"])])])
new(8, [reverse(el, [HL["c"]], src_of("c"))])
# "info(at)firma.de", "dpo[at]github[dot]com"
o_, c_ = GS("[({"), GS("])}"); at_ = [o_, GS("aA"), GS("tT"), c_]; dot_ = [o_, GS("dD"), GS("oO"), GS("tT"), c_]
new(6, [ctx([el], [o_], at_[1:] + [E | GS("-")] * n + d + [L] * 2, [(0, PAINT["c"])]) for n in range(1, 25) for d in ([GS(".")], dot_)]
    + [ctx([el], [GS(" ")], at_ + [GS(" ")] + [E | GS("-")] * n + [GS(".")] + [L] * 2, [(0, PAINT["c"])]) for n in range(1, 25)])
new(6, [ctx([HL["c"]], [E | c_], [], [(0, PAINT["c"])]), ctx([HL["c"]], [GS(".-")], [E], [(0, PAINT["c"])]), ctx([HL["c"]], [o_], dot_[1:] + [L], [(0, PAINT["c"])]), ctx([HL["c"]], [o_], at_[1:], [(0, PAINT["c"])]),
        ctx([{g + ".c" for g in GS("tT")}, {g + ".c" for g in c_}], [GS(" ")], [E], [(0, PAINT["c"])])])
new(8, [reverse(el, [HL["c"]], src_of("c"))])
# bare domains
lab = E | GS("-")
new(6, [x for t in "com org net edu gov io ai app dev de ch uk eu info biz tv nl fr co".split() for x in (ctx([E], [GS(".")], [GS(c) for c in t] + [E | GS("-@")], []), ctx([E], [GS(".")], [GS(c) for c in t], [(0, PAINT["u"])]))])
spread("u", UCH); new(8, [reverse(lab | GS("."), [HL["u"]], src_of("u"))])

SP = GS(" -\u00a0"); PSEP = GS("-. \u00a0"); X = AUP | D
def pats(k, seqs, guard, tail):
    intl = [ctx([PSEP] + [D] * n + [GS("+")], [D | GS("(")], []) for n in (2, 3)] + [ctx([PSEP, GS(")"), GS("0"), GS("(")], [D], [])] if k == "c" else []   # the counter below takes "+44 808 ..."
    subs = [*intl, ctx([guard | ALLHL], [D | AUP | GS("(")], []), ctx([GS("-./"), D], [D | AUP], [])]
    for q in seqs:
        subs.append(ctx([], q, [tail])); subs.append(ctx([], q, [GS("-."), D]))
        subs.append(ctx([], q, [], [(i, PAINT[k]) for i in range(len(q))]))
    new(6, subs)
def spell(t):
    m = {"d": D, "A": AUP, "x": X, "_": SP, "-": GS("-–"), "~": PSEP, " ": GS(" \u00a0"), ".": GS("."), "(": GS("("), ")": GS(")"), "1": GS("1"), "3": GS("3"), "7": GS("47"), ":": GS(":"), "+": GS("+"), "/": GS("/"), "0": GS("0")}
    return [m[c] for c in t]
iban = ["AAdd ddddd ddddd ddddddddddd dd", "AAdd ddddd ddddd xxxxxxxxxxx dd"] + ["AAdd" + sep + (("xxxx" + sep) * n) + "x" * r for sep in (" ",) for n in range(7, 2, -1) for r in (4, 3, 2, 1)] + ["AAdd" + "x" * n for n in range(30, 10, -1)]
pats("i", map(spell, iban), W, W)
pats("i", map(spell, ["dddd_dddd_dddd_dddd", "d" * 16, "37dd_dddddd_ddddd".replace("37dd", "37dd"), "37" + "d" * 13, "ddd-dd-dddd", "AA dd dd dd A", "AAddddddA", "dd_dddddd_A_ddd", "dd dd dd dd A ddd", "dddd_dddddd_dddd", "dddd_dddddd_ddddd"]), W, W)
# IPv4: four numbers from 0 to 255. Loopback, private, link-local and mask addresses say nothing about a person and stay clean.
OC = {g + ".oc" for g in D}; oc = lambda t: {g + ".oc" for g in GS(t)}; dot = GS("."); mark = single({g: g + ".oc" for g in D})
new(6, [ctx([D | OC], [D], []), ctx([], [D], [D] * 3, [])] + [ctx([], [q[0]], q[1:], [(0, mark)]) for q in ([GS("1"), D, D], [GS("2"), GS("01234"), D], [GS("2"), GS("5"), GS("012345")])]
    + [ctx([], [D], [D, D], []), ctx([], [GS("123456789")], [D], [(0, mark)]), ctx([], [D], [D], []), ctx([], [D], [], [(0, mark)])])
LAN = [[oc("1"), GS("2"), GS("7"), dot], [oc("0"), dot], [oc("1"), GS("0"), dot], [oc("2"), GS("5"), GS("5"), dot], [oc("1"), GS("9"), GS("2"), dot, oc("1"), GS("6"), GS("8"), dot], [oc("1"), GS("6"), GS("9"), dot, oc("2"), GS("5"), GS("4"), dot]]
LAN += [[oc("1"), GS("7"), GS("2"), dot, oc(a), GS(b), dot] for a, b in (("1", "6789"), ("2", "0123456789"), ("3", "01"))]
O4 = [{f"{g}.o{n}" for g in D} for n in range(1, 5)]; od = [{f"{g}.o{n}" for g in dot} for n in range(1, 5)]; anyo = set().union(*O4, *od)
nth = [single({**{g: f"{g}.o{n}" for g in D | dot}, **{g + ".oc": f"{g}.o{n}" for g in D}}) for n in range(1, 5)]
new(6, [x for n in range(4) for x in ([ctx([O4[n]], [D], [], [(0, nth[n])])] + ([ctx([O4[n]], [dot], [OC], [(0, nth[n])]), ctx([od[n]], [OC], [], [(0, nth[n + 1])])] if n < 3 else []))]
    + [ctx([W | OC], [OC], []), ctx([dot, D | OC | HL["i"]], [OC], [])] + [ctx([], q[:1], q[1:]) for q in LAN]
    + [ctx([anyo], [OC], []), ctx([dot, anyo], [OC], []), *[ctx([], [OC], [D] * k + [dot, OC], [(0, nth[0])]) for k in range(3)]])
back4 = {f"{g}.o{n}": f"{g}.i" for g in D | dot for n in range(1, 5)}
new(6, [ctx([], [O4[3]], [W | O4[3]]), ctx([], [O4[3]], [dot, D | OC]), ctx([], [O4[3]], [], [(0, single(back4))])])
new(8, [reverse(anyo, [HL["i"] & {f"{g}.i" for g in D | dot}], back4)])
single({f"{g}.o{n}": g for g in D | dot for n in range(1, 5)}, "calt")
single({g + ".oc": g for g in D}, "calt")
pats("c", map(spell, ["1~(ddd) ddd~dddd", "1~ddd~ddd~dddd", "+1~ddd~ddd~dddd", "+1~(ddd) ddd~dddd", "+1dddddddddd", "(ddd) ddd~dddd", "(ddd)ddd~dddd", "(ddd)~ddd~dddd", "ddd~ddd~dddd"]), W, W)

# German switchboards, too short for the counter: "040 3007-0", "0228 - 181 0"
pats("c", [spell("0" + "d" * (a - 1) + s + m + e) for a, ms in ((3, ("ddd", "dddd", "dd dd")), (4, ("dd", "ddd")), (5, ("dd",))) for m in ms
           for s, es in ((" ", ("-d",)), ("/", ("-d",)), (" / ", ("-d", " - d", " d")), (" - ", ("-d", " - d", " d"))) for e in es], W, W)

# Phones with free grouping: a digit counter whose state is carried in the glyphs.
pn = lambda n: single({g: f"{g}.p{n}" for g in D | SEPS | GS("+")})
SET = [pn(n) for n in range(NP + 1)]
date = [ctx([], [D], [D, s, D, D, s]) for s in (GS("."), GS("/"), GS("-"))]
PH = GS("0123456789")
lk = [ctx([W | GS(".,:/-+€$£")], [GS("0(")], []), *date, ctx([], [GS("0")], [GS(".,:")]),
      ctx([], [GS("+")], [D], [(0, SET[1])]), ctx([], [GS("+")], [GS("("), D], [(0, SET[1])]), ctx([], [GS("+")], [GS(" "), D, D, GS(" ")], [(0, SET[1])]),
      ctx([], [GS("(")], [GS("0")], [(0, SET[0])]), ctx([], [GS("0")], [D | SEPS], [(0, SET[1])])]
for n in range(NP + 1):
    act = SET[n + 1] if n < NP else PAINT["c"]
    lk.insert(0, ctx([P[n]], [D], [], [(0, act)]))
    for t in ([D], [GS(" (-)/[]"), D], [GS(" (-)/[]"), GS(" (-)/[]"), D]): lk.insert(0, ctx([P[n]], [SEPS], t, [(0, SET[n])]))
pc = {f"{g}.c" for g in D | SEPS}
lk[:0] = [ctx([pc], [D], [], [(0, PAINT["c"])]), ctx([pc], [SEPS], [D], [(0, PAINT["c"])]), ctx([pc], [GS(" ")], [GS("-/"), D], [(0, PAINT["c"])]), ctx([pc], [GS(" ")], [GS("-/"), GS(" "), D], [(0, PAINT["c"])]), ctx([pc], [GS("-/")], [GS(" "), D], [(0, PAINT["c"])])]
new(6, lk)
allp = set().union(*P)
new(8, [reverse(allp, [pc], src_of("c"))])
single({f"{g}.p{n}": g for n in range(NP + 1) for g in D | SEPS | GS("+")}, "calt")

# ---------------------------------------------------------------- 2. tokens
toj = single({g: g + ".j" for g in JOIN}); tos = single({g: g + ".ap" for g in GS("'’")}); tofin = single({g: fin(g) for g in W})
ap = GS("'’")
SPACE = GS(" \u00a0")
new(6, [ctx([L], [ap], [GS("sS"), L], [(0, toj)]), ctx([L], [ap], [GS("sS")], [(0, tos)]), ctx([L], [ap], [L], [(0, toj)]), ctx([GS("s")], [ap], [SPACE, UP], [(0, tos)]),
        ctx([L], [GS("-–")], [L], [(0, toj)]), ctx([L], [GS(".")], [GS("-"), L], [(0, toj)]), ctx([{G(".") + ".j"}], [GS("-")], [L], [(0, toj)]),
        ctx([D], [GS("-–/.,:")], [D], [(0, toj)]), ctx([D], [GS("-–/")], [UP], [(0, toj)])])
new(6, [ctx([], [W], [W | J]), ctx([], [W], [], [(0, tofin)])])

mark = {c: None for c in CLASSES}
def ins(c):
    if mark[c] is None: mark[c] = multiple({g: ["_" + c, g] for g in list(BASE) + sorted(FIN | J | ALLHL)})
    return mark[c]
INNER = W | FIN | J | APS | MARKS
anyf = lambda st: st | {fin(g) for g in st}
guard = lambda: ctx([INNER], [W | FIN], [])

folded = {}
for c, g in sorted(LETTER.items()): folded.setdefault(chr(c).lower(), set()).add(g)
if "ß" in folded and 0x1E9E in cmap: folded["ß"].add(cmap[0x1E9E])
fcls = {}
for i, (ch, gs) in enumerate(sorted(folded.items())):
    for g in gs: fcls.setdefault(g, 2 * i + 1); fcls.setdefault(fin(g), 2 * i + 2)
chcls = {ch: 2 * i + 1 for i, ch in enumerate(sorted(folded))}
HY = max(fcls.values()) + 1; AP = HY + 1
for g in GS("-–"): fcls[g + ".j"] = HY
for g in ap: fcls[g + ".j"] = AP
def encode(w):
    out = []
    for i, ch in enumerate(w.lower()):
        if ch == "-": out.append(HY)
        elif ch in "'’": out.append(AP)
        elif ch in chcls: out.append(chcls[ch] + (1 if i == len(w) - 1 else 0))
        else: return None
    return out
def cdef(klass, d): c = klass(); c.classDefs = dict(d); return c
def wordtables(entries, caps, back=None):
    """entries: [(encoded word, lookup)], one ChainContext format 2 subtable per chunk."""
    subs, by = [], {}
    for enc, lk in entries: by.setdefault(enc[0], []).append((enc[1:], lk))
    pool = [g for g in fcls if (not caps or g.removesuffix(".fin") in UP)]
    for c0 in sorted(by):
        gl = [g for g in pool if fcls[g] == c0]
        if not gl: continue
        rows = sorted(by[c0], key=lambda r: -len(r[0]) if back else 0)
        for i in range(0, len(rows), 900):
            t = ot.ChainContextSubst(); t.Format = 2; t.Coverage = cov(gl)
            t.BacktrackClassDef = cdef(ot.BacktrackClassDef, {g: 1 for g in back} if back else {}); t.InputClassDef = cdef(ot.InputClassDef, {g: 1 for g in gl})
            t.LookAheadClassDef = cdef(ot.LookAheadClassDef, fcls); st = ot.ChainSubClassSet(); st.ChainSubClassRule = []
            for rest, lk in rows[i:i + 900]:
                r = ot.ChainSubClassRule(); r.Backtrack = [1] if back else []; r.BacktrackGlyphCount = len(r.Backtrack); r.Input = []; r.GlyphCount = 1
                r.LookAhead = list(rest); r.LookAheadGlyphCount = len(rest); r.SubstLookupRecord = recs([(0, lk)]); r.SubstCount = 1; st.ChainSubClassRule.append(r)
            st.ChainSubClassRuleCount = len(st.ChainSubClassRule); t.ChainSubClassSet = [None, st]; t.ChainSubClassSetCount = 2; subs.append(t)
    return subs

# ---------------------------------------------------------------- 3. classes
f_ = lambda st: {fin(g) for g in st}
exact = [ctx([], [GS(w[0]) if len(w) > 1 else f_(GS(w))], [GS(c) for c in w[1:-1]] + ([f_(GS(w[-1]))] if len(w) > 1 else []), [(0, ins(c))]) for w, c in EXACT.items()]
new(6, [guard(), *exact])
capsw, anyw, seen = [], [], set()
entries = {k: (f"{c}~{LEARNED[k[0]]}" if k[0] in LEARNED else c) for k, c in WORDS.items()}
for w, b in LEARNED.items():
    if (w, True) not in entries and (w, False) not in entries: entries[(w, True)] = f"CAP~{b}"; entries[(w, False)] = f"LOW~{b}"
for (w, caps), c in entries.items():
    e = encode(w)
    if e and (tuple(e), caps) not in seen: seen.add((tuple(e), caps)); (capsw if caps else anyw).append((e, ins(c)))
new(6, [guard(), ctx([], [f_(UP - GS("NSEW"))], [], [(0, ins("INIT"))]), *wordtables(capsw, True), *wordtables(anyw, False)])

def shape(seq, c): return ctx([], [seq[0]], seq[1:], [(0, ins(c))])
dj, fD, fL, sl = D, f_(D), f_(L), {g + ".j" for g in GS("-–/,")}
dts = {g + ".j" for g in GS("./-")}
num = [shape([D] * n + [fD] if n else [fD], "N3" if n < 3 else ("N4" if n == 3 else "N5")) for n in range(5)]
year = [shape([GS("1"), GS("9"), D, fD], "N4Y"), shape([GS("2"), GS("0"), D, fD], "N4Y")]
ordn = [shape([D] * n + [GS(a), f_(GS(b))], "ORD") for n in (1, 2, 3) for a, b in (("sS", "tT"), ("nN", "dD"), ("rR", "dD"), ("tT", "hH"))]
notnum = [shape([D] * n + [GS(a), f_(GS(b))], "NX") for n in (1, 2, 3) for a, b in (("GTMKgtmk", "Bb"), ("pPaA", "mM"), ("kckm", "mg"))] + [shape([D] * n + [f_(GS("kKmMxX"))], "NX") for n in (1, 2, 3)]
numl = [shape([D] * n + [f_(AUP | GS("abcdefghijklnopqrstuvwyz"))], "N3") for n in (1, 2, 3, 4)]
rng = [shape([D] * a + [sl] + [D] * (b - 1) + [fD], "NR") for a in (1, 2, 3, 4) for b in (1, 2, 3, 4)] + [shape([D] * a + [sl] + [D] * b + [f_(GS("abcdeABCDE"))], "NR") for a in (1, 2, 3) for b in (1, 2, 3)]
rng += [shape([D] * a + [{g + ".j" for g in GS("-–/")}, f_(UP)], "NR") for a in (1, 2, 3, 4)] + [shape([D] * a + sum([[{G("/") + ".j"}] + [D] * b for b in q[:-1]], []) + [{G("/") + ".j"}] + [D] * (q[-1] - 1) + [fD], "NR") for a in (1, 2, 3) for q in itertools.product((1, 2), repeat=2)]
clock = [shape([D] * a + [{G(":") + ".j"}, D] + ([D, {G(":") + ".j"}, D] if b else []) + [fD], "TM") for a in (1, 2) for b in (0, 1)]
zip9 = [shape([D] * 5 + [{G("-") + ".j"}] + [D] * 3 + [fD], "Z9")]
dates = [shape([D] * a + [t] + [D] * b + [t] + [D] * c + [fD], "DATE") for a, b, c in itertools.product((1, 2), (1, 2), (1, 3)) for t in (dts if c == 3 or a == b == 2 else {g + ".j" for g in GS("/")},)] + [shape([D] * 4 + [dts] + [D] * 2 + [dts, D, fD], "DATE")]
A_, I2 = AUP, AUP - GS("CIKMOV")
inw = [D, I2, f_(I2)]
outs = [[A_, D], [A_, D, D], [A_, A_, D], [A_, A_, D, D], [A_, D, A_], [A_, A_, D, A_]]
post = [shape(q + inw, "PC") for q in outs] + [shape([A_, D, D, A_, D, D, fD], "PC")] + [shape(q[:-1] + [f_(q[-1])], "RK" if q == [A_, D, D] else "OUTX") for q in outs] + [shape(inw, "INW"), shape([D] * 4 + [A_, f_(A_)], "PC4")]
post += [shape([D, A_, fD], "CAI")] + [shape([A_, *q[:-1], f_(q[-1])], "EIR") for q in itertools.product((D, A_), repeat=3) if D in q]
new(6, [guard(), *notnum, *post, *ordn, *dates, *clock, *zip9, *rng, *year, *numl, *num])
DOTTED = ins("INIT"); apj = {g + ".j" for g in ap}
new(6, [guard(), *[ctx([], [LO], [LO] * n + [apj, UP | f_(UP)], [(0, ins("CAP"))]) for n in range(4)], ctx([], [f_(UP)], [], [(0, DOTTED)]), shape([A_, f_(A_)], "CC"), *[shape([UP] * n + [D], "NX") for n in range(1, 7)], ctx([], [UP], [], [(0, ins("CAP"))]), ctx([], [LO | f_(LO)], [], [(0, ins("LOW"))]), ctx([], [D | FIN], [], [(0, ins("NX"))])])
SPACE = GS(" \u00a0"); punct = set(BASE) - W - SPACE
new(6, [ctx([INNER - W - FIN - J - APS], [punct], []), ctx([], [GS(",")], [], [(0, ins("COM"))]), ctx([], [GS(".")], [], [(0, ins("DOT"))]), ctx([], [GS("#")], [], [(0, ins("HASH"))]),
        ctx([], [punct], [], [(0, ins("BRK"))]), ctx([ALLHL | MARKS], [ALLHL], []), ctx([], [ALLHL], [], [(0, ins("BRK"))])])

# suffixes: marker inside the word, then promote the word's own mark
sufm = {k: multiple({g: [m, g] for g in L | FIN | {G("-") + ".j", G("–") + ".j"}}) for k, m in (("F", "_SUFF"), ("S", "_SUFS"), ("W", "_SUFW"), ("N", "_SUFN"), ("V", "_SUFV"))}
new(6, [ctx([MARKS], [L], []), *wordtables([(encode(w), sufm[k]) for w, k in SUFFIXES.items()], False, back=L | {g + ".j" for g in GS("-–")})])
SKIPL = 0x02 | 0x04
capish = {"_" + c for c in "CAP CITY VCITY ACITY FN FN2 FNA FC SN SC CW LOW".split()}
capish = {"_" + v for c in capish for v in VARIANTS[c[1:]]}
capt = {c for c in capish if not c.startswith("_LOW")}
promote = {"_SUFS": ("_GS", capish), "_SUFW": ("_GSX", {c for c in capt if "CITY" not in c}), "_SUFN": ("_GSN", capt), "_SUFV": ("_GSV", capt), "_SUFF": ("_FN2", {c for c in capt if c.startswith("_CAP")})}
new(6, [ctx([], [src], [{suf}], [(0, single({c: dst for c in src}))]) for suf, (dst, src) in promote.items()], SKIPL)

if ENDINGS:
    endm = {k: multiple({g: [f"_SUF{k}", g] for g in L | FIN}) for k in "nzm"}
    new(6, [ctx([MARKS], [L], []), *wordtables([(encode(w), endm[k]) for w, k in ENDINGS.items()], False, back=L | {g + ".j" for g in GS("-–'’")})])
    # endings nest ("-ski" inside "-owski"); the first marker in the word is the longest match
    new(6, [ctx([], [{"_CAP"}], [{f"_SUF{k}"}], [(0, single({"_CAP": f"_CAP~{k}"}))]) for k in "nz"], SKIPL)

# ---------------------------------------------------------------- 4. tagging, over marks only
marksets = [cov(LOUD)]
# working glyphs from section 1 are all gone by now; with them this list would not fit in one 64 KB subtable
everything = {g for g in order if not re.search(r"\.(ws|oc|o\d|lan|k[SIPN4]|v[SIPN])$", g)} - set(EDGE)
pad = lambda f: multiple({g: f(g) for g in everything})
new(6, [ctx([set(order)], [everything], []), ctx([], [everything], [], [(0, pad(lambda g: ["_BOS"] * 3 + [g]))])])
new(6, [ctx([], [everything], [set(order)]), ctx([], [everything], [], [(0, pad(lambda g: [g] + ["_EOS"] * 3))])])
silent = single({"_DOT": "_SIL"}); initd = single({"_INIT": "_INITD"})
new(6, [ctx([], [{"_INIT"}], [{"_DOT"}], [(0, initd)])], SKIPL, 0)
new(6, [ctx([{"_" + v for c in "TITLE DRX STX SFX LSFX SFXW GS GSW CORP INITD AVE LANE GSN DIR UNIT RS POB CPRE".split() for v in VARIANTS[c]}], [{"_DOT"}], [], [(0, silent)])], SKIPL, 0)
tag = {k: single({f"_{c}": f"_{c}.{k}" for c in CLASSES}) for k in TAGS}
tag["-"] = single({f"_{c}.p": f"_{c}" for c in CLASSES})
def member(tok):
    out = set()
    for t in tok.split("|"): out |= {"_" + t} if t in ("BOS", "EOS") else {f"_{c}.{t[1:]}" for c in CLASSES} if t[0] == "@" else {"_" + v for v in VARIANTS[t]}
    return out
def expand(items):
    opts = []
    for tok, a, b in items: opts.append([[tok] * n for n in range(b, a - 1, -1)])
    res = [sum(c, []) for c in itertools.product(*opts)]
    return sorted((r for r in res if r), key=len, reverse=True)
nrules = 0
def context(group):
    global nrules
    subs = []
    for k, back, inp, look in group:
        for q in expand(inp):
            for bk in (expand(back) or [[]]) if back else [[]]:
                for la in (expand(look) or [[]]) if look else [[]]:
                    subs.append((len(q), ctx([member(t) for t in reversed(bk)], [member(t) for t in q], [member(t) for t in la], [(i, tag[k]) for i in range(len(q))] if k else [])))
    nrules += len(subs)
    new(6, [t for _, t in subs], SKIPL, 0)
for group in RULES: context(group)

# ---------------------------------------------------------------- 4b. distilled person tagger
# A decision tree trained on OpenAI Privacy Filter labels (distill/). Each path from root to
# leaf is one rule with a set of allowed tokens per position, so the conversion is exact.
STUDENT = pathlib.Path(os.environ.get("STUDENT", ROOT / "src/student.json"))
nstudent = 0
if STUDENT.exists() and not os.environ.get("NO_STUDENT"):
    data = json.loads(STUDENT.read_text()); obs = data["tokens"]
    on, off = tag["p"], single({f"_{c}.p": f"_{c}" for c in CLASSES}); subs = []
    # classes added after training behave like the class their words had before
    SAME = dict(VCITY="CAP", FN2="FN", JAN="MONTH", CORP="STOP", ONE="FUNC", GSWN="GSW", RSN="RS", AUS="CAP", CC="CAP", CAI="NX", RK="OUT", OUTX="OUT", EIR="CAP", NK="CW", NQ="CW", NW="CW", NN="CW", DEAR="CW", TM="NX", ADK="CW", DUB="CITY", ANL="FUNC")
    alias_of = {}
    trained = {re.split("[~.]", o)[0][1:] for o in obs}
    for m in LOUD - set(EDGE):
        c, _, cat = m[1:].partition("."); c, _, b = c.partition("~")
        if c in SAME and c not in trained: alias_of.setdefault("_" + SAME[c] + (f"~{b}" if b else "") + (f".{cat}" if cat else ""), set()).add(m)
    widen = lambda ms: {x for m in ms for x in ({m} if m in LOUD else set()) | alias_of.get(m, set())}
    for r in data["rules"]:
        at = {int(k): widen(obs[i] for i in v) for k, v in r["at"].items()}
        full = lambda k: at.get(k, LOUD)
        # titles stay with their name; "Mark" and "Will" need a surname, which the hand rules check
        at[0] = {m for m in at.get(0, LOUD) if m[1:].split(".")[0].split("~")[0] not in (("FNX",) if r["on"] else ("DRX", "TITLE"))}
        if not all(at.values()): continue
        lo, hi = min([0, *at]), max([0, *at])
        subs.append(ctx([full(k) for k in range(-1, lo - 1, -1)], [full(0)], [full(k) for k in range(1, hi + 1)], [(0, on if r["on"] else off)]))
    nstudent = len(subs); new(6, subs, SKIPL, 0)
if not os.environ.get("NO_STUDENT"):   # the tagger is trained on what comes before this
    for group in LATE: context(group)

# ---------------------------------------------------------------- 5. paint
body = set(BASE) - SPACE | FIN | J
for k in TAGS:
    body = body | APS if k != "p" else body - APS   # "St John's Road", but "Jane's" is only Jane
    mk = {f"_{c}.{k}" for c in CLASSES}
    new(6, [ctx([mk | HL[k]], [body], [], [(0, PAINT[k])]), ctx([HL[k]], [SPACE], [mk], [(0, PAINT[k])])], 0, None)
    # silent periods and suffix markers sit between letters; hop over them
    lookups[-1].LookupFlag = 0x10; lookups[-1].MarkFilteringSet = 0
single({**{fin(g): g for g in W}, **{g + ".j": g for g in JOIN}, **{g + ".ap": g for g in ap}}, "calt")
for i, k in enumerate(CATS): # ss02..ss05 turn single categories off
    single({f"{g}.{k}": g for g in BASE}, f"ss0{i + 2}")
bar = single({f"{g}.{k}": f"_bar{hmtx[g][0]}" for g in BASE for k in CATS}, "ss01")

# ---------------------------------------------------------------- assemble
font.setGlyphOrder(order); glyf.glyphOrder = order
gsub = newTable("GSUB"); t = gsub.table = ot.GSUB(); t.Version = 0x00010000
t.LookupList = ot.LookupList(); t.LookupList.Lookup = lookups; t.LookupList.LookupCount = len(lookups)
t.FeatureList = ot.FeatureList(); t.FeatureList.FeatureRecord = []
for name in sorted({f for f, _ in top}):
    r = ot.FeatureRecord(); r.FeatureTag = name; r.Feature = ot.Feature(); r.Feature.FeatureParams = None
    r.Feature.LookupListIndex = [i for f, i in top if f == name]; r.Feature.LookupCount = len(r.Feature.LookupListIndex); t.FeatureList.FeatureRecord.append(r)
t.FeatureList.FeatureCount = len(t.FeatureList.FeatureRecord)
def script(tagname):
    r = ot.ScriptRecord(); r.ScriptTag = tagname; r.Script = ot.Script(); r.Script.LangSysRecord = []; r.Script.LangSysCount = 0
    ls = r.Script.DefaultLangSys = ot.DefaultLangSys(); ls.ReqFeatureIndex = 0xFFFF; ls.FeatureIndex = list(range(t.FeatureList.FeatureCount)); ls.FeatureCount = len(ls.FeatureIndex); ls.LookupOrder = None
    return r
t.ScriptList = ot.ScriptList(); t.ScriptList.ScriptRecord = [script("DFLT"), script("latn")]; t.ScriptList.ScriptCount = 2
font["GSUB"] = gsub
gdef = newTable("GDEF"); g = gdef.table = ot.GDEF(); g.Version = 0x00010002
g.GlyphClassDef = cdef(ot.GlyphClassDef, {n: 3 if n in MARKS else 1 for n in order})
g.AttachList = g.LigCaretList = g.MarkAttachClassDef = None
ms = g.MarkGlyphSetsDef = ot.MarkGlyphSetsDef(); ms.MarkSetTableFormat = 1; ms.Coverage = marksets; ms.MarkSetCount = 1
font["GDEF"] = gdef
for lk in font["GPOS"].table.LookupList.Lookup: lk.LookupFlag = 8
layers = {}
for i, k in enumerate(CATS):
    for b in BASE: w = hmtx[b][0]; layers[f"{b}.{k}"] = [(f"_ul{w}", i), (b, 0xFFFF)]
font["COLR"] = buildCOLR(layers, version=0)
rgb = lambda h: tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)) + (1.0,)
from fontTools.colorLib.builder import ColorPaletteType as CT
font["CPAL"] = buildCPAL([[rgb(p[k]) for k in CATS] for p in (LIGHT, DARK)], paletteTypes=[CT.USABLE_WITH_LIGHT_BACKGROUND, CT.USABLE_WITH_DARK_BACKGROUND])
nm = font["name"]
nm.names = [n for n in nm.names if n.nameID in (0, 13, 14)]
for i, v in {1: "Privacy Sans", 2: "Regular", 3: "PrivacySans-Regular-1.1", 4: "Privacy Sans Regular", 5: "Version 1.100", 6: "PrivacySans-Regular", 10: "Underlines likely PII using only OpenType rules. Based on Geist."}.items(): nm.setName(v, i, 3, 1, 0x409)
font["post"].formatType = 3.0
if "meta" in font: del font["meta"]
OUT = pathlib.Path(os.environ.get("DIST", ROOT / "dist")); OUT.mkdir(exist_ok=True)
font["head"].fontRevision = 1.1
def write(name):
    font.save(OUT / f"{name}.ttf"); f = TTFont(OUT / f"{name}.ttf"); f.flavor = "woff2"; f.save(OUT / f"{name}.woff2")
write("PrivacySans-Regular")
# Privacy Sans Redacted: the same rules, with the bars of ss01 always on
calt = next(r.Feature for r in t.FeatureList.FeatureRecord if r.FeatureTag == "calt"); calt.LookupListIndex.append(bar); calt.LookupCount += 1
for i, v in {1: "Privacy Sans Redacted", 3: "PrivacySansRedacted-Regular-1.1", 4: "Privacy Sans Redacted Regular", 6: "PrivacySansRedacted-Regular", 10: "Covers likely PII with bars using only OpenType rules. The text underneath is still there. Based on Geist."}.items(): nm.setName(v, i, 3, 1, 0x409)
write("PrivacySansRedacted-Regular")
(OUT / "glyphs.json" if "DIST" in os.environ else ROOT / "tests/glyphs.json").write_text(json.dumps({"order": order}))
print(f"{len(order)} glyphs, {len(lookups)} lookups, {len(WORDS)} words, {nrules} context rules, {nstudent} distilled rules;",
      *(f"{p.name} {p.stat().st_size // 1024} KB" for p in sorted(OUT.glob("PrivacySans*"))))
