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

test('curve: loose length and radius match the curved-soffits study', () => {
  for (const [N, R, G, a] of [[500, 25000, .1, 1000], [1000, 25000, .1, 707.107], [1362.32, 6260, .1, 151.698], [400, 3000, .1, 134.164], [2000, 3000, .15, 73.485]]) near(CF.runningPocket(R, N, G), a, 1e-2);
  for (const [h, R] of [[5, 25002.5], [10, 12505], [20, 6260], [50, 2525]]) near(CF.hollowRadius(h), R, 1e-9);
  const o = json('data/strengthening.json').curves.options_50kN_R_10m; for (const [k, w] of [['plate 50 x 1.4 mm', 50], ['strip 100 x 0.7 mm', 100], ['strip 200 x 0.35 mm', 200]]) near(CF.runningPocket(1e4, 5e4 / w, .1), o[k], 1e-2);
});

test('corner: nose, chamfer and pull match the square-corners study', () => {
  const c = json('data/strengthening.json').corners;
  for (const r of c.nose.table) { near(CF.standOff(r.radius_mm), r.standoff_min_mm, 1e-4); near(CF.standOff(r.radius_mm, 5), r.standoff_tip5_mm, 1e-4); near(CF.cutBack(r.radius_mm), r.grind_bite_mm, 1e-4); near(2 * 158.984 / r.radius_mm, r.pressure_2ply_mpa, 1e-3); }
  for (const r of c.nose.chamfer_to_arc) { near(CF.chamferLeg(r.radius_mm), r.leg_mm, 1e-3); near(CF.edgeGrind(r.radius_mm), r.edge_grind_mm, 1e-4); }
  for (const deg of [45, 90]) for (const n of [1, 2]) near(CF.turnPush(158.984 * n, deg), c.inside.tie_kn_per_m[deg][n], .01);
  near(CF.turnPush(1, 45), c.forces.chamfer_edge_over_T, 1e-5);
  const page = fs.readFileSync(path.join(root, 'js/page.js'), 'utf8'), y = page.match(/\['1 ply', '#\w+', \[([^\]]+)\]\], \['2 plies', '#\w+', \[([^\]]+)\]/);
  c.radius_tests.yang.forEach((q, i) => { near(+y[1].split(',')[i], q.ratio_1 * 100, .06); near(+y[2].split(',')[i], q.ratio_2 * 100, .06); });
});

test('bridge: girder table and crack squeeze match the bridge-members study', () => {
  const d = json('data/strengthening.json'), G = CF.GIRDER, f = d.bridges.flange_example;
  assert.deepEqual(G.loose, d.girder.design_loose); assert.deepEqual(G.held, d.girder.design_held);
  for (let c = 0; c < 6; c++) { assert.ok(G.loose[c][2] < G.loose[c][1]); assert.ok(G.held[c][2] > G.held[c][1]); } assert.ok(G.held[4][3] > G.need && G.held[4][2] < G.need && G.loose[4].every(v => v < G.need));
  near(G.need, d.girder.demand_kNm.strength_I, .01); near(G.one, d.girder.demand_kNm['bare_check_1.1D_0.75L'], .01); near(G.several, d.girder.demand_kNm['bare_check_1.1D_1.0L'], .01);
  for (const r of f.rows) near(CF.needSqueeze(115, 70, r.half_crack_mm, 400, 100), r.K_th_100.prestress_MPa, 1e-4);
  const at = { 0: 0, 35: 1, 70: 2, 90: 3 }; for (const p in at) near(CF.crackK(115, 70, +p, 20, 400), f.K_for_20mm_crack_at_prestress_0_35_70_90[at[p]], 1e-3);
  for (let a = 2; a < 190; a++) assert.ok(CF.needSqueeze(115, 70, a, 400, 100) < 115);
  for (const r of d.bridges.empa_plate.runs) near(CF.crackK(r.smax_MPa, r.smax_MPa - r.range_MPa, d.bridges.empa_plate.prestress_on_steel_MPa, 8.6, 150), r.delta_K, 2);
});
