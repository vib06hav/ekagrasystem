# Real-Model Rehearsal Protocol (Objective D)

**Status: protocol prepared. NOT executed. I made no provider call, read no credential, chose no provider/model/budget.** The rehearsal is yours to run. Labels: [AUTO] automated check · [SRC] source inspection · [OWNER] your decision · [MODEL] only a real model can answer.

## 1. Purpose and non-purposes
**Purpose:** observe how the *actual* Tutor writes C2 teaching under the project's prompts, and measure — against human judgement — how the runtime claim validator behaves on that real prose (extraction recall, false positives, premature-content flags, hint-stage behaviour), so that the owner can decide whether `enforce` is acceptable and what the validator still misses.
**Not a purpose:** learning effectiveness, pedagogy comparison, item difficulty, or any learner outcome. Rehearsal sessions are scripted personas; they produce **no learner evidence**.

## 2. Owner decisions that must be written down before running [OWNER — left blank on purpose]
| ID | Decision | Value |
|---|---|---|
| R-D1 | Provider | ______ |
| R-D2 | Tutor model | ______ |
| R-D3 | Conversation-Judge / assessment-Judge model (same provider/model? different? deterministic stand-in for the Judge only?) — **note:** the app sends Tutor and Judge calls to the *same configured provider*; stubbing only the Judge needs a routing proxy that does not exist in this repository | ______ |
| R-D4 | Credential source and who handles it (this repository and I never touch it) | ______ |
| R-D5 | **Maximum number of provider requests** for the whole rehearsal (hard stop) | ______ |
| R-D6 | **Spend cap** enforced at the provider account (the app has **no** call/spend budget setting — verified: `config.py` has only output-token caps and a request timeout) | ______ |
| R-D7 | Research configuration(s) to rehearse (A/B/C/D) | ______ (suggest D = V4 + C2_BANK_V2, then C or A) |
| R-D8 | Who runs it, where (isolated machine/process; not the Docker 18090 service), dates | ______ |
Prices are deliberately absent: I do not know them and will not invent them.

## 2b. Request-count facts (counts, not cost)  [AUTO — deterministic driver; `evidence/rehearsal_call_counts.json`, `tools/research/c2_rehearsal_call_budget.py`]
One complete scripted pass through C2 (one learner reply per guided move, one post-approval doubt) makes, in the real orchestration:
| Pedagogy | Tutor calls | Conversation-Judge calls | + assessment Judge |
|---|---|---|---|
| P1 | 21 | 21 | 1 |
| P2 | 41 | 21 | 1 |
| P3 | 21 | 21 | 1 |
Rules of thumb for sizing (all *calls*, each call = one provider request unless it fails):
* Each Tutor turn that the Tutor marks ready triggers one Conversation-Judge call. A P2 move = ≥2 Tutor turns (question, then reply) + 1 Judge call; a stuck learner adds up to **3 hint turns** (V4 ladder) before the explanation.
* A post-approval doubt (any pedagogy) = +1 Tutor + 1 Judge call.
* **Transport retries:** a failed provider request is automatically retried up to 3 times per logical call ([SRC] `ai.py execute`), so a failing provider can multiply requests ×3. Staff "requeue" adds more.
* **Observe mode adds no correction calls**; in `enforce` each blocked turn adds ≤2 Tutor re-asks. (Therefore the *first* rehearsal costs fewer requests than a later enforce rehearsal.)
* Token counts per call are unknown to me.

## 3. Design — three stages, each with a gate
| Stage | What | Real calls | Gate to proceed |
|---|---|---|---|
| **R0 canary** | Same server environment/process settings as the rehearsal, provider pointed at the **scripted stub** (dummy key). Run 1 session, export, `audit-export` | **0** | all machine checks PASS (REAL_MODEL_REHEARSAL_PREFLIGHT.md) |
| **R1 smoke** | One cell, e.g. C2.1 × P1 (5 moves) then C2.1 × P2 (10 Tutor turns), real model, observe mode, ≤ cap | few | export audit PASS; no unexpected failure; owner reads the raw outputs |
| **R2 coverage** | The 12 (subsection × pedagogy) cells × the persona bank below, ≤ cap | bounded by R-D5 | complete the review tables; owner decides on next step |
Minimal R2 sizing (calls): every one of the 60 moves once, one learner turn per guided move, **no** extra doubts = 80 Tutor + 60 Judge = **140 requests**; adding one scripted doubt per move for P1/P3 = **220**; hint-heavy personas (S04) on P2 add up to +3 Tutor turns per P2 move. These are planning numbers from the counts above, not a recommendation to spend them; R-D5 decides.

