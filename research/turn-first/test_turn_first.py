"""Cross-check written separately: place the joints, find the cables by measuring the open lattice, move everything."""
import math
import pathlib
import subprocess
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
R2, SPAN = math.sqrt(2), 2 + math.sqrt(2)
END = ((0, -1, -1), (1, 0, -1), (1, -1, 0))


def direct(t):
    """Links on the direct path, t in [0, 1]."""
    t *= math.pi / 2
    return [[R2 * math.cos(t) * (i == k) + math.sin(t) * END[i][k] for k in range(3)] for i in range(3)]


def turn_first(t):
    """Links on the turn-first path. Quaternion rotation here, matrices in the script."""
    def spin(v, ang):
        w, s = math.cos(ang / 2), math.sin(ang / 2) / math.sqrt(3)
        q = (-s, s, -s)
        cross = lambda a, b: (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
        c = cross(q, v)
        d = cross(q, tuple(w * v[k] + c[k] for k in range(3)))
        return [v[k] + 2 * d[k] for k in range(3)]
    first = [spin(tuple(R2 * (i == k) for k in range(3)), min(1, 2 * t) * math.pi / 3) for i in range(3)]
    if t <= .5:
        return first
    q, out = 2 * t - 1, []
    for a, b in zip(first, END):
        w = math.acos(sum(x * y for x, y in zip(a, b)) / 2)
        out.append([(math.sin((1 - q) * w) * x + math.sin(q * w) * y) / math.sin(w) for x, y in zip(a, b)])
    return out


def joints(links, reach=1):
    out = {}
    rows = [[2 * (i == k) + links[i][k] for k in range(3)] for i in range(3)]
    r = range(-reach, reach + 1)
    for n in ((i, j, k) for i in r for j in r for k in r):
        for ax in range(3):
            for sg in (1, -1):
                p = [sum(n[i] * rows[i][k] for i in range(3)) for k in range(3)]
                p[ax] += sg
                out[n, ax, sg] = p
    return out


OPEN = joints(direct(0))
HOME = [p for p in OPEN if p[0] == (0, 0, 0)]
CABLES = [(p, q) for p in HOME for q in OPEN if p[1] != q[1] and sum(map(abs, q[0])) == 2 and abs(math.dist(OPEN[p], OPEN[q]) - SPAN) < 1e-9 and {p[1], q[1]} == {k for k in range(3) if q[0][k]}]
BARS = [(p, q) for p in HOME for q in OPEN if p != q and abs(math.dist(OPEN[p], OPEN[q]) - R2) < 1e-9]


def cable_ratios(links):
    J = joints(links)
    return sorted(math.dist(J[p], J[q]) / SPAN for p, q in CABLES)


class Paths(unittest.TestCase):
    def test_scripts_pass(self):
        runs = [[sys.executable, *f, str(HERE / s), "--check"] for s in ("direct_path.py", "turn_first.py") for f in (["-I", "-B"], ["-I", "-O", "-B"])]
        jobs = [subprocess.Popen(r, stdout=subprocess.DEVNULL) for r in runs]
        self.assertEqual([j.wait() for j in jobs], [0] * 4)

    def test_direct_path_stretches_two_of_twelve(self):
        peak = (1 + math.sqrt(3)) / (1 + R2)
        r = cable_ratios(direct(math.atan(1 / R2) / (math.pi / 2)))
        self.assertEqual(len(r), 24)                       # twelve cables, each seen from both ends
        self.assertEqual(sum(x > 1 + 1e-9 for x in r), 4)
        self.assertAlmostEqual(r[-1], peak, places=12)
        self.assertLessEqual(max(max(cable_ratios(direct(k / 200))) for k in range(201)), peak + 1e-12)

    def test_turn_first_stretches_none(self):
        self.assertTrue(all(max(cable_ratios(turn_first(k / 200))) <= 1 + 1e-12 for k in range(201)))
        self.assertLess(max(cable_ratios(turn_first(.5))), .97)

    def test_same_ends_rigid_bars_and_no_overlap(self):
        for t in (0, 1):
            for a, b in zip(direct(t), turn_first(t)):
                for x, y in zip(a, b):
                    self.assertAlmostEqual(x, y, places=12)
        for k in range(0, 201, 4):
            J = joints(turn_first(k / 200))
            self.assertTrue(all(abs(math.dist(J[p], J[q]) - R2) < 1e-12 for p, q in BARS))
            self.assertGreater(min(math.dist(J[p], J[q]) for p in HOME for q in J if p != q), R2 - 1e-9)


if __name__ == "__main__":
    unittest.main()
