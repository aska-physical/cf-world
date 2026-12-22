#!/usr/bin/env python3
"""Compliant sleeves that make a row of dowels share load equally, whatever their common stiffness.

Standard library only. This is a calculation, not a test result. Units: mm, kN, kN/mm.

  python3 sleeved_anchor.py                      print the results
  python3 sleeved_anchor.py --write [PATH]       write certificate.json
  python3 sleeved_anchor.py --check [PATH]       recompute and compare with certificate.json
  python3 sleeved_anchor.py --upstream DIR       also rerun the cfrp-truss gate check found in DIR

Numbering: row 1 is at the loaded end of the chord, row m is the last row.
"""

from __future__ import annotations

import argparse
from fractions import Fraction as Q
import json
import math
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
CERT = HERE / "certificate.json"

# Design inputs, from cfrp-truss pull requests 8 and 13.
P_ULT, P_SUS = Q("180.45"), Q("150.37")   # kN
EF, AF = Q("195.8"), Q(240)               # kN/mm2, mm2
EA = EF * AF                              # 46 992 kN
PITCH = Q(220)                            # mm
ACROSS = 2                                # dowels in each row
UNIT_ROW = PITCH / EA                     # mm/kN for a whole row
UNIT_DOWEL = ACROSS * UNIT_ROW            # mm/kN for one of the two dowels
K_LOW = EA / (20 * PITCH) / ACROSS        # kN/mm per dowel, 5.34: lowest stiffness used in cfrp-truss
STIFFNESSES = (float(K_LOW), 20.0, 100.0)


class CheckFailed(RuntimeError):
    pass


def need(condition: bool, message: str) -> None:
    if not condition:
        raise CheckFailed(message)


def tri(k: int) -> int:
    return k * (k + 1) // 2


# ---------------------------------------------------------------- the schedule

def schedule(pitches, stiffnesses, spare=0):
    """Added compliance of each row that gives equal sharing on rigid concrete.

    s_i = spare + sum over bays j = i..m-1 of (m - j) g_j / EA_j.  Equal bays give (g/EA) T(m-i).
    """
    m = len(pitches) + 1
    out = [spare]
    for j in range(m - 1, 0, -1):
        out.append(out[-1] + (m - j) * pitches[j - 1] / stiffnesses[j - 1])
    return out[::-1]


def schedule_flexible(pitches, chord, concrete, reaction, spare=0):
    """Same with elastic concrete.

    reaction='ahead':  concrete is squeezed between the two ends, as in a prestressed beam, or a pull test
                       that jacks against the loaded face of the block.
                       Each bay slips by (m-j) F g_j (1/EA_j + 1/EAc_j).
    reaction='behind': concrete is held behind the last row, as in a pull test held at the far end, or a lap.
                       Each bay slips by F g_j ((m-j)/EA_j - j/EAc_j). The schedule can go negative;
                       a uniform extra is then added so that the smallest entry equals `spare`.
    """
    m = len(pitches) + 1
    out = [Q(0)]
    for j in range(m - 1, 0, -1):
        g, a, c = pitches[j - 1], chord[j - 1], concrete[j - 1]
        if reaction == "ahead":
            step = (m - j) * g * (1 / a + 1 / c)
        elif reaction == "behind":
            step = g * ((m - j) / a - j / c)
        else:
            raise ValueError("reaction must be 'ahead' or 'behind'")
        out.append(out[-1] + step)
    out = out[::-1]
    low = min(out)
    return [s - low + spare for s in out]


# ---------------------------------------------------------------- linear solver (exact or float)

def solve(rows, bays, load, gaps=None, mismatch=None):
    """Dowel loads for a chord on rigid concrete. Linear dowels, no unilateral contact.

    rows[i]     compliances of the dowels in row i+1
    bays[i]     g/EA of the bay between rows i+1 and i+2
    gaps[i]     free travel of each dowel in the row before it picks up load
    mismatch[i] extra slip difference across the bay (strain mismatch times pitch)

    Every slip and load is an affine function of the last row's slip x, so one pass from the free
    end and one division solve the problem. Exact if the inputs are Fractions.
    """
    m = len(rows)
    zero = 0 * load
    a, b, ta, tb = zero, zero + 1, zero, zero
    state = [None] * m
    for i in range(m - 1, -1, -1):
        state[i] = (a, b)
        for d, c in enumerate(rows[i]):
            h = gaps[i][d] if gaps else 0
            ta += (a - h) / c
            tb += b / c
        if i:
            a += ta * bays[i - 1] + (mismatch[i - 1] if mismatch else 0)
            b += tb * bays[i - 1]
    x = (load - ta) / tb
    return [[(state[i][0] + state[i][1] * x - (gaps[i][d] if gaps else 0)) / c
             for d, c in enumerate(rows[i])] for i in range(m)]


def peak(loads) -> tuple[float, int]:
    """Largest dowel load over the average, and the row it is in."""
    flat = [(f, i + 1) for i, row in enumerate(loads) for f in row]
    top = max(flat)
    return top[0] * len(flat) / sum(f for f, _ in flat), top[1]


def group(n, k, sleeves, load=float(P_ULT), ea=float(EA), **extra):
    m = n // ACROSS
    rows = [[1 / k + s] * ACROSS for s in sleeves]
    return solve(rows, [float(PITCH) / ea] * (m - 1), load, **extra)


def tri_sleeves(n, scale=1.0, spare=0.0):
    m = n // ACROSS
    return [spare + scale * float(UNIT_DOWEL) * tri(m - i) for i in range(1, m + 1)]


# ---------------------------------------------------------------- nonlinear solver, by shooting

