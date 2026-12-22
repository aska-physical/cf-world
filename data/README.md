# Claims ledger

**Nothing in this ledger has been physically tested.** We searched the documents in all ten repositories and found no coupon, joint, beam, reed or probe measurement. Every number is a calculation, an assumption or a proof about a model.

`claims.json` lists 132 claims about carbon fiber reinforced polymer (CFRP) from ten repositories. Each one has its value, source file, commit, status and the caveat a CFRP engineer would ask for. The page should take its numbers from here.

## Do not show these as current

The `main` branches still carry these numbers. They are wrong or misleading.

| On `main` | Use instead | Why |
| --- | --- | --- |
| Mast stows to 1.51 m | 3.59 m | The volume ratio was applied to length |
| Mast stiffness 586 kN·m², 14.06 kg, 6.52 Hz, 57.75 kN buckling | 365 kN·m², 10.00 kg, 5.47 Hz, 35.97 kN | Infinite-lattice stiffness was used for a mast one cell wide |
| 14.02x a titanium lattice per kilogram | about 12.1x | Both sides should be finite sections |
| Twelve carbon dowels hold the end anchor | They fail in shear, 4.7x over | Bar shear at the crack was left out |
| Unstrengthened beam 74.9 kN·m, and "+77.34% gain" | 274.8 kN·m, and +12.0% over the best glued layout | See below. Truss pull request 14 |
| Roof deflection 11.7 mm | 128 mm under live load, fails | A beam factor was used on a tied arch |
| Wall ride-through 28.3 min | 2.08 min | Heat transfer from air to wall was ignored |
| Wall loses 17.5x less heat | 1.9 to 4.3x for the same thick wall, 4.88x at the very most | The two walls had different insulation. Frame pull request 8 |
| Floor collar 80% used under even load, 107% under patchy load | 84% and 112% | More clamping was credited than ACI 318 allows. Floors pull request 16 |
| Self-sensing shifts of 0.409%, 22.4% and 111.6% | Label them as assumptions | Healthy, wet and debonded states were typed in |

## New here

These points came from making and auditing this ledger. The repositories do not state them. [`check_ledger.py`](check_ledger.py) replays the arithmetic.

1. **The truss baseline was wrong. [Pull request 14](https://github.com/aska-physical/cfrp-truss/pull/14) fixes it.** With no carbon at all, the solver on `main` still stops when the carbon strain reaches 0.001. The steel never yields and the answer is 74.9 kN·m. A hand calculation gives 274.8 kN·m. All 12 of the repository's own rejection tests still pass, because none covers this case.
2. **The bonded plate it is compared with is laid out badly.** Two plies 100 mm wide give 277 kN·m. The same 240 mm² as one ply 200 mm wide gives about 345 kN·m in the same solver.
3. **The heat-loss figure of 17.5x mixes two effects.** Carbon connectors alone give about 5.7x in the thick wall and 3.0x in the thin one. Even that is generous: the carbon is given 0.80 W/mK, but these ties conduct along their fibers. At 5.8 W/mK the ratios are about 4.9x and 2.7x.
4. **The mast's 12.1x over titanium is all fiber.** K13D2U carbon already has 12.2x the stiffness per kilogram of titanium. The lattice layout adds nothing to it.
5. **The memory-steel recovery stress is a typed-in curve.** It gives 423 MPa. The published tests we found run from about 250 to 410 MPa. At 350 MPa the roof sag after camber is about 55 mm, not 35.
6. **The floor collar leans on a formula outside its range.** It uses 3.8 MPa of clamping where ACI 318 stops at 3.5 MPa. At 3.5 MPa it is 82.4% used under even load and 110.5% under patchy load.
7. **The fluttering reed is mostly plastic.** In the model the piezo films supply about 85% of its bending stiffness and the carbon about 15%.
8. **The mast's two tube sizes do fit at the joint.** An earlier version of this ledger called the link tube a failure because its radius, 8.72 mm, is over a limit of 8.63 mm. That limit is for a single tube size. With two sizes the joint needs 22.6 mm and has 25.9 mm. Cable ends and latches are not counted, and nobody else has reviewed this.

## What each status means

| Status | Meaning |
| --- | --- |
| checked calculation | We re-ran the arithmetic and it agrees. The model or its inputs may still be wrong. |
| corrected in open PR | The number on `main` is wrong. An open pull request replaces it. |
| fails its own check | The design or number misses the limit it was checked against. `status_note` says when the check is ours or the failure is intended. |
| declared input, not computed | Someone typed the number in. |
| exact proof, internal review only | Exact arithmetic or a proof for the stated equations. No outside reviewer. |
| literature reference, not computed | A statement about someone else's published work. |

`contradicted_by` points to the claim that overrides or weakens this one. `show_on_page` says whether the number is safe to print, and next to what. `on_main` is false when the number exists only in an open pull request.

## What we ran

Each repository was read at the commit recorded in `repos`. We ran every `verify.py`, every test suite that has one, and most study checks. All of them exited without error. **Passing means the file reproduces its own numbers.** Several designs that fail are recorded as failing by a check that passes.

The words "rejected controls" mean deliberately broken inputs that the checker must refuse.

## What we did not check

- The code clauses themselves. Journal papers quote 0.70 as the ACI 440.2R strain limit for near-surface bars, but we did not read the clause. It does not control the two published moments. The 3.5 MPa clamping limit in ACI 318 comes from a secondary source.
- Material values. Fiber data were not compared with coupons. The compression limits, such as 350 MPa for K13D2U pitch fiber, are assumed.
- Joints. No model has node mass, joint slop, adhesive creep or latch strength.
- The slow lattice target, `make verify`. We ran the two faster ones.
- Links to `fibral-rigidity`, `composite-laminate-clt-tsai-wu-certs` and `incentre-lattices`. We read those files from local copies at the recorded commits and could not open them on GitHub. The other 25 linked files were confirmed there.
- Whether any result is new. No claim of novelty is made. The folding framework was described by Borcea and Streinu in 2021.
- Open pull requests that only add a licence, plus strengthening 7, 21 and 24 and venturi 7.

`open_failures` ranks what is broken or unresolved, with a next step for each.
