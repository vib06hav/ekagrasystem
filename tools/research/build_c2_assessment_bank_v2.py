#!/usr/bin/env python
"""Builds the CANDIDATE versioned C2 assessment bank ``c2_assessment_bank_v2_candidate.json`` from the ACTIVE bank (Option A).  Deterministic.

* The active bank (``11_FIXED_ASSESSMENTS/C2.json``) is NOT modified and NOT replaced.  This file lives in ``src/solo_harness/studies`` beside the
  contracts, outside the v0.5 study tree, and nothing loads it: the runtime validator accepts only schema ``ekagra.c2.fixed_assessment_bank.v1``
  and set ids ``C2-SET-A/B/C``, so this candidate (schema ``.v2``, set ids ``C2B2-SET-*``) is rejected by it until an explicit, approved change.
* Format kept: 3 MCQ + 1 subjective; MCQ1 and SUB1 as authored (Set A MCQ1 re-parameterised to stop repeating the teaching case); MCQ2 becomes
  localize-and-correct; MCQ3 becomes construct-the-complete-grid (row, column and corner parity).  Scoring and pass rule are carried over unchanged.
Usage (repo root):  PYTHONPATH=src python tools/research/build_c2_assessment_bank_v2.py [--check]
"""
from __future__ import annotations

import copy
import hashlib
import json
import runpy
import sys
from pathlib import Path

from solo_harness.runtime import parity_grid as pg

ROOT = Path(__file__).resolve().parents[2]
ACTIVE = ROOT / "studies/networks_error_detection_parity_f1/v0.5/11_FIXED_ASSESSMENTS/C2.json"
OUT = ROOT / "src/solo_harness/studies/c2_assessment_bank_v2_candidate.json"
ITEMS = ROOT / "docs/audits/c2/phase4/evidence/propose_assessment_items.py"
KEY_POSITIONS = {"A": {"MCQ1": None, "MCQ2": "C", "MCQ3": "B"}, "B": {"MCQ1": None, "MCQ2": "A", "MCQ3": "D"}, "C": {"MCQ1": None, "MCQ2": "D", "MCQ3": "A"}}
MCQ1_A_POSITIONS = (3, 5)                                                       # replaces the teaching case (2, 5) in Set A only


def arrange(correct_key, texts, order):
    """Place the options so that the correct one sits at ``correct_key``; ``order`` lists the other option keys."""
    letters = "ABCD"
    others = [k for k in order if k != "correct"]
    slots, it = {}, iter(others)
    for letter in letters:
        slots[letter] = "correct" if letter == correct_key else next(it)
    return [{"id": letter, "text": texts[slots[letter]]} for letter in letters], slots


