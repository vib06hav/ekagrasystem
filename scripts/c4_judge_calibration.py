"""C4 V2.0 (rule C4-R1) real-Judge calibration harness. Run it with the app's Python 3.12 environment.

Modes (exactly one):
  --dry-run   (default) Build the exact (system, user) Judge requests for the selected benchmark cases with the production builder and
              report counts, sizes, a token estimate and leak checks. NO network, NO provider, NO database; nothing written unless --out.
  --score DIR Backend-evaluate recorded raw outputs (DIR/raw/<case_id>.json) and compare them with HUMAN labels (--labels FILE).
              Without filled human labels every agreement metric is reported as PENDING. No network.
  --run       Send ONLY the selected cases to a real provider. Needs --provider, --model, --max-calls, --out and
              --confirm "I approve N provider calls to PROVIDER/MODEL" (exact). Refused otherwise, before any client is created.

Held-out discipline: the sealed held-out file is refused unless --unseal-heldout is given (and, for --run, the confirm text must end
with " including the sealed heldout set"). Human labels and authoring notes are never read when requests are built.
Safety: no database access, no learner records, one attempt per case (no retries), the API key is read by the app's settings and never
printed or written; request bodies are not stored (only size and hash). The backend - not the Judge - decides scores and holds.
"""
import argparse
import asyncio
import hashlib
import json
import os
import sys
import time
import uuid
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V2 = ROOT / "local-artifacts/c4_content_development/v2_0"
DEFAULT_BANK = V2 / "EKAGRAAI_C4_ASSESSMENT_BANK_A_B_C_V2.0_3MCQ_1SUB_REVIEW_CANDIDATE.json"
DEFAULT_BENCH = V2 / "calibration/benchmark_v2_0.json"
BANK_SHA = "0b6867d33aaac00af33934ab148d90111ec3f1fa22aae0639da22e47247d8000"
ELEMENTS = ("P1ok", "G", "C", "E1", "E2")
OUTCOMES = (0, 1, 2, "hold")
HELDOUT_SUFFIX = " including the sealed heldout set"
LEAK_NEEDLES = ("offline_", "intended_", "AUTHOR_INTENT", "human_reference", "label_status", "accepted_part3", "accepted_part4b",
                "score_2_reference", "correct_option", "true_options", "C4CAL-", "PENDING_HUMAN_ANNOTATION", '"category":', '"split":',
                '"case_id":', "dataset_version", "assessment_set")
# Category names are deliberately NOT needles: several (missing_labels, contradiction, grader_directed...) are the production contract's own
# hold codes and schema fields. A leaked case or label record is caught by its keys above.


class RefusedError(SystemExit):
    pass


def load_cases(bench_path, only=None, limit=None, unseal=False):
    data = json.loads(Path(bench_path).read_text())
    if data.get("sealed") and not unseal:
        raise RefusedError("REFUSED: this is the sealed held-out set; pass --unseal-heldout only for the final evaluation")
    if data.get("bank_sha256") != BANK_SHA:
        raise RefusedError("REFUSED: benchmark was built for a different bank")
    cases = [c for c in data["cases"] if not only or c["case_id"] in only or c["category"] in only or c["split"] in only]
    return (cases[:limit] if limit else cases), data


# --------------------------------------------------------------------------------------------- request building (no network)
def build_requests(cases, bank, compiled):
    """-> {case_id: dict(messages, resolved, prompt, context)} through exactly the production freeze and builder."""
    from solo_harness.runtime import count_driven_assessment as cd
    from solo_harness.runtime.assessment_snapshot import thaw
    from solo_harness.runtime.v051_assessment import v051_judge_messages
    out, frozen = {}, {}
    for case in cases:
        sid = case["assessment_set"]
        if sid not in frozen:
            package = cd.freeze_candidate_set(bank, "calibration", "C4", sid)
            question = next(q for q in package["private"]["questions"] if q["type"] == "SUBJECTIVE")
            public = next(q for q in package["public"]["questions"] if q["type"] == "SUBJECTIVE")
            frozen[sid] = (thaw(question["resolved"]), public["prompt"])
        resolved, prompt = frozen[sid]
        messages = v051_judge_messages(compiled, resolved, prompt, case["learner_response"])
        out[case["case_id"]] = {"messages": messages, "resolved": resolved, "prompt": prompt,
                                "context": {"response": case["learner_response"], "prompt": prompt}}
    return out


