# C2 Live-Session Browser Report (Phase 4.3)

## 1. What "live" means here
The **real application process** (`python -m solo_harness`, `APP_ENV=development`, `ENABLE_RESEARCH_VERSION_SELECTION=true`, explicit minimal environment, no `.env`) on a **disposable PostgreSQL** database created and dropped by the fixture, driven by **real Chrome** (Chrome 158 via Playwright), with a **deterministic local provider stub** on 127.0.0.1 that the app is pointed at with a dummy key. Nothing reached any external provider (the stub counts requests with a wrong credential: 0). Port 18090 and the existing Docker service were not touched; no existing database was migrated.
**This validates orchestration, version resolution, prompt construction (the stub echoes the contract hash it received), rendering, persistence and the operator workflow. It does NOT validate real-model Tutor or Judge behaviour, hint faithfulness, tutoring quality, or anything about real learners.** The stub's Tutor replies are templated from the real prompt (question → hint text from the prompt's hint policy → explanation); the stub Judge always advances; its assessment Judge always scores 1.
Code: `tests/e2e_c2/` (conftest, `c2_support/stub_c2.py`, `test_live_sessions.py`). Screenshots: `evidence/screenshots/` (33 PNG).

## 2. Results — 34 passed (final run, 3 min)
| Workflow step (from the brief) | Verification | Result |
|---|---|---|
| 1–3 Operator opens the selector, chooses teaching version and bank, sees a summary | radio groups for each factor; summary text `Teaching: V4 | Assessment: C2_BANK_V2 — EXPERIMENTAL configuration (audited)` vs `… — DEFAULT configuration`; checked at desktop-light and 360 px dark | pass |
| 4 Server validates the configuration | launch POST validated server-side; (negative cases are in the security report) | pass |
| 5–6 Operator creates a session; metadata records both versions | DB `research_selection` for A, B, C, D: letter, versions, full hashes, schema, timestamps, operator channel, environment; one `RESEARCH_VERSIONS_PINNED` event | pass ×4 |
| 7–8 Student enters; Tutor runs on the pinned contract | first Tutor message contains `contract=e81e7e6a` (V3) or `contract=73bcfa39` (V4); ledger rows of the session use the pinned contract and hash | pass ×4 |
| 9 Visuals render | the move's parity visual present on the first move | pass ×4 |
| 10 P2 hint behaviour under V4 | reply "I am not sure" → `HINT1:` with the contract's level-1 text, second reply → `HINT2:`; under V3 an explanation and no hint | pass ×4 |
| 11 P3 non-interactive | P3 under C and D: three moves walked with **Next only**; no question or hint text; zero learner messages in the database | pass ×2 |
| 12–13 Assessment loads the pinned bank; MCQ3 grids | direct-assessment pages for A–D in **6 viewport/theme variants** (desktop, 390, 360 × light, dark): V2 shows 4 grids (3 rows each, aligned, inside the label and viewport, option texts equal the frozen snapshot), the original bank shows none; no page overflow | pass ×24 |
| 14 Assessment attempt freezes correctly | frozen metadata: bank version, set id (`C2-SET-A` / `C2B2-SET-A`), SHA-256, schema, configuration id; plus a **complete P3 section → PAAS → real freeze** in configuration D (`C2B2-SET-*`, 4 grids) | pass |
| 14b Submit and judge | answers submitted in 2 variants per configuration; stub-judged; the attempt did not pass so a **second attempt** opened, whose used rows are on the pinned contract and the frozen bank is unchanged | pass |
| 15–16 Reload/resume keeps both versions | page reload mid-move and on the assessment page: same transcript tags, same option order/text, pin unchanged | pass |
| 17–18 Operator launches a different configuration; the existing session is unaffected | a second browser context launches the opposite configuration; the first session's pin is unchanged and its next Tutor turn still carries its own contract hash (V4: HINT2 continues the ladder; V3: next move) | pass ×4 |
| Console errors / failed network responses | `console` errors, `pageerror` and HTTP ≥ 400 collected on every page (the browser's automatic `/favicon.ico` request is ignored: the app ships none) | none |
| Horizontal overflow / clipped text / broken grid alignment | measured with layout metrics in the assessment tests | none found |
| Audit trail | hash chain verified after the run; every record `environment=development`, `channel=master_console`, no secret | pass |

## 3. Honest notes
- One early live-run failure was a click on "Begin study" racing the page's script initialisation; the helper now retries once. Another batch of failures came from **test** assumptions (a pre-created, not-yet-used row bound to the global default — limit L-1 — and the P3 composer, which is the existing post-approval doubt box present in every pedagogy). The final run is clean; the product behaviours behind them are documented rather than changed. The live run also found a real defect early on (pre-created C2 rows stayed bound to V3 until first use), fixed by rebinding pristine rows when the session is pinned.
- Not covered: a complete live walk of all 20 moves for every configuration and pedagogy (the engine-level tests cover all 20 moves of all four configurations); Firefox/Safari; touch input; screen readers; real-model output; concurrency.
- The selector UI exists only in the development environment (the Master Console); no production UI was built.
