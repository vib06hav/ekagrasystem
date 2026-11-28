#!/usr/bin/env python3
"""Evaluate the runtime Tutor-claim validator against the hand-labelled set (no provider, no network, no DB).

  PYTHONPATH=src python tools/research/c2_claim_eval.py --out docs/audits/c2/phase4_6/evidence

Reports case-level (BLOCK vs ALLOW) and claim-level metrics and separates EXTRACTION failures (a labelled claim never extracted / spurious claim extracted)
from VALIDATION failures (claim extracted but wrong verdict).  The labels in c2_claim_eval_set.py are independent of the validator; this script never
derives a label from validator output.  Synthetic data: NOT an estimate of real-model accuracy.
"""
import argparse, collections, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from c2_claim_eval_set import CASES, HOLDOUT  # noqa: E402
from solo_harness.runtime import tutor_claims as t  # noqa: E402

CID = "EKAGRAAI_CONTROLLED_C2_V4"
FAMILY = {"transform": "change", "changed_positions": "change", "changed_count": "change", "position_change": "change",
          "premature_disclosure": "premature", "p3_interaction": "premature"}
VERDICTS = ["VERIFIED", "CONTRADICTED", "UNSUPPORTED", "UNVERIFIABLE", "PREMATURE"]


def family(a):
    return FAMILY.get(a, a)


def evidence_for(move, mode):
    from solo_harness.runtime.controlled_executor import contract
    mv = next(m for c in contract("C2", CID)["subsections"].values() for p in c["moves_by_pedagogy"].values() for m in p if m["id"] == move)
    guided = mv["learner_response_policy"] == "guided"
    replies, ready = {"auto": (1, True) if guided else (0, False), "question": (0, False), "hint": (1, False), "explain": (1, True)}[mode]
    return t.build_evidence(CID, move, replies=replies, ready_for_judge=ready)


def evaluate(CASES=CASES):
    cases, tp = [], collections.Counter()
    claim_conf = collections.defaultdict(collections.Counter)
    extraction = collections.Counter()
    for cid, cat, move, mode, text, exp_action, exp_claims, learner in CASES:
        ev = evidence_for(move, mode)
        claims, d = t.validate_text(text, ev, learner)
        pred_action = "BLOCK" if d.action == t.CORRECT else "ALLOW"
        pool = list(claims)
        rows = []
        for attr, verdict in exp_claims:
            fam = family(attr)
            hit = next((c for c in pool if family(c.attribute) == fam and (verdict != t.PREMATURE or c.verdict == t.PREMATURE or True)), None)
            if verdict == t.PREMATURE:                          # any premature claim counts as the match
                hit = next((c for c in pool if c.verdict == t.PREMATURE), hit)
            if hit is None:
                extraction["missed_expected_claim"] += 1
                rows.append({"expected": [attr, verdict], "result": "EXTRACTION_MISS"})
                claim_conf[verdict]["(not extracted)"] += 1
                continue
            pool.remove(hit)
            extraction["matched_claim"] += 1
            ok = hit.verdict == verdict
            claim_conf[verdict][hit.verdict] += 1
            rows.append({"expected": [attr, verdict], "predicted": [hit.attribute, hit.verdict], "result": "OK" if ok else "VERDICT_ERROR", "reason": hit.reason[:110]})
        spurious = [c for c in pool if c.verdict != t.NOT_APPLICABLE]
        for c in spurious:
            extraction["spurious_claim"] += 1
            if c.verdict in (t.CONTRADICTED, t.PREMATURE) or (c.verdict == t.UNSUPPORTED and c.critical):
                extraction["spurious_blocking_claim"] += 1
        cases.append({"id": cid, "category": cat, "move": move, "mode": mode, "text": text, "expected_action": exp_action, "predicted_action": pred_action,
                      "case_result": ("TP" if exp_action == pred_action == "BLOCK" else "TN" if exp_action == pred_action == "ALLOW" else "FP" if pred_action == "BLOCK" else "FN"),
                      "claims": rows, "spurious": [[c.attribute, c.verdict, c.sentence[:80], c.reason[:100]] for c in spurious]})
        tp[cases[-1]["case_result"]] += 1
    TP, TN, FP, FN = (tp[k] for k in ("TP", "TN", "FP", "FN"))
    div = lambda a, b: round(a / b, 4) if b else None   # noqa: E731
    exp_by_verdict = collections.Counter(v for *_, ec, _l in [(0, 0, 0, 0, 0, 0, c[6], 0) for c in CASES] for _a, v in ec)
    detect = {}
    for v in ("CONTRADICTED", "PREMATURE", "UNVERIFIABLE", "VERIFIED"):
        n = exp_by_verdict[v]
        found = sum(1 for case in cases for r in case["claims"] if r["expected"][1] == v and r["result"] == "OK")
        extracted = sum(1 for case in cases for r in case["claims"] if r["expected"][1] == v and r["result"] != "EXTRACTION_MISS")
        detect[v] = {"expected": n, "extracted": extracted, "correct_verdict": found, "extraction_recall": div(extracted, n), "end_to_end_recall": div(found, n)}
    claims_total = extraction["matched_claim"] + extraction["missed_expected_claim"]
    pred_unver = sum(1 for case in cases for r in case["claims"] if r.get("predicted", [0, 0])[1] == "UNVERIFIABLE")
    by_cat = {}
    for case in cases:
        b = by_cat.setdefault(case["category"], collections.Counter())
        b[case["case_result"]] += 1
        for r in case["claims"]:
            b["claims_" + r["result"]] += 1
    report = {"validator_version": t.VALIDATOR_VERSION, "contract": CID, "cases": len(cases), "expected_claims": claims_total,
              "case_level": {"TP": TP, "TN": TN, "FP": FP, "FN": FN, "precision": div(TP, TP + FP), "recall": div(TP, TP + FN), "false_positive_rate": div(FP, FP + TN),
                             "false_negative_rate": div(FN, FN + TP), "accuracy": div(TP + TN, len(cases))},
              "claim_level": {"extraction_recall": div(extraction["matched_claim"], claims_total), "extraction_misses": extraction["missed_expected_claim"],
                              "spurious_claims": extraction["spurious_claim"], "spurious_blocking_claims": extraction["spurious_blocking_claim"],
                              "verdict_accuracy_given_extracted": div(sum(1 for c in cases for r in c["claims"] if r["result"] == "OK"), extraction["matched_claim"]),
                              "validation_errors_given_extracted": sum(1 for c in cases for r in c["claims"] if r["result"] == "VERDICT_ERROR"),
                              "predicted_unverifiable_rate_of_extracted": div(pred_unver, extraction["matched_claim"])},
              "per_verdict": detect, "verdict_confusion_expected_rows": {k: dict(v) for k, v in claim_conf.items()},
              "by_category": {k: dict(v) for k, v in sorted(by_cat.items())}, "cases_detail": cases}
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    r = evaluate()
    (out / "claim_eval_report.json").write_text(json.dumps(r, indent=2))
    h = evaluate(HOLDOUT)
    (out / "claim_eval_holdout_report.json").write_text(json.dumps(h, indent=2))
    print("HOLDOUT", json.dumps({k: h[k] for k in ("cases", "expected_claims", "case_level", "claim_level")}))
    print(json.dumps({k: r[k] for k in ("cases", "expected_claims", "case_level", "claim_level")}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