def inverse(slip_of_load, u, top=1e4):
    """Load at slip u, for a continuous increasing slip law. Zero while the slip is not positive."""
    if u <= slip_of_load(0.0):
        return 0.0
    lo, hi = 0.0, top
    for _ in range(90):
        mid = 0.5 * (lo + hi)
        if slip_of_load(mid) < u:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def shoot(laws, bays, load, top_slip=200.0):
    """Row loads for any increasing slip laws, with contact only (a row never pulls backwards)."""
    m = len(laws)

    def run(x):
        u, t, f = x, 0.0, [0.0] * m
        for i in range(m - 1, -1, -1):
            f[i] = inverse(laws[i], u)
            t += f[i]
            if i:
                u += t * bays[i - 1]
        return f, t

    lo, hi = 0.0, top_slip
    for _ in range(70):
        mid = 0.5 * (lo + hi)
        if run(mid)[1] < load:
            lo = mid
        else:
            hi = mid
    return run(0.5 * (lo + hi))[0]


# ---------------------------------------------------------------- strength limits (own arithmetic)

def limits(n: int) -> dict[str, float]:
    """Largest dowel load over average load for each per-dowel gate, at 45 degrees and P_ULT / P_SUS."""
    area = math.pi / 4 * (8 - 0.938194 * 1.25) ** 2
    share = float(P_ULT) / n * math.sqrt(0.5)
    un, uv = share / (0.65 * area * 0.8), share / (0.60 * area * 0.48)
    tau = 9.4 * (35 / 17.2) ** 0.25
    cap = 0.55 * 0.65 * tau * math.pi * 8 * 160 / 1000
    sustained = float(P_SUS) / (math.sqrt(0.5) * 1.4) / n
    return {
        "steel_trilinear": 1.2 / (un + uv),
        "steel_5_3": (un ** (5 / 3) + uv ** (5 / 3)) ** (-3 / 5),
        "sustained_epoxy": cap / sustained,
    }


def limit(n: int) -> float:
    return min(limits(n).values())


# ---------------------------------------------------------------- worst case over a tolerance box

def worst(n, k, dowel=0.0, sleeve=0.0, chord=0.0, spare=0.0, gap=0.0, strain=0.0, stretch=0.0, bend=None,
          staged=False, plain=False):
    """Exact worst dowel load over the average when every part sits anywhere in its tolerance.

    dowel, sleeve and chord are fractions (0.1 = plus or minus 10 percent), gap is 0..gap mm at each
    dowel. Mismatch runs from 0 to `strain` when the concrete shortens against the chord (shrinkage,
    creep, cold) and from 0 to -`stretch` when it lengthens (warming, bending). It is the same in
    every bay. `bend` adds a set concrete stretch for each bay, present or absent. Dowel j is worst when it is as stiff as
    allowed with no gap, every other dowel is as soft as allowed with full gap, bays from j on are
    as flexible as allowed and bays before j as stiff as allowed (see README).
    staged=True uses set clearances instead of springs; plain=True uses neither.
    """
    m = n // ACROSS
    sl = [spare + (0.0 if staged or plain else float(UNIT_DOWEL) * tri(m - i)) for i in range(1, m + 1)]
    set_gap = [float(P_ULT) / n * float(UNIT_DOWEL) * tri(m - i) if staged else 0.0 for i in range(1, m + 1)]
    a_lo, a_hi = 1 / k / (1 + dowel), 1 / k / (1 - dowel)
    b = float(UNIT_ROW)
    best = (0.0, 0)
    for j in range(m):
        rows = [[a_hi + s * (1 + sleeve)] * ACROSS for s in sl]
        rows[j][0] = a_lo + sl[j] * (1 - sleeve)
        gaps = [[h + gap] * ACROSS for h in set_gap]
        gaps[j][0] = set_gap[j]
        bays = [b / (1 - chord) if i >= j else b / (1 + chord) for i in range(m - 1)]
        cases = [[e] * (m - 1) for e in sorted({0.0, strain, -stretch})]
        cases += [[-stretch - x for x in bend]] if bend else []
        for case in cases:
            f = solve(rows, bays, float(P_ULT), gaps, [e * float(PITCH) for e in case])
            if min(min(r) for r in f) < 0:       # a dowel lost contact: outside the linear model
                return math.inf, j + 1
            best = max(best, (f[j][0] * n / float(P_ULT), j + 1))
    return best


def largest(fn, cap, hi):
    """Largest t in [0, hi] with fn(t) <= cap, for increasing fn. None if fn(0) already fails."""
    if fn(0.0) > cap:
        return None
    if fn(hi) <= cap:
        return hi
    lo = 0.0
    for _ in range(50):
        mid = 0.5 * (lo + hi)
        if fn(mid) <= cap:
            lo = mid
        else:
            hi = mid
    return lo


K_SCAN = [0.1 * 10 ** (i / 10) for i in range(61)]        # 0.1 to 1e5 kN/mm per dowel


def worst_any_k(n, **box) -> tuple[float, float]:
    return max((worst(n, k, **box)[0], k) for k in K_SCAN)


# ---------------------------------------------------------------- studies

