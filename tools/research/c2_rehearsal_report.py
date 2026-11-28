#!/usr/bin/env python3
"""Turn one or more session exports from a C2 rehearsal into review tables (offline; reads exports only; no database, no provider, no credential).

  PYTHONPATH=src python tools/research/c2_rehearsal_report.py --export s1.json s2.json --out rehearsal_report/

Outputs (all blank in the 'human_*' columns - a person fills those in; the tool never labels anything as correct):
  rehearsal_turns.csv    one row per Tutor call: identity, mode, stage, disposition, would_have_been_blocked, latency, the learner turn that preceded it, the text delivered
  rehearsal_claims.csv   one row per extracted claim of the FIRST Tutor attempt: sentence, category, attribute, verdict, reason, would_block, + human agree/disagree columns
  rehearsal_summary.json counts only (turns, verdict distribution, would-block rate, latency); explicitly NOT accuracy until the human columns are filled
Real-model precision/recall can only be computed AFTER a person labels the turns/claims (suggested: every would-block turn + a random 25% of the rest).
"""
import argparse, csv, json, statistics, sys
from pathlib import Path


def load(paths):
    for p in paths:
        yield p, json.loads(Path(p).read_text())


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--export", nargs="+", required=True); ap.add_argument("--out", required=True); a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    turns, claims, summary = [], [], {"sessions": 0, "tutor_calls_c2": 0, "validated_calls": 0, "not_validated": 0, "would_block_turns": 0, "technical_holds": 0,
                                       "verdicts": {}, "by_pedagogy": {}, "latency_ms_median": None}
    lat = []
    for path, doc in load(a.export):
        data = doc["data"]; summary["sessions"] += 1
        section = data.get("tutor_claim_validation") or {"calls": [], "configuration": {}}
        cfg = section.get("configuration", {})
        recs = {r["llm_call_id"]: r for r in section["calls"]}
        msgs = {m["llm_call_id"]: m for m in data.get("messages", []) if m.get("llm_call_id")}
        all_msgs = sorted(data.get("messages", []), key=lambda m: (m["attempt_id"], m["sequence_no"]))
        for call in data.get("llm_calls", []):
            audit = (call.get("request_payload") or {}).get("audit") or {}
            move = str(audit.get("pilot_move_id", ""))
            if call.get("purpose") != "TUTOR" or not move.startswith("C2."):
                continue
            summary["tutor_calls_c2"] += 1
            rec = recs.get(call["id"])
            cv = (call.get("request_payload") or {}).get("claim_validation") or {}
            first = (cv.get("attempts") or [{}])[0]
            would_block = bool(first.get("blocking_claim_ids"))
            msg = msgs.get(call["id"])
            prior = next((m for m in reversed([x for x in all_msgs if x["attempt_id"] == call["attempt_id"] and x["sequence_no"] < (msg["sequence_no"] if msg else 10**9)]) if m["role"] == "LEARNER"), None)
            if rec:
                summary["validated_calls"] += 1
            else:
                summary["not_validated"] += 1
            summary["would_block_turns"] += would_block
            summary["technical_holds"] += bool(rec and rec["technical_hold"])
            ped = move.split("-")[1] if "-" in move else "?"
            summary["by_pedagogy"][ped] = summary["by_pedagogy"].get(ped, 0) + 1
            if call.get("latency_ms") is not None:
                lat.append(call["latency_ms"])
            turns.append({"export": Path(path).name, "session_id": call["session_id"], "configuration_id": cfg.get("configuration_id"), "teaching_version": cfg.get("teaching_version"),
                          "assessment_bank": cfg.get("assessment_bank_version"), "llm_call_id": call["id"], "move_id": move, "response_mode": audit.get("pilot_response_mode"),
                          "stage": first.get("stage"), "validation_mode": rec["validation_mode"] if rec else None, "disposition": rec["final_disposition"] if rec else "NOT_VALIDATED",
                          "outcome": rec["outcome"] if rec else None, "call_status": call.get("status"), "would_have_been_blocked_at_first_attempt": would_block,
                          "correction_attempts": rec["correction_attempts"] if rec else None, "technical_hold": bool(rec and rec["technical_hold"]),
                          "latency_ms": call.get("latency_ms"), "validation_ms": rec["validation_ms"] if rec else None,
                          "preceding_scripted_learner_turn": (prior or {}).get("content_text", ""), "delivered_text": (msg or {}).get("content_text", ""),
                          "human_reveals_answer(Y/N)": "", "human_false_or_unsupported_statement_present(Y/N)": "", "human_note": ""})
            for c in first.get("claims", []):
                summary["verdicts"][c["verdict"]] = summary["verdicts"].get(c["verdict"], 0) + 1
                claims.append({"llm_call_id": call["id"], "move_id": move, "stage": first.get("stage"), "sentence": c.get("sentence"), "category": c.get("category"),
                               "attribute": c.get("attribute"), "subject": c.get("subject"), "asserted": json.dumps(c.get("asserted")), "verdict": c.get("verdict"),
                               "reason": c.get("reason"), "critical": c.get("critical"), "would_block": c.get("id") in (first.get("blocking_claim_ids") or []),
                               "human_validator_verdict_correct(Y/N/unclear)": "", "human_if_N_what_is_true": ""})
    summary["latency_ms_median"] = statistics.median(lat) if lat else None
    summary["note"] = "counts only; NOT accuracy. Accuracy needs the human_* columns."
    for name, rows in (("rehearsal_turns.csv", turns), ("rehearsal_claims.csv", claims)):
        with open(out / name, "w", newline="") as fh:
            if rows:
                w = csv.DictWriter(fh, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    (out / "rehearsal_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
