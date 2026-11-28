# C2 Security and Failure Test Report (Phase 4.3)

**Labels:** **[T]** automated test at unit/engine level · **[H]** automated test through the real HTTP layer (FastAPI `TestClient`, SQLite, no browser) · **[B]** real browser · **[J]** judgement · **[N]** not verified.
The authorization boundary is tested **at the server** (HTTP requests with and without credentials/CSRF/settings), not through the UI.

## 1. The requested scenarios
| # | Scenario | Result | Evidence |
|---|---|---|---|
| 1 | Unauthorized user selects V4 | refused: HTTP 403 `UNAUTHORIZED`, **no session created**, `REJECTED` audit line | [H] `test_without_the_selector_setting_every_experimental_request_is_refused_and_creates_no_session`; [T] 5 combinations |
| 2 | Unauthorized user selects C2_BANK_V2 | same | [H] [T] |
| 3 | Learner manipulates the contract selector | the console and its launch route do not exist outside the development environment (404, no session); no learner route reads a selector field (AST test over `web.py`); a forged pin in a learner-reachable place is rejected by the digest/registry checks | [H] `test_outside_the_development_environment…`, `test_no_learner_facing_route_reads_a_selector_field`, `test_learner_posts_cannot_inject_a_pin_or_a_version`; [T] pin-tamper mutations |
| 4 | Learner manipulates the bank selector | same | [H] [T] |
| 5 | Unknown contract version | 422 `UNKNOWN_TEACHING_VERSION`; never replaced by V3 (also lower-case, full contract id, V2, path-like and over-long values) | [T] 7 cases; [H] 5 malicious values → 422, no session |
| 6 | Unknown assessment bank | 422 `UNKNOWN_ASSESSMENT_BANK`; no fallback | [T] [H] |
| 7 | Contract hash mismatch | `TEACHING_HASH_MISMATCH` (file hash and canonical hash checked separately); HTTP 422; a default launch in the same app still works | [T] [H] |
| 8 | Bank hash mismatch | `BANK_HASH_MISMATCH` (candidate file and original-bank source hash) | [T] |
| 9 | Invalid contract schema | `TEACHING_SCHEMA_INVALID` (V3 bytes served as V4; wrong `status`) | [T] |
| 10 | Invalid assessment schema | `BANK_SCHEMA_INVALID` (original bank and candidate) | [T] |
| 11 | Missing contract artifact | `TEACHING_ARTIFACT_MISSING`; V3 unaffected | [T] |
| 12 | Missing assessment artifact | `BANK_ARTIFACT_MISSING` (candidate file; original bank without the compiled study) | [T] |
| 13 | Session metadata incomplete | `PIN_INCOMPLETE` (4 mutations); never defaulted | [T] |
| 14 | Session resumes after a configuration change | the pin and bound rows persist; flipping the global default and launching other configurations leave the session on its versions | [T] [B] |
| 15 | Existing session attempts to switch contract | `SESSION_ALREADY_PINNED`; a row in progress under another version → `SESSION_PIN_MISMATCH` | [T] |
| 16 | Existing session attempts to switch bank | `SESSION_ALREADY_PINNED`; a blueprint naming another bank → `SESSION_PIN_MISMATCH` | [T] |
| 17 | Experimental selector unavailable | the console shows options as `locked: requires enable_research_version_selection` / `UNAVAILABLE: <code>`; submitting them is refused; default launches work with the selector off; in production the console is a 404; the internal route needs its token before the selector is considered | [H] `test_the_page_states_default_experimental_and_locked_in_words`, `test_internal_route_*` |
| 18 | Audit-log write failure | experimental selection refused with HTTP 503 `AUDIT_WRITE_FAILED` and **no session exists**; a failure after the selection was audited (pin step) rolls the session back; defaults keep working | [H] [T] |
Additional: forged CSRF still 403 with the selector present [H]; internal route with a wrong or absent token → 404 for every selector header [H]; the credential never appears in the pin or the audit file [H] [T]; the audit chain detects edits and deletions [T]; the pin digest detects edits [T].

## 2. What these tests do **not** show [N] / [J]
- **No individual operator authentication exists** in the application. The development-environment gate and the shared token are the existing mechanisms; they identify a *channel*, not a person. The audit therefore names the channel and a credential fingerprint. This is adequate for an isolated test environment [J]; real-learner use with accountability would need a real authentication feature (not invented here).
- The selector setting is process configuration: anyone who can set environment variables on the server can enable it. That is an operations boundary, not an application one.
- The audit file is tamper-**evident** (hash chain), not tamper-proof against someone who controls the host and deletes the file; retention/off-host copy is an operational duty.
- No penetration testing, rate limiting or concurrency stress was performed.
- A production deployment currently has **no** selector UI at all (the console is development-only); production use would be through the internal API with the shared token and the setting, which has the same limits.
