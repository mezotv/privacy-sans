"""The tagger: token classes and context rules.

A rule is (category, before, match, after). Each part is a mini regex over tokens:
"A|B{1,3} C?"  Within a group the first match wins, groups run in order, and
later groups see earlier tags through "@a" (any token already tagged address).
"""
import re
CLASSES = """LOW CWX GADJ FUNC THE PART CW CAP STOP INIT INITD FN FNA FNX FC SN SC CITY ACITY DIR STAB STNAME MONTH DAY TITLE BORN CPRE VCITY FN2 JAN CORP ONE GSWN RSN AUS CC CAI RK OUTX EIR DUB ANL NK NQ NW ADK NN DEAR TM
DRX STX SFX AVE LANE SFXW LSFX RS VIA GS GSX GSW GSN GSV GPA GPB UNIT POB BOX POSTF
N3 N4 N4Y N5 NR NX Z9 ORD DATE BIS LSFL LADJ INW PC PC4 COM DOT HASH BRK""".split()
M = {
    "HN": "N3|N4|N4Y|N5|NR",                 # house number, permissive
    "HS": "N3|N4|NR",                        # house number after a street
    "MON": "MONTH|JAN", "OUT": "OUTX|RK",
    "PROPER": "CAP|DUB|VCITY|FN2|CC|SN|SC|FN|FNA|FC|CITY|ACITY|CPRE|DIR|GADJ|STX|STNAME",
    "W": "NN|NK|NQ|NW|ADK|CAP|DUB|VCITY|FN2|CC|GSWN|RSN|JAN|SN|SC|FN|FNA|FNX|FC|CITY|ACITY|CPRE|DIR|GADJ|STX|STNAME|CW|CWX|SFXW|MONTH|ORD|INIT|INITD|DRX|GSX|GS|GSN|GSV|TITLE|AVE|LANE",
    "TOWN": "NQ|DUB|VCITY|FN2|CC|CITY|ACITY|FC|SC|CPRE|DIR|GADJ|STX|CAP|SN|FN|FNA|CW|SFXW|GSX|STNAME|PART",
    "KNOWN": "DUB|CITY|ACITY|FC|SC",
    "Q": "BIS|INIT|NR|PART",                 # "12 bis", "12 A", "12 1/2"
    "END": "SFX|AVE|LANE|SFXW|DRX|STX",
    "ROM": "RSN|RS|VIA|AVE|SFXW|LSFX|LSFL",
    "STATE": "STAB|STNAME",
    "ZIP": "N5|Z9",
    "NAME": "PROPER|CW|MON|FNX|ORD|N3|GSX|GSWN|GS|SFXW|DAY|RS",
    "NAMEN": "PROPER|CW|MON|FNX|ORD|GSX|GSWN|DAY",
    "ROMN": "RSN|RS|VIA",
    "SUR": "CAP|VCITY|FN2|CC|GSWN|SN|SC|FN|FNA|FNX|FC|GSX|GS|GSN|GSV",
}
def resolve(name):
    return "|".join(resolve(M[x]) if x in M else x for x in name.split("|"))
def side(s):
    out = []
    for tok in s.split():
        m = re.fullmatch(r"(.+?)(\?|\{(\d),(\d)\})?", tok); name, q, a, b = m.groups()
        lo, hi = (0, 1) if q == "?" else (int(a), int(b)) if q else (1, 1)
        out.append((resolve(name), lo, hi))
    return out
def group(cat, *lines):
    res = []
    for l in lines:
        c = cat
        if l.startswith("!"): c, l = None, l[1:]          # negative rule: match and do nothing
        parts = [p.strip() for p in l.split("/")]
        back, mid, look = parts if len(parts) == 3 else ("", parts[0], "")
        res.append((c, side(back), side(mid), side(look)))
    return res
