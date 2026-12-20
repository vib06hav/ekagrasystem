"""Closed-loop Tutor/Conversation Judge reasoning audit, using project prompt builders.
Run from the repository root. No database writes or participant sessions.
The unit is one recorded teaching move, replayed independently under each arm.
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import hashlib
import json
import os
import random
import statistics
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import httpx
from dotenv import dotenv_values
from solo_harness.runtime import controlled_executor as executor
from solo_harness.runtime import controlled_c1_isolated_pilot as c1
from solo_harness.runtime import controlled_c2_isolated_pilot as c2
from solo_harness.runtime import controlled_c3_pilot_prompts as c3
from solo_harness.runtime import controlled_c4_isolated_pilot as c4
from solo_harness.studies import controlled_c2, controlled_c4
from solo_harness.runtime.v051_conversation import ConversationJudgeOutput, V051TutorOutput

ARMS = {"A": ("default", "default"), "B": ("low", "default"),
        "C": ("default", "low"), "D": ("low", "low")}
MODULES = {"C1": c1, "C2": c2, "C3": c3, "C4": c4}
SCHEMAS = {"TUTOR": V051TutorOutput, "CONVERSATION_JUDGE": ConversationJudgeOutput}
MAX_REVIEWS = 6  # Matches _MAX_AUTONOMOUS_REVIEWS in the supplied runtime.
VERSION = "closed-loop-move-audit-v1"


def now():
    return datetime.now(timezone.utc).isoformat()


def append_json(path, record):
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def read_jsonl(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def csv_write(path, rows, fields):
    temp = path.with_suffix(".tmp")
    with temp.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    temp.replace(path)


def parse_context(prompt):
    # The recorded prompt has exactly one isolated context before OUTPUT_SCHEMA.
    prefix, _ = prompt.rsplit("\n[OUTPUT_SCHEMA]\n", 1)
    _, payload = prefix.rsplit("_CONTEXT]\n", 1)
    return json.loads(payload)


def build_cases(document):
    cases = []
    for session in document["sessions"]:
        if session["mode"] != "teaching":
            continue
        section, pedagogy = session["section"], session["pedagogy"]
        module = MODULES[section]
        catalog = module.contract() if section != "C3" else executor.contract("C3")
        judges = [c for c in session["model_calls"] if c["purpose"] == "CONVERSATION_JUDGE"]
        if not judges:
            raise ValueError(f"No Judge model configuration in {session['session']}")
        groups = {}
        for call in session["model_calls"]:
            if call["purpose"] not in SCHEMAS:
                continue
            move_id = call["audit"]["pilot_move_id"]
            groups.setdefault(move_id, []).append(call)
        for move_id, calls in groups.items():
            first = next(c for c in calls if c["purpose"] == "TUTOR")
            subsection = move_id.split("-")[0]
            index = first["audit"]["pilot_move_index"]
            moves = catalog["subsections"][subsection]["moves_by_pedagogy"][pedagogy]
            move = dict(moves[index]) if section == "C1" else {k: v for k, v in moves[index].items() if k != "exact_delivery"}
            if move["id"] != move_id:
                raise ValueError(f"Move mismatch: {move_id}")
            digest = module.contract_hash() if section != "C3" else executor.contract_hash(SimpleNamespace(subsection_id=subsection))
            if first["audit"]["pilot_contract_sha256"] != digest:
                raise ValueError(f"Local contract does not match recording: {move_id}")
            if first["audit"].get("pilot_response_mode") != "MOVE":
                raise ValueError(f"Unsupported source response mode: {move_id}")
            guided = move["learner_response_policy"] == "guided"
            replies = []
            for call in calls:
                if call["purpose"] == "TUTOR":
                    ctx = parse_context(call["prompt"])
                    if ctx.get("response_mode") != "MOVE":
                        raise ValueError(f"Unexpected doubt in {move_id}")
                    for row in ctx.get("current_move_dialogue", []):
                        if row.get("role") == "LEARNER" and row["content"] not in replies:
                            replies.append(row["content"])
            if guided and (len(replies) != 1 or "explain the solution" not in replies[0].lower()):
                raise ValueError(f"This audit expects the recorded explicit solution request: {move_id}, {replies}")
            if not guided and replies:
                raise ValueError(f"Unexpected learner dialogue in non-guided move: {move_id}")
            instance = (controlled_c2.c2_instance(subsection, pedagogy) if section == "C2" else
                        controlled_c4.c4_instance(subsection, pedagogy) if section == "C4" else
                        executor.instance(subsection, pedagogy))
            # Isolated moves in this sample are independent. Fail closed if a source
            # first prompt depends on earlier dialogue not simulated by this script.
            initial_ctx = parse_context(first["prompt"])
            if initial_ctx.get("conditional_prior_exchange") or initial_ctx.get("current_move_dialogue"):
                raise ValueError(f"Initial prompt has prior dialogue: {move_id}")
            if any(r.get("referenced_prior_visual_move") for r in [
                (module._overlay() if section == "C3" else module.overlay())[move_id]
            ]):
                raise ValueError(f"Prior visual required; isolated replay not appropriate: {move_id}")
            # The missing C3.1-P2-M03 Judge is built from its real contract, using
            # the same session's Judge model/parameters, not another move's text.
            judge_source = next((c for c in calls if c["purpose"] == "CONVERSATION_JUDGE"), judges[0])
            cases.append(dict(section=section, pedagogy=pedagogy, session_id=session["session"],
                              move_id=move_id, subsection=subsection, move=move, index=index,
                              last_move=index == len(moves)-1, instance=instance, module=module,
                              guided=guided, learner_reply=replies[0] if replies else None,
                              tutor_source=first, judge_source=judge_source,
                              source_call_ids=[c["id"] for c in calls]))
    if not cases:
        raise ValueError("No teaching cases")
    return cases


def tutor_prompt(case, dialogue, stage, hints, pending, guidance):
    return case["module"].tutor_prompt(None, None, dialogue, guidance, case["instance"],
        case["move"], case["index"], p2_stage=stage, p2_hint_count=hints, has_learner_reply=pending)


def judge_prompt(case, dialogue):
    return case["module"].judge_prompt(None, None, dialogue, case["instance"], case["move"],
        case["index"], case["last_move"], {})


def add_message(case, dialogue, role, content, stage=None, ready=None):
    trace = None
    if role == "TUTOR":
        section = case["section"]
        trace = {"subsection_id": case["subsection"], "pedagogy_id": case["pedagogy"],
                 "pilot_move_id": case["move_id"], "pilot_response_mode": "MOVE",
                 "ready_for_judge": ready, "pilot_contract_sha256": case["tutor_source"]["audit"]["pilot_contract_sha256"]}
        if stage:
            trace[section.lower()+"_guided_stage"] = stage
        prior = [m for m in dialogue if m["role"] == "TUTOR"]
        phase = ("prompt" if case["guided"] else "complete") if not prior else None
        if prior and stage == "FINAL" and not any(
            (m.get("instructional_trace") or {}).get("pilot_visual", {}).get("stage") == "complete" for m in prior
        ):
            phase = "complete"
        if phase:
            visual = (executor.visual_descriptor if section == "C3" else case["module"].visual_descriptor)(
                case["move"], case["instance"], phase)
            if visual:
                trace["pilot_visual"] = visual
    dialogue.append({"id": str(uuid.uuid4()), "role": role, "content": content,
                     "instructional_trace": trace or {}})


def request_body(source, purpose, level, messages):
    params = dict(source.get("parameters") or {})
    params.pop("reasoning_effort", None)
    params.pop("reasoning", None)
    schema = SCHEMAS[purpose]
    body = {"model": source["model"], "messages": messages, **params,
            "provider": {"require_parameters": True},
            "response_format": {"type": "json_schema", "json_schema": {
                "name": schema.__name__, "strict": True, "schema": schema.model_json_schema()}}}
    if level != "default":
        body["reasoning"] = {"effort": level}
    return body


class AuditFailure(Exception):
    pass


class Trial:
    def __init__(self, client, key, out, case, arm, repeat, source_hash):
        self.client, self.key, self.out, self.case = client, key, out, case
        self.arm, self.repeat = arm, repeat
        self.meta = {"source_sha256": source_hash, "trial_id": str(uuid.uuid4()),
                     "session_id": case["session_id"], "section": case["section"],
                     "pedagogy": case["pedagogy"], "move": case["move_id"],
                     "arm": arm, "repeat": repeat, "tutor_level": ARMS[arm][0],
                     "judge_level": ARMS[arm][1]}
        self.calls, self.actions, self.dialogue = [], [], []
        self.reviews = self.rewrites = self.extra_hints = 0

    async def call(self, purpose, kind, messages, action):
        source = self.case["tutor_source" if purpose == "TUTOR" else "judge_source"]
        level = ARMS[self.arm][0 if purpose == "TUTOR" else 1]
        body = request_body(source, purpose, level, messages)
        row = {**self.meta, "call_id": str(uuid.uuid4()), "source_config_call_id": source["id"],
               "purpose": purpose, "kind": kind, "action": action, "level": level,
               "call_index": len(self.calls)+1, "request_body": body, "started_at": now()}
        start = time.perf_counter()
        try:
            response = await self.client.post("https://openrouter.ai/api/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.key}"}, json=body)
            row["http_status"] = response.status_code
            row["raw_response_text"] = response.text
            raw = response.json()
            row["response_body"] = raw
            usage = raw.get("usage") or {}
            row.update(input_tokens=usage.get("prompt_tokens"), output_tokens=usage.get("completion_tokens"),
                       reasoning_tokens=(usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
                       cost_usd=usage.get("cost"), provider=raw.get("provider"), returned_model=raw.get("model"))
            response.raise_for_status()
            choice = (raw.get("choices") or [{}])[0]
            row.update(finish_reason=choice.get("finish_reason"), native_finish_reason=choice.get("native_finish_reason"))
            msg = choice.get("message") or {}
            candidate = msg.get("parsed")
            if candidate is None:
                candidate = json.loads(msg.get("content") or "null")
            row["validated_response"] = SCHEMAS[purpose].model_validate(candidate).model_dump(mode="json")
            row["status"] = "success"
        except Exception as exc:
            row.update(status="error", error=f"{type(exc).__name__}: {exc}"[:1000])
        row.update(finished_at=now(), elapsed_ms=round((time.perf_counter()-start)*1000))
        self.calls.append(row)
        append_json(self.out/"results.jsonl", row)
        print(f"  {self.arm} {self.case['move_id']} {kind}: {row['status']} {row['elapsed_ms']} ms", flush=True)
        if row["status"] != "success":
            raise AuditFailure(row["error"])
        return row["validated_response"]

    async def teach(self, stage, hints, pending, guidance, action):
        module = self.case["module"]
        messages = [{"role": "system", "content": tutor_prompt(self.case, self.dialogue, stage, hints, pending, guidance)}]
        kind = "tutor_repair" if guidance else "tutor_initial" if not self.dialogue else "tutor_reply"
        result = await self.call("TUTOR", kind, messages, action)
        original_ready = result["ready_for_judge"]
        delivery = module.guided_delivery_stage(stage, hints, pending, original_ready) if stage else None
        cap = module.learner_message_word_cap(self.case["move"], delivery)
        # Exact runtime word-count and rewrite instruction; preserve initial guided decision.
        for attempt in range(3):
            count = module.learner_message_word_count(result["learner_message"])
            same = not stage or result["ready_for_judge"] == original_ready
            if not same:
                raise AuditFailure("Word-cap rewrite changed guided readiness")
            if count <= cap:
                break
            if attempt == 2:
                raise AuditFailure(f"Word cap {cap} exceeded after two rewrites ({count} words)")
            self.rewrites += 1
            instruction = module.word_limit_rewrite_instruction(count, cap, result, delivery)
            messages = messages + [{"role": "system", "content": instruction}]
            result = await self.call("TUTOR", "word_cap_rewrite", messages, action)
        add_message(self.case, self.dialogue, "TUTOR", result["learner_message"], delivery,
                    result["ready_for_judge"] if not stage else delivery == "FINAL")
        return delivery

    async def action(self, action, stage, hints, pending):
        start = time.perf_counter()
        before = len(self.calls)
        started_at = now()
        status, error, delivery = "error", None, None
        guidance = None
        try:
            delivery = await self.teach(stage, hints, pending, guidance, action)
            if delivery in ("QUESTION", "HINT_1", "HINT_2"):
                status = "awaiting_learner"
                if pending:
                    self.extra_hints += 1  # Scripted learner explicitly requested solution.
                return status, delivery
            for review in range(MAX_REVIEWS):
                # Fresh actual dialogue, including rewritten response and any repair.
                prompt = judge_prompt(self.case, self.dialogue)
                self.reviews += 1
                judgment = await self.call("CONVERSATION_JUDGE", "judge_review", [{"role": "system", "content": prompt}], action)
                decision = judgment["decision"]
                if decision == "ADVANCE":
                    status = "approved"
                    return status, delivery
                if decision == "HOLD":
                    status = "hold"
                    error = judgment["guidance"]
                    return status, delivery
                if review+1 == MAX_REVIEWS:
                    raise AuditFailure("Conversation Judge repair limit exhausted")
                guidance = {"last_action": "CONTINUE", "next_allowed_instruction": judgment["guidance"]}
                delivery = await self.teach("FINAL" if self.case["guided"] else None, hints, False, guidance, action)
            raise AssertionError("unreachable")
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            return status, delivery
        finally:
            calls = self.calls[before:]
            row = {**self.meta, "action": action, "status": status, "error": error, "delivery_stage": delivery,
                   "started_at": started_at, "finished_at": now(), "elapsed_ms": round((time.perf_counter()-start)*1000),
                   "provider_ms": sum(c["elapsed_ms"] for c in calls), "calls": len(calls),
                   "tutor_calls": sum(c["purpose"] == "TUTOR" for c in calls),
                   "judge_calls": sum(c["purpose"] == "CONVERSATION_JUDGE" for c in calls),
                   "rewrite_calls": sum(c["kind"] == "word_cap_rewrite" for c in calls),
                   "repair_calls": sum(c["kind"] == "tutor_repair" for c in calls),
                   "reported_cost_usd": sum(c.get("cost_usd") or 0 for c in calls),
                   "cost_missing_calls": sum(c.get("cost_usd") is None for c in calls)}
            self.actions.append(row)
            append_json(self.out/"actions.jsonl", row)

    async def run(self):
        status, stage = await self.action("initial", "QUESTION" if self.case["guided"] else None, 0, False)
        hints = 0
        # Repeat the exact same solution request only if Tutor unnecessarily hints.
        # This adds an observed interaction, rather than treating the extra hint as approval.
        while status == "awaiting_learner":
            add_message(self.case, self.dialogue, "LEARNER", self.case["learner_reply"])
            status, stage = await self.action(f"reply_{hints+1}", stage, hints, True)
            if stage not in ("HINT_1", "HINT_2") or status != "awaiting_learner":
                break
            hints += 1
        row = {**self.meta, "status": status, "guided": self.case["guided"],
               "source_call_ids": self.case["source_call_ids"], "dialogue": self.dialogue,
               "actions": len(self.actions), "calls": len(self.calls), "reviews": self.reviews,
               "rewrite_calls": self.rewrites, "unnecessary_hints_after_solution_request": self.extra_hints,
               "elapsed_ms": sum(a["elapsed_ms"] for a in self.actions),
               "provider_ms": sum(c["elapsed_ms"] for c in self.calls),
               "reported_cost_usd": sum(c.get("cost_usd") or 0 for c in self.calls),
               "cost_missing_calls": sum(c.get("cost_usd") is None for c in self.calls),
               "error": self.actions[-1]["error"], "finished_at": now()}
        append_json(self.out/"move_results.jsonl", row)
        return row


def percentile(values, q):
    if not values:
        return None
    x = sorted(values)
    i = (len(x)-1)*q
    lo = int(i)
    return round(x[lo]+(x[min(lo+1,len(x)-1)]-x[lo])*(i-lo), 2)


def summarize(out):
    calls = read_jsonl(out/"results.jsonl")
    actions = read_jsonl(out/"actions.jsonl")
    moves = read_jsonl(out/"move_results.jsonl")
    common = ["trial_id", "session_id", "section", "pedagogy", "move", "arm", "repeat", "tutor_level", "judge_level"]
    csv_write(out/"summary.csv", calls, common+["call_id", "purpose", "kind", "action", "level", "status", "elapsed_ms", "started_at", "finished_at", "provider", "returned_model", "finish_reason", "native_finish_reason", "input_tokens", "output_tokens", "reasoning_tokens", "cost_usd", "error"])
    csv_write(out/"action_timings.csv", actions, common+["action", "status", "delivery_stage", "elapsed_ms", "provider_ms", "calls", "tutor_calls", "judge_calls", "rewrite_calls", "repair_calls", "reported_cost_usd", "cost_missing_calls", "error"])
    csv_write(out/"move_summary.csv", moves, common+["guided", "status", "elapsed_ms", "provider_ms", "calls", "actions", "reviews", "rewrite_calls", "unnecessary_hints_after_solution_request", "reported_cost_usd", "cost_missing_calls", "error"])
    # Keep interrupted/partial trials in raw logs and cost accounting, but exclude
    # from completed-trial latency/approval statistics.
    terminal = {r["trial_id"] for r in moves}
    stats = []
    for arm in ARMS:
        for group, subset in [("all_moves", [r for r in moves if r["arm"] == arm]),
                              ("initial", [r for r in actions if r["arm"] == arm and r["trial_id"] in terminal and r["action"] == "initial"]),
                              ("guided_replies", [r for r in actions if r["arm"] == arm and r["trial_id"] in terminal and r["action"].startswith("reply_")])]:
            good = [r for r in subset if r["status"] in ("approved", "awaiting_learner")]
            times = [r["elapsed_ms"] for r in good]
            stats.append(dict(arm=arm, group=group, attempts=len(subset), successful=len(good),
                mean_ms=round(statistics.mean(times),2) if times else None, p50_ms=percentile(times,.5),
                p95_ms=percentile(times,.95), max_ms=max(times) if times else None))
    csv_write(out/"aggregate.csv",stats,["arm","group","attempts","successful","mean_ms","p50_ms","p95_ms","max_ms"])


async def main_async(args):
    source = args.input.read_bytes()
    digest = hashlib.sha256(source).hexdigest()
    cases = build_cases(json.loads(source.decode("utf-8-sig")))
    # Validate actual project builders and visuals offline before spending API credit.
    matches = 0
    for case in cases:
        dialogue = []
        prompt = tutor_prompt(case, dialogue, "QUESTION" if case["guided"] else None, 0, False, None)
        matches += prompt == case["tutor_source"]["prompt"]
        add_message(case, dialogue, "TUTOR", "DRY RUN PLACEHOLDER", "QUESTION" if case["guided"] else None, not case["guided"])
        if case["guided"]:
            add_message(case, dialogue, "LEARNER", case["learner_reply"])
            tutor_prompt(case, dialogue, "QUESTION", 0, True, None)
            add_message(case, dialogue, "TUTOR", "DRY RUN PLACEHOLDER FINAL", "FINAL", True)
        judge_prompt(case, dialogue)
    count = len(cases)*len(args.arms)*args.repeats
    nominal = sum(3 if c["guided"] else 2 for c in cases)*len(args.arms)*args.repeats
    print(f"{len(cases)} teaching moves, {sum(c['guided'] for c in cases)} guided; {count} trials; {nominal} nominal calls before rewrites/repairs/hints")
    print(f"Initial prompts identical to recorded text: {matches}/{len(cases)} (current project prompt builders are authoritative).")
    if args.dry_run:
        print("Dry run passed; no API requests made.")
        return
    key = os.environ.get("OPENROUTER_API_KEY") or dotenv_values("dev.env").get("EKAGRA_DEV_OPENROUTER_API_KEY")
    if not key:
        raise ValueError("Set OPENROUTER_API_KEY or EKAGRA_DEV_OPENROUTER_API_KEY in dev.env")
    out = args.output_dir
    out.mkdir(parents=True, exist_ok=True)
    manifest = {"version": VERSION, "source_sha256": digest, "arms": args.arms, "repeats": args.repeats,
                "seed": args.seed, "timeout": args.timeout, "cases": [c["move_id"] for c in cases],
                "initial_prompt_matches": matches,
                "prompt_module_hashes": {s: hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest() for s,m in MODULES.items()},
                "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    mp = out/"manifest.json"
    if mp.exists() and json.loads(mp.read_text(encoding="utf-8")) != manifest:
        raise ValueError("Output directory has a different audit configuration. Use a new directory.")
    if not mp.exists() and any((out/name).exists() for name in ("results.jsonl","actions.jsonl","move_results.jsonl")):
        raise ValueError("Existing logs without manifest; use a fresh directory")
    mp.write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    # Resume terminal trials (including failures, to preserve fair denominators).
    done = {(r["session_id"],r["move"],r["arm"],r["repeat"]) for r in read_jsonl(out/"move_results.jsonl")}
    rng = random.Random(args.seed)
    queue = []
    for rep in range(1,args.repeats+1):
        shuffled = cases.copy(); rng.shuffle(shuffled)
        for case in shuffled:
            arms = args.arms.copy(); rng.shuffle(arms)
            queue.extend((case,arm,rep) for arm in arms)
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(args.timeout,connect=15)) as client:
            for i,(case,arm,rep) in enumerate(queue,1):
                if (case["session_id"],case["move_id"],arm,rep) in done:
                    continue
                print(f"[{i}/{count}] {case['move_id']} arm {arm} repeat {rep}",flush=True)
                row = await Trial(client,key,out,case,arm,rep,digest).run()
                print(f"  MOVE: {row['status']} | {row['elapsed_ms']} ms | {row['calls']} calls",flush=True)
                summarize(out)
    finally:
        summarize(out)
    print(f"Audit complete. Files in {out}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--output-dir",type=Path,required=True)
    p.add_argument("--arms",nargs="+",choices=list(ARMS),default=list(ARMS))
    p.add_argument("--repeats",type=int,default=1)
    p.add_argument("--seed",type=int,default=20261214)
    p.add_argument("--timeout",type=float,default=120)
    p.add_argument("--dry-run",action="store_true")
    args = p.parse_args()
    if args.repeats<1 or args.timeout<=0 or len(set(args.arms))!=len(args.arms):
        p.error("Use positive repeats/timeout and unique arms")
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
