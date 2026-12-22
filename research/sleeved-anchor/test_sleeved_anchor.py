#!/usr/bin/env python3
"""Tests for the sleeved anchor study. Standard library only."""

from __future__ import annotations

import copy
from fractions import Fraction as Q
import json
from pathlib import Path
import random
import sys
import unittest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import sleeved_anchor as s


def dense(rows, bays, load):
    """Second route to the row loads: assemble the whole stiffness matrix and eliminate."""
    m = len(rows)
    a = [[0.0] * m + [0.0] for _ in range(m)]
    a[0][m] = load
    for i, row in enumerate(rows):
        a[i][i] += sum(1 / c for c in row)
    for i, b in enumerate(bays):
        for p, q, sign in ((i, i, 1), (i + 1, i + 1, 1), (i, i + 1, -1), (i + 1, i, -1)):
            a[p][q] += sign / b
    for i in range(m):
        piv = max(range(i, m), key=lambda r: abs(a[r][i]))
        a[i], a[piv] = a[piv], a[i]
        for r in range(m):
            if r != i:
                t = a[r][i] / a[i][i]
                a[r] = [x - t * y for x, y in zip(a[r], a[i])]
    u = [a[i][m] / a[i][i] for i in range(m)]
    return [[u[i] / c for c in row] for i, row in enumerate(rows)]


class Theorem(unittest.TestCase):
    def test_exact_on_random_schedules(self):
        self.assertEqual(s.exact_checks()["random_schedules_checked_exactly"], 900)

    def test_design_values(self):
        sch = s.schedule([s.PITCH] * 7, [s.EA] * 7)
        self.assertEqual([x / s.UNIT_ROW for x in sch], [28, 21, 15, 10, 6, 3, 1, 0])
        self.assertAlmostEqual(float(sch[0]), 0.1311, places=4)
        self.assertAlmostEqual(float(sch[0] * s.P_ULT / 8), 2.957, places=3)

    def test_schedule_is_unique_up_to_a_constant(self):
        """Changing any one row by any amount breaks equality, exactly."""
        sch = s.schedule([s.PITCH] * 7, [s.EA] * 7)
        for i in range(8):
            bad = [x + (Q(1, 10 ** 6) if j == i else 0) for j, x in enumerate(sch)]
            f = s.solve([[Q(1, 10) + x] for x in bad], [s.UNIT_ROW] * 7, s.P_ULT)
            self.assertTrue(any(x[0] != s.P_ULT / 8 for x in f))
        f = s.solve([[Q(1, 10) + x + Q(3, 7)] for x in sch], [s.UNIT_ROW] * 7, s.P_ULT)
        self.assertTrue(all(x[0] == s.P_ULT / 8 for x in f))

    def test_nonlinear_laws_and_staged_clearances(self):
        self.assertEqual(len(s.nonlinear_check()), 4)

    def test_reaction_behind_with_equal_stiffness_is_symmetric(self):
        sch = s.schedule_flexible([Q(1)] * 5, [Q(1)] * 5, [Q(1)] * 5, "behind")
        self.assertEqual(sch, sch[::-1])


    def test_vogt_taper_needs_no_springs(self):
        """Vogt 1944: with a second plate taking the load behind, chord : plate = (m - j) : j shares equally."""
        m = 6
        chord, plate = [Q(m - j) for j in range(1, m)], [Q(j) for j in range(1, m)]
        self.assertEqual(s.schedule_flexible([Q(1)] * (m - 1), chord, plate, "behind"), [0] * m)
        self.assertNotEqual(s.schedule_flexible([Q(1)] * (m - 1), chord, plate, "ahead"), [0] * m)


