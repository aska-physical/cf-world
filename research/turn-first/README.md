# Turn first, then fold

The [folding mast](https://github.com/aska-physical/cfrp-masts) is braced by twelve carbon cables per cell. Its README says they "fold slack during stowage and snap taut at full deployment".

On the fold published so far, that is true of ten. **The other two must get 13.2% longer on the way.** No carbon cable can: T1100G breaks at about 2%.

**There is another way in.** Turn every octahedron together by 60°, then close the lattice. It ends in the same packed state, and no cable is ever longer than it was when open.

| | Straight in | Turn first |
|---|---:|---:|
| Longest any cable gets, against open | **1.1317** | **1.0000** |
| Volume, open over packed | 3.3166 | 3.3166 |
| Joints as balls one bar length wide | never overlap | never overlap |
| Closest two bar axes come, in bar lengths | 0.7071, packed | 0.7071, packed |

The last row means the published limit on tube radius is no tighter on the new route.

## Why it works

Write $n_i$ for the direction of the link along axis $i$. A cable joining axes $a$ and $b$ is no longer than open exactly when

$$2-n_{aa}-n_{bb}\ \ge\ \left|\,n_{ab}+n_{ba}+\sqrt2\;n_a\!\cdot n_b\,\right|$$

Near the open state the left side is second order in the motion. So the right side must vanish at first order, which leaves only $n_{ab}=-n_{ba}$. That is a rotation. **Among motions that repeat every cell, turning the octahedra together is the only way out of the open state.**

If they turn by $t$ about any axis $u$, the margin is $(1-\cos t)\,[2-(|u_a|+|u_b|)^2]$, which is never negative. So turning loosens the cables. After 60° about $(-1,1,-1)$ there is enough slack to swing the links straight to their packed directions.

## What it means for the mast

Tight cables do not hold the mast open by themselves. They push the octahedra to turn. The joints decide what happens next.

Loose motions left in the open mast with every cable tight and both ends free ([`hinges.py`](hinges.py), first order). In every row there is also a balanced state with all the cables pulling. A 2 × 2 mast has two loose motions per bay on ball joints, plus eight that go away if the base is clamped.

| Mast, in cells | Ball joints | Pins | Pins, no cables |
|---|---:|---:|---:|
| 2 × 2 × 3 | 14 | **0** | 5 |
| 2 × 2 × 5 | 18 | **0** | 7 |
| 2 × 2 × 8 | 24 | **0** | 10 |
| [45° cut](../turned-mast), 2 × 3 columns, 8 layers | 24 | **0** | 10 |
| 45° cut, 3 × 4 columns, 8 layers | 30 | **0** | 12 |

That gives two different masts:

- **Pins.** On the direct fold every link swings in one flat plane, so each end can be a plain pin. Those pins block the turn, and tight cables then hold the mast with no extra struts. To fold it, two cables in twelve must be let out: by 13.2% on the direct fold. A separate search over folds these pins allow, repeating every cell, found none that needs less than about 12.9% from those two.
- **Ball joints.** Every cable keeps its length and the mast folds turn first. Something must block the turn while it stands. The four locking struts per bay in [cfrp-masts pull request 9](https://github.com/aska-physical/cfrp-masts/pull/9) do that once the base is clamped. With both ends free they still leave eight loose motions, by a separate count.

Counting motions says nothing about stiffness. Pins with play in them may still leave a soft mast, and we have not calculated how soft.

**Nothing holds the packed state** in this model, since every cable is slack there.

## Checks

```bash
python3 -I -B direct_path.py --check      # the published fold, exact arithmetic
python3 -I -B turn_first.py --check       # the new route
python3 -I -B hinges.py --check           # loose motions, pins against ball joints (needs numpy)
python3 -I -B test_turn_first.py          # both folds again, from joint positions
```

How firm each part is:

- **Published fold:** exact, in numbers $p+q\sqrt2$.
- **Turn:** algebra, for every axis and angle.
- **Closing:** sampled, with a bound on how much can change between samples, in ordinary double precision. It covers cable length and ball overlap.
- **Hinges:** the rank of a matrix in double precision, for the nine masts tried.
- **Bar clearance:** sampled at 34 positions, with no bound between them.

Each script must also reject false statements, such as turning the other way.

## Known work

Crystallographers know the turn as a rigid unit mode. [Goodwin (2006)](https://doi.org/10.1103/PhysRevB.74.134302) shows that frameworks of rigid units joined by straight links have many. Borcea and Streinu described this framework, with a different link length, in [2021](https://doi.org/10.1177/1081286520948116). We have not searched for this folding route in earlier work.

## Not covered

- Only motions that repeat every cell. A finite mast has free edges and more ways to move.
- Joint design, joint size, friction, cable thickness and cables catching on bars.
- The path is one that works, not the best one.
- Nothing has been built.
