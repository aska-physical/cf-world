# Turn the lattice inside the mast

The CFRP mast in `cfrp-masts`, as corrected in [pull request 9](https://github.com/aska-physical/cfrp-masts/pull/9), folds. Its cell volume drops 3.32x, but its length drops only 1.39x, because the mast runs along a cube axis of the lattice and that is one of the poorer directions to fold along. This study turns the lattice and asks what that costs.

**A 45° turn, to the [0,1,1] direction, stows √2 shorter and keeps 88% of the bending stiffness at the same width and mass. It keeps 63% of the twisting stiffness and needs about 4.2x the cable pretension.**

**The turn that stows shortest, to [-1,2,2], is a bad idea for a narrow mast. It keeps 39% of the bending stiffness, and pretensioning its cables takes the struts past their strength limit.**

**On ball joints, no mast here can simply be pretensioned, turned or not. Pretension pushes the leftover mechanisms in all of them, the existing boom included. They need bracing, or the pin joints counted in [Turn first, then fold](../turn-first).**

This is not a compact mast by flight standards. It stows to about half its length. Flown truss masts stow to about 7% or less (see [Prior art](#prior-art)).

The case is the 5 m boom from that pull request: 198 mm wide between outer node centers, 10.0 kg of bars. Every row below has that same width and that same bar mass.

| Mast axis | Cells in section | Stowed length | Bending stiffness | Twisting stiffness | Tip deflection at 50 N | Peak cable compression at 50 N |
|---|---:|---:|---:|---:|---:|---:|
| [1,0,0], the existing boom | 2×2 | 3.587 m | **100%** (365.0 kN·m²) | 100% | 5.55 mm | 68 N |
| [1,0,0] | 3×3 | 3.587 m | 93% | 119% | 6.01 mm | 66 N |
| **[0,1,1]** | 3×4 | **2.537 m** | **88%** | 63% | 6.41 mm | 286 N |
| [0,1,1] | 2×3 | 2.537 m | 79% | 39% | 6.95 mm | 533 N |
| [-1,1,1] | 14 | 2.391 m | 29% | 77% | 18.8 mm | 361 N |
| [-1,2,2] | 27 | 2.290 m | **39%** | 84% | 13.4 mm | 345 N |
| [-1,2,2] | 12 | 2.290 m | 24% | 59% | 20.9 mm | 829 N |

"Cells in section" counts the strings of cells running along the mast. Stiffness is about the weaker axis, from one repeating bay. Deflection is from a model of every bar in the boom. Deflection and cable compression are the worst over every sideways direction of the 50 N load, pushing or pulling.

The 3×4 [0,1,1] mast has 553 cells and the existing boom has 160. The fairer comparison on part count is the 3×3 [1,0,0] mast, with 587. Against that, the 45° turn keeps 94% of the bending stiffness and 53% of the twisting stiffness.

This is calculation only. Nothing has been built or tested.

## Why the lattice can be turned at all

The struts and cables have cross-section areas in the ratio 1 : 2√2 : β (octahedron edge : link : cable). `cfrp-masts` uses β = 0.3623231811. An earlier numerical search in `fibral-rigidity` picked that value to make the lattice isotropic, meaning a large block of it is equally stiff in every direction. Here is the exact value:

$$\beta=\tfrac12\left(27+20\sqrt2-\sqrt{1489+1052\sqrt2}\right)=0.36232318\ldots$$

It is a root of β⁴ − 54β³ − 51β² + 20β + 2, and no smaller polynomial with whole-number coefficients has it as a root. The script solves the full 18-freedom cell in exact arithmetic and finds 2C₄₄ = C₁₁ − C₁₂ with no rounding. At β = 0.5 the same code gives a ratio of 1.23 instead of 1, and refuses the claim.

By hand, with t = β(√2 − 1), the shear and stretch stiffnesses match when

$$\frac{4t}{1+t}=\frac{(4+4\sqrt2)\,t+4\sqrt2}{2+8\sqrt2+2t},$$

which reduces to β² − (27+20√2)β + (10+7√2) = 0. The other root, β = 54.9, is also isotropic but puts almost all the material in the cables.

So turning costs no stiffness in the bulk, as long as every cable is taut. The stiffness lost comes from the open sides of a narrow mast. Equal stiffness does not mean equal strength in every direction.

## How much a direction can shorten

The [fold](https://github.com/Foundation-0/incentre-lattices/blob/9701e93a83e7f806b07b7370298e249c8ed8343c/results/fold-continuous-fcc/PROOF.md) moves the lattice through L = (2+a)I + uC with a² + 2u² = 2. A line of cells along direction **n** has length |**n**L|. When closed, L is a whole-number matrix, so the ratios are exact:

| Direction | Deployed / stowed length | |
|---|---|---:|
| [1,0,0] | (2+√2)/√6 | 1.3938 |
| [0,1,1] | (2+√2)/√3 | 1.9712 |
| [-1,1,1] | (2+√2)√3/√8 | 2.0908 |
| [-1,2,2] | 3(2+√2)/√22 | 2.1837 |
| **Best line in this fold, any direction** | (2+√2)/√((9−√17)/2) | **2.1864** |

The best line comes from the smallest eigenvalue of LLᵀ, whose characteristic polynomial is (x − 9)(x² − 9x + 16). It is irrational, so no row of cells reaches it. [-1,2,2] comes within 0.13%, and it has the square cross-section directions [2,2,-1] and [2,-1,2].

**The fold has a hand; the mast does not.** In this fold [0,1,1] shortens 1.97x and its mirror image [0,1,-1] shortens 1.14x. The deployed lattice is its own mirror image, so the same mast can fold either way. The choice is made by the hinges. Set them for the wrong hand and the mast shortens 1.14x, and the ball-joint stiffness of the deployed mast would not show it.

**The most shortening is at full closure.** Put a = √2 cos θ and u = sin θ, with θ from 0 (open) to π/2 (closed). Let λ be the smallest eigenvalue of LLᵀ. Its symmetric part gives λ = A − ½(p + √(p² + 8u⁴)), with A = 6 + 4a and p = 2u(2+a) − u². The derivative of A is −4√2 sin θ. The most that p can give back is −p′ ≤ −2√2 cos 2θ ≤ 2√2 sin θ, and u⁴ only grows. So λ falls all the way, at a rate of at least 2√2 sin θ. The script also samples 401 stages for the four named directions and finds each one steadily shortening.

## The cited fold stretches cables, and a path that does not

**On the fold above, 2 of the 12 cables in every cell must stretch to (1+√3)/(1+√2) = 1.132 of their open length on the way.** No carbon cable stretches 13%. The fold's proof covers struts and node spheres and makes no statement about cables. This applies to the existing boom as much as to a turned one. [Turn first, then fold](../turn-first) in this repository found the same stretch separately and gives a path that avoids it, with a 60° turn. The path here is a second one, with a shorter description.

Both paths end in the same closed state. For this one, write each lattice row as 2**e**ᵢ + **b**ᵢ, where |**b**ᵢ| = √2 keeps every strut its own length.

1. **Turn.** Rotate all three **b**ᵢ together by 90° about (0,−1,1).
2. **Shear.** Swing **b**₂ and **b**₃ apart by 45° each: **b**₂ = (1, cos t, −sin t), **b**₃ = (1, −sin t, cos t), t from 45° to 90°.

No cable is ever longer than when open. For the first leg this is a short proof. Turn by any angle φ about any unit axis **k**. The cables in the plane of axes i and j then have squared length 2(1+√2)² − 2√2(1−cos φ)[2 − (kᵢ ± kⱼ)²], and (kᵢ ± kⱼ)² is never more than 2. For the second leg, the longest cable has squared length 4(1+cos t)(1+sin t), which falls from its open value. The script samples both legs and also confirms that struts keep their length and node spheres never overlap.

So every stowed length above still stands, if the joints allow a turn. Plain pins block it, and then those two cables must be let out to fold the mast.

**The path can go further.** Swing **b**₁ part of the way back, from 90° to 49.7°, and [-1,2,2] shortens **2.526x** instead of 2.184x. A 5 m boom would stow at 1.980 m. The [0,1,1] row does not change. The lattice there is no longer close-packed, so 2.186x is a limit of the cited fold and not of these struts. Other closed states were not searched. This does not rescue [-1,2,2], whose problem is stiffness.

## Where the stiffness goes

In the [1,0,0] mast the heavy link struts run along the mast and carry bending. In the [0,1,1] mast the straight lines along the mast are octahedron edges joined by **cables**, and the links cross at 45°. That fits the cables seeing 4.2x the load. In the [-1,2,2] mast no bar runs along the axis.

A cable must stay taut, so this sets the pretension. The table pretensions the cables to three times their peak compression at 50 N, with the pattern that loads the struts least, then adds the 50 N load.

| Section | Strut stress, pretension only | With the 50 N load | Against 350 MPa kink-band limit |
|---|---:|---:|---:|
| [1,0,0] 2×2 | 10 MPa | 23 MPa | 15x |
| [1,0,0] 3×3 | 33 MPa | 53 MPa | 6.7x |
| [0,1,1] 3×4 | 197 MPa | 224 MPa | 1.6x |
| [0,1,1] 2×3 | 166 MPa | 172 MPa | 2.0x |
| [-1,2,2] 27 | 416 MPa | 420 MPa | **0.83x, fails** |

Every [-1,2,2] and [-1,1,1] section tried is over the limit. Shortening every cable by the same strain is simpler but loads the struts harder: 302 MPa for [0,1,1] 3×4, and 1,580 MPa for [-1,2,2] 27.

### Pretension pushes the mechanisms

**That table is a balance of forces. It does not show a stable mast.** Every mast here has leftover mechanisms, motions that change no bar length to first order when the joints are free to swivel. On those motions pretension is the only stiffness there is, and its sign matters. With the patterns above, and with equal shortening, the sign is negative for **every** leftover mechanism of **every** section, the existing boom included. This was tested on 4 or 5 bays with both end bays held still.

The turn described above points to why. Rotate the octahedra together and no strut changes length while the cables get shorter. Tight cables therefore pull the lattice toward the fold.

`cfrp-masts` had already found that no pretension pattern stiffens all the mechanisms of its 2×2 mast, and that four short struts per bay stop them. [Turn first, then fold](../turn-first) counts no leftover motions at all, turned mast included, when the ball joints are replaced by pins in the right planes. Its count says nothing about stiffness. Whether some other pretension pattern could hold a [0,1,1] mast on ball joints was not settled here.

### How much wider would it have to be?

At equal mass, to match the existing boom's bending stiffness:

| Section | Width needed | Stowed length |
|---|---:|---:|
| [0,1,1] 3×4 | **1.07x** (211 mm) | 2.537 m |
| [0,1,1] 2×3 | 1.12x (223 mm) | 2.537 m |
| [-1,2,2] 27 | **1.60x** (318 mm) | 2.290 m |

### Does a wide mast fix [-1,2,2]?

Slowly. The gap is an edge effect, so it closes as more cells fit across:

| Width in cells (node to node) | Stiffness per mass, [0,1,1] over [1,0,0] | [-1,2,2] over [1,0,0] |
|---:|---:|---:|
| 2.6 to 2.7 | 0.94 | 0.38 |
| 3.6 to 3.7 | 0.79 | 0.51 |
| 5.6 to 5.7 | 0.88 | 0.65 |
| 7.6 to 7.7 | 0.93 | 0.73 |

The [0,1,1] column is uneven because its columns of cells are 0.707 apart one way and 1 apart the other, so some widths fill a square badly. Eight cells across means 64 columns of cells for [1,0,0] and 177 for [-1,2,2].

## The cross-section when stowed

| Axis | A 1 × 1 square of lattice becomes | Smallest round bore for the 198 mm mast, open to stowed |
|---|---|---:|
| [1,0,0] | 0.707 × 0.707 rhombus, corner 123° | 2×2: 234 to 211 mm |
| [0,1,1] | **0.676 × 0.879 rectangle, corners stay 90°** | 3×4: 256 to 217 mm |
| [-1,2,2] | 0.817 × 0.817 rhombus, corner 99° | 27: 280 to 218 mm |

The octahedra do not shrink in the fold; only the spacing between them does. The bore in the last column is measured round the real node positions. The [0,1,1] mast saves length, not diameter.

The same effect, with the slant of the ends, makes the real stowed mast slightly longer than the first table. Node to node, a 5 m mast stows at 3.625 m for [1,0,0] 2×2, 2.594 m for [0,1,1] 3×4 and 2.304 m for [-1,2,2] 27.

## Hollow sections look better and fail

Removing the inner columns of cells raises stiffness per mass: 16% above the existing boom for a 3×3 [1,0,0] section and 19% for a 3×4 [0,1,1] section. **Neither can be pretensioned.** In each wall there is a column of cells that cables pull inward and nothing pulls outward. Slide that column straight out and no strut changes length, while every cable that changes gets longer. So no pretension pattern can make all those cables taut. The script checks this for every column and refuses the section.

An earlier trial that left this check out ranked the hollow sections first. The search was repeated with the check. It solved about 2,800 sections: square, round and diamond windows at 16 offsets, then columns added or dropped one at a time. The full, untrimmed sections in the first table came out best for each direction.

## What was checked

- [`turned_mast.py`](turned_mast.py) uses the standard library. It finds bars by index and solves one repeating bay. It reproduces that pull request's 0.6228 and 0.7734 stiffness ratios, 365.0 kN·m² and 10.0 kg. It also follows the fold paths.
- [`finite_section.py`](finite_section.py) uses NumPy. It finds bars by distance and solves every bar of the 5 m boom, with the first bay clamped and the last bay one rigid plate. Its one-bay stiffness agrees with the first model to 1 part in 100,000. It gives 5.55 mm for the existing boom, the same as the full model in `cfrp-masts`.
- Whole-boom deflection is within 11% of beam theory for every section.
- Load on the tip plate drives no mechanism in any row.
- Seven claims must be refused: volume ratio used as length, a direction beyond 2.1864x in the cited fold, the wrong-handed diagonal, β = 0.5 called isotropic, a hollow section called tensionable, the cited fold said to leave every cable slack, and a mast one cell wide called stiff.
- An internal reviewer wrote separate code for the elastic constants, all eight sections and three trimmed ones, the fold paths, the pretension signs and four whole booms, then compared. That review found the cable stretch, the pretension result and the loads missed by testing two directions one way only. It corrected this page.

The cable forces, strut stresses, mechanism counts and bores come from `finite_section.py` and are not in `certificate.json`.

```bash
python3 -I -B turned_mast.py --check          # about 7 s
python3 -I -B test_turned_mast.py             # about 14 s
python3 -I -B finite_section.py               # NumPy, about 10 s
python3 -I -B finite_section.py --pretension  # NumPy and SciPy, about 5 s
python3 -I -B finite_section.py --search      # NumPy and SciPy, about 10 min
```

If the NumPy commands crawl, the maths library is fighting itself for cores. Put `OPENBLAS_NUM_THREADS=1` in front.

## What was not checked

- **Leftover mechanisms.** The count is 16 per meter for the existing boom, 37 for [0,1,1] 3×4, 46 for [-1,2,2] 27. A push on one node away from the plate can drive them; an even push on a whole bay does not. `cfrp-masts` found four struts per bay that stop them in the 2×2 mast. None was looked for here for a turned mast.
- **Joints.** Every joint is a ball joint with no mass. Stiffness with pins was not calculated. The 3×4 [0,1,1] boom has about 553 cells against 160, so it would carry about 3.5x as many joints. The 2×3 version has 196 cells, but its cables see 7.8x the compression.
- **End fittings.** Cells move relative to each other in the fold, so a rigid root or tip plate can only be locked on after deployment. That is also true of the existing boom.
- **Hinges.** The two-leg path is geometry. No hinge that follows it has been designed.
- **Thickness.** Stowed lengths assume the lattice closes fully. The [clearance check](https://github.com/aska-physical/cfrp-masts/tree/main/studies/fcc-end-tube-clearance) covers strut against strut in the closed cell. The review also sampled the longer path: strut center lines stay at least 0.707 strut lengths apart, and the fattest tubes here need 0.45. That check is not in these scripts. Hinges and stowed cables are not covered.
- **Buckling, vibration and heat.** None of these were recalculated for the turned masts. The lower twisting stiffness will matter for vibration.
- **Other shapes.** Only four axes and sections up to about 3.6 cells wide were searched. The search adds or drops one column at a time, so a better section could exist.

**Suggested next step:** look for bracing struts in the two [0,1,1] masts, the way `bracing_search.py` did for the 2×2 mast. Or calculate how stiff they are with real pins. Until one of those is done, neither is worth prototyping.

## Prior art

None of the ideas below are ours. We add a calculation for one cable-braced lattice. In a short web search we did not find a mast whose axis was chosen this way. That search did not cover patent databases or citations.

- **Isotropic trusses from graded strut areas.** [Gurtner and Durand (2014)](https://arxiv.org/pdf/0805.4712) give the conditions for the stiffest isotropic strut networks, and tune an area ratio to reach isotropy.
- **Turning an isotropic lattice for free.** [Messner (2016)](https://www.osti.gov/servlets/purl/1305867) says of an isotropic truss that its stiffness "is independent of the orientation of the unit cell", and uses that for printing along curved parts. His lattice does not fold.
- **Finding the direction of greatest shortening.** This is standard principal-stretch algebra. [Cliffe and Goodwin (2012)](https://arxiv.org/pdf/1204.3007) set it out for crystal frameworks.
- **Easy folding of octahedra joined by single links.** [Goodwin (2006)](https://ora.ox.ac.uk/objects/uuid:0cef4bf2-97c6-4259-bb51-b4b3d807069d) shows that linearly bridged frameworks are flexible whatever their layout. We read the abstract only.
- **Edge effects.** [Latture, Begley and Zok (2018)](https://www.icb.ucsb.edu/publications/1856) report strain rising near free boundaries of isotropic trusses, over about two cells. We read the abstract only. A mast this narrow lies wholly in that zone.
- **How to score packing.** [NASA report 20060008916 (2006)](https://ntrs.nasa.gov/api/citations/20060008916/downloads/20060008916.pdf) plots packed length over deployed length for space beams. We have not placed this mast on its curves.

Real masts stow far shorter:

| Mast | Stowed over deployed length | Basis |
|---|---:|---|
| This study, [1,0,0] | 72% | calculated |
| This study, [0,1,1] | 51% | calculated |
| This study, [-1,2,2] | 46%, or 40% on the longer path | calculated |
| [FAST Mast, International Space Station](https://www.northropgrumman.com/what-we-do/space/mission-enabling-products/deployables) | under about 7% | flown; under 8 ft from more than 115 ft |
| [0.75 m Supermast](https://ntrs.nasa.gov/citations/19830019795) | about 7% | built; 0.4 m from 6.1 m, read from a scanned figure caption |
| [SRTM mast, STS-99](https://ntrs.nasa.gov/api/citations/20000053500/downloads/20000053500.pdf) | 4.8% | flown; 60 m from a 2.9 m canister |
| [SAILMAST coilable](https://www.jpl.nasa.gov/nmp/st8/tech_papers/AIAA%202005-18840-McEachen-SAILMAST.pdf) | under 1% | 7 m built and tested on the ground; very lightly loaded |

The SRTM mast is also the closest hardware: carbon-fiber longerons braced by titanium wires in tension. Canister lengths may include the deployment mechanism. Ours are bare lattice with no hinges, fittings or canister, so the real gap is probably wider.
