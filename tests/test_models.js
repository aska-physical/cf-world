/* Checks the page's live calculations. Run: node --test tests/test_models.js */
'use strict';
const test = require('node:test'), assert = require('node:assert'), fs = require('fs'), path = require('path');
const root = path.join(__dirname, '..'), CF = require(path.join(root, 'js/models.js'));
const json = p => JSON.parse(fs.readFileSync(path.join(root, p))), near = (a, b, tol) => assert.ok(Math.abs(a - b) <= tol, `${a} is not ${b} within ${tol}`);

test('fold: on both routes bars keep their length and the ends agree', () => {
  for (const route of ['turn', 'direct']) for (const [axis, side, w] of [[[1, 0, 0], [0, 1, 0], 2], [[0, 1, 1], [1, 0, 0], 2.2], [[-1, 2, 2], [0, 1, -1], 2.4]]) {
    const m = CF.mast(axis, side, w, 5, [.25, .5]);
    for (const s of [0, .2, .45, .5, .8, 1]) {
      const p = CF.pose(m, s, null, route);
      for (const [i, j, k] of m.bars) if (k < 2) near(Math.hypot(p[3 * i] - p[3 * j], p[3 * i + 1] - p[3 * j + 1], p[3 * i + 2] - p[3 * j + 2]), Math.SQRT2, 3e-5);
    }
  }
  for (const s of [0, 1]) CF.lattice(s, 'turn').forEach((r, i) => r.forEach((v, k) => near(v, CF.lattice(s, 'direct')[i][k], 1e-12)));
  near(CF.packing(1), Math.PI / Math.sqrt(18), 1e-12); near(CF.packing(0), .2233, 5e-5); near(CF.volumeRatio(1), 3.3166, 5e-5);
});

test('fold: length ratios have the closed forms quoted', () => {
  near(CF.lengthRatio([1, 0, 0], 1), (2 + Math.SQRT2) / Math.sqrt(6), 1e-12);
  near(CF.lengthRatio([-1, 2, 2], 1), 3 * (2 + Math.SQRT2) / Math.sqrt(22), 1e-12);
  near(CF.lengthRatio([0, 1, 1], 1), (2 + Math.SQRT2) / Math.sqrt(3), 1e-12); near(CF.lengthRatio([0, 1, -1], 1), 1.13807, 1e-5);
  let best = 0; for (let a = 0; a < 180; a += .5) for (let b = -90; b <= 90; b += .5) { const x = a * Math.PI / 180, y = b * Math.PI / 180; best = Math.max(best, CF.lengthRatio([Math.cos(y) * Math.cos(x), Math.cos(y) * Math.sin(x), Math.sin(y)], 1)); }
  near(best, (2 + Math.SQRT2) / Math.sqrt((9 - Math.sqrt(17)) / 2), 1e-3); assert.ok(best < 2.1865);
});

test('fold: turning first stretches no cable, going straight in stretches two of twelve', () => {
  const span = 2 + Math.SQRT2, m = CF.mast([1, 0, 0], [0, 1, 0], 4, 4, [.5, .5]);
  assert.equal(CF.BARS.filter(b => b[3] === 2).length, 12);
  const measured = (s, route) => { const p = CF.pose(m, s, null, route); return m.bars.filter(b => b[2] === 2).map(([i, j]) => Math.hypot(p[3 * i] - p[3 * j], p[3 * i + 1] - p[3 * j + 1], p[3 * i + 2] - p[3 * j + 2]) / span); };
  let top = 0;
  for (let n = 0; n <= 400; n++) { const s = n / 400; assert.ok(CF.longestCable(s, 'turn') <= 1 + 1e-12); top = Math.max(top, CF.longestCable(s, 'direct')); if (n % 20 === 0) for (const r of ['turn', 'direct']) near(Math.max(...measured(s, r)), CF.longestCable(s, r), 1e-6); }
  near(top, (1 + Math.sqrt(3)) / (1 + Math.SQRT2), 1e-4);
  const long = measured(.32, 'direct').filter(v => v > 1.001).length, all = m.bars.filter(b => b[2] === 2).length; assert.ok(long > 0 && long < all / 4);
  for (const [f, k] of [['direct_path', 'peak'], ['turn_first', 'volume_ratio']]) near(json(`research/turn-first/${f}.json`).result[k], k === 'peak' ? top : CF.volumeRatio(1), 1e-4);
});

test('anchor: matches the sleeved-anchor certificate', () => {
  const c = json('research/sleeved-anchor/certificate.json'), base = { pitch: 220, EA: 46992 };
  for (const n of ['16', '18', '20', '24']) for (const [k, v] of Object.entries(c.peak_without_sleeves[n])) near(CF.dowelLoads({ ...base, rows: n / 2, kDowel: +k })[0], v, 1e-4);
  for (const n of ['16', '18', '20']) for (const x of [5, 10, 20, 30]) for (const [k, v] of Object.entries(c.tolerance.peaks[n].boxes['dowel_' + x])) near(Math.max(...CF.dowelLoads({ ...base, rows: n / 2, kDowel: +k, graded: true, scatter: x / 100 })), v, 6e-4);
  for (const k of [.1, 5.34, 1000]) for (const extra of [0, .1]) for (const f of CF.dowelLoads({ ...base, rows: 10, kDowel: k, graded: true, extra })) near(f, 1, 1e-9);
  const page = fs.readFileSync(path.join(root, 'js/page.js'), 'utf8'), lim = page.match(/LIMIT = \{ 8: ([\d.]+), 9: ([\d.]+), 10: ([\d.]+)/);
  ['16', '18', '20'].forEach((n, i) => near(+lim[i + 1], c.limits[n].steel_trilinear, 1e-9));
});

test('tolerance box: corners pass, middle fails', () => {
  const B = CF.BOX, c = [0, 1].flatMap(i => [0, 1].map(j => CF.boxMargin(B.tf[i], B.Ef[j])));
  assert.ok(c.every(v => v > 0)); near(Math.min(...c) + B.demand, 406.861749, 2e-6); near(CF.boxMargin(.071, 14200) + B.demand, 406.858669, 2e-6);
});

test('laminate: known stiffness, no warp when symmetric, bistable past 28.4 mm', () => {
  const X = CF.abd([0, 0, 90, 90]), Y = CF.abd([0, 90, 90, 0]);
  assert.ok(X.coupled && !Y.coupled); assert.ok(Math.hypot(...Y.k0) < 1e-12);
  near(CF.modulus(CF.abd([0]), 0), 181, 1e-9); near(CF.modulus(CF.abd([0]), 90), 10.3, 1e-9);
  const Q = CF.abd([0, 45, -45, 90, 90, -45, 45, 0]), E = CF.modulus(Q, 0); for (let a = 0; a < 180; a += 7) near(CF.modulus(Q, a), E, 1e-9);
  assert.equal(CF.shapes(X, 28.3).length, 1); assert.equal(CF.shapes(X, 28.6).length, 2);
  const [p, q] = CF.shapes(X, 50); near(p[0], -q[1], 1e-9); near(p[1], -q[0], 1e-9);
});

test('impedance: the arc ends at the two resistances', () => {
  const p = { Rinf: 12, R0: 420, tau: 1.5e-6, alpha: .75 };
  near(CF.cole(1e-6, p)[0], 420, 1e-3); near(CF.cole(1e16, p)[0], 12, 1e-3);
});
