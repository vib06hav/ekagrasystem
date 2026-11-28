#!/usr/bin/env python
"""Builds ``controlled_c2_contracts_v4.json`` from the preserved V3 file.  Deterministic: V4 = V3 + the Phase 4 changes, nothing else.

V4 is a CANDIDATE.  It is registered but NOT active: new sessions keep binding to V3 until the project owner approves activation, because V4
changes the research intervention (graded hints can add learner turns to P2 moves).  Nothing in V2 or V3 is modified.

Phase 4 changes (all behind V4's ``prompt_policy``):
  1. ``hint_ladder`` on each of the 20 P2 moves: 2-3 progressive hint levels.  An AUTHORED hint is used verbatim (``source: authored``) only
     where Phase 3's review found it is a genuine nudge; the 10 authored hints that state their own answer are NOT delivered and are recorded
     in ``withheld_authored_hint`` with the reason.  Every other level is ``source: derived`` with an educational rationale.
  2. ``prompt_policy.hint_ladder`` (switches ladder delivery on) and ``prompt_policy.question_stage_isolation_profile = "p4"`` (extends the
     question-stage isolation for C2.4-P2-M05 and withholds its two answer-framing objectives).

Usage (repo root):  PYTHONPATH=src python tools/research/build_c2_contract_v4.py [--check]
"""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

STUDIES = Path(__file__).resolve().parents[2] / "src" / "solo_harness" / "studies"
V3_FILE, V4_FILE = STUDIES / "controlled_c2_contracts_v3.json", STUDIES / "controlled_c2_contracts_v4.json"
V3_ID, V4_ID = "EKAGRAAI_CONTROLLED_C2_V3", "EKAGRAAI_CONTROLLED_C2_V4"
A, D = "authored", "derived"