def exact_checks() -> dict:
    """The theorem by exact rational substitution, on random cases, plus the exact linear solver."""
    rng = random.Random(20261222)
    r = lambda lo, hi: Q(rng.randint(lo, hi), rng.randint(1, 9))
    cases = 0
    for _ in range(300):
        m = rng.randint(2, 12)
        g = [r(50, 900) for _ in range(m - 1)]
        ea = [r(9000, 90000) for _ in range(m - 1)]
        eac = [r(20000, 900000) for _ in range(m - 1)]
        a, b3, h = r(0, 9) / 100, r(0, 9) / 10000, r(0, 9) / 100
        law = lambda F: h + a * F + b3 * F ** 3
        for kind in ("rigid", "ahead", "behind"):
            s = schedule(g, ea, Q(1, 50)) if kind == "rigid" else schedule_flexible(g, ea, eac, kind)
            need(min(s) >= 0, "schedule must be buildable")
            for F in (Q(1, 3), Q(7), Q(113, 5)):
                u = [law(F) + si * F for si in s]
                for j in range(1, m):
                    chord = (m - j) * F * g[j - 1] / ea[j - 1]
                    conc = {"rigid": 0, "ahead": (m - j) * F * g[j - 1] / eac[j - 1],
                            "behind": -j * F * g[j - 1] / eac[j - 1]}[kind]
                    need(u[j - 1] - u[j] - chord - conc == 0, "compatibility residual must be exactly zero")
            cases += 1
    rows = 0
    for n in (12, 16, 18, 20, 24):
        m = n // 2
        s = schedule([PITCH] * (m - 1), [EA] * (m - 1))
        need(s == [UNIT_ROW * tri(m - i) for i in range(1, m + 1)], "equal bays must give triangular numbers")
        for k_row in (Q(1, 10), Q(267, 25), Q(1000), Q(10) ** 6):
            f = solve([[1 / k_row + si] for si in s], [UNIT_ROW] * (m - 1), P_ULT)
            need(all(x[0] == P_ULT / m for x in f), "sleeved rows must share exactly equally")
            f0 = solve([[1 / k_row]] * m, [UNIT_ROW] * (m - 1), P_ULT)
            need(f0[0][0] > P_ULT / m, "without sleeves the first row must carry more than average")
            rows += m
    return {"random_schedules_checked_exactly": cases, "exact_linear_row_loads_equal": rows}


def nonlinear_check() -> dict:
    """Independent numerical route: solve for the loads instead of substituting them."""
    m, F = 8, float(P_ULT) / 8
    s = [float(UNIT_ROW) * tri(m - i) for i in range(1, m + 1)]
    bays = [float(UNIT_ROW)] * (m - 1)
    laws = {
        "linear": lambda x: x / 10.68,
        "softening_power": lambda x: 0.002 * x ** 2.2,
        "stiffening_sqrt": lambda x: 0.4 * math.sqrt(x),
        "bilinear": lambda x: x / 200 + max(0.0, x - 15) / 6,
    }
    out = {}
    for name, f in laws.items():
        worst_dev, bare = 0.0, 0.0
        for frac in (0.1, 0.5, 1.0):
            load = float(P_ULT) * frac
            got = shoot([(lambda x, si=si: f(x) + si * x) for si in s], bays, load)
            worst_dev = max(worst_dev, max(abs(x * m / load - 1) for x in got))
            plain = shoot([f] * m, bays, load)
            bare = max(bare, max(plain) * m / load)
        need(worst_dev < 1e-6, f"{name}: sleeved rows must share equally")
        out[name] = {"sleeved_peak_error_below": 1e-6, "bare_peak": round(bare, 4)}
    # Set clearances instead of springs: equal at the target load, and no row above that load before it.
    h = [F * si for si in s]
    for name, f in laws.items():
        for frac in (0.2, 0.4, 0.6, 0.8333, 1.0):
            got = shoot([(lambda x, hi=hi: hi + f(x)) for hi in h], bays, float(P_ULT) * frac)
            need(max(got) <= F * (1 + 1e-6), f"{name}: staged clearances let a row pass its target load early")
        need(max(abs(x / F - 1) for x in got) < 1e-6, f"{name}: staged clearances must be equal at the target load")
    return out


def controls() -> dict:
    """Wrong designs. Each one must break the 16-dowel limit of about 1.021 at every stiffness tried."""
    n, cap = 16, limit(16)
    good = tri_sleeves(n)
    mean = sum(good) / len(good)
    sets = {
        "correct_schedule": good,
        "no_sleeves": [0.0] * len(good),
        "uniform_sleeves_same_total": [mean] * len(good),
        "schedule_reversed": good[::-1],
        "sleeves_cut_for_chord_EA_50pct_too_high": [s / 1.5 for s in good],
        "sleeves_cut_for_chord_EA_50pct_too_low": [s / 0.5 for s in good],
    }
    out = {}
    for name, s in sets.items():
        vals = {f"{k:.2f}": peak(group(n, k, s)) for k in STIFFNESSES}
        fails = [v[0] > cap for v in vals.values()]
        need(not any(fails) if name == "correct_schedule" else all(fails), f"control {name} did not behave")
        out[name] = {k: {"peak": round(v[0], 4), "row": v[1]} for k, v in vals.items()}
        if name == "correct_schedule":
            need(all(abs(v[0] - 1) < 1e-9 for v in vals.values()), "correct schedule must be equal")
            for v in out[name].values():
                v["row"] = 0                      # all rows equal; the largest is rounding noise
    return out


