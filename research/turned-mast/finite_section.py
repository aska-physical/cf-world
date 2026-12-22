#!/usr/bin/env python3
"""Second model of the turned mast (NumPy). Checks turned_mast.py from another side.

turned_mast.py finds bars by index and solves one repeating bay. This file finds
bars by distance, assembles the whole 5 m boom with a clamped root and a rigid
tip plate, and loads the plate sideways in any direction. It also counts leftover
mechanisms, asks which loads drive them, asks whether pretension drives them, and
follows the comparison to wider sections.

  python3 -I -B finite_section.py               all checks, under a minute
  python3 -I -B finite_section.py --pretension  best pretension pattern per section (needs SciPy, seconds)
  python3 -I -B finite_section.py --search      repeat the section search (needs SciPy, about 10 minutes)
"""

from __future__ import annotations

import importlib.util
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np

_spec = importlib.util.spec_from_file_location("turned_mast", Path(__file__).resolve().parent / "turned_mast.py")
if _spec is None or _spec.loader is None:
    raise RuntimeError("turned_mast.py not found")
tm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tm)
require = tm.require

SQ2 = math.sqrt(2.0)
S = 1.0 - 1.0 / SQ2
UNIT = np.vstack([np.eye(3), -np.eye(3)])


class Bay:
    """One repeating bay: bars found from node separations alone, inside the bay and to the next."""

    def __init__(self, axis: str, columns: list[tuple[int, int]]) -> None:
        n, t1, t2 = (np.array(v, float) for v in tm.AXES[axis])
        self.period = float(np.linalg.norm(n))
        self.frame = np.array([v / np.linalg.norm(v) for v in (t1, t2, n)])
        cells = np.array(tm.cells_of(axis, columns), float)
        self.columns = len(cells)
        nodes = (cells[:, None] + S * UNIT[None]).reshape(-1, 3)
        owner, out = np.repeat(cells, 6, axis=0), np.tile(UNIT, (len(cells), 1))
        centre = self.frame @ cells.mean(0) * np.array([1.0, 1.0, 0.0])
        self.points = nodes @ self.frame.T - centre
        self.width = float(np.ptp(self.points, axis=0)[:2].max())
        bars = []
        for image in (0, 1):
            d = nodes[None] + image * n - nodes[:, None]
            step = np.rint(owner[None] + image * n - owner[:, None])
            dist, reach = np.linalg.norm(d, axis=2), np.abs(step).sum(2)
            near = np.abs(dist - (SQ2 - 1.0)) < 1e-9
            along = np.abs(np.einsum("ijk,ik->ij", d, out)) + np.abs(np.einsum("ijk,jk->ij", d, out))
            kinds = {
                "edge": near & (reach == 0),
                "link": near & (reach == 1) & (np.abs(along - 2 * dist) < 1e-9),
                "cable": (np.abs(dist - 1.0) < 1e-9) & (reach == 2) & (np.abs(step).max(2) == 1) & (np.linalg.norm(d * SQ2 - step, axis=2) < 1e-9),
            }
            for kind, mask in kinds.items():
                for i, j in zip(*np.where(np.triu(mask) if image == 0 else mask)):
                    bars.append((int(i), int(j), image, kind, self.frame @ d[i, j]))
        # Columns can overlap axially, so a bar may also skip to the bay after next.
        far = nodes[None] + 2 * n - nodes[:, None]
        require(float(np.linalg.norm(far, axis=2).min()) > 1.0 + 1e-6, "a bar would skip a bay")
        self.bars = bars
        self.mass = sum(tm.AREA[k] * float(np.linalg.norm(d)) for *_, k, d in bars) / tm.GEOM / self.period
        b = 3 * len(nodes)
        self.size = b
        self.inner, self.low, self.high, self.off = (np.zeros((b, b)) for _ in range(4))
        for i, j, image, kind, d in bars:
            length = float(np.linalg.norm(d))
            block = tm.AREA[kind] / (length**3 * tm.GEOM) * np.outer(d, d)
            p, q = slice(3 * i, 3 * i + 3), slice(3 * j, 3 * j + 3)
            if image == 0:
                self.inner[p, p] += block
                self.inner[q, q] += block
                self.inner[p, q] -= block
                self.inner[q, p] -= block
            else:
                self.low[p, p] += block
                self.high[q, q] += block
                self.off[p, q] -= block
        rigid = np.zeros((b, 6))
        for k, (x, y, z) in enumerate(self.points):
            rigid[3 * k : 3 * k + 3, :3] = np.eye(3)
            rigid[3 * k : 3 * k + 3, 3:] = [[0, z, -y], [-z, 0, x], [y, -x, 0]]
        self.rigid = rigid

    # ---- one-bay (periodic) response, for wide sections ----
    def periodic(self) -> dict[str, float]:
        """Weak-axis EI, from a rank-revealing solve in the bay's own bar list."""
        x, y = self.points[:, 0], self.points[:, 1]
        z = self.points[:, 2]
        zero = np.zeros_like(z)
        fields = np.stack([np.stack([zero, zero, z], 1), np.stack([z * z / 2, zero, -x * z], 1),
                           np.stack([zero, z * z / 2, -y * z], 1), np.stack([-y * z, x * z, zero], 1)], 2)
        g_rows, e_rows, ks = [], [], []
        for i, j, image, kind, d in self.bars:
            length = float(np.linalg.norm(d))
            u = d / length
            xj, yj, zj = self.points[j] + np.array([0.0, 0.0, image * self.period])
            fj = np.array([[0, zj * zj / 2, 0, -yj * zj], [0, 0, zj * zj / 2, xj * zj], [zj, -xj * zj, -yj * zj, 0]])
            g = np.zeros(self.size)
            g[3 * j : 3 * j + 3] += u
            g[3 * i : 3 * i + 3] -= u
            g_rows.append(g)
            e_rows.append(u @ (fj - fields[i]))
            ks.append(tm.AREA[kind] / (length * tm.GEOM))
        g, e, k = np.array(g_rows), np.array(e_rows), np.array(ks)[:, None]
        stiff = g.T @ (k * g)
        load = -g.T @ (k * e)
        lift = np.linalg.inv(stiff + 1e-10 * np.eye(self.size))
        sol = np.zeros_like(load)
        for _ in range(4):
            sol += lift @ (load - stiff @ sol)
        require(float(np.abs(stiff @ sol - load).max()) < 1e-6, "section load drives a mechanism")
        section = (e.T @ (k * e) - load.T @ sol) / self.period
        comp = np.linalg.inv(section)
        require(comp[3, 3] > 0.0, "section has no finite twisting stiffness")
        ei = np.linalg.eigvalsh(np.linalg.inv(comp[1:3, 1:3]))
        return {"EI_weak": float(ei[0]), "GJ": float(1.0 / comp[3, 3]), "shape_factor": float(ei[0]) / (self.mass * self.width**2)}

    # ---- whole boom ----
    def boom(self, bays: int) -> "Boom":
        return Boom(self, bays)

    def mechanisms(self, bays: int) -> tuple[int, float, float]:
        """Zero-stiffness motions of a clamped mast with a free-floating rigid tip plate.

        Also the largest share of a push on one node of the middle bay that goes
        into those motions, and the same for an even push on the whole bay.
        """
        b, n = self.size, bays - 1
        full = self.inner + self.low + self.high
        k = np.zeros((n * b + 6, n * b + 6))
        for r in range(n):
            k[r * b : r * b + b, r * b : r * b + b] = full
            if r + 1 < n:
                k[r * b : r * b + b, (r + 1) * b : (r + 2) * b] = self.off
                k[(r + 1) * b : (r + 2) * b, r * b : r * b + b] = self.off.T
        tip = self.off @ self.rigid
        k[(n - 1) * b : n * b, n * b :] = tip
        k[n * b :, (n - 1) * b : n * b] = tip.T
        k[n * b :, n * b :] = self.rigid.T @ (self.inner + self.high) @ self.rigid
        # eps (K + eps)^-1 tends to the projector onto the zero-stiffness motions.
        eps = 1e-9
        proj = eps * np.linalg.inv(k + eps * np.eye(len(k)))
        count = float(np.trace(proj))
        require(abs(count - round(count)) < 0.05, f"mechanism count is not clear-cut: {count}")
        mid = proj[(n // 2) * b : (n // 2 + 1) * b, (n // 2) * b : (n // 2 + 1) * b]
        one = max(float(np.linalg.eigvalsh(mid[r : r + 3, r : r + 3])[-1]) for r in range(0, b, 3)) ** 0.5
        push = np.tile(np.eye(3), (b // 3, 1)) / math.sqrt(b / 3)
        even = math.sqrt(max(0.0, float(np.linalg.eigvalsh(push.T @ mid @ push)[-1])))
        return round(count), one, even


class Boom:
    """Block elimination along the boom. Bay 0 is held; the last bay is one rigid plate."""

    def __init__(self, bay: Bay, bays: int) -> None:
        self.bay, self.n, self.length = bay, bays - 1, bays * bay.period
        self.full = bay.inner + bay.low + bay.high
        self.tip_off = bay.off @ bay.rigid
        self.tip = bay.rigid.T @ (bay.inner + bay.high) @ bay.rigid
        # A minute spring makes each block invertible; refinement removes its effect.
        # Load on a mechanism is never balanced, so it stays in the residual.
        soft = self.full + 1e-10 * np.eye(bay.size)
        self.inv = [np.linalg.inv(soft)]
        for _ in range(1, self.n):
            m = soft - bay.off.T @ self.inv[-1] @ bay.off
            self.inv.append(np.linalg.inv(0.5 * (m + m.T)))
        self.tip_red = self.tip - self.tip_off.T @ self.inv[-1] @ self.tip_off

    def _once(self, f: np.ndarray, ft: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        off, y = self.bay.off, [f[0]]
        for k in range(1, self.n):
            y.append(f[k] - off.T @ (self.inv[k - 1] @ y[-1]))
        xt = np.linalg.solve(self.tip_red, ft - self.tip_off.T @ (self.inv[-1] @ y[-1]))
        x = [np.zeros(0)] * self.n
        x[-1] = self.inv[-1] @ (y[-1] - self.tip_off @ xt)
        for k in range(self.n - 2, -1, -1):
            x[k] = self.inv[k] @ (y[k] - off @ x[k + 1])
        return np.array(x), xt

    def solve(self, f: np.ndarray, ft: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
        """Displacements, plate motion, and the share of the load no bar can balance."""
        off, x, xt = self.bay.off, np.zeros_like(f), np.zeros_like(ft)
        rf, rt = f, ft
        for _ in range(5):
            dx, dt = self._once(rf, rt)
            x, xt = x + dx, xt + dt
            held = x @ self.full
            held[1:] += x[:-1] @ off
            held[:-1] += x[1:] @ off.T
            held[-1] += self.tip_off @ xt
            rf, rt = f - held, ft - self.tip @ xt - self.tip_off.T @ x[-1]
        size = math.sqrt(float((f**2).sum() + (ft**2).sum()))
        return x, xt, math.sqrt(float((rf**2).sum() + (rt**2).sum())) / size

    def plate(self, which: int) -> tuple[np.ndarray, np.ndarray, float]:
        return self.solve(np.zeros((self.n, self.bay.size)), np.eye(6)[which])

    def side_load(self) -> tuple[list[float], list[float], np.ndarray, np.ndarray]:
        """Unit sideways push on the plate along t1 and along t2.

        Returns the plate deflection along each, the unbalanced shares, the worst
        deflection over all directions, and for every bar and bay the largest force
        that a unit push in any direction, forward or back, puts in it.
        """
        b, flex, shed, parts, move = self.bay, [], [], [], np.zeros((2, 2))
        for axis in (0, 1):
            x, xt, lost = self.plate(axis)
            u = np.vstack([np.zeros((1, b.size)), x, (b.rigid @ xt)[None]])
            force = np.zeros((len(b.bars), len(u)))
            for q, (i, j, image, kind, d) in enumerate(b.bars):
                stretch = (u[image:, 3 * j : 3 * j + 3] - u[: len(u) - image, 3 * i : 3 * i + 3]) @ d
                force[q, : len(stretch)] = stretch * tm.AREA[kind] / (float(d @ d) * tm.GEOM)
            flex.append(float(xt[axis]))
            shed.append(lost)
            parts.append(force)
            move[axis] = xt[:2]
        # A push at angle p gives F1 cos p + F2 sin p in a bar, so its largest value is the hypotenuse.
        return flex, shed, np.linalg.eigvalsh(0.5 * (move + move.T))[-1:], np.hypot(*parts)


def equilibrium(bay: Bay) -> tuple[np.ndarray, np.ndarray]:
    """One column per bar: node forces, then net axial force, two moments and torque. Also a cable mask."""
    a = np.zeros((bay.size + 4, len(bay.bars)))
    for c, (i, j, image, kind, d) in enumerate(bay.bars):
        u = d / np.linalg.norm(d)
        a[3 * j : 3 * j + 3, c] += u
        a[3 * i : 3 * i + 3, c] -= u
        x, y, _ = 0.5 * (bay.points[i] + bay.points[j])
        a[bay.size :, c] = d[2] * np.array([u[2], x * u[2], y * u[2], x * u[1] - y * u[0]])
    return a, np.array([b[3] == "cable" for b in bay.bars])


def uniform_pattern(bay: Bay) -> np.ndarray:
    """Bar forces when every cable is shortened by the same strain and the mast is free to deform."""
    a, cable = equilibrium(bay)
    length = np.array([float(np.linalg.norm(d)) for *_, d in bay.bars])
    k = np.array([tm.AREA[kind] for _, _, _, kind, _ in bay.bars]) / length
    # Minimise sum (t - k L e)^2 / k over self-stresses t: t = k (L e - A' y).
    want = cable * length
    y = np.linalg.lstsq((a * k) @ a.T, a @ (k * want), rcond=1e-10)[0]
    return k * (want - a.T @ y)


def pretension_on_mechanisms(bay: Bay, force: np.ndarray, bays: int) -> np.ndarray:
    """Stiffness that a pretension pattern gives the leftover mechanisms.

    Both end bays are held still. On a mechanism no bar changes length to first
    order, so its only stiffness is sum (force / length) * (relative end motion)^2.
    Scaled so that the least-loaded cable carries 1. A negative value means the
    pretension pushes the mast along that mechanism instead of holding it.
    """
    a, cable = equilibrium(bay)
    require(float(np.abs(a @ force).max()) < 1e-7 * float(np.abs(force).max()), "pattern is not a self-stress")
    force = force / force[cable].min()
    b, n = bay.size, bays - 2
    k = np.zeros((n * b, n * b))
    for r in range(n):
        k[r * b : (r + 1) * b, r * b : (r + 1) * b] = bay.inner + bay.low + bay.high
        if r + 1 < n:
            k[r * b : (r + 1) * b, (r + 1) * b : (r + 2) * b] = bay.off
            k[(r + 1) * b : (r + 2) * b, r * b : (r + 1) * b] = bay.off.T
    w, v = np.linalg.eigh(k)
    z = v[:, w < 1e-9 * w[-1]]
    full = np.zeros((bays, b, z.shape[1]))
    full[1:-1] = z.reshape(n, b, -1)
    curve = np.zeros((z.shape[1], z.shape[1]))
    for (i, j, image, _, d), t in zip(bay.bars, force):
        rel = full[image:, 3 * j : 3 * j + 3] - full[: bays - image, 3 * i : 3 * i + 3]
        curve += t / float(np.linalg.norm(d)) * np.einsum("rcm,rcn->mn", rel, rel)
    return np.linalg.eigvalsh(curve)


def smallest_circle(points: np.ndarray) -> float:
    """Diameter of the smallest circle round a set of points in a plane."""
    pts = np.unique(np.round(points, 12), axis=0)

    def through(sub: list[np.ndarray]) -> tuple[np.ndarray, float]:
        if len(sub) == 1:
            return sub[0], 0.0
        # equidistant point in the span of the points
        m = np.array([p - sub[0] for p in sub[1:]])
        c = sub[0] + np.linalg.lstsq(2.0 * m, (m**2).sum(1), rcond=None)[0]
        return c, float(np.linalg.norm(c - sub[0]))

    support = [pts[0]]
    centre, radius = through(support)
    for _ in range(1000):
        far = pts[int(np.argmax(np.linalg.norm(pts - centre, axis=1)))]
        if np.linalg.norm(far - centre) <= radius + 1e-9:
            return 2.0 * radius
        # best circle through the new point and at most two of the old ones
        options = []
        for sub in [[far]] + [[far, p] for p in support] + [[far, p, q] for i, p in enumerate(support) for q in support[:i]]:
            c, r = through(sub)
            if all(np.linalg.norm(p - c) <= r + 1e-9 for p in [*support, far]):
                options.append((r, sub, c))
        radius, support, centre = min(options, key=lambda o: o[0])
    raise tm.CheckFailure("smallest circle did not settle")


def envelope(axis: str, columns: list[tuple[int, int]], bays: int) -> dict[str, float]:
    """Node-to-node length and bore of the whole mast, open and closed, in cells.

    The octahedra do not shrink in the fold, so this is larger than scaling the section.
    """
    n = np.array(tm.AXES[axis][0], float)
    cells = np.array(tm.cells_of(axis, columns), float)
    cells = (cells[None] + np.arange(bays)[:, None, None] * n).reshape(-1, 3)
    out, unit = {}, 2.0 + SQ2
    for state, rows in (("open", unit * np.eye(3)), ("closed", np.array(tm.L1, float))):
        points = ((cells @ rows)[:, None] + UNIT[None]).reshape(-1, 3) / unit
        along = n @ rows / np.linalg.norm(n @ rows)
        flat = np.linalg.svd(along[None])[2][1:]
        out[f"length_{state}"], out[f"bore_{state}"] = float(np.ptp(points @ along)), smallest_circle(points @ flat.T)
    return out


def tensionable_by_projection(axis: str, columns: list[tuple[int, int]]) -> float:
    """Find a self-stress with every cable taut. Returns min cable tension / peak bar force."""
    a, c = equilibrium(Bay(axis, columns))
    clean = np.eye(len(c)) - np.linalg.pinv(a, rcond=1e-10) @ a
    t = clean @ c.astype(float)
    for _ in range(3000):
        t = clean @ np.where(c, np.maximum(t, 0.2), t)
        if t[c].min() > 0.1:
            break
    require(float(np.abs(a @ t).max()) < 1e-9, "projected self-stress is not in equilibrium")
    return float(t[c].min() / np.abs(t).max())


def wide_sections() -> list[dict[str, Any]]:
    """Square sections of about equal width, from narrow to wide."""
    out = []
    for n in (3, 4, 6, 8):
        width = n - 1 + 2 * S
        row: dict[str, Any] = {"cells_across_100": n}
        for axis in ("[1,0,0]", "[0,1,1]", "[-1,2,2]"):
            if axis == "[1,0,0]":
                cols = [(i, j) for i in range(n) for j in range(n)]
            elif axis == "[0,1,1]":
                k = int(round((width - SQ2 * S) * SQ2)) + 1
                cols = [(i, j) for i in range(n) for j in range(k)]
            else:
                k = int(round(3 * (width - 2 * S * 2 / 3))) + 1
                cols = [(i, j) for i in range(k) for j in range(k) if (i - j) % 3 == 0]
            bay = Bay(axis, cols)
            row[axis] = {"width": round(bay.width, 3), "columns": len(cols), "shape_factor": round(bay.periodic()["shape_factor"], 6)}
        row["011_over_100"] = round(row["[0,1,1]"]["shape_factor"] / row["[1,0,0]"]["shape_factor"], 3)
        row["122_over_100"] = round(row["[-1,2,2]"]["shape_factor"] / row["[1,0,0]"]["shape_factor"], 3)
        out.append(row)
    return out


def main() -> int:
    if "--search" in sys.argv[1:]:
        return search()
    if "--pretension" in sys.argv[1:]:
        return pretension()
    report: dict[str, Any] = {"boom_5m": {}, "wide_sections": wide_sections()}
    base = Bay(*tm.SECTIONS[tm.BASE])
    width_m = base.width * tm.CELL
    mass = base.mass * tm.RHO_BAR * tm.CELL**2  # per metre, over strut density
    for name, (axis, cols) in tm.SECTIONS.items():
        ref = tm.evaluate_section(axis, cols)
        bay = Bay(axis, cols)
        per = bay.periodic()
        for key in ("EI_weak", "GJ"):
            require(abs(per[key] / ref[key] - 1.0) < 1e-5, f"{name}: {key} {per[key]} against {ref[key]}")
        require(abs(bay.mass / ref["mass_per_length"] - 1.0) < 1e-9 and abs(bay.width - ref["width"]) < 1e-9, f"{name}: mass or width")
        cell = width_m / bay.width
        rho = mass / (bay.mass * cell**2)
        bays = round(tm.SPAN / (cell * bay.period))
        boom = bay.boom(bays)
        to_mm = 50.0 / (rho * tm.E1_PA * cell) * 1e3
        flex, shed, worst, force = boom.side_load()
        kinds = np.array([kind for _, _, _, kind, _ in bay.bars])
        cable = float(force[kinds == "cable"].max())
        *_, lost = boom.plate(5)
        require(max(*shed, lost) < 1e-4, f"{name}: a plate load drives a mechanism ({shed}, {lost})")
        # Euler-Bernoulli with the one-bay EI, for comparison (section need not bend along its weak axis)
        beam = boom.length**3 / 3.0 / np.array([ref["EI_1"], ref["EI_2"]])
        ratio = np.array(flex) / beam
        require(bool((ratio > 0.70).all() and (ratio < 1.05).all()), f"{name}: boom against beam {ratio}")
        few = 3 if bay.period > 2.5 else 5
        (m1, *_), (m2, one, even) = bay.mechanisms(few), bay.mechanisms(few + 2)
        scale = tm.SPAN / boom.length / cell
        # Cables pretensioned to three times their peak compression, all shortened alike,
        # then the 50 N load on top. Largest strut compression over all load directions.
        area = 1e6 * rho * cell**2 / tm.GEOM * np.array([tm.AREA[k] for k in kinds])
        pattern = uniform_pattern(bay)
        uniform: dict[str, Any] | None = None
        few_held = 4 if bay.period > 2.5 else 5
        if pattern[kinds == "cable"].min() > 0.01 * pattern.max():
            pre = -150.0 * cable * pattern / pattern[kinds == "cable"].min()
            total = ((pre[:, None] + 50.0 * force) / area[:, None])[kinds != "cable"].max()
            curve = pretension_on_mechanisms(bay, pattern, few_held)
            require(curve[0] < -0.1, f"{name}: uniform pretension no longer drives a mechanism")
            uniform = {"strut_stress_MPa_at_3x_with_load": round(float(total), 1), "mechanisms": len(curve), "driven_by_pretension": int((curve < -1e-6).sum())}
        size = envelope(axis, cols, bays)
        report["boom_5m"][name] = {
            "bays": bays, "modelled_length_m": round(boom.length * cell, 3),
            "tip_deflection_mm_at_50N_scaled_to_5m": [round(f * to_mm * scale**3, 2) for f in flex],
            "tip_deflection_mm_worst_direction": round(float(worst[0]) * to_mm * scale**3, 2),
            "boom_over_beam_deflection": [round(float(r), 3) for r in ratio],
            "peak_cable_compression_N_at_50N_any_direction": round(50.0 * cable, 1),
            "peak_strut_stress_MPa_at_50N_no_pretension": round(float((50.0 * force / area[:, None])[kinds != "cable"].max()), 1),
            "uniform_pretension": uniform,
            "bore_mm_open_and_stowed": [round(1e3 * cell * size[f"bore_{k}"]) for k in ("open", "closed")],
            "stowed_length_m_node_to_node_scaled_to_5m": round(tm.SPAN * size["length_closed"] / size["length_open"], 3),
            "largest_plate_load_share_on_mechanisms": f"{max(shed):.0e}",
            "worst_single_node_load_share_on_mechanisms": round(one, 3),
            # one decimal: slow bending leaks up to 0.02 into the eps projector
            "even_bay_load_share_on_mechanisms": round(even, 1),
            "mechanisms_per_metre": round((m2 - m1) / (2 * bay.period * cell), 1),
            "mechanisms_per_cell": round((m2 - m1) / (2 * bay.columns), 3),
        }
    report["122-12_non_uniform_pretension_min_cable_over_peak"] = round(tensionable_by_projection(*tm.SECTIONS["122-12"]), 4)
    require(report["122-12_non_uniform_pretension_min_cable_over_peak"] > 0.01, "122-12 pretension pattern")
    print(json.dumps(report, indent=1))
    return 0


def pretension() -> int:
    """Least strut compression stress that lets every cable carry at least unit tension.

    turned_mast.py shortens all cables alike. Shortening them by different
    amounts loads the struts less. This linear programme finds the least.
    """
    from scipy.optimize import linprog

    boom = {k: tm.evaluate_section(*tm.SECTIONS[k]) for k in tm.SECTIONS}
    table = tm.boom_table(boom)
    for name, (axis, cols) in tm.SECTIONS.items():
        bay = Bay(axis, cols)
        a, cable = equilibrium(bay)
        area = np.array([tm.AREA[b[3]] for b in bay.bars])
        lim = np.hstack([-np.diag(1.0 / area)[~cable], -np.ones((int((~cable).sum()), 1))])
        sol = linprog(np.eye(len(area) + 1)[-1], A_ub=lim, b_ub=np.zeros(len(lim)), A_eq=np.hstack([a, np.zeros((len(a), 1))]), b_eq=np.zeros(len(a)),
                      bounds=[(1, None) if c else (None, None) for c in cable] + [(0, None)], method="highs")
        require(sol.status == 0, f"{name}: no pretension pattern found")
        *_, force = bay.boom(round(tm.SPAN / (table[name]["cell_mm"] / 1e3 * bay.period))).side_load()
        peak = 50.0 * float(force[cable].max())
        area *= table[name]["edge_strut_area_mm2"]
        pattern = sol.x[:-1]
        alone = float((-3.0 * peak * pattern / area)[~cable].max())
        total = float(((-3.0 * peak * pattern[:, None] + 50.0 * force) / area[:, None])[~cable].max())
        curve = pretension_on_mechanisms(bay, pattern, 4 if bay.period > 2.5 else 5)
        require(curve[-1] < 0.0, f"{name}: this pattern no longer drives every mechanism")
        print(f"{name:8} peak cable compression {peak:6.1f} N, strut stress at 3x pretension {alone:6.1f} MPa, with the 50 N load {total:6.1f} MPa; "
              f"this pretension drives {int((curve < 0).sum())} of {len(curve)} leftover mechanisms")
    return 0


def search() -> int:
    """Greedy section search: windows of three shapes at 16 offsets, then add or drop single columns."""
    from scipy.optimize import linprog

    def taut(axis: str, cols: list[tuple[int, int]]) -> bool:
        if tm.one_way_columns(axis, cols):
            return False
        a, cable = equilibrium(Bay(axis, cols))
        a = np.hstack([a, np.zeros((len(a), 1))])
        lim = np.hstack([-np.eye(len(cable))[cable], np.ones((int(cable.sum()), 1))])
        cost = np.zeros(a.shape[1])
        cost[-1] = -1.0
        sol = linprog(cost, A_ub=lim, b_ub=np.zeros(len(lim)), A_eq=a, b_eq=np.zeros(len(a)),
                      bounds=[(-1, 1)] * len(cable) + [(None, 1)], method="highs")
        return bool(sol.status == 0 and -sol.fun > 1e-3)

    report = {}
    for axis, widths in (("[1,0,0]", (1.6, 2.6, 3.6)), ("[0,1,1]", (1.85, 2.6, 3.3)), ("[-1,1,1]", (2.6, 3.0)), ("[-1,2,2]", (2.1, 2.75, 3.1))):
        n, t1, t2 = tm.AXES[axis]
        l1, l2 = math.sqrt(tm.dot(t1, t1)), math.sqrt(tm.dot(t2, t2))
        seen: dict[tuple[Any, ...], tuple[float, float, list[tuple[int, int]]]] = {}
        pool = sorted({(tm.dot(t1, c), tm.dot(t2, c)) for c in np.ndindex(9, 9, 9) for c in [tuple(int(v) - 4 for v in c)]})
        pool = [p for p in pool if math.hypot(p[0] / l1, p[1] / l2) < 3.3]

        def key(cols: list[tuple[int, int]]) -> tuple[Any, ...]:
            # Shift so the smallest column is the origin: same shape, same key.
            a0, b0 = min(cols)
            return tuple(sorted((a - a0, b - b0) for a, b in cols))

        def score(cols: list[tuple[int, int]]) -> tuple[float, float, list[tuple[int, int]]]:
            k = key(cols)
            if k not in seen:
                try:
                    bay = Bay(axis, cols)
                    per = bay.periodic()
                    good = per["EI_weak"] > 1e-6 and per["GJ"] > 1e-6 and per["GJ"] < 1e3
                    seen[k] = (per["shape_factor"] if good else -1.0, bay.width, cols)
                except (tm.CheckFailure, np.linalg.LinAlgError):
                    seen[k] = (-1.0, 9.0, cols)
            return seen[k]

        for limit in widths:
            starts = {}
            for w in np.arange(1.2, limit + 0.6, 0.2):
                for o1 in np.arange(0, 1, 0.25):
                    for o2 in np.arange(0, 1, 0.25):
                        p = [(abs(a / l1 - o1), abs(b / l2 - o2)) for a, b in pool]
                        for shape in ([max(q) < w / 2 for q in p], [math.hypot(*q) < 0.55 * w for q in p], [sum(q) < 0.7 * w for q in p]):
                            cols = [c for c, ok in zip(pool, shape) if ok]
                            if 3 <= len(cols) <= 32:
                                s = score(cols)
                                if s[0] > 0 and s[1] <= limit:
                                    starts[key(cols)] = s
            best = None
            for s in [s for s in sorted(starts.values(), key=lambda v: -v[0]) if taut(axis, s[2])][:6]:
                while True:
                    cols = s[2]
                    moves = [[c for c in cols if c != d] for d in cols] + [cols + [c] for c in pool if c not in cols]
                    better = sorted((v for v in map(score, moves) if v[0] > s[0] * (1 + 1e-6) and v[1] <= limit), key=lambda v: -v[0])
                    step = next((v for v in better if taut(axis, v[2])), None)
                    if step is None:
                        break
                    s = step
                if best is None or s[0] > best[0]:
                    best = s
            require(best is not None, f"no usable section for {axis} up to {limit}")
            report[f"{axis} up to {limit} cells wide"] = {"shape_factor": round(best[0], 6), "columns": len(best[2]), "section": sorted(best[2]), "sections_solved_so_far": len(seen)}
            print(axis, limit, json.dumps(report[f"{axis} up to {limit} cells wide"]), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
