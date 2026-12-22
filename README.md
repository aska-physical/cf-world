# cf-world

One page showing the carbon fiber work at ASKA Physical. Nine calculations run live in the browser: the fold, the dowel anchor, the warping laminate, the tolerance box, the impedance arcs, the hollow curve, the square corner, the damaged girder and the cracked flange. The rest are printed results, including the designs that fail.

**Nothing here has been built or load tested. Research calculations, not for construction.**

## See it

Open `index.html` in a browser. There is no build step and no library to install. To serve it:

```bash
python3 -m http.server 8000
```

It also works on GitHub Pages: in the repository settings, set Pages to deploy from the `main` branch, root folder.

## New studies in this repository

| Study | Result |
|---|---|
| [Turned mast](research/turned-mast) | Cut along [0, 1, 1], at 45°, the 5 m boom stows in 2.54 m instead of 3.59 m and keeps 88% of its bending stiffness at the same width and mass. It needs about 4.2 times the cable pretension. The cut that stows shortest keeps only 39%. |
| [Turn first, then fold](research/turn-first) | Our first fold stretches two of the mast's twelve bracing cables by 13.2%. Turning every octahedron by 60° first reaches the same packed state with no cable ever longer than when open. Pin hinges block that turn, so the choice of joint decides which mast you get. They hold the 45° mast too. |
| [Sleeved anchor](research/sleeved-anchor) | Sleeves graded 0, 1, 3, 6, 10… make every row of dowels carry equal load whatever the dowel stiffness. Scatter between dowels still sets the number needed: 20, not 16, with 0.2 mm/kN of extra give at each. A beam that cracks through the anchor would need more. |
| [Cured shape](research/cured-shape) | The formula behind the page's warping laminate, checked in exact fractions. It reproduces Hyer's 1981 critical sizes under his assumption, and shows how much that assumption matters. |

## Where the numbers come from

- [`data/claims.json`](data/claims.json) lists each claim in the source repositories, its status, its commit and its limits.
- [`data/check_ledger.py`](data/check_ledger.py) replays the hand calculations made for the ledger.
- [`data/page.json`](data/page.json) links each fixed figure on the page to a claim or certificate.
- [`data/strengthening.json`](data/strengthening.json) holds the results behind the curves, corners and bridges sections. [`data/snapshot.py`](data/snapshot.py) copies them from the studies in `cfrp-strengthening`.
- [`js/models.js`](js/models.js) computes everything that moves with a slider.

Where an open pull request corrects a number on a repository's main branch, the page uses the correction.

## Check it

```bash
node --test tests/test_models.js
python3 -I -B data/check_ledger.py
python3 tests/check_page.py      # every figure on the page has a recorded source
for f in research/*/test_*.py research/cured-shape/cured_shape.py research/turn-first/hinges.py; do python3 -I -B "$f"; done
```

`hinges.py` and the turned mast study need `numpy`.

## Files

`index.html` holds the text, `css/site.css` the look, `js/page.js` the controls, and `js/gl.js` a small WebGL renderer. The typeface is Archivo, under the [SIL Open Font License](fonts/OFL.txt).
