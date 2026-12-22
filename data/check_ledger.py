#!/usr/bin/env python3
"""Replays the figures in claims.json that were worked out for the ledger and are in no other repository.

Standard library only. Prints each figure and fails if it no longer rounds to the ledger's text.
It also checks that every id, status and cross reference in the ledger is valid.
"""
import json, math, pathlib, sys

LEDGER = json.loads((pathlib.Path(__file__).resolve().parent / "claims.json").read_text(encoding="utf-8"))
CLAIMS = {c["id"]: c for c in LEDGER["claims"]}
bad = []


def check(name, got, want, digits, claim):
    ok = abs(got - want) <= 0.5000001 * 10 ** -digits and claim in CLAIMS
    print(f"{'ok  ' if ok else 'FAIL'} {name}: {got:.6g}, ledger {want} ({claim})")
    if not ok:
        bad.append(name)


# Beam of cfrp-truss: 300 mm wide, steel 1500 mm2 at 420 MPa and 520 mm deep, 35 MPa concrete.
B, D, DF, FC, AS, FY, ES, EF = 300.0, 520.0, 600.0, 35.0, 1500.0, 420.0, 200000.0, 195800.0
EC0 = 1.7 * FC / (4700 * math.sqrt(FC))


def phi(steel_strain):
    return min(0.90, max(0.65, 0.65 + 0.25 * (steel_strain - FY / ES) / (0.005 - FY / ES)))


def plate_moment(area, strain, installed=0.0004):
    """Design moment when the plate debonds at the given strain before the concrete crushes."""
    lo, hi = 5.0, D
    for _ in range(100):
        c = (lo + hi) / 2
        curve = (strain + installed) / (DF - c)
        r = curve * c / EC0
        concrete = FC * B * c * r * (1 - r / 3)  # parabolic stress block
        steel = AS * min(FY, ES * curve * (D - c))
        lo, hi = (c, hi) if concrete < steel + area * EF * strain else (lo, c)
    if curve * c >= 0.003:
        raise RuntimeError("concrete crushes first, so this formula does not apply")
    arm = c * (4 - r) / (6 - 2 * r) / 2
    return phi(curve * (D - c)) * (steel * (D - arm) + 0.85 * area * EF * strain * (DF - arm)) / 1e6


a = AS * FY / (0.85 * FC * B)
check("beam with no carbon, kN.m", phi(0.003 * (D - a / 0.8) / (a / 0.8)) * AS * FY * (D - a / 2) / 1e6, 274.8, 1, "truss.unstrengthened_hand")
one, two = (0.41 * math.sqrt(FC / (n * EF * 1.2)) for n in (1, 2))
check("two plies 100 mm wide, kN.m", plate_moment(240, two), 277.08, 2, "truss.ebr240")
check("one ply 200 mm wide, kN.m", plate_moment(240, one), 345, 0, "truss.ebr240")
check("one ply 100 mm wide, kN.m", plate_moment(120, one), 302, 0, "truss.ebr240")

rod = math.pi * 8 ** 2 / 4
check("shear strength 12 bare dowels would need, MPa", 127600 / (0.60 * 12 * rod), 353, 0, "truss.bare_dowels_end")
check("shear strength 2 bare stitches would need, MPa", 15510 / (0.60 * 2 * rod), 257, 0, "truss.bare_dowels_stitch")

# Mast: edge tube and link tube of the 5 m boom at one joint. Bar length b, inner radius 0.8 of the outer.
b = 125 * (math.sqrt(2) - 1)
edge = math.sqrt(10653.55 / 350 / (math.pi * (1 - 0.8 ** 2)))
link = edge * math.sqrt(2 * math.sqrt(2))
check("mast link tube radius, mm", link, 8.72, 2, "mast.link_tube_vs_collar")
check("one-radius limit b/6, mm", b / 6, 8.63, 2, "mast.link_tube_vs_collar")
check("joint room needed, edge + 2 link, mm", edge + 2 * link, 22.6, 1, "mast.link_tube_vs_collar")
check("joint room there is, b/2, mm", b / 2, 25.9, 1, "mast.link_tube_vs_collar")
if 2 * link >= b / math.sqrt(2) or edge + 3 * link >= b * math.sqrt(3) / 2:
    bad.append("mast tubes clash away from the joint")
