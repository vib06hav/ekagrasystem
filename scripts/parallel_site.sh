#!/usr/bin/env bash
# Operate the PARALLEL deployment of this worktree (compose project ekagra-c1par, http://localhost:18100).
# It can only ever touch the ekagra-c1par project: the project name and compose file are fixed below.  It never touches the dev site (18090,
# project ekagra-c1dev), the C3 site (8000, project ekagrasystem) or any other container.
#
#   scripts/parallel_site.sh start        build (if needed) and start; keeps existing data
#   scripts/parallel_site.sh update       rebuild the image from the CURRENT worktree and recreate only the app container (database untouched)
#   scripts/parallel_site.sh stop         stop the containers; data kept
#   scripts/parallel_site.sh down         remove the containers; data (volume) kept
#   scripts/parallel_site.sh status       containers, ports, /version of this site (read-only)
#   scripts/parallel_site.sh logs [app|db]
#   scripts/parallel_site.sh use-stub PORT   point this site's provider at a local scripted stub on host PORT (no cost); recreates the app container
#   scripts/parallel_site.sh use-provider    back to the SAME provider settings as the dev site (real provider: sessions will spend credits)
#   scripts/parallel_site.sh destroy-data-yes-really   delete ONLY this site's database volume and research folder
set -euo pipefail
cd "$(dirname "$0")/.."
PROJECT=ekagra-c1par
COMPOSE_FILE=compose.parallel.yaml
PORT=18100
DEV_ENV="../ekagrasystem/dev.env"      # same provider/capture settings as the dev site; contents are never read or printed here
PAR_ENV=".env.parallel"
[ -f "$PAR_ENV" ] || { echo "missing $PAR_ENV (isolation secrets). Create it first; see docs/PARALLEL_DEPLOYMENT.md" >&2; exit 2; }
ENVARGS=()
[ -f "$DEV_ENV" ] && ENVARGS+=(--env-file "$DEV_ENV") || echo "note: $DEV_ENV not found; provider settings stay empty" >&2
ENVARGS+=(--env-file "$PAR_ENV")
dc() { docker compose -f "$COMPOSE_FILE" "${ENVARGS[@]}" -p "$PROJECT" "$@"; }
status() {
  dc ps
  echo "--- /version (this site)"; curl -s --max-time 4 "http://127.0.0.1:$PORT/version" || echo "not reachable"; echo
}
case "${1:-}" in
  start)    mkdir -p local-artifacts/ekagra-parallel; dc up -d --build; status ;;
  update)   mkdir -p local-artifacts/ekagra-parallel; dc build app; dc up -d --no-deps app; status ;;
  stop)     dc stop ;;
  down)     dc down ;;
  status)   status ;;
  logs)     dc logs --tail=100 "${2:-app}" ;;
  use-stub) [ -n "${2:-}" ] || { echo "usage: use-stub PORT" >&2; exit 2; }
            EKAGRA_PAR_AICREDITS_BASE_URL="http://host.docker.internal:$2" EKAGRA_PAR_AICREDITS_API_KEY="e2e-c2-stub-not-a-secret" \
            EKAGRA_PAR_TUTOR_MODEL="scripted-stub" EKAGRA_PAR_JUDGE_MODEL="scripted-stub" dc up -d --no-deps app; status ;;
  use-provider) dc up -d --no-deps app; status ;;
  destroy-data-yes-really) dc down -v; rm -rf local-artifacts/ekagra-parallel ;;
  *) sed -n 2,16p "$0"; exit 2 ;;
esac
