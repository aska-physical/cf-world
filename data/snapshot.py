#!/usr/bin/env python3
"""Copies the results this site prints from the studies in cfrp-strengthening into data/strengthening.json.

    python3 data/snapshot.py PATH_TO_CFRP_STRENGTHENING

Run it again after those studies change, then run the tests here. The girder table is worked out with the study's own
model for every mix of cut strands and carbon layers the slider offers. Standard library only.
"""
import json, pathlib, subprocess, sys

root = pathlib.Path(sys.argv[1]); studies = root / "studies"; here = pathlib.Path(__file__).resolve().parent
load = lambda name: json.loads((studies / name / "certificate.json").read_text())
curve, corner, bridge = load("curved-soffits"), load("square-corners"), load("bridge-members")
sys.path.insert(0, str(studies / "bridge-members"))
import girders  # noqa: E402

KNM = 1.3558179483
table = {name: [[round(girders.example_case(cut, layers, held)["M_kipft"] * KNM, 1) for layers in range(7)] for cut in range(9)]
         for name, held in (("lets_go", False), ("held", True))}
design = {name: [[round(girders.example_case(cut, layers, held)["design_M_kipft"] * KNM, 1) for layers in range(7)] for cut in range(9)]
          for name, held in (("design_loose", False), ("design_held", True))}
example = {k: v for k, v in bridge["example_girder"].items() if k not in ("curve", "rows")}
out = {
    "about": "Copied from the certificates of three studies by data/snapshot.py. Do not edit by hand.",
    "source": "https://github.com/aska-physical/cfrp-strengthening/tree/%s/studies",
    "commit": subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip(),
    "curves": {k: curve[k] for k in ("usual_check", "hollow_left_at_failure", "beam_bending_radius_m", "options_50kN_R_10m", "test_plan_R_3m", "anchors_eshwar_beam_6", "table_factor_if_G_is_0.06", "against_their_finite_elements")},
    "corners": {k: corner[k] for k in ("forces", "inside", "nose", "radius_tests")},
    "bridges": {k: bridge[k] for k in ("empa_plate", "girder_summary", "carbon_gain", "flange_example", "steel_bond")},
    "girder": {"unit": "kN m, nominal, and design_ with ACI 440.2R-17 factors; row = strands cut 0 to 8 of 16, column = carbon layers 0 to 6", **table, **design, "demand_kNm": {k: v * KNM for k, v in example["demand_kipft"].items()}, "inputs": example["inputs"], "sensitivity": example["four_cut_three_layers_share_of_undamaged"]},
}
out["bridges"]["carbon_gain"] = {k: v for k, v in out["bridges"]["carbon_gain"].items() if k != "rows"}
ours, flat, bent = (json.loads((studies / n / "data.json").read_text()) for n in ("bridge-members", "curved-soffits", "square-corners"))
strain = {k: sum(v) / len(v) for k, v in flat["al_ghrery_2026"]["plate"]["strain_ue"].items()}
shear, psi = ours["shear_tests_kip"], 0.00689476
out["published"] = {
    "curved_plate_strain_loss_percent": 100 * (1 - strain["20"] / strain["0"]),
    "shear_gain_percent": {k: 100 * (shear[f"phase{p}_{k}"] / shear[f"phase{p}_control"] - 1) for p, k in ((1, "embedded"), (1, "near_surface"), (2, "near_surface_a"), (2, "near_surface_b"))}
    | {"embedded_2": 100 * (shear["phase2_embedded"] / shear["phase2_control"] - 1)},
    "foulk_glue_line_mpa": [f(ours["foulk_pull_off_psi"]["G23"]) * psi for f in (min, max)],
    "column_ground_corners_kN": bent["wang_2020"]["ground_0p3_kn"], "column_pads_kN": bent["wang_2020"]["pads_0p3_kn"],
}
out["source"] %= out["commit"]
(here / "strengthening.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
print("wrote data/strengthening.json,", len(json.dumps(out)), "bytes")
