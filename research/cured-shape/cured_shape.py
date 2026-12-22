#!/usr/bin/env python3
"""Checks behind the laminate section of the page. Standard library only.

1. The stretching energy of a disc with uniform curvature, in exact fractions.
2. The critical radius of a [0_2/90_2] disc, where one saddle becomes two cylinders.
3. The same for a square plate, with in-plane shear free and with Hyer's 1981 assumption that there is none.

Prints PASS and exits 0, or raises.
"""
from fractions import Fraction as F
import math

# ---------- 1. exact stretching term ----------
# w = (kx x^2 + ky y^2 + kxy xy)/2 has Gaussian curvature g = kx ky - kxy^2/4, the same everywhere.
# Trial stress function: phi = c (R^2 - x^2 - y^2)^2. phi and its slope vanish on the rim, so the rim is
# free of load. Polynomials are dicts {(power of x, power of y): coefficient}.
def mul(p, q):
    out = {}
    for (a, b), u in p.items():
        for (c, d), v in q.items():
            out[a + c, b + d] = out.get((a + c, b + d), 0) + u * v
    return out

def diff(p, nx, ny):
    for axis, n in ((0, nx), (1, ny)):
        for _ in range(n):
            q = {}
            for k, v in p.items():
                if k[axis]:
                    j = list(k); j[axis] -= 1
                    q[tuple(j)] = q.get(tuple(j), 0) + v * k[axis]
            p = q
    return {k: v for k, v in p.items() if v}

def disc_mean(p, R):
    """Mean of a polynomial over a disc of radius R, exact."""
    fact2 = lambda n: math.prod(range(n, 0, -2)) if n > 0 else 1
    tot = F(0)
    for (a, b), v in p.items():
        if a % 2 or b % 2:
            continue
        ang = F(fact2(a - 1) * fact2(b - 1), fact2(a + b)) if a + b else F(1)
        tot += v * ang * F(2, a + b + 2) * F(R) ** (a + b)
    return tot

def stretching(a, R, g):
    """Energy per area for in-plane compliance a (3x3, engineering shear), directly from the stresses."""
    c = -F(g) / (24 * (a[0][0] + a[1][1]) + 8 * (2 * a[0][1] + a[2][2]))
    rim = {(0, 0): F(R) ** 2, (2, 0): F(-1), (0, 2): F(-1)}
    phi = {k: v * c for k, v in mul(rim, rim).items()}
    N = [diff(phi, 0, 2), diff(phi, 2, 0), {k: -v for k, v in diff(phi, 1, 1).items()}]
    # compatibility: eps_x,yy + eps_y,xx - gamma_xy,xy = -g, at every point
    lhs = {}
    for i, (dx, dy, s) in enumerate(((0, 2, 1), (2, 0, 1), (1, 1, -1))):
        for j in range(3):
            for k, v in diff(N[j], dx, dy).items():
                lhs[k] = lhs.get(k, 0) + s * a[i][j] * v
    lhs = {k: v for k, v in lhs.items() if v}
    assert lhs == {(0, 0): -F(g)}, lhs
    e = F(0)
    for i in range(3):
        for j in range(3):
            e += a[i][j] * disc_mean(mul(N[i], N[j]), R) / 2
    return e

def closed_form(a, R, g):
    S = F(R) ** 4 / (3 * (24 * (a[0][0] + a[1][1]) + 8 * (2 * a[0][1] + a[2][2])))
    return S * F(g) ** 2 / 2

def exact_checks():
    cases = [
        ([[7, -2, 0], [-2, 5, 0], [0, 0, 11]], 3, F(2, 7)),
        ([[7, -2, 1], [-2, 5, -3], [1, -3, 11]], F(5, 2), F(-3, 5)),   # shear-coupled: a16, a26 drop out
        ([[1, 0, 0], [0, 1, 0], [0, 0, 2]], 1, 1),
    ]
    for a, R, g in cases:
        a = [[F(v) for v in r] for r in a]
        assert stretching(a, R, g) == closed_form(a, R, g)
    a = [[F(v) for v in r] for r in cases[1][0]]
    assert stretching(a, 2, 1) != closed_form(a, 2, 1) * F(101, 100), "control: a 1 % error must be seen"
    return len(cases)

