#!/usr/bin/env python3
"""Which joints leave the open mast loose once its cables are tight?

Bodies: rigid octahedra, and links of length sqrt2 along x, y, z. Each end of a link is either a ball joint or a
pin. The pin axis is square to the plane in which that link swings on the direct fold. We count the motions left
to first order when every cable keeps its length, and check that all cables can pull at once.
Also done for a mast cut along [0,1,1], the 45 degree cut of research/turned-mast.
Needs numpy.  Run:  python3 hinges.py --check   (or --write)
"""
from itertools import product
from pathlib import Path
import json
import sys

import numpy as np

CERT = Path(__file__).resolve().parent / "hinges.json"
E, R2 = np.eye(3), np.sqrt(2)
SPAN = 2 + R2
PACKED = np.array([[0, -1, -1], [1, 0, -1], [1, -1, 0]]) / R2
PINS = [np.cross(E[a], PACKED[a]) for a in range(3)]


def require(ok, message):
    if not ok:
        raise SystemExit("FAIL  " + message)


def block(*shape):
    return list(product(*map(range, shape)))


def cut45(across, up, layers):
    """Mast along [0,1,1]: columns 1 apart along x and 1/sqrt2 apart along [0,1,-1], layers 1/sqrt2 apart."""
    reach = range(-layers - up, layers + up + 1)
    return [(i, j, k) for i in range(across) for j in reach for k in reach if 0 <= j + k < layers and 0 <= j - k + up // 2 < up]


def mast(cells, joint, cables=True, pins=PINS):
    at = {c: i for i, c in enumerate(cells)}
    step = lambda c, *axes: tuple(c[k] + axes.count(k) for k in range(3))
    links = [(c, step(c, a), a) for c in cells for a in range(3) if step(c, a) in at]
    size = 6 * (len(cells) + len(links))

    def spin(body):
        M = np.zeros((3, size))
        M[:, 6 * body + 3:6 * body + 6] = E
        return M

    def move(body, r):                                    # velocity of a point: v + w x r
        M = np.zeros((3, size))
        M[:, 6 * body:6 * body + 3] = E
        M[:, 6 * body + 3:6 * body + 6] = [[0, r[2], -r[1]], [-r[2], 0, r[0]], [r[1], -r[0], 0]]
        return M

    fixed, pull = [], []
    for k, (c, d, a) in enumerate(links):
        bar = len(cells) + k
        fixed += [move(at[c], E[a]) - move(bar, -E[a] * R2 / 2), move(at[d], -E[a]) - move(bar, E[a] * R2 / 2)]
        if joint == "pin":
            across = np.linalg.svd(pins[a][None])[2][1:]
            fixed += [across @ (spin(at[c]) - spin(bar)), across @ (spin(at[d]) - spin(bar))]
        else:
            fixed.append(E[a][None] @ spin(bar))          # a link's idle spin about itself is not a loose motion
    if cables:
        corners = {tuple(int(v) for v in np.subtract(c, d)) for c in cells for d in product((0, 1), repeat=3)}
        for c in sorted(corners):                         # a cable needs only the two cells it joins
            for a, b in ((0, 1), (0, 2), (1, 2)):
                ca, cb, cab = step(c, a), step(c, b), step(c, a, b)
                for p, s, q, t in ((c, E[a], cab, -E[b]), (c, E[b], cab, -E[a]), (ca, -E[a], cb, -E[b]), (ca, E[b], cb, E[a])):
                    if p in at and q in at:
                        line = SPAN * (np.array(q) - p) + t - s
                        require(abs(np.linalg.norm(line) - SPAN) < 1e-9, "cable length")
                        pull.append(line @ (move(at[q], t) - move(at[p], s)) / SPAN)
    F = np.vstack(fixed)
    M = np.vstack([F, *pull]) if pull else F
    values = np.linalg.svd(M, compute_uv=False)
    clear = values[values > 1e-9]
    require(clear.min() > 1e-4, "rank is clear cut")
    out = {"loose_motions": int(size - len(clear) - 6), "cables": len(pull)}
    if pull:                                              # a pull in every cable, carried by joints and bars
        C = np.vstack(pull)
        U, v, _ = np.linalg.svd(F.T, full_matrices=False)
        U = U[:, v > 1e-9]
        rest = C.T - U @ (U.T @ C.T)                      # what the joints and bars cannot carry
        _, v, W = np.linalg.svd(rest)
        W = W[: int((v > 1e-9).sum())]
        t = np.ones(len(C)) - W.T @ (W @ np.ones(len(C)))  # the balanced pull nearest to equal pull
        require(np.linalg.norm(rest @ t) < 1e-8, "pull balances")
        out["least_over_most_pull"] = round(float(t.min() / t.max()), 4)
    return out


def main(argv):
    table = {}
    sizes = {"x".join(map(str, n)): block(*n) for n in ((2, 2, 2), (2, 2, 3), (2, 2, 5), (2, 2, 8), (3, 3, 3))}
    sizes.update({f"cut45 {a}x{b}, {n} layers": cut45(a, b, n) for a, b in ((2, 3), (3, 4)) for n in (4, 8)})
    for name, cells in sizes.items():
        ball, pin, bare = mast(cells, "ball"), mast(cells, "pin"), mast(cells, "pin", cables=False)
        require(ball["loose_motions"] > 0 and pin["loose_motions"] == 0 and pin["least_over_most_pull"] > 0, name)
        table[name] = {"cells": len(cells), "cables": pin["cables"], "ball_joints_and_cables": ball["loose_motions"],
                       "pins_and_cables": pin["loose_motions"], "pins_without_cables": bare["loose_motions"],
                       "least_over_most_pull_with_pins": pin["least_over_most_pull"]}
    controls = {
        "pins_alone_are_enough": mast(block(2, 2, 3), "pin", cables=False)["loose_motions"] > 0,
        "a_single_column_is_held_too": mast(block(1, 1, 4), "pin")["loose_motions"] > 0,
    }
    require(all(controls.values()), "a false statement was accepted")
    text = json.dumps({"schema": "cf-world.hinges.v1", "evidence": "first-order calculation; no stiffness, no test", "loose_motions": table,
                       "must_fail_controls_rejected": controls}, indent=2, sort_keys=True) + "\n"
    if argv[1:] == ["--write"]:
        CERT.write_text(text, encoding="utf-8")
    else:
        require(CERT.read_text(encoding="utf-8") == text, "hinges.json does not match this run")
    r = table["2x2x5"]
    print(f"PASS  {len(table)} masts, none loose on pins. 2x2x5 mast with tight cables: {r['ball_joints_and_cables']} loose motions on ball joints, {r['pins_and_cables']} on pins.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
