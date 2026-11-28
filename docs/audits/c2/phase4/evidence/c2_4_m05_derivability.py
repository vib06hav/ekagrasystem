"""Phase 4 evidence: how much of C2.4-P2-M05's expected conclusion can be DERIVED from the per-case evidence the V3 Tutor receives at the question turn.
Run:  PYTHONPATH=src python docs/audits/c2/phase4/evidence/c2_4_m05_derivability.py"""
import json
from solo_harness.runtime import parity_grid as pg
from solo_harness.runtime.controlled_executor import contract
V3 = "EKAGRAAI_CONTROLLED_C2_V3"
fixed = contract("C2", V3)["fixed_cases"]["C2.4"]
grid = pg.parse_grid(fixed["initial_grid"])
rows = []
for case in fixed["two_bit_cases"]:
    cells = [(int(p[1]) - 1, int(p[3]) - 1) for p in case["flipped_positions"]]
    pattern = pg.syndrome(pg.flip(grid, cells))
    candidates = pg.pairs_sharing_pattern(grid, cells)
    rows.append({"case": case["name"], "flipped": case["flipped_positions"], "failed_rows": [f"R{i + 1}" for i in pattern[0]],
                 "failed_columns": [f"C{j + 1}" for j in pattern[1]], "detected": pattern != ((), ()),
                 "two_flip_pairs_over_all_12_cells_giving_the_same_failed_groups": candidates})
print(json.dumps({"cases": rows, "all_66_pairs": {k: v for k, v in pg.two_flip_analysis(grid).items() if k != "patterns"}}, indent=1))