# ---------- 2. critical radius of [0_n / 90_n], in closed form ----------
# On the saddle branch kx = -ky = k. It loses stability to kx + ky != 0 when S k^2 = D*11 + D*12.
E1, E2, V12, G12, T = 181e3, 10.3e3, .28, 7170., .125
PAGE = (.02e-6, 22.5e-6, -150.)            # expansion along and across the fiber, temperature change
HYER = (-.106e-6, 25.6e-6, -280 / 1.8)     # NASA CR-163993; the same stiffnesses
def cross_ply(n, case=PAGE):
    A1, A2, dT = case
    q = 1 - V12 * V12 * E2 / E1
    Q11, Q22, Q12, h = E1 / q, E2 / q, V12 * E2 / q, 2 * n * T
    A11, A12, A66 = h * (Q11 + Q22) / 2, h * Q12, h * G12
    # plies counted from the bottom: 0 below, 90 above. B22 = -B11, B12 = 0
    B = h * h / 8 * (Q22 - Q11)
    D11, D12 = h ** 3 * (Q11 + Q22) / 24, h ** 3 * Q12 / 12
    det = A11 ** 2 - A12 ** 2
    a11, a12 = A11 / det, -A12 / det
    s11, s12 = D11 - B * B * a11, D12 + B * B * a12
    f1, f2 = Q11 * A1 + Q12 * A2, Q12 * A1 + Q22 * A2
    Nt, Mt = h * (f1 + f2) / 2 * dT, h * h / 8 * (f2 - f1) * dT
    k0 = (Mt - B * (a11 + a12) * Nt) / (s11 - s12)
    c = 1 / (3 * (48 * a11 + 8 * (2 * a12 + 1 / A66)))
    return s11, s12, k0, c, (a11, a12, 1 / A66), A11

def needed(s11, s12, k0):
    """Stretching stiffness S at which the saddle gives way."""
    # equilibrium on the branch: (s11 - s12)(k - k0) + S k^3 = 0. Put S k^2 = s11 + s12.
    k = k0 * (s11 - s12) / (2 * s11)
    return (s11 + s12) / k ** 2

def critical_radius(n=2):
    s11, s12, k0, c, _, _ = cross_ply(n)
    return (needed(s11, s12, k0) / c) ** .25, k0

# ---------- 3. square plates ----------
def square_mean(p):
    """Mean of a polynomial over the square |x|, |y| <= 1."""
    return sum(v / ((a + 1) * (b + 1)) for (a, b), v in p.items() if a % 2 == 0 and b % 2 == 0)

def free_square(a11, a12, a66, terms):
    """S for side 1 with every edge free of load. Ritz on the stress function, so S comes from below."""
    edge = mul({(0, 0): 1, (2, 0): -1}, {(0, 0): 1, (0, 2): -1})
    f = [mul(mul(edge, edge), {(2 * i, 2 * j): 1}) for i in range(terms) for j in range(terms)]
    d = [(diff(p, 0, 2), diff(p, 2, 0), diff(p, 1, 1)) for p in f]
    dot = lambda p, q: float(square_mean(mul(p, q)))
    K = [[a11 * (dot(u[0], v[0]) + dot(u[1], v[1])) + a12 * (dot(u[0], v[1]) + dot(u[1], v[0])) + a66 * dot(u[2], v[2]) for v in d] for u in d]
    b = [float(square_mean(p)) for p in f]
    M = [row[:] + [v] for row, v in zip(K, b)]
    for i in range(len(b)):                                      # symmetric and positive definite: no pivoting needed
        for j in range(i + 1, len(b)):
            m = M[j][i] / M[i][i]
            M[j] = [x - m * y for x, y in zip(M[j], M[i])]
    z = [0.] * len(b)
    for i in reversed(range(len(b))):
        z[i] = (M[i][-1] - sum(M[i][j] * z[j] for j in range(i + 1, len(b)))) / M[i][i]
    return sum(x * y for x, y in zip(b, z)) / 16                 # side 2 to side 1

def critical_side(n, case, shear, terms=3):
    s11, s12, k0, _, (a11, a12, a66), A11 = cross_ply(n, case)
    # without shear: eps_x = c - g y^2/4, eps_y = d - g x^2/4, and y^2 has variance side^4/180
    S1 = free_square(a11, a12, a66, terms) if shear else 2 * A11 / 16 / 180
    return (needed(s11, s12, k0) / S1) ** .25

if __name__ == "__main__":
    n = exact_checks()
    r, k0 = critical_radius()
    assert 28 < r < 29, r
    hyer = [critical_side(m, HYER, shear=False) for m in (2, 4)]
    assert abs(hyer[0] - 35) < 1 and abs(hyer[1] - 71) < 2, hyer   # he prints 35 and 71 mm
    stiff, free = critical_side(2, PAGE, shear=False), critical_side(2, PAGE, shear=True)
    assert abs(free - critical_side(2, PAGE, shear=True, terms=2)) < .1 and free > 1.3 * stiff
    print(f"PASS  {n} exact cases; [0_2/90_2] saddle curvature {abs(k0)*1e3:.3f} per m, critical radius {r:.3f} mm")
    print(f"      square plate, Hyer's inputs and no shear: {hyer[0]:.1f} and {hyer[1]:.1f} mm, against his 35 and 71")
    print(f"      square plate, page inputs: {stiff:.1f} mm with no shear, {free:.1f} mm with shear free")