check("K13D2U over titanium, stiffness per kilogram", (562.4 / 1800) / (113.8 / 4430), 12.2, 1, "mast.specific_EI_fair")
check("mast against octet, both finite", 12.28 / 1.0157, 12.1, 1, "mast.specific_EI_fair")
check("fibre misalignment at the kink switch, degrees", math.degrees(0.12484135), 7.2, 1, "mast.switch.column_kink")


# Wall of funi-frame, W/m2K, with connectors of conductivity k over a share s of the insulation area.
def wall(rest, depth, insulation, s, k):
    return 1 / (rest + depth / ((1 - s) * insulation + s * k))


THICK, THIN = (0.17 + 0.048 / 1.45 + 0.052 / 0.16, 0.160, 0.022), (0.17 + 0.150 / 1.80, 0.038, 0.036)
STEEL = (0.0035, 50.0)
for name, k, want in (("as in the repository", 0.80, (5.7, 3.0)), ("carbon conducting along the fibre", 5.8, (4.9, 2.7))):
    for label, layers, w in zip(("thick", "thin"), (THICK, THIN), want):
        check(f"{label} wall, steel over carbon, {name}", wall(*layers, *STEEL) / wall(*layers, 0.0008, k), w, 1, "frame.wall_u_fair")
check("thin steel wall over thick carbon wall", wall(*THIN, *STEEL) / wall(*THICK, 0.0008, 0.80), 17.5, 1, "frame.wall_u")

# Share of the reed's bending stiffness that comes from its 35 um carbon core, between two 84 um film stacks.
core, film = 95e9 * 35 ** 3 / 12, 2.8e9 * 2 * (84 ** 3 / 12 + 84 * 59.5 ** 2)
check("carbon share of reed bending stiffness, %", 100 * core / (core + film), 15, 0, "vent.hybrid")

# Tsai-Wu at (-720, -190, 72) MPa: how far the stress can be scaled before the index reaches 1.
s1, s2, t12, xt, xc, yt, yc, s = -720, -190, 72, 1600, 900, 50, 200, 80
linear = s1 * (1 / xt - 1 / xc) + s2 * (1 / yt - 1 / yc)
quad = s1 ** 2 / (xt * xc) + s2 ** 2 / (yt * yc) + (t12 / s) ** 2 - s1 * s2 / math.sqrt(xt * xc * yt * yc)
check("Tsai-Wu index", linear + quad, 1.14, 2, "lam.tsaiwu_vs_max")
check("Tsai-Wu load factor", (-linear + math.sqrt(linear ** 2 + 4 * quad)) / (2 * quad), 0.97, 2, "lam.tsaiwu_vs_max")

# Roof sag scales with the memory-steel stress. Terms from funi-frame pull request 5.
check("roof sag at 350 MPa recovery, mm", 152.15 - 117.19 * 350 / 423.47, 55, 0, "frame.roof_net")

if len(CLAIMS) != len(LEDGER["claims"]):
    bad.append("duplicate claim id")
for c in LEDGER["claims"]:
    refs = (c["contradicted_by"] or "").replace(",", " ").split()
    if c["status"] not in LEDGER["status_values"] or any(r not in CLAIMS for r in refs):
        bad.append(f"bad status or reference in {c['id']}")
    if c["url"] != f"https://github.com/{c['repo']}/blob/{c['sha']}/{c['file']}":
        bad.append(f"link does not match commit in {c['id']}")
for f in LEDGER["open_failures"]:
    bad += [f"open failure {f['rank']} names unknown {i}" for i in f["claims"] if i not in CLAIMS]
for item in bad:
    print("FAIL", item)
print("FAIL" if bad else f"PASS  {len(CLAIMS)} claims")
sys.exit(bool(bad))
