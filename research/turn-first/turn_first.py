#!/usr/bin/env python3
"""A fold from the open lattice to the packed one on which no cable is ever longer than when open.

Every one-cell state with rigid octahedra and fixed links is  L_i = 2 e_i + sqrt2 n_i,  |n_i| = 1.
Leg 1: all octahedra turn together, n_i = R(u, t) e_i, u = (-1,1,-1)/sqrt3, t from 0 to 60 degrees.
Leg 2: each n_i swings along a great circle to its packed direction.

Lengths: octahedron edges and links are sqrt2; an open cable is 2 + sqrt2.
A cable joining axes a and b is no longer than open exactly when
    slack = (2 - n_aa - n_bb) - |n_ab + n_ba + sqrt2 n_a.n_b|  >= 0.
Leg 1 is settled by algebra. Leg 2 is settled by samples plus a bound on how fast anything can change
between them, in double precision with margins far above rounding.
Standard library only.  Run:  python3 turn_first.py --check   (or --write)
"""
from itertools import product
from math import acos, cos, pi, sin, sqrt
from pathlib import Path
import json
import sys

CERT = Path(__file__).resolve().parent / "turn_first.json"
R2 = sqrt(2)
PAIRS = ((0, 1), (0, 2), (1, 2))
PACKED = [[c / R2 for c in r] for r in ((0, -1, -1), (1, 0, -1), (1, -1, 0))]
AXIS = [-1 / sqrt(3), 1 / sqrt(3), -1 / sqrt(3)]
END = pi / 3


class CheckFailure(RuntimeError):
    pass


def require(ok, message):
    if not ok:
        raise CheckFailure(message)


dot = lambda p, q: sum(x * y for x, y in zip(p, q))
norm = lambda p: sqrt(dot(p, p))


def turned(t, u=AXIS):
    """n_i = R(u, t) e_i as rows."""
    c, s, k = cos(t), sin(t), 1 - cos(t)
    x, y, z = u
    return [[c + k * x * x, k * x * y + s * z, k * x * z - s * y],
            [k * x * y - s * z, c + k * y * y, k * y * z + s * x],
            [k * x * z + s * y, k * y * z - s * x, c + k * z * z]]


START2 = turned(END)
SWING = [acos(dot(p, q)) for p, q in zip(START2, PACKED)]


def closing(q):
    """Leg 2 at q in [0, 1]."""
    return [[(sin((1 - q) * w) * a + sin(q * w) * b) / sin(w) for a, b in zip(p, g)] for p, g, w in zip(START2, PACKED, SWING)]


def closing_rate(q):
    """Derivative of leg 2."""
    return [[w * (cos(q * w) * b - cos((1 - q) * w) * a) / sin(w) for a, b in zip(p, g)] for p, g, w in zip(START2, PACKED, SWING)]


def slack(n):
    return min((2 - n[a][a] - n[b][b]) - abs(n[a][b] + n[b][a] + R2 * dot(n[a], n[b])) for a, b in PAIRS)


def lattice(n):
    return [[(2 if i == k else 0) + R2 * n[i][k] for k in range(3)] for i in range(3)]


def det(m):
    return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
            + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))


def cell_floor(L):
    """Smallest singular value of L, by inverse power iteration on L L^T."""
    G = [[dot(p, q) for q in L] for p in L]
    d = det(G)
    x = [.3, .5, .8]
    for _ in range(60):                                  # solve G y = x by Cramer
        y = [det([[x[r] if c == k else G[r][c] for c in range(3)] for r in range(3)]) / d for k in range(3)]
        x = [v / norm(y) for v in y]
    return sqrt(dot(x, [dot(r, x) for r in G]))


NODES = [(k, s) for k in range(3) for s in (1, -1)]
CELLS = [m for m in product(range(-2, 3), repeat=3) if m > (0, 0, 0)]
CONTACTS = [(m, p, q) for m in CELLS for p in NODES for q in NODES]


def offset(L, m, p, q):
    v = [sum(m[i] * L[i][k] for i in range(3)) for k in range(3)]
    v[q[0]] += q[1]
    v[p[0]] -= p[1]
    return v


def is_link(m, p, q):
    """A link joins +e_i of a cell to -e_i of the next cell along axis i."""
    return sum(map(abs, m)) == 1 and m[p[0]] == p[1] and q == (p[0], -p[1])


