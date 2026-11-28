#!/usr/bin/env python3
"""Offline harness for the Phase 4.5 runtime Tutor-claim validator (no provider, no network, no database).

  PYTHONPATH=src python tools/research/c2_runtime_validation_check.py --out <dir>

1. False-positive sweep: every authored move of every C2 contract version is validated as if a Tutor had spoken it at its own stage (must never block).
2. Robustness: hostile / malformed / very long inputs must neither crash nor stall.
3. Latency: per-message validation time (p50/p95/max) over the corpus.
Exit code 0 = clean, 1 = a false positive, a crash or a latency budget breach.  The existing content audit (tools/research/c2_content_integrity.py) is unchanged.
"""
import argparse, json, statistics, sys, time
from pathlib import Path

from solo_harness.runtime import tutor_claims as t
from solo_harness.runtime.controlled_executor import CONTRACT_FILES, contract

BUDGET_MS = 50.0
HOSTILE = ["", " ", "\n\n\n", "0" * 5000, "1" * 5000, "01" * 2500, "R1C1 " * 800, "position 3, " * 600, ("100101 has four 1s. " * 200),
           "‮100101‬ has four 1s", "１００１０１ has four ones", "100101" * 400, "(((((" * 500, "a" * 20000, "Row " + "1, " * 3000 + "fails",
           "the " * 4000, "if " * 2000 + "100101", "100101 has " + "four " * 2000 + "1s"]


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); args = ap.parse_args(argv)
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    timings, blocked, checked = [], [], 0
    for cid in CONTRACT_FILES["C2"]:
        for sub, cell in contract("C2", cid)["subsections"].items():
            for ped, moves in cell["moves_by_pedagogy"].items():
                for mv in moves:
                    guided = mv["learner_response_policy"] == "guided"
                    ev = t.build_evidence(cid, mv["id"], replies=1 if guided else 0, ready_for_judge=guided)
                    start = time.perf_counter(); _, d = t.validate_text(mv["exact_delivery"], ev); timings.append((time.perf_counter() - start) * 1000)
                    checked += 1
                    if d.action != t.DELIVER:
                        blocked.append({"contract": cid, "move": mv["id"], "claims": [c.as_dict() for c in d.blocking]})
    crashes, hostile = [], []
    ev = t.build_evidence("EKAGRAAI_CONTROLLED_C2_V4", "C2.3-P1-M03", replies=0)
    for i, text in enumerate(HOSTILE):
        start = time.perf_counter()
        try:
            t.validate_text(text, ev)
        except Exception as exc:                          # noqa: BLE001
            crashes.append({"case": i, "error": repr(exc)[:200]})
        hostile.append({"case": i, "chars": len(text), "ms": round((time.perf_counter() - start) * 1000, 2)})
    ordered = sorted(timings)
    report = {"validator_version": t.VALIDATOR_VERSION, "authored_messages_checked": checked, "false_positives": blocked,
              "latency_ms": {"p50": round(statistics.median(ordered), 3), "p95": round(ordered[int(len(ordered) * 0.95) - 1], 3), "max": round(ordered[-1], 3), "budget": BUDGET_MS},
              "hostile_inputs": hostile, "crashes": crashes, "hostile_max_ms": max(h["ms"] for h in hostile),
              "provider_calls": 0, "database_access": False}
    (out / "runtime_validation_check.json").write_text(json.dumps(report, indent=2))
    print(json.dumps({k: report[k] for k in ("authored_messages_checked", "latency_ms", "hostile_max_ms")}, indent=1), f"false_positives={len(blocked)} crashes={len(crashes)}")
    return 1 if blocked or crashes or report["hostile_max_ms"] > 2000 or report["latency_ms"]["max"] > BUDGET_MS else 0


if __name__ == "__main__":
    sys.exit(main())