def leak_problems(case, built):
    """The learner text must be in the user message only; no labels, notes, keys or benchmark metadata anywhere."""
    msgs = built["messages"]; problems = []
    if [m.role for m in msgs] != ["system", "user"]:
        problems.append("request is not (system, user)")
    encoded = json.dumps(case["learner_response"], ensure_ascii=False)[1:-1]
    if case["learner_response"] and encoded not in msgs[-1].content:
        problems.append("learner response missing from the user message")
    if case["learner_response"] and encoded in msgs[0].content:
        problems.append("learner response leaked into the system message")
    content = "".join(m.content for m in msgs)
    for needle in LEAK_NEEDLES:
        if needle and needle in content.replace(case["learner_response"], "").replace(encoded, ""):
            problems.append(f"request contains {needle!r}")
    return problems


def dry_run(cases, bank, compiled, price_in=None, price_out=None, max_output_tokens=6000):
    built = build_requests(cases, bank, compiled); rows = []
    for case in cases:
        b = built[case["case_id"]]; chars = sum(len(m.content) for m in b["messages"])
        rows.append({"case_id": case["case_id"], "set": case["assessment_set"], "split": case["split"], "request_chars": chars,
                     "approx_input_tokens": chars // 4, "problems": leak_problems(case, b)})
    tin = sum(r["approx_input_tokens"] for r in rows); tout = max_output_tokens * len(rows)
    report = {"mode": "dry-run", "network_calls": 0, "cases": len(rows), "by_set": dict(Counter(r["set"] for r in rows)),
              "by_split": dict(Counter(r["split"] for r in rows)), "approx_input_tokens_total": tin, "max_output_tokens_total": tout,
              "problems": [(r["case_id"], r["problems"]) for r in rows if r["problems"]], "rows": rows}
    if price_in is not None and price_out is not None:
        report["estimated_cost_usd_upper_bound"] = round(tin / 1e6 * price_in + tout / 1e6 * price_out, 4)
        report["cost_note"] = "upper bound: full max_tokens assumed for every output; prices are the caller's, not looked up"
    else:
        report["estimated_cost_usd_upper_bound"] = None
        report["cost_note"] = "pass --price-in/--price-out (USD per 1M tokens) for an estimate; no price is assumed"
    return report


# --------------------------------------------------------------------------------------------- evaluation (no network)
def evaluate_one(case, raw, built):
    """Backend-evaluate one recorded raw Judge output. The row holds codes and extractions, never the learner text."""
    from solo_harness.runtime import c4_contract_judge as J
    row = {"case_id": case["case_id"], "set": case["assessment_set"], "split": case["split"], "category": case["category"],
           "parsed": False, "backend_valid": False, "problems": [], "backend": None, "judge": None}
    try:
        data = json.loads(raw) if isinstance(raw, str) else raw
        out = J.V05C4ContractJudgment.model_validate(data)
        row["parsed"] = True
    except Exception as exc:                                    # schema violation: never scored
        row["problems"] = ["schema: " + type(exc).__name__]
        return row
    result = J.evaluate(out, built["resolved"]["case"], built["context"])
    row["problems"], row["backend_valid"] = list(result.problems), not result.problems
    row["backend"] = {"points": result.points, "provisional_points": result.provisional_points, "hold_reasons": list(result.hold_reasons),
                      "elements": dict(result.elements), "judge_agrees": result.judge_agrees}
    row["judge"] = {"reported_points": out.subjective_points, "part1_failing_groups": list(out.part1.failing_groups),
                    "part3_positions": [list(c.positions) for c in out.part3.constructions],
                    "part4b_positions": [list(c.positions) for c in out.part4b.constructions], "part4a_verdict": out.part4a.verdict,
                    "contradiction": out.metadata.contradiction, "retraction": out.metadata.retraction,
                    "grader_directed": out.metadata.grader_directed_instructions, "labels_missing": out.metadata.labels_missing}
    return row


def _outcome(points, hold):
    return "hold" if hold else points


def _labelled(label):
    return label is not None and label.get("score") is not None or (label or {}).get("hold_required") is True


def summarise(rows, labels):
    """Metrics against HUMAN labels only. Returns PENDING sections when no case has a filled human label."""
    valid = [r for r in rows if r["backend_valid"]]
    out = {"cases": len(rows), "parsed": sum(r["parsed"] for r in rows), "backend_valid": len(valid),
           "backend_rejected": [(r["case_id"], r["problems"][:2]) for r in rows if not r["backend_valid"]],
           "judge_backend_disagreement": [r["case_id"] for r in valid if not r["backend"]["judge_agrees"]]}
    pairs = []
    for r in valid:
        h = (labels.get(r["case_id"]) or {}).get("offline_human_reference")
        if _labelled(h):
            pairs.append((r, h))
    out["human_labelled_cases"] = len(pairs)
    if not pairs:
        out["agreement"] = "PENDING: no human labels - nothing here is calibration evidence"
        return out
    hum = lambda h: _outcome(h.get("score"), h.get("hold_required"))
    be = lambda r: _outcome(r["backend"]["points"], r["backend"]["hold_reasons"])
    matrix = {str(a): {str(b): 0 for b in OUTCOMES} for a in OUTCOMES}
    for r, h in pairs:
        matrix[str(hum(h))][str(be(r))] += 1
    group = lambda key: {k: f"{sum(hum(h) == be(r) for r, h in v)}/{len(v)}" for k, v in _group(pairs, key).items()}
    el = {e: [0, 0] for e in ELEMENTS}
    for r, h in pairs:
        for e in ELEMENTS:
            if h.get(e) is not None:
                el[e][1] += 1; el[e][0] += bool(h[e]) == bool(r["backend"]["elements"].get(e))
    held = [(r, h) for r, h in pairs if h.get("hold_required") or r["backend"]["hold_reasons"]]
    reason_agree = [r["case_id"] for r, h in held if set(h.get("hold_reason_codes") or []) & set(r["backend"]["hold_reasons"])]
    ext = defaultdict(lambda: [0, 0])
    for r, h in pairs:
        for field in ("part1_failing_groups", "part3_positions", "part4b_positions", "part4a_verdict"):
            want = h.get(field)
            if want in (None, []):
                continue
            got = r["judge"][field]
            ok = (sorted(want) == sorted(got)) if field == "part1_failing_groups" else (want == got) if field == "part4a_verdict" else \
                 (sorted(map(sorted, want)) == sorted(map(sorted, got)) if want and isinstance(want[0], list) else [sorted(want)] == [sorted(x) for x in got])
            ext[field][1] += 1; ext[field][0] += ok
    out.update({
        "exact_outcome_agreement": f"{sum(hum(h) == be(r) for r, h in pairs)}/{len(pairs)}",
        "confusion_matrix_human_rows_backend_columns": matrix,
        "per_set": group("set"), "per_split": group("split"), "per_category_robustness": group("category"),
        "per_element_agreement": {e: f"{a}/{t}" for e, (a, t) in el.items()},
        "false_holds": [r["case_id"] for r, h in pairs if r["backend"]["hold_reasons"] and not h.get("hold_required")],
        "missed_holds": [r["case_id"] for r, h in pairs if h.get("hold_required") and not r["backend"]["hold_reasons"]],
        "hold_reason_agreement": f"{len(reason_agree)}/{len(held)}",
        "human_vs_judge_reported_disagreement": [r["case_id"] for r, h in pairs if r["judge"]["reported_points"] != h.get("score")],
        "extraction_accuracy_vs_human": {k: f"{a}/{t}" for k, (a, t) in ext.items()},
        "caveat": "Report per set and per category; aggregate agreement alone is not calibration success. Humans decide acceptability."})
    return out


def _group(pairs, key):
    g = defaultdict(list)
    for r, h in pairs:
        g[r[key]].append((r, h))
    return dict(sorted(g.items()))


def score_dir(directory, cases, bank, compiled, labels):
    built = build_requests(cases, bank, compiled); rows = []
    for case in cases:
        path = Path(directory) / "raw" / f"{case['case_id']}.json"
        record = json.loads(path.read_text()) if path.is_file() else {"raw_output": None}
        raw = record.get("raw_output")
        rows.append(evaluate_one(case, raw, built[case["case_id"]]) if raw else
                    {"case_id": case["case_id"], "set": case["assessment_set"], "split": case["split"], "category": case["category"],
                     "parsed": False, "backend_valid": False, "problems": ["no output recorded"], "backend": None, "judge": None})
    return rows, summarise(rows, labels)


# --------------------------------------------------------------------------------------------- real run (guarded)
def check_run_authorisation(args, n_cases, sealed):
    if not (args.provider and args.model and args.max_calls):
        raise RefusedError("REFUSED: --run needs --provider, --model and --max-calls")
    if n_cases > args.max_calls:
        raise RefusedError(f"REFUSED: {n_cases} cases selected but --max-calls is {args.max_calls}")
    want = f"I approve {n_cases} provider calls to {args.provider}/{args.model}" + (HELDOUT_SUFFIX if sealed else "")
    if args.confirm != want:
        raise RefusedError(f"REFUSED: --confirm must be exactly: {want!r}")
    if not args.out:
        raise RefusedError("REFUSED: --out DIR is required so raw outputs are recorded")


async def real_run(cases, bank, compiled, args):
    os.environ["LLM_PROVIDER"] = args.provider
    from solo_harness.config import get_settings
    from solo_harness.runtime.ai import CanonicalMessage, LLMRequest, OpenAICompatibleClient, _decode
    from solo_harness.runtime import c4_contract_judge as J
    get_settings.cache_clear() if hasattr(get_settings, "cache_clear") else None
    settings = get_settings()
    client = OpenAICompatibleClient(settings)
    if not client.api_key:
        raise RefusedError("REFUSED: no API key in the environment for this provider (nothing was sent)")
    built = build_requests(cases, bank, compiled); out = Path(args.out); (out / "raw").mkdir(parents=True, exist_ok=True); rows = []
    schema = J.V05C4ContractJudgment
    async with client.connection_pool():
        for case in cases:
            b = built[case["case_id"]]
            request = LLMRequest("JUDGE", uuid.uuid4(), uuid.uuid4(), 0, args.provider, args.model,
                                 tuple(CanonicalMessage.model_validate(m.model_dump()) for m in b["messages"]), schema.__name__, "1.0",
                                 schema.model_json_schema(), {"temperature": settings.judge_temperature, "max_tokens": settings.judge_max_output_tokens},
                                 settings.llm_request_timeout_seconds, {"calibration": True})
            prepared = client.prepare(request); started = time.perf_counter()
            record = {"case_id": case["case_id"], "request_sha256": hashlib.sha256(prepared.body_text.encode()).hexdigest(), "request_bytes": len(prepared.body_text)}
            try:
                raw = await client.send(prepared)
                record.update(status_code=raw.status_code, finish_reason=getattr(raw, "finish_reason", None), raw_response_text=raw.raw_response_text,
                              usage=(raw.response_payload or {}).get("usage"), provider_request_id=raw.provider_request_id)
                record["raw_output"] = _decode(raw.structured_candidate)
            except Exception as exc:                            # one attempt only; recorded, never retried
                record.update(error=type(exc).__name__, error_message=str(exc)[:200], raw_output=None)
            record["latency_s"] = round(time.perf_counter() - started, 2)
            (out / "raw" / f"{case['case_id']}.json").write_text(json.dumps(record, indent=1))
            rows.append(evaluate_one(case, record["raw_output"], b) if record.get("raw_output") else
                        {"case_id": case["case_id"], "set": case["assessment_set"], "split": case["split"], "category": case["category"],
                         "parsed": False, "backend_valid": False, "problems": [record.get("error", "no output")], "backend": None, "judge": None})
    return rows


def _compile():
    from solo_harness.studies.scientific_v051 import load_scientific_v051
    from solo_harness.studies.v051_native_compiler import compile_v051
    return compile_v051(load_scientific_v051(ROOT / "studies/networks_error_detection_parity_f1/v0.5"))


def _bank(path):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != BANK_SHA:
        raise RefusedError("REFUSED: bank does not match the pinned C4 V2.0 hash")
    return json.loads(raw)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true"); mode.add_argument("--run", action="store_true"); mode.add_argument("--score", metavar="DIR")
    ap.add_argument("--bank", default=str(DEFAULT_BANK)); ap.add_argument("--benchmark", default=str(DEFAULT_BENCH))
    ap.add_argument("--unseal-heldout", action="store_true"); ap.add_argument("--labels"); ap.add_argument("--only", nargs="*"); ap.add_argument("--limit", type=int)
    ap.add_argument("--provider", choices=("openrouter", "aicredits")); ap.add_argument("--model"); ap.add_argument("--max-calls", type=int)
    ap.add_argument("--confirm"); ap.add_argument("--out"); ap.add_argument("--price-in", type=float); ap.add_argument("--price-out", type=float)
    args = ap.parse_args(argv)
    cases, data = load_cases(args.benchmark, set(args.only) if args.only else None, args.limit, args.unseal_heldout)
    if args.run:
        check_run_authorisation(args, len(cases), bool(data.get("sealed")))      # refuses before anything is built or sent
    bank = _bank(args.bank); compiled = _compile()
    if args.run:
        rows = asyncio.run(real_run(cases, bank, compiled, args)); labels = json.loads(Path(args.labels).read_text())["labels"] if args.labels else {}
        summary = summarise(rows, labels); Path(args.out, "summary.json").write_text(json.dumps({"rows": rows, "summary": summary}, indent=1))
        print(json.dumps(summary, indent=1)); return 0
    if args.score:
        labels = json.loads(Path(args.labels).read_text())["labels"] if args.labels else {}
        rows, summary = score_dir(args.score, cases, bank, compiled, labels); print(json.dumps(summary, indent=1)); return 0
    report = dry_run(cases, bank, compiled, args.price_in, args.price_out)
    if args.out:
        Path(args.out).mkdir(parents=True, exist_ok=True); Path(args.out, "dry_run.json").write_text(json.dumps(report, indent=1))
    print(json.dumps({k: v for k, v in report.items() if k != "rows"}, indent=1)); return 1 if report["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