def leg1():
    """n_ab + n_ba = 2 k u_a u_b and 2 - n_aa - n_bb = k (2 - u_a^2 - u_b^2) with k = 1 - cos t; n_a.n_b = 0.
    So slack = k [2 - (|u_a| + |u_b|)^2] >= 0 for every axis and angle. Here the bracket is 2/3."""
    for u in (AXIS, [1, 0, 0], [.6, .8, 0], [2 / 7, -3 / 7, 6 / 7]):
        for t in (.01, .3, 1, 2):
            n = turned(t, u)
            want = min((1 - cos(t)) * (2 - (abs(u[a]) + abs(u[b])) ** 2) for a, b in PAIRS)
            require(abs(slack(n) - want) < 1e-12, "closed form of the slack on leg 1")
            require(slack(n) > -1e-12, "turning never lengthens a cable")
    require(abs(slack(START2) - 1 / 3) < 1e-12, "slack at the end of the turn is 1/3")
    # exact fractions at 60 degrees
    require(all(abs(3 * v - round(3 * v)) < 1e-12 for r in START2 for v in r), "turned directions are thirds")


def spread(path, speeds, steps):
    """Lower bound on the squared distance of every unlinked pair, minus 2, over a leg. A pair that touches at
    the end is handled by showing its distance falls all the way through the last stretch."""
    h, worst = 1 / steps, 9.0
    ends = lattice(path(1.0))
    touching = {c for c in CONTACTS if not is_link(*c) and abs(dot(offset(ends, *c), offset(ends, *c)) - 2) < 1e-9}
    v1 = {c: R2 * sum(abs(k) * w for k, w in zip(c[0], speeds)) for c in CONTACTS}
    v2 = {c: R2 * sum(abs(k) * w * w for k, w in zip(c[0], speeds)) for c in CONTACTS}
    last = .06
    for i in range(steps):
        t = (i + .5) * h
        L = lattice(path(t))
        for c in CONTACTS:
            if is_link(*c):
                continue
            d = norm(offset(L, *c))
            low = d - v1[c] * h / 2
            if c in touching and t > 1 - last:
                continue
            require(low > R2 + 1e-9, f"balls may touch near {t:.3f}: {c}")
            worst = min(worst, low)
    fine = 400
    for i in range(fine if touching else 0):             # d/dt |v|^2 < 0 all through [1 - last, 1]
        t, g = 1 - last + (i + .5) * last / fine, last / fine
        L, V = lattice(path(t)), [[R2 * x for x in r] for r in closing_rate(t)]
        for c in touching:
            v, dv = offset(L, *c), [sum(c[0][i] * V[i][k] for i in range(3)) for k in range(3)]
            bound = 2 * v1[c] ** 2 + 2 * (norm(v) + v1[c] * g) * v2[c]
            require(2 * dot(v, dv) + bound * g / 2 < 0, f"end approach of {c}")
    return worst, len(touching)


def bars():
    ident = [((0, 0, 0), (a, s), (0, 0, 0), (b, r)) for a, b in PAIRS for s in (1, -1) for r in (1, -1)]
    return ident + [((0, 0, 0), (a, 1), tuple(int(i == a) for i in range(3)), (a, -1)) for a in range(3)]


def gap(p, d, q, e):
    """Distance between two segments p + s d and q + t e."""
    r = [x - y for x, y in zip(p, q)]
    a, b, c, f, g = dot(d, d), dot(d, e), dot(d, r), dot(e, e), dot(e, r)
    clip, D = lambda x: min(1.0, max(0.0, x)), a * f - b * b
    s = clip((b * g - c * f) / D) if D > 1e-9 else 0.0
    t = (b * s + g) / f
    if t < 0:
        t, s = 0.0, clip(-c / a)
    elif t > 1:
        t, s = 1.0, clip((b - c) / a)
    return norm([x + s * u - y - t * v for x, u, y, v in zip(p, d, q, e)])


def tube_gap(n):
    """Closest approach of two bar axes that do not share a joint."""
    L = lattice(n)
    at = lambda m, k: [sum(m[i] * L[i][j] for i in range(3)) + (k[1] if j == k[0] else 0) for j in range(3)]
    add, best = lambda m, c: tuple(x + y for x, y in zip(m, c)), 9.0
    base = [(m, k, m2, k2) for m, k, m2, k2 in bars()]
    here = [((m, k), (m2, k2), at(m, k), [y - x for x, y in zip(at(m, k), at(m2, k2))]) for m, k, m2, k2 in base]
    for c in product((-1, 0, 1), repeat=3):
        shift = [sum(c[i] * L[i][j] for i in range(3)) for j in range(3)]
        for (m, k, m2, k2), (_, _, p0, d0) in zip(base, here):
            A, B = (add(m, c), k), (add(m2, c), k2)
            q = [x + y for x, y in zip(p0, shift)]
            for A1, B1, p, d in here:
                if A1 not in (A, B) and B1 not in (A, B):
                    best = min(best, gap(p, d, q, d0))
    return best


