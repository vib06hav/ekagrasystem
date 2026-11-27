#!/usr/bin/env python
"""Builds ``controlled_c2_contracts_v3.json`` from the preserved V2 file.  Deterministic: V3 = V2 + the approved changes, nothing else.

Approved changes (C2 Phase 3):
  1. C2-004: the C2.3 error-localization example becomes cell R2C3 (it was R1C2, identical to the C2.2 example).  The new fixed case is
     COMPUTED with the parity arithmetic, not typed, and every C2.3 authored text that named the old example is rewritten.
  2. ``completion_evidence`` of C2.3-P2-M03/M04 no longer names the cell.
  3. ``prompt_policy`` flags that switch on, for V3 sessions only: the full authored P2 question, and answer isolation at the question stage.
The V2 file is never modified; sessions bound to V2 keep using it.

Usage (repo root):  PYTHONPATH=src python tools/research/build_c2_contract_v3.py [--check]
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

from solo_harness.runtime import parity_grid as pg

STUDIES = Path(__file__).resolve().parents[2] / "src" / "solo_harness" / "studies"
V2_FILE, V3_FILE = STUDIES / "controlled_c2_contracts.json", STUDIES / "controlled_c2_contracts_v3.json"
V2_ID, V3_ID = "EKAGRAAI_CONTROLLED_C2_V2", "EKAGRAAI_CONTROLLED_C2_V3"
NEW_CELL = "R2C3"

# Ordered text rewrites for the C2.3 moves (old example -> new example).  Order matters; each is exact-string.
TEXT_RULES = [
    ("1110 / 0101 / 1111", "1010 / 0111 / 1111"),
    ("row 2, bottom row and columns 1,3,4 pass", "row 1, bottom row and columns 1,2,4 pass"),
    ("row 2, the bottom row, and columns 1, 3 and 4 pass", "row 1, the bottom row, and columns 1, 2 and 4 pass"),
    ("row 2, the bottom row and columns 1, 3 and 4 pass", "row 1, the bottom row and columns 1, 2 and 4 pass"),
    ("row 2, the bottom row, and columns 1, 3 and 4", "row 1, the bottom row, and columns 1, 2 and 4"),
    ("failed row 1 and failed column 2", "failed row 2 and failed column 3"),
    ("Failed row 1 and column 2 intersect", "Failed row 2 and column 3 intersect"),
    ("Row 1 and column 2 fail", "Row 2 and column 3 fail"), ("row 1 and column 2 fail", "row 2 and column 3 fail"),
    ("row 1 and column 2 intersect", "row 2 and column 3 intersect"),
    ("R1C2", NEW_CELL),
]
EVIDENCE_RULES = [("the R2C3 intersection", "the intersection cell"), ("reversing R2C3", "reversing the located cell")]
POLICY = {"restore_full_authored_question": True, "question_stage_answer_isolation": True}


def build(v2: dict) -> dict:
    v3 = copy.deepcopy(v2)
    assert v3["contract_id"] == V2_ID
    full = pg.parse_grid(v3["fixed_cases"]["C2.4"]["initial_grid"])
    r, c = int(NEW_CELL[1]) - 1, int(NEW_CELL[3]) - 1
    received = pg.flip(full, [(r, c)])
    check = pg.check(received)
    assert pg.locate_single(received) == (r, c) and pg.correct(received, (r, c)) == full           # unique intersection; correction restores
    case = v3["fixed_cases"]["C2.3"]["receiver_corruption"]
    case.update(changed_position=NEW_CELL, change=f"{full[r][c]}_to_{received[r][c]}", received_grid=pg.format_grid(received),
                failed_groups=[f"R{i + 1}" for i in check["failed_rows"]] + [f"C{j + 1}" for j in check["failed_cols"]])
    v3["fixed_cases"]["C2.3"]["localized_position"] = NEW_CELL
    changed = []
    for ped, moves in v3["subsections"]["C2.3"]["moves_by_pedagogy"].items():
        for move in moves:
            for field in ("exact_delivery", "completion_evidence"):
                old = new = move[field]
                for a, b in TEXT_RULES:
                    new = new.replace(a, b)
                if field == "completion_evidence":
                    for a, b in EVIDENCE_RULES:
                        new = new.replace(a, b)
                if new != old:
                    move[field] = new
                    changed.append(f"{move['id']}.{field}")
    # the new transmission must be introduced as NEW (so the learner does not mistake it for the C2.2 received grid)
    p1 = v3["subsections"]["C2.3"]["moves_by_pedagogy"]["P1"][0]
    new = p1["exact_delivery"].replace("Assume exactly one transmitted cell has flipped;",
                                        "Consider a NEW transmission of this grid in which exactly one transmitted cell flips;")
    assert new != p1["exact_delivery"]
    p1["exact_delivery"] = new
    changed.append(f"{p1['id']}.exact_delivery")
    p3 = v3["subsections"]["C2.3"]["moves_by_pedagogy"]["P3"][0]
    new = p3["exact_delivery"].replace("Compare 1010 / 0101 / 1111 with", "Compare the valid grid 1010 / 0101 / 1111 with")
    assert new != p3["exact_delivery"]
    p3["exact_delivery"] = new
    changed.append(f"{p3['id']}.exact_delivery")
    leftovers = [m["id"] for t in v3["subsections"]["C2.3"]["moves_by_pedagogy"].values() for m in t
                 if "R1C2" in m["exact_delivery"] or "R1C2" in m["completion_evidence"] or "1110" in m["exact_delivery"]]
    assert not leftovers, leftovers
    v3["contract_id"] = V3_ID
    v3["supersedes"] = V2_ID
    v3["prompt_policy"] = dict(POLICY)
    v3["v3_changes"] = {
        "c2_004": f"C2.3 localization example replaced: R1C2 -> {NEW_CELL} (independent of the C2.2 example and of the C2.4 cases)",
        "fields_changed": sorted(set(changed) | {"fixed_cases.C2.3.receiver_corruption", "fixed_cases.C2.3.localized_position"}),
        "prompt_policy": "restore_full_authored_question (P2 questions reach the Tutor whole); question_stage_answer_isolation (answer-bearing "
                         "facts and requirement text are withheld from the Tutor on the first guided turn; the Judge is unchanged)",
        "unchanged": "C2.1, C2.2, C2.4 content, all move ids, counts, refs, policies, hints and fallbacks (other than the C2.3 example values)",
    }
    return v3


def main(argv) -> int:
    v2 = json.loads(V2_FILE.read_text(encoding="utf-8"))
    v3 = build(v2)
    text = json.dumps(v3, indent=2, ensure_ascii=False) + "\n"
    if "--check" in argv:
        ok = V3_FILE.exists() and json.loads(V3_FILE.read_text(encoding="utf-8")) == v3
        print("V3 file matches the builder output" if ok else "V3 file DIFFERS from the builder output")
        return 0 if ok else 1
    V3_FILE.write_text(text, encoding="utf-8")
    print("wrote", V3_FILE.name, "| fields changed:", len(v3["v3_changes"]["fields_changed"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
