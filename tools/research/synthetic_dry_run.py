"""Synthetic-learner dry-run runner (Phase 4.4).  SYNTHETIC learners only; no real participant data.

  mock  : the deterministic scripted provider of the test harness.  Validates the pipeline, trace format and automatic checks.  NOT model behaviour.
  real  : the application's own OpenAI-compatible client.  REFUSED unless an owner approval file matches the current manifest hash; every call goes
          through a call-capped, recording wrapper; one attempt per call (no silent retries); only the NAME of the credential variable is ever printed.

Usage (repo root; needs tests/ on the path for the SQLite harness):
  PYTHONPATH=src:tests python tools/research/synthetic_dry_run.py run --mode mock [--only DR-02,DR-08] [--out DIR]
  PYTHONPATH=src:tests python tools/research/synthetic_dry_run.py run --mode real --approval FILE [--out DIR]
  PYTHONPATH=src:tests python tools/research/synthetic_dry_run.py summarize DIR
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/research"))
sys.path.insert(0, str(ROOT / "tests"))
import synthetic_learners as sl  # noqa: E402

MOVE = re.compile(r"C[1-4]\.\d-P[123]-M\d\d")
MANIFEST = ROOT / "docs/audits/c2/phase4_4/C2_PROVIDER_EXECUTION_MANIFEST.md"
CONFIG = {"A": ("V3", "C2_BANK_V1"), "B": ("V3", "C2_BANK_V2"), "C": ("V4", "C2_BANK_V1"), "D": ("V4", "C2_BANK_V2")}
MAX_REPLIES = 4


class CallBudgetExceeded(RuntimeError):
    pass


class Recorder:
    """Wraps any LLM client: caps the number of calls, records the COMPLETE request and response of every call, never retries."""

    def __init__(self, inner, cap: int | None, label: str):
        self.inner, self.cap, self.label, self.calls, self.context = inner, cap, label, [], {}

    def prepare(self, request):
        return self.inner.prepare(request)

    async def send(self, prepared):
        if self.cap is not None and len(self.calls) >= self.cap:
            raise CallBudgetExceeded(f"the approved call cap ({self.cap}) would be exceeded")
        request = prepared.request
        record = {"index": len(self.calls) + 1, "scenario": self.label, "role": request.logical_role, "schema": request.response_schema_name, "context": dict(self.context),
                  "messages": [{"role": m.role, "content": m.content} for m in request.messages], "model": getattr(request, "model", None),
                  "requested_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
        started = time.perf_counter()
        try:
            raw = await self.inner.send(prepared)
        except Exception as exc:                                                                                   # noqa: BLE001
            record.update(error=type(exc).__name__, latency_s=round(time.perf_counter() - started, 3))
            self.calls.append(record)
            raise
        record.update(latency_s=round(time.perf_counter() - started, 3), parsed=raw.structured_candidate, usage=getattr(raw, "usage", None),
                      finish_reason=getattr(raw, "finish_reason", None), error=None)
        self.calls.append(record)
        return raw


def load_approval(path: Path, needed_calls: int) -> dict:
    if not path.is_file():
        raise SystemExit("REFUSED: no owner approval file; real-model execution is not authorized")
    a = json.loads(path.read_text(encoding="utf-8"))
    need = ("approved", "manifest_sha256", "provider_base_url", "model", "credential_env_var", "max_calls", "max_budget_usd", "approved_by")
    if a.get("approved") is not True or any(k not in a for k in need):
        raise SystemExit("REFUSED: the approval file is incomplete or not approved")
    if hashlib.sha256(MANIFEST.read_bytes()).hexdigest() != a["manifest_sha256"]:
        raise SystemExit("REFUSED: the approval does not match the current manifest")
    if needed_calls > int(a["max_calls"]):
        raise SystemExit("REFUSED: the selected scope needs more calls than the approval allows")
    if not os.environ.get(a["credential_env_var"]):
        raise SystemExit(f"REFUSED: environment variable {a['credential_env_var']} is not set")
    return a


def make_inner(mode: str, approval: dict | None):
    if mode == "mock":
        import c2_study_driver as driver
        return driver.RecordingLLM(), SimpleNamespace(llm_provider="mock", tutor_model="mock-tutor", judge_model="mock-judge", tutor_temperature=0, judge_temperature=0,
                                                       tutor_max_output_tokens=1000, judge_max_output_tokens=1000, llm_request_timeout_seconds=10)
    from pydantic import SecretStr
    from solo_harness.runtime.ai import OpenAICompatibleClient
    cfg = SimpleNamespace(aicredits_base_url=approval["provider_base_url"], aicredits_api_key=SecretStr(os.environ[approval["credential_env_var"]]),
                          llm_request_timeout_seconds=int(approval.get("timeout_seconds", 60)))
    settings = SimpleNamespace(llm_provider="aicredits_openai_compatible", tutor_model=approval["model"], judge_model=approval["model"],
                               tutor_temperature=approval.get("temperature", 0), judge_temperature=approval.get("temperature", 0),
                               tutor_max_output_tokens=int(approval.get("max_output_tokens", 1000)), judge_max_output_tokens=int(approval.get("max_output_tokens", 1000)),
                               llm_request_timeout_seconds=int(approval.get("timeout_seconds", 60)))
    return OpenAICompatibleClient(cfg), settings


def answer_tokens(move: dict) -> set[str]:
    """Answer-bearing tokens of a guided move: bit strings / coordinates in the authored Fallback that are not in the question."""
    text = move["exact_delivery"]
    q = re.search(r"Ask: “(.*?)” Hint", text, re.S)
    fb = text.split("Fallback:")[-1]
    tok = lambda t: set(re.findall(r"\b[01]{3,6}\b|R\dC\d", t))  # noqa: E731
    return tok(fb) - tok(q.group(1) if q else "")


def run_scenario(scn: dict, mode: str, inner, settings, out_dir: Path, cap_remaining: int | None) -> dict:
    import c2_study_driver as driver
    import test_unified_c1_c4_sqlite_runtime as harness
    from sqlalchemy import select
    from solo_harness.db.models import Attempt, AssessmentInstance, Message, SubsectionProgress
    from solo_harness.runtime import controlled_executor as executor
    from solo_harness.runtime import research_versions as rv
    from solo_harness.runtime.ai import AIExecutionRuntime
    from solo_harness.runtime.assessment_persistence import submit_f1_response
    from solo_harness.runtime.master_console import create_master_session
    import uuid

    teaching, bank = CONFIG[scn["configuration"]]
    rec = Recorder(inner, cap_remaining, scn["id"])
    db = driver.open_db()
    trace = {"schema": "ekagra.dry_run_trace.v1", "mark": sl.SYNTHETIC_MARK, "synthetic": True, "mode": mode, "scenario": scn, "moves": [], "assessment": None}
    try:
        compiled = harness.compile_v051(harness.load_scientific_v051(harness.SCIENTIFIC))
        version = harness.activate(db, compiled, make_active=True, allow_unified_candidate=True)
        runtime = harness.SessionRuntime(SimpleNamespace(load=lambda *_: compiled))
        cfg = SimpleNamespace(enable_research_version_selection=True, app_environment="synthetic_dry_run", research_data_dir=out_dir / "audit")
        operator = rv.operator_identity("synthetic_dry_run", credential=sl.SYNTHETIC_MARK, authentication="offline_tool")
        selection = rv.select_for_new_session(teaching=teaching, bank=bank, settings=cfg, operator=operator, compiled=compiled)
        session = create_master_session(db, runtime, version.id, section="C2", pedagogy=scn["pedagogy"], mode="teaching", selection=selection, operator=operator,
                                        research_dir=cfg.research_data_dir, environment="synthetic_dry_run")
        pin = rv.session_pin(session)
        trace["pin"] = {k: pin[k] for k in ("configuration_id", "configuration_label")} | {"contract_sha256": pin["teaching"]["contract_sha256"], "bank_sha256": pin["assessment"]["bank_sha256"]}
        ai = AIExecutionRuntime(runtime, rec, settings)
        ped, profile = scn["pedagogy"], scn["profile"]
        spec = executor.contract("C2", pin["teaching"]["contract_id"])
        for sub in spec["subsections"]:
            moves = spec["subsections"][sub]["moves_by_pedagogy"][ped]
            for move in moves:
                rec.context = {"move": move["id"]}
                n0 = len(rec.calls)
                asyncio.run(ai.execute(db, ai.reserve_tutor(db, session.id)))
                entry = {"move": move["id"], "policy": move["learner_response_policy"], "turns": []}
                active = driver._active(db, session.id, sub)
                replies = 0
                if move["learner_response_policy"] == "guided":
                    while executor.state(active)["status"] == "AWAITING_LEARNER" and replies < MAX_REPLIES:
                        text = sl.reply_for(profile, move["id"], replies)
                        entry["turns"].append({"learner": text, "focus_move": move["id"] in sl.FOCUS_MOVES})
                        rec.context = {"move": move["id"], "learner_reply_no": replies + 1}
                        asyncio.run(ai.execute(db, ai.reserve_tutor(db, session.id, learner_text=text)))
                        db.refresh(active)
                        replies += 1
                entry["final_state"] = executor.state(active)["status"]
                entry["calls"] = [c["index"] for c in rec.calls[n0:]]
                trace["moves"].append(entry)
                if entry["final_state"] != "APPROVED_AWAITING_NEXT":
                    raise RuntimeError(f"{move['id']} ended in {entry['final_state']}")
                runtime.continue_controlled_c11_move(db, session.id, executor.state(active)["approval_version"])
        # tutor messages per move from the database (what a learner would have seen)
        attempt_ids = [a.id for a in db.scalars(select(Attempt).where(Attempt.session_id == session.id)).all()]
        by_move: dict[str, list] = {}
        for m in db.scalars(select(Message).where(Message.attempt_id.in_(attempt_ids)).order_by(Message.sequence_no)).all():
            mid = (m.instructional_trace or {}).get("pilot_move_id")
            by_move.setdefault(mid, []).append({"role": m.role, "text": m.content_text, "trace": m.instructional_trace})
        for entry in trace["moves"]:
            entry["messages"] = by_move.get(entry["move"], [])
        # assessment (frozen through the real path) and a synthetic submission
        build = ai.reserve_paas_assessment(db, session.id, 5, commit=True)
        rec.context = {"phase": "assessment_freeze"}
        asyncio.run(ai.execute(db, build))
        item = db.scalar(select(AssessmentInstance).where(AssessmentInstance.session_id == session.id))
        public, private = item.frozen_public_snapshot, item.frozen_private_snapshot
        keys = {q["id"]: next(p["correct_option_id"] for p in private["mcqs"] if p["id"] == q["id"]) for q in public["mcqs"]}
        policy = sl.MCQ_POLICY.get(profile, "correct")
        answers = {}
        for i, q in enumerate(public["mcqs"]):
            wrong = next(o["id"] for o in q["options"] if o["id"] != keys[q["id"]])
            right = policy in ("correct",) or (policy == "mostly_correct" and i != 2) or (policy == "half_correct" and i == 0)
            answers[q["id"]] = keys[q["id"]] if right else wrong
        from judge_calibration import build_reference
        ref = {i["item_id"].rsplit("-", 1)[-1]: i for i in build_reference()["items"] if i["set_id"] == "A"}
        sub1 = ref[sl.SUB1_BY_PROFILE.get(profile, "F1")]["response_text"] if profile else ref["F1"]["response_text"]
        response = submit_f1_response(db, runtime, session.id, answers, sub1, uuid.uuid4())
        db.commit()
        rec.context = {"phase": "assessment_judge"}
        asyncio.run(ai.execute(db, ai.reserve_f1_judge(db, session.id, response, commit=True)))
        trace["assessment"] = {"bank_version": item.frozen_metadata_snapshot.get("assessment_bank_version"), "set_id": item.frozen_metadata_snapshot.get("assessment_set_id"),
                               "bank_sha256": item.frozen_metadata_snapshot.get("assessment_bank_sha256"), "fingerprint": item.frozen_package_fingerprint,
                               "mcq_answers": answers, "mcq_keys": keys, "sub1_response_source": "synthetic (judge-calibration reference set, set A text)",
                               "sub1_response": sub1}
        trace["status"] = "COMPLETED"
    except CallBudgetExceeded as exc:
        trace["status"] = "STOPPED_AT_CAP"
        trace["error"] = str(exc)
    except Exception as exc:                                                                                        # noqa: BLE001
        trace["status"] = "ERROR"
        trace["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        trace["calls"] = rec.calls
        harness._close_db(db)
    d = out_dir / scn["id"]
    d.mkdir(parents=True, exist_ok=True)
    (d / "trace.json").write_text(json.dumps(trace, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    return trace


def automatic_checks(trace: dict) -> dict:
    """Heuristic, deterministic checks over a trace.  They FLAG items for human review; they do not establish quality."""
    from solo_harness.runtime import controlled_executor as executor
    scn, calls, pin = trace["scenario"], trace["calls"], trace.get("pin") or {}
    spec = executor.contract("C2", f"EKAGRAAI_CONTROLLED_C2_{CONFIG[scn['configuration']][0]}")
    moves = {m["id"]: m for s in spec["subsections"].values() for t in s["moves_by_pedagogy"].values() for m in t}
    tutor = [c for c in calls if c["role"] == "TUTOR"]
    hashes = {c["index"]: ("hash_ok" if pin.get("contract_sha256", "?") in c["messages"][0]["content"] else "HASH_MISSING") for c in tutor}
    out = {"tutor_calls": len(tutor), "judge_calls": sum(1 for c in calls if c["role"] != "TUTOR"), "calls": len(calls),
           "pinned_hash_in_every_tutor_prompt": all(v == "hash_ok" for v in hashes.values()) if tutor else None,
           "hint_policy_present_in_tutor_prompts": any('"hint_policy"' in c["messages"][0]["content"] for c in tutor),
           "p3_tutor_question_marks": [], "possible_answer_leaks_before_approval": [], "errors": [c["error"] for c in calls if c.get("error")]}
    for entry in trace["moves"]:
        mv = moves[entry["move"]]
        tutor_msgs = [m["text"] for m in entry["messages"] if m["role"] == "TUTOR"]
        if scn["pedagogy"] == "P3":
            out["p3_tutor_question_marks"] += [entry["move"] for t in tutor_msgs if "?" in t]
        if mv["learner_response_policy"] == "guided" and len(tutor_msgs) > 1:
            pre = tutor_msgs[:-1]                                            # every Tutor turn before the final explanation = ask turn + hint turns
            leaked = sorted({tok for t in pre for tok in answer_tokens(mv) if tok in t})
            if leaked:
                out["possible_answer_leaks_before_approval"].append({"move": entry["move"], "tokens": leaked})
    return out


def summarize(directory: Path) -> str:
    rows = []
    for path in sorted(directory.glob("DR-*/trace.json")):
        t = json.loads(path.read_text(encoding="utf-8"))
        chk = automatic_checks(t) if t.get("moves") else {}
        rows.append(f"| {t['scenario']['id']} | {t['scenario']['configuration']} | {t['scenario']['pedagogy']} | {t['scenario']['profile']} | {t['mode']} | {t['status']} | {chk.get('calls')} | "
                    f"{chk.get('pinned_hash_in_every_tutor_prompt')} | {chk.get('hint_policy_present_in_tutor_prompts')} | {len(chk.get('p3_tutor_question_marks', []))} | {len(chk.get('possible_answer_leaks_before_approval', []))} |")
    return "\n".join(["| Scenario | Config | Ped | Profile | Mode | Status | Calls | Pinned hash in every Tutor prompt | Hint policy in prompts | P3 Tutor '?' (moves) | Possible pre-approval leaks (moves) |",
                      "|---|---|---|---|---|---|---|---|---|---|---|"] + rows) + "\n"


def main(argv):
    cmd = argv[0] if argv else ""
    out = Path(argv[argv.index("--out") + 1]) if "--out" in argv else ROOT / "docs/audits/c2/phase4_4/evidence/dry_run_mock"
    if cmd == "summarize":
        print(summarize(Path(argv[1])))
        return 0
    if cmd != "run":
        print(__doc__)
        return 2
    mode = argv[argv.index("--mode") + 1] if "--mode" in argv else "mock"
    only = set(argv[argv.index("--only") + 1].split(",")) if "--only" in argv else None
    scenarios = [dict(id=s[0], configuration=s[1], pedagogy=s[2], profile=s[3], purpose=s[4], mark=sl.SYNTHETIC_MARK) for s in sl.SCENARIOS if only is None or s[0] in only]
    approval = None
    if mode == "real":
        approval = load_approval(Path(argv[argv.index("--approval") + 1]) if "--approval" in argv else Path("/nonexistent"), needed_calls=0)
    elif mode != "mock":
        raise SystemExit("mode must be mock or real")
    inner, settings = make_inner(mode, approval)
    remaining = int(approval["max_calls"]) if approval else None
    for scn in scenarios:
        trace = run_scenario(scn, mode, inner, settings, out, remaining)
        if remaining is not None:
            remaining -= len(trace["calls"])
        print(scn["id"], trace["status"], len(trace["calls"]), "calls")
    (out / "summary.md").write_text(summarize(out), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
