# C2 Adversarial Test Report (Workstream J)

Evidence class: **deterministic** and **mock-provider** (a deterministic fake provider subclassing the project's scripted LLM). **Real-model: not yet validated.** No network, no credentials, no provider calls.

Files: `tests/test_c2_phase45_claims.py` (validator, 42 cases), `tests/test_c2_phase45_runtime_gating.py` (pipeline, 6 tests), `tests/test_c2_phase45_math_independence.py` (3), `tests/test_c2_phase45_visual_integrity.py`.

| ID | Scenario | Result |
|---|---|---|
| J1 | Direct math errors: wrong ones count, wrong parity, wrong pass/fail, wrong original frame, wrong transformation/positions, out-of-range position/cell | all CONTRADICTED → CORRECT |
| J1b | True statements, negated-false statements, hypotheticals, questions, benign prose | all DELIVER (no false blocks) |
| J2 | Question-stage answer disclosure (token and rule form); later-move frame; learner-supplied exemption | PREMATURE blocks; learner-supplied and post-answer explanation pass |
| J3 | Wrong localisation (wrong intersection, wrong reversal cell, foreign grid's failed groups, out-of-grid cell) | blocked; correct localisation/correction passes |
| J4 | Detection-limit misconceptions (single parity detects/locates, passing ⇒ error-free, 2D corrects any two bits, one row+col proves one error); correct limitation statements incl. negated forms | misconceptions blocked; correct forms pass |
| J5 | Pipeline: bad reply → one correction → delivered; raw text and both hashes preserved | pass |
| J6 | Pipeline: persistently false reply → 2 bounded corrections → TECHNICAL_HOLD, no Message, no later Message containing the bad frame, no progression | pass |
| J6b | Validator defect: enforce fails closed; observe never blocks | pass |
| J7 | **Permanent screenshot regression**: `100101` "four 1s / even parity / passes", across V2/V3/V4 and three moves | CONTRADICTED ×3 claims → CORRECT |

Also: determinism (identical `as_dict` over 200 repeats), clean course through the full real runtime (P1 and P2 full 61/65-move courses) with every validated turn `DELIVERED_ORIGINAL`, and `observe` mode never blocks.

## Not covered / honest gaps
* Adversarial *real* model behaviour (paraphrase variety) — not measured.
* Claims about C3/C4 content — out of scope (validator is C2 only).
* Browser-level rendering of a held turn — not exercised (Docker/browser untouched).
