#!/usr/bin/env python
"""Opt-in REAL-provider scenario runner for C1 (backend level, in-process: the same runtime the app uses).

Not part of the default pytest run. It needs an explicit provider env file and a loopback PostgreSQL admin URL:

    python tests/e2e/c1_e2e_support/scenario_runner.py --admin-url postgresql+psycopg://USER@127.0.0.1:PORT/postgres \
        --env-file /path/to/provider.env --out OUTDIR [--only teaching,continuity,faults,repair,judge] [--max-cost 150]

All provider traffic goes through RealProviderProxy (budget cap, per-call cost log, fault injection); the real key is never printed or
stored. Synthetic learners only. A fresh disposable database is created and dropped. Output: OUTDIR/interactions.jsonl, summary.json.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
import uuid
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(HERE.parent))

from sqlalchemy import select  # noqa: E402

from c1_e2e_support.real_provider import PROXY_KEY, RealProviderProxy, load_provider_config  # noqa: E402
from c1_e2e_support.safety import assert_loopback_only  # noqa: E402

STUDY_DIR = ROOT / "studies" / "networks_error_detection_parity_f1" / "v0.5"

from c1_e2e_support.learner_plans import CONTINUITY, P1_PLAN, P2_PLAN, P3_PLAN  # noqa: E402,F401  (shared with the browser rehearsal)


class Harness:
    def __init__(self, admin_url: str, proxy: RealProviderProxy, models: dict, out: Path, tmp: Path):
        import psycopg
        from sqlalchemy.engine import make_url

        self.admin = make_url(admin_url)
        assert_loopback_only(self.admin)
        self.db_name = f"ekagra_real_{uuid.uuid4().hex[:10]}"
        with psycopg.connect(self.admin.set(drivername="postgresql").render_as_string(hide_password=False), autocommit=True) as conn:
            conn.execute(f'CREATE DATABASE "{self.db_name}"')
        self.db_url = self.admin.set(database=self.db_name).render_as_string(hide_password=False)
        self.out, self.proxy, self.records, self.db = out, proxy, [], None
        try:
            self._start(proxy, models, tmp)
        except BaseException:
            self.close()                                       # partial start-up must not leave the disposable database behind
            raise

    def _start(self, proxy, models, tmp):
        from solo_harness.bootstrap import bootstrap
        from solo_harness.config import Settings
        from solo_harness.db.engine import make_session_factory
        from solo_harness.runtime.ai import AIExecutionRuntime, OpenAICompatibleClient
        from solo_harness.runtime.engine import SessionRuntime
        os.chdir(ROOT)                                    # bootstrap() reads alembic.ini relative to the cwd (the repo has no .env here)

        def settings(timeout):
            return Settings(_env_file=None, database_url=self.db_url, study_dir=str(STUDY_DIR), enable_v051_unified_study=True,
                            enable_v051_internal_testing=True, enable_controlled_c1_full_pilot=True, enable_controlled_c11_pilot=True,
                            aicredits_base_url=proxy.base_url, aicredits_api_key=PROXY_KEY, tutor_model=models["tutor"], judge_model=models["judge"],
                            llm_request_timeout_seconds=timeout, research_data_dir=str(tmp))
        self.settings, self.fast_settings = settings(90), settings(3)
        from solo_harness.config import get_settings
        os.environ["DATABASE_URL"], os.environ["STUDY_DIR"] = self.db_url, str(STUDY_DIR)     # alembic's env.py reads get_settings(); pin it
        get_settings.cache_clear()                                                           # to the disposable database before migrating
        self.catalog = bootstrap(self.settings)           # migrations (disposable DB only) + study activation
        self.factory = make_session_factory(self.db_url)
        self.db = self.factory()
        self.runtime = SessionRuntime(self.catalog)
        self.ai = AIExecutionRuntime(self.runtime, OpenAICompatibleClient(self.settings), self.settings)
        self.ai_fast = AIExecutionRuntime(self.runtime, OpenAICompatibleClient(self.fast_settings), self.fast_settings)

    # ------------------------------------------------------------------ state helpers
    def new_session(self, ped: str):
        from solo_harness.db.models import StudyVersion
        version = self.db.scalar(select(StudyVersion).where(StudyVersion.content_version == self.settings.v051_internal_candidate_version))
        return self.runtime.create_v051_internal_test_session(self.db, version.id, controlled_c11_pilot=True, controlled_c1_full_pilot=True,
                                                              unified_controlled_study=True, initial_pedagogy_id=ped, commit=True).id

    def state(self, sid):
        from solo_harness.db.models import Session, SubsectionProgress
        from solo_harness.runtime import controlled_executor as ctl
        self.db.expire_all()
        session = self.db.get(Session, sid)
        progress = self.db.scalar(select(SubsectionProgress).where(SubsectionProgress.session_id == sid, SubsectionProgress.status == "ACTIVE"))
        if progress is None or session.phase != "INTERVENTION_ACTIVE":
            paused = self.db.scalar(select(SubsectionProgress).where(SubsectionProgress.session_id == sid, SubsectionProgress.status == "DELIVERY_EXCEPTION"))
            return {"phase": session.phase, "status": "DELIVERY_EXCEPTION" if paused else None, "move": None, "approval_version": None, "subsection": None}
        move, index = ctl.active_move(self.runtime._compiled(self.db, session), progress)
        controlled = ctl.state(progress)
        return {"phase": session.phase, "status": controlled.get("status"), "move": move["id"], "policy": move["learner_response_policy"],
                "index": index, "approval_version": controlled.get("approval_version"), "subsection": progress.subsection_id}

    def _snapshot_ids(self, sid):
        from solo_harness.db.models import Attempt, LLMCall, Message
        attempts = [a.id for a in self.db.scalars(select(Attempt).where(Attempt.session_id == sid))]
        return ({m.id for m in self.db.scalars(select(Message).where(Message.attempt_id.in_(attempts)))},
                {c.id for c in self.db.scalars(select(LLMCall).where(LLMCall.session_id == sid))})

    def collect(self, sid, before, meta):
        from solo_harness.db.models import Attempt, LLMCall, Message
        self.db.expire_all()
        attempts = [a.id for a in self.db.scalars(select(Attempt).where(Attempt.session_id == sid))]
        messages = [m for m in self.db.scalars(select(Message).where(Message.attempt_id.in_(attempts)).order_by(Message.sequence_no)) if m.id not in before[0]]
        calls = [c for c in self.db.scalars(select(LLMCall).where(LLMCall.session_id == sid).order_by(LLMCall.started_at)) if c.id not in before[1]]
        rec = dict(meta)
        rec["state_after"] = self.state(sid)
        rec["tutor_messages"] = [{"text": m.content_text, "words": len(m.content_text.split()), "visual": bool((m.instructional_trace or {}).get("pilot_visual")),
                                  "mode": (m.instructional_trace or {}).get("pilot_response_mode")} for m in messages if m.role == "TUTOR"]
        rec["calls"] = []
        for c in calls:
            usage = ((c.response_payload or {}).get("usage") or {}) if isinstance(c.response_payload, dict) else {}
            parsed = c.parsed_response if isinstance(c.parsed_response, dict) else {}
            rec["calls"].append({"purpose": c.purpose, "status": c.status, "error_class": c.error_class, "retry_number": c.retry_number,
                                 "mode": (c.request_payload.get("audit") or {}).get("pilot_response_mode") or (c.request_payload.get("audit") or {}).get("pilot_review_mode"),
                                 "decision": parsed.get("decision"), "guidance": parsed.get("guidance"), "ready_for_judge": parsed.get("ready_for_judge"),
                                 "latency_ms": c.latency_ms, "prompt_tokens": usage.get("prompt_tokens"), "completion_tokens": usage.get("completion_tokens"),
                                 "cost": usage.get("cost"), "transient_retries": len(c.request_payload.get("automatic_transport_retries") or [])})
        self.records.append(rec)
        with open(self.out / "interactions.jsonl", "a") as fh:
            fh.write(json.dumps(rec, default=str) + "\n")
        return rec

    # ------------------------------------------------------------------ actions
    def turn(self, sid, learner_text=None, **meta):
        before = self._snapshot_ids(sid)
        started = time.time()
        call_id = self.ai.reserve_tutor(self.db, sid, learner_text=learner_text, commit=True)
        asyncio.run(self.ai.execute(self.db, call_id))
        return self.collect(sid, before, {**meta, "learner": learner_text, "seconds": round(time.time() - started, 1)})

    def retry(self, sid, fast=False, **meta):
        before = self._snapshot_ids(sid)
        ai = self.ai_fast if fast else self.ai
        call_id = ai.reserve_manual_retry(self.db, sid, commit=True)
        asyncio.run(ai.execute(self.db, call_id))
        return self.collect(sid, before, {**meta, "learner": None, "manual_retry": True})

    def next(self, sid):
        st = self.state(sid)
        next_move = self.runtime.continue_controlled_c11_move(self.db, sid, st["approval_version"], commit=True)
        return next_move

    def close(self, keep=False):
        import psycopg
        if self.db is not None:
            self.db.close()
        if not keep:
            with psycopg.connect(self.admin.set(drivername="postgresql").render_as_string(hide_password=False), autocommit=True) as conn:
                conn.execute(f'DROP DATABASE IF EXISTS "{self.db_name}" WITH (FORCE)')


# ------------------------------------------------------------------ scenarios
def run_move(h, sid, ped, steps, scenario):
    guided = [s.split(":", 1) for s in steps if not s.startswith("doubt:")]
    doubts = [s.split(":", 1)[1] for s in steps if s.startswith("doubt:")]
    st = h.state(sid)
    h.turn(sid, None, scenario=scenario, step="opening", move=st["move"], policy=st["policy"], ped=ped)
    st = h.state(sid)
    index = 0
    while st["status"] == "AWAITING_LEARNER" and index < len(guided) + 2:
        kind, text = guided[index] if index < len(guided) else ("nudge", "I'm still not sure, can you help me?")
        h.turn(sid, text, scenario=scenario, step=f"answer:{kind}", move=st["move"], policy=st["policy"], ped=ped)
        index += 1
        st = h.state(sid)
    if st["status"] == "DELIVERY_EXCEPTION" or st["phase"] != "INTERVENTION_ACTIVE":
        return st
    if st["status"] != "APPROVED_AWAITING_NEXT":                       # not approved yet: one nudge, then give up on this move
        h.turn(sid, "ok, I think I understand, please go on", scenario=scenario, step="nudge", move=st["move"], policy=st["policy"], ped=ped)
        st = h.state(sid)
    if st["status"] == "APPROVED_AWAITING_NEXT":
        for text in doubts:
            h.turn(sid, text, scenario=scenario, step="doubt", move=st["move"], policy=st["policy"], ped=ped)
            st = h.state(sid)
            if st["status"] == "RESPONDING_TO_DOUBT":                  # let the learner close the doubt so Next becomes available
                h.turn(sid, "ok, that makes sense, thank you", scenario=scenario, step="close_doubt", move=st["move"], policy=st["policy"], ped=ped)
                st = h.state(sid)
    return st


def run_teaching_pass(h, ped, plan):
    sid = h.new_session(ped)
    scenario = f"teaching_{ped}"
    for _ in range(40):
        st = h.state(sid)
        if st["phase"] != "INTERVENTION_ACTIVE":
            break
        steps = plan.get(st["subsection"], {}).get(st["move"].split("-")[-1], [])
        st = run_move(h, sid, ped, steps, scenario)
        if st["status"] != "APPROVED_AWAITING_NEXT":
            h.records.append({"scenario": scenario, "step": "STOPPED", "state_after": st})
            break
        if h.next(sid) is None:
            break
    return sid


def run_continuity(h):
    sid = h.new_session("P2")
    scenario = "continuity_P2_C1.1_M03"
    for _ in range(6):                                                   # advance to the C1.1 M03 guided question
        st = h.state(sid)
        if st["move"] == "C1.1-P2-M03":
            break
        steps = ["correct:110 is a sequence of three bits, while 1 is just a single bit."] if st["move"] == "C1.1-P2-M02" else []
        run_move(h, sid, "P2", steps, scenario + "_setup")
        h.next(sid)
    h.turn(sid, None, scenario=scenario, step="opening", move="C1.1-P2-M03")
    h.turn(sid, "101", scenario=scenario, step="answer:incorrect", move="C1.1-P2-M03")
    for label, text in CONTINUITY:
        st = h.state(sid)
        h.turn(sid, text, scenario=scenario, step=f"doubt:{label}", move=st["move"])
    return sid


def run_faults(h):
    """Realistic provider failures against the real provider path (faults injected by the proxy; non-faulted calls are real)."""
    from solo_harness.db.models import LLMCall, Message
    results = []

    def guided_session():
        sid = h.new_session("P2")
        run_move(h, sid, "P2", [], "faults_setup")                      # M01 (explain) approved
        h.next(sid)
        h.turn(sid, None, scenario="faults_setup", step="question", move="C1.1-P2-M02")
        return sid

    def learner_rows(sid, text):
        return len([m for m in h.db.scalars(select(Message).where(Message.role == "LEARNER")) if m.content_text == text])

    def run_case(name, fault, count, expect_status, expect_class, schema="V051TutorOutput", fast=False):
        sid = guided_session()
        text = f"fault case {name}: 110 is three bits and 1 is one bit"
        h.proxy.inject(fault, count, schema)
        before = h._snapshot_ids(sid)
        ai = h.ai_fast if fast else h.ai
        call_id = ai.reserve_tutor(h.db, sid, learner_text=text, commit=True)
        asyncio.run(ai.execute(h.db, call_id))
        h.db.expire_all()
        call = h.db.get(LLMCall, call_id)
        rec = h.collect(sid, before, {"scenario": "faults", "step": name, "learner": text, "fault": f"{fault}x{count}"})
        visible = [m for m in rec["tutor_messages"]]
        outcome = {"case": name, "fault": f"{fault}x{count}", "first_call": f"{call.status}/{call.error_class}", "expected": f"{expect_status}/{expect_class}",
                   "transient_retries": len(call.request_payload.get("automatic_transport_retries") or []), "tutor_messages_visible_after_fault": len(visible)}
        if call.status != "SUCCEEDED":
            h.proxy.clear_faults()
            r = h.retry(sid, fast=fast, scenario="faults", step=name + ":manual_retry")
            outcome["retry"] = [f"{c['status']}/{c['error_class']}" for c in r["calls"]]
            outcome["retry_visible_tutor_messages"] = len(r["tutor_messages"])
        outcome["learner_message_rows"] = learner_rows(sid, text)
        outcome["ok"] = (f"{call.status}/{call.error_class}" == f"{expect_status}/{expect_class}" and outcome["learner_message_rows"] == 1)
        results.append(outcome)

    run_case("rate_limit_once_then_ok", "http429", 1, "SUCCEEDED", "None")           # transient: the app's automatic retry recovers
    run_case("server_error_exhausts_retries", "http500", 3, "FAILED", "TECHNICAL_FAILURE")
    run_case("malformed_json", "malformed", 1, "INVALID_OUTPUT", "VALIDATION_FAILURE")
    run_case("empty_output", "empty", 1, "INVALID_OUTPUT", "VALIDATION_FAILURE")
    run_case("wrong_schema", "wrong_schema", 1, "INVALID_OUTPUT", "VALIDATION_FAILURE")
    run_case("timeout", "slow:5", 3, "FAILED", "TECHNICAL_FAILURE", fast=True)       # client timeout is 3 s here; 3 automatic attempts
    # Judge side: an invalid Judge reply must not remove the visible Tutor message; retry re-requests the Judge.
    sid = h.new_session("P1")
    h.proxy.inject("malformed", 1, "ConversationJudgeOutput")
    rec = h.turn(sid, None, scenario="faults", step="judge_malformed", move="C1.1-P1-M01")
    judge = [c for c in rec["calls"] if c["purpose"] == "CONVERSATION_JUDGE"]
    outcome = {"case": "judge_malformed", "judge_calls": [f"{c['status']}/{c['error_class']}" for c in judge], "tutor_messages_visible": len(rec["tutor_messages"])}
    h.proxy.clear_faults()
    r = h.retry(sid, scenario="faults", step="judge_malformed:manual_retry")
    outcome["retry"] = [f"{c['purpose']}:{c['status']}" for c in r["calls"]]
    outcome["state_after_retry"] = r["state_after"]["status"]
    outcome["ok"] = bool(judge) and judge[0]["status"] == "INVALID_OUTPUT" and len(rec["tutor_messages"]) == 1
    results.append(outcome)
    results.append(run_judge_not_applied(h))
    (h.out / "faults.json").write_text(json.dumps(results, indent=2, default=str))
    return results


def run_judge_not_applied(h):
    """A received Judge response that cannot be applied locally must be re-applied from the saved response (no new provider call)."""
    sid = h.new_session("P1")
    real, state = h.runtime.apply_v051_conversation_judge, {"n": 0}

    def flaky(*a, **k):
        state["n"] += 1
        if state["n"] == 1:
            raise RuntimeError("simulated local application failure")
        return real(*a, **k)
    h.runtime.apply_v051_conversation_judge = flaky
    rec = h.turn(sid, None, scenario="faults", step="judge_not_applied", move="C1.1-P1-M01")
    from solo_harness.db.models import LLMCall
    saved = h.db.scalars(select(LLMCall).where(LLMCall.session_id == sid, LLMCall.purpose == "CONVERSATION_JUDGE")).one()
    saved_decision = json.loads(saved.raw_response_text)["choices"][0]["message"]["content"] if saved.raw_response_text else None
    saved_decision = json.loads(saved_decision)["decision"] if saved_decision else None
    calls_before = h.proxy.calls
    r = h.retry(sid, scenario="faults", step="judge_not_applied:manual_retry")
    h.runtime.apply_v051_conversation_judge = real
    made = h.proxy.calls - calls_before
    # Re-applying the SAVED response must not itself call the provider. If that saved Judge decision was ADVANCE nothing else happens
    # (0 calls). If it was CONTINUE, applying it correctly asks for a repair Tutor turn and a fresh review (2 calls) - real Judges vary.
    expected = 0 if saved_decision == "ADVANCE" else 2
    return {"case": "judge_response_not_applied_locally", "session": str(sid), "saved_judge_decision": saved_decision,
            "first": [f"{c['purpose']}:{c['status']}/{c['error_class']}" for c in rec["calls"]],
            "retry_provider_calls_made": made, "expected_calls_for_saved_decision": expected,
            "state_after_retry": r["state_after"]["status"],
            "ok": made == expected and r["state_after"]["status"] == "APPROVED_AWAITING_NEXT"}


def run_repair_limit(h):
    """Six synthetic Judge CONTINUEs on a MOVE review with a REAL Tutor must pause C1; on a DOUBT review they must not."""
    from solo_harness.db.models import ProtocolEvent
    out = {}
    sid = h.new_session("P1")
    h.proxy.inject("judge_continue", 8, "ConversationJudgeOutput")
    rec = h.turn(sid, None, scenario="repair_limit_move", step="opening", move="C1.1-P1-M01")
    events = [e for e in h.db.scalars(select(ProtocolEvent).where(ProtocolEvent.session_id == sid)) if e.event_type == "V051_SUBSECTION_DELIVERY_EXCEPTION"]
    out["move_review"] = {"tutor_calls": sum(c["purpose"] == "TUTOR" for c in rec["calls"]), "judge_calls": sum(c["purpose"] == "CONVERSATION_JUDGE" for c in rec["calls"]),
                          "delivery_exception_events": len(events), "state": rec["state_after"]["status"], "tutor_messages": len(rec["tutor_messages"])}
    h.proxy.clear_faults()
    sid = h.new_session("P1")
    h.turn(sid, None, scenario="repair_limit_doubt", step="opening", move="C1.1-P1-M01")           # real Tutor + real Judge approve the move
    h.proxy.inject("judge_continue", 8, "ConversationJudgeOutput")
    rec = h.turn(sid, "Why do we count the ones at all?", scenario="repair_limit_doubt", step="doubt", move="C1.1-P1-M01")
    events = [e for e in h.db.scalars(select(ProtocolEvent).where(ProtocolEvent.session_id == sid)) if e.event_type == "V051_SUBSECTION_DELIVERY_EXCEPTION"]
    out["doubt_review"] = {"tutor_calls": sum(c["purpose"] == "TUTOR" for c in rec["calls"]), "judge_calls": sum(c["purpose"] == "CONVERSATION_JUDGE" for c in rec["calls"]),
                           "delivery_exception_events": len(events), "state": rec["state_after"]["status"]}
    h.proxy.clear_faults()
    (h.out / "repair_limit.json").write_text(json.dumps(out, indent=2))
    return out


def run_judge_calibration(h):
    """Real blind assessment Judge on synthetic responses of known quality, for each fixed set (repeated once to see stability)."""
    from solo_harness.runtime.ai import LLMRequest  # noqa: F401
    from solo_harness.runtime.fixed_assessment import construct_fixed_assessment
    from solo_harness.runtime.v051_assessment import v051_judge_messages
    from solo_harness.runtime.v051_judge import V05SubjectiveJudgment
    compiled = h.runtime._compiled(h.db, h.db.get(__import__("solo_harness.db.models", fromlist=["Session"]).Session, h.new_session("P1")))
    results = []
    for form in [f for f in compiled.assessment_families["C1"]["forms"] if f.get("task_type") == "V051_FIXED_ASSESSMENT"]:
        package = construct_fixed_assessment(compiled, form)
        prompt = package["public"]["subjective"]["prompt"]
        resolved = package["private"]["subjective_resolved"]
        for quality, text in CALIBRATION.get(form["id"], {}).items():
            for repeat in (1, 2):
                messages = v051_judge_messages(compiled, resolved, prompt, text)
                request = h.ai._request("JUDGE", messages, h.settings.judge_model, V05SubjectiveJudgment, {})
                started = time.time()
                try:
                    raw = asyncio.run(h.ai.client.send(h.ai.client.prepare(request)))
                    parsed = V05SubjectiveJudgment.model_validate(__import__("json").loads(raw.structured_candidate if isinstance(raw.structured_candidate, str) else json.dumps(raw.structured_candidate)))
                    results.append({"form": form["id"], "quality": quality, "repeat": repeat, "points": parsed.subjective_points, "reason": parsed.reason,
                                    "seconds": round(time.time() - started, 1)})
                except Exception as exc:                               # noqa: BLE001
                    results.append({"form": form["id"], "quality": quality, "repeat": repeat, "error": f"{type(exc).__name__}: {str(exc)[:160]}"})
    (h.out / "judge_calibration.json").write_text(json.dumps(results, indent=2))
    return results


CALIBRATION: dict = {}      # filled in by calibration_responses.py (kept out of this file so the plans stay readable)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--admin-url", required=True)
    parser.add_argument("--env-file", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--only", default="teaching,continuity,faults,repair,judge")
    parser.add_argument("--max-cost", type=float, default=150.0)
    parser.add_argument("--max-calls", type=int, default=450)
    parser.add_argument("--keep-db", action="store_true")
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cfg = load_provider_config(args.env_file)
    proxy = RealProviderProxy(cfg["base_url"], cfg["api_key"], max_calls=args.max_calls, max_cost=args.max_cost).start()
    import tempfile
    tmp = Path(tempfile.mkdtemp(prefix="ekagra-real-"))
    h = None
    try:
        h = Harness(args.admin_url, proxy, {"tutor": cfg["tutor_model"], "judge": cfg["judge_model"]}, out, tmp)
        from c1_e2e_support.calibration_responses import CALIBRATION as CAL
        CALIBRATION.update(CAL)
        only = set(args.only.split(","))
        sessions = {}
        if "teaching" in only:
            for ped, plan in (("P2", P2_PLAN), ("P1", P1_PLAN), ("P3", P3_PLAN)):
                sessions[f"teaching_{ped}"] = str(run_teaching_pass(h, ped, plan))
                print(f"[{ped}] teaching pass done | spent {proxy.spent:.2f} | calls {proxy.calls}", flush=True)
        if "continuity" in only:
            sessions["continuity"] = str(run_continuity(h))
            print(f"[continuity] done | spent {proxy.spent:.2f}", flush=True)
        if "faults" in only:
            run_faults(h)
            print(f"[faults] done | spent {proxy.spent:.2f}", flush=True)
        if "judgeapply" in only:
            print(json.dumps(run_judge_not_applied(h), default=str), flush=True)
        if "repair" in only:
            run_repair_limit(h)
            print(f"[repair] done | spent {proxy.spent:.2f}", flush=True)
        if "judge" in only:
            run_judge_calibration(h)
            print(f"[judge] done | spent {proxy.spent:.2f}", flush=True)
        # database consistency over every session this run created (the same checker the browser tests use)
        from c1_e2e_support.consistency import check_session
        import psycopg
        dsn = h.admin.set(database=h.db_name, drivername="postgresql").render_as_string(hide_password=False)

        def query(sql, params=()):
            with psycopg.connect(dsn, autocommit=True) as conn:
                return conn.execute(sql, params).fetchall()
        stack = SimpleNamespace(query=query, db_url=h.db_url)
        consistency = {}
        for (sid,) in query("select id::text from sessions"):
            try:
                consistency[sid] = check_session(stack, sid)
            except AssertionError as exc:
                consistency[sid] = f"VIOLATION: {exc}"
        summary = {"proxy": proxy.summary(), "sessions": sessions, "consistency": consistency,
                   "provider": {"base_url_host": cfg["base_url"].split("/")[2], "tutor_model": cfg["tutor_model"], "judge_model": cfg["judge_model"]}}
        (out / "summary.json").write_text(json.dumps(summary, indent=2, default=str))
        (out / "proxy_log.json").write_text(json.dumps(proxy.log, indent=2, default=str))
        print(json.dumps(summary["proxy"]), flush=True)
    finally:
        if h is not None:
            h.close(keep=args.keep_db)
        proxy.stop()


if __name__ == "__main__":
    main()
