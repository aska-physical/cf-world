#!/usr/bin/env python3
"""Exact length of every pore cable along the DIRECT fold, the one-parameter motion published so far.
turn_first.py shows another route on which no cable lengthens.

Motion (Foundation-0/incentre-lattices, results/fold-continuous-fcc): lattice rows
L = (2+a) I + u C with a^2 + 2u^2 = 2, nodes at n L +- e_i, every bar of length sqrt(2).
Cables (aska-physical/cfrp-masts, verify.py on PR 9): four per pair of axes, twelve per cell.

Numbers in Q(sqrt 2) are pairs (p, q) = p + q sqrt 2 with rational p, q. No floats decide anything.
Standard library only.  Run:  python3 direct_path.py --check   (or --write)
"""
from fractions import Fraction as F
from itertools import combinations
from math import comb, isqrt, sqrt
from pathlib import Path
import json
import sys

CERT = Path(__file__).resolve().parent / "direct_path.json"
C = ((0, -1, -1), (1, 0, -1), (1, -1, 0))
AXES = "xyz"


class CheckFailure(RuntimeError):
    pass


def require(ok, message):
    if not ok:
        raise CheckFailure(message)


# ---- Q(sqrt 2) ----
def add(x, y): return (x[0] + y[0], x[1] + y[1])
def mul(x, y): return (x[0] * y[0] + 2 * x[1] * y[1], x[0] * y[1] + x[1] * y[0])
def scale(k, x): return (k * x[0], k * x[1])


def sign(x):
    p, q = x
    if p == 0 and q == 0:
        return 0
    if p >= 0 and q >= 0:
        return 1
    if p <= 0 and q <= 0:
        return -1
    bigger = p * p > 2 * q * q
    return (1 if p > 0 else -1) if bigger else (1 if q > 0 else -1)


# ---- polynomials in s with Q(sqrt 2) coefficients, lowest power first ----
def padd(f, g):
    n = max(len(f), len(g))
    z = (F(0), F(0))
    return [add(f[i] if i < len(f) else z, g[i] if i < len(g) else z) for i in range(n)]


def pmul(f, g):
    out = [(F(0), F(0))] * (len(f) + len(g) - 1)
    for i, x in enumerate(f):
        for j, y in enumerate(g):
            out[i + j] = add(out[i + j], mul(x, y))
    return out


def const(k): return [(F(k), F(0))]


W = [(F(1), F(0)), (F(0), F(0)), (F(1), F(0))]            # 1 + s^2
A = [(F(0), F(1)), (F(0), F(0)), (F(0), F(-1))]           # a (1+s^2) = sqrt2 (1 - s^2)
U = [(F(0), F(0)), (F(2), F(0))]                          # u (1+s^2) = 2 s
D = padd(pmul(const(2), W), A)                            # (2 + a)(1+s^2)


def row(i):
    """Lattice row i times (1+s^2)."""
    return [padd(D if i == k else const(0), pmul(const(C[i][k]), U)) for k in range(3)]


def cables():
    """(name, vector times (1+s^2)) for the twelve cables of one cell."""
    for i, j in combinations(range(3), 2):
        for name, si, sj, ci, cj in (("sum", 1, 1, -1, -1), ("sum", 1, 1, -1, -1), ("difference", -1, 1, 1, -1), ("difference", -1, 1, 1, -1)):
            vec = []
            for k in range(3):
                v = padd(pmul(const(si), row(i)[k]), pmul(const(sj), row(j)[k]))
                v = padd(v, pmul(const(ci if k == i else cj if k == j else 0), W))
                vec.append(v)
            yield AXES[i] + AXES[j], name, vec


def excess(vec):
    """(1+s^2)^2 (open length^2 - length^2). Open length^2 = 2 (1+sqrt2)^2 = 6 + 4 sqrt2."""
    total = pmul([(F(6), F(4))], pmul(W, W))
    for v in vec:
        total = padd(total, pmul(const(-1), pmul(v, v)))
    return total + [(F(0), F(0))] * (5 - len(total))


def bernstein(poly):
    n = len(poly) - 1
    out = []
    for k in range(n + 1):
        acc = (F(0), F(0))
        for j in range(k + 1):
            acc = add(acc, scale(F(comb(k, j), comb(n, j)), poly[j]))
        out.append(acc)
    return out


