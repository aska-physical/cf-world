#!/usr/bin/env python3
"""Turn the lattice inside the mast: what it saves in stowage, what it costs in stiffness.

Standard library only. Three parts:
  1. exact: the cable ratio that makes the lattice isotropic, with its minimal polynomial;
  2. exact: how much a straight line of cells shortens in the fold, for any direction,
     and which fold path gets there without stretching a cable;
  3. float: bending and twisting stiffness of finite, open-sided sections, one
     repeating bay at a time, for four choices of mast axis.

  python3 -I -B turned_mast.py --write    recompute and store certificate.json
  python3 -I -B turned_mast.py --check    recompute and compare with certificate.json

Units: lengths in cells, stiffness in rho_bar * E1 (relative density times
strut modulus), mass in rho_bar * strut density.
"""

from __future__ import annotations

import argparse
import itertools
import json
import math
import sys
from fractions import Fraction as Fr
from pathlib import Path
from typing import Any, Callable

HERE = Path(__file__).resolve().parent
CERT = HERE / "certificate.json"
SQ2 = math.sqrt(2.0)


class CheckFailure(RuntimeError):
    """A failed check, raised explicitly so python3 -O cannot strip it."""


def require(ok: bool, message: str) -> None:
    if not ok:
        raise CheckFailure(message)


# --------------------------------------------------------------------------
# 1. Exact isotropy.
#
# Numbers are a + b*sqrt2 + (c + d*sqrt2)*beta with rational a, b, c, d, and
# beta^2 = P*beta - Q, P = 27 + 20 sqrt2, Q = 10 + 7 sqrt2.
# --------------------------------------------------------------------------
Q2 = tuple[Fr, Fr]
P_BETA: Q2 = (Fr(27), Fr(20))
Q_BETA: Q2 = (Fr(10), Fr(7))
BETA = 0.5 * (27.0 + 20.0 * SQ2 - math.sqrt(1489.0 + 1052.0 * SQ2))


def m2(x: Q2, y: Q2) -> Q2:
    return (x[0] * y[0] + 2 * x[1] * y[1], x[0] * y[1] + x[1] * y[0])


def a2(x: Q2, y: Q2) -> Q2:
    return (x[0] + y[0], x[1] + y[1])


def n2(x: Q2) -> Q2:
    return (-x[0], -x[1])


def i2(x: Q2) -> Q2:
    norm = x[0] ** 2 - 2 * x[1] ** 2
    return (x[0] / norm, -x[1] / norm)


class F:
    """Element of the field Q(sqrt2)(beta)."""

    __slots__ = ("u", "v")

    def __init__(self, u: Q2 = (Fr(0), Fr(0)), v: Q2 = (Fr(0), Fr(0))) -> None:
        self.u, self.v = u, v

    def __add__(self, o: "F") -> "F":
        return F(a2(self.u, o.u), a2(self.v, o.v))

    def __neg__(self) -> "F":
        return F(n2(self.u), n2(self.v))

    def __sub__(self, o: "F") -> "F":
        return self + (-o)

    def __mul__(self, o: "F") -> "F":
        vv = m2(self.v, o.v)
        return F(a2(m2(self.u, o.u), n2(m2(vv, Q_BETA))), a2(a2(m2(self.u, o.v), m2(self.v, o.u)), m2(vv, P_BETA)))

    def inv(self) -> "F":
        # conjugate of u + v*beta is (u + v*P) - v*beta
        conj = F(a2(self.u, m2(self.v, P_BETA)), n2(self.v))
        norm = self * conj
        require(norm.v == (0, 0) and norm.u != (0, 0), "field inverse of zero")
        s = i2(norm.u)
        return F(m2(conj.u, s), m2(conj.v, s))

    def zero(self) -> bool:
        return self.u == (0, 0) and self.v == (0, 0)

    def __float__(self) -> float:
        return float(self.u[0]) + float(self.u[1]) * SQ2 + (float(self.v[0]) + float(self.v[1]) * SQ2) * BETA


def fq(a: Any, b: Any = 0) -> F:
    return F((Fr(a), Fr(b)))


BETA_F = F((Fr(0), Fr(0)), (Fr(1), Fr(0)))

# One cell: nodes 0,1,2 at +s e_a and 3,4,5 at -s e_a, s = 1 - 1/sqrt2.
# Every bar is (node, cell offset, node, cell offset, kind).
Cell = tuple[int, int, int]


def prototype_bars() -> list[tuple[int, Cell, int, Cell, str]]:
    o: Cell = (0, 0, 0)
    e: list[Cell] = [(1, 0, 0), (0, 1, 0), (0, 0, 1)]
    out: list[tuple[int, Cell, int, Cell, str]] = []
    for a, b in ((0, 1), (0, 2), (1, 2)):
        for i, j in itertools.product((a, a + 3), (b, b + 3)):
            out.append((i, o, j, o, "edge"))
        ab: Cell = tuple(p + q for p, q in zip(e[a], e[b]))  # type: ignore[assignment]
        out += [(a, o, b + 3, ab, "cable"), (b, o, a + 3, ab, "cable"),
                (a + 3, e[a], b + 3, e[b], "cable"), (b, e[a], a, e[b], "cable")]
    out += [(a, o, a + 3, e[a], "link") for a in range(3)]
    return out


BARS = prototype_bars()