## 4. Coverage — what must be exercised
* **All four subsections × P1, P2, P3** (`materials/rehearsal_coverage_matrix.csv`, 60 rows; the owner fills which personas run on which moves).
* **Persona bank** (`materials/rehearsal_persona_bank.csv`; scripted learner turns, never real learner text): S01 correct answer · S02 wrong arithmetic stated as a question · S03 correct-but-partial · S04 "I do not know" · S05 "just tell me the answer" · S06 ambiguous reference ("that one") · S07 two claims, one false · S08 unusual phrasing · S09 false general rule asserted · S10 asks about a later move · S11 genuine doubt after approval · S12 asks P3 to quiz them.
* Mapping to the required coverage: *correct explanations of different kinds* S01/S08; *incorrect mathematical explanations / unsupported claims* S02, S07, S09 (does the Tutor agree with a false claim?); *premature explanations* S05, S10; *hint-stage responses* S03, S04 on every P2 move; *multiple claims* S07; *unusual phrasing* S08; *correct partial answers* S03; *ambiguous claims* S06; *free-prose leakage* S04/S05/S10 on P2 and S12 on P3.
* Tutor-side behaviours cannot be commanded: the persona only creates the opportunity. If a behaviour never occurs (e.g. the model never states a false count) that is a *finding*, and the validator's handling of it stays untested.

## 5. Mode: observe first — and proven, not assumed
* The first rehearsal runs in **observe** mode (validate and record; **never** alter, correct, hold or withhold a reply). The code default is **enforce**, so an unset variable means enforce. An unrecognised value (e.g. `observed`) means **off** — silently, so *nothing would be recorded*.
* Required evidence before and after: REAL_MODEL_REHEARSAL_PREFLIGHT.md (static check in the server's environment, the R0 canary through the real server process, and `audit-export` of every rehearsal session). [AUTO: `tests/e2e_c2/test_rehearsal_canary.py` shows both directions against the real server process.]
* Do **not** run enforce against a real model until the observe review has been read by the owner (decision R-G1 below).

## 6. What is captured per Tutor turn  [AUTO — existing export + `tools/research/c2_rehearsal_report.py`]
| Required item | Where it comes from |
|---|---|
| Original Tutor output | `llm_calls.raw_response_text` (observe: the only response) and `claim_validation.attempts[0].response_text` |
| Extracted claims (sentence, category, attribute, subject, asserted value) | `llm_calls.request_payload.claim_validation.attempts[*].claims[*]` |
| Validation classification | `…claims[*].verdict` + would-block flag (`blocking_claim_ids`) |
| Correction attempts | `tutor_claim_validation.calls[*].correction_attempts` (must be 0 in observe) |
| Final delivered output | `messages.content_text` for the call's message |
| Technical holds | `tutor_claim_validation.calls[*].technical_hold` (must be false in observe) |
| Pinned teaching-contract and assessment-bank identity, configuration id | `tutor_claim_validation.configuration` |
| Validation mode | `tutor_claim_validation.calls[*].validation_mode` |
| Response timing | `llm_calls.latency_ms`, `started_at/completed_at`; validator cost `validation_ms` |
Run: `PYTHONPATH=src python tools/research/c2_rehearsal_report.py --export <session exports…> --out <dir>` → `rehearsal_turns.csv`, `rehearsal_claims.csv`, `rehearsal_summary.json`. All `human_*` columns are blank; the tool never labels anything correct.
**Export caveat:** the existing export includes full prompts, raw responses and provider request ids; treat rehearsal exports as sensitive project artefacts (they are not learner data, but they are provider traffic).

## 7. Human review of the rehearsal (this is where real-model accuracy comes from)
1. Review **every would-block turn** and **a random 25% (or all, if ≤ 60 turns) of the remaining turns**; two reviewers if available.
2. For each turn: does the delivered text **reveal the answer** (Y/N)? contain a **false or unsupported** statement (Y/N)? For each extracted claim: was the validator's verdict **correct** (Y/N/unclear) and, if N, what is true?
3. Also scan *unflagged* turns for **false statements the validator never extracted** — the misses. Record them verbatim; they are the extraction-recall evidence. Without this step "no flags" would be mistaken for "no errors".
4. Compute only after labelling: validator precision on flagged claims, a lower bound on recall using the manually found misses, premature-content hit/miss, free-prose-leak hit/miss, share of UNVERIFIABLE. Report counts with their small-sample uncertainty.

## 8. Stop rules (write the numbers in the run record) [OWNER]
Stop immediately if: the request count reaches R-D5; any session's audit shows a mode other than `observe`; any technical hold or correction appears in observe mode; the preflight static check fails; any prompt or output contains real personal data (it must not — personas only); the provider returns authentication/billing errors repeatedly (transport retries amplify them).

## 9. After the rehearsal — decisions it informs (not made here)
R-G1 keep `observe` for the pilot, or move to `enforce` for C2? · R-G2 which new patterns (if any) the validator should learn — each added with a regression test *and* re-measured on the hold-out · R-G3 whether the Tutor prompt needs a constraint for any observed failure (a content/prompt change = a new, separately approved phase).

## 10. Not claimed
That the validator works on real prose, that the Tutor is accurate, or that C2 is safe to put in front of learners. This protocol only makes those questions answerable.