def never_longer(vec):
    """True if every Bernstein coefficient of the excess on [0,1] is nonnegative."""
    return all(sign(b) >= 0 for b in bernstein(excess(vec)))


def is_diagonal_form(vec):
    """Check the closed form: vector = (0, -(1+a+u), +(1+a+u)), so length = sqrt2 (1+a+u)."""
    g = padd(padd(W, A), U)
    zero = lambda f: all(sign(c) == 0 for c in f)
    minus = lambda f, h: padd(f, pmul(const(-1), h))
    return zero(vec[0]) and zero(padd(vec[1], g)) and zero(minus(vec[2], g))


def bracket(num, scale_digits=12):
    """Rational bracket of (1+sqrt3)/(1+sqrt2) from integer square roots."""
    n = 10 ** scale_digits
    r2, r3 = isqrt(2 * n * n), isqrt(3 * n * n)
    return F(n + r3, n + r2 + 1), F(n + r3 + 1, n + r2)


def evaluate(cell_mm=125):
    slack, longer = [], []
    for pair, kind, vec in cables():
        (slack if never_longer(vec) else longer).append((pair, kind, vec))
    require(len(slack) == 10 and len(longer) == 2, "expected ten cables that go slack and two that lengthen")
    require(all(p == "yz" and k == "difference" and is_diagonal_form(v) for p, k, v in longer), "closed form of the two long cables")
    # a = sqrt2 cos t, u = sin t. Cauchy: a + u = (a/sqrt2) sqrt2 + u * 1 <= sqrt(a^2/2 + u^2) sqrt3 = sqrt3,
    # with equality at a/sqrt2 : u = sqrt2 : 1, that is a^2 = 4/3, u^2 = 1/3, inside the motion.
    require(F(4, 3) + 2 * F(1, 3) == 2 and F(4, 3) / 2 == 2 * F(1, 3), "the maximum lies on the motion")
    lo, hi = bracket(None)
    require(F(11316, 10000) < lo < hi < F(11317, 10000), "stretch bracket")
    stretch = float(lo)
    return {
        "motion": "cab to fcc, one cell, a^2 + 2u^2 = 2",
        "cables_per_cell": 12,
        "cables_never_longer_than_open": 10,
        "cables_that_lengthen": 2,
        "long_cable_length_over_open": "(1+a+u)/(1+sqrt2)",
        "peak_exact": "(1+sqrt3)/(1+sqrt2)",
        "peak_bracket": [str(lo.limit_denominator(10**9)), str(hi.limit_denominator(10**9))],
        "peak": round(stretch, 6),
        "stretch_needed_percent": round(100 * (stretch - 1), 3),
        "long_cable_packed_over_open": round(2 / (1 + sqrt(2)), 6),
        "example_cell_mm": cell_mm,
        "example_extra_length_mm": round(cell_mm * (stretch - 1), 2),
        "fiber_failure_strain_percent_T1100G_datasheet": 2.0,
    }


def controls():
    """Each entry is a false statement. The check must reject it."""
    vecs = list(cables())
    long_one = next(v for p, k, v in vecs if p == "yz" and k == "difference")
    slack = next(v for p, k, v in vecs if p == "xy" and k == "sum")
    lo, hi = bracket(None)
    return {
        "all_twelve_cables_go_slack": not all(never_longer(v) for _, _, v in vecs),
        "long_cable_never_lengthens": not never_longer(long_one),
        "slack_cable_has_long_form": not is_diagonal_form(slack),
        "two_percent_fiber_strain_is_enough": not (F(102, 100) >= hi),
        "peak_is_at_the_open_state": not (lo <= 1),
    }


def main(argv):
    result = {"schema": "cf-world.direct-path.v1", "result": evaluate(), "must_fail_controls_rejected": controls()}
    require(all(result["must_fail_controls_rejected"].values()), "a false statement was accepted")
    text = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if argv[1:] == ["--write"]:
        CERT.write_text(text, encoding="utf-8")
    elif argv[1:] in ([], ["--check"]):
        require(CERT.read_text(encoding="utf-8") == text, "direct_path.json does not match this run")
    else:
        raise SystemExit("usage: direct_path.py [--write | --check]")
    r = result["result"]
    print(f"PASS  10 of 12 cables never exceed their open length. 2 peak at {r['peak']} times it "
          f"({r['stretch_needed_percent']}% stretch, {r['example_extra_length_mm']} mm on a {r['example_cell_mm']} mm cell).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
