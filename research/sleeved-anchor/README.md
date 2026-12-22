# Graded springs share dowel load equally, but only between matched dowels

Load in a long row of dowels piles up on the first ones. How badly depends on the dowel stiffness, which nobody has measured for this anchor.

Put a spring in series with each row, sized by the triangular numbers, and that dependence cancels. Every row then carries the same load at every load level, for any dowel load-slip curve. That needs two things: all dowels share the same curve, and nothing but the chord force strains the concrete.

That holds exactly on paper. Real dowels scatter, and real concrete shrinks, warms and bends. None of that cancels.

- **16 dowels: the springs alone do not rescue the group.**
- **20 dowels: the group passes at every dowel stiffness tried, with a stated set of tolerances all at their worst at once, if every dowel also gets 0.2 mm/kN of extra spring.**
- **If the beam cracks through the anchor zone, a rough estimate says 0.4 mm/kN.**
- **All of this is for an end whose dowels are set before the chord is stressed.** The jacking end needs a different schedule.

Nothing here has been built or tested, and no spring that fits has been found.

## The case

The chord is 240 mm² of T1100G (195.8 GPa) carrying 180.45 kN factored, 150.37 kN sustained. It is held by M8 Class 8.8 dowels at 45°, two per row, 220 mm between rows. This is the end group from [cfrp-truss pull request 13](https://github.com/aska-physical/cfrp-truss/pull/13), whose check was rerun here.

| Dowels | All strength gates pass if loads are equal? | Most a dowel may carry, times average | First row, no springs, softest dowel used (5.34 kN/mm) | Same, 100 kN/mm |
|---:|---|---:|---:|---:|
| 16 | yes | **1.021** | 1.704 | 4.85 |
| 18 | yes | **1.149** | 1.874 | 5.46 |
| 20 | yes | **1.276** | 2.052 | 6.07 |

Published European approvals suggest how uncertain the stiffness is. They list 0.06 mm/kN for an M8 rod in shear in [one epoxy](https://www.promozioneacciaio.it/eta/ASSET_DOC_13313268.pdf) and 0.71 in [another product](https://gbr.sika.com/dam/dms/gb01/x/ETA%20Sika%20AnchorFix-3030%2017-0694%20Bonded%20Injection%20Type%20Anchor%20for%20Cracked%20and%20Uncracked%20Concrete.pdf). That is about 17 and 1.4 kN/mm, short term, for rods loaded square to their axis, not at 45°. In this model the 16-dowel group without springs then peaks at 2.61 and 1.22. Neither passes.

## The rule

Number the rows from the loaded end, 1 to m. With pitch g and chord stiffness EA, give row i an added compliance

    s_i = (g/EA) × T(m − i),   T(k) = k(k+1)/2

For eight rows the multipliers are 28, 21, 15, 10, 6, 3, 1, 0. Here g/EA is 0.004682 mm/kN for a row, or 0.009363 for each of its two dowels. The first dowel needs 0.262 mm/kN and moves 2.96 mm at factored load.

**Why it works.** Let every row carry F. The bay after row i then holds the load of the m − i rows behind it, so it stretches by (m − i)Fg/EA. Add those stretches up from the last row and row i must slip Fg/EA × T(m − i) more than row m. The spring supplies exactly that. The dowel's own slip f(F) is the same at every row, so it drops out of every equation. That includes a curved f, or an f that creeps, as long as it is common to all rows.

**It is the only such load pattern.** Assume each row's load never falls as its slip grows. Choose a slip for the last row. That fixes its load, then the slip of the row in front, and so on up to the loaded end. Every load rises or stays level as the chosen slip rises, and so does the total. So one total load gives one set of row loads.

**It is the only such schedule**, apart from adding the same extra spring to every row. On rigid concrete, a pitch or chord taper alone cannot give exactly equal loads while dowel load still rises with slip, because every bay stretches. If the concrete also stretches, as in a lap joint, a taper can do it. Vogt showed that in 1944 (see Prior art), and the formula below gives his taper back with every spring equal to zero.

**Other cases:**

- **Unequal pitch or tapered chord:** s_i is the sum over bays j = i to m−1 of (m − j) g_j/EA_j.
- **Beam squeezed between its two end anchors:** replace 1/EA_j with 1/EA_j + 1/EA_c,j. For this beam that is 3.6 % more. Leaving it out costs up to 1.021, all of the 16-dowel allowance.
- **Concrete held behind the last row, as in a lap or a pull test held at its far end:** the bay term becomes g_j[(m − j)/EA_j − j/EA_c,j]. If any s_i comes out negative, add the same amount to all of them.

So how a test block is held changes the springs it needs. A pull test that jacks against the loaded face squeezes the concrete, like the beam. One held at the far end does not.

These were checked with exact fractions on 900 random cases, and by solving four nonlinear curves without assuming the answer.

## Must-fail controls, 16 dowels

Peak dowel load over average. The limit is 1.021.

| Springs | 5.34 kN/mm | 20 | 100 |
|---|---:|---:|---:|
| Correct schedule | 1.000 | 1.000 | 1.000 |
| None | 1.704 | 2.800 | 4.854 |
| Same springs in total, spread evenly | 1.494 | 1.848 | 2.076 |
| Schedule reversed end for end | 1.947 | 3.193 | 5.413 |
| Cut for a chord 50 % too stiff | 1.144 | 1.224 | 1.265 |
| Cut for a chord 50 % too soft | 1.276 | 1.549 | 1.940 |

## What scatter does

These are worst cases, not averages. More compliance at one dowel always lowers its own load and raises the others, so the worst case for a dowel is known: it is as stiff as allowed and everything else is as soft as allowed. The tests confirm this against every combination in a smaller group, with and without slack and mismatch. Where slack and mismatch are added, the argument also needs every dowel to stay loaded. That was checked at the worst cases, and 4,000 random combinations found nothing worse.

Peak load with the correct springs:

| Tolerance | 16 dowels, limit 1.021 | 18, limit 1.149 | 20, limit 1.276 |
|---|---:|---:|---:|
| Dowel stiffness ±5 % | 1.07 to 1.09 | 1.07 to 1.09 | 1.07 to 1.09 |
| Dowel stiffness ±10 % | 1.14 to 1.19 | 1.14 to 1.19 | 1.14 to 1.19 |
| Dowel stiffness ±20 % | 1.29 to 1.42 | 1.29 to 1.42 | 1.29 to 1.42 |
| Spring ±5 % | 1.04 to 1.08 | 1.04 to 1.08 | 1.05 to 1.08 |
| Chord EA ±2 % | 1.01 to 1.02 | 1.01 to 1.02 | 1.01 to 1.02 |
| Tight: dowel ±5, spring ±2, chord ±1 % | 1.10 | 1.10 to 1.11 | 1.11 |
| Good: dowel ±10, spring ±5, chord ±2 % | 1.22 | 1.22 to 1.23 | 1.22 to 1.23 |

Each range covers 5.34, 20 and 100 kN/mm per dowel.

- **16 dowels:** no. Dowel scatter of only ±1.2 to 1.6 % uses up the whole allowance.
- **18 dowels:** only with tight tolerances. Dowel scatter alone may reach ±7.9 %.
- **20 dowels:** the good set passes. Dowel scatter of ±20 % does not. Without springs, extra rows made things worse. With them, extra rows help.

The words "tight" and "good" are labels, not findings. No scatter has been measured for this dowel.

The graded springs do little against dowel scatter, because the last row has no spring. In 4,000 random groups of 18 at the good tolerances and 20 kN/mm, the middle result was 1.06 and the worst was 1.135. The proven worst case is 1.227.

### An extra spring in every row

A uniform extra spring keeps the sharing equal and hides dowel scatter. It costs slip.

| Extra per dowel | Extra slip, 18 dowels | Dowel scatter allowed, 18 dowels, at 5.34 / 20 / 100 kN/mm |
|---:|---:|---:|
| 0 | 0 mm | ±7.9 / 8.7 / 10.7 % |
| 0.1 mm/kN | 1.0 mm | ±11.8 / 23.1 / 60.1 % |
| 0.2 mm/kN | 2.0 mm | ±15.6 / 35.1 / 75.4 % |
| 0.3 mm/kN | 3.0 mm | ±19.3 / 44.6 / 82.3 % |

It does not help with scatter in the springs, and can make that part slightly worse.

### The combination that passes

Use 20 dowels and the ten-row schedule. Take the good tolerances, 0.05 mm of slack at any dowel, and 200 microstrain of mismatch between chord and concrete. The limit is 1.276. Peaks are the largest at any stiffness tried from 0.1 to 100,000 kN/mm.

| Extra on every dowel | Concrete only shortens | Concrete may also lengthen | Also bending, uncracked | Also bending, cracked |
|---:|---:|---:|---:|---:|
| 0.1 mm/kN | 1.21 | **1.29, fails** | **1.34, fails** | **1.52, fails** |
| 0.2 mm/kN | 1.21 | 1.22 | 1.25 | **1.37, fails** |
| 0.4 mm/kN | 1.21 | 1.21 | 1.21 | 1.27 |

- **The sign of the mismatch matters.** Shrinkage, creep and cold shorten the concrete and load the first row. Warming lengthens it and loads the last row, which has no graded spring. An earlier version of this study only let the concrete shorten, and passed 0.1 mm/kN. With 200 microstrain either way, that fails from about 16 kN/mm per dowel upward.
- **Bending does the same as warming.** The bending columns add a rough estimate: a 6 m span under uniform load, with midspan moment rising from 55 to 175 kN·m after fitting. The concrete beside the chord then stretches 232 microstrain at midspan if uncracked, or about 1,025 if cracked. The factored moment would be worse. This is not a beam design.
- **18 dowels** fail the good set at every amount of extra spring tried. They pass the tight set, with the same slack and ±200 microstrain, at 0.2 mm/kN (1.13 against 1.149). Bending was not added to that.

With 0.2 mm/kN extra, the first row moves 5.6 mm at factored load, plus the dowel's own slip. With 0.4 it moves 7.4 mm. The anchor zone is 1.98 m long at each end. That leaves 1.64 m of a 5.6 m chord at full force, and the beam has not been rechecked for it.

### Do the springs need grading?

Not always. The plain rival is one identical soft spring at every dowel. It was held to the same limits and the same tolerances, with 200 microstrain of mismatch either way and no bending.

| Dowels | Identical springs, travel needed | Graded springs, first-row travel |
|---:|---:|---:|
| 16 | none passes | none passes |
| 20 | 15.3 mm | 5.6 mm (0.2 mm/kN extra) |
| 24 | 7.3 mm | 5.0 mm (0.05 mm/kN extra) |

Grading saves most of the travel at 20 dowels and only about 2 mm at 24. Identical springs need no schedule and cannot be fitted in the wrong order. Where there is room for a 24-dowel zone, 2.42 m long, they may be the better choice. This beam would then have only 0.76 m of chord left between the two zones. With perfect parts, 16 dowels would need about 87 mm of travel without grading. (24 dowels at equal sharing also pass every gate in the cfrp-truss script.)

## Other things that go wrong

- **Slack.** With 16 dowels, 0.05 mm of slack uses the allowance at 5.34 kN/mm, and 0.004 mm does at 100 kN/mm. The extra spring is what makes slack tolerable.
- **Movement of the concrete.** With springs only and nothing else wrong, 16 dowels tolerate 84 to 138 microstrain of shortening but only 18 to 85 of lengthening. A change of 10 °C is roughly 100. For 20 dowels the lengthening figure is 184 to 786.
- **Spring creep.** If springs creep and dowels do not, load moves to the last row. Allowable creep is 2 to 8 % for 16 dowels, 16 to 53 % for 18, and 28 to 91 % for 20. This uses a simple softened-spring model, not a time history.
- **Groove epoxy left bonded between rows.** The springs then do nothing. With an assumed 2 mm epoxy layer (shear modulus 1,000 MPa) the bond carries over 99 % and the first row slips only 0.1 mm. The bond stress passes the 2.66 MPa peel limit used in cfrp-truss at about 10 kN of chord load, so it would peel from the loaded end. The chord must be deliberately unbonded through the anchor zone. I did not model the peeling.
- **Stressing order.** This one can reverse the design. If the dowels are set in a chord that is already stretched, and the jack beyond the last row is then released, the *last* row leads and the schedule must be reversed. The normal schedule gives 1.95 to 5.41 there, worse than no springs. So the two ends of a beam may need opposite schedules. The cfrp-truss files do not state a stressing order.
- **The jacking end is equal at one load only.** The reversed schedule is exact at release. Load added later arrives at the first row. With 20 dowels, perfect parts and 0.1 mm/kN extra, the peak at factored load is 1.17 to 1.32. A different schedule is exact at factored load and overloads nothing at release (listed in the certificate). It needs both loads known in advance, and its tolerances were not checked.
- **Prestress.** At sustained load the chord stretches 2.46 mm over a 16-dowel zone and 3.17 mm over a 20-dowel zone. If the jack supplies this, it is extra travel, not a loss. If the chord between the first rows is locked first and the springs then take up, the loss is about 38 % of the prestress for 16 dowels and 55 % for 20, before any extra spring. An earlier version said 26 %, because it spread the movement over the whole 6 m beam instead of the length between the first rows.
- **Dowel stiffness still matters for prestress.** In the same way, dowel slip alone would lose about 2 % at 100 kN/mm and 30 % at 5.34 kN/mm. The springs fix the sharing, not this.

## Could the springs be made?

Each dowel carries 11.28 kN along the chord. The first row needs 3.8 kN/mm and 2.96 mm of travel. Row 7 needs 107 kN/mm.

- **One spring type:** identical springs of 106.8 kN/mm, stacked 28, 21, 15, 10, 6, 3, 1 and 0 high, realize the schedule exactly. That is 84 springs per line of dowels, 168 per anchor.
- **Disc springs that fit an M8 do not work.** The 16 × 8.2 × 0.9 mm size carries about 1 kN, so twelve would have to be nested.
- **A larger disc has the strength.** The 50 × 25.4 × 3 mm size is listed at 12.0 kN. Stacks of 0 to 8 discs, up to 30 mm high, only come near the schedule. Rounding to whole discs gives a peak of 1.03 to 1.38, which already breaks the 16-dowel limit. They do not fit a 12 × 20 mm groove. They would need a housing on the beam face, and its bending has not been checked.
- **A polyurethane or rubber ring round the dowel looks impractical.** Bearing would be about 70 MPa on 8 × 20 mm, the wall would be about 20 mm thick, and elastomers creep.
- **No shape avoids the energy.** The first-row spring stores 16.7 J at factored load. Steel at a uniform 800 MPa needs at least 10.7 cm³ for that.

No off-the-shelf sleeve was found that suits this groove. The search covered only one [DIN 2093 disc-spring table](https://aspenfasteners.com/content/pdf/Metric_DIN_2093_spec.pdf).

### A version with no springs

Give row i a clearance of (P/m)(g/EA) × T(m − i) in the direction of load: 2.96, 2.22, 1.58, 1.06, 0.63, 0.32, 0.11 and 0 mm for 16 dowels. All rows then share equally at the target load P, again for any common dowel curve. Below P, no row exceeds the load it will have at P. This follows from the same argument: row loads only rise with total load.

It is simpler, but weaker. Above P the first rows take the extra. Stiff dowels need the clearances accurate to hundredths of a millimeter or better.

## Prior art

Softening the most heavily loaded fasteners to share load is established practice. These sources were opened. Some were read only in part, as noted.

- **Vogt, 1944** ([NACA TM 1135](https://ntrs.nasa.gov/api/citations/19990054354/downloads/19990054354.pdf), example 2). Tapering both plates loads every bolt equally, and "this result is independent of the value of c", the bolt flexibility. He calls the taper hardly practicable. So a sharing rule that does not depend on bolt stiffness is about 80 years old. He tapers the plates; here the chord stays constant and the fastener changes.
- **Mitsubishi Heavy Industries** ([US 9,157,462](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/9157462), priority 2010). Claims softer sleeves on the outer bolts of a composite joint than on the inner ones, to share load evenly. It gives an order of stiffness, not a formula. Its legal status was not checked.
- **Chalmers and Tenroc** ([prestressing tool](https://research.chalmers.se/publication/511582/file/511582_Fulltext.pdf), 2019; [US 2016/0319542](https://patents.google.com/patent/US20160319542A1/en)). Springs of graded stiffness between tabs give each tab an equal share of the force on a CFRP strip. It was built and lab tested. The springs sit between the tabs of a temporary jig, not at permanent dowels.
- **Empa** (described in [Meier, 2012](https://link.springer.com/content/pdf/10.1007/s13369-012-0185-6.pdf)). A cable socket for carbon stays, filled with a material that is soft at the loaded end and stiffer towards the far end. It was used on the Stork Bridge in 1996.
- **Hart-Smith and others, NASA** ([US 4,579,475](https://patents.google.com/patent/US4579475A/en), 1986). Tapers splice plates and varies bolt size row by row to *unload* the critical row on purpose. Equal bolt load is not always the best target in a composite joint.
- **NACA TN 1051 and TN 1458** ([1946](https://ntrs.nasa.gov/api/citations/19930081668/downloads/19930081668.pdf) and 1947, summaries read). The row model used here dates from this period. They also report that yielding evens out bolt loads near failure.
- **Clearance and torque.** [Qiu and others, 2021](https://arxiv.org/pdf/2105.07194) tune clearance and torque per bolt. [McCarthy and others, 2004](https://doi.org/10.1177/096369350401300401) measured large effects of clearance on load sharing. Only the abstracts were read.
- **Separate tendons.** [Barley, 1997](https://theanchormanblog.wordpress.com/wp-content/uploads/2011/12/the-single-bore-multiple-anchor-system_a-d-barley-paper-presented-at-the-ice-conference-ground-anchorages-and-anchored-structures-1997.pdf) gives each unit anchor its own tendon and jack, so the loads are equal without graded springs.
- **Gradient anchorage.** [Michels and others, 2014](https://www.mdpi.com/2073-4360/6/1/114) release the prestress into the bond in stages and need no permanent dowels at all.

What this study adds is a worked schedule for one case: a constant chord with identical dowels, no slack and a bay stretch set only by the chord force. We did not find the 0, 1, 3, 6, 10 rule written this way in about 25 web searches. Patent databases, non-English papers and the graded-adhesive literature were not searched properly. The rule follows in a few lines from standard joint analysis, so a specialist may call it a corollary of Vogt.

## What was not checked

- The real dowel curve, its scatter, and whether first and last rows share one curve. Edge distance and overlapping concrete stress could make them differ.
- Tolerances with nonlinear dowels. The tables assume straight-line dowels. Yielding steel would even out the load without springs. The strength limits used here are brittle-steel limits and take no credit for that.
- The jacking end with tolerances, and a different movement in each bay other than the rough bending estimate.
- Simpler routes, such as closer first rows, a stiffer chord, or one strip per dowel group.
- How much force the chord still picks up as the beam bends, once its ends can move several millimeters. The 180.45 kN is taken as given.
- Uneven load between the two chord strips, friction in the springs, repeated load, fatigue, fire and corrosion.
- How a spring would act on a dowel set at 45°, and any bending it adds.
- The strength gates themselves. They come from cfrp-truss. The strength of the chord at the dowels was not checked either.

The useful next test is cheap: pull about ten single dowels and record load against slip. The scatter decides whether 18, 20 or more are needed.

## Run it

```bash
python3 -I -B sleeved_anchor.py --check
python3 -I -B test_sleeved_anchor.py
python3 -I -B sleeved_anchor.py --upstream /path/to/cfrp-truss   # needs pull request 13 checked out
```

It needs only the Python standard library and takes about ten seconds. The checks also run under `python3 -O`.
