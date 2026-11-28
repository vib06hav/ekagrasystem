#!/usr/bin/env python3
"""Count how many model calls one COMPLETE pass through C2 makes per pedagogy, by driving the real orchestration with the deterministic fake provider
(no network, no provider, in-memory SQLite).  Produces COUNTS ONLY - no prices, no provider or model choice.  The scripted driver gives each guided move
exactly one learner reply and one post-approval doubt per section, so real sessions with more doubts/clarifications will make more calls.
  PYTHONPATH=src:. python tools/research/c2_rehearsal_call_budget.py --out docs/audits/c2/phase4_7/evidence"""
import argparse, collections, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]


def count(pedagogy):
    import tests.test_unified_c1_c4_sqlite_runtime as rt
    from sqlalchemy import select
    from solo_harness.db.models import LLMCall
    db = rt._db()
    try:
        rt._run_complete_study(db, pedagogy)
        by = collections.Counter()
        for call in db.scalars(select(LLMCall)).all():
            audit = (call.request_payload or {}).get("audit") or {}
            move = audit.get("pilot_move_id") or ""
            if move.startswith("C2."):
                by[("C2", call.purpose)] += 1
            elif call.purpose == "JUDGE":
                by[("all_sections", "JUDGE")] += 1            # the subjective-assessment Judge: one per section (4 in the full-course driver), so 1 for C2
        return {f"{s}:{p}": n for (s, p), n in sorted(by.items())}
    finally:
        rt._close_db(db)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    rep = {"basis": "deterministic scripted driver; counts only; includes the full-course driver's C2 section", "per_pedagogy": {p: count(p) for p in ("P1", "P2", "P3")}}
    (out / "rehearsal_call_counts.json").write_text(json.dumps(rep, indent=2))
    print(json.dumps(rep, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
