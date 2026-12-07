# EkagraAI — C1–C4 Study

EkagraAI is the unified C1–C4 error-detection and parity study. It includes
guided Tutor/Judge teaching, PAAS, fixed assessments, section progression,
demographic storage, trace exports, and a development-only Master Testing
Console.

You normally use one of two modes:

- **Development** — safe local testing with an isolated Docker database,
  optional capture gating, and the Master Console.
- **Participant collection** — the real study, with its separate database,
  capture gate, and no Master Console.

Docker Desktop is the only required local dependency for both modes.

## Development: run locally

Use this mode for coding, QA, synthetic participants, and the Master Console.
It does **not** use the participant database or research-data directory.

1. Create your private development configuration:

   ```powershell
   Copy-Item dev.env.example dev.env
   ```

2. Open `dev.env` and, if you want live Tutor/Judge conversations, fill in
   your provider values:

   ```env
   EKAGRA_DEV_AICREDITS_BASE_URL=https://your-provider/v1
   EKAGRA_DEV_AICREDITS_API_KEY=your-api-key
   EKAGRA_DEV_TUTOR_MODEL=your-tutor-model
   EKAGRA_DEV_JUDGE_MODEL=your-judge-model
   ```

   Leave those values blank when you do not want to make paid LLM calls.
   The Console and fixed assessments still start; Tutor/Judge conversation
   requires these four values.

3. Start Ekagra:

   ```powershell
   docker compose --env-file dev.env -f compose.dev.yaml up --build -d --wait
   ```

4. Open one of these local URLs:

   - Master Console: <http://127.0.0.1:18080/internal/master>
   - Participant-style enrollment: <http://127.0.0.1:18080/join>

   The Console is direct access in development—there is no token login.
   Capture is disabled by default.

Stop development while keeping its local database:

```powershell
docker compose --env-file dev.env -f compose.dev.yaml down
```

Delete **only development** data and start over:

```powershell
docker compose --env-file dev.env -f compose.dev.yaml down -v
```

### Test screen and webcam capture in development

Development uses the same capture admission gate as participant collection when
you opt in, but stores all media and manifests in the ignored local folder
`local-artifacts/ekagra-dev/`. It never uses participant data.

1. In `dev.env`, set:

   ```env
   EKAGRA_DEV_REQUIRE_ACTIVE_CAPTURE=true
   EKAGRA_DEV_REQUIRED_CAPTURE_STREAMS=screen_and_webcam
   EKAGRA_DEV_ACTIVE_CAPTURE_MAX_AGE_SECONDS=15
   ```

2. Restart the development stack:

   ```powershell
   docker compose --env-file dev.env -f compose.dev.yaml up --build -d --wait
   ```

3. In another PowerShell window, install the pinned FFmpeg runtime once if
   needed, then start the host recorder:

   ```powershell
   powershell -ExecutionPolicy Bypass -File tools/windows_capture/bootstrap_ffmpeg.ps1
   python tools/windows_capture/record.py preflight
   python tools/windows_capture/record.py record --research-data local-artifacts/ekagra-dev
   ```

4. Test participant admission at <http://127.0.0.1:18080/join> with a fresh
   participant ID. With the recorder stopped, enrollment must fail. With both
   streams recording, it must succeed and the session receives a capture-run
   ID. Use `/join`, not the Master Console: synthetic Console sessions bypass
   capture by design.

Stop the recorder with `Ctrl+C` when finished. Use a new recorder run and a
new participant ID for every capture-test session.

## Participant collection: run the real study

Use this mode only for the normal participant/research environment. Do not use
the development Compose file or its database.

1. Create the private collection configuration:

   ```powershell
   Copy-Item .env.example .env
   ```

2. Edit `.env`. Set matching PostgreSQL values, a strong session secret, and
   the live Tutor/Judge provider configuration:

   ```env
   APP_ENV=production

   POSTGRES_DB=ekagra
   POSTGRES_USER=ekagra_app
   POSTGRES_PASSWORD=choose-a-long-password
   DATABASE_URL=postgresql+psycopg://ekagra_app:choose-a-long-password@postgres:5432/ekagra

   WEB_SESSION_SECRET=use-a-long-random-secret

   AICREDITS_BASE_URL=https://your-provider/v1
   AICREDITS_API_KEY=your-api-key
   TUTOR_MODEL=your-tutor-model
   JUDGE_MODEL=your-judge-model

   REQUIRE_ACTIVE_CAPTURE=true
   REQUIRED_CAPTURE_STREAMS=screen_and_webcam
   ```

   `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `DATABASE_URL`
   must describe the same database. Docker creates that database on its first
   start. In `DATABASE_URL`, `postgres` is the Docker database service name.

3. Start the collection stack:

   ```powershell
   docker compose up --build -d --wait
   ```

4. Direct participants to:

   <http://127.0.0.1:8000/join>

   Start the host screen/webcam recorder before enrollment. Docker runs the
   application and database, but the recorder must run on the capture computer
   because it accesses its physical screen and camera:

   ```powershell
   python tools/windows_capture/record.py preflight
   python tools/windows_capture/record.py record
   ```

In participant mode, `/internal/master` is unavailable and returns `404`.

## Run the full test suite in Docker

This uses a disposable PostgreSQL database and does not need local Python or
PostgreSQL:

```powershell
docker compose -p ekagra-test -f compose.dev.yaml --profile test up -d --wait test_db
docker compose -p ekagra-test -f compose.dev.yaml --profile test run --build --rm --no-deps test
docker compose -p ekagra-test -f compose.dev.yaml --profile test down -v --remove-orphans
```

## Keep secrets private

Never commit or share `.env` or `dev.env`. They are intentionally ignored by
Git. Commit only `.env.example` and `dev.env.example`; every developer creates
their own local configuration and credentials.

Development, test, and participant data remain isolated by Docker project,
database, and storage volume. Synthetic Master Console sessions are marked as
development data and must never be treated as participant records.

## Export or inspect a completed session

Run these commands in the running app container. Replace `<session-id>` with the UUID created for the participant session.

```powershell
docker compose exec app solo-harness inspect-session --session-id <session-id>
docker compose exec app solo-harness export-session --session-id <session-id> --output /app/exports/session.json
```

The export appears locally as `exports/session.json`. It references eligible capture manifests but never embeds video. Exports and research data may contain sensitive participant information and are ignored by Git.

## Local Python development (without Docker)

Use Python 3.12 or later and a PostgreSQL database. Docker is still the easiest way to run PostgreSQL locally.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
python -m playwright install chromium
```

