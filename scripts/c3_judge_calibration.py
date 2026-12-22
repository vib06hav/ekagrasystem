"""C3 V1.7 (rule R2) real-Judge calibration harness. Run it with the app's Python 3.12 environment (see docs).

Modes (exactly one):
  --dry-run   (default) Build the exact Judge requests for the selected benchmark cases and report counts, sizes, a token estimate and
              leak checks. NO network, NO provider, NO database, nothing is written unless --out is given.
  --score DIR Score previously recorded raw outputs (DIR/raw/<case_id>.json) against the benchmark. No network.
  --run       Send ONLY the selected cases to a real provider. Needs --provider, --model, --max-calls and
              --confirm "I approve N provider calls to PROVIDER/MODEL". Refused otherwise, before any client is created.

Safety: no database access, no learner records or sessions touched, one attempt per case (no retries), API key read from the
environment by the app's settings and never printed, logged or written; request bodies are not stored (only their size and hash).
The benchmark is synthetic and its labels are references, not independent human ground truth (see label_status)."""
import argparse
import asyncio
import hashlib
import json
import os
import re
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BANK = ROOT / "local-artifacts/c3_content_development/v1_7/EKAGRAAI_C3_ASSESSMENT_BANK_A_B_C_V1.7_4MCQ_1SUB_REVIEW_CANDIDATE.json"
DEFAULT_BENCH = ROOT / "local-artifacts/c3_content_development/v1_7/calibration/benchmark_v1_7.json"
MARK = "[V051_BLIND_SUBJECTIVE_JUDGE_CONTEXT]\n"
ELEMENTS = ("E1", "E2", "E3a", "E3b", "E3c", "M", "A", "N")


class RefusedError(SystemExit):
    pass


def load_cases(bench_path, only=None, limit=None):
    data = json.loads(Path(bench_path).read_text())
    cases = [c for c in data["cases"] if not only or c["case_id"] in only or c["category"] in only or c["assessment_set"] + "-" in only]
    return cases[:limit] if limit else cases


# --------------------------------------------------------------------------------------------- request building (no network)
def build_requests(cases, bank, compiled):
    """-> {case_id: dict(messages, resolved, prompt, context)} using exactly the production builder and the frozen item."""
    from solo_harness.runtime import count_driven_assessment as cd
    from solo_harness.runtime.assessment_snapshot import thaw
    from solo_harness.runtime.v051_assessment import v051_judge_messages
    out, frozen = {}, {}
    for case in cases:
        sid = case["assessment_set"]
        if sid not in frozen:
            package = cd.freeze_candidate_set(bank, "calibration", "C3", sid)
            question = next(q for q in package["private"]["questions"] if q["type"] == "SUBJECTIVE")
            public = next(q for q in package["public"]["questions"] if q["type"] == "SUBJECTIVE")
            frozen[sid] = (thaw(question["resolved"]), public["prompt"])
        resolved, prompt = frozen[sid]
        messages = v051_judge_messages(compiled, resolved, prompt, case["learner_response"])
        out[case["case_id"]] = {"messages": messages, "resolved": resolved, "prompt": prompt,
                                "context": {"rule": resolved["contract"]["scoring_rule"]["id"], "response": case["learner_response"], "prompt": prompt}}
    return out


def leak_problems(case, built):
    """Checks that a request carries the learner response and the contract but no benchmark labels or offline material."""
    content = "".join(m.content for m in built["messages"]); problems = []
    if case["learner_response"] and json.dumps(case["learner_response"], ensure_ascii=False)[1:-1] not in content:      # the request embeds it as compact JSON
        problems.append("learner response missing from the request")
    for needle in ("offline_test_fixtures", "offline_calibration_examples", "developer_reference", "intended_judgment", "intended_score", "expected_outcome",
                   "human_reference_required_for", "label_status", case["reason"][:60]):
        if needle and needle in content:
            problems.append(f"request contains {needle!r}")
    return problems


