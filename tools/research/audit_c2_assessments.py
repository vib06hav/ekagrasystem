"""Structural audit of the two C2 assessment banks (Phase 4.4).  Read-only: neither bank is modified.  Computes comparable, MEASURABLE properties
(clarity proxies, answer-cue heuristics, key-position balance, validators, format, coverage); difficulty and construct validity need learner data.
Usage (repo root): PYTHONPATH=src python tools/research/audit_c2_assessments.py [--out DIR]"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from solo_harness.runtime import fixed_assessment as fa

ROOT = Path(__file__).resolve().parents[2]
ORIGINAL = ROOT / "studies/networks_error_detection_parity_f1/v0.5/11_FIXED_ASSESSMENTS/C2.json"
CANDIDATE = ROOT / "src/solo_harness/studies/c2_assessment_bank_v2_candidate.json"
COVERAGE = {"MCQ1": ["C2.1.O02"], "MCQ2": ["C2.3.O02", "C2.3.O03", "C2.3.O04"], "MCQ3": ["C2.2.O03", "C2.2.O04", "C2.2.O05"]}
ORIGINAL_COVERAGE = {"MCQ1": ["C2.1.O02"], "MCQ2": ["C2.3.O02", "C2.3.O03"], "MCQ3": ["C2.4.O01", "C2.4.O02"]}   # as documented in the Phase 4.1 proposal (7/23 total with SUB1)
SUB1_OBJ = ["C2.4.O01", "C2.4.O02", "C2.4.O04", "C2.4.O05"]


def item_rows(bank, label):
    rows = []
    for sid in "ABC":
        rec = bank["sets"][sid]
        for q, p in zip(rec["public"]["mcqs"], rec["private"]["mcqs"]):
            texts = [o["text"] for o in q["options"]]
            key_text = next(o["text"] for o in q["options"] if o["id"] == p["correct_option_id"])
            lens = [len(t.split()) for t in texts]
            rows.append({"bank": label, "set": rec["set_id"], "item": q["id"], "role": p["role"], "stem_words": len(q["stem"].split()), "has_grid": "grid" in q,
                         "option_words": lens, "key_is_longest": len(key_text.split()) == max(lens) and lens.count(max(lens)) == 1,
                         "key_option_authored": p["correct_option_id"], "option_format": "grid_rows" if all(" / " in t for t in texts) else "statement",
                         "stem_option_word_overlap": round(sum(1 for w in set(key_text.lower().split()) if w in q["stem"].lower().split()) / max(1, len(set(key_text.lower().split()))), 2)})
    return rows


def main(argv):
    orig, cand = json.loads(ORIGINAL.read_text(encoding="utf-8")), json.loads(CANDIDATE.read_text(encoding="utf-8"))
    fa.validate_fixed_bank(orig, "C2")
    fa.validate_c2_bank_v2(cand)
    rows = item_rows(orig, "original") + item_rows(cand, "C2_BANK_V2")
    sub1_same = all(json.dumps(orig["sets"][s]["public"]["subjective"], sort_keys=True) == json.dumps(cand["sets"][s]["public"]["subjective"], sort_keys=True)
                    and json.dumps(orig["sets"][s]["private"]["subjective_resolved"], sort_keys=True) == json.dumps(cand["sets"][s]["private"]["subjective_resolved"], sort_keys=True) for s in "ABC")
    summary = {"validators": {"original": "validate_fixed_bank PASS", "C2_BANK_V2": "validate_c2_bank_v2 PASS"}, "sub1_byte_identical_in_all_sets": sub1_same,
               "hashes": {"original": hashlib.sha256(ORIGINAL.read_bytes()).hexdigest(), "candidate": hashlib.sha256(CANDIDATE.read_bytes()).hexdigest()},
               "objectives_covered": {"original (documented)": sorted({o for v in ORIGINAL_COVERAGE.values() for o in v} | set(SUB1_OBJ)), "C2_BANK_V2 (documented)": sorted({o for v in COVERAGE.values() for o in v} | set(SUB1_OBJ))}}
    for label in ("original", "C2_BANK_V2"):
        sub = [r for r in rows if r["bank"] == label]
        summary[label] = {"mcq_count": len(sub), "mean_stem_words": round(sum(r["stem_words"] for r in sub) / len(sub), 1),
                          "key_is_longest_rate": f"{sum(r['key_is_longest'] for r in sub)}/{len(sub)}",
                          "authored_key_positions": {i: sorted({r['set'][-1] + ':' + r['key_option_authored'] for r in sub if r['item'] == i}) for i in ("MCQ1", "MCQ2", "MCQ3")},
                          "formats": sorted({r["item"] + ":" + r["option_format"] for r in sub}), "roles": sorted({r["role"] for r in sub})}
    out = Path(argv[argv.index("--out") + 1]) if "--out" in argv else ROOT / "docs/audits/c2/phase4_4/evidence"
    out.mkdir(parents=True, exist_ok=True)
    (out / "assessment_audit.json").write_text(json.dumps({"summary": summary, "items": rows}, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
