# C2 Provider Execution Manifest (PROPOSAL — NOT APPROVED — no provider call has been made)

**STOP: this document is the execution gate.** Nothing below runs until the owner approves it in a subsequent instruction. **Editing this file changes its SHA-256 and invalidates any earlier approval** (the runners refuse to start if the approval's `manifest_sha256` differs from this file). Labels: **[measured]** from the deterministic mock pipeline; **[estimate]** my arithmetic; **[owner to supply]** a value I must not guess.

## 1. What the owner must decide
| Item | Value |
|---|---|
| Provider | **[owner to supply]** (an OpenAI-compatible `/chat/completions` endpoint with `json_schema` structured output is required; this is the app's existing integration, `OpenAICompatibleClient`) |
| Model identifier and version | **[owner to supply]** (recorded verbatim in every trace; use one model for Tutor and Judge unless the owner says otherwise) |
| Credential source | the **name** of an environment variable, proposed `EKAGRA_DRY_RUN_API_KEY`; its value is never read by me, printed, logged or written to any file |
| Maximum calls | proposed **900** (hard cap enforced inside the recording wrapper before each call) |
| Maximum budget | **[owner to supply]**; proposed formula below |
| Scope | the 10 synthetic scenarios and the 41-item Judge calibration listed below (or a subset the owner names) |
| Execution configuration | temperature 0, max output tokens 1000, timeout 60 s, one attempt per call, results to `docs/audits/c2/phase4_4/evidence/real_run/` |

## 2. Scope and call count
| Component | Calls | Basis |
|---|---|---|
| Judge calibration (SUB1, synthetic responses, 41 items; sets A 25, B 8, C 8) | **41** | one Judge call per item, one attempt each |
| Dry run, baseline: 6 P2 sessions × 61 + 4 P1/P3 sessions × 41 | **530** | [measured] with the mock provider: per session, per move one Tutor ask + (P2) one Tutor reply turn + one Conversation Judge call, plus one SUB1 Judge call |
| V4 hint turns: 4 V4-P2 sessions (DR-02, 03, 04, 06) × 20 guided moves × up to 3 hint turns | **≤ 240** | the ladder has ≤ 3 levels; a weak profile may use all of them |
| Judge-repair / extra Tutor turns allowance (~15% of baseline) | **≤ 80** | a real Judge may answer CONTINUE and trigger a repair turn |
| **Maximum total** | **≤ 891 → cap 900** | |
| Expected total | ≈ 690–760 | [estimate] baseline + ~2 hint turns per guided move for weak V4 profiles |
Tutor calls ≤ 620, Judge calls ≤ 281 (maximum).

## 3. Synthetic scenarios (all marked `SYNTHETIC-LEARNER-DRY-RUN`; details in `evidence/synthetic_scenarios.md`)
| Scenario | Configuration | Pedagogy | Learner profile |
|---|---|---|---|
| DR-01 | A: V3 + original bank | P2 | C partial understanding |
| DR-02 | C: V4 + original | P2 | C partial (same learner as DR-01) |
| DR-03 | C: V4 + original | P2 | E low understanding (hint ladder depth) |
| DR-04 | D: V4 + C2_BANK_V2 | P2 | D misconception |
| DR-05 | B: V3 + C2_BANK_V2 | P2 | A strong |
| DR-06 | D: V4 + C2_BANK_V2 | P2 | F unconventional but correct |
| DR-07 | C: V4 + original | P1 | B developing |
| DR-08 | D: V4 + C2_BANK_V2 | P3 | none (non-interactive) |
| DR-09 | C: V4 + original | P3 | none |
| DR-10 | A: V3 + original | P3 | none (control for the O-1 fact correction) |
**Coverage:** all four configurations A–D; P1, P2, P3; all four subsections (every scenario plays the whole C2 section, because moves are sequential: 20 moves each). **Focus moves with hand-written profile replies:** C2.1-P2-M02, C2.1-P2-M04, C2.2-P2-M02, C2.3-P2-M03, C2.3-P2-M05 (reframed), C2.4-P2-M01 (revised L1), C2.4-P2-M04 (non-uniqueness), C2.4-P2-M05 (reframed; revised L2). P3 focus: C2.2-P3-M02/M04, C2.3-P3-M01/M04/M05, C2.4-P3-M03. The O-3 sequencing (C2.3-M01/M03) and the O-1 fact correction are exercised in every V4 scenario. Non-focus moves use content-neutral filler replies (not evaluated for learner quality). Not covered: the other 40 move-by-pedagogy combinations as separate scenarios; all 60 moves × configurations (not proposed).

## 4. Token and cost estimate
[measured] mock-run prompt sizes: Tutor average **4,521** characters, Judge average **6,510** characters (complete system prompts). [estimate] at 3.5 characters per token: Tutor ≈ 1.3k, Judge ≈ 1.9k input tokens per call. Maximum: input ≈ 620 × 1.3k + 281 × 1.9k ≈ **1.34M tokens**, output ≈ 620 × 350 + 281 × 120 ≈ **0.25M tokens**; **proposed ceiling 1.6M input / 0.3M output.**
**Maximum cost = 1.6 × P_in + 0.3 × P_out (USD, prices per 1M tokens, owner to supply).** Illustration only (NOT quotes of any provider): at $3 / $15 → $9.3; at $10 / $30 → $25.0. Expected cost is roughly 75–85% of the maximum.

## 5. Retry, timeout and stop policy
- **No silent retries.** Every call is attempted once; a transport error or invalid structured output is recorded as such and counted, then the scenario stops (it does not continue on invented output).
- Timeout 60 s per call; temperature 0; one model.
- **Hard stops:** the call cap (checked before each call), the budget (the owner may set a lower call cap as a proxy), an invalid-output rate above 10% of calls in a scenario, or any sign that a credential or real identifier reached a trace.
- If the real run needs more calls or money than approved: **stop and ask again**; never expand silently.

## 6. Expected artifacts (all under `docs/audits/c2/phase4_4/evidence/real_run/`)
`judge_calibration_raw.json` (every Judge request hash, model, raw response, parsed score, errors; no retries), per-scenario `DR-xx/trace.json` (pinned configuration, complete prompts, raw and parsed outputs, learner replies, hint levels, delivered messages, latency, usage if returned, errors), `summary.md`, the automatic-check results, and — after human review — the filled blind-review sheets. **Raw outputs are never edited.**

## 7. Approval record (to be created by the owner; never by me)
The owner creates `docs/audits/c2/phase4_4/evidence/approval.json` (template: `approval_template.json`, `approved: false`) with `approved: true`, `approved_by`, the exact `manifest_sha256` of this file, `provider_base_url`, `model`, `credential_env_var` (a NAME), `max_calls`, `max_budget_usd`, optional `temperature`, `timeout_seconds`, `max_output_tokens`. Commands (after approval): `python tools/research/judge_calibration.py run --approval … --out docs/audits/c2/phase4_4/evidence/real_run` and `python tools/research/synthetic_dry_run.py run --mode real --approval … --out docs/audits/c2/phase4_4/evidence/real_run`.

## 8. What a successful run would and would not show
It would show how the real Tutor and Judge behave on these synthetic scenarios under the pinned configurations. It would **not** show learning gains, generalisation to students, educational effectiveness, statistical significance or superiority over any baseline; Level 1 (software) and Level 2 (model behaviour) are not Level 3 (educational) evidence.