def exact_stiffness(beta: F) -> dict[tuple[int, int], F]:
    """All 21 elastic constants of the infinite lattice, times 6 sqrt2 + 12 beta.

    The full 18-freedom cell problem is solved with exact field arithmetic. No
    symmetry is assumed. Order: 11, 22, 33, 23, 13, 12 (engineering shear).
    """
    s = (Fr(1), Fr(-1, 2))
    zero, one = fq(0), fq(1)
    size, wide = 18, 24
    m = [[zero] * wide for _ in range(size)]
    h = [[zero] * 6 for _ in range(6)]
    pairs = [(0, 0), (1, 1), (2, 2), (1, 2), (0, 2), (0, 1)]
    # area / length^3: a bar with end separation d has stiffness (A/l^3) d d^T
    short = fq(-1, 1)
    cube = (short * short * short).inv()
    weight = {"edge": cube, "link": fq(0, 2) * cube, "cable": beta}
    for i, ci, j, cj, kind in BARS:
        d = []
        for k in range(3):
            si = (1 if i < 3 else -1) if i % 3 == k else 0
            sj = (1 if j < 3 else -1) if j % 3 == k else 0
            d.append(F((Fr(cj[k] - ci[k]) + (sj - si) * s[0], (sj - si) * s[1])))
        w = weight[kind]
        g = {3 * i + k: -d[k] for k in range(3)} | {3 * j + k: d[k] for k in range(3)}
        ev = [d[p] * d[q] for p, q in pairs]
        for a, ga in g.items():
            if ga.zero():
                continue
            wga = w * ga
            for b, gb in g.items():
                m[a][b] = m[a][b] + wga * gb
            for c in range(6):
                m[a][18 + c] = m[a][18 + c] - wga * ev[c]
        for a in range(6):
            for b in range(6):
                h[a][b] = h[a][b] + w * ev[a] * ev[b]
    rhs = [[m[a][18 + c] for c in range(6)] for a in range(size)]
    pivots: list[tuple[int, int]] = []
    row = 0
    for col in range(size):
        p = next((r for r in range(row, size) if not m[r][col].zero()), None)
        if p is None:
            continue
        m[row], m[p] = m[p], m[row]
        inv = m[row][col].inv()
        m[row] = [v if v.zero() else v * inv for v in m[row]]
        for r in range(size):
            f = m[r][col]
            if r != row and not f.zero():
                m[r] = [v if w.zero() else v - f * w for v, w in zip(m[r], m[row])]
        pivots.append((row, col))
        row += 1
    require(all(v.zero() for r in range(row, size) for v in m[r]), "uniform strain drives a cell mechanism")
    out = {}
    for a in range(6):
        for b in range(6):
            total = h[a][b]
            for r, c in pivots:
                if not rhs[c][a].zero():
                    total = total - rhs[c][a] * m[r][18 + b]
            out[a, b] = total
    require(not (one - one).v[0], "field arithmetic")
    return out


def isotropy(beta: F) -> dict[str, float]:
    """Cubic check on all 21 constants, then the exact defect 2 C44 - C11 + C12."""
    c = exact_stiffness(beta)
    for a in range(6):
        for b in range(6):
            same = c[0, 0] if a == b < 3 else c[3, 3] if a == b else c[0, 1] if max(a, b) < 3 else fq(0)
            require((c[a, b] - same).zero(), f"constant {a}{b} breaks cubic symmetry")
    defect = c[3, 3] + c[3, 3] - c[0, 0] + c[0, 1]
    vol = 6.0 * SQ2 + 12.0 * float(beta)
    c11, c12, c44 = (float(c[k]) / vol for k in ((0, 0), (0, 1), (3, 3)))
    return {
        "exactly_isotropic": defect.zero(),
        "C11": c11, "C12": c12, "C44": c44,
        "zener_ratio": 2.0 * c44 / (c11 - c12),
        "E": (c11 - c12) * (c11 + 2.0 * c12) / (c11 + c12),
    }


def require_isotropic(beta: F) -> dict[str, float]:
    out = isotropy(beta)
    require(bool(out["exactly_isotropic"]), f"not isotropic: Zener ratio {out['zener_ratio']:.6f}")
    return out


# --------------------------------------------------------------------------
# 2. Exact shortening. L(s) = (2+a) I + u C, a^2 + 2u^2 = 2, rows are lattice vectors.
# --------------------------------------------------------------------------
L1 = ((2, -1, -1), (1, 2, -1), (1, -1, 2))  # closed state, a = 0, u = 1


def dot(x: Any, y: Any) -> Any:
    return sum(p * q for p, q in zip(x, y))


def folded(n: Any) -> tuple[int, int, int]:
    return tuple(sum(n[r] * L1[r][c] for r in range(3)) for c in range(3))  # type: ignore[return-value]


def shortening(n: Any) -> float:
    """Deployed length over stowed length along integer direction n."""
    return (2.0 + SQ2) * math.sqrt(dot(n, n) / dot(folded(n), folded(n)))


LAMBDA_MIN = 0.5 * (9.0 - math.sqrt(17.0))
MAX_SHORTENING = (2.0 + SQ2) / math.sqrt(LAMBDA_MIN)


def require_length_claim(n: Any, claim: float) -> None:
    require(claim <= MAX_SHORTENING, f"{claim} exceeds the most any line can shorten in this fold, {MAX_SHORTENING:.5f}")
    require(abs(claim - shortening(n)) < 1e-4, f"direction {n} shortens {shortening(n):.5f}x, not {claim}x")


def gram(theta: float) -> list[list[float]]:
    a, u = SQ2 * math.cos(theta), math.sin(theta)
    c = ((0, -1, -1), (1, 0, -1), (1, -1, 0))
    rows = [[(2.0 + a) * (r == k) + u * c[r][k] for k in range(3)] for r in range(3)]
    return [[dot(p, q) for q in rows] for p in rows]