def tolerance_tables() -> dict:
    boxes = {
        "dowel_5": dict(dowel=.05), "dowel_10": dict(dowel=.10), "dowel_20": dict(dowel=.20), "dowel_30": dict(dowel=.30),
        "sleeve_2": dict(sleeve=.02), "sleeve_5": dict(sleeve=.05), "sleeve_10": dict(sleeve=.10),
        "chord_2": dict(chord=.02), "chord_5": dict(chord=.05),
        "tight_dowel5_sleeve2_chord1": dict(dowel=.05, sleeve=.02, chord=.01),
        "good_dowel10_sleeve5_chord2": dict(dowel=.10, sleeve=.05, chord=.02),
        "loose_dowel20_sleeve5_chord3": dict(dowel=.20, sleeve=.05, chord=.03),
        "mismatch_100ue": dict(strain=1e-4), "mismatch_300ue": dict(strain=3e-4),
        "gap_0.05mm": dict(gap=.05), "gap_0.10mm": dict(gap=.10),
    }
    peaks = {}
    for n in (16, 18, 20, 24):
        cap = limit(n)
        peaks[str(n)] = {"limit": round(cap, 4), "boxes": {
            name: {f"{k:.2f}": round(worst(n, k, **b)[0], 3) for k in STIFFNESSES} for name, b in boxes.items()}}
    allowed = {}
    for n in (16, 18, 20, 24):
        cap = limit(n)
        allowed[str(n)] = {f"{k:.2f}": {
            "dowel_pct": round(100 * largest(lambda t: worst(n, k, dowel=t)[0], cap, .9), 2),
            "sleeve_pct": round(100 * largest(lambda t: worst(n, k, sleeve=t)[0], cap, .9), 2),
            "chord_pct": round(100 * largest(lambda t: worst(n, k, chord=t)[0], cap, .9), 2),
            "gap_mm": round(largest(lambda t: worst(n, k, gap=t)[0], cap, 5.), 3),
            "mismatch_ue": round(1e6 * largest(lambda t: worst(n, k, strain=t)[0], cap, 5e-3), 0),
            "concrete_stretch_ue": round(1e6 * largest(lambda t: worst(n, k, stretch=t)[0], cap, 5e-3), 0),
        } for k in STIFFNESSES}
    spare = []
    for s0 in (0.0, 0.05, 0.1, 0.2, 0.3):
        row = {"spare_mm_per_kN_per_dowel": s0}
        for n in (16, 18, 20):
            row[f"extra_slip_mm_{n}"] = round(float(P_ULT) / n * s0, 2)
            row[f"dowel_pct_allowed_{n}"] = {
                f"{k:.2f}": round(100 * largest(lambda t: worst(n, k, dowel=t, spare=s0)[0], limit(n), .9), 1)
                for k in STIFFNESSES}
        spare.append(row)
    any_k = {}
    for n in (16, 18, 20, 24):
        any_k[str(n)] = {"limit": round(limit(n), 3)}
        for name, box in (("tight", dict(dowel=.05, sleeve=.02, chord=.01)),
                          ("good", dict(dowel=.10, sleeve=.05, chord=.02)),
                          ("loose", dict(dowel=.20, sleeve=.05, chord=.03))):
            for s0 in (0.0, 0.1, 0.3):
                v, k = worst_any_k(n, spare=s0, **box)
                any_k[str(n)][f"{name}_spare{s0}"] = {"peak": round(v, 3), "passes": v <= limit(n)}
    # Everything at once: dowel, sleeve, chord, fit gap and strain mismatch.
    combined = {}
    for n in (18, 20, 24):
        for s0 in (0.0, 0.1, 0.2, 0.3, 0.4):
            combined[f"{n}_spare{s0}"] = {f"{k:.2f}": round(worst(
                n, k, dowel=.10, sleeve=.05, chord=.02, gap=.05, strain=2e-4, spare=s0)[0], 3) for k in STIFFNESSES}
            v = worst_any_k(n, dowel=.10, sleeve=.05, chord=.02, gap=.05, strain=2e-4, spare=s0)[0]
            lost = math.isinf(v)
            combined[f"{n}_spare{s0}"]["any_k"] = "a dowel loses contact" if lost else round(v, 3)
            combined[f"{n}_spare{s0}"]["passes_any_k"] = v <= limit(n)
    # The set above only lets the concrete shorten. Warming and bending lengthen it, and load the last row.
    either = {}
    for n, name, box in ((18, "tight", dict(dowel=.05, sleeve=.02, chord=.01)),
                         (18, "good", dict(dowel=.10, sleeve=.05, chord=.02)),
                         (20, "good", dict(dowel=.10, sleeve=.05, chord=.02))):
        for s0 in (0.1, 0.2, 0.3, 0.4):
            full = dict(box, gap=.05, strain=2e-4, stretch=2e-4, spare=s0)
            scan = [(worst(n, k, **full)[0], k) for k in K_SCAN]
            need(all(math.isfinite(v) for v, _ in scan), "a dowel lost contact")
            bad = [k for v, k in scan if v > limit(n)]
            either[f"{n}_{name}_spare{s0}"] = {
                "any_k": round(max(scan)[0], 3), "limit": round(limit(n), 3), "passes_any_k": not bad,
                "first_failing_k_tried": round(bad[0], 2) if bad else None,
                "extra_slip_mm": round(float(P_ULT) / n * s0, 2)}
    return {"peaks": peaks, "largest_single_tolerance": allowed, "spare_sleeve": spare,
            "any_stiffness_0.1_to_1e5": any_k, "all_together_10_5_2_gap0.05_mismatch200ue": combined,
            "all_together_gap0.05_mismatch_plus_or_minus_200ue": either}


