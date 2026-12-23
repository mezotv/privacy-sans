"""Shapes text with HarfBuzz and reads back which characters the font painted."""
import json, os, pathlib, sys
import uharfbuzz as hb
ROOT = pathlib.Path(__file__).parent.parent
CATS = {"a": "address", "p": "person", "c": "contact", "i": "identifier", "d": "date", "s": "secret", "u": "url"}
_dist = pathlib.Path(os.environ["DIST"]) if "DIST" in os.environ else None   # compare another build
_order = json.loads((_dist / "glyphs.json" if _dist else ROOT / "tests/glyphs.json").read_text())["order"]
_font = hb.Font(hb.Face(hb.Blob.from_file_path(str((_dist or ROOT / "dist") / "PrivacySans-Regular.ttf"))))
_redacted = hb.Font(hb.Face(hb.Blob.from_file_path(str((_dist or ROOT / "dist") / "PrivacySansRedacted-Regular.ttf")))) if ((_dist or ROOT / "dist") / "PrivacySansRedacted-Regular.ttf").exists() else None
def glyphs(text, redacted=False, features=None):
    b = hb.Buffer(); b.add_str(text); b.guess_segment_properties(); hb.shape(_redacted if redacted else _font, b, features)
    return [(_order[i.codepoint], i.cluster, p.x_advance) for i, p in zip(b.glyph_infos, b.glyph_positions)]
def tags(text):
    out = ["-"] * len(text)
    for g, c, _ in glyphs(text):
        if not g.startswith("_") and g[-2:-1] == "." and g[-1] in CATS: out[c] = g[-1]
    return "".join(out)
def spans(text):
    t, res, i = tags(text), [], 0
    while i < len(t):
        j = i
        while j < len(t) and t[j] == t[i]: j += 1
        if t[i] != "-": res.append((CATS[t[i]], text[i:j]))
        i = j
    return res
def stream(text): return " ".join(g[1:] for g, _, _ in glyphs(text) if g.startswith("_"))
if __name__ == "__main__":
    for l in sys.argv[1:] or sys.stdin.read().splitlines(): print(l, "\n   ", spans(l), "\n   ", stream(l))