# (level kind, source, text, rationale).  kind: orientation -> reasoning -> structured.  Levels are delivered one per learner turn.
LADDERS: dict[str, dict] = {
    "C2.1-P2-M01": dict(levels=[
        ("orientation", D, "Think about what the receiver actually holds when it runs its check.", "Directs attention to the receiver's evidence without naming the frame."),
        ("reasoning", A, "Look at the full six-bit sequence, not only the five payload bits.", "Authored; a nudge toward the complete frame.")]),
    "C2.1-P2-M02": dict(levels=[
        ("orientation", D, "Think about what the even-parity rule requires of the whole frame, parity bit included.", "Recalls the C1 rule without computing."),
        ("reasoning", A, "Recount the 1s in the complete received frame, including the parity bit.", "Authored; points at the operation to perform."),
        ("structured", D, "Start from the valid frame you saw earlier, change only position 3, and decide whether the number of 1s is still even.", "Makes the steps explicit without stating the count or verdict.")]),
    "C2.1-P2-M03": dict(levels=[
        ("orientation", D, "Compare with the one-flip case you just worked: what did one change do to the count of 1s?", "Builds on the immediately preceding example."),
        ("reasoning", A, "Count the 1s after both changes; consider how changing two bits affects parity.", "Authored."),
        ("structured", D, "Apply the two flips to the valid frame one at a time, counting the 1s after each.", "Step-wise procedure; no result stated.")]),
    "C2.1-P2-M04": dict(
        withheld=("Group the number of flips into odd and even counts rather than focusing only on the resulting number of 1s.", "states the rule the question asks the learner to discover"),
        levels=[
        ("orientation", D, "Put the three cases side by side and look at how many flips each has and what its check result was.", "Frames the comparison without the pattern."),
        ("reasoning", D, "Focus on the number of flips in each case rather than on the resulting number of 1s.", "Derived from the authored hint with the rule removed.")]),
    "C2.1-P2-M05": dict(
        withheld=("A failed overall check reports a violation, not a position.", "is the answer to the question"),
        levels=[
        ("orientation", D, "Compare the two frames: what is the same about their check results, and what is different about where they changed?", "Invites the contrast without concluding."),
        ("reasoning", D, "Think about what information a single pass/fail result carries about the frame as a whole.", "Points at the kind of information, not the conclusion.")]),
    "C2.2-P2-M01": dict(
        withheld=("Try arranging the six data bits into more than one row, with corresponding columns.", "states the answer (the 2D arrangement)"),
        levels=[
        ("orientation", D, "One overall check covers all six bits at once. What would let you test only some of the data?", "Motivates smaller groups."),
        ("reasoning", D, "Think about how you could organise the six data bits so that some of them belong together in smaller groups.", "Narrows to organisation without naming rows and columns.")]),
    "C2.2-P2-M02": dict(levels=[
        ("orientation", D, "Count the 1s in the row first, then decide which bit makes the complete row even.", "Splits the two-step task."),
        ("reasoning", A, "A row with an odd number of 1s needs a 1; a row with an even number needs a 0.", "Authored; states the rule, not the values for these rows.")]),
    "C2.2-P2-M03": dict(levels=[
        ("orientation", D, "Each column is read from top to bottom: count its 1s first.", "Transfers the row method to columns."),
        ("reasoning", A, "Count the 1s in each column and make the complete column contain an even number.", "Authored.")]),
    "C2.2-P2-M04": dict(
        withheld=("The corner belongs to two checking groups: the bottom row and the rightmost column.", "states the answer's key idea"),
        levels=[
        ("orientation", D, "Look at the bottom row and the rightmost column after the parity bits are added: are they already even?", "Prompts a check rather than a statement."),
        ("reasoning", D, "Think about which cell the bottom row and the rightmost column have in common.", "Narrows to the shared cell without stating its role.")]),
    "C2.2-P2-M05": dict(levels=[
        ("orientation", D, "A receiver checks every complete row and every complete column, including the checking-bit ones.", "Restates the checking scope."),
        ("reasoning", A, "Trace the changed cell's row and column, then check the remaining groups rather than assuming they fail.", "Authored."),
        ("structured", D, "Go through the seven groups one at a time and ask whether the changed cell is inside each.", "Systematic procedure; no outcome stated.")]),
    "C2.3-P2-M01": dict(
        withheld=("Think about the row and column that contain the changed cell.", "states the answer (the row and column)"),
        levels=[
        ("orientation", D, "Think about which checks the receiver runs, and which of them include any given cell.", "Directs attention to group membership."),
        ("reasoning", D, "Pick one cell and list every complete group it sits in.", "Concrete procedure; no cell is named.")]),
    "C2.3-P2-M02": dict(levels=[
        ("orientation", D, "The receiver runs the same even-parity check on each complete row and each complete column.", "Recalls the check."),
        ("reasoning", A, "Count the 1s in each complete row, then in each complete column, including the checking-bit row and column.", "Authored."),
        ("structured", D, "A complete group fails when its number of 1s is odd.", "States the failure criterion, not which group fails.")]),
    "C2.3-P2-M03": dict(levels=[
        ("orientation", D, "Think of a grid position as a pair: which row, and which column?", "Frames the coordinate."),
        ("reasoning", A, "Use the row label and column label together to identify one grid position.", "Authored.")]),
    "C2.3-P2-M04": dict(
        withheld=("A bit flip changes 0 to 1 or 1 to 0; reverse the received value.", "states the answer (reverse the value)"),
        levels=[
        ("orientation", D, "The receiver now believes this one cell changed in transit. What does 'changed' mean for a single bit?", "Connects the assumption to the action."),
        ("reasoning", D, "Think about how to undo a change to a single bit, then recheck the groups.", "Points at undoing and verifying; the value is not given.")]),
    "C2.3-P2-M05": dict(
        withheld=("Separate the assumption used in this worked example from what the receiver can conclude from the checks alone.", "states the distinction the question tests"),
        levels=[
        ("orientation", D, "Think about the situation at the start of C2.3, before the receiver ran any checks.", "Points to where the premise was set without stating it."),
        ("reasoning", D, "Ask what information the receiver actually has, and what extra information the example gave it so that a single cell could be named.", "Contrasts the receiver's evidence with the example's premise; the premise itself is not stated.")]),
    "C2.4-P2-M01": dict(
        withheld=("Think about whether two flips change an even number of bits relative to the original valid frame.", "gives the reasoning that leads straight to the answer"),
        levels=[
        ("orientation", D, "Think back to how changing one bit affects the overall parity. What happens when more than one bit changes?", "Recalls prior learning as a question; no verdict (owner-approved wording, Phase 4.2)."),
        ("reasoning", D, "Consider what two changes do to the count of 1s in the whole frame.", "Applies the rule to two flips; no verdict.")]),
    "C2.4-P2-M02": dict(levels=[
        ("orientation", D, "Decide which groups contain a flipped cell, and how many flipped cells each of those groups contains.", "Frames the analysis."),
        ("reasoning", A, "Check the number of flips within row 1, then inspect each of the two columns separately.", "Authored.")]),
    "C2.4-P2-M03": dict(
        withheld=("Each affected row contains one flip, while column 1 contains both flips.", "states the per-group counts, i.e. the answer"),
        levels=[
        ("orientation", D, "Decide which groups contain a flipped cell, and how many flipped cells each of those groups contains.", "Same frame as M02, keeping the analysis consistent."),
        ("reasoning", D, "For each group, the check depends on whether the number of flipped cells inside it is odd or even.", "States the governing principle, not the counts.")]),
    "C2.4-P2-M04": dict(levels=[
        ("orientation", D, "Look at where each flipped cell sits: do the two cells share a row or a column?", "Frames the arrangement."),
        ("reasoning", A, "The two changed cells are in different rows and different columns; trace each cell's row and column.", "Authored.")]),
    "C2.4-P2-M05": dict(
        withheld=("Separate noticing that an error exists from identifying and correcting both changed positions.", "states the distinction that is the answer"),
        levels=[
        ("orientation", D, "Think back over the three cases: in each one, did at least one check fail?", "Elicits the detection half as a recall question."),
        ("reasoning", D, "Compare the different arrangements that produced the same failed groups. What does that tell you about the information available to the receiver?", "Elicits the localization half as a question, not a statement (owner-approved wording, Phase 4.2).")]),
}
POLICY = {"hint_ladder": True, "question_stage_isolation_profile": "p4", "exact_case_selection": True, "prerequisite_demonstrations": True, "sequenced_condition": True, "display_facts": True}