class Solver(unittest.TestCase):
    def test_against_a_dense_matrix(self):
        rng = random.Random(3)
        for _ in range(50):
            m = rng.randint(2, 12)
            rows = [[rng.uniform(.01, .5) for _ in range(2)] for _ in range(m)]
            bays = [rng.uniform(.002, .01) for _ in range(m - 1)]
            for x, y in zip(s.solve(rows, bays, 100.0), dense(rows, bays, 100.0)):
                for p, q in zip(x, y):
                    self.assertAlmostEqual(p, q, places=8)

    def test_reproduces_cfrp_truss_row_model(self):
        for n, eta in ((12, 1.399), (14, 1.545), (16, 1.704), (18, 1.874), (20, 2.05), (24, 2.43)):
            got = s.peak(s.group(n, float(s.K_LOW), [0.0] * (n // 2)))
            self.assertAlmostEqual(got[0], eta, delta=.005)
            self.assertEqual(got[1], 1)

    def test_limits_match_cfrp_truss(self):
        self.assertAlmostEqual(s.limit(16), 1.0210, places=3)
        self.assertAlmostEqual(s.limit(18), 1.1486, places=3)


class WorstCase(unittest.TestCase):
    def test_every_corner_of_a_small_group(self):
        """Eight dowels, every combination of stiffest and softest dowel, chord at its nominal value."""
        n, k, d, y = 8, 20.0, .2, .1
        sl = s.tri_sleeves(n)
        top = 0.0
        for mask in range(2 ** 8):
            bit = lambda i: mask >> i & 1
            rows = [[(1 / k / (1 + d) + sl[i] * (1 - y)) if bit(2 * i + w) else (1 / k / (1 - d) + sl[i] * (1 + y))
                     for w in range(2)] for i in range(4)]
            top = max(top, s.peak(s.solve(rows, [float(s.UNIT_ROW)] * 3, 100.0))[0])
        self.assertAlmostEqual(top, s.worst(n, k, dowel=d, sleeve=y)[0], places=9)

    def test_every_corner_with_slack_and_either_mismatch(self):
        """Eight dowels with extra springs: stiff or soft, tight or slack, concrete shorter or longer."""
        n, k, d, y, gap, e = 8, 50.0, .1, .05, .05, 2e-4
        sl = s.tri_sleeves(n, spare=.1)
        top = 0.0
        for mask in range(2 ** 8):
            bit = lambda i: mask >> i & 1
            rows = [[(1 / k / (1 + d) + sl[i] * (1 - y)) if bit(2 * i + w) else (1 / k / (1 - d) + sl[i] * (1 + y))
                     for w in range(2)] for i in range(4)]
            for other in range(2 ** 4):                    # slack at one dowel in each row or at both
                gaps = [[0.0 if bit(2 * i + w) and other >> i & 1 else gap for w in range(2)] for i in range(4)]
                for sign in (-1, 0, 1):
                    f = s.solve(rows, [float(s.UNIT_ROW)] * 3, float(s.P_ULT), gaps, [sign * e * 220.0] * 3)
                    top = max(top, s.peak(f)[0])
        self.assertAlmostEqual(top, s.worst(n, k, dowel=d, sleeve=y, spare=.1, gap=gap, strain=e, stretch=e)[0], places=9)

    def test_warming_breaks_the_small_extra_spring(self):
        """0.1 mm/kN is enough when the concrete only shortens, and not when it can also lengthen."""
        box = dict(dowel=.10, sleeve=.05, chord=.02, gap=.05, strain=2e-4)
        self.assertLess(s.worst_any_k(20, spare=.1, **box)[0], s.limit(20))
        self.assertGreater(s.worst_any_k(20, spare=.1, stretch=2e-4, **box)[0], s.limit(20))
        self.assertLess(s.worst_any_k(20, spare=.2, stretch=2e-4, **box)[0], s.limit(20))

    def test_every_chord_corner(self):
        n, k, z = 16, 20.0, .05
        top = 0.0
        for mask in range(2 ** 7):
            bays = [float(s.UNIT_ROW) / (1 + (z if mask >> i & 1 else -z)) for i in range(7)]
            rows = [[1 / k + x] * 2 for x in s.tri_sleeves(n)]
            top = max(top, s.peak(s.solve(rows, bays, 100.0))[0])
        self.assertAlmostEqual(top, s.worst(n, k, chord=z)[0], places=9)

    def test_random_samples_never_beat_it(self):
        mc = s.monte_carlo(trials=1000)
        self.assertLess(mc["largest_seen"], mc["corner"])

    def test_sixteen_dowels_do_not_survive_five_percent_scatter(self):
        self.assertTrue(all(s.worst(16, k, dowel=.05)[0] > s.limit(16) for k in s.STIFFNESSES))


class Controls(unittest.TestCase):
    def test_wrong_designs_fail(self):
        c = s.controls()
        for name in ("no_sleeves", "uniform_sleeves_same_total", "schedule_reversed",
                     "sleeves_cut_for_chord_EA_50pct_too_high", "sleeves_cut_for_chord_EA_50pct_too_low"):
            self.assertTrue(all(v["peak"] > s.limit(16) for v in c[name].values()), name)

    def test_release_order_needs_the_reversed_schedule(self):
        r = s.slip_and_prestress()["dowels_set_after_stressing_then_released"]
        self.assertGreater(r["triangular"]["5.34"]["peak"], r["no_sleeves"]["5.34"]["peak"])

    def test_identical_soft_springs_also_work_with_more_dowels(self):
        """The rival design. Grading saves travel; it is not the only way through the gate."""
        u = s.ungraded_springs()
        self.assertIsInstance(u["16"]["all_tolerances"], str)
        self.assertGreater(u["20"]["all_tolerances"]["travel_mm"], 2 * u["graded_for_comparison"]["20_spare0.2"]["first_row_travel_mm"])
        self.assertLess(u["24"]["all_tolerances"]["travel_mm"], 2 * u["graded_for_comparison"]["24_spare0.05"]["first_row_travel_mm"])

    def test_disc_formula_against_catalogue(self):
        self.assertAlmostEqual(s.disc_load(50, 25.4, 3, 1.1, .825), 12.0, delta=.2)
        self.assertAlmostEqual(s.disc_load(16, 8.2, .9, .35, .2625), 1.0, delta=.03)


class Certificate(unittest.TestCase):
    def test_matches_and_rejects_a_change(self):
        fresh = json.loads(json.dumps(s.build()))
        disk = json.loads(s.CERT.read_text(encoding="utf-8"))
        s.same(fresh, disk)
        bad = copy.deepcopy(disk)
        bad["limits"]["16"]["steel_trilinear"] = 1.2
        with self.assertRaises(s.CheckFailed):
            s.same(fresh, bad)
        bad = copy.deepcopy(disk)                 # a small number must be held as tightly as a large one
        bad["hardware"]["rows"][6]["compliance_mm_per_kN"] += .001
        with self.assertRaises(s.CheckFailed):
            s.same(fresh, bad)


if __name__ == "__main__":
    unittest.main()
