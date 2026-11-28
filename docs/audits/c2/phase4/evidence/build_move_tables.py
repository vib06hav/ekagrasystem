"""Phase 4 evidence: builds the 60-move SOLO / pedagogical-completeness tables from the live V3 contract (read-only).
Run:  PYTHONPATH=src python docs/audits/c2/phase4/evidence/build_move_tables.py > move_tables.md"""
import re
from solo_harness.runtime.controlled_executor import contract
V3, V4 = "EKAGRAAI_CONTROLLED_C2_V3", "EKAGRAAI_CONTROLLED_C2_V4"
# Intended SOLO level of each objective's operation (judgement; the locked target for C2 is Unistructural -> Multistructural).
LEVEL = {"C2.1.O01": "U", "C2.1.O02": "U→M", "C2.1.O03": "U", "C2.1.O04": "M", "C2.1.O05": "M",
         "C2.2.O01": "U", "C2.2.O02": "U", "C2.2.O03": "M", "C2.2.O04": "M (R-lean)", "C2.2.O05": "M", "C2.2.O06": "M",
         "C2.3.O01": "U", "C2.3.O02": "M", "C2.3.O03": "R-lean", "C2.3.O04": "U", "C2.3.O05": "R-lean", "C2.3.O06": "R-lean",
         "C2.4.O01": "U", "C2.4.O02": "M", "C2.4.O03": "U→M", "C2.4.O04": "R-lean", "C2.4.O05": "R-lean", "C2.4.O06": "R-lean"}
RANK = {"U": 1, "U→M": 2, "M": 3, "M (R-lean)": 4, "R-lean": 5}
DEMAND = {"P1": "observe a worked example (no learner response)", "P2": "produce one response, then explanation", "P3": "observe a matched contrast (no learner response)"}
ASSESSED = {"C2.1.O02", "C2.2.O06", "C2.3.O02", "C2.4.O01", "C2.4.O02", "C2.4.O04", "C2.4.O05"}
v3, v4 = contract("C2", V3), contract("C2", V4)
CONSOLIDATION = {"C2.1-P1-M05", "C2.1-P2-M05", "C2.2-P1-M04", "C2.2-P2-M04", "C2.4-P1-M05", "C2.4-P2-M05", "C2.4-P3-M04"}   # the audit's seven
RESTRUCTURED = {"C2.1-P1-M05", "C2.1-P2-M05", "C2.1-P3-M05", "C2.2-P1-M04", "C2.2-P2-M04"}                                # the five with steps panels
CONTRAST = {"C2.1-P3-M02", "C2.2-P3-M01", "C2.2-P3-M02", "C2.2-P3-M03", "C2.2-P3-M04", "C2.3-P3-M01", "C2.3-P3-M03", "C2.3-P3-M04", "C2.4-P3-M02", "C2.4-P3-M03", "C2.4-P3-M04"}
RESTORED = {"C2.1-P2-M02", "C2.2-P2-M02", "C2.3-P2-M02", "C2.4-P2-M02"}
from solo_harness.runtime.c2_answer_isolation import affected_moves
ISOLATED = set(affected_moves())
print("| Move | Objectives | Highest intended SOLO | Actual learner demand | Words | Tags | Hint (V3 → V4) | Gap / note |\n|---|---|---|---|---|---|---|---|")
for sub, cell in v3["subsections"].items():
    for ped in ("P1", "P2", "P3"):
        for m in cell["moves_by_pedagogy"][ped]:
            refs = m["required_content_refs"]
            top = max((LEVEL[r] for r in refs), key=lambda l: RANK[l])
            words = len(m["exact_delivery"].split())
            tags = [t for t, s in (("dense", CONSOLIDATION), ("restructured", RESTRUCTURED), ("P3-contrast", CONTRAST), ("isolated", ISOLATED), ("restored-Q", RESTORED)) if m["id"] in s]
            hint = "—"
            if ped == "P2":
                ladder = next(x for x in v4["subsections"][sub]["moves_by_pedagogy"]["P2"] if x["id"] == m["id"])["hint_ladder"]
                authored = bool(re.search(r"Hint", m["exact_delivery"]))
                hint = f"1 authored{' (answer-giving)' if 'withheld_authored_hint' in ladder else ''} → {len(ladder['levels'])}-level ladder"
            notes = []
            if ped == "P2" and RANK[top] >= 4:
                notes.append("asks an R-lean objective of a novice before it is shown" if m["id"] in ("C2.3-P2-M05", "C2.4-P2-M05") else "R-lean objective at top of U→M")
            if ped != "P2" and RANK[top] >= 5:
                notes.append("R-lean content delivered receptively")
            if any(r not in ASSESSED for r in refs) and ped == "P2" and RANK[top] >= 3:
                notes.append("practised, not assessed")
            print(f"| {m['id']} | {', '.join(r.split('.')[-1] for r in refs)} | {top} | {DEMAND[ped]} | {words} | {', '.join(tags) or '—'} | {hint} | {'; '.join(notes) or '—'} |")