# --------------------------------------------------------------------------------------------------------------------------- Phase 4.1 text
DEMO = ("The same four failed groups would also appear if R1C2 and R2C1 had flipped instead, so the failed checks show that corruption happened "
        "but not which two cells changed.")
ASSUMPTION = "The receiver sees only which groups failed, not how many cells flipped."
P2_M05_C24_ASK = ("Looking back at the same-row, same-column and different-row/different-column cases: what does full 2D parity guarantee when two "
                  "cells flip, and what can the failed checks alone not tell you?")
P2_M05_C23_ASK = "The failed row and column pointed to R2C3, but what did we have to assume about how many cells flipped for that to be right?"
# (move id, field, text to find, replacement) : exact, asserted.  `None` for the find text means replace the whole field.
EDITS = [
    # C2.3: the assumption is demonstrated (in every pedagogy) before it is asked about
    ("C2.3-P1-M03", "exact_delivery", "check-bit cell.", "check-bit cell. " + ASSUMPTION),
    ("C2.3-P2-M03", "exact_delivery", "assumption. The possible position", "assumption. " + ASSUMPTION + " The possible position"),
    ("C2.3-P3-M03", "exact_delivery", "check-bit cells are included.", "check-bit cells are included. " + ASSUMPTION),
    ("C2.3-P2-M05", "exact_delivery", "Do one failed row and one failed column, by themselves, prove that exactly one transmitted bit changed?", P2_M05_C23_ASK),
    # C2.4: the non-uniqueness of the failed groups is demonstrated at the different-rows case, before the consolidation move
    ("C2.4-P1-M04", "exact_delivery", "The corruption is detected.", "The corruption is detected. " + DEMO),
    ("C2.4-P1-M04", "source_instructional_action", "different rows and different columns.", "different rows and different columns, including that the same failed groups also fit a different pair of cells."),
    ("C2.4-P1-M04", "completion_evidence", "outcomes correct.", "outcomes correct; the other pair that fits the same four failed groups is stated."),
    ("C2.4-P2-M04", "exact_delivery", "The two-bit corruption is detected.", "The two-bit corruption is detected. Then show that " + DEMO[0].lower() + DEMO[1:]),
    ("C2.4-P2-M04", "completion_evidence", "four failed groups for distributed two-flip positions;", "four failed groups for distributed two-flip positions, and that the same groups also fit another pair of cells;"),
    ("C2.4-P3-M03", "exact_delivery", "this case is also detected.", "this case is also detected. " + DEMO),
    ("C2.4-P3-M03", "completion_evidence", "Four failed checks correctly identified.", "Four failed checks correctly identified, and the other pair that fits them stated."),
    # the three dense moves: same mathematics, ordered
    ("C2.4-P1-M05", "exact_delivery", None,
     "Three points, in order. One: any two distinct cells are in the same row, the same column, or different rows and columns, so these three arrangements "
     "cover every pair. Two: each arrangement fails at least one check, so full 2D parity detects every two-bit pattern, while single parity misses every "
     "two-flip pattern. Three: as the previous case showed, the same failed groups can fit another pair, so detection does not give unique localization or "
     "correction of both cells, unlike one-bit correction in C2.3. Deeper analysis is left to C3."),
    ("C2.4-P1-M05", "source_instructional_action", None,
     "Consolidate in three ordered steps: the three exhaustive arrangements, the detection guarantee with the single-parity contrast, and why detection "
     "does not give unique localization or correction; then contrast with conditional one-bit correction. Use the summary table; add no new example."),
    ("C2.4-P1-M05", "completion_evidence", None,
     "Three arrangements, detection guarantee, single-parity contrast, non-unique localization and the conditional one-bit contrast stated correctly and in order, without a C3-level causal proof."),
    ("C2.4-P2-M05", "exact_delivery", None,
     "Ask: “" + P2_M05_C24_ASK + "” Hint: “Separate noticing that an error exists from identifying and correcting both changed positions.” "
     "Fallback: Take the points in order. First, any two distinct cells are in the same row, the same column, or different rows and columns, so these cases "
     "cover every pair. Second, each case fails at least one group, so full 2D parity detects every two-bit pattern, whereas single parity misses every two-flip "
     "pattern. Third, as the previous case showed, the same failed groups can fit another pair, so detection does not guarantee unique localization or "
     "correction of both changed cells. Contrast with conditional single-bit correction; the deeper causal derivation is left to C3. Continue regardless of "
     "the response; do not use correctness to gate progression."),
    ("C2.4-P2-M05", "source_instructional_action", None,
     "Guide a look back over the three demonstrated cases and distinguish what 2D parity guarantees (detection) from what the failed checks alone cannot tell (which two cells changed)."),
    ("C2.4-P2-M05", "completion_evidence", None,
     "One learner response opportunity plus correct Tutor explanation, in order, of the exhaustive positional cases, the two-bit detection guarantee, and the non-unique localization already demonstrated in the previous case; hint only if needed."),
    ("C2.4-P3-M04", "exact_delivery", None,
     "Same row: that row passes and two columns fail. Same column: that column passes and two rows fail. Different rows and columns: two rows and two "
     "columns fail. Every pair of distinct cells fits exactly one arrangement, and each fails at least one check, so full 2D parity detects every two-bit "
     "pattern; single parity misses every two-flip pattern. State this at C2's level, without the causal proof reserved for C3."),
    ("C2.4-P3-M04", "source_instructional_action", None,
     "Compare the three demonstrated arrangements side by side, in order, to state the two-bit detection guarantee, without a unified causal proof."),
    ("C2.4-P3-M04", "completion_evidence", None,
     "The outcome of each arrangement stated correctly, and the guarantee supported at C2's level."),
]


