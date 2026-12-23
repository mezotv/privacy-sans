"""Adds lexicon/town.txt and lexicon/first_more.txt. Usage: make_lexicon_more.py <cities500.txt> <German .conllu>"""
import sys, re, pathlib
from importlib import import_module
LEX = pathlib.Path(__file__).parent.parent / "lexicon"
load = lambda n: {w.lower() for w in (LEX / f"{n}.txt").read_text(encoding="utf8").split("\n")[:-1]}
ok = re.compile(r"^[A-Za-zÀ-ž]+(?:-[A-Za-zÀ-ž]+)*$")
sys.path.insert(0, str(LEX.parent / "src"))
known = load("first") | load("last") | load("city") | load("city_at_ch") | load("common")
english = {w.strip().lower() for w in open("/usr/share/dict/words") if w[0].islower()}
german = {c[1].lower() for l in open(sys.argv[2], encoding="utf8") if (c := l.split("\t")) and len(c) > 3 and c[3] != "PROPN"}
# towns of 500 people and more in Germany, Austria and Switzerland
suffix = tuple("straße strasse gasse allee weg platz ring ufer damm steig pfad graben markt berg hof park tor brücke wall gürtel garten feld kamp wiese winkel teich kloster mühle horst höhe weide eck leite halde brink acker bach busch grund tal wald see".split())
town, taken = set(), known | english | german
for l in open(sys.argv[1], encoding="utf8"):
    c = l.split("\t")
    if c[8] not in ("DE", "AT", "CH"): continue
    names = {c[1]} | {m.group(1) for n in (c[1],) if (m := re.match(r"^([^\s/(]+)[\s/(]", n))}
    town |= {n for n in names if ok.match(n) and len(n) > 2 and n[0].isupper() and n.lower() not in taken and not n.lower().endswith(suffix)}
town -= {"Bad", "Sankt", "Markt", "Alt", "Neu", "Groß", "Klein", "Ober", "Unter", "Nieder", "Hohen", "Stadt", "Gemeinde"}
more = set(); taken |= {t.lower() for t in town}
for loc in "sv_SE da_DK no_NO fi_FI pl_PL cs_CZ sk_SK sl_SI hr_HR ro_RO hu_HU tr_TR pt_PT pt_BR es_MX en_IN de_AT de_CH de_LU fr_BE fr_CH nl_BE ga_IE az_AZ".split():
    try: P = import_module("faker.providers.person." + loc).Provider
    except ImportError: print("no", loc); continue
    for k in ("first_names", "first_names_male", "first_names_female", "first_names_nonbinary"): more |= set(getattr(P, k, ()) or ())
more = {n for n in more if ok.match(n) and len(n) > 2 and n[0].isupper() and n.lower() not in taken}
for name, data in dict(town=town, first_more=more).items():
    (LEX / f"{name}.txt").write_text("\n".join(sorted(data)) + "\n", encoding="utf8"); print(name, len(data))
