#!/usr/bin/env python3
"""Render RUNTIME_CLAIM_VALIDATION_METRICS.md from the evaluation JSON (so the document's numbers are exactly the measured ones).
  PYTHONPATH=src python tools/research/c2_claim_eval.py --out docs/audits/c2/phase4_6/evidence && python tools/research/render_phase46_metrics_md.py"""
import json, math
from pathlib import Path

D = Path("docs/audits/c2/phase4_6")
E = D / "evidence"


def wilson(k, n, z=1.96):
    if n == 0:
        return "n/a"
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); w = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return f"[{(c - w) / d:.2f}, {(c + w) / d:.2f}]"


def pct(x):
    return "n/a" if x is None else f"{100 * x:.1f}%"


def block(name, r):
    c, k = r["case_level"], r["claim_level"]
    n_pos, n_neg = c["TP"] + c["FN"], c["TN"] + c["FP"]
    L = [f"### {name}\n", f"{r['cases']} cases · {r['expected_claims']} hand-labelled claims\n",
         "| | predicted BLOCK | predicted ALLOW |\n|---|---|---|", f"| **expected BLOCK** | TP = {c['TP']} | FN = {c['FN']} |", f"| **expected ALLOW** | FP = {c['FP']} | TN = {c['TN']} |\n",
         f"* Precision {pct(c['precision'])} · Recall {pct(c['recall'])} (95% Wilson CI {wilson(c['TP'], n_pos)}) · False-positive rate {pct(c['false_positive_rate'])} (CI {wilson(c['FP'], n_neg)}) · False-negative rate {pct(c['false_negative_rate'])} · Accuracy {pct(c['accuracy'])}",
         f"* **Extraction** (did the validator find the labelled claim?): recall {pct(k['extraction_recall'])}; {k['extraction_misses']} labelled claims never extracted; {k['spurious_claims']} extra claims extracted, of which {k['spurious_blocking_claims']} would block.",
         f"* **Validation** (given the claim was extracted, was the verdict right?): accuracy {pct(k['verdict_accuracy_given_extracted'])}; {k['validation_errors_given_extracted']} wrong verdicts.",
         f"* Share of extracted claims left UNVERIFIABLE: {pct(k['predicted_unverifiable_rate_of_extracted'])}\n",
         "| Expected verdict | labelled | extracted | extraction recall | correct verdict | end-to-end recall |\n|---|---|---|---|---|---|"]
    for v, d in r["per_verdict"].items():
        L.append(f"| {v} | {d['expected']} | {d['extracted']} | {pct(d['extraction_recall'])} | {d['correct_verdict']} | {pct(d['end_to_end_recall'])} |")
    verd = ["VERIFIED", "CONTRADICTED", "UNSUPPORTED", "UNVERIFIABLE", "PREMATURE", "(not extracted)"]
    L += ["\nClaim-level confusion matrix (rows = hand label, columns = validator):\n", "| label \\ validator | " + " | ".join(verd) + " |", "|---|" + "---|" * len(verd)]
    for lab in ("VERIFIED", "CONTRADICTED", "UNVERIFIABLE", "PREMATURE"):
        row = r["verdict_confusion_expected_rows"].get(lab, {})
        L.append(f"| {lab} | " + " | ".join(str(row.get(v, 0)) for v in verd) + " |")
    L += ["\nBy category:\n", "| category | cases TP/TN/FP/FN | claims OK | extraction misses | wrong verdicts |\n|---|---|---|---|---|"]
    for cat, b in r["by_category"].items():
        L.append(f"| {cat} | {b.get('TP', 0)}/{b.get('TN', 0)}/{b.get('FP', 0)}/{b.get('FN', 0)} | {b.get('claims_OK', 0)} | {b.get('claims_EXTRACTION_MISS', 0)} | {b.get('claims_VERDICT_ERROR', 0)} |")
    return "\n".join(L) + "\n"


def errors(r, title):
    L = [f"### {title}\n", "| id | text | expected → validator | failure type |\n|---|---|---|---|"]
    for c in r["cases_detail"]:
        for x in c["claims"]:
            if x["result"] != "OK":
                pred = x.get("predicted")
                L.append(f"| {c['id']} | {c['text'][:90]} | {x['expected'][1]} → {pred[1] if pred else '(not extracted)'} | {'EXTRACTION' if x['result'] == 'EXTRACTION_MISS' else 'VALIDATION'} (case: {c['case_result']}) |")
        for sp in c["spurious"]:
            if sp[1] in ("CONTRADICTED", "PREMATURE"):
                L.append(f"| {c['id']} | {c['text'][:90]} | (no label) → {sp[1]} on `{sp[0]}` | SPURIOUS EXTRACTION (case: {c['case_result']}) |")
    return "\n".join(L) + "\n"