Create `.env` with the LLM settings shown above plus local database and study paths:

```dotenv
DATABASE_URL=postgresql+psycopg://solo_harness:change-me@127.0.0.1:5432/solo_harness
STUDY_DIR=studies/python_fibonacci_memoization/v0.1
AICREDITS_BASE_URL=https://your-openai-compatible-provider/v1
AICREDITS_API_KEY=replace-with-your-secret
TUTOR_MODEL=your-tutor-model
JUDGE_MODEL=your-judge-model
```

Start PostgreSQL only, then start the app. The app performs migrations and study activation during startup.

```powershell
docker compose up -d postgres --wait
python -m solo_harness
```

Useful study checks:

```powershell
solo-harness validate-study
solo-harness inspect-study
pytest
```

### C1 browser smoke test

`tests/e2e/test_c1_browser_smoke.py` is the maintained C1 browser smoke test. It starts the real application against a
**disposable PostgreSQL database that it creates and drops itself**, points the app at an in-process **stub AI provider** (no
external provider is ever contacted), and drives a real browser with Playwright. It is opt-in: without
`EKAGRA_E2E_PG_ADMIN_URL` it is skipped and the normal `pytest` run is unaffected.

Provide a throwaway local PostgreSQL server. The admin URL must name an explicit loopback host (the test checks the *effective*
connection parameters, so `?host=`/`?hostaddr=` overrides to a remote server are refused, as are `PGHOSTADDR`/`PGSERVICE` in the
environment) and the test only creates and drops its own `ekagra_e2e_<random>` database on it, for example:

```bash
initdb -D /tmp/ekagra-e2e-pg -U ekagra_test --auth=trust
pg_ctl -D /tmp/ekagra-e2e-pg -o "-p 54329 -c listen_addresses=127.0.0.1" -l /tmp/ekagra-e2e-pg.log start

EKAGRA_E2E_PG_ADMIN_URL="postgresql+psycopg://ekagra_test@127.0.0.1:54329/postgres" \
  python -m pytest tests/e2e/test_c1_browser_smoke.py -q
```

It uses installed Chrome when available, otherwise `python -m playwright install chromium`. Set `EKAGRA_E2E_HEADED=1` to watch
it. On failure it saves screenshots, page text and the app log tail under pytest's temp directory and prints the path.

It covers session creation, backend-controlled C1.1 progression and the C1.1 visual, incorrect and correct answers, transcript
continuity, doubts, provider-failure retry, malformed-output retry, the technical hold, the Judge repair-limit pause for move reviews, and the absence of that pause for doubts. It does
**not** cover the fixed-assessment screens, Paas, or real model output. `tests/e2e/test_f1_v04_full_walkthrough.py` is a separate,
older F1 v0.4 script and is unrelated.

The deterministic browser tests use scripted model responses and make no external
LLM calls. The recorded validation
driver in `scripts/recorded_reconstruction_e2e.py` launches a visible Chromium
window and requires the real Windows capture preflight to pass.

## Project layout

- `src/solo_harness/` — FastAPI application, runtime, study compiler, database models, and telemetry.
- `studies/python_fibonacci_memoization/v0.1/` — executable study definition and its content.
- `migrations/` — Alembic database migrations.
- `tools/windows_capture/` — host-side recording tools.
- `docs/` — collection and recording specifications.
- `01_*.md` through `05_*.md` — human-readable research provenance; the YAML study files are the executable source of truth.

## Safety and data handling

The live database, browser telemetry, exports, screen recordings, webcam recordings, and provider traffic may contain sensitive data. Keep `.env`, `research-data/`, `exports/`, `artifacts/`, and Graphify outputs out of version control. Review `docs/COMPLETE_DATA_COLLECTION_SPECIFICATION.md` and `docs/research_recording.md` before collecting participant data.
