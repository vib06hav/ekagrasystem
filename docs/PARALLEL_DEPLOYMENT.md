# Parallel C1-console deployment

Three sites run side by side on this machine. They share nothing except the Docker daemon.

| | **C3 site (existing)** | **Dev site** | **Parallel site (new)** |
|---|---|---|---|
| URL | `http://127.0.0.1:8000` | `http://127.0.0.1:18090` | **`http://localhost:18100`** |
| Code | `ekagrasystem` worktree (branch `integration/c1-c3`, C3 work) | `ekagra-c1-console` worktree | **`ekagra-c1-console` worktree (identical to dev)** |
| Compose project / file | `ekagrasystem` / that worktree's `compose.yaml` | `ekagra-c1dev` / `compose.dev.yaml` | **`ekagra-c1par` / `compose.parallel.yaml`** |
| Containers | `ekagrasystem-app-1`, `ekagrasystem-postgres-1` | `ekagra-c1dev-app-1`, `ekagra-c1dev-db-1` | **`ekagra-c1par-app`, `ekagra-c1par-db`** |
| Database | its own | `ekagra_dev` in `ekagra-c1dev_ekagra_dev_pgdata` (host port 55443) | **`ekagra_c1par` in `ekagra-c1par_pgdata`, own network, no host port** |
| `GET /version` → `build_id` | `ekagraai-unified-c1-c4-v1` | `ekagra-local-development` | **`ekagra-c1-console-parallel`** |
| Research data folder | its own | `local-artifacts/ekagra-dev` | **`local-artifacts/ekagra-parallel`** |
| Session secret | its own | dev default | **own random secret (`.env.parallel`)** |
This script and this file never touch the C3 site.

## Which hostname to use in the browser (cookies)
Browsers keep cookies per **hostname, not per port**. Open the parallel site as **`http://localhost:18100`** and the dev site as **`http://127.0.0.1:18090`** so their session cookies do not overwrite each other. (The C3 site on `127.0.0.1:8000` shares a cookie jar with the dev site on `127.0.0.1:18090`; that pre-dates this deployment and is unchanged — use a private window for one of them if you switch between them mid-session.)

## What is identical to the dev site, what differs
Identical: the code (same worktree; the installed package and `studies/` are fingerprint-identical), the Dockerfile, and **all application settings** (14 settings compared by hash on the running containers: provider URL/key/models, `EKAGRA_TUTOR_CLAIM_VALIDATION=observe`, `ENABLE_RESEARCH_VERSION_SELECTION=true`, study switches, capture settings, `APP_ENV`, study dir). The application's own defaults are unchanged: **V3 + original bank**; V4 and `C2_BANK_V2` only via the operator console.
Different (isolation only): port, container names, network, database, volume, research folder, session secret, `APP_BUILD_ID`.
**Provider: both the dev and the parallel site are wired to the same real provider.** Any Tutor/Judge turn on either site spends credits. To work without cost use `scripts/parallel_site.sh use-stub PORT` (see below).

## Files
`compose.parallel.yaml` · `.env.parallel` (git-ignored; random DB password and session secret; mode 600; created once) · `scripts/parallel_site.sh` · `scripts/review_sites.sh` · `tools/research/verify_parallel_site.py`.

## Start / stop / update (parallel site)
```
cd ekagra-c1-console
scripts/parallel_site.sh start     # build if needed and start; keeps existing data; prints /version
scripts/parallel_site.sh status    # containers, port, /version (read-only)
scripts/parallel_site.sh logs [app|db]
scripts/parallel_site.sh stop      # stop containers, data kept
scripts/parallel_site.sh down      # remove containers, data kept (volume + research folder)
scripts/parallel_site.sh update     # rebuild the image from the CURRENT worktree, recreate ONLY the app container (database untouched)
scripts/parallel_site.sh use-stub 8766   # provider -> local scripted stub on host port 8766 (no cost), recreates the app container
scripts/parallel_site.sh use-provider    # back to the same provider settings as the dev site
scripts/parallel_site.sh destroy-data-yes-really   # deletes ONLY this site's database volume and research folder
```
The script can only operate the `ekagra-c1par` project (name and compose file are fixed inside it).
Free scripted stub for no-cost sessions: `PYTHONPATH=src:. python tools/research/c2_scripted_tutor_stub.py --port 8766`, then `scripts/parallel_site.sh use-stub 8766`; stop the stub and run `use-provider` when finished (the site cannot answer Tutor turns while pointed at a stopped stub).

## Keeping dev and parallel consistent (do this after every code change)
```
scripts/review_sites.sh check   # read-only: build ids + code fingerprints of both containers vs this worktree
scripts/review_sites.sh sync    # rebuild + recreate the app container of BOTH sites (restarts both apps; databases untouched), then check
```
The dev site's compose command **needs `EKAGRA_DEV_APP_PORT=18090 EKAGRA_DEV_DB_PORT=55443`**; without them compose would recreate the dev database on port 55433 (already used) and the dev site would go down. `sync` already sets them. The C3 site is not part of this script.

## Verification performed on 2026-11-29 (`tools/research/verify_parallel_site.py`, evidence in `docs/audits/c2/phase4_7/evidence/parallel_site_verification.json`)
Run with the parallel site pointed at the scripted stub (no provider call). 15 checks, all passed: build id; health; static asset byte-equality; default-configuration launch; session created in the parallel DB; default contract V3; **all 20 P3 moves displayed their authored text in order**; effort rating; assessment submitted, evaluated and **passed → SECTION_COMPLETE**; one assessment response, one effort rating, 20 tutor messages persisted; every call succeeded; no browser errors; V4 + `C2_BANK_V2` pin shown as EXPERIMENTAL and recorded as configuration D; the other sites' `/version` unchanged. Export audit of that session: 20 C2 Tutor calls, all `observe`, all `OBSERVE_ONLY`, validator `ekagra.tutor_claims.v1`.
The parallel database therefore contains these **test sessions** (scripted text, not learner data). `destroy-data-yes-really` empties it if you want a clean review database.

## Rollback
`scripts/parallel_site.sh down` removes the parallel containers; delete `compose.parallel.yaml`, `.env.parallel`, `scripts/parallel_site.sh` and `local-artifacts/ekagra-parallel` to remove every trace. Nothing else was changed (dev compose gained only the two review settings described in the dev site notes).