RULES = [
    # streets
    group("a",
        "!PROPER|CW SFX STOP",
        "!HN STOP SFXW",
        "HN W{1,4} SFX DIR? SFX", "HN W{1,4} SFX|LANE SFXW", "HN W{0,2} PART W{1,2} END", "HN Q? W{1,5} END DIR",
        "HN THE W{0,1} SFX|LANE|SFXW|AVE",
        "HN Q? W{1,5} END",
        "HN Q? COM? ROM LOW? PART{0,3} INITD? NAME{1,3} PART{1,3} NAME{1,2}",
        "HN Q? COM? ROM LOW? PART{0,3} INITD? NAME{1,3}",
        "HN Q? COM? RS PART{1,3} LOW",
        " / HN STAB|CC PROPER{1,2} END / ", " / HN W{1,3} SFX|AVE|DRX|LANE|SFXW N3 / EOS|COM|BRK", "HN DIR? LANE HS", "HN LANE",
        "HN AVE PART|FUNC{0,2} THE? W",
        "HN LOW|LADJ|CW|CAP|SN|ORD{1,2} LSFX", "HN LADJ|CW|PROPER|ORD{1,3} LSFL", "PROPER LSFL",
        "GSW PART N3 DOT MON HS",
        "GSW PART|GPA|LOW{1,2} NAMEN{1,2} HS",
        "PROPER|PART{0,3} GSN|GSV HS", "DIR|STX{0,1} GSN", "CAP|GADJ GSX|GSW HS",
        "GADJ PROPER|CW|GSX{1,2} HS", "GPA GADJ|CAP{0,1} STX PROPER HS", "DIR|GADJ|STX|CPRE{1,2} GS|GSX|SFXW HS", "DIR|GADJ|STX|CPRE GS", "GS HS",
        "PROPER|CW{0,1} PROPER|CW GSW HS",
        "GPA PART PROPER|CW|GSX|SFXW{1,2} HS",
        "GPA PART PROPER|CW|GSX{1,2} GSW HS",
        "GPB PROPER|CW|GSX|GSW|SFXW{1,2} HS",
        "GSX HS", "PROPER|CW GSWN HS",
        " / ONE PROPER|CW|SFXW{1,2} SFX|AVE|DRX|LANE|SFXW DIR? / COM|EOS|BRK|DOT",
        "AVE ROMN PART{0,3} NAMEN{1,3} PART{1,3} NAMEN{1,2} COM? HS", "AVE ROMN PART{0,3} NAMEN{1,3} COM? HS",
        "PROPER{1,2} AVE HS",
        "ROMN LOW? PART{0,3} INITD? NAMEN{1,3} PART{1,3} NAMEN{1,2} COM? HS",
        "ROMN LOW? PART{0,3} INITD? NAMEN{1,3} COM? HS",
        "PROPER{0,2} PROPER|CW|ORD|FNX SFX|AVE DIR?",
        "PROPER{0,1} PROPER GSW",
        "RS PART{0,3} INITD? NAMEN PROPER{0,2} PART{1,2} PROPER{1,2}", "RS PART{0,3} INITD? NAMEN PROPER{0,2}", "VIA PART{1,2} PROPER{1,2}", "VIA FN SUR{1,2}",
        "GS",
        " / HN PROPER|CW{1,2} / COM KNOWN COM|OUT|PC|STATE|N5",
         " / PROPER|CW|GSX|SFXW{1,2} HS / COM? N5 KNOWN|PROPER|GSX", " / PROPER|CW|GSX|SFXW{1,2} HS / COM? N4 ACITY", " / PROPER|CW|GSX|SFXW|GSN|GSV|PART{1,3} HS / COM? PC4 PROPER",
        " / PROPER|CW|GSX|SFXW|GSN|GSV|PART{1,3} HS / COM? N4|N4Y CC|STAB PROPER",
        "POB BOX HN|NX HN?", "INITD INITD BOX HN|NX HN?", "POSTF HN|NX HN{0,2}",
    ),
    # flat numbers
    group("a",
        "@a / COM? UNIT HN|INIT|OUT|NX / ", "@a / COM? ORD UNIT / ", "@a / COM? HASH HN|NX|INIT / ", "@a / INIT / COM|N5|EOS",
        " / UNIT HN|INIT|OUT COM? / @a", " / UNIT / @a", " / HN COM / @a",
        "@a / COM CW|ORD|CAP UNIT / COM", "@a / BRK N3|NR / COM|EOS|BRK|N5"),
    # postal lines
    group("a",
        "N5 VCITY|KNOWN|GSX|SN ANL PART PROPER|CW", "TOWN{1,3} COM? STATE ZIP", "PROPER{0,2} PROPER COM OUT INW", "KNOWN COM? OUT INW", "KNOWN COM? PC", "OUT INW", "PC",
        "STATE ZIP", "N5 KNOWN PART KNOWN|CAP|CW|SN", "N5 PROPER{0,2} KNOWN", "N5 CPRE|DIR|STX PROPER", " / N4 ACITY N3 / EOS|COM", "N4 ACITY", "PC4 PROPER{1,2}",
        # Canada, Ireland, Australia
        "PROPER{1,2} COM FUNC|STAB|CC|CAP COM? OUT CAI", "PROPER{1,2} COM? OUT CAI", "STAB|CC OUT CAI", "OUT CAI",
        "KNOWN N3? COM? RK EIR|OUT", "RK EIR",
        "TOWN{1,3} COM? STATE COM ZIP", "TOWN{1,3} COM? AUS N4|N4Y", "AUS N4|N4Y",
        # small German-speaking towns, and a postcode line on its own
        "N5 VCITY|KNOWN PART VCITY|KNOWN|CAP|CW|SN", "N5 PROPER{0,1} VCITY", "DUB N3", "BOS / RK OUT / ", " / N5 GSX|GSWN / COM|EOS|BRK|DOT",
        "BOS / N5 PROPER|CW|GSX|GSWN{1,2} / EOS|COM|BRK", "BOS / N4 VCITY / EOS|COM|BRK",
        "BOS / N4|N4Y CC|STAB PROPER{1,2} / EOS|COM"),
    group("a",
        "@a / COM PROPER{1,3} COM STATE ZIP? / ", "@a / COM? KNOWN COM? STATE ZIP? / ", "@a / COM? PROPER{1,2} COM / @a", "@a / COM / @a",
        "@a / COM? N5 PROPER|CW|GSX{1,2} / ", "@a / COM? N4 PROPER|GSX / ", "@a / COM? PROPER{0,1} KNOWN / ", "@a / COM? ZIP / ",
        "@a / COM CPRE|DIR|STX PROPER / ",
        "@a / COM? N4|N4Y CC|STAB PROPER / ", "@a / COM? RK OUT|EIR / ", "@a / COM VCITY / ", "@a / COM? KNOWN N3 / COM|EOS"),
    # "D-80331 München"
    group("a", " / INIT BRK / @a", "BOS / INIT BRK N5 PROPER|GSX{1,2} / "),

    group("a", "@a / COM / @a", "@a / COM? KNOWN / "),
    group("a", "ADK BRK{1,4} / PROPER|CW|GSX|SFXW|RS|PART|FUNC{1,4} COM? HN / EOS|BRK|COM", "ADK BRK{1,4} / HN PROPER|CW|GSX|SFXW|PART{1,4} / EOS|COM"),
    # people
    group("p",
        "!CPRE|STX SUR|CITY",
        "TITLE|DRX{1,2} FN|FN2|FNA|FNX INITD{0,1} PART{1,2} SUR|CITY",
        "TITLE|DRX{1,2} INITD{0,2} PART{0,2} SUR|CITY|CW|STNAME|DIR SUR{0,2}",
        "FN|FC|FNA|FNX FN|INITD|INIT|FNA{0,2} PART{1,2} SUR|CITY",
        "FN FN|FNA|INITD|INIT{0,2} SUR{1,2}",
        "FNA|FC FN|INITD|INIT{1,1} SUR", "FNA|FC SN|SC|FN|CAP",
        "FNX INITD|INIT{0,1} SN|SC",
        "SN|SC COM FN|FNA",
        "INITD{1,2} SN|SC",
        "FN2 INITD|INIT|FN|FN2{0,1} PART{0,2} SUR",
        "!FUNC|GPA|GPB|N3|ORD JAN", "JAN PART{0,2} CAP|SN|SC|CITY|GSX|VCITY",
        " / FN|FN2|JAN INITD|DIR|FN|FN2{0,1} GADJ|STOP|CWX|CW|MON|DIR|GSX / COM|EOS|BRK", "FN|FN2 DIR SUR", "FN|FN2 PART SUR|CITY|CW|GADJ", "JAN FN|FN2 SUR",
        "FN"),
    group("p", "BOS|BRK|NQ|ORD|FUNC|CW NK FUNC{0,1} BRK{1,4} / PROPER|FNX|FN|SN|GADJ|MON|PART|INITD|INIT|CW|DOT{1,4} / EOS|BRK|COM",
          "NQ|ORD|FUNC NK FUNC|COM / PROPER|FNX|FN|SN|GADJ|CW{1,2} / EOS|BRK|COM|DOT|FUNC",
          "DEAR / PROPER|FNX|FN|INITD|INIT{1,3} / COM|EOS|BRK",
          "NW FUNC? BRK{1,4} / PROPER|FNX|FN|INITD|INIT{2,3} / EOS|BRK|COM"),
    # dates; a year or a month on its own is not one
    group("d",
        "DATE", "N3|ORD DOT|COM{0,1} PART|FUNC? MON DOT|COM{0,1} N4Y", "MON DOT? N3|ORD COM? N4Y", "MON COM? N4Y",
        "N3|ORD DOT MON", "N3|ORD PART|FUNC? MON", "MON N3|ORD", "BORN LOW|FUNC|BRK|GPB|PART{0,3} / N4Y / "),
    group("d", "@d / COM|FUNC{0,1} TM / ", " / DAY COM{0,1} / @d"),
]

# After the distilled tagger, which may have added people the lists do not know.
X = "@p|CAP|SN|SC|FN|FN2|FNA|FNX|FC|VCITY|CITY|GSX|GSWN|GADJ|JAN|PART|INITD|CC"
LATE = [
    # an unknown "Xxxx Yyyy" with a person on each side in a comma list, with or without "(abc)" between
    group("p", *(f"{b} / {X}{{2,3}} / {l}" for b in ("@p COM", "@p BRK LOW BRK COM") for l in ("COM @p", "BRK LOW BRK COM @p", "COM FN|FN2 SN|CAP")),
          "BOS / CAP|SN|SC|FN2|FNA|FNX|VCITY|JAN{2,3} / COM @p @p COM @p", "@p @p COM @p @p COM / CAP|SN|SC|FN2|FNA|FNX|VCITY|JAN{2,3} / EOS",
          "COM|BOS / CAP|FNX|FN2|FNA|JAN|VCITY @p / COM|EOS",
          "COM|BRK @p / CAP|SN|SC|VCITY|CITY / COM|EOS|BRK"),
    # companies named after people
    group("-", " / @p{1,3} / CORP", " / @p{1,3} / CAP|CW|BRK CORP"),
]
