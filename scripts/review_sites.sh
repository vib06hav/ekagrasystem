#!/usr/bin/env bash
# Keep the two C1-console REVIEW sites identical to this worktree:
#     dev site       http://127.0.0.1:18090   (compose project ekagra-c1dev, compose.dev.yaml)
#     parallel site  http://localhost:18100   (compose project ekagra-c1par, compose.parallel.yaml)
# The C3 site on port 8000 (project ekagrasystem, other worktree) is NEVER touched by this script (not even read, except nothing: it is not listed here).
#
#   scripts/review_sites.sh check   READ-ONLY: build ids, and a fingerprint of the installed package + studies in each container compared with this worktree
#   scripts/review_sites.sh sync    rebuild + recreate ONLY the app container of the dev site and of the parallel site from the CURRENT worktree
#                                   (databases untouched), then run `check`.  This RESTARTS both app containers.
set -euo pipefail
cd "$(dirname "$0")/.."
FP='import hashlib,os,sys
root=sys.argv[1]; h=hashlib.sha256(); n=0
for d,ds,fs in os.walk(root):
    ds[:]=sorted(x for x in ds if x!="__pycache__")
    for f in sorted(fs):
        if f.endswith(".pyc"): continue
        p=os.path.join(d,f); h.update(os.path.relpath(p,root).encode()); h.update(open(p,"rb").read()); n+=1
print(h.hexdigest()[:20], n)'
check() {
  local want_pkg want_studies bad=0
  want_pkg=$(python3 -c "$FP" src/solo_harness); want_studies=$(python3 -c "$FP" studies)
  echo "worktree: HEAD $(git rev-parse --short HEAD) + uncommitted changes | package $want_pkg | studies $want_studies"
  for spec in "ekagra-c1dev-app-1:18090:ekagra-local-development" "ekagra-c1par-app:18100:ekagra-c1-console-parallel"; do
    IFS=: read -r c port build <<<"$spec"
    got_build=$(curl -s --max-time 4 "http://127.0.0.1:$port/version" | python3 -c "import sys,json;print(json.load(sys.stdin).get('build_id'))" 2>/dev/null || echo unreachable)
    pkgdir=$(docker exec "$c" python -c 'import solo_harness,os;print(os.path.dirname(solo_harness.__file__))')
    got_pkg=$(docker exec "$c" python -c "$FP" "$pkgdir"); got_studies=$(docker exec "$c" python -c "$FP" /app/studies)
    status=OK; [ "$got_build" = "$build" ] && [ "$got_pkg" = "$want_pkg" ] && [ "$got_studies" = "$want_studies" ] || { status=MISMATCH; bad=1; }
    echo "$status  $c  port $port  build_id=$got_build  package $got_pkg  studies $got_studies"
  done
  return $bad
}
case "${1:-}" in
  check) check ;;
  sync)
    # dev site: the two port variables are REQUIRED (without them compose would try to move the database to 55433 and the site would go down)
    EKAGRA_DEV_APP_PORT=18090 EKAGRA_DEV_DB_PORT=55443 docker compose -f compose.dev.yaml --env-file ../ekagrasystem/dev.env -p ekagra-c1dev build app
    EKAGRA_DEV_APP_PORT=18090 EKAGRA_DEV_DB_PORT=55443 docker compose -f compose.dev.yaml --env-file ../ekagrasystem/dev.env -p ekagra-c1dev up -d --no-deps app
    scripts/parallel_site.sh update
    sleep 20; check ;;
  *) sed -n 2,11p "$0"; exit 2 ;;
esac
