# Expert Review Coordination (Objective A)

**Status: ready to execute. NO review has been performed. No reviewer exists in any file in this repository.** Labels: [SRC] source inspection · [AUTO] automated check · [HUMAN] needs a human · [OWNER] needs your decision.

## 1. Existing material inspected (and what was missing)
| Path | What it is | Gap against this phase's requirements |
|---|---|---|
| `docs/audits/c2/phase4_6/EXPERT_CONTENT_REVIEW_PROTOCOL.md` (212 lines) | Per-move table with MC/CA/SQ ratings and a free comment, cover sheet, criteria MC/CA/AL/SQ/EQ/TM/SF | No per-move **decision** (approved / minor / revision / critical / N/A); no field for **evidence** behind a revision; nothing on **visuals as built**; no "achieves its objective?", "introduced too early?", "missing concept?"; no tracking of findings/resolution/final decision |
| `tools/research/build_c2_review_package.py` | Generator of that package | Same |
Kept as background reading for reviewers. Superseded for execution by the files below (generated, blank): `docs/audits/c2/phase4_7/materials/`, produced by `PYTHONPATH=src python tools/research/build_c2_phase47_materials.py --out docs/audits/c2/phase4_7/materials`.

## 2. What is reviewed
* **All 60 moves × 4 subsections** of the candidate **V4** contract `EKAGRAAI_CONTROLLED_C2_V4` (canonical SHA-256 `75765cdffb847479b2ed619092dfc802e77d2a324773b7acaa43afdc5d5a2a53`; file SHA-256 `dfb9dc34…8153`). [SRC]
* **V3 is a research condition too** (configurations A and B). V3 is immutable and has 11 registered historical content defects (CI-IMM-001..012, `tools/research/c2_known_immutable.json`). Reviewing only V4 would leave half of the comparison unreviewed. Minimum: reviewers also receive `materials/v3_vs_v4_move_text_differences.csv` (the **10** moves whose text differs) and the defect register, and record a verdict on whether V3's registered defects are acceptable *as disclosed limitations*. A full V3 review is [OWNER] decision D1 (recommended if V3 remains a pilot arm).
* **What the reviewer actually sees:** the authored *specification* (`exact_delivery`), the objectives (id + text), and the **visual as built** (frame/grid values, flagged cells, failed groups, and the learner-visible note lines the visual itself prints). The learner never reads the specification verbatim: the Tutor rewrites it (the authored delivery text is not even sent to the Tutor — only the action, delivery requirement, objective wording and facts). A second review of **recorded Tutor transcripts** is therefore required after the real-model rehearsal; this review cannot certify delivered conversations. [SRC]
* Rendered visuals: reviewers should also look at the real rendering. Static text cannot show layout, colour or legibility. Engineering step (not done here): run an **isolated** app build (never the Docker 18090 service) with the scripted tutor (`tools/research/c2_scripted_tutor_stub.py`) and capture screens (`tools/research/capture_c2_phase42_screens.py` exists; not run in this phase).

## 3. Reviewer panel and independence [OWNER]
* **Two independent subject-matter reviewers** (error detection / coding theory or networking instruction, ideally one who teaches it to novices) + **one adjudicator** who has not reviewed the moves under dispute. No project author as a reviewer of their own text.
* Independence rules: no communication about findings until both sheets are submitted; each declares conflicts (financial, supervisory, co-authorship); reviewers are identified in all files by a **pseudonymous ID** (`R-01…`); the ID→person key is held **outside this repository** by the coordinator.
* Real names, emails or institutions must not be committed. The tracking CSVs live under `docs/`; they are **not read by the research export** (`research_export.py` only reads database tables) [SRC], but anything committed to git is visible to everyone with the repository — keep identities out.

