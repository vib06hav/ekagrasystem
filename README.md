# EkagraAI — C1–C4 Study

EkagraAI is the C1–C4 error-detection and parity study. It includes
guided Tutor/Judge teaching, modified NASA-TLX workload ratings, fixed assessments, section progression,
demographic storage, trace exports, and a development-only Master Testing
Console.

You normally use one of two modes:

- **Development** — safe local testing with an isolated Docker database,
  optional capture gating, and the Master Console.
- **Participant collection** — the real study, with its separate database,
  capture gate, and no Master Console.

Both modes use the same section-specific teaching modules and fixed assessment banks.
Docker Desktop runs the app and PostgreSQL. Recording also requires the host capture
tools described below. Use a fresh session after upgrading. Existing records remain
available for export. Older sessions without the required contract pins or slot
assignment cannot safely continue under the new protocol.

## First setup on Windows

Install Git, Docker Desktop with Linux containers and Compose v2.24 or later,
and 64-bit Python 3.12 for Windows recording. Start Docker Desktop. Run these
commands in PowerShell. Everyone needs repository access and their own local
configuration. Live OpenRouter calls require a funded key and may cost money.

```powershell
git clone --branch codex/c3-dev https://github.com/vib06hav/ekagrasystem.git
Set-Location ekagrasystem
git branch --show-current
docker info --format '{{.ServerVersion}}'
docker compose version
python --version
```

Already cloned? Save your work, then run `git fetch origin`, `git switch codex/c3-dev`
and `git pull --ff-only origin codex/c3-dev`. Run every command below from the
repository root, including commands in a second terminal. Docker builds the app,
starts PostgreSQL, runs migrations and activates the study. No host database or
Python virtual environment is needed.

