#!/usr/bin/env python
"""D2/D3 experiment: run the labelled Judge pool through several Judges and record every output.

Sends the LIVE Judge prompt (controlled_c1_judge_prompt, unchanged) for each pool item to each arm. Arms differ only in model and/or the
output schema (live: decision then guidance; experimental: reasoning FIRST, to test the decision-before-reasoning hypothesis).
All traffic goes through the Phase 4 budget-enforcing proxy; the real key never leaves that process and is never printed.

  python -m experiments.phase5.judge_experiment --env-file PATH --out DIR --arms lite:2,sonnet:1 [--pilot 6] [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests" / "e2e"))
sys.path.insert(0, str(ROOT))

import httpx  # noqa: E402
from pydantic import BaseModel, ConfigDict, Field  # noqa: E402

from c1_e2e_support.real_provider import PROXY_KEY, RealProviderProxy, load_provider_config  # noqa: E402
from experiments.phase5.judge_pool import POOL, fingerprint  # noqa: E402
from solo_harness.runtime.controlled_executor import contract, instance  # noqa: E402
from solo_harness.runtime.v051_conversation import ConversationJudgeOutput, controlled_c1_judge_prompt  # noqa: E402


class ReasoningFirstJudgeOutput(BaseModel):
    """EXPERIMENTAL schema: identical fields to the live output plus `reasoning`, emitted BEFORE the decision."""
    model_config = ConfigDict(extra="forbid")
    reasoning: str = Field(min_length=1, max_length=3000)
    decision: Literal["CONTINUE", "ADVANCE", "HOLD"]
    guidance: str = Field(min_length=1, max_length=4000)


ARMS = {  # name -> (model, schema)
    "lite": ("google/gemini-3.5-flash-lite", ConversationJudgeOutput),
    "lite_reasonfirst": ("google/gemini-3.5-flash-lite", ReasoningFirstJudgeOutput),
    "sonnet": ("anthropic/claude-sonnet-5.5", ConversationJudgeOutput),
    "gpt5mini": ("gpt-5-mini", ConversationJudgeOutput),
    "haiku": ("anthropic/claude-haiku-5.5", ConversationJudgeOutput),
}
TRACE = lambda move_id, sub, ready: {"pilot_move_id": move_id, "pilot_response_mode": "MOVE", "subsection_id": sub, "pedagogy_id": "P2", "ready_for_judge": ready}  # noqa: E731


def build_prompt(item: dict) -> str:
    """The exact prompt the live Judge would receive for this reviewed exchange (no previously-approved-move evidence)."""
    sub, index, move_id = item["subsection"], item["index"], item["move"]
    moves = contract("C1")["subsections"][sub]["moves_by_pedagogy"]["P2"]
    move = moves[index]
    assert move["id"] == move_id
    dialogue, n = [], 0
    def add(role, content, trace=None):
        nonlocal n
        n += 1
        dialogue.append({"id": f"m{n}", "role": role, "content": content, "instructional_trace": trace})
    if item["question"]:
        add("TUTOR", item["question"], TRACE(move_id, sub, False))
        add("LEARNER", item["learner"])
    for text in item["tutor"]:
        add("TUTOR", text, TRACE(move_id, sub, True))
    return controlled_c1_judge_prompt(None, {}, dialogue, instance(sub, "P2"), move, index, index == len(moves) - 1, {})


def call(proxy_url: str, arm: str, item: dict, repeat: int) -> dict:
    model, schema = ARMS[arm]
    prompt = build_prompt(item)
    body = {"model": model, "temperature": 0, "max_tokens": 6000, "messages": [{"role": "system", "content": prompt}],
            "response_format": {"type": "json_schema", "json_schema": {"name": "ConversationJudgeOutput", "strict": True, "schema": schema.model_json_schema()}}}
    out = {"arm": arm, "model": model, "id": item["id"], "repeat": repeat, "expected": item["expected"], "category": item["category"]}
    started = time.perf_counter()
    try:
        r = httpx.post(proxy_url + "/chat/completions", json=body, headers={"Authorization": f"Bearer {PROXY_KEY}"}, timeout=180)
        out["latency_ms"] = int((time.perf_counter() - started) * 1000)
        out["status"] = r.status_code
        if r.status_code != 200:
            out["error"] = r.text[:200]
            return out
        payload = r.json()
        message = payload["choices"][0]["message"]
        raw = message.get("parsed") or message.get("content")
        parsed = json.loads(raw) if isinstance(raw, str) else raw
        usage = payload.get("usage") or {}
        out.update(decision=parsed.get("decision"), guidance=parsed.get("guidance"), reasoning=parsed.get("reasoning"),
                   prompt_tokens=usage.get("prompt_tokens"), completion_tokens=usage.get("completion_tokens"),
                   reasoning_tokens=(usage.get("completion_tokens_details") or {}).get("reasoning_tokens"), cost=usage.get("cost"))
    except Exception as exc:                                           # noqa: BLE001
        out["error"] = f"{type(exc).__name__}: {str(exc)[:160]}"
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--env-file", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--arms", default="lite:2", help="comma list name:repeats, e.g. lite:2,sonnet:1")
    ap.add_argument("--pilot", type=int, default=0, help="only the first N non-ambiguous items per arm (cost probe)")
    ap.add_argument("--max-cost", type=float, default=90.0)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--dry-run", action="store_true", help="use a local deterministic stub instead of the real provider")
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    if args.dry_run:
        from c1_e2e_support.stub_provider import API_KEY, StubProvider
        import c1_e2e_support.stub_provider as sp
        upstream = StubProvider().start()
        cfg = {"base_url": upstream.base_url, "api_key": API_KEY}
        stub_cleanup = upstream.stop
    else:
        cfg, stub_cleanup = load_provider_config(args.env_file), (lambda: None)
    proxy = RealProviderProxy(cfg["base_url"], cfg["api_key"], max_calls=5000, max_cost=args.max_cost).start()
    items = [i for i in POOL if i["expected"] != "AMBIGUOUS"] + [i for i in POOL if i["expected"] == "AMBIGUOUS"]
    if args.pilot:
        items = items[:args.pilot]
    plan = [(a.split(":")[0], int(a.split(":")[1]) if ":" in a else 1) for a in args.arms.split(",")]
    jobs = [(arm, item, rep) for arm, reps in plan for rep in range(1, reps + 1) for item in items]
    print(f"pool fingerprint {fingerprint()} | items {len(items)} | jobs {len(jobs)} | cap {args.max_cost} INR", flush=True)
    lock, done = threading.Lock(), [0]
    sink = open(out / "judge_results.jsonl", "a")
    def run(job):
        arm, item, rep = job
        rec = call(proxy.base_url, arm, item, rep)
        with lock:
            sink.write(json.dumps(rec, sort_keys=True) + "\n"); sink.flush()
            done[0] += 1
            if done[0] % 25 == 0 or proxy.budget_exhausted:
                print(f"  {done[0]}/{len(jobs)} done | spent {proxy.spent:.2f} INR", flush=True)
        return rec
    try:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            results = list(pool.map(run, jobs))
    finally:
        sink.close(); proxy.stop(); stub_cleanup()
    (out / "run_meta.json").write_text(json.dumps({"fingerprint": fingerprint(), "arms": plan, "jobs": len(jobs), "proxy": proxy.summary(),
                                                    "models": {k: v[0] for k, v in ARMS.items()}}, indent=2))
    errors = [r for r in results if "error" in r]
    print("DONE", json.dumps(proxy.summary()), "| errors:", len(errors), flush=True)
    for e in errors[:3]: print("  error sample:", e["arm"], e["id"], e.get("error"))


if __name__ == "__main__":
    main()
