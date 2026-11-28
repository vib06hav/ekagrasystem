# C2 Security, Privacy and Data-Integrity Report (Phase 4.4)

Labels: **[T]** automated test · **[S]** static check · **[J]** judgement · **[N]** not verified.

| Requirement | Status | Evidence |
|---|---|---|
| Synthetic data clearly marked and isolated | every scenario, trace and reference item carries `synthetic: true` and the mark `SYNTHETIC-LEARNER-DRY-RUN`; traces live only under `docs/audits/c2/phase4_4/evidence/`; the runner uses its own in-memory SQLite and `app_environment="synthetic_dry_run"` | [T] `test_traces_are_complete_marked_synthetic_and_pinned` |
| No real learner names/ids/records | none used: personas are labelled A–F, all text is authored; no database other than throwaway in-memory/disposable ones was opened | [S] |
| No API keys exposed, logged or written | **no credential was read this phase.** The tooling reads a credential only from the environment variable *named* in an owner approval, never prints or stores it; `Recorder` stores request messages and parsed responses, not headers; the real client sends `Authorization` only on the wire | [T] runner tests assert the dummy key is absent from stdout and from the raw JSON; trace test asserts no `Bearer`/`api_key` |
| `.env` / secret files | not read, not modified | [S] |
| No unapproved provider call | the real runners refuse before any network use without an approval whose manifest hash matches, enough call cap, and a set credential variable; the call cap is enforced before each call; tests patch `urllib` to fail if a network call is attempted | [T] |
| Normal defaults unchanged | V3 + original bank; selector setting still defaults off; `ACTIVE_CONTRACT_ID` unchanged | [T] (existing and new tests) |
| Experimental controls not exposed to learners | unchanged from Phase 4.3 (development-only console, token-gated internal API, server-side authorization); no learner route reads a selector field | [T] Phase 4.3 suite re-run |
| Hash-pinned identity and traceability preserved | V4 hash pins updated for the two approved V4-only corrections; every dry-run trace records the pinned canonical hash and the bank hash; the session pin and audit chain are unchanged in design | [T] |
| Experimental data isolated from real learner data | traces are files in the audit folder; the audit-log file written by the dry-run selector lives under `evidence/…/audit/` (not the production research directory) | [S] |
| No new dataset, physiological signals or consent requirements | none created | [S] |
| Preservation of existing work | `config.py`, `web.py`, `engine.py`, `session.html`, Master Console files, Phase 4.1–4.3 reports unchanged by this phase except as listed in the implementation report (`controlled_executor.py` +hook, `controlled_unified_prompts.py` +O-1, builder, V4 JSON, registry pins, and tests updated for declared differences) | checksum comparison in the regression report |
## Residual risks [J]
- The single-author reference labels and reply banks share an author; subtle shared bias is possible.
- A future real run will send the 41 + ~700 prompts to a third-party provider: prompts contain only synthetic text and the course content, but the owner should confirm the provider's data-handling terms.
- The calibration/dry-run `run` modes were exercised only against a local mock server, never a real provider [N].
