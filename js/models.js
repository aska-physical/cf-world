/* Every calculation the page runs live. Pure functions, no DOM.
   tests/test_models.js checks them against the source repositories. */
(function (root, make) {
  if (typeof module === 'object' && module.exports) module.exports = make();
  else root.CF = make();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const R2 = Math.SQRT2;

  /* ---------- small vector helpers ---------- */
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const len = a => Math.hypot(a[0], a[1], a[2]);
  const unit = a => { const l = len(a); return [a[0] / l, a[1] / l, a[2] / l]; };
  const rowTimes = (n, L) => [0, 1, 2].map(k => n[0] * L[0][k] + n[1] * L[1][k] + n[2] * L[2][k]);

  /* ---------- fold: s = 0 open, s = 1 packed ----------
     A cell is a rigid octahedron with joints at +-e_i. A link of length sqrt(2) runs along the unit
     vector n_i to the next cell, so the lattice rows are L_i = 2 e_i + sqrt(2) n_i.
     'turn' turns every octahedron 60 degrees, then closes: no cable is ever longer than when open.
     'direct' is the one-parameter fold published first, which stretches two cables in twelve.
     Both end in the same packed lattice. See research/turn-first. */
  const PACKED = [[0, -1, -1], [1, 0, -1], [1, -1, 0]].map(r => r.map(v => v * Math.SQRT1_2)), TURN = .5;
  function turned(t) {
    const c = Math.cos(t), k = (1 - c) / 3, w = Math.sin(t) / Math.sqrt(3);
    return [[c + k, -k - w, k - w], [-k + w, c + k, -k - w], [k + w, -k + w, c + k]];
  }
  const START = turned(Math.PI / 3), SWING = START.map((p, i) => Math.acos(dot(p, PACKED[i])));
  function links(s, route) {
    if (route === 'direct') { const a = (1 - s * s) / (1 + s * s), u = 2 * s / (1 + s * s); return PACKED.map((r, i) => r.map((v, k) => (i === k ? a : 0) + u * v)); }
    if (s <= TURN) return turned(Math.PI / 3 * s / TURN);
    const q = (s - TURN) / (1 - TURN);
    return START.map((p, i) => { const w = SWING[i], f = Math.sin((1 - q) * w) / Math.sin(w), g = Math.sin(q * w) / Math.sin(w); return p.map((v, k) => f * v + g * PACKED[i][k]); });
  }
  const lattice = (s, route) => links(s, route).map((r, i) => r.map((v, k) => (i === k ? 2 : 0) + R2 * v));
  /* longest cable over its open length */
  const longestCable = (s, route) => { const n = links(s, route); let m = 0;
    for (const [a, b] of [[0, 1], [0, 2], [1, 2]]) for (const g of [1, -1]) m = Math.max(m, len([0, 1, 2].map(k => (k === a ? 1 : k === b ? g : 0) + R2 * (n[a][k] + g * n[b][k]))));
    return m / (2 + R2); };
  const det = L => dot(L[0], cross(L[1], L[2]));
  const volumeRatio = (s, route) => det(lattice(0)) / det(lattice(s, route));
  /* open length over length at s, along lattice direction n */
  const lengthRatio = (n, s, route) => (2 + R2) * len(n) / len(rowTimes(n, lattice(s, route)));
  /* sphere packing fraction: six balls of radius 1/sqrt(2) per cell */
  const packing = (s, route) => 6 * (4 * Math.PI / 3) * Math.pow(Math.SQRT1_2, 3) / det(lattice(s, route));

  const MOTIF = [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]];
  /* bars of one cell: [node, node, cell shift, kind], kind 0 edge, 1 link, 2 cable */
  const BARS = (() => {
    const out = [], e = [[1, 0, 0], [0, 1, 0], [0, 0, 1]], id = (ax, plus) => 2 * ax + (plus ? 0 : 1);
    const add = (p, q, m) => p.map((v, i) => v + m * q[i]);
    for (const [a, b] of [[0, 1], [0, 2], [1, 2]]) {
      for (const pa of [1, 0]) for (const pb of [1, 0]) out.push([id(a, pa), id(b, pb), [0, 0, 0], 0]);
      out.push([id(a, 1), id(b, 0), add(e[a], e[b], 1), 2], [id(b, 1), id(a, 0), add(e[a], e[b], 1), 2],
               [id(a, 0), id(b, 0), add(e[b], e[a], -1), 2], [id(b, 1), id(a, 1), add(e[b], e[a], -1), 2]);
    }
    for (let a = 0; a < 3; a++) out.push([id(a, 1), id(a, 0), e[a], 1]);
    return out;
  })();

  /* Cells whose centres fall inside a square prism of width w and length h (in cells). */
  function mast(axis, side, w, h, off) {
    const z = unit(axis), x = unit(side), y = cross(z, x), o = off || [0, 0], R = Math.ceil(h + w) + 1, cells = [];
    for (let i = -R; i <= R; i++) for (let j = -R; j <= R; j++) for (let k = -R; k <= R; k++) {
      const n = [i, j, k], d = dot(n, z);
      if (d > -1e-9 && d < h - 1e-9 && Math.abs(dot(n, x) + o[0]) < w / 2 && Math.abs(dot(n, y) + o[1]) < w / 2) cells.push(n);
    }
    const where = new Map(cells.map((c, i) => [c.join(), i])), bars = [];
    cells.forEach((c, i) => BARS.forEach(([p, q, sh, kind]) => {
      const j = where.get([c[0] + sh[0], c[1] + sh[1], c[2] + sh[2]].join());
      if (j !== undefined) bars.push([6 * i + p, 6 * j + q, kind]);
    }));
    return { axis, side, cells, bars, w, h };
  }
  /* Node positions at s, turned so the mast axis points along +x and starts at 0. */
  function pose(m, s, out, route) {
    const L = lattice(s, route), X = unit(rowTimes(m.axis, L)), t = rowTimes(m.side, L);
    const Y = unit([0, 1, 2].map(k => t[k] - dot(t, X) * X[k])), Z = cross(X, Y);
    out = out || new Float32Array(m.cells.length * 18);
    let q = 0, sy = 0, sz = 0;
    for (const c of m.cells) {
      const p = rowTimes(c, L);
      for (const v of MOTIF) {
        const r = [p[0] + v[0], p[1] + v[1], p[2] + v[2]];
        out[q++] = dot(r, X); const y = dot(r, Y), z = dot(r, Z); out[q++] = y; out[q++] = z; sy += y; sz += z;
      }
    }
    const n = m.cells.length * 6; sy /= n; sz /= n;
    for (let i = 0; i < n; i++) { out[3 * i + 1] -= sy; out[3 * i + 2] -= sz; }
    return out;
  }

  /* ---------- anchor: load carried by each dowel row ----------
     Rows are numbered from the loaded end. Rigid concrete, elastic strip, one spring per row.
     'graded' adds a compliance of (pitch/EA) times 28, 21, 15, ... to the rows. */
  const triangle = k => k * (k + 1) / 2;
  function chain(c, u) {
    /* unknown last-row load F_m = 1, walk back towards the loaded end, then scale */
    const rows = c.length, F = new Array(rows).fill(0); F[rows - 1] = 1;
    let below = 1, slip = c[rows - 1];
    for (let i = rows - 2; i >= 0; i--) { slip += below * u; F[i] = slip / c[i]; below += F[i]; }
    return F.map(f => f * rows / below);
  }
  /* Load on the worst dowel of every row, as a multiple of the average dowel.
     Two dowels per row. scatter 0.1 means each dowel's stiffness may be 10 % off either way; the worst
     case for a dowel is that it is stiff and all the others are soft. extra is a sleeve added to all. */
  function dowelLoads({ rows, pitch, EA, kDowel, graded = false, extra = 0, scatter = 0 }) {
    const u = pitch / EA, sleeve = i => (graded ? 2 * u * triangle(rows - 1 - i) : 0) + extra;
    const stiff = i => 1 / (kDowel * (1 + scatter)) + sleeve(i), soft = i => 1 / (kDowel * (1 - scatter)) + sleeve(i);
    return Array.from({ length: rows }, (_, r) => {
      const c = Array.from({ length: rows }, (_, i) => i === r ? 1 / (1 / stiff(i) + 1 / soft(i)) : soft(i) / 2);
      return chain(c, u)[r] * 2 * soft(r) / (stiff(r) + soft(r));
    });
  }

  /* ---------- section: ACI 440.2R-17 flexure, US units, port of flexure440.py ---------- */
  function flexure(p) {
    const ECU = 0.003, area = p.n * p.tf * p.w, fc = p.fc;
    const efd = Math.min(0.083 * Math.sqrt(fc / (p.n * p.Ef * p.tf)), 0.9 * p.CE * p.efu);
    const ecp = 1.7 * fc / p.Ec;
    const at = c => {
      const tr = ECU * (p.df - c) / c - p.ebi, peel = tr > efd, efe = peel ? efd : tr;
      const ec = peel ? (efe + p.ebi) * c / (p.df - c) : ECU;
      const es = (efe + p.ebi) * (p.d - c) / (p.df - c), fs = Math.min(p.Es * es, p.fy);
      const beta = (4 * ecp - ec) / (6 * ecp - 2 * ec), alpha = (3 * ecp * ec - ec * ec) / (3 * beta * ecp * ecp);
      return { c, peel, efe, es, fs, beta, out: alpha * fc * p.b * beta * c - p.As * fs - area * p.Ef * efe };
    };
    let lo = 0.05, hi = p.h * 0.95;
    for (let i = 0; i < 90; i++) { const m = (lo + hi) / 2; if (at(m).out > 0) hi = m; else lo = m; }
    const s = at((lo + hi) / 2), esy = p.fy / p.Es;
    const Mn = p.As * s.fs * (p.d - s.beta * s.c / 2) + 0.85 * area * p.Ef * s.efe * (p.df - s.beta * s.c / 2);
    const phi = s.es >= 0.005 ? 0.9 : s.es <= esy ? 0.65 : 0.65 + 0.25 * (s.es - esy) / (0.005 - esy);
    return { phiMn: phi * Mn / 12, phi, peel: s.peel, efd, c: s.c };
  }
  /* The tolerance box of cfrp-strengthening/tracks/exact-krawczyk-tolerance-envelope */
  const BOX = { b: 14, d: 24, df: 27, h: 27, As: 4, fy: 60, Es: 29000, fc: 6, Ec: 3605, ebi: 0.0013, n: 1, w: 1,
                CE: 0.85, efu: 0.015, tf: [0.065, 0.077], Ef: [14000, 14400], demand: 406.86 };
  const boxMargin = (tf, Ef) => flexure({ ...BOX, tf, Ef }).phiMn - BOX.demand;

  /* ---------- laminate: classical lamination theory + von Karman disc ----------
     T300/5208, Tsai and Hahn (1980). MPa, mm, K. */
  const PLY = { E1: 181000, E2: 10300, v12: 0.28, G12: 7170, a1: 0.02e-6, a2: 22.5e-6, t: 0.125 };
  const inv3 = M => {
    const c = [cross(M[1], M[2]), cross(M[2], M[0]), cross(M[0], M[1])], d = dot(M[0], c[0]);
    return [0, 1, 2].map(i => [0, 1, 2].map(j => c[j][i] / d));
  };
  const mul = (A, B) => A.map(r => [0, 1, 2].map(j => r[0] * B[0][j] + r[1] * B[1][j] + r[2] * B[2][j]));
  const mv = (A, v) => A.map(r => dot(r, v));
  const zero = () => [[0, 0, 0], [0, 0, 0], [0, 0, 0]];
  function abd(stack, dT = -150, m = PLY) {
    const v21 = m.v12 * m.E2 / m.E1, q = 1 - m.v12 * v21, h = stack.length * m.t;
    const Q = [[m.E1 / q, m.v12 * m.E2 / q, 0], [m.v12 * m.E2 / q, m.E2 / q, 0], [0, 0, m.G12]];
    const A = zero(), B = zero(), D = zero(), N = [0, 0, 0], M = [0, 0, 0];
    stack.forEach((deg, k) => {
      const c = Math.cos(deg * Math.PI / 180), s = Math.sin(deg * Math.PI / 180);
      const T = [[c * c, s * s, c * s], [s * s, c * c, -c * s], [-2 * c * s, 2 * c * s, c * c - s * s]];
      const Tt = [0, 1, 2].map(i => [0, 1, 2].map(j => T[j][i])), Qb = mul(mul(Tt, Q), T);
      const f = mv(mul(Tt, Q), [m.a1, m.a2, 0]), l = -h / 2 + k * m.t, u = l + m.t;
      const I0 = u - l, I1 = (u * u - l * l) / 2, I2 = (u ** 3 - l ** 3) / 3;
      for (let i = 0; i < 3; i++) {
        N[i] += f[i] * dT * I0; M[i] += f[i] * dT * I1;
        for (let j = 0; j < 3; j++) { A[i][j] += Qb[i][j] * I0; B[i][j] += Qb[i][j] * I1; D[i][j] += Qb[i][j] * I2; }
      }
    });
    const a = inv3(A), aB = mul(a, B), Bt = mul(B, aB), Ds = D.map((r, i) => r.map((v, j) => v - Bt[i][j]));
    const aN = mv(a, N), BaN = mv(B, aN), k0 = mv(inv3(Ds), M.map((v, i) => v - BaN[i]));
    const eps = aN.map((v, i) => v - dot(aB[i], k0));
    return { A, B, D, h, a, Ds, k0, cte: eps.map(e => e / dT), coupled: Math.max(...B.flat().map(Math.abs)) > 1e-6 * Math.abs(A[0][0]) * h };
  }
  /* membrane modulus of the laminate in direction deg, bending restrained (GPa) */
  function modulus(L, deg) {
    const c = Math.cos(deg * Math.PI / 180), s = Math.sin(deg * Math.PI / 180), v = [c * c, s * s, c * s];
    return 1 / (L.h * dot(v, mv(L.a, v))) / 1000;
  }
  /* Stable cured shapes of a disc of radius R with uniform curvature. The stretching term is
     exact for a clamped stress function on a disc; see research/cured-shape. */
  function shapes(L, R) {
    const { a, Ds, k0 } = L, S = R ** 4 / (3 * (24 * (a[0][0] + a[1][1]) + 8 * (2 * a[0][1] + a[2][2])));
    const g = k => k[0] * k[1] - k[2] * k[2] / 4, sub = k => k.map((v, i) => v - k0[i]);
    const U = k => 0.5 * dot(sub(k), mv(Ds, sub(k))) + 0.5 * S * g(k) ** 2;
    const grad = k => { const d = [k[1], k[0], -k[2] / 2], G = g(k); return mv(Ds, sub(k)).map((v, i) => v + S * G * d[i]); };
    const hess = k => { const d = [k[1], k[0], -k[2] / 2], G = g(k), H = [[0, 1, 0], [1, 0, 0], [0, 0, -0.5]];
      return Ds.map((r, i) => r.map((v, j) => v + S * (d[i] * d[j] + G * H[i][j]))); };
    const minors = H => Math.min(H[0][0] / Ds[0][0], (H[0][0] * H[1][1] - H[0][1] ** 2) / (Ds[0][0] * Ds[1][1]), dot(H[0], cross(H[1], H[2])) / dot(Ds[0], cross(Ds[1], Ds[2])));
    const m = Math.max(...k0.map(Math.abs)), out = [];
    if (m < 1e-9) return [[0, 0, 0]];
    const seeds = [k0]; for (const i of [1, -1]) seeds.push([i * m, 0, 0], [0, i * m, 0], [m * i / 2, m * i / 2, m], [m * i / 2, m * i / 2, -m]);
    for (const seed of seeds) {
      let k = seed.slice(), shift = 0;
      for (let it = 0; it < 400; it++) {
        const G = grad(k), H = hess(k); shift = 0;
        while (minors(H.map((r, i) => r.map((v, j) => v + (i === j ? shift * Ds[0][0] : 0)))) <= 1e-9) shift = shift ? shift * 2 : 0.01;
        const step = mv(inv3(H.map((r, i) => r.map((v, j) => v + (i === j ? shift * Ds[0][0] : 0)))), G);
        let t = 1; const u = U(k); while (t > 1e-7 && U(k.map((v, i) => v - t * step[i])) > u) t /= 2;
        k = k.map((v, i) => v - t * step[i]);
        if (Math.hypot(...step) < 1e-13) break;
      }
      if (minors(hess(k)) > 1e-7 && Math.hypot(...grad(k)) < 1e-6 && !out.some(o => Math.hypot(o[0] - k[0], o[1] - k[1], o[2] - k[2]) < 1e-3 * m)) out.push(k);
    }
    return out.sort((p, q) => U(p) - U(q) || p[0] - q[0]);
  }

  /* ---------- Cole impedance arc: [Re, -Im] in ohm ---------- */
  function cole(f, { Rinf, R0, tau, alpha }) {
    const m = Math.pow(2 * Math.PI * f * tau, alpha), th = alpha * Math.PI / 2, x = 1 + m * Math.cos(th), y = m * Math.sin(th), d = x * x + y * y;
    return [Rinf + (R0 - Rinf) * x / d, (R0 - Rinf) * y / d];
  }

  /* ---------- a strip over a hollow, and carbon round a corner; studies in cfrp-strengthening ---------- */
  /* Radius in mm of a surface that is h mm hollow under a 1 m straightedge. */
  const hollowRadius = h => 1e6 / (8 * h) + h / 2;
  /* A loose length a of strip pulled from arc to chord frees G = N a^2 / 8R^2 per unit area. N and G in N/mm. */
  const runningPocket = (R, N, G) => R * Math.sqrt(8 * G / N);
  /* Round a 90 degree corner to radius r: add standOff on each face, with a tip of that thickness, or cut cutBack off the point. */
  const standOff = (r, tip = 0) => (tip + (Math.SQRT2 - 1) * r) / Math.SQRT2, cutBack = r => (Math.SQRT2 - 1) * r;
  /* A 45 degree chamfer holds an arc of radius leg / (2 - sqrt 2); this much comes off each of its two edges. */
  const chamferLeg = r => r * (2 - Math.SQRT2), edgeGrind = r => r * (1 / Math.cos(Math.PI / 8) - 1);
  /* Net push of a sheet with tension T per width that turns by an angle in degrees. */
  const turnPush = (T, deg) => 2 * T * Math.sin(deg * Math.PI / 360);
  /* Through crack of half length a in a plate of width w. Only the part of the cycle still in tension counts. */
  const crackShape = (a, w) => Math.sqrt(Math.PI * a / Math.cos(Math.PI * a / w));
  const crackK = (top, low, squeeze, a, w) => crackShape(a, w) * (Math.max(top - squeeze, 0) - Math.max(low - squeeze, 0));
  const needSqueeze = (top, low, a, w, limit) => crackShape(a, w) * (top - Math.max(low, 0)) <= limit ? 0 : top - limit / crackShape(a, w);
  /* Bending strength in kN m with ACI 440.2R-17 factors, from data/strengthening.json. Row: strands cut. Column: carbon layers. */
  const GIRDER = { need: 2107.36, one: 1189.31, several: 1399.80,
loose: [[2271.3, 2376.1, 1946.5, 1785.9, 1798.8, 1809.5, 1814.5], [2107.6, 2220.7, 1824.7, 1677.5, 1692.6, 1704.9, 1711.8], [1943.2, 2064.7, 1702.6, 1568.7, 1586.0, 1600.3, 1608.9], [1777.9, 1908.3, 1579.9, 1459.5, 1479.1, 1495.5, 1506.0], [1612.0, 1751.3, 1456.9, 1350.0, 1371.8, 1390.3, 1402.9], [1445.4, 1593.8, 1333.4, 1240.1, 1264.0, 1284.7, 1299.4], [1278.4, 1435.9, 1209.5, 1129.8, 1155.9, 1178.7, 1195.6], [1110.6, 1277.4, 1085.1, 1019.1, 1047.3, 1072.2, 1091.2], [943.4, 1078.3, 929.2, 907.9, 938.4, 965.4, 986.4]],
    held: [[2271.3, 2446.2, 2709.6, 2971.8, 3232.8, 3492.5, 3750.9], [2107.6, 2287.5, 2551.7, 2814.7, 3076.4, 3336.9, 3596.1], [1943.2, 2128.5, 2393.5, 2657.2, 2919.7, 3180.9, 3440.9], [1777.9, 1968.9, 2234.6, 2499.1, 2762.3, 3024.3, 3285.1], [1612.0, 1808.9, 2075.4, 2340.7, 2604.7, 2867.5, 3129.0], [1445.4, 1648.5, 1915.8, 2181.7, 2446.4, 2709.9, 2972.2], [1278.4, 1487.6, 1755.6, 2022.3, 2287.8, 2552.1, 2815.1], [1110.6, 1326.2, 1595.0, 1862.5, 2128.8, 2393.7, 2657.5], [943.4, 1164.4, 1434.0, 1702.1, 1969.1, 2234.9, 2499.4]] };
  return { hollowRadius, runningPocket, standOff, cutBack, chamferLeg, edgeGrind, turnPush, crackK, needSqueeze, GIRDER, TURN, links, lattice, longestCable, det, volumeRatio, lengthRatio, packing, mast, pose, BARS, triangle, dowelLoads, flexure, BOX, boxMargin, PLY, abd, modulus, shapes, cole, dot, cross, unit };
});