def shortening_facts() -> dict[str, Any]:
    g = [[dot(p, q) for q in L1] for p in L1]
    # characteristic polynomial x^3 - tr x^2 + m x - det, against (x - 9)(x^2 - 9x + 16)
    tr = sum(g[k][k] for k in range(3))
    minors = sum(g[i][i] * g[j][j] - g[i][j] * g[j][i] for i, j in ((0, 1), (0, 2), (1, 2)))
    det = (g[0][0] * (g[1][1] * g[2][2] - g[1][2] * g[2][1]) - g[0][1] * (g[1][0] * g[2][2] - g[1][2] * g[2][0])
           + g[0][2] * (g[1][0] * g[2][1] - g[1][1] * g[2][0]))
    require((tr, minors, det) == (9 + 9, 81 + 16, 144), f"characteristic polynomial changed: {tr, minors, det}")
    # det = 144 = 12^2, so the closed cell volume is 12 (units (2+sqrt2)^3 when open)
    volume = (2.0 + SQ2) ** 3 / 12.0
    # Every primitive direction with entries up to 8 obeys the bound; squared test in integers:
    # |nL|^2 >= lambda |n|^2, lambda = (9 - sqrt17)/2, i.e. 9N - 2M <= sqrt17 N.
    best: dict[tuple[int, ...], tuple[float, tuple[int, ...]]] = {}
    for n in itertools.product(range(-8, 9), repeat=3):
        if math.gcd(*n) != 1:
            continue
        nn, mm = dot(n, n), dot(folded(n), folded(n))
        gap = 9 * nn - 2 * mm
        require(gap <= 0 or gap * gap < 17 * nn * nn, f"direction {n} beats the bound")
        kind = tuple(sorted(map(abs, n)))
        r = shortening(n)
        if kind not in best or r > best[kind][0] + 1e-12:
            best[kind] = (r, n)
    # The sampled fold: each named direction, and the best line at every stage, shortens steadily.
    named = {"[1,0,0]": (1, 0, 0), "[0,1,1]": (0, 1, 1), "[-1,1,1]": (-1, 1, 1), "[-1,2,2]": (-1, 2, 2)}
    curves: dict[str, list[float]] = {k: [] for k in [*named, "best line"]}
    steps = 400
    for k in range(steps + 1):
        gm = gram(0.5 * math.pi * k / steps)
        for name, n in named.items():
            curves[name].append((2.0 + SQ2) * math.sqrt(dot(n, n) / sum(n[i] * n[j] * gm[i][j] for i in range(3) for j in range(3))))
        # symmetric block of the Gram matrix on (x, y, y)
        aa, bb, cc = gm[0][0], gm[0][1], gm[1][1] + gm[1][2]
        lam = 0.5 * (aa + cc - math.sqrt((aa - cc) ** 2 + 8.0 * bb * bb))
        curves["best line"].append((2.0 + SQ2) / math.sqrt(lam))
    for name, c in curves.items():
        require(all(q > p for p, q in zip(c, c[1:])), f"shortening of {name} is not monotone")
    require(abs(curves["best line"][-1] - MAX_SHORTENING) < 1e-12, "closed-state optimum")
    return {
        "max_any_direction": MAX_SHORTENING,
        "max_any_direction_scope": "closed state of the cited fold only; see fold_paths for a closed state that beats it",
        "volume_ratio": volume,
        "best_by_direction_class": {str(list(k)): {"direction": list(best[k][1]), "shortening": best[k][0]}
                                    for k in ((0, 0, 1), (0, 1, 1), (1, 1, 1), (0, 1, 2), (1, 1, 2), (1, 2, 2))},
        "wrong_hand": {"[0,1,-1]": shortening((0, 1, -1)), "[1,2,2]": shortening((1, 2, 2))},
        "fold_curves_every_5_percent": {k: v[:: steps // 20] for k, v in curves.items()},
    }


# --------------------------------------------------------------------------
# 2b. Fold paths and cables.
#
# Octahedra keep their orientation and lattice row i is 2 e_i + b_i, with |b_i| = sqrt2
# so that no strut changes length. The cited fold is one path b(t) through that family.
# It keeps struts and node spheres clear, but its proof says nothing about cables.
# --------------------------------------------------------------------------
def cited_fold(t: float) -> Any:
    a, u = SQ2 * math.cos(t), math.sin(t)
    return ((a, -u, -u), (u, a, -u), (u, -u, a))


def leg_turn(t: float) -> Any:
    """All links turn together about (0, -1, 1), t from 0 to pi/2."""
    c, s = math.cos(t), math.sin(t)
    return ((SQ2 * c, -s, -s), (s, (1 + c) / SQ2, -(1 - c) / SQ2), (s, -(1 - c) / SQ2, (1 + c) / SQ2))


def leg_shear(t: float) -> Any:
    """The second and third link families swing apart, t from pi/4 to pi/2. Ends at L1."""
    c, s = math.cos(t), math.sin(t)
    return ((0.0, -1.0, -1.0), (1.0, c, -s), (1.0, -s, c))


def leg_back(t: float) -> Any:
    """The first link family swings part of the way back, t from pi/2 down to BACK_END."""
    c, s = math.cos(t), math.sin(t)
    return ((SQ2 * c, -s, -s), (1.0, 0.0, -1.0), (1.0, -1.0, 0.0))


BACK_END = math.acos(1.0 - 0.5 / SQ2)  # here cables are taut again and node spheres touch


def path_state(b: Any) -> dict[str, Any]:
    """Strut length error, longest cable over its open length, closest node pair over strut length."""
    rows = [[2.0 * (r == k) + b[r][k] for k in range(3)] for r in range(3)]
    gm = [[dot(p, q) for q in rows] for p in rows]
    # smallest eigenvalue of a symmetric 3x3 matrix, by the trigonometric formula
    q = sum(gm[k][k] for k in range(3)) / 3.0
    dev = [[gm[i][j] - q * (i == j) for j in range(3)] for i in range(3)]
    p = math.sqrt(sum(v * v for r in dev for v in r) / 6.0)
    det = (dev[0][0] * (dev[1][1] * dev[2][2] - dev[1][2] ** 2) - dev[0][1] * (dev[0][1] * dev[2][2] - dev[1][2] * dev[0][2])
           + dev[0][2] * (dev[0][1] * dev[1][2] - dev[1][1] * dev[0][2]))
    low = q if p < 1e-12 else q + 2.0 * p * math.cos((math.acos(max(-1.0, min(1.0, det / (2.0 * p**3)))) + 2.0 * math.pi) / 3.0)
    # cells more than 3 steps away are at least 4 sqrt(low) - 2 apart, so the box below is enough
    require(4.0 * math.sqrt(low) - 2.0 > SQ2, "search box too small")

    def node(i: int, c: Any) -> list[float]:
        return [sum(c[r] * rows[r][k] for r in range(3)) + (k == i % 3) * (1.0 if i < 3 else -1.0) for k in range(3)]

    strut, cable = 0.0, 0.0
    for i, ci, j, cj, kind in BARS:
        length = math.dist(node(i, ci), node(j, cj))
        if kind == "cable":
            cable = max(cable, length / (2.0 + SQ2))
        else:
            strut = max(strut, abs(length / SQ2 - 1.0))
    close = min(math.dist(node(i, (0, 0, 0)), node(j, c)) for c in itertools.product(range(-3, 4), repeat=3) if c > (0, 0, 0)
                for i in range(6) for j in range(6)) / SQ2
    return {"rows": rows, "strut_error": strut, "longest_cable": cable, "closest_nodes": close, "best_line": (2.0 + SQ2) / math.sqrt(low)}


def sample_path(leg: Callable[[float], Any], start: float, stop: float, steps: int = 45) -> dict[str, Any]:
    states = [path_state(leg(start + (stop - start) * k / steps)) for k in range(steps + 1)]
    require(max(s["strut_error"] for s in states) < 1e-12, "a strut changes length on the path")
    require(min(s["closest_nodes"] for s in states) > 1.0 - 1e-12, "node spheres overlap on the path")
    return {"longest_cable": max(s["longest_cable"] for s in states), "end": states[-1]}


def require_cables_never_stretch(leg: Callable[[float], Any], start: float, stop: float) -> dict[str, Any]:
    out = sample_path(leg, start, stop)
    require(out["longest_cable"] < 1.0 + 1e-12, f"a cable must stretch to {out['longest_cable']:.3f} of its open length")
    return out


def line_ratio(rows: Any, n: Any) -> float:
    v = [sum(n[r] * rows[r][k] for r in range(3)) for k in range(3)]
    return (2.0 + SQ2) * math.sqrt(dot(n, n) / dot(v, v))


def fold_paths() -> dict[str, Any]:
    peak = path_state(cited_fold(math.atan(1.0 / SQ2)))["longest_cable"]
    require(abs(peak - (1.0 + math.sqrt(3.0)) / (1.0 + SQ2)) < 1e-12, "cable stretch in the cited fold")
    require(sample_path(cited_fold, 0.0, 0.5 * math.pi)["longest_cable"] <= peak + 1e-12, "cable stretch peaks elsewhere")
    half = 0.5 * math.pi
    turn = require_cables_never_stretch(leg_turn, 0.0, half)
    shear = require_cables_never_stretch(leg_shear, 0.5 * half, half)
    back = require_cables_never_stretch(leg_back, half, BACK_END)
    require(all(abs(shear["end"]["rows"][r][k] - L1[r][k]) < 1e-12 for r in range(3) for k in range(3)), "second leg misses the closed state")
    q = math.sqrt(0.5 * (SQ2 - 0.25))
    exact = 3.0 * (2.0 + SQ2) / math.sqrt((2.5 - SQ2) ** 2 + 2.0 * (2.0 + q) ** 2)
    axes = {"[1,0,0]": (1, 0, 0), "[0,1,1]": (0, 1, 1), "[-1,1,1]": (-1, 1, 1), "[-1,2,2]": (-1, 2, 2)}
    require(abs(line_ratio(back["end"]["rows"], (-1, 2, 2)) - exact) < 1e-12, "third leg closed form")
    return {
        "cited_fold_longest_cable_over_open": peak,
        "cited_fold_longest_cable_closed_form": "(1 + sqrt3) / (1 + sqrt2), at tan(theta) = 1/sqrt2, 2 of 12 cables per cell",
        "slack_path_longest_cable_over_open": max(turn["longest_cable"], shear["longest_cable"]),
        "shortening_after_each_leg": {name: [line_ratio(leg["end"]["rows"], n) for leg in (turn, shear, back)] for name, n in axes.items()},
        "best_line_after_each_leg": [leg["end"]["best_line"] for leg in (turn, shear, back)],
    }


def stowed_section(axis: Any, t1: Any, t2: Any) -> dict[str, float]:
    """What a square cross-section of side 1 becomes when the fold closes."""
    n, p, q = folded(axis), folded(t1), folded(t2)
    k = 2.0 + SQ2
    s1, s2 = (1.0 / (k * math.sqrt(dot(t, t))) for t in (t1, t2))
    nn = float(dot(n, n))
    pp, qq = dot(p, p) - dot(p, n) ** 2 / nn, dot(q, q) - dot(q, n) ** 2 / nn
    pq = dot(p, q) - dot(p, n) * dot(q, n) / nn
    a, b = math.sqrt(pp) * s1, math.sqrt(qq) * s2
    cos = pq / math.sqrt(pp * qq)
    slant = abs(dot(p, n)) / math.sqrt(nn) * s1 + abs(dot(q, n)) / math.sqrt(nn) * s2
    area = a * b * math.sqrt(1.0 - cos * cos)
    require(abs(1.0 / area * shortening(axis) - k**3 / 12.0) < 1e-9, "area times length must give the volume ratio")
    return {
        "side_1": a, "side_2": b, "corner_angle_deg": math.degrees(math.acos(cos)),
        "area": area,
        "longest_diagonal": math.sqrt(max(a * a + b * b + 2 * a * b * cos, a * a + b * b - 2 * a * b * cos)),
        "end_slant_per_width": slant,
    }


# --------------------------------------------------------------------------
# 3. Finite sections.
#
# A section is a set of columns. A column is a string of cells repeating along
# the mast axis. It is named by two integers (t1.c, t2.c), c being any cell in it.
# --------------------------------------------------------------------------
AXES = {
    "[1,0,0]": ((1, 0, 0), (0, 1, 0), (0, 0, 1)),
    "[0,1,1]": ((0, 1, 1), (1, 0, 0), (0, 1, -1)),
    "[-1,1,1]": ((-1, 1, 1), (0, 1, -1), (2, 1, 1)),
    "[-1,2,2]": ((-1, 2, 2), (2, 2, -1), (2, -1, 2)),
}


def _third(lo: int, hi: int) -> list[tuple[int, int]]:
    return [(i, j) for i in range(lo, hi + 1) for j in range(lo, hi + 1) if (i - j) % 3 == 0]


SECTIONS: dict[str, tuple[str, list[tuple[int, int]]]] = {
    "100-2x2": ("[1,0,0]", [(i, j) for i in range(2) for j in range(2)]),
    "100-3x3": ("[1,0,0]", [(i, j) for i in range(3) for j in range(3)]),
    "011-2x3": ("[0,1,1]", [(i, j) for i in range(2) for j in range(3)]),
    "011-3x4": ("[0,1,1]", [(i, j) for i in range(3) for j in range(4)]),
    "111-14": ("[-1,1,1]", [(i, j) for i in (-1, 1) for j in (-3, -1, 1, 3)] + [(i, j) for i in (0, 2) for j in (-2, 0, 2)]),
    "122-12": ("[-1,2,2]", _third(-1, 4)),
    "122-22": ("[-1,2,2]", _third(-2, 5)),
    "122-27": ("[-1,2,2]", _third(-4, 4)),
}
HOLLOW: dict[str, tuple[str, list[tuple[int, int]]]] = {
    "100-3x3 hollow": ("[1,0,0]", [c for c in SECTIONS["100-3x3"][1] if c != (1, 1)]),
    "011-3x4 hollow": ("[0,1,1]", [c for c in SECTIONS["011-3x4"][1] if c not in ((1, 1), (1, 2))]),
    "122-23 trimmed": ("[-1,2,2]", [c for c in SECTIONS["122-27"][1] if c not in ((-2, -2), (-1, -1), (1, 1), (2, 2))]),
}
AREA = {"edge": 1.0, "link": 2.0 * SQ2, "cable": BETA}
OFFSET = 1.0 - 1.0 / SQ2
GEOM = 6.0 * SQ2 + 12.0 * BETA


def cells_of(axis: str, columns: list[tuple[int, int]]) -> list[Cell]:
    n, t1, t2 = AXES[axis]
    period = dot(n, n)
    found = {}
    reach = int(math.sqrt(max(i * i / dot(t1, t1) + j * j / dot(t2, t2) for i, j in columns) + period)) + 1
    wanted = set(columns)
    for c in itertools.product(range(-reach, reach + 1), repeat=3):
        key = (dot(t1, c), dot(t2, c))
        if key in wanted and 0 <= dot(n, c) < period:
            require(key not in found, f"two cells in one bay of column {key}")
            found[key] = c
    require(len(found) == len(columns) == len(wanted), f"missing or repeated columns: {wanted - set(found)}")
    return [found[k] for k in columns]


def section_bars(axis: str, cells: list[Cell]) -> list[tuple[int, int, tuple[float, ...], tuple[float, ...], str]]:
    """Every bar of one bay: (node, node, end point, end point, kind), points in the mast frame."""
    n, t1, t2 = AXES[axis]
    period = dot(n, n)
    frame = [[v / math.sqrt(dot(t, t)) for v in t] for t in (t1, t2, n)]
    index = {c: k for k, c in enumerate(cells)}

    def home(c: Any) -> Cell:
        k = dot(n, c) // period
        return tuple(v - k * w for v, w in zip(c, n))  # type: ignore[return-value]

    def place(c: Any, node: int) -> tuple[float, ...]:
        p = [float(v) for v in c]
        p[node % 3] += OFFSET if node < 3 else -OFFSET
        return tuple(dot(f, p) for f in frame)

    anchors = set(cells)
    for c in cells:  # a cable's anchor cell may itself be trimmed away
        for a in range(3):
            anchors.add(home([v - (k == a) for k, v in enumerate(c)]))
    out = []
    for c in sorted(anchors):
        for i, ci, j, cj, kind in BARS:
            p, q = [v + w for v, w in zip(c, ci)], [v + w for v, w in zip(c, cj)]
            hp, hq = home(p), home(q)
            if hp in index and hq in index:
                out.append((6 * index[hp] + i, 6 * index[hq] + j, place(p, i), place(q, j), kind))
    return out


def solve_psd(rows: list[dict[int, float]], rhs: list[list[float]]) -> tuple[list[list[float]], int]:
    """Sparse elimination for a positive semidefinite matrix given by its upper rows.

    Zero pivots are mechanisms. They must carry no load, which is checked.
    """
    n = len(rows)
    scale = max(rows[k].get(k, 0.0) for k in range(n))
    dead = set()
    for p in range(n):
        row = rows[p]
        piv = row.get(p, 0.0)
        if piv <= 1e-9 * scale:
            require(all(abs(v) <= 1e-7 * scale for v in row.values()), "elimination lost definiteness")
            require(all(abs(v) <= 1e-7 for v in rhs[p]), "section load drives a mechanism")
            dead.add(p)
            continue
        items = [(k, v) for k, v in row.items() if k > p and v != 0.0]
        rp = rhs[p]
        for k, v in items:
            f = v / piv
            target = rows[k]
            for j, w in items:
                if j >= k:
                    target[j] = target.get(j, 0.0) - f * w
            rk = rhs[k]
            for c in range(len(rp)):
                rk[c] -= f * rp[c]
    width = len(rhs[0])
    x = [[0.0] * width for _ in range(n)]
    for p in range(n - 1, -1, -1):
        if p in dead:
            continue
        acc = list(rhs[p])
        for k, v in rows[p].items():
            if k > p and k not in dead:
                xk = x[k]
                for c in range(width):
                    acc[c] -= v * xk[c]
        x[p] = [v / rows[p][p] for v in acc]
    return x, len(dead)


def invert(m: list[list[float]]) -> list[list[float]]:
    n = len(m)
    a = [list(r) + [float(i == k) for k in range(n)] for i, r in enumerate(m)]
    top = max(abs(v) for r in m for v in r)
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(a[r][c]))
        require(abs(a[p][c]) > 1e-10 * top, "section has a zero-stiffness mode")
        a[c], a[p] = a[p], a[c]
        a[c] = [v / a[c][c] for v in a[c]]
        for r in range(n):
            if r != c:
                f = a[r][c]
                a[r] = [v - f * w for v, w in zip(a[r], a[c])]
    return [r[n:] for r in a]


def one_way_columns(axis: str, columns: list[tuple[int, int]]) -> list[dict[str, Any]]:
    """Columns that cables can only pull one way.

    Slide one whole column by a constant vector. If no strut changes length and
    every cable that changes length gets longer, those cables have nothing to
    pull against: no self-stress can put them all in tension.
    """
    cells = cells_of(axis, columns)
    bars = section_bars(axis, cells)
    moves = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (1, 1, 0), (1, -1, 0), (-1, 1, 0), (-1, -1, 0)]
    out = []
    for k, col in enumerate(columns):
        for mv in moves:
            strut, cable = 0.0, []
            for i, j, p, q, kind in bars:
                if (i // 6 == k) == (j // 6 == k):
                    continue
                d = [b - a for a, b in zip(p, q)]
                rate = dot(d, mv) * (1.0 if j // 6 == k else -1.0) / math.sqrt(dot(d, d))
                if kind == "cable":
                    cable.append(rate)
                else:
                    strut = max(strut, abs(rate))
            if cable and strut < 1e-9 and min(cable) > -1e-9 and max(cable) > 1e-9:
                out.append({"column": list(col), "move": list(mv), "cables_lengthened": sum(r > 1e-9 for r in cable)})
                break
    return out


def evaluate_section(axis: str, columns: list[tuple[int, int]]) -> dict[str, Any]:
    """St-Venant stiffness of one bay: stretch, two bends and twist, all coupled."""
    n = AXES[axis][0]
    period = math.sqrt(dot(n, n))
    cells = cells_of(axis, columns)
    bars = section_bars(axis, cells)
    size = 18 * len(cells)
    frame = [[v / math.sqrt(dot(t, t)) for v in t] for t in AXES[axis][1:]]
    cx, cy = (sum(dot(f, c) for c in cells) / len(cells) for f in frame)

    def field(p: tuple[float, ...]) -> tuple[tuple[float, ...], ...]:
        # displacement under unit stretch, bend in the t1 plane, bend in the t2 plane, twist
        x, y, z = p[0] - cx, p[1] - cy, p[2]
        return ((0.0, 0.0, z), (0.5 * z * z, 0.0, -x * z), (0.0, 0.5 * z * z, -y * z), (-y * z, x * z, 0.0))

    # Order columns across the section so that elimination stays banded.
    order = sorted(range(len(cells)), key=lambda k: (dot(frame[0], cells[k]), dot(frame[1], cells[k])))
    rank = {k: r for r, k in enumerate(order)}
    rows: list[dict[int, float]] = [{} for _ in range(size)]
    rhs = [[0.0] * 5 for _ in range(size)]
    base = [[0.0] * 5 for _ in range(5)]
    kept, mass, count = [], 0.0, {"edge": 0, "link": 0, "cable": 0}
    for i, j, p, q, kind in bars:
        d = [b - a for a, b in zip(p, q)]
        length = math.sqrt(dot(d, d))
        u = [v / length for v in d]
        k = AREA[kind] / (length * GEOM)
        mass += AREA[kind] * length / GEOM
        count[kind] += 1
        fp, fq_ = field(p), field(q)
        gen = [dot(u, [b - a for a, b in zip(s, t)]) for s, t in zip(fp, fq_)] + [length if kind == "cable" else 0.0]
        bi, bj = 18 * rank[i // 6] + 3 * (i % 6), 18 * rank[j // 6] + 3 * (j % 6)
        g: dict[int, float] = {}
        for c in range(3):
            g[bi + c] = g.get(bi + c, 0.0) - u[c]
            g[bj + c] = g.get(bj + c, 0.0) + u[c]
        for a, ga in g.items():
            for b, gb in g.items():
                if b >= a:
                    rows[a][b] = rows[a].get(b, 0.0) + k * ga * gb
            for c in range(5):
                rhs[a][c] -= k * ga * gen[c]
        for a in range(5):
            for b in range(5):
                base[a][b] += k * gen[a] * gen[b]
        kept.append((g, gen, k, kind))
    saved = [list(r) for r in rhs]
    x, free = solve_psd(rows, rhs)
    stiff = [[(base[a][b] - sum(saved[r][a] * x[r][b] for r in range(size))) / period for b in range(5)] for a in range(5)]
    comp = invert([r[:4] for r in stiff[:4]])
    # bending stiffness with no axial force and no torque
    p11, p22, p12 = comp[1][1], comp[2][2], comp[1][2]
    det = p11 * p22 - p12 * p12
    e11, e22, e12 = p22 / det, p11 / det, -p12 / det
    mean, dev = 0.5 * (e11 + e22), math.hypot(0.5 * (e11 - e22), e12)
    # uniform cable shortening, mast free to stretch, bend and twist
    relax = [-sum(comp[a][b] * stiff[b][4] for b in range(4)) for a in range(4)] + [1.0]
    force: dict[str, list[float]] = {"edge": [], "link": [], "cable": []}
    for g, gen, k, kind in kept:
        force[kind].append(k * sum(relax[c] * (sum(ga * x[a][c] for a, ga in g.items()) + gen[c]) for c in range(5)))
    tension = force["cable"]
    slack = min(tension) <= 0.0
    nodes = [(dot(frame[0], c) + s * OFFSET * frame[0][a], dot(frame[1], c) + s * OFFSET * frame[1][a])
             for c in cells for a in range(3) for s in (1, -1)]
    w1, w2 = (max(v[a] for v in nodes) - min(v[a] for v in nodes) for a in (0, 1))
    width = max(w1, w2)
    m = mass / period
    return {
        "axis": axis, "columns": len(columns), "bay_length": period,
        "width_1": w1, "width_2": w2, "width": width,
        "mass_per_length": m,
        "EI_weak": mean - dev, "EI_strong": mean + dev, "EI_1": e11, "EI_2": e22,
        "GJ": 1.0 / comp[3][3],
        "shape_factor": (mean - dev) / (m * width * width),
        "twist_factor": 1.0 / comp[3][3] / (m * width * width),
        "cables_per_length": count["cable"] / period,
        "free_motions_per_bay_pattern": free,
        "uniform_shortening_min_over_max_cable_tension": min(tension) / max(tension),
        # peak strut compression when the least-loaded cable carries 1
        "strut_compression_per_min_cable_tension": None if slack else {k: max(0.0, -min(force[k])) / min(tension) for k in ("edge", "link")},
    }


def require_tensionable(axis: str, columns: list[tuple[int, int]]) -> None:
    bad = one_way_columns(axis, columns)
    require(not bad, f"{len(bad)} columns are pulled one way only, e.g. {bad[:1]}")


# --------------------------------------------------------------------------
# The 5 m boom of cfrp-masts, restated at equal outer width and equal mass.
# --------------------------------------------------------------------------
SPAN, CELL, RHO_BAR, E1_PA, RHO_SOLID = 5.0, 0.125, 0.025, 562.4e9, 1800.0
BASE = "100-2x2"


def boom_table(sections: dict[str, dict[str, Any]]) -> dict[str, dict[str, float]]:
    """Every row has the node-to-node width and the bar mass of the [100] 2x2 boom."""
    b = sections[BASE]
    width = b["width"] * CELL
    mass_per_m = b["mass_per_length"] * RHO_BAR * RHO_SOLID * CELL**2
    out = {}
    for name, s in sections.items():
        axis = AXES[s["axis"]]
        st = stowed_section(*axis)
        cell = width / s["width"]
        rho = mass_per_m / (s["mass_per_length"] * RHO_SOLID * cell**2)
        ei = s["EI_weak"] * rho * E1_PA * cell**4
        stow = SPAN / shortening(axis[0])
        out[name] = {
            "outer_width_m": width, "mass_kg": mass_per_m * SPAN, "cell_mm": 1e3 * cell, "relative_density": rho,
            "EI_kNm2": ei / 1e3, "EI_ratio": s["shape_factor"] / b["shape_factor"],
            "GJ_ratio": s["twist_factor"] / b["twist_factor"],
            "stowed_length_m": stow, "stowed_length_with_slanted_ends_m": stow + st["end_slant_per_width"] * width,
            "stowed_diagonal_of_scaled_square_mm": 1e3 * width * st["longest_diagonal"],
            "width_factor_to_match_EI_at_equal_mass": math.sqrt(b["shape_factor"] / s["shape_factor"]),
            "cells": s["columns"] * SPAN / (cell * s["bay_length"]),
            "edge_strut_length_mm": 1e3 * cell * (SQ2 - 1.0),
            "edge_strut_area_mm2": 1e6 * rho * cell**2 / GEOM,
        }
    return out


def must_fail(name: str, action: Callable[[], Any]) -> str:
    try:
        action()
    except CheckFailure as exc:
        return str(exc)
    raise CheckFailure(f"must-fail control passed: {name}")


def run() -> dict[str, Any]:
    iso = require_isotropic(BETA_F)
    quartic = BETA**4 - 54 * BETA**3 - 51 * BETA**2 + 20 * BETA + 2
    require(abs(quartic) < 1e-12, "beta is not a root of its polynomial")
    require(abs(BETA - 0.3623231811) < 1e-10, "beta differs from the value used in cfrp-masts")
    # quartic as a norm: (b^2 - 27b + 10)^2 - 2(20b - 7)^2, checked at five points
    for b in range(5):
        require((b * b - 27 * b + 10) ** 2 - 2 * (20 * b - 7) ** 2 == b**4 - 54 * b**3 - 51 * b * b + 20 * b + 2, "quartic is not the norm")
    # Irreducible: no rational root, no split into integer quadratics.
    require(all(r**4 - 54 * r**3 - 51 * r * r + 20 * r + 2 for r in (1, -1, 2, -2)), "quartic has a rational root")
    for c, e in ((1, 2), (-1, -2), (2, 1), (-2, -1)):
        # (x^2 + p x + c)(x^2 + q x + e): p + q = -54, c + e + pq = -51, p e + q c = 20
        num = 20 + 54 * c
        require(num % (e - c) != 0 or c + e + (num // (e - c)) * (-54 - num // (e - c)) != -51, "quartic factors")
    fold = shortening_facts()
    sections = {k: evaluate_section(*v) for k, v in SECTIONS.items()}
    require(abs(sections["100-2x2"]["EI_weak"] / (iso["E"] * 16 / 12) - 0.6228) < 1e-4, "2x2 differs from cfrp-masts")
    require(abs(sections["100-3x3"]["EI_weak"] / (iso["E"] * 81 / 12) - 0.7734) < 1e-4, "3x3 differs from cfrp-masts")
    for name, (axis, cols) in SECTIONS.items():
        require_tensionable(axis, cols)
        tight = sections[name]["uniform_shortening_min_over_max_cable_tension"] > 0.01
        require(tight == (name != "122-12"), f"{name}: uniform cable shortening result changed")
    hollow = {}
    for name, (axis, cols) in HOLLOW.items():
        s = evaluate_section(axis, cols)
        hollow[name] = {"shape_factor": s["shape_factor"], "one_way_columns": one_way_columns(axis, cols)}
    boom = boom_table(sections)
    require(abs(boom[BASE]["EI_kNm2"] - 365.0238) < 1e-3, "baseline EI differs from cfrp-masts")
    require(abs(boom[BASE]["mass_kg"] - 9.999) < 1e-3, "baseline mass differs from cfrp-masts")
    require(boom["011-3x4"]["EI_ratio"] > 0.85 and boom["122-27"]["EI_ratio"] < 0.42, "the trade has changed")
    controls = {
        "volume ratio used as length": must_fail("volume", lambda: require_length_claim((1, 0, 0), 3.3166)),
        "direction claiming more than the bound": must_fail("bound", lambda: require_length_claim((-1, 2, 2), 2.19)),
        "wrong-handed diagonal": must_fail("hand", lambda: require_length_claim((0, 1, -1), 1.9712)),
        "beta = 1/2 called isotropic": must_fail("beta", lambda: require_isotropic(fq(Fr(1, 2)))),
        "hollow [100] section called tensionable": must_fail("hollow", lambda: require_tensionable(*HOLLOW["100-3x3 hollow"])),
        "cited fold said to leave every cable slack": must_fail("cables", lambda: require_cables_never_stretch(cited_fold, 0.0, 0.5 * math.pi)),
        "one-cell mast called stiff": must_fail("one cell", lambda: evaluate_section("[1,0,0]", [(0, 0)])),
    }
    return {
        "isotropy": {**iso, "beta": BETA, "beta_closed_form": "(27 + 20 sqrt2 - sqrt(1489 + 1052 sqrt2)) / 2",
                     "beta_minimal_polynomial": "b^4 - 54 b^3 - 51 b^2 + 20 b + 2",
                     "link_area_ratio": "2 sqrt2"},
        "zener_ratio_at_beta_half": isotropy(fq(Fr(1, 2)))["zener_ratio"],
        "shortening": fold,
        "fold_paths": fold_paths(),
        "stowed_square": {k: stowed_section(*v) for k, v in AXES.items()},
        "sections": sections,
        "rejected_hollow_sections": hollow,
        "boom_5m_equal_width_equal_mass": boom,
        "must_fail_controls": controls,
    }


def rounded(v: Any) -> Any:
    if isinstance(v, dict):
        return {k: rounded(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [rounded(x) for x in v]
    return float(f"{v:.8g}") if isinstance(v, float) else v


def compare(a: Any, b: Any, path: str = "") -> None:
    if isinstance(a, dict) and isinstance(b, dict):
        require(a.keys() == b.keys(), f"keys differ at {path or '/'}")
        for k in a:
            compare(a[k], b[k], f"{path}/{k}")
    elif isinstance(a, list) and isinstance(b, list):
        require(len(a) == len(b), f"length differs at {path}")
        for k, (x, y) in enumerate(zip(a, b)):
            compare(x, y, f"{path}/{k}")
    elif any(v is None or isinstance(v, (bool, str)) for v in (a, b)):
        require(a == b, f"{path}: {a!r} against {b!r}")
    else:
        require(abs(a - b) <= 1e-6 * max(1.0, abs(a)), f"{path}: {a!r} against {b!r}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = ap.parse_args()
    result = rounded(run())
    if args.write:
        CERT.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    elif args.check:
        compare(result, json.loads(CERT.read_text(encoding="utf-8")))
    print(f"isotropic at beta = {result['isotropy']['beta']}, exactly; Zener ratio at beta = 0.5: {result['zener_ratio_at_beta_half']}")
    print(f"most any line can shorten in the cited fold: {result['shortening']['max_any_direction']}")
    print(f"longest cable in the cited fold, over its open length: {result['fold_paths']['cited_fold_longest_cable_over_open']}")
    print(f"{'section':10} {'EI':>6} {'GJ':>6} {'stowed m':>9} {'width to match EI':>18}   (5 m boom, equal width and mass)")
    for name, b in result["boom_5m_equal_width_equal_mass"].items():
        print(f"{name:10} {b['EI_ratio']:6.3f} {b['GJ_ratio']:6.3f} {b['stowed_length_m']:9.3f} {b['width_factor_to_match_EI_at_equal_mass']:18.3f}")
    print("PASS" + (" (certificate matches)" if args.check else " (certificate written)" if args.write else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