def build(v3: dict) -> dict:
    v4 = copy.deepcopy(v3)
    assert v4["contract_id"] == V3_ID
    seen = set()
    for cell in v4["subsections"].values():
        for move in cell["moves_by_pedagogy"]["P2"]:
            spec = LADDERS[move["id"]]
            seen.add(move["id"])
            authored = move["exact_delivery"].split("Hint", 1)[1].split("Fallback", 1)[0].split("Follow through", 1)[0]
            for kind, source, text, _ in spec["levels"]:
                if source == A:
                    assert text in authored, (move["id"], text)                                  # authored levels are verbatim
            if "withheld" in spec:
                assert spec["withheld"][0] in authored, move["id"]
            move["hint_ladder"] = {
                "levels": [{"level": i, "kind": kind, "source": source, "text": text, "rationale": why}
                           for i, (kind, source, text, why) in enumerate(spec["levels"], 1)],
                **({"withheld_authored_hint": {"text": spec["withheld"][0], "reason": spec["withheld"][1]}} if "withheld" in spec else {})}
    assert seen == set(LADDERS) and len(seen) == 20
    moves = {m["id"]: m for cell in v4["subsections"].values() for ped in cell["moves_by_pedagogy"].values() for m in ped}
    changed = []
    for move_id, field, find, new in EDITS:
        old = moves[move_id][field]
        if find is None:
            moves[move_id][field] = new
        else:
            assert old.count(find) == 1, (move_id, field, find)
            moves[move_id][field] = old.replace(find, new)
        changed.append(f"{move_id}.{field}")
    # the different-rows case is shown to fit another pair BEFORE the consolidation move asks about it (computed, not typed)
    from solo_harness.runtime import parity_grid as pg
    full = pg.parse_grid(v4["fixed_cases"]["C2.4"]["initial_grid"])
    case = next(c for c in v4["fixed_cases"]["C2.4"]["two_bit_cases"] if c["name"] == "different_rows_and_columns")
    cells = [(int(x[1]) - 1, int(x[3]) - 1) for x in case["flipped_positions"]]
    pattern = pg.syndrome(pg.flip(full, cells))
    others = [pair for pair in pg.two_flip_analysis(full)["patterns"][pattern] if set(pair) != set(cells)]
    assert len(others) == 1 and {pg.label(c) for c in others[0]} == {"R1C2", "R2C1"}                  # the text above names exactly this pair
    v4["fixed_cases"]["C2.4"]["non_uniqueness_demo"] = {
        "case": case["name"], "flipped_positions": case["flipped_positions"],
        "observed_failed_groups": case["failed_rows"] + case["failed_columns"], "also_produced_by": [pg.label(c) for c in others[0]],
        "statement": "The same failed groups also fit this other pair of cells, so the checks do not by themselves tell which two cells changed."}
    # Phase 4.3 (O-3): C2.3-M01 must not give the Tutor/Judge the row/column INTERSECTION method; that is taught at M03.  The full ``condition``
    # (assumption + method) stays for M03-M05.  M01 gets only the exactly-one-flip assumption (C2.3.O01), selected by prompt_policy.sequenced_condition.
    assert "intersection" in v4["fixed_cases"]["C2.3"]["condition"]
    v4["fixed_cases"]["C2.3"]["exactly_one_flip_assumption"] = "Exactly one transmitted cell has flipped."
    v4["v4_text_changes"] = changed
    v4["contract_id"] = V4_ID
    v4["supersedes"] = V3_ID
    v4["status"] = "CANDIDATE_NOT_ACTIVE_PENDING_OWNER_APPROVAL"
    v4["prompt_policy"] = {**v4.get("prompt_policy", {}), **POLICY}
    v4["v4_changes"] = ["hint_ladder on the 20 P2 moves (Phase 4, C2-022)",
                        "prompt_policy.hint_ladder and question_stage_isolation_profile=p4 (C2.4-P2-M05 evidence and objectives)",
                        "Phase 4.1: exact_case_selection (C2-026, C2-029), prerequisite_demonstrations (non-uniqueness shown at C2.4-M04 / P3-M03; assumption shown at C2.3-M03)",
                        "Phase 4.1: ordered rewrites of C2.4-P1-M05, C2.4-P2-M05, C2.4-P3-M04; reframed questions of C2.3-P2-M05 and C2.4-P2-M05",
                        "Phase 4.2: C2.3-P2-M02 facts trimmed (EXACT_FIELDS in the prompt builder); two owner-approved hint wordings",
                        "Phase 4.4 (O-1): prompt_policy.display_facts - C2.3-P3-M01 facts add the received grid and the changed cell the move displays; C2.3-P1/P3-M04 facts add the corrected cell",
                        "Phase 4.3 (O-3): prompt_policy.sequenced_condition - C2.3-M01 facts carry only the exactly-one-flip assumption, not the row/column intersection method"]
    return v4


def main(argv) -> int:
    v4 = build(json.loads(V3_FILE.read_text(encoding="utf-8")))
    text = json.dumps(v4, indent=2, ensure_ascii=False) + "\n"
    if "--check" in argv:
        return 0 if V4_FILE.read_text(encoding="utf-8") == text else 1
    V4_FILE.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