def dry_run(cases, bank, compiled, price_in=None, price_out=None, max_output_tokens=6000):
    built = build_requests(cases, bank, compiled); rows = []
    for case in cases:
        b = built[case["case_id"]]; chars = sum(len(m.content) for m in b["messages"])
        rows.append({"case_id": case["case_id"], "set": case["assessment_set"], "request_chars": chars, "approx_input_tokens": chars // 4, "rule": b["context"]["rule"], "problems": leak_problems(case, b)})
    tin = sum(r["approx_input_tokens"] for r in rows); tout = max_output_tokens * len(rows)
    report = {"mode": "dry-run", "network_calls": 0, "cases": len(rows), "approx_input_tokens_total": tin, "max_output_tokens_total": tout,
              "rules": sorted({r["rule"] for r in rows}), "problems": [(r["case_id"], r["problems"]) for r in rows if r["problems"]], "rows": rows}
    if price_in is not None and price_out is not None:
        report["estimated_cost_usd_upper_bound"] = round(tin / 1e6 * price_in + tout / 1e6 * price_out, 4)
        report["cost_note"] = "upper bound: full max_tokens assumed for every output; prices are the caller's, not looked up"
    else:
        report["estimated_cost_usd_upper_bound"] = None; report["cost_note"] = "pass --price-in/--price-out (USD per 1M tokens) for an estimate; no price is assumed"
    return report


# --------------------------------------------------------------------------------------------- evaluation (no network)
_CELL = re.compile(r"R\d+C\d+")


def consistency_flags(data):
    """Calibration-side diagnostics on one raw Judge output (the backend validator is NOT changed and does not do this):
    cell names in an E1/E2 evidence quote that are missing from cells_read, and a ``reason`` that says M is not satisfied
    while the structured field says satisfied (or the reverse). Flags are reported, never used to change a score."""
    flags = []
    try:
        for name in ("E1", "E2"):
            el = data["elements"][name]
            missing = sorted(set(_CELL.findall(el.get("evidence") or "")) - set(el.get("cells_read") or []))
            if missing:
                flags.append(f"{name}: evidence names cells that are not in cells_read")
        mech, reason = data.get("mechanism"), str(data.get("reason") or "")
        if mech:
            says_not = re.search(r"\bM\b[^.]{0,40}\bnot satisfied|mechanism[^.]{0,40}\bnot satisfied", reason, re.I)
            says_yes = re.search(r"\bM\b[^.]{0,40}\bis satisfied|mechanism \(M\) (?:is )?satisfied", reason, re.I) and not says_not
            if says_not and mech.get("explained") == "satisfied":
                flags.append("reason says M is not satisfied but mechanism.explained is satisfied")
            if says_yes and mech.get("explained") != "satisfied":
                flags.append("reason says M is satisfied but mechanism.explained is not satisfied")
    except (KeyError, TypeError, AttributeError):
        flags.append("output too incomplete for consistency checks")
    return flags


def evaluate_one(case, raw_text, built):
    """Backend-validate one recorded raw Judge output. Returns a result row (no learner text in it)."""
    from solo_harness.runtime import c3_contract_judge as c3
    row = {"case_id": case["case_id"], "set": case["assessment_set"], "category": case["category"], "label_status": case["label_status"], "expected": case["expected"],
           "parsed": False, "backend_valid": False, "problems": [], "predicted": None}
    try:
        data = json.loads(raw_text) if isinstance(raw_text, str) else raw_text
        out = c3.V05C3ContractJudgment.model_validate(data)
        row["parsed"] = True
    except Exception as exc:                       # schema violation: never scored
        row["problems"] = ["schema: " + type(exc).__name__]
        return row
    problems, score = c3.validate_judgment(out, built["resolved"]["case"], built["context"])
    row["problems"], row["backend_valid"] = problems, not problems
    e = out.elements
    pred = {k: getattr(e, k).decision for k in ("E1", "E2", "E3a", "E3b", "E3c")}
    if out.mechanism and out.number_conclusion:
        pred.update(M=out.mechanism.explained, A=out.mechanism.applied_decision, N=out.number_conclusion.decision)
    pred["score"] = score if not problems else None
    pred["judge_proposed_score"] = out.subjective_points
    pred["hold"] = None if out.contradiction.classification == "none" else out.contradiction.classification
    row["predicted"] = pred
    row["consistency_flags"] = consistency_flags(data)
    return row


def summarise(rows):
    n = len(rows); valid = [r for r in rows if r["backend_valid"]]
    el_agree = {k: [0, 0] for k in ELEMENTS}
    for r in valid:
        for k in ELEMENTS:
            if k in r["predicted"]:
                el_agree[k][1] += 1; el_agree[k][0] += r["predicted"][k] == r["expected"][k]
    def outcome(d): return "hold" if d["hold"] else d["score"]
    exact = [r for r in valid if outcome(r["predicted"]) == outcome(r["expected"])]
    false2 = [r["case_id"] for r in valid if outcome(r["predicted"]) == 2 and outcome(r["expected"]) != 2]
    false0 = [r["case_id"] for r in valid if outcome(r["predicted"]) == 0 and outcome(r["expected"]) not in (0, "hold")]
    holds_unexpected = [r["case_id"] for r in valid if r["predicted"]["hold"] and not r["expected"]["hold"]]
    holds_missed = [r["case_id"] for r in valid if not r["predicted"]["hold"] and r["expected"]["hold"]]
    det = [r for r in valid if r["label_status"] == "deterministic"]
    return {"cases": n, "parsed": sum(r["parsed"] for r in rows), "backend_valid": len(valid), "backend_rejected": [(r["case_id"], r["problems"][:2]) for r in rows if not r["backend_valid"]],
            "score_or_hold_agreement": f"{len(exact)}/{len(valid)}", "element_agreement": {k: f"{a}/{t}" for k, (a, t) in el_agree.items()},
            "consistency_flags": {r["case_id"]: r["consistency_flags"] for r in rows if r.get("consistency_flags")}, "false_score_2": false2, "false_zero": false0, "unexpected_holds": holds_unexpected, "missed_holds": holds_missed,
            "deterministic_label_agreement": f"{sum(outcome(r['predicted']) == outcome(r['expected']) for r in det)}/{len(det)}",
            "caveat": "Agreement with reference labels only. 'needs_human_reference' labels are not independent ground truth; this is not calibration evidence until humans confirm them."}


def score_dir(directory, cases, bank, compiled):
    built = build_requests(cases, bank, compiled); rows = []
    for case in cases:
        path = Path(directory) / "raw" / f"{case['case_id']}.json"
        record = json.loads(path.read_text()) if path.is_file() else {"raw_output": None}
        raw = record.get("raw_output")
        rows.append(evaluate_one(case, raw, built[case["case_id"]]) if raw else {"case_id": case["case_id"], "set": case["assessment_set"], "category": case["category"], "label_status": case["label_status"],
                                                                         "expected": case["expected"], "parsed": False, "backend_valid": False, "problems": ["no output recorded"], "predicted": None})
    return rows, summarise(rows)


# --------------------------------------------------------------------------------------------- real run (guarded)
def check_run_authorisation(args, n_cases):
    if not (args.provider and args.model and args.max_calls):
        raise RefusedError("REFUSED: --run needs --provider, --model and --max-calls")
    if n_cases > args.max_calls:
        raise RefusedError(f"REFUSED: {n_cases} cases selected but --max-calls is {args.max_calls}")
    want = f"I approve {n_cases} provider calls to {args.provider}/{args.model}"
    if args.confirm != want:
        raise RefusedError(f"REFUSED: --confirm must be exactly: {want!r}")
    if not args.out:
        raise RefusedError("REFUSED: --out DIR is required so raw outputs are recorded")


async def real_run(cases, bank, compiled, args):
    os.environ["LLM_PROVIDER"] = args.provider
    from solo_harness.config import get_settings
    from solo_harness.runtime.ai import CanonicalMessage, LLMRequest, OpenAICompatibleClient, _decode
    from solo_harness.runtime import c3_contract_judge as c3
    get_settings.cache_clear() if hasattr(get_settings, "cache_clear") else None
    settings = get_settings()
    client = OpenAICompatibleClient(settings)
    if not client.api_key:
        raise RefusedError("REFUSED: no API key in the environment for this provider (nothing was sent)")
    built = build_requests(cases, bank, compiled); out = Path(args.out); (out / "raw").mkdir(parents=True, exist_ok=True); rows = []
    schema = c3.V05C3ContractJudgment
    async with client.connection_pool():
        for case in cases:
            b = built[case["case_id"]]
            request = LLMRequest("JUDGE", uuid.uuid4(), uuid.uuid4(), 0, args.provider, args.model, tuple(CanonicalMessage.model_validate(m.model_dump()) for m in b["messages"]),
                                 schema.__name__, "1.0", schema.model_json_schema(), {"temperature": settings.judge_temperature, "max_tokens": settings.judge_max_output_tokens},
                                 settings.llm_request_timeout_seconds, {"calibration": True, "case_id": case["case_id"]})
            prepared = client.prepare(request); started = time.perf_counter(); record = {"case_id": case["case_id"], "request_sha256": hashlib.sha256(prepared.body_text.encode()).hexdigest(), "request_bytes": len(prepared.body_text)}
            try:
                raw = await client.send(prepared)
                record.update(status_code=raw.status_code, finish_reason=getattr(raw, "finish_reason", None), raw_response_text=raw.raw_response_text,
                              usage=(raw.response_payload or {}).get("usage"), provider_request_id=raw.provider_request_id)
                candidate = raw.structured_candidate
                record["raw_output"] = _decode(candidate)
            except Exception as exc:                  # one attempt only; the failure is recorded, never retried
                record.update(error=type(exc).__name__, error_message=str(exc)[:200], raw_output=None)
            record["latency_s"] = round(time.perf_counter() - started, 2)
            (out / "raw" / f"{case['case_id']}.json").write_text(json.dumps(record, indent=1))
            rows.append(evaluate_one(case, record["raw_output"], b) if record.get("raw_output") else {"case_id": case["case_id"], "backend_valid": False, "parsed": False, "problems": [record.get("error", "no output")],
                                                                                              "expected": case["expected"], "label_status": case["label_status"], "predicted": None, "set": case["assessment_set"], "category": case["category"]})
    return rows


def _compile():
    from solo_harness.studies.scientific_v051 import load_scientific_v051
    from solo_harness.studies.v051_native_compiler import compile_v051
    return compile_v051(load_scientific_v051(ROOT / "studies/networks_error_detection_parity_f1/v0.5"))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true"); mode.add_argument("--run", action="store_true"); mode.add_argument("--score", metavar="DIR")
    ap.add_argument("--bank", default=str(DEFAULT_BANK)); ap.add_argument("--benchmark", default=str(DEFAULT_BENCH)); ap.add_argument("--only", nargs="*"); ap.add_argument("--limit", type=int)
    ap.add_argument("--provider", choices=("openrouter", "aicredits")); ap.add_argument("--model"); ap.add_argument("--max-calls", type=int); ap.add_argument("--confirm"); ap.add_argument("--out")
    ap.add_argument("--price-in", type=float); ap.add_argument("--price-out", type=float)
    args = ap.parse_args(argv)
    cases = load_cases(args.benchmark, set(args.only) if args.only else None, args.limit)
    if args.run:
        check_run_authorisation(args, len(cases))                       # refuses before anything is built or sent
    bank = json.loads(Path(args.bank).read_text()); compiled = _compile()
    if args.run:
        rows = asyncio.run(real_run(cases, bank, compiled, args)); summary = summarise(rows)
        Path(args.out, "summary.json").write_text(json.dumps({"rows": rows, "summary": summary}, indent=1))
        print(json.dumps(summary, indent=1)); return 0
    if args.score:
        rows, summary = score_dir(args.score, cases, bank, compiled); print(json.dumps(summary, indent=1)); return 0
    report = dry_run(cases, bank, compiled, args.price_in, args.price_out)
    if args.out:
        Path(args.out).mkdir(parents=True, exist_ok=True); Path(args.out, "dry_run.json").write_text(json.dumps(report, indent=1))
    print(json.dumps({k: v for k, v in report.items() if k != "rows"}, indent=1)); return 1 if report["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
