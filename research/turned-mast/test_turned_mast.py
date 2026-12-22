"""Tests for the turned-mast study. Run: python3 -I -B test_turned_mast.py"""

import importlib.util
import json
import math
import unittest
from fractions import Fraction
from pathlib import Path

_spec = importlib.util.spec_from_file_location("turned_mast", Path(__file__).resolve().parent / "turned_mast.py")
tm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tm)


class Exact(unittest.TestCase):
    def test_beta_makes_the_lattice_isotropic(self):
        self.assertTrue(tm.require_isotropic(tm.BETA_F)["exactly_isotropic"])

    def test_nearby_rational_beta_is_not_exactly_isotropic(self):
        # Correct to ten digits, and still refused: the test is exact, not a tolerance.
        out = tm.isotropy(tm.fq(Fraction(3623231811, 10**10)))
        self.assertFalse(out["exactly_isotropic"])
        self.assertAlmostEqual(out["zener_ratio"], 1.0, places=9)

    def test_field_inverse(self):
        x = tm.F((Fraction(3), Fraction(-1, 7)), (Fraction(2, 5), Fraction(4)))
        y = x * x.inv()
        self.assertEqual((y.u, y.v), ((1, 0), (0, 0)))

    def test_length_claims(self):
        tm.require_length_claim((-1, 2, 2), 2.18374)
        tm.require_length_claim((0, 1, 1), 1.97120)
        for n, claim in (((1, 0, 0), 3.3166), ((-1, 2, 2), 2.19), ((0, 1, -1), 1.9712), ((1, 2, 2), 2.18374)):
            with self.assertRaises(tm.CheckFailure):
                tm.require_length_claim(n, claim)

    def test_turning_45_degrees_gains_exactly_root_two(self):
        self.assertEqual(tm.dot(tm.folded((0, 1, 1)), tm.folded((0, 1, 1))), tm.dot(tm.folded((1, 0, 0)), tm.folded((1, 0, 0))))
        self.assertAlmostEqual(tm.shortening((0, 1, 1)) / tm.shortening((1, 0, 0)), math.sqrt(2), places=14)


class FoldPaths(unittest.TestCase):
    def test_cited_fold_stretches_two_cables_per_cell(self):
        state = tm.path_state(tm.cited_fold(math.atan(1 / math.sqrt(2))))
        self.assertAlmostEqual(state["longest_cable"], (1 + math.sqrt(3)) / (1 + math.sqrt(2)), places=12)
        with self.assertRaises(tm.CheckFailure):
            tm.require_cables_never_stretch(tm.cited_fold, 0.0, math.pi / 2)

    def test_two_leg_path_reaches_the_same_closed_state_without_stretch(self):
        tm.require_cables_never_stretch(tm.leg_turn, 0.0, math.pi / 2)
        end = tm.require_cables_never_stretch(tm.leg_shear, math.pi / 4, math.pi / 2)["end"]
        self.assertAlmostEqual(end["best_line"], tm.MAX_SHORTENING, places=12)

    def test_going_past_the_end_of_the_third_leg_is_refused(self):
        tm.require_cables_never_stretch(tm.leg_back, math.pi / 2, tm.BACK_END)
        with self.assertRaises(tm.CheckFailure):
            tm.require_cables_never_stretch(tm.leg_back, math.pi / 2, tm.BACK_END - 0.05)

    def test_a_changed_strut_is_noticed(self):
        self.assertGreater(tm.path_state(((1.5, 0.0, 0.0), (0.0, math.sqrt(2), 0.0), (0.0, 0.0, math.sqrt(2))))["strut_error"], 0.05)

    def test_mirrored_fold_swaps_the_two_diagonals(self):
        # The open lattice is its own mirror image, so the same mast can fold either way.
        flip = (1, 1, -1)
        rows = [[flip[r] * flip[k] * tm.L1[r][k] for k in range(3)] for r in range(3)]
        self.assertAlmostEqual(tm.line_ratio(rows, (0, 1, -1)), tm.shortening((0, 1, 1)), places=12)
        self.assertAlmostEqual(tm.line_ratio(rows, (0, 1, 1)), tm.shortening((0, 1, -1)), places=12)


class Sections(unittest.TestCase):
    def test_hollow_sections_are_refused(self):
        for axis, cols in tm.HOLLOW.values():
            with self.assertRaises(tm.CheckFailure):
                tm.require_tensionable(axis, cols)

    def test_stiffness_does_not_depend_on_which_cube_axis(self):
        # [1,0,0] and a renamed copy along [0,0,1] are the same mast by symmetry.
        tm.AXES["z"] = ((0, 0, 1), (1, 0, 0), (0, 1, 0))
        try:
            a = tm.evaluate_section("[1,0,0]", [(0, 0), (0, 1), (1, 0), (1, 1)])
            b = tm.evaluate_section("z", [(0, 0), (0, 1), (1, 0), (1, 1)])
        finally:
            del tm.AXES["z"]
        self.assertAlmostEqual(a["EI_weak"], b["EI_weak"], places=12)
        self.assertAlmostEqual(a["GJ"], b["GJ"], places=12)

    def test_moving_a_section_changes_nothing(self):
        axis, cols = tm.SECTIONS["011-2x3"]
        a, b = tm.evaluate_section(axis, cols), tm.evaluate_section(axis, [(i + 2, j - 3) for i, j in cols])
        self.assertAlmostEqual(a["EI_weak"], b["EI_weak"], places=10)

    def test_two_loose_cells_do_not_bend_as_a_beam(self):
        with self.assertRaises(tm.CheckFailure):
            tm.evaluate_section("[1,0,0]", [(0, 0), (0, 1)])

    def test_certificate_and_tampering(self):
        live = tm.rounded(tm.run())
        stored = json.loads(tm.CERT.read_text(encoding="utf-8"))
        tm.compare(live, stored)
        stored["boom_5m_equal_width_equal_mass"]["122-27"]["EI_ratio"] = 0.9
        with self.assertRaises(tm.CheckFailure):
            tm.compare(live, stored)


if __name__ == "__main__":
    unittest.main()
