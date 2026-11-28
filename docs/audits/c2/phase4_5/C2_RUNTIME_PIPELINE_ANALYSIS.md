# C2 Runtime Pipeline Analysis (Workstream A)

Evidence class: **deterministic** (code reading, confirmed by tests that exercise each hop).

## Lifecycle of one C2 Tutor message
1. `AIExecutionRuntime.reserve_tutor` (`runtime/ai.py`): resolves the active move from the session's *bound* contract, builds the prompt (`controlled_unified_prompts.tutor_prompt`), and stores an `LLMCall` (status `STARTED`) whose `request_payload["audit"]` carries `pilot_move_id`, `pilot_contract_sha256`, `pilot_response_mode`.
2. `execute`: sends to the provider (3 transport retries), then `_enforce_tutor_word_cap` (C1 only), **then (new) `_enforce_claim_validation`**, then persists `raw_response_text` and sets status `RECEIVED`.
3. `_finalize_received`: parses `V051TutorOutput` (`learner_message`, `ready_for_judge`), checks the stale-response guard (move id / index / contract hash), creates the `Message` (with `instructional_trace`), attaches the server-built visual, and reserves the Conversation Judge if `ready_for_judge`.
4. `web.py` renders `Message.content_text` and *only* `trace["pilot_visual"]` (via `controlled_c11_visual.html` → `parity_grid.html`). No other trace key reaches the learner.

## What the Tutor is given vs. what it can say
The Tutor/Judge prompts contain the move's action text, objectives, the visual descriptor and `_selected_facts`. The authored `exact_delivery` text is **not** sent. Therefore every number in a generated message is model-produced and, before Phase 4.5, was never checked against anything.

## Narrowest reliable validation point
Between the provider response and `RECEIVED`/`Message` creation, inside `execute`, because:
* the original provider text can still be preserved (it is, in `request_payload["claim_validation"]`);
* a bounded correction can reuse the same pinned request (`request.messages + feedback`) exactly like the existing word-cap rewrite;
* nothing has been persisted as a `Message`, so a failure cannot advance progression or reach the learner;
* one central service (`runtime/tutor_claims.py`) is called from a single place — no duplicated logic in `web.py`, the engine or templates.

## Facts that decide correctness (all server-side)
Session pin (`Session.runtime_config_snapshot["research_selection"]`) → per-row ledger `controlled_executor.contract_id` → contract `fixed_cases` + the move's own text. Evidence is rebuilt from `bound_contract_id(progress)` for every call, so a V2/V3/V4 session can never be judged against another version's example.

## Findings that shaped the design
* The visual is built by `visual_descriptor` from the pinned contract (separate from Tutor facts). It was the *template fallback* that could re-derive a display from facts.
* `Message.instructional_trace` is JSON → the per-message validation record needs **no migration**.
* The Judge consumes the same facts as the Tutor and is not changed.