def evaluate():
    leg1()
    # leg 2, cables: |d slack / dq| <= (2 + sqrt2)(w_a + w_b)
    steps = 400
    rate = (2 + R2) * max(SWING[a] + SWING[b] for a, b in PAIRS)
    low = min(slack(closing((i + .5) / steps)) for i in range(steps)) - rate / (2 * steps)
    require(low > .15, "cables stay slack on leg 2")
    # cells three or more apart cannot touch: |m L| >= 3 sigma, joints sit 1 from the centre, so 3 sigma - 2 > sqrt2
    path = [turned(END * i / 100) for i in range(101)] + [closing(i / 100) for i in range(101)]
    require(all(cell_floor(lattice(n)) > 1.2 for n in path), "distant cells stay apart")
    d1, _ = spread(lambda x: turned(x * END), [END] * 3, 60)
    d2, touching = spread(closing, SWING, 200)
    vols = [det(lattice(n)) for n in path]
    require(all(b <= a + 1e-12 for a, b in zip(vols, vols[1:])), "volume only falls")
    require(abs(vols[-1] - 12) < 1e-9 and abs(vols[0] - (2 + R2) ** 3) < 1e-9, "same packed volume")
    require(max(abs(a - b) for r, s in zip(closing(1), PACKED) for a, b in zip(r, s)) < 1e-12, "ends at the packed lattice")
    gaps = [tube_gap(turned(END * i / 12)) for i in range(13)] + [tube_gap(closing(i / 20)) for i in range(21)]
    require(abs(min(gaps) - 1) < 1e-9 and abs(gaps[-1] - 1) < 1e-9, "bars come closest in the packed state")
    lens = lambda n: [norm(r) / (2 + R2) for r in lattice(n)]
    return {
        "cables_per_cell": 12,
        "turn_axis": "(-1,1,-1)",
        "turn_degrees": 60,
        "cables_ever_longer_than_open": 0,
        "slack_after_turn": "1/3",
        "slack_lower_bound_closing": round(low, 3),
        "unlinked_joints_closest_turning": round(d1 / R2, 3),
        "unlinked_joints_closest_closing": "one bar length, reached only in the packed state",
        "volume_ratio": round(vols[0] / vols[-1], 4),
        "volume_only_falls": True,
        "bar_axes_closest_over_bar_length": round(min(gaps) / R2, 4),
        "bar_axes_samples": len(gaps),
        "cell_length_after_turn_over_open": round(lens(START2)[0], 4),
        "swing_degrees_leg2": [round(w * 180 / pi, 2) for w in SWING],
    }


def controls():
    """False statements the checks must reject."""
    wrong = turned(-END)
    skew = [[1, .05, 0], [.05, 1, 0], [0, 0, 1]]
    skew = [[v / norm(r) for v in r] for r in skew]
    direct = [[(2 * .7071 * (i == k) + (1 - .5) * c * R2) for k, c in enumerate(r)] for i, r in enumerate(PACKED)]
    direct = [[v / norm(r) for v in r] for r in direct]
    mid = lambda p, q: [[(a + b) / norm([x + y for x, y in zip(r, s)]) for a, b in zip(r, s)] for r, s in zip(p, q)]
    return {
        "turning_the_other_way_also_works": min(slack(mid(wrong, PACKED)), slack(mid(mid(wrong, PACKED), PACKED))) < 0,
        "going_straight_in_keeps_cables_slack": slack(direct) < 0,
        "a_plain_shear_keeps_cables_slack": slack(skew) < 0,
    }


def main(argv):
    out = {"schema": "cf-world.turn-first.v1", "evidence": "calculation only; nothing here has been built", "result": evaluate(), "must_fail_controls_rejected": controls()}
    require(all(out["must_fail_controls_rejected"].values()), f"a false statement was accepted: {out['must_fail_controls_rejected']}")
    text = json.dumps(out, indent=2, sort_keys=True) + "\n"
    if argv[1:] == ["--write"]:
        CERT.write_text(text, encoding="utf-8")
    elif argv[1:] in ([], ["--check"]):
        require(CERT.read_text(encoding="utf-8") == text, "turn_first.json does not match this run")
    else:
        raise SystemExit("usage: turn_first.py [--write | --check]")
    r = out["result"]
    print(f"PASS  no cable longer than open; slack stays above {r['slack_lower_bound_closing']} while closing; "
          f"volume falls {r['volume_ratio']}x; bar axes never closer than {r['bar_axes_closest_over_bar_length']} bar lengths.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