## 4. Review procedure
1. Coordinator freezes the artefact: record `contract_sha256` (already written into every row of `final_decisions.csv`). **Any change to V4 after review invalidates the review for the changed moves.**
2. Send each reviewer: `materials/expert_review_per_move.csv` (60 rows), the 4.6 protocol (background), the objective legend (included per row), the V3-vs-V4 diff CSV, the fixed-case facts (position convention: bits 1–6 left→right, even parity; cells `R<row>C<col>`, 1-based; valid grid `1010/0101/1111`), and the stimulus for visuals (screens when available).
3. Each reviewer fills **one row per move**: decision + the six Y/N checks + objective-achieved + too-early + missing-concept, and for **every decision other than "Approved"/"Not applicable" must give evidence and rationale** (a rule the sheet states and the coordinator enforces: a row with "Requires revision"/"Critical defect" and an empty evidence/rationale cell is returned to the reviewer, not accepted).
4. Reviewers also answer the subsection-level questions in §6.
5. Coordinator merges into `findings_log.csv`; `final_decisions.csv` per move; adjudication as in §7.

## 5. Decision vocabulary (use exactly)
| Decision | Meaning | Needs evidence + rationale? |
|---|---|---|
| Approved | Correct, clear, appropriately sequenced; no change wanted | no |
| Approved with minor suggestions | Acceptable as is; optional wording/clarity improvements | yes (what and why) |
| Requires revision | Not acceptable for a pilot until changed (unclear, misleading by omission, example weak, concept too early/late) | **yes** |
| Critical defect | Teaches something **false**, contradicts an assessment key or another move, or makes the move unusable | **yes** (with a worked check) |
| Not applicable | The reviewer is not qualified for / does not review this element (e.g. visuals) | reason |
Severity column: none / minor / major / critical. Critical defect ⇒ severity critical ⇒ blocks approval.

## 6. Dimensions (map to sheet columns)
Mathematical correctness (every number, frame, grid, claim — recompute them) · conceptual accuracy (no overstated guarantee; "exactly-one-error" assumption present where needed) · assumptions/limitations stated · logical sequencing (nothing used before introduced; **introduced too early?**) · example quality (clear, minimal, not misleading; **not reused as an assessment item** — see ASSESSMENT_EXPOSURE_ANALYSIS.md) · **visual** (does the diagram show what the text claims; legible; learner-visible note lines consistent) · does the move **achieve its stated learning objective** (Y/Partly/N) · **missing prerequisite or concept**.
Subsection-level: is a necessary concept absent anywhere in the five moves? is any concept introduced before its prerequisite? do P1, P2 and P3 deliver *equivalent content* (a P3 with less content than P1 confounds the pedagogy comparison)?

## 7. Disagreement and adjudication
* Per move, decisions "agree" if identical, or if one is Approved and the other Approved-with-minor-suggestions. Any other pair is a disagreement.
* Any **Critical defect** by either reviewer is adjudicated regardless of the other's decision.
* Adjudicator reads both rationales **and recomputes** any disputed arithmetic; decision + reason recorded in `findings_log.csv` (`resolution`, `resolved_by(role)`).
* Unresolvable items are escalated to [OWNER] and stay **open**; they are never averaged.

## 8. Tracking (blank templates in `materials/`)
`reviewer_register.csv` (ID, role, expertise summary, conflicts, moves assigned, dates, status) · `findings_log.csv` (finding id, reviewer, move, dimension, severity, description, evidence, proposed change, owner triage, resolution, resolved-by role, date, status) · `final_decisions.csv` (per move: A, B, agreed, adjudicated decision, open criticals, content hash, final status).

## 9. Proposed closure criteria for "expert content approval" [OWNER to ratify]
All 60 moves have two independent decisions and a final status; **zero open critical defects**; every "Requires revision" is either resolved in a new V4 revision (which then needs re-review of the changed moves) or accepted by the owner as a documented limitation; V3 disclosure verdict recorded; subsection-level questions answered; the content hash in `final_decisions.csv` equals the version intended for the pilot.

## 10. Machine support already available [AUTO]
`tests/test_c2_phase47_tools.py::test_materials_generator_produces_complete_blank_instruments` asserts the package is complete (60 move rows, 4 subsections, blank reviewer/decision fields, visuals with learner-visible notes included).

## 11. Not claimed
No claim that content is approved, that any move is correct beyond the automated arithmetic/content audits of earlier phases, or that review will pass.