| Purpose | Copy and edit | Browser | Host recording folder |
| --- | --- | --- | --- |
| Development | `dev.env.example` → `dev.env` | [Master Console](http://localhost:18080/internal/master) | `local-artifacts/ekagra-dev` |
| Participant | `.env.example` → `.env` | [Slot selector](http://127.0.0.1:8000/join) | `research-data` |

When running both, use **localhost for Dev** and **127.0.0.1 for Participant**
to keep browser cookies separate. Both modes use the same teaching code.
Use Dev for rehearsals. Participant enrollment writes to the collection database.

Generate a different random value for each password and session secret on first setup.
Run this command four times if configuring both modes. Paste each result into the
appropriate private file. Hex values are safe to embed in the database URL.

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Keep existing database credentials when upgrading an existing volume. Changing the
environment file does not reset a database password. Keep session secrets stable.
After editing either file, rerun that mode's launch command. Keep the remaining
template settings unless you need an override. Leave unused provider keys empty.

## Assessment banks for C1/C2 (required for the 6 MCQ + 2 written assessment)

The question banks hold answer keys and are kept in a private folder outside the repository (earlier commits did publish
them; see the exposure note in the details page). Obtain `EKAGRAAI_C1_C2_count_driven_banks_package.zip` from the project
owner, choose a folder outside this repository, then run from the repository root, before starting Docker:

```
python scripts/assessment_banks.py install path/to/EKAGRAAI_C1_C2_count_driven_banks_package.zip --dest /absolute/path/to/EkagraAI_Private_Assessment_Banks
```

It verifies the files against `assessment/count_driven_banks.sha256` before copying them. Set
`EKAGRA_DEV_CANDIDATE_BANK_DIR` in `dev.env` to the same absolute path. Development mode will not start without the matching banks, so it can never
silently serve the old 3+1 assessment. This applies to the **development** workflow (`compose.dev.yaml`, `dev.env`) only; participant
Compose is unchanged and still serves the old 3+1 C1/C2 assessments. Details: [docs/count_driven_assessment_banks.md](docs/count_driven_assessment_banks.md).

## Development: run locally

Use this mode for coding, QA, synthetic participants, and the Master Console.
It does **not** use the participant database or research-data directory.

1. Create your private development configuration:

   ```powershell
   if (-not (Test-Path dev.env)) { Copy-Item dev.env.example dev.env }
   notepad dev.env
   ```

2. Set these entries in `dev.env`. Replace the two secret placeholders.
   Compose builds the Dev database URL automatically. For live calls replace
   the key placeholder and use model IDs available to your account. Otherwise
   leave the key and model fields empty. Save and close the file.

   ```env
   EKAGRA_DEV_DB_NAME=ekagra_dev
   EKAGRA_DEV_DB_USER=ekagra_dev
   EKAGRA_DEV_DB_PASSWORD=replace-with-dev-password
   EKAGRA_DEV_DB_PORT=55433
   EKAGRA_DEV_APP_PORT=18080
   EKAGRA_DEV_SESSION_SECRET=replace-with-dev-session-secret
   EKAGRA_DEV_REQUIRE_ACTIVE_CAPTURE=false
   EKAGRA_DEV_REQUIRED_CAPTURE_STREAMS=screen_and_webcam
   EKAGRA_DEV_ACTIVE_CAPTURE_MAX_AGE_SECONDS=15
   EKAGRA_DEV_RESEARCH_DATA_DIR=./local-artifacts/ekagra-dev
   EKAGRA_DEV_LLM_REASONING_EFFORT=low
   EKAGRA_DEV_LLM_PROVIDER=openrouter
   EKAGRA_DEV_OPENROUTER_API_KEY=your-api-key
   EKAGRA_DEV_TUTOR_MODEL=google/gemini-3.8-flash
   EKAGRA_DEV_JUDGE_MODEL=google/gemini-3.8-flash
   ```

   The Console and fixed assessments still start without provider credentials.
   To run live Tutor and Judge conversations, set the provider, key and models.

   Controlled teaching Tutor and Conversation Judge requests default to low
   reasoning effort. The Assessment Judge uses the model default. For a
   deliberate development comparison, set `EKAGRA_DEV_LLM_REASONING_EFFORT`
   to `low`, `medium`, or `high` before starting the development stack. The
   participant setting is `LLM_REASONING_EFFORT`; keep it fixed across a study.
   The former `EKAGRA_DEV_TUTOR_REASONING_EFFORT` setting is no longer used.

3. Start Ekagra:

   ```powershell
   docker compose --env-file dev.env -f compose.dev.yaml up --build -d --wait
   ```

4. Open one of these local URLs:

   - Master Console: <http://localhost:18080/internal/master>
   - Participant-style enrollment: <http://localhost:18080/join>

   The Console is direct access in development—there is no token login.
   Capture is disabled by default. Select C1, P2 and Start section teaching,
   then launch. The first move explains bits and the second asks a question.
   Check readiness at <http://localhost:18080/health/ready>.

Stop development while keeping its local database:

```powershell
docker compose --env-file dev.env -f compose.dev.yaml down
```

Delete **only development** data and start over:

```powershell
docker compose --env-file dev.env -f compose.dev.yaml down -v
```

## Install the Windows recorder once per computer

**Required for Participant Mode.** Skip this for ordinary development.
Run on the physical Windows computer displaying the study. Grant desktop
apps camera access in Windows Settings, close other camera apps and check free
disk space. The recorder uses Python's standard library and a local FFmpeg build.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools/windows_capture/bootstrap_ffmpeg.ps1
python tools/windows_capture/record.py preflight
```

The first command downloads the pinned Win64 archive, checks its SHA-256 and
installs FFmpeg and FFprobe under `tools/runtime/ffmpeg/`. Run it again when
the repository pin changes. A system FFmpeg installation alone is insufficient.
Stop if the download or checksum fails. Preflight probes the screen and camera.
Look for the selected camera and `screen_probe` equal to `OK`. Preflight does
not start a participant recording. If the wrong camera is selected, pass
`--webcam-device "Exact camera name"` after both `preflight` and `record`.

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

3. In another PowerShell window, after the one-time installation, run:

   ```powershell
   python tools/windows_capture/record.py preflight
   python tools/windows_capture/record.py record --research-data local-artifacts/ekagra-dev
   ```

4. Test participant admission at <http://localhost:18080/join> with a fresh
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
   if (-not (Test-Path .env)) { Copy-Item .env.example .env }
   notepad .env
   ```

2. Edit `.env`. On an existing installation keep the original database name, user and password. For a new installation set matching PostgreSQL values, a strong session secret and
   the live Tutor/Judge provider configuration:

   ```env
   APP_ENV=production
   APP_PORT=8000
   RESEARCH_DATA_DIR=/app/research-data
   LLM_REASONING_EFFORT=low
   ACTIVE_CAPTURE_MAX_AGE_SECONDS=15

   POSTGRES_DB=ekagra
   POSTGRES_USER=ekagra_app
   POSTGRES_PASSWORD=choose-a-long-password
   DATABASE_URL=postgresql+psycopg://ekagra_app:choose-a-long-password@postgres:5432/ekagra

   WEB_SESSION_SECRET=use-a-long-random-secret

   LLM_PROVIDER=openrouter
   OPENROUTER_API_KEY=your-api-key
   TUTOR_MODEL=google/gemini-3.8-flash
   JUDGE_MODEL=google/gemini-3.8-flash

   REQUIRE_ACTIVE_CAPTURE=true
   REQUIRED_CAPTURE_STREAMS=screen_and_webcam
   ```

   `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `DATABASE_URL`
   must describe the same database. Replace both occurrences of
   `choose-a-long-password` with the **same** generated participant password.
   Replace the session secret and API key placeholders. Confirm model access,
   set the approved participant privacy/support fields and leave internal
   testing disabled. Save and close the file. Docker creates that database on its first
   start. In `DATABASE_URL`, `postgres` is the Docker database service name.

3. Start the collection stack:

   ```powershell
   docker compose --env-file .env -f compose.yaml up --build -d --wait
   Invoke-RestMethod http://127.0.0.1:8000/health/ready
   ```

4. Check <http://127.0.0.1:8000/health/ready> for a ready response.
   Confirm the approved consent and debrief text is in place before collection.
   The supplied consent form is still marked as a draft.

   **Before the first session on this computer, complete the one-time Windows recorder installation above. Before each participant, obtain permission to record.** Close private windows,
   silence notifications and avoid displaying credentials. The recording starts
   before the in-app consent screen. Follow the approved protocol.

   In a second PowerShell terminal, run the following before opening the slot selector. Docker runs the
   application and database, but the recorder must run on the capture computer
   because it accesses its physical screen and camera:

   ```powershell
   python tools/windows_capture/record.py preflight
   python tools/windows_capture/record.py record
   ```

5. Wait for **Recording ready**, **Webcam: recording**, **Screen: recording**
   and a capture run ID. Keep the recorder terminal running. If enrollment
   returns 403, check the recorder output, folder and both streams. Start a
   fresh run if the previous run stopped or was already used.

   On the research laptop, open <http://127.0.0.1:8000/join>. Select the
   assigned slot (1–18), click **Next**, then hand over the laptop when Welcome
   appears. Welcome → Back lets you correct the slot before enrollment.
   The slot locks when the session starts. The existing five onboarding steps follow. The app records the slot
   and schedule with the session. The researcher manages slot reuse. Use a fresh
   recorder run and participant ID for each session.

6. After the study, press **Ctrl+C once** in the recorder terminal. Wait for
   finalization before closing it. Check `research-data/capture-runs/<run-id>/`
   for `screen/screen.mkv`, `webcam/webcam.mkv` and `capture_manifest.json`.
   Verify the manifest status is `COMPLETED`. Keep the entire run directory
   private. For the next participant, repeat steps 4–6 with a fresh browser session.

7. To stop the participant stack after all sessions and recordings finish,
   run `docker compose --env-file .env -f compose.yaml down`. Never add
   `-v` to the collection shutdown command. For startup failures inspect
   `docker compose -f compose.yaml logs --tail 80 app` locally.

In participant mode, `/internal/master` and `POST /internal/master/launch` return
`404`. In development, verify teaching and direct assessment from the Master
Console. To rehearse participant enrollment, use the development `/join` route.

## Allocation and research records

The checked-in `src/solo_harness/studies/participant_slots.json` is the supplied
18-slot table. Within a section, attempts 1, 2 and 3 use the corresponding entries
in order. Each attempt starts the entire section again, followed by workload and
the assigned fixed assessment. After a pass or three failures the participant
uses the section completion screen to continue or finish. An unresolved section
cannot move the formal SOLO state forward.

Export one session from the collection stack using its UUID.

```powershell
docker compose exec app solo-harness export-session --session-id <UUID> --output /app/exports/<UUID>.json
```

Replace both placeholders with the same UUID. The export contains sensitive
research data. In `data.session.runtime_config_snapshot`, inspect
`participant_slot` and `participant_schedule`. Join `attempts.id` to
`paas_responses.attempt_id` and `assessment_instances.attempt_id`, then
`assessment_instances.id` to `assessment_responses.assessment_instance_id`
and `assessment_responses.id` to `assessment_evaluations.assessment_response_id`.
The `SECTION_COMPLETED` events record scientific outcomes and formal advancement.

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
