# EkagraAI teaching and participant allocation

## Implementation report

Both modes use the same teaching runtime. The Master Console supplies the test selection. Participant enrollment supplies a slot. Neither mode chooses a teaching implementation.

### Teaching

Within `src/solo_harness/runtime`, `controlled_executor.py` routes by section and checks the move ledger and contract provenance. The historical module names remain to preserve references and audit history.

| Section | Teaching module | Moves across pedagogies |
| --- | --- | ---: |
| C1 | controlled_c1_isolated_pilot.py | 52 |
| C2 | controlled_c2_isolated_pilot.py | 60 |
| C3 | controlled_c3_pilot_prompts.py | 30 |
| C4 | controlled_c4_isolated_pilot.py | 45 |

`engine.py` handles progress and explicit Next transitions. `ai.py` shares Tutor and Conversation Judge request handling, guided state and validation. Each section retains its own prompts, visual selection, doubts, repair and word limits. `studies/controlled_c1.py` and `studies/controlled_c23.py` supply the canonical contracts. Unknown sections and incompatible pins fail closed.

Removed the C1.1-only path, full-C1 and isolated pilot switches, generic unified teaching, older native Tutor builders, uncontrolled fallback, automatic subsection advancement and development skip route. Removed `runtime/tutor_presentation.py`, `studies/controlled_c2_contracts.json` and `studies/controlled_c4_contracts.json`. C3 still uses shared helpers in `controlled_unified_prompts.py`. Conversation schemas remain in `v051_conversation.py`. The scientific packages, grading rules and workload instrument are unchanged.

### Enrollment and records

- New `templates/slot.html` precedes the existing onboarding. `web.py` retains the choice in the signed browser session, checks consent, demographics and the configured capture gate, and locks the allocation during an active session. A replacement slot posted to the join form cannot override it.
- New `studies/participant_slots.py` loads the bundled `participant_slots.json` once per process and validates structure, permutations, primary paths, transitions and pair balance. The supplied file's SHA-256 is `6ab402b994d2ecf50856a8818998f03dcd183278d3df46247a202239d12d305c`. The new Git attribute prevents newline conversion.
- The session's existing runtime configuration snapshot stores `participant_slot` and `participant_schedule`. Every lookup checks the snapshot against the table. Keep the file fixed during collection. Start fresh sessions after upgrading. Historical records remain exportable, but old sessions missing required pins or allocation cannot safely resume.
- Attempt 1 uses row 1. A failed assessment on attempt 1 or 2 starts the whole section again with fresh progress and the next row's pedagogy and fixed form. Each new section starts at row 1. The existing assessment finalizer records a pass or, after three failures, an unresolved section. Administrative progression continues through C4 without awarding mastery for failure. C4 ends the study in either case.
- `research_export.py` now exports finalized evaluations under `assessment_evaluations`. Match `assessment_response_id` to the response, then follow the assessment instance to the attempt. Workload records use the attempt ID. Section completion events distinguish PASSED and UNRESOLVED. Attempt number distinguishes primary from corrective. Existing SOLO state, conversations, timestamps, telemetry, recording links and provenance remain available. No schema migration was added.
- `config.py`, `bootstrap.py`, `cli.py`, `runtime/master_console.py`, Compose and example environments remove obsolete switches and restrict internal access to development. The Console retains manual teaching and direct assessment launches. `Dockerfile.dev` provides reference fixtures and Chromium for container tests.

## Verification

The initial run had 1,229 passes, 31 skips and one Windows decoding failure. The C2 reference test now reads UTF-8 explicitly. Four disjoint final runs passed 1,230 general tests, 9 course tests, 34 allocation and participant tests and 2 browser tests, totaling **1,275 passed**. The runs used SQLite and a disposable migrated PostgreSQL database. The Starlette TestClient deprecation warning remains. A separate Linux container run passed 344 overlapping checks. A targeted host rerun passed 21. These reruns are excluded from the total.

- `tests/test_canonical_delivery.py` compares pre-consolidation fingerprints in `tests/fixtures/isolated_delivery_sha256.json` for 187 moves across 13 subsections. It checks prompt inputs and visual descriptors. Obsolete C1 prompt regression suites for v2.2, v3.1 and v3.2 were retired. Current behavior tests cover guided turns and conditional handling.
- `tests/test_participant_slots.py` checks all 216 assignments and first-move parity across the 12 section and pedagogy combinations. The 18-slot progression matrix distributes six outcome patterns across slots and shortcuts teaching for that matrix. Separate full teaching runs cover slot 12 with four primary passes on SQLite and seven attempts on PostgreSQL. The latter exhausted C1, passed C2, passed C3 on correction and passed C4. Tests check actual forms, workload, responses, evaluations and completion events in exports.
- Both disposable Compose deployments reported ready. Development launched C4/P3 teaching and direct form B assessment. Production rejected Console, launch, trace, internal creation and handoff routes with HTTP 404 even with a configured test token. Chrome completed slot 12 onboarding to C1 with capture disabled. Changing the active slot returned 409. A separate capture-required run blocked enrollment without a recorder with 403.
- Tests used controlled model responses. No paid live model calls or physical recording took place. Fingerprints establish reproducibility of request construction, not live model outputs. The existing consent notice identifies itself as an unapproved draft and the debrief contains placeholder text. Obtain approved materials and verify a complete recorded synthetic session with the intended models before enrolling people.

## Run and verify

Use PowerShell from the repository root with Docker Desktop running. See [README](../README.md) for provider settings and host recorder prerequisites. The commands below preserve existing private environment files.

### Development

```powershell
if (-not (Test-Path dev.env)) { Copy-Item dev.env.example dev.env }
```

For live conversations set EKAGRA_DEV_LLM_PROVIDER, EKAGRA_DEV_OPENROUTER_API_KEY, EKAGRA_DEV_TUTOR_MODEL and EKAGRA_DEV_JUDGE_MODEL in dev.env.

```powershell
docker compose --env-file dev.env -f compose.dev.yaml up --build -d --wait
Invoke-RestMethod http://127.0.0.1:18080/health/ready
```

Open [Master Console](http://127.0.0.1:18080/internal/master). Launch C4 with P3 and try a direct assessment with B. In a fresh browser profile open [development enrollment](http://127.0.0.1:18080/join) to exercise slot selection.

### Participant collection

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Set matching PostgreSQL credentials and DATABASE_URL, a private WEB_SESSION_SECRET, LLM_PROVIDER, OPENROUTER_API_KEY, TUTOR_MODEL and JUDGE_MODEL. Set REQUIRE_ACTIVE_CAPTURE=true and REQUIRED_CAPTURE_STREAMS=screen_and_webcam.

```powershell
docker compose -f compose.yaml up --build -d --wait
Invoke-RestMethod http://127.0.0.1:8000/health/ready
python tools/windows_capture/record.py preflight
python tools/windows_capture/record.py record
```

Keep recording active. Confirm [production Console](http://127.0.0.1:8000/internal/master) returns 404. Open [enrollment](http://127.0.0.1:8000/join), choose the assigned slot and click Next. Complete onboarding. For synthetic slot 12, expect C1 P1/A, then P3/C and P2/B only if corrections are needed. Verify the recording and export from a second terminal, replacing both UUID placeholders with the session ID.

```powershell
docker compose -f compose.yaml exec app solo-harness export-session --session-id <UUID> --output /app/exports/<UUID>.json
```