def monte_carlo(n=18, k=20.0, trials=4000) -> dict:
    """Random parts inside the same box. Must never beat the corner. Shows how rare the corner is."""
    rng = random.Random(7)
    box = dict(dowel=.10, sleeve=.05, chord=.02)
    m, top = n // 2, []
    sl = tri_sleeves(n)
    for _ in range(trials):
        rows = [[1 / (k * (1 + rng.uniform(-.1, .1))) + s * (1 + rng.uniform(-.05, .05)) for _ in range(2)] for s in sl]
        bays = [float(UNIT_ROW) / (1 + rng.uniform(-.02, .02)) for _ in range(m - 1)]
        top.append(peak(solve(rows, bays, float(P_ULT)))[0])
    top.sort()
    corner = worst(n, k, **box)[0]
    need(top[-1] <= corner + 1e-12, "a random sample beat the claimed worst case")
    # The combined box with gaps and mismatch of either sign: random corners must not beat it either.
    full = dict(dowel=.10, sleeve=.05, chord=.02, gap=.05, strain=2e-4, stretch=2e-4)
    claim, seen = worst(n, k, **full)[0], 0.0
    for _ in range(trials):
        pick = lambda t: rng.choice((-t, t))
        rows = [[1 / (k * (1 + pick(.1))) + s * (1 + pick(.05)) for _ in range(2)] for s in sl]
        gaps = [[rng.choice((0.0, .05)) for _ in range(2)] for _ in range(m)]
        bays = [float(UNIT_ROW) / (1 + pick(.02)) for _ in range(m - 1)]
        e = rng.choice((-2e-4, 0.0, 2e-4)) * float(PITCH)
        seen = max(seen, peak(solve(rows, bays, float(P_ULT), gaps, [e] * (m - 1)))[0])
    need(seen <= claim + 1e-12, "a random corner beat the claimed combined worst case")
    return {"n": n, "k": k, "box": "10/5/2", "median": round(top[trials // 2], 3),
            "p95": round(top[int(.95 * trials)], 3), "largest_seen": round(top[-1], 3), "corner": round(corner, 3)}


def creep() -> dict:
    """Sleeves creep by (1+phi) under the sustained load, dowels do not. The last 20 percent of load
    (sustained to factored) is then shared as if there had been no creep."""
    out = {}
    for n in (16, 18, 20):
        lim = limits(n)
        for k in STIFFNESSES:
            fn = lambda phi: peak(group(n, k, tri_sleeves(n, 1 + phi)))[0]
            ratio = float(P_SUS / P_ULT)
            total = lambda phi: ratio * fn(phi) + 1 - ratio
            phi_max = largest(total, min(lim["steel_trilinear"], lim["steel_5_3"]), 5.0)
            need(phi_max is not None, "zero creep must pass")
            out[f"{n}_{k:.2f}"] = {
                "sustained_peak": {str(p): round(fn(p), 3) for p in (0.05, 0.2, 0.5, 1.0)},
                "factored_peak": {str(p): round(total(p), 3) for p in (0.05, 0.2, 0.5, 1.0)},
                "largest_phi_steel": round(phi_max, 3),
                "peak_row_at_phi_0.5": peak(group(n, k, tri_sleeves(n, 1.5)))[1],
            }
    return out


def staged_clearance() -> dict:
    """Set clearances h_i = (P/m)(g/EA) T(m-i) and plain dowels: no springs at all."""
    out = {"clearance_mm": {str(n): [round(float(P_ULT) / n * float(UNIT_DOWEL) * tri(n // 2 - i), 3)
                                     for i in range(1, n // 2 + 1)] for n in (16, 18, 20)}}
    m, n = 8, 16
    h = [float(P_ULT) / n * float(UNIT_DOWEL) * tri(m - i) for i in range(1, m + 1)]
    sus = {}
    for k in STIFFNESSES:
        f = shoot([(lambda x, hi=hi: hi + x / (2 * k)) for hi in h], [float(UNIT_ROW)] * (m - 1), float(P_SUS))
        sus[f"{k:.2f}"] = {"largest_row_over_average": round(max(f) * m / float(P_SUS), 3),
                           "row": f.index(max(f)) + 1}
        need(max(f) <= float(P_ULT) / m * (1 + 1e-9), "a row passed its target load early")
    out["at_sustained_load_16"] = sus
    out["worst_16_18_20"] = {f"{n}_{k:.2f}": {
        "good_10_5_2": round(worst(n, k, dowel=.1, sleeve=.05, chord=.02, staged=True)[0], 3),
        "gap_0.10mm": round(worst(n, k, gap=.1, staged=True)[0], 3),
        "gap_allowed_mm": round(largest(lambda t: worst(n, k, gap=t, staged=True)[0], limit(n), 5.), 3),
    } for n in (16, 18, 20) for k in STIFFNESSES}
    return out


def slip_and_prestress() -> dict:
    """Extra chord travel, and what the stressing order does.

    The chord is 5600 mm long (cfrp-truss), so 5600 - 2 x zone lies between the two first rows. If that
    length is locked at 3200 microstrain and each first row then moves in by z P / P_SUS, the force left
    is P_SUS / (1 + 2 z EA / (P_SUS free)).
    """
    out = {}
    free = lambda m: 5600 - 2 * 220 * (m - 1)
    lost = lambda z, m: 1 - 1 / (1 + 2 * z * float(EA) / (float(P_SUS) * free(m)))
    for n in (16, 18, 20):
        m = n // 2
        z = float(UNIT_DOWEL) * tri(m - 1) / n
        ult, sus = float(P_ULT) * z, float(P_SUS) * z
        out[str(n)] = {"zone_stretch_ultimate_mm": round(ult, 3), "zone_stretch_sustained_mm": round(sus, 3),
                       "zone_length_mm": 220 * (m - 1),
                       "free_chord_mm": free(m),
                       "travel_both_ends_over_free_chord_ue": round(2 * sus / free(m) * 1e6, 0),
                       "prestress_lost_if_taken_up_after_locking": round(lost(sus, m), 3)}
    # Stressing order. If the dowels are set in a chord that is already stretched by P/EA and the
    # jack outside the last row is then released, each bay has a mismatch of -P/EA and row m leads.
    m, n, res = 8, 16, {}
    e = [-float(P_ULT / EA * PITCH)] * (m - 1)
    good = tri_sleeves(n)
    for name, s in (("no_sleeves", [0.0] * m), ("triangular", good), ("triangular_reversed", good[::-1])):
        res[name] = {f"{k:.2f}": {"peak": round(v, 3), "row": r if v > 1 + 1e-9 else 0}
                     for k in STIFFNESSES for v, r in [peak(group(n, k, s, mismatch=e))]}
    need(all(abs(v["peak"] - 1) < 1e-9 for v in res["triangular_reversed"].values()), "reversed schedule must suit release")
    need(all(v["peak"] > 1.5 and v["row"] == 8 for v in res["triangular"].values()), "wrong order must load the last row")
    out["dowels_set_after_stressing_then_released"] = res
    # At such an end the later load still arrives at row 1. One schedule can be exact at one load only.
    ends, rho = {}, float(P_SUS / P_ULT)
    for n in (16, 20):
        m = n // 2
        e = [-float(P_SUS / EA * PITCH)] * (m - 1)
        for s0 in (0.0, 0.1, 0.2):
            at_release = tri_sleeves(n, spare=s0)[::-1]
            at_ult = [0.0]
            for j in range(m - 1, 0, -1):
                at_ult.append(at_ult[-1] + float(UNIT_DOWEL) * ((m - j) - m * rho))
            at_ult = [s - min(at_ult) + s0 for s in at_ult[::-1]]
            row = {}
            for k in STIFFNESSES:
                go = lambda s, load: max(max(f) for f in group(n, k, s, load=load, mismatch=e)) * n / float(P_ULT)
                need(abs(go(at_release, float(P_SUS)) - rho) < 1e-9, "reversed schedule must be equal at release")
                need(abs(go(at_ult, float(P_ULT)) - 1) < 1e-9, "second schedule must be equal at factored load")
                need(go(at_ult, float(P_SUS)) <= 1, "second schedule must not overload a row at release")
                row[f"{k:.2f}"] = round(go(at_release, float(P_ULT)), 3)
            ends[f"{n}_spare{s0}"] = {"peak_at_factored_load_if_cut_for_release": row,
                                      "per_dowel_mm_per_kN_if_cut_for_factored_load": [round(s, 5) for s in at_ult]}
    out["dowels_set_after_stressing_then_loaded_to_factored"] = ends
    out["loss_from_dowel_slip_after_release"] = {
        f"{k:.2f}": round(lost(float(P_SUS) / 16 / k, 8), 3) for k in STIFFNESSES}
    return out


def beam_bending() -> dict:
    """What the beam's own bending does to the sharing. A rough estimate, not a beam design.

    6 m span, uniform load, 300 x 600 beam, 1500 mm2 of steel at 520 mm, chord at 590 mm. Load added
    after fitting takes midspan moment from 55 to 175 kN m (the cfrp-truss service case). The concrete
    beside the chord lengthens by moment / stiffness; the chord's own squeeze is already in 1 + r.
    """
    ec, b, h, d, df, n_as = 4.7 * math.sqrt(35), 300.0, 600.0, 520.0, 590.0, 200 / (4.7 * math.sqrt(35)) * 1500
    c = (-n_as + math.sqrt(n_as ** 2 + 2 * b * n_as * d)) / b
    icr = b * c ** 3 / 3 + n_as * (d - c) ** 2
    per = {"uncracked": (df - h / 2) / (ec * b * h ** 3 / 12), "cracked": (df - c) / (ec * icr)}   # strain per kN mm
    out = {"added_midspan_moment_kNm": 120, "midspan_stretch_ue": {q: round(120e3 * v * 1e6) for q, v in per.items()}}
    def profile(m, v):                                                     # stretch at each bay centre
        x = [200 + 220 * (m - i) - 110 for i in range(1, m)]               # distance from the support
        return [120e3 * v * 4 * a * (6000 - a) / 6000 ** 2 for a in x]

    for n, s0 in ((16, 0.0), (20, 0.1), (20, 0.2), (20, 0.4)):
        m = n // 2
        for q, v in per.items():
            e = [-x * float(PITCH) for x in profile(m, v)]
            res = {}
            for k in STIFFNESSES:
                f = group(n, k, tri_sleeves(n, spare=s0), mismatch=e)
                res[f"{k:.2f}"] = "a row loses contact" if min(map(min, f)) < 0 else round(peak(f)[0], 3)
            out[f"{n}_spare{s0}_{q}"] = res
    # Bending on top of the full tolerance set, 20 dowels: 10/5/2 %, 0.05 mm slack, 200 microstrain either way.
    both = {}
    for q, v in per.items():
        for s0 in (0.1, 0.2, 0.3, 0.4):
            top = worst_any_k(20, dowel=.10, sleeve=.05, chord=.02, gap=.05, strain=2e-4, stretch=2e-4,
                              spare=s0, bend=profile(10, v))[0]
            need(math.isfinite(top), "a dowel lost contact")
            both[f"{q}_spare{s0}"] = {"any_k": round(top, 3), "passes_any_k": top <= limit(20)}
    out["20_dowels_bending_plus_all_tolerances"] = both
    return out


def ungraded_springs() -> dict:
    """The fair rival: the same soft spring at every dowel, no grading, judged by the same tolerances."""
    out, scan = {}, K_SCAN[::2]
    full = dict(dowel=.10, sleeve=.05, chord=.02, gap=.05, strain=2e-4, stretch=2e-4)
    for n in (16, 18, 20, 24):
        row = {}
        for name, box in (("perfect_parts", {}), ("all_tolerances", full)):
            peak_at = lambda c: max(worst(n, k, plain=True, spare=c, **box)[0] for k in scan)
            lo, hi = 0.0, 60.0
            if peak_at(hi) > limit(n):
                row[name] = "no spring up to 60 mm/kN passes"
                continue
            for _ in range(30):
                mid = 0.5 * (lo + hi)
                lo, hi = (mid, hi) if peak_at(mid) > limit(n) else (lo, mid)
            row[name] = {"mm_per_kN_per_dowel": round(hi, 3), "travel_mm": round(hi * float(P_ULT) / n, 1)}
        out[str(n)] = row
    first = lambda n, s0: round(tri_sleeves(n, spare=s0)[0] * float(P_ULT) / n, 1)
    out["graded_for_comparison"] = {
        "20_spare0.2": {"any_k": round(worst_any_k(20, spare=.2, **full)[0], 3), "first_row_travel_mm": first(20, .2)},
        "24_spare0.05": {"any_k": round(worst_any_k(24, spare=.05, **full)[0], 3), "first_row_travel_mm": first(24, .05)}}
    need(all(v["any_k"] <= limit(int(k[:2])) for k, v in out["graded_for_comparison"].items()), "graded rows must pass")
    return out


def concrete_flex() -> dict:
    """How much the beam itself shortens under the chord, at chord level (uncracked, 300 x 600)."""
    ec, area, inertia, e = 4.7 * math.sqrt(35), 300 * 600.0, 300 * 600.0 ** 3 / 12, 290.0
    r = float(EA) * (1 / (ec * area) + e * e / (ec * inertia))
    ea_eff = float(EA) / (1 + r)
    return {"r": round(r, 4), "schedule_factor_1_plus_r": round(1 + r, 4),
            "peak_16_if_ignored": {f"{k:.2f}": round(peak(group(16, k, tri_sleeves(16), ea=ea_eff))[0], 4) for k in STIFFNESSES}}


def groove_bond() -> dict:
    """Epoxy left bonded between the rows, as springs every 10 mm. Assumed: shear modulus 1000 MPa,
    2 mm thick, on three sides of two 12 x 20 mm grooves; also a bond ten times softer."""
    out, k, per, dx = {}, 20.0, 2 * (2 * 20 + 12), 10
    s = tri_sleeves(16)
    for name, stiff in (("assumed_bond", 0.5), ("ten_times_softer", 0.05)):
        nodes = []
        for x in range(0, 1540 + dx, dx):
            node = [1 / (stiff * per * dx)]
            if x % 220 == 0:
                node += [1 / k + s[x // 220]] * 2
            nodes.append(node)
        f = solve(nodes, [dx / float(EA)] * (len(nodes) - 1), float(P_ULT))
        bond = sum(x[0] for x in f)
        tau = max(x[0] for x in f) * 1000 / (per * dx)
        out[name] = {"load_carried_by_bond": round(bond / float(P_ULT), 3), "largest_bond_stress_MPa": round(tau, 1),
                     "chord_load_when_bond_reaches_2.662MPa_kN": round(float(P_ULT) * 2.662 / tau, 1),
                     "first_row_slip_mm": round(f[0][1] * (1 / k + s[0]), 3)}
        need(bond / float(P_ULT) > 0.9, "an intact bond should carry nearly everything")
    return out


def disc_load(De, Di, t, h0, s):
    """Load in kN of one disc spring at deflection s (Almen-Laszlo, the DIN 2092 formula)."""
    d = De / Di
    k1 = ((d - 1) / d) ** 2 / ((d + 1) / (d - 1) - 2 / math.log(d)) / math.pi
    return 4 * 206 / (1 - 0.3 ** 2) * t ** 4 / (k1 * De ** 2) * s / t * ((h0 / t - s / t) * (h0 / t - s / (2 * t)) + 1)


def hardware() -> dict:
    n, F = 16, float(P_ULT) / 16
    unit, m = float(UNIT_DOWEL), 8
    rows = [{"row": i, "compliance_mm_per_kN": round(unit * tri(m - i), 5),
             "rate_kN_per_mm": round(1 / (unit * tri(m - i)), 2) if i < m else None,
             "travel_at_ultimate_mm": round(F * unit * tri(m - i), 3),
             "stored_energy_J": round(0.5 * F * F * unit * tri(m - i), 2)} for i in range(1, m + 1)]
    # 50 x 25.4 x 3 disc: catalogue 12.0 kN at 0.75 h0. Smallest single DIN disc that carries 11.28 kN.
    cat = disc_load(50, 25.4, 3, 1.1, 0.825)
    need(abs(cat / 12.0 - 1) < 0.02, "disc formula must match the catalogue value")
    s = 0.0
    while disc_load(50, 25.4, 3, 1.1, s) < F:
        s += 1e-4
    secant = s / F
    small = disc_load(16, 8.2, 0.9, 0.35, 0.75 * 0.35)
    # Build each row from single discs, nested pairs and nested triples in series; nearest fit.
    options = sorted({(a + b / 2 + c / 3, a + 2 * b + 3 * c, a, b, c) for a in range(5) for b in range(3) for c in range(3)})
    picks = []
    for i in range(1, m + 1):
        t = unit * tri(m - i) / secant
        picks.append(min(options, key=lambda o: (abs(o[0] - t), o[1])))
    built = [p[0] * secant for p in picks]
    pk = {f"{k:.2f}": round(peak(group(16, k, built))[0], 3) for k in STIFFNESSES}
    height = lambda p: sum(q * (4.1 + 3 * (w - 1)) for q, w in zip(p[2:], (1, 2, 3)))
    # Elastomer ring round the dowel: bearing on 8 mm x 20 mm of chord depth; wall for 15 % strain.
    bearing = F * 1000 / (8 * 20)
    # Uniform soft sleeves instead of the schedule.
    fn = lambda c: peak(group(16, float(K_LOW), [c] * m))[0]
    lo, hi = 0.0, 100.0
    for _ in range(60):
        mid = .5 * (lo + hi)
        lo, hi = (mid, hi) if fn(mid) > limit(16) else (lo, mid)
    return {
        "load_per_dowel_kN": round(F, 3), "rows": rows,
        "identical_springs_in_series": {"counts": [tri(m - i) for i in range(1, m + 1)], "total_per_line": sum(tri(m - i) for i in range(1, m + 1)),
                                        "rate_each_kN_per_mm": round(1 / unit, 1), "travel_each_mm": round(F * unit, 4)},
        "disc_16x8.2x0.9_load_at_0.75h0_kN": round(small, 2), "nested_needed_for_M8_size": math.ceil(F / small),
        "disc_50x25.4x3": {"load_at_0.75h0_kN": round(cat, 2), "catalogue_kN": 12.0, "travel_at_load_mm": round(s, 3),
                           "discs_per_row": [p[1] for p in picks], "singles_pairs_triples": [list(p[2:]) for p in picks],
                           "stack_height_mm": [round(height(p), 1) for p in picks], "peak_with_these_stacks": pk},
        "energy_first_row_per_dowel_J": rows[0]["stored_energy_J"],
        "least_steel_cm3_at_800MPa_uniform_stress": round(rows[0]["stored_energy_J"] / (800 ** 2 / (2 * 205000)), 1),
        "elastomer_ring": {"bearing_MPa_on_8x20": round(bearing, 1), "wall_mm_for_15pct_strain": round(rows[0]["travel_at_ultimate_mm"] / 0.15, 1)},
        "uniform_sleeve_for_1.021": {"compliance_mm_per_kN": round(hi, 3), "travel_mm": round(F * hi, 1)},
    }


UPSTREAM = {
    "source": "cfrp-truss pull request 13, commit 4102e37, rerun 2026-12-22 in a separate worktree",
    "assumes": "equal sharing",
    "16": {"concrete_interaction": 0.6382, "steel_5_3": 0.8625, "steel_trilinear": 1.1753, "failing_gates": [], "peak_allowed": 1.021},
    "18": {"concrete_interaction": 0.5252, "steel_5_3": 0.7087, "steel_trilinear": 1.0447, "failing_gates": [], "peak_allowed": 1.1486},
    "20": {"concrete_interaction": 0.4411, "steel_5_3": 0.5946, "steel_trilinear": 0.9403, "failing_gates": [], "peak_allowed": 1.2762},
}


def rerun_upstream(folder: str) -> None:
    sys.path.insert(0, str(Path(folder).resolve() / "studies" / "dowel-site-tolerance"))
    import dowel_site_tolerance as up
    for n in (16, 18, 20):
        res = up.run(n)
        margin = min(up.lead_row_margin(n).values())
        print(f"upstream {n} dowels, equal sharing: failing gates {up.failing(res) or 'none'}, "
              f"concrete {res['interaction_5_3']}, steel 5/3 {res['dowel_material_interaction_5_3']}, "
              f"trilinear {res['dowel_material_interaction_trilinear']}, first row may carry {margin:.4f}")
        need(abs(margin - limit(n)) < 2e-3, "upstream limit differs from this script's")
        need(abs(float(up.lead_row_peaking(n)) - peak(group(n, float(K_LOW), [0.0] * (n // 2)))[0]) < 1e-9, "row models differ")
        if str(n) in UPSTREAM:
            need(res["interaction_5_3"] == UPSTREAM[str(n)]["concrete_interaction"]
                 and res["dowel_material_interaction_trilinear"] == UPSTREAM[str(n)]["steel_trilinear"]
                 and up.failing(res) == [], "recorded upstream values are out of date")


def build() -> dict:
    lim = {str(n): {k: round(v, 4) for k, v in limits(n).items()} for n in (16, 18, 20, 24)}
    for n in ("16", "18", "20"):
        need(abs(min(lim[n].values()) - UPSTREAM[n]["peak_allowed"]) < 1e-3, "limits disagree with cfrp-truss")
    bare = {str(n): {f"{k:.2f}": round(peak(group(n, k, [0.0] * (n // 2)))[0], 4) for k in STIFFNESSES} for n in (16, 18, 20, 24)}
    declared = {str(k): {str(n): round(peak(group(n, k, [0.0] * (n // 2)))[0], 3) for n in (16, 18, 20)} for k in (1.4, 16.7)}
    return {
        "schema": "cf-world.sleeved-anchor.v1",
        "evidence": "calculation only; nothing here has been built or tested",
        "inputs": {"P_ult_kN": str(P_ULT), "P_sus_kN": str(P_SUS), "EA_kN": str(EA), "pitch_mm": str(PITCH), "across": ACROSS,
                   "unit_row_mm_per_kN": str(UNIT_ROW), "unit_dowel_mm_per_kN": str(UNIT_DOWEL), "k_low_kN_per_mm": str(K_LOW)},
        "exact": exact_checks(), "nonlinear": nonlinear_check(), "limits": lim, "peak_without_sleeves": bare,
        "peak_without_sleeves_at_declared_M8_stiffness": declared,
        "upstream_gates": UPSTREAM, "controls": controls(), "tolerance": tolerance_tables(), "monte_carlo": monte_carlo(),
        "creep": creep(), "staged_clearance": staged_clearance(), "slip": slip_and_prestress(),
        "concrete": concrete_flex(), "beam_bending": beam_bending(),
        "ungraded_springs": ungraded_springs(), "groove_bond": groove_bond(), "hardware": hardware(),
    }


def same(a, b, path="") -> None:
    if isinstance(a, dict) and isinstance(b, dict):
        need(a.keys() == b.keys(), f"different keys at {path or 'top'}")
        for k in a:
            same(a[k], b[k], f"{path}/{k}")
    elif isinstance(a, list) and isinstance(b, list):
        need(len(a) == len(b), f"different length at {path}")
        for i, (x, y) in enumerate(zip(a, b)):
            same(x, y, f"{path}/{i}")
    elif type(a) in (int, float) and type(b) in (int, float):
        need(abs(a - b) <= 1e-9 * max(1.0, abs(a)), f"{path}: {a} recomputed, {b} on file")
    else:
        need(type(a) is type(b) and a == b, f"{path}: {a!r} recomputed, {b!r} on file")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--write", nargs="?", const=str(CERT))
    ap.add_argument("--check", nargs="?", const=str(CERT))
    ap.add_argument("--upstream")
    args = ap.parse_args(argv)
    try:
        cert = json.loads(json.dumps(build()))
        if args.upstream:
            rerun_upstream(args.upstream)
        if args.write:
            Path(args.write).write_text(json.dumps(cert, indent=1) + "\n", encoding="utf-8")
            print(f"wrote {args.write}")
        elif args.check:
            same(cert, json.loads(Path(args.check).read_text(encoding="utf-8")))
            print("certificate matches a fresh calculation")
        elif not args.upstream:
            print(json.dumps(cert, indent=1))
    except (CheckFailed, OSError, ValueError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
