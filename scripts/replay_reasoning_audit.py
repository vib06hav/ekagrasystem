"""Replay the saved synthetic study prompts at several reasoning levels.

Usage: python scripts/replay_reasoning_audit.py --input PATH --output-dir PATH
Pass --dry-run to validate the input without calling the provider.
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from dotenv import dotenv_values

from solo_harness.runtime.v051_conversation import ConversationJudgeOutput, V051TutorOutput
from solo_harness.runtime.v051_judge import V05SubjectiveJudgment

SCHEMAS = {"TUTOR": V051TutorOutput, "CONVERSATION_JUDGE": ConversationJudgeOutput,
           "JUDGE": V05SubjectiveJudgment}


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def tasks(document, levels):
    result = []
    for session in document["sessions"]:
        for call in session["model_calls"]:
            if call["purpose"] not in SCHEMAS or not call.get("prompt"):
                continue
            for level in levels:
                result.append((session, call, level))
    return result


def write_summary(output, records):
    path = output / "summary.csv"
    fields = ["call_id", "section", "pedagogy", "purpose", "move", "level", "status",
              "elapsed_ms", "input_tokens", "output_tokens", "reasoning_tokens", "cost_usd", "error"]
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(records)


async def replay(args):
    source = args.input.read_bytes()
    document = json.loads(source.decode("utf-8-sig"))
    queue = tasks(document, args.levels)
    if not queue:
        raise ValueError("The input has no replayable calls")
    digest = hashlib.sha256(source).hexdigest()
    print(f"{len(queue)} requests: {len(queue) // len(args.levels)} recorded calls × {len(args.levels)} levels")
    if args.dry_run:
        return

    key = os.environ.get("OPENROUTER_API_KEY") or dotenv_values("dev.env").get("EKAGRA_DEV_OPENROUTER_API_KEY")
    if not key:
        raise ValueError("Set OPENROUTER_API_KEY or configure EKAGRA_DEV_OPENROUTER_API_KEY in dev.env")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    logfile = args.output_dir / "results.jsonl"
    records = []
    if logfile.exists():
        with logfile.open(encoding="utf-8") as file:
            for line in file:
                if line.strip():
                    records.append(json.loads(line))
        if any(record.get("source_sha256") != digest for record in records):
            raise ValueError("Output directory belongs to a different input file")
    completed = {(r["call_id"], r["level"]) for r in records if r.get("status") == "success"}

    async with httpx.AsyncClient(timeout=httpx.Timeout(args.timeout, connect=15)) as client:
        with logfile.open("a", encoding="utf-8") as file:
            for session, call, level in queue:
                if (call["id"], level) in completed:
                    continue
                schema = SCHEMAS[call["purpose"]]
                parameters = dict(call.get("parameters") or {})
                parameters.pop("reasoning_effort", None)
                body = {
                    "model": call["model"],
                    "messages": [{"role": "system", "content": call["prompt"]}],
                    **parameters,
                    "provider": {"require_parameters": True},
                    "response_format": {"type": "json_schema", "json_schema": {
                        "name": schema.__name__, "strict": True, "schema": schema.model_json_schema()}},
                }
                if level != "default":
                    body["reasoning"] = {"effort": level}
                row = {"source_sha256": digest, "call_id": call["id"], "session_id": session["session"],
                       "section": session["section"], "pedagogy": session["pedagogy"],
                       "purpose": call["purpose"], "move": (call.get("audit") or {}).get("pilot_move_id"),
                       "original_status": call["status"], "level": level, "started_at": timestamp(),
                       "request_body": body}
                started = time.perf_counter()
                try:
                    response = await client.post("https://openrouter.ai/api/v1/chat/completions",
                                                 headers={"Authorization": f"Bearer {key}"}, json=body)
                    row["http_status"] = response.status_code
                    row["response_body"] = response.json()
                    response.raise_for_status()
                    choice = (row["response_body"].get("choices") or [{}])[0]
                    message = choice.get("message") or {}
                    candidate = message.get("parsed") or json.loads(message.get("content") or "null")
                    row["validated_response"] = schema.model_validate(candidate).model_dump(mode="json")
                    usage = row["response_body"].get("usage") or {}
                    row.update(status="success", input_tokens=usage.get("prompt_tokens"),
                               output_tokens=usage.get("completion_tokens"), cost_usd=usage.get("cost"),
                               reasoning_tokens=(usage.get("completion_tokens_details") or {}).get("reasoning_tokens"))
                except Exception as error:
                    row.update(status="error", error=f"{type(error).__name__}: {str(error)[:300]}")
                row.update(finished_at=timestamp(), elapsed_ms=round((time.perf_counter() - started) * 1000))
                file.write(json.dumps(row, ensure_ascii=False) + "\n")
                file.flush()
                records.append(row)
                write_summary(args.output_dir, records)
                print(f"{len(records)} {row['section']} {row['purpose']} {level}: {row['status']} {row['elapsed_ms']} ms", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Independent Content Review.json from the synthetic audit")
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--levels", nargs="+", choices=("default", "low", "medium", "high"), default=["default", "low", "high"])
    parser.add_argument("--timeout", type=float, default=120)
    parser.add_argument("--dry-run", action="store_true")
    asyncio.run(replay(parser.parse_args()))


if __name__ == "__main__":
    main()
