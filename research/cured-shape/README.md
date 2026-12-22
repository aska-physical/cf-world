# Shape of a cured disc

The page lets you stack plies and shows how the disc warps. This is what sits behind it.

**Model.** Classical lamination theory gives the curvature the laminate wants. A disc cannot bend both ways without stretching, and the stretching grows with the fourth power of the radius. The page adds the two energies, assumes one curvature over the whole disc, and searches for stable minima from up to nine starting shapes.

The stretching term is exact for that assumption. With in-plane compliance $a$ and Gaussian curvature $g=\kappa_x\kappa_y-\kappa_{xy}^2/4$, the energy per area is

$$\tfrac12\,S\,g^2,\qquad S=\frac{R^4}{3\left[24(a_{11}+a_{22})+8(2a_{12}+a_{66})\right]}$$

`cured_shape.py` proves this in exact fractions: it builds the stresses, checks that they fit the curvature at every point and leave the rim free, and integrates.

**Result.** A [0₂/90₂] disc of T300/5208 cooled 150 K is a saddle up to a radius of **28.4 mm**. Beyond that it has two stable shapes. Just past the critical size they are still lopsided saddles. By 50 mm each is close to a cylinder.

**Against published work.** Hyer tested and analyzed square [0₂/90₂] plates ([NASA CR-163993](https://ntrs.nasa.gov/citations/19810011656)). He assumed no in-plane shear and found a critical side of 35 mm, and 71 mm for [0₄/90₄]. With his inputs and that assumption, the script gives 34.7 and 69.3 mm.

That does not prove the disc on the page right, because the disc is allowed to shear. Shear makes stretching cheaper and delays the snap:

| Square [0₂/90₂] plate, page inputs | Critical side |
|---|---:|
| No in-plane shear, as Hyer assumed | 37.7 mm |
| Shear free, as on the page | **51.9 mm** |

His plates were 100 and 150 mm, well past both, so they do not show which is closer. A square plate of about 45 mm would: it should snap if there is no shear, and stay a saddle if there is.

```bash
python3 -I -B cured_shape.py
```

**Known work.** Hyer [measured](https://doi.org/10.1177/002199838101500207) and [explained](https://doi.org/10.1177/002199838101500401) these shapes in 1981. [Seffen (2007)](https://doi.org/10.1098/rspa.2006.1750) treats elliptical shells with uniform curvature in the same way. Nothing here is new.

**Limits.** Real discs do not have uniform curvature near the rim, so real critical sizes differ. Slopes are assumed moderate. Moisture, creep, tool contact and ply thickness errors are left out. The page stops at a 60 mm radius for these reasons. The snap you see is a spring animation between two computed shapes, not a dynamic simulation.