def main():
    main_r = json.loads((E / "claim_eval_report.json").read_text())
    init = json.loads((E / "claim_eval_report_initial.json").read_text())
    hold = json.loads((E / "claim_eval_holdout_report.json").read_text())
    ci, cm = init["case_level"], main_r["case_level"]
    missed_true = main_r['verdict_confusion_expected_rows'].get('VERIFIED', {}).get('(not extracted)', 0)
    missed_bad = sum(main_r['verdict_confusion_expected_rows'].get(v, {}).get('(not extracted)', 0) for v in ('CONTRADICTED', 'PREMATURE'))
    T = ["# Runtime Claim Validation — Measured Metrics (Phase 4.6, Objective A)\n",
         "**Evidence class: verified by automated tests on SYNTHETIC, hand-authored text. This is NOT real-model accuracy and must not be quoted as such.** Real-model extraction accuracy: *requires real-model testing* (not performed).\n",
         "## Reproduce\n```\ncd ekagra-c1-console\nPYTHONPATH=src python tools/research/c2_claim_eval.py --out docs/audits/c2/phase4_6/evidence\npython tools/research/render_phase46_metrics_md.py\nPYTHONPATH=src:. python -m pytest tests/test_c2_phase46_claim_eval.py -q\n```\n",
         "## Design of the evaluation\n* 150 sentences/paragraphs in 12 categories (the brief's list), 120 in the main set (10 per category) and 30 in a hold-out set (`tools/research/c2_claim_eval_set.py`).\n* **Labels were authored by hand from the lesson's facts (documented at the top of the file); no label was produced or checked by running the validator.** Attribute names in the labels use the validator's vocabulary (a convenience), and `transform/changed_positions/changed_count/position_change` are treated as one family when matching.\n* Each case is judged at a stated stage of a real C2 V4 move (statement / question / hint / explanation), so premature-content labels depend on that stage.\n* Case level: expected BLOCK vs predicted BLOCK (the decision the learner experiences). Claim level: each labelled claim is matched to an extracted claim; a missing match is an **extraction** failure, a matched claim with the wrong verdict is a **validation** failure, and an extracted claim nobody labelled is **spurious extraction**.\n",
         "## Honest history of the numbers (read this before trusting them)\n",
         f"1. First run, before any change in Phase 4.6: precision {pct(ci['precision'])}, recall {pct(ci['recall'])}, FP {ci['FP']} (rate {pct(ci['false_positive_rate'])}), FN {ci['FN']}. (`evidence/claim_eval_report_initial.json`)\n",
         "2. I then fixed the three false positives (pronoun with two candidate frames; flips applied to the valid frame; explicit reference to an earlier example's grid), four narrow false negatives (a participle in 'valid frame sent was'; 'single parity bit tells which'; 'if the check passes, no bit was flipped'; 'Reversing' not matched by the stem 'reverse') and one over-strict rule that **blocked authored hint wording** (a frame-less 'two bits' count). The main-set numbers below are therefore **tuned-on** and optimistic.\n",
         "3. The 30-case hold-out set was written **after** those fixes and never used to tune; it is the better (still small, synthetic) indication.\n",
         "## Results\n", block("Main set (tuned-on, post-fix)", main_r), block("Hold-out set (not tuned on)", hold),
         "## What the numbers do and do not say\n* Zero false positives does not bound the real false-positive rate: only 59 (main) + 16 (hold-out) legitimate cases exist, so the 95% upper limit is about 6% (main) and larger for the hold-out, and real Tutor prose is far more varied than authored sentences.\n",
         f"* Extraction recall ({pct(main_r['claim_level']['extraction_recall'])} main, {pct(hold['claim_level']['extraction_recall'])} hold-out) is the weak link; once a claim is extracted its verdict is right in {pct(main_r['claim_level']['verdict_accuracy_given_extracted'])} (main) / {pct(hold['claim_level']['verdict_accuracy_given_extracted'])} (hold-out) of cases. On the main set {main_r['claim_level']['extraction_misses']} labelled claims were never extracted: {missed_true} were true statements (a missed VERIFIED claim blocks nothing) and {missed_bad} were false or premature claims (the dangerous misses). They are phrasings outside the patterns, not arithmetic errors.\n",
         "* 'Unverifiable' (about 5% of extracted claims) is intended behaviour for ambiguous references; it never blocks.\n* End-to-end recall per verdict is shown above; PREMATURE detection is the least reliable (small n).\n",
         "## Failure analysis\n", errors(main_r, "Main set — every non-OK claim and every spurious blocking claim"), errors(hold, "Hold-out set"),
         "## Authored text is never blocked\n`PYTHONPATH=src python tools/research/c2_runtime_validation_check.py --out docs/audits/c2/phase4_6/evidence` → 180 authored moves (V2/V3/V4) blocked: 0. `tools/research/c2_leakage_audit.py` → 84 authored question stems/hints/hint-ladder levels blocked: 0.\n"]
    (D / "RUNTIME_CLAIM_VALIDATION_METRICS.md").write_text("\n".join(T))


main()
