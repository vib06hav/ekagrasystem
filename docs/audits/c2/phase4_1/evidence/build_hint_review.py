"""Phase 4.1 evidence: renders the 44-hint content review table from the V4 contract plus the reviewer's annotations (read-only).
Run:  PYTHONPATH=src python docs/audits/c2/phase4_1/evidence/build_hint_review.py"""
from solo_harness.runtime.controlled_executor import contract
V4 = "EKAGRAAI_CONTROLLED_C2_V4"
DEMAND = {"orientation": "recall / orient", "reasoning": "apply / analyse", "structured": "follow a procedure"}
# (move, level) -> (leakage risk, note).  Everything not listed: Low, no note.
NOTES = {
    ("C2.1-P2-M01", 2): ("Moderate", "Authored. 'six-bit' tells the learner the parity bit belongs to the frame, which is most of the answer; kept because it is the owner-approved authored hint."),
    ("C2.1-P2-M04", 2): ("Moderate", "Names the variable to attend to (number of flips), not the odd/even pattern. The authored hint (which states the pattern) is withheld."),
    ("C2.1-P2-M05", 2): ("Moderate", "'as a whole' leans toward the answer (no position); framed as what the result *carries*, so the learner still has to conclude."),
    ("C2.2-P2-M02", 2): ("Moderate", "Authored. States the rule, not the values for rows 101 and 010."),
    ("C2.2-P2-M04", 2): ("Moderate", "Points at the shared cell. Weaker than the withheld authored hint (which states the corner is in two groups) but still near the answer; last level."),
    ("C2.3-P2-M04", 2): ("Moderate", "'undo a change' implies reversal; the value (1 → 0) is not given. The authored hint (which says 'reverse the received value') is withheld."),
    ("C2.3-P2-M05", 2): ("Moderate", "Implies the example supplied extra information (the assumption) without stating it. Rewritten in Phase 4.1 for the reframed question."),
    ("C2.4-P2-M01", 1): ("Moderate", "Recalls the C2.1 rule (odd flips fail) as a question; two flips are then the learner's inference."),
    ("C2.4-P2-M03", 2): ("Moderate", "States the principle (odd/even flips per group), not the per-group counts. The authored hint (which states the counts) is withheld."),
}
SAME_AS_PREVIOUS = {("C2.4-P2-M03", 1): "Deliberately identical to C2.4-P2-M02 L1 (the same analysis frame across the three arrangements)."}
rows = []
v4 = contract("C2", V4)
for sub, cell in v4["subsections"].items():
    legend = cell["content_reference_legend"]
    for m in cell["moves_by_pedagogy"]["P2"]:
        refs = ", ".join(r.split(".")[-1] for r in m["required_content_refs"])
        prev = None
        for lv in m["hint_ladder"]["levels"]:
            risk, note = NOTES.get((m["id"], lv["level"]), ("Low", ""))
            note = (SAME_AS_PREVIOUS.get((m["id"], lv["level"]), "") + " " + note).strip()
            rel = "—" if prev is None else ("builds on L%d: narrows from orientation to what to examine" % prev if lv["kind"] == "reasoning" else "builds on L%d: makes the procedure explicit, states no result" % prev)
            source = "Authored (verbatim)" if lv["source"] == "authored" else "**New**"
            status = "Approved by owner (authored)" if lv["source"] == "authored" else "Reviewed — proposed, awaiting owner sign-off"
            rows.append(f"| {m['id']} | L{lv['level']} | {lv['text']} | {source} | {refs} | Correct | {DEMAND[lv['kind']]} | {risk} | {rel} | {status}{' — ' + note if note else ''} |")
            prev = lv["level"]
print("| Move | Level | Wording | Source | Objectives | Mathematical correctness | Cognitive demand | Leakage risk | Relation to previous | Approval status / note |\n|---|---|---|---|---|---|---|---|---|---|")
print("\n".join(rows))
print(f"\nRows: {len(rows)}")
