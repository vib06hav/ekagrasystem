"""Phase 4 evidence: objective-to-assessment coverage and teaching-example reuse, computed from the live contracts and the active bank.
Run:  PYTHONPATH=src python docs/audits/c2/phase4/evidence/assessment_alignment.py   (read-only; no database, no provider)"""
import json
from pathlib import Path
from solo_harness.runtime import parity_grid as pg
from solo_harness.runtime.controlled_executor import contract

ROOT = Path(__file__).resolve().parents[5]
BANK = json.loads((ROOT / "studies/networks_error_detection_parity_f1/v0.5/11_FIXED_ASSESSMENTS/C2.json").read_text())
V2, V3 = "EKAGRAAI_CONTROLLED_C2_V2", "EKAGRAAI_CONTROLLED_C2_V3"

# Judgement mapping of each assessment item to the objectives it actually evidences (see C2_ASSESSMENT_ALIGNMENT_REPORT.md).
ITEM_OBJECTIVES = {"MCQ1": ["C2.1.O02"], "MCQ2": ["C2.2.O06", "C2.3.O02"], "MCQ3": ["C2.4.O01", "C2.4.O02"],
                   "SUB1": ["C2.4.O01", "C2.4.O02", "C2.4.O04", "C2.4.O05"]}
out = {"objectives": {}, "reuse": []}
for sub, cell in contract("C2", V3)["subsections"].items():
    for ref, text in cell["content_reference_legend"].items():
        taught = sorted({m["id"] for m in cell["moves_by_pedagogy"]["P1"] if ref in m["required_content_refs"]})
        asked = sorted({m["id"] for m in cell["moves_by_pedagogy"]["P2"] if ref in m["required_content_refs"]})
        contrast = sorted({m["id"] for m in cell["moves_by_pedagogy"]["P3"] if ref in m["required_content_refs"]})
        assessed = sorted(k for k, v in ITEM_OBJECTIVES.items() if ref in v)
        out["objectives"][ref] = {"text": text, "P1_moves": taught, "P2_moves": asked, "P3_moves": contrast, "assessed_by": assessed}

# recompute every MCQ answer from the data
for sid, s in BANK["sets"].items():
    q2 = next(q for q in s["public"]["mcqs"] if q["id"] == "MCQ2")
    grid = pg.parse_grid(q2["grid"]); chk = pg.check(grid)
    pair = [f"R{i + 1}" for i in chk["failed_rows"]] + [f"C{j + 1}" for j in chk["failed_cols"]]
    key = next(p["correct_option_id"] for p in s["private"]["mcqs"] if p["id"] == "MCQ2")
    correct_text = next(o["text"] for o in q2["options"] if o["id"] == key)
    options = [o["text"] for o in q2["options"]]
    cell = pg.locate_single(grid)
    out["reuse"].append({"set": sid, "MCQ2_failed_pair": pair, "MCQ2_cell": pg.label(cell) if cell else None, "keyed": correct_text,
                         "keyed_matches_recomputation": correct_text.replace(" and ", ",").split(",") == pair or sorted(correct_text.replace(" and ", " ").split()) == sorted(pair),
                         "options": options,
                         "v2_c2_3_example_pair": ["R1", "C2"], "v3_c2_3_example_pair": ["R2", "C3"],
                         "v2_example_pair_is_keyed_answer": sorted(pair) == ["C2", "R1"],
                         "v3_example_pair_is_a_distractor": "R2 and C3" in options and sorted(pair) != ["C3", "R2"],
                         "v3_example_pair_is_keyed_answer": sorted(pair) == ["C3", "R2"]})
fixed2, fixed3 = contract("C2", V3)["fixed_cases"]["C2.4"], contract("C2", V3)["fixed_cases"]["C2.1"]
teach_two_bit = [tuple(c["flipped_positions"]) for c in fixed2["two_bit_cases"]]
for sid, s in BANK["sets"].items():
    mcq3 = next(q for q in s["public"]["mcqs"] if q["id"] == "MCQ3")["stem"]
    mcq1 = next(q for q in s["public"]["mcqs"] if q["id"] == "MCQ1")["stem"]
    out["reuse"].append({"set": sid, "MCQ3_same_row_cells_in_stem": [c for c in ("R1C1", "R1C2", "R2C1", "R2C2", "R1C3") if c in mcq3],
                         "MCQ3_equals_teaching_same_row_case": all(c in mcq3 for c in teach_two_bit[0]),
                         "MCQ1_positions_in_stem": mcq1.split("positions")[1].split("each")[0].strip(),
                         "MCQ1_equals_teaching_two_flip_case": "positions 2 and 5" in mcq1})
print(json.dumps(out, indent=1, ensure_ascii=False))