def build(active: dict, items: dict) -> dict:
    bank = copy.deepcopy(active)
    bank["schema_version"] = "ekagra.c2.fixed_assessment_bank.v2"
    bank["status"] = "CANDIDATE__INACTIVE__NOT_LOADABLE_BY_THE_CURRENT_VALIDATOR__AWAITING_OWNER_APPROVAL"
    bank["bank_version"] = "C2_BANK_V2"
    bank["supersedes"] = {"schema_version": active["schema_version"], "file": "11_FIXED_ASSESSMENTS/C2.json",
                          "sha256": hashlib.sha256(ACTIVE.read_bytes()).hexdigest()}
    bank["blueprint"]["slots"] = [
        {"slot": "MCQ1", "role": "single_parity_even_flip_limitation", "subsections": ["C2.1"], "evidence": active["blueprint"]["slots"][0]["evidence"]},
        {"slot": "MCQ2", "role": "single_cell_localization_and_correction", "subsections": ["C2.3"],
         "evidence": "Identify the failed row and column of a received grid, locate the cell at their intersection under the exactly-one-flipped-cell assumption, and choose the correct receiver action."},
        {"slot": "MCQ3", "role": "parity_grid_construction", "subsections": ["C2.2"],
         "evidence": "Construct the complete transmitted grid: row-checking bits, column-checking bits and the shared corner bit, under even parity."},
        active["blueprint"]["slots"][3]]
    bank["blueprint"]["c2_3_o05_decision"] = ("C2.3.O05 (the exactly-one-error assumption) is NOT a scored item in this version: the bank's scope list excludes claims about "
                                              "what one failed row and column prove, and the objective is relational (R-lean). MCQ2 states the assumption as a premise.")
    for sid in "ABC":
        record = bank["sets"][sid]
        record["set_id"] = f"C2B2-SET-{sid}"
        record["bank_version"] = "C2_BANK_V2"
        item = items[sid]
        # ---- MCQ1: only Set A changes (positions 2 and 5 -> 3 and 5); the option text and key are unchanged
        if sid == "A":
            mcq1 = record["public"]["mcqs"][0]
            assert "positions 2 and 5" in mcq1["stem"]
            mcq1["stem"] = mcq1["stem"].replace("positions 2 and 5", f"positions {MCQ1_A_POSITIONS[0]} and {MCQ1_A_POSITIONS[1]}")
            oracle = record["private"]["mcqs"][0]["oracle"]
            frame = [int(x) for x in oracle["valid_complete_frame"]]
            for position in MCQ1_A_POSITIONS:
                frame[position - 1] ^= 1
            assert sum(frame) % 2 == 0                                               # two flips preserve the even-parity condition (the keyed answer)
            oracle.update(flipped_positions_1_based=list(MCQ1_A_POSITIONS), received_frame="".join(map(str, frame)), received_ones=sum(frame), result="PASS")
        # ---- MCQ2: localize and correct
        received = pg.parse_grid(item["received_grid"])
        opts, slots = arrange(KEY_POSITIONS[sid]["MCQ2"], item["localization"], ["correct", "adjacent_row", "adjacent_column", "right_cell_wrong_action"])
        feedback = {"correct": "Correct: the failed row and failed column intersect at the flipped cell (under the exactly-one-flip assumption); reversing that bit restores a valid grid.",
                    "adjacent_row": "The failed column is right, but check which row fails.", "adjacent_column": "The failed row is right, but check which column fails.",
                    "right_cell_wrong_action": "The cell is right, but the parity bits only report the error: the receiver must reverse the bit."}
        record["public"]["mcqs"][1] = {"id": "MCQ2", "stem": "The receiver checks every complete row and every complete column of the received grid below. Exactly one transmitted cell has flipped. "
                                       "Which statement gives the correct cell and the correct next step?", "grid": item["received_grid"], "options": opts}
        chk = pg.check(received)
        record["private"]["mcqs"][1] = {
            "id": "MCQ2", "role": "single_cell_localization_and_correction", "subsection_refs": ["C2.3"],
            "correct_option_id": KEY_POSITIONS[sid]["MCQ2"], "correct_answer": item["localization"]["correct"],
            "oracle": {"valid_grid": item["complete_grid"], "received_grid": item["received_grid"], "flipped_position": item["flipped_cell"],
                       "failed_rows": [f"R{i + 1}" for i in chk["failed_rows"]], "failed_columns": [f"C{j + 1}" for j in chk["failed_cols"]],
                       "received_value_at_flipped_cell": item["received_value_at_cell"], "correction": "reverse 1 to 0",
                       "localization_condition": "The failed row/column intersection identifies the changed cell only under the exactly-one-flipped-cell assumption."},
            "option_feedback": {letter: feedback[slots[letter]] for letter in "ABCD"}}
        # ---- MCQ3: construct the complete grid
        opts3, slots3 = arrange(KEY_POSITIONS[sid]["MCQ3"], item["construction"], ["correct", "corner_inverted", "odd_row_bits", "odd_column_bits"])
        fb3 = {"correct": "Correct: each complete row and column has an even number of 1s, including the checking bits and the shared corner.",
               "corner_inverted": "Check the corner: it must complete both the bottom row and the rightmost column.",
               "odd_row_bits": "A row-checking bit makes the complete row even, not odd.", "odd_column_bits": "A column-checking bit makes the complete column even, not odd."}
        data_text = " / ".join(item["data_grid"])
        record["public"]["mcqs"][2] = {"id": "MCQ3", "stem": f"A sender writes the data bits in two rows ({data_text}), adds a row-checking bit to the end of each row, adds a column-checking bit "
                                       "under each data column, and adds a bottom-right cell that completes both the bottom row and the rightmost column. Every complete row and column "
                                       "must have an even number of 1s. Which complete grid is transmitted?", "options": opts3}
        record["private"]["mcqs"][2] = {
            "id": "MCQ3", "role": "parity_grid_construction", "subsection_refs": ["C2.2"], "correct_option_id": KEY_POSITIONS[sid]["MCQ3"],
            "correct_answer": item["construction"]["correct"],
            "oracle": {"data_grid": item["data_grid"], "complete_grid": item["complete_grid"], "profile": item["profile"]},
            "option_feedback": {letter: fb3[slots3[letter]] for letter in "ABCD"}}
        record["scientific_review"] = {"scope": "C2_only", "status": "candidate_programmatically_verified_requires_independent_human_approval",
                                       "notes": "MCQ2 and MCQ3 were generated and recomputed with the parity module; SUB1 is carried over unchanged. Human review and a pilot calibration are still required."}
    return bank


def main(argv) -> int:
    items = json.loads(__import__("subprocess").run([sys.executable, str(ITEMS)], capture_output=True, text=True, check=True,
                                                    env={"PYTHONPATH": str(ROOT / "src"), "PATH": ""}).stdout)
    text = json.dumps(build(json.loads(ACTIVE.read_text()), items), indent=2, ensure_ascii=False) + "\n"
    if "--check" in argv:
        return 0 if OUT.exists() and OUT.read_text() == text else 1
    OUT.write_text(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
