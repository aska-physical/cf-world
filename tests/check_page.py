#!/usr/bin/env python3
"""Every figure the page prints as fixed text must round from a recorded source.

data/page.json lists "figures" (text on the page, source, factor) and "inputs" (numbers that describe a setup and
claim no result). A source is a claim id in data/claims.json, a file:path into a certificate, or a plain number
with a note. Any other number with a unit on the page is an error. Also checks links, ids and leftovers.
"""
import html as H, json, pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
html = (ROOT / "index.html").read_text(); js = (ROOT / "js/page.js").read_text()
readme = (ROOT / "README.md").read_text(); data = json.loads((ROOT / "data/page.json").read_text())
claims = {c["id"]: c for c in json.loads((ROOT / "data/claims.json").read_text())["claims"]}
bad = []
NUMBER = r"\d[\d,]*\.?(\d*)"

def plain(s): return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", "", s)))
body = re.sub(r"<svg.*?</svg>|<head>.*?</head>|<script.*?</script>", " ", html, flags=re.S)
fixed = "\n".join(l for l in js.splitlines() if l.lstrip().startswith(("['", "bars(", "$('boom')")) and "SETS" not in l)
text = plain(body) + " \n " + plain(fixed)

def source(ref):
    if isinstance(ref, (int, float)): return ref
    if ":" in ref:
        name, key = ref.split(":"); v = json.loads((ROOT / name).read_text())
        for k in key.split("/"):
            k = k.replace("~1", "/"); v = v[int(k)] if isinstance(v, list) else v[k]
        return float(v)
    return claims[ref]["number"]

covered = set()
def cover(t):
    at = [m.start() for m in re.finditer(re.escape(t), text)]
    for a in at: covered.update(range(a, a + len(t)))
    if not at: bad.append(f"not on page: {t!r}")
    return at

for f in data["figures"]:
    if not cover(f["text"]): continue
    m = re.search(NUMBER, f["text"][f.get("at", 0):]); shown = float(m.group().rstrip(",").replace(",", "")); want = source(f["source"])
    if want is None: bad.append(f"no number recorded for {f['source']}"); continue
    if isinstance(f["source"], (int, float)) and not f.get("note"): bad.append(f"{f['text']!r} has a bare number and no note")
    want = abs(want) * f.get("times", 1)
    if abs(shown - want) > .5000001 * 10 ** -len(m.group(1)) * f.get("loose", 1): bad.append(f"{f['text']!r} shows {shown}, source {f['source']} is {want}")
    c = claims.get(f["source"]) if isinstance(f["source"], str) else None
    if c and c["status"] == "corrected in open PR": bad.append(f"{f['text']!r} uses a superseded claim")
for t in data["inputs"]: cover(t)
UNIT = r"(?:%|°|×|(?:mm²|mm/kN|mm|microstrain|kN·m²|kN·m|kN/mm|kN|MPa|GPa|ksi|kip-ft|mW|Pa|Hz|kHz|kg|K|m/s|m|times|per bay)\b)"
for m in re.finditer(r"(?<![\w.])\d[\d,]*\.?\d* ?" + UNIT, text):
    if m.start() not in covered: bad.append(f"no source for {m.group()!r} in ...{text[max(0, m.start() - 40):m.end() + 25]}...")

page = html + js; ids = re.findall(r'\bid="([^"]+)"', html)
bad += [f"duplicate id {i}" for i in set(ids) if ids.count(i) > 1]
bad += [f"dead link #{h}" for h in re.findall(r'href="#([^"]+)"', html) if h not in ids]
bad += [f"missing element {i}" for i in re.findall(r"\$\('([\w-]+)'\)", js) if i not in ids]
bad += [f"missing file {p}" for p in re.findall(r'(?:src|href)="((?!https?:|#)[^"]+)"', html) if not (ROOT / p).exists()]
bad += [f"missing path {p}" for p in re.findall(r"cf-world/(?:tree|blob)/main/([\w./-]+)", page) if not (ROOT / p).exists()]
bad += [f"README links to missing {p}" for p in re.findall(r"\]\((?!https?:)([^)#]+)\)", readme) if not (ROOT / p).exists()]
if "data-slot" in html: bad.append("unfilled slot left in the page")
if "TURNED_ROW" in readme: bad.append("unfilled row left in README")
for b in bad: print("FAIL", b)
print(f"{'FAIL' if bad else 'PASS'}  {len(data['figures'])} figures traced, {len(data['inputs'])} inputs listed"); sys.exit(bool(bad))
