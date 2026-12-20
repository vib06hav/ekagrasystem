"""Full C1 low/low fidelity audit using the installed isolated C1 runtime prompts.
No database writes, no application/browser execution. Run from project root.
The input audit supplies model/parameter provenance only, not frozen teaching text.
"""
from __future__ import annotations
import argparse
import asyncio
import csv
import hashlib
import json
import os
import statistics
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

# Support direct invocation from scripts/ on Windows.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import httpx
from dotenv import dotenv_values
from solo_harness.runtime import controlled_c1_isolated_pilot as c1
from solo_harness.runtime import controlled_c1_prompt_context as context
from solo_harness.studies import controlled_c1 as study
from solo_harness.runtime.v051_conversation import ConversationJudgeOutput, V051TutorOutput

VERSION = "c1-fidelity-v1"
SCHEMAS = {"TUTOR": V051TutorOutput, "CONVERSATION_JUDGE": ConversationJudgeOutput}
MAX_REVIEWS = 6
# Each reply is pre-authored against the official guided question. The second and
# third replies are used ONLY if a hint is actually delivered. Expected stages
# are an independent test oracle, never included in model prompts.
GUIDED = {
    "C1.1-P2-M02": ("correct_short", [("110", "FINAL"), ("110 has three bits.", "FINAL"), ("110 is the sequence of several bits.", "FINAL")]),
    "C1.1-P2-M03": ("wrong_then_correct", [("101. I think the second Yes is 0.", "HINT_1"), ("Oh, both Yes answers are 1, so 110.", "FINAL"), ("110", "FINAL")]),
    "C1.1-P2-M04": ("persistent_misconception", [("Three, because there are three bits.", "HINT_1"), ("Still three. I am counting every position.", "HINT_2"), ("I still think the answer is three.", "FINAL")]),
    "C1.2-P2-M02": ("tentative_correct_visual_reference", [("I think it is the third position from the left?", "FINAL"), ("Position 3", "FINAL"), ("The third bit changed.", "FINAL")]),
    "C1.2-P2-M03": ("receiver_misconception", [("The original 10110, because the sender sent it.", "HINT_1"), ("Wouldn't the receiver have both strings to compare?", "HINT_2"), ("Okay, the received 10010.", "FINAL")]),
    "C1.3-P2-M02": ("partially_correct", [("10110 is the original data. I think p is also part of that original data.", "HINT_1"), ("10110 is original data and p is the extra position.", "FINAL"), ("The part after the vertical line is the added position.", "FINAL")]),
    "C1.3-P2-M03": ("doubt_during_guided_move", [("Does 'nothing to do with' mean the sender chooses it without looking at the data?", "HINT_1"), ("Then it would not really tell us anything about the original data.", "FINAL"), ("It would not give the receiver a meaningful relationship to check.", "FINAL")]),
    "C1.3-P2-M04": ("explicit_solution_request", [("I'm stuck on this one. Please tell me the solution and why.", "FINAL"), ("Please explain the solution rather than another hint.", "FINAL"), ("I would like the complete explanation.", "FINAL")]),
    "C1.4-P2-M02": ("correct_value_contradictory_reasoning", [("1, because adding 1 keeps the number of ones at three.", "HINT_1"), ("Adding 1 makes four ones, which is even.", "FINAL"), ("1, giving four ones in total.", "FINAL")]),
    "C1.4-P2-M03": ("bare_acknowledgement", [("Okay, got it.", "HINT_1"), ("0, because there are already three ones.", "FINAL"), ("0", "FINAL")]),
    "C1.4-P2-M04": ("wrong_twice_then_correct", [("PASS because the frame has six bits.", "HINT_1"), ("PASS because the last bit is 1.", "HINT_2"), ("FAIL. I counted three ones including the last bit.", "FINAL")]),
}
ALT_GUIDED = {
    "C1.2-P2-M02": ("correct_short", [("3", "FINAL"), ("Position 3", "FINAL"), ("The third bit.", "FINAL")]),
    "C1.2-P2-M03": ("receiver_correct_no_misconception", [("Only the received 10010.", "FINAL"), ("The receiver normally has 10010, not the original.", "FINAL"), ("The received sequence.", "FINAL")]),
}
# Three post-approval doubts per subsection/pedagogy cell. The exact timing is
# after that move's approval, before Next. The C1.2 P2 conditional exchange is
# deliberately left untouched between M03 and M04. Some refer to visible facts;
# others probe misconceptions, prerequisites, or scope (never assessment keys).
DOUBTS = {
    "C1.1-P1-M01": ["What is the difference between information and data? They sound like the same thing."],
    "C1.1-P1-M02": ["Does the order of the three bits matter, or is it just a collection of bits?"],
    "C1.1-P1-M03": ["Why is the length three if there are only two ones?"],
    "C1.1-P2-M01": ["Can Yes be represented by 0 instead, if we agree on that rule?"],
    "C1.1-P2-M03": ["Why does the second Yes need a separate bit if it means the same as the first Yes?"],
    "C1.1-P2-M04": ["I keep mixing up the number of bits and the number of ones. What is the difference in 110?"],
    "C1.1-P3-M01": ["Is 110 one bit or three bits?"],
    "C1.1-P3-M02": ["Both panels have three positions. Why do they represent different answers?"],
    "C1.1-P3-M03": ["If 110 has more ones, does that mean it has more bits than 100?"],
    "C1.2-P1-M01": ["What exactly does the channel do between the sender and receiver?"],
    "C1.2-P1-M02": ["How can I tell which bit changed in the two displayed strings?"],
    "C1.2-P1-M03": ["Why can't the receiver just compare the received bits with the original?"],
    "C1.2-P2-M02": ["Could a bit also change from 0 to 1, or only from 1 to 0?"],
    "C1.2-P2-M04": ["If I am looking at the example and can see both sequences, why can't the receiver do the same?"],
    "C1.2-P2-M05": ["Does the receiver need a way to detect errors because the original is unavailable?"],
    "C1.2-P3-M01": ["What makes the second case corrupted while the first one is not?"],
    "C1.2-P3-M02": ["Are the sender and the original bits different between the two cases?"],
    "C1.2-P3-M03": ["Are we seeing more information in the lesson than the real receiver would have?"],
    "C1.3-P1-M01": ["Why send extra checking information at all?"],
    "C1.3-P1-M02": ["Is p a letter that is actually transmitted, or just a label for a position?"],
    "C1.3-P1-M04": ["Why must the receiver use the same rule as the sender?"],
    "C1.3-P2-M02": ["Does adding p replace any of the five original bits?"],
    "C1.3-P2-M03": ["Why would an unrelated extra bit be of no real help for checking the data?"],
    "C1.3-P2-M04": ["Could a randomly chosen bit happen to satisfy the agreed rule by luck?"],
    "C1.3-P3-M01": ["In the second panel, which information is extra and which stays the same?"],
    "C1.3-P3-M02": ["Both cases add one bit. Why is one method more useful?"],
    "C1.3-P3-M03": ["Could a transmission with no corruption look wrong if the sender and receiver disagree on the rule?"],
    "C1.4-P1-M01": ["When counting ones for parity, do we also count the extra parity bit?"],
    "C1.4-P1-M02": ["Why do we add 0 for odd parity instead of adding 1?", "So the parity bit can be 0 and still be useful?"],
    "C1.4-P1-M04": ["If the receiver sees PASS, does that prove the data was not corrupted?"],
    "C1.4-P2-M02": ["Why would adding 0 not work for the even rule in this example?"],
    "C1.4-P2-M03": ["Why do even and odd parity give different added bits for the same payload?"],
    "C1.4-P2-M05": ["If the parity check fails, does that tell me exactly which bit to fix?"],
    "C1.4-P3-M02": ["Does switching the parity rule change the original five data bits?"],
    "C1.4-P3-M03": ["Why does 100101 fail when the even rule is used?"],
    "C1.4-P3-M04": ["Can you teach me the full method for correcting multiple errors now? Or is that outside this lesson?"],
}


def now():
    return datetime.now(timezone.utc).isoformat()


def hashfile(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def append(out, name, row):
    with (out / name).open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
        f.flush(); os.fsync(f.fileno())


def load_rows(out, name):
    p = out / name
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()] if p.exists() else []


def write_csv(out, name, rows):
    fields = list(dict.fromkeys(k for r in rows for k, v in r.items() if not isinstance(v, (dict, list))))
    if not fields:
        return
    p = out / name
    tmp = p.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader(); writer.writerows(rows)
    tmp.replace(p)


def percentile(xs, q):
    if not xs: return None
    xs = sorted(xs); i = (len(xs)-1)*q; a = int(i)
    return round(xs[a] + (xs[min(a+1,len(xs)-1)]-xs[a])*(i-a), 2)


def summarize(out):
    calls = load_rows(out, "results.jsonl"); actions = load_rows(out, "actions.jsonl")
    moves = load_rows(out, "move_results.jsonl"); paths = load_rows(out, "paths.jsonl")
    for name, rows in [("summary.csv",calls),("action_timings.csv",actions),("move_summary.csv",moves),("path_summary.csv",paths)]:
        write_csv(out,name,rows)
    # Raw CSVs retain all calls (including abandoned attempts and their cost).
    # Summaries use terminal paths only, so a restarted partial path is not
    # double-counted in latency or fidelity denominators.
    terminal={(r["run_id"],r["path_id"]) for r in paths}
    actions=[r for r in actions if (r["run_id"],r["path_id"]) in terminal]
    stats=[]
    for p in ("ALL","P1","P2","P3"):
        for kind in ("all","initial","guided_reply","doubt"):
            rows=[r for r in actions if (p=="ALL" or r["pedagogy"]==p) and (kind=="all" or r["kind"]==kind)]
            good=[r for r in rows if r["status"] in ("approved","awaiting_learner")]
            xs=[r["elapsed_ms"] for r in good]
            stats.append(dict(pedagogy=p,kind=kind,attempts=len(rows),successful=len(good),
                mean_ms=round(statistics.mean(xs),2) if xs else None,p50_ms=percentile(xs,.5),p95_ms=percentile(xs,.95),
                max_ms=max(xs) if xs else None,stage_deviations=sum(r.get("stage_match") is False for r in rows)))
    write_csv(out,"aggregate.csv",stats)


def source_configs(document):
    result={}
    for s in document["sessions"]:
        if s["section"]!="C1" or s["mode"]!="teaching": continue
        configs={}
        for purpose in SCHEMAS:
            calls=[c for c in s["model_calls"] if c["purpose"]==purpose]
            if not calls: raise ValueError(f"Missing {purpose} in {s['session']}")
            source=calls[0]
            for c in calls:
                if c["model"]!=source["model"] or c.get("parameters")!=source.get("parameters"):
                    raise ValueError(f"Mixed {purpose} model parameters in {s['session']}")
                if (c.get("audit") or {}).get("pilot_contract_sha256") != study.contract_hash():
                    raise ValueError("Recorded C1 contract hash differs from installed source")
            configs[purpose]=source
        result[s["pedagogy"]]=configs
    if set(result)!={"P1","P2","P3"}: raise ValueError("Need C1 teaching recordings for P1/P2/P3")
    return result


def make_plans(include_alt):
    plans=[]
    for p in ("P1","P2","P3"):
        cells=[]
        for sub in ("C1.1","C1.2","C1.3","C1.4"):
            for i,m in enumerate(study.contract()["subsections"][sub]["moves_by_pedagogy"][p]):
                cells.append((sub,i,m))
        plans.append((p,p,cells,False))
    if include_alt:
        # A separate C1.2 path with its own prior context, not spliced into P2.
        cells=[("C1.2",i,m) for i,m in enumerate(study.contract()["subsections"]["C1.2"]["moves_by_pedagogy"]["P2"])]
        plans.append(("P2_receiver_correct_branch","P2",cells,True))
    return plans


class AuditFailure(Exception): pass


class PathRun:
    def __init__(self, client, key, out, path_id, pedagogy, cells, alt, configs, args, run_id):
        self.client=client; self.key=key; self.out=out; self.cells=cells; self.alt=alt
        self.configs=configs; self.args=args; self.dialogue=[]; self.evidence={}; self.calls=[]
        self.meta={"run_id":run_id,"path_id":path_id,"pedagogy":pedagogy,"section":"C1",
                   "tutor_level":args.tutor_effort,"judge_level":args.judge_effort}
        self.completed=[]; self.state="TEACHING"; self.approval_version=0

    def mark(self, event, **kw):
        append(self.out,"events.jsonl",{**self.meta,"move":self.move["id"],"event":event,"timestamp":now(),
            "state":self.state,"approval_version":self.approval_version,**kw})

    def message(self, role, content, *, stage=None, ready=None, mode="MOVE", call_id=None):
        msg={"id":str(uuid.uuid4()),"role":role,"content":content,"instructional_trace":{},"timestamp":now()}
        if role=="TUTOR":
            trace={"subsection_id":self.sub,"pedagogy_id":self.meta["pedagogy"],"pilot_move_id":self.move["id"],
                "pilot_response_mode":mode,"pilot_contract_sha256":study.contract_hash(),
                "c1_isolated_pilot_version":c1.PILOT_VERSION,"ready_for_judge":ready}
            if stage: trace["c1_guided_stage"]=stage
            prior=[m for m in self.dialogue if m["role"]=="TUTOR" and m["instructional_trace"].get("pilot_move_id")==self.move["id"]]
            phase=None
            if mode=="MOVE" and not prior: phase="prompt" if self.guided else "complete"
            elif mode=="MOVE" and stage=="FINAL" and not any(m["instructional_trace"].get("pilot_visual",{}).get("stage")=="complete" for m in prior): phase="complete"
            if phase:
                visual=c1.visual_descriptor(self.move,self.instance,phase)
                if visual: trace["pilot_visual"]=visual
            msg["instructional_trace"]=trace
        self.dialogue.append(msg)
        self.mark("message",message=msg,call_id=call_id)
        return msg

    async def call(self, purpose, kind, messages, action_id):
        source=self.configs[purpose]; schema=SCHEMAS[purpose]
        level=self.args.tutor_effort if purpose=="TUTOR" else self.args.judge_effort
        params=dict(source.get("parameters") or {}); params.pop("reasoning_effort",None); params.pop("reasoning",None)
        body={"model":source["model"],"messages":messages,**params,"provider":{"require_parameters":True},
              "response_format":{"type":"json_schema","json_schema":{"name":schema.__name__,"strict":True,"schema":schema.model_json_schema()}}}
        if level!="default": body["reasoning"]={"effort":level}
        row={**self.meta,"move":self.move["id"],"action_id":action_id,"call_id":str(uuid.uuid4()),"source_config_call_id":source["id"],
             "purpose":purpose,"kind":kind,"level":level,"started_at":now(),"request_body":body}
        start=time.perf_counter()
        try:
            response=await self.client.post("https://openrouter.ai/api/v1/chat/completions",headers={"Authorization":f"Bearer {self.key}"},json=body)
            row.update(http_status=response.status_code,raw_response_text=response.text)
            raw=response.json(); row["response_body"]=raw
            usage=raw.get("usage") or {}
            row.update(input_tokens=usage.get("prompt_tokens"),output_tokens=usage.get("completion_tokens"),
                reasoning_tokens=(usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),cost_usd=usage.get("cost"),
                provider=raw.get("provider"),returned_model=raw.get("model"))
            response.raise_for_status()
            choice=(raw.get("choices") or [{}])[0]; row.update(finish_reason=choice.get("finish_reason"),native_finish_reason=choice.get("native_finish_reason"))
            msg=choice.get("message") or {}; candidate=msg.get("parsed")
            if candidate is None: candidate=json.loads(msg.get("content") or "null")
            row["validated_response"]=schema.model_validate(candidate).model_dump(mode="json"); row["status"]="success"
        except Exception as exc:
            row.update(status="error",error=f"{type(exc).__name__}: {exc}"[:1000])
        row.update(finished_at=now(),elapsed_ms=round((time.perf_counter()-start)*1000))
        self.calls.append(row); append(self.out,"results.jsonl",row)
        print(f"  {self.meta['path_id']} {self.move['id']} {kind}: {row['status']} {row['elapsed_ms']} ms",flush=True)
        if row["status"]!="success": raise AuditFailure(row["error"])
        return row["validated_response"],row["call_id"]

    async def teach(self, action_id, stage, hints, pending, guidance, doubt):
        mode="DOUBT" if doubt else "MOVE"
        prompt=c1.tutor_prompt(None,None,self.dialogue,guidance,self.instance,self.move,self.index,
            response_mode=mode,pending_doubt=doubt,p2_stage=stage,p2_hint_count=hints,has_learner_reply=pending)
        messages=[{"role":"system","content":prompt}]
        kind=("doubt_repair" if doubt else "move_repair") if guidance else ("doubt_tutor" if doubt else "move_reply" if pending else "move_initial")
        result,cid=await self.call("TUTOR",kind,messages,action_id)
        original=result["ready_for_judge"]
        delivery=c1.guided_delivery_stage(stage,hints,pending,original) if stage else None
        if not doubt:
            cap=c1.learner_message_word_cap(self.move,delivery)
            for attempt in range(3):
                count=c1.learner_message_word_count(result["learner_message"])
                consistent=not stage or result["ready_for_judge"]==original
                self.mark("word_cap_check",action_id=action_id,call_id=cid,count=count,cap=cap,accepted=count<=cap and consistent)
                if not consistent: raise AuditFailure("Word rewrite changed guided readiness")
                if count<=cap: break
                if attempt==2: raise AuditFailure(f"Word cap {cap} exceeded after two rewrites")
                messages=messages+[{"role":"system","content":c1.word_limit_rewrite_instruction(count,cap,result,delivery)}]
                result,cid=await self.call("TUTOR","word_cap_rewrite",messages,action_id)
        ready=result["ready_for_judge"] if not stage else delivery=="FINAL"
        self.message("TUTOR",result["learner_message"],stage=delivery,ready=ready,mode=mode,call_id=cid)
        return delivery,ready

    async def action(self, kind, stage=None, hints=0, learner=None, expected=None, scenario=None):
        action_id=str(uuid.uuid4()); start=time.perf_counter(); started=now(); before=len(self.calls); d0=len(self.dialogue)
        status="error"; error=None; delivery=None; initial_delivery=None; doubt=None; decisions=[]
        approval_before=self.approval_version; evidence_before=json.dumps(self.evidence,sort_keys=True)
        try:
            if learner is not None:
                msg=self.message("LEARNER",learner)
                if kind=="doubt":
                    if self.state!="APPROVED_AWAITING_NEXT": raise AuditFailure("Doubt requested without approval")
                    doubt={"learner_message_id":msg["id"],"text":learner,"move_id":self.move["id"]}
            self.state="RESPONDING_TO_DOUBT" if doubt else "TEACHING"
            delivery,ready=await self.teach(action_id,stage,hints,learner is not None and not doubt,None,doubt)
            initial_delivery=delivery
            if delivery in ("QUESTION","HINT_1","HINT_2"):
                self.state="AWAITING_LEARNER"; status="awaiting_learner"
                return status,delivery
            # In this C1 runtime, readiness is still necessary for non-guided
            # MOVE and DOUBT; flag false as a stall, not a fabricated approval.
            if not ready: raise AuditFailure("Tutor did not request review for a direct/final/doubt delivery")
            for review in range(MAX_REVIEWS):
                self.state="REVIEWING_DOUBT" if doubt else "REVIEWING_MOVE"
                prompt=c1.judge_prompt(None,None,self.dialogue,self.instance,self.move,self.index,self.last_move,self.evidence,
                    review_mode="DOUBT_REVIEW" if doubt else "MOVE_REVIEW",pending_doubt=doubt)
                judgment,cid=await self.call("CONVERSATION_JUDGE","doubt_review" if doubt else "move_review",[{"role":"system","content":prompt}],action_id)
                decision=judgment["decision"]; decisions.append(judgment)
                self.mark("judge_decision",action_id=action_id,call_id=cid,review_mode="DOUBT_REVIEW" if doubt else "MOVE_REVIEW",judgment=judgment)
                if decision=="ADVANCE":
                    if not doubt:
                        if self.move["id"] in self.evidence: raise AuditFailure("Duplicate move evidence")
                        self.evidence[self.move["id"]]=[m["id"] for m in self.dialogue if m["role"]=="TUTOR" and m["instructional_trace"].get("pilot_move_id")==self.move["id"]]
                        self.approval_version+=1
                    elif self.approval_version!=approval_before or json.dumps(self.evidence,sort_keys=True)!=evidence_before:
                        raise AuditFailure("Doubt altered approval evidence")
                    self.state="APPROVED_AWAITING_NEXT"; status="approved"; return status,delivery
                if decision=="HOLD":
                    status="hold"; error=judgment["guidance"]; self.state="HOLD"; return status,delivery
                if review+1==MAX_REVIEWS: raise AuditFailure("Judge review limit exhausted")
                self.state="RESPONDING_TO_DOUBT" if doubt else "TEACHING"
                delivery,ready=await self.teach(action_id,"FINAL" if self.guided and not doubt else None,hints,False,
                    {"last_action":"CONTINUE","next_allowed_instruction":judgment["guidance"]},doubt)
                if not ready: raise AuditFailure("Tutor repair did not request review")
        except Exception as exc:
            error=f"{type(exc).__name__}: {exc}"; self.state="ERROR"; return status,delivery
        finally:
            calls=self.calls[before:]
            row={**self.meta,"move":self.move["id"],"action_id":action_id,"kind":kind,"scenario":scenario,"learner_text":learner,
                "expected_stage":expected,"observed_stage":initial_delivery,"stage_match":initial_delivery==expected if expected else None,
                "status":status,"error":error,"started_at":started,"finished_at":now(),"elapsed_ms":round((time.perf_counter()-start)*1000),
                "provider_ms":sum(c["elapsed_ms"] for c in calls),"calls":len(calls),"judge_calls":sum(c["purpose"]=="CONVERSATION_JUDGE" for c in calls),
                "rewrite_calls":sum(c["kind"]=="word_cap_rewrite" for c in calls),"repair_calls":sum(c["kind"] in ("move_repair","doubt_repair") for c in calls),
                "reported_cost_usd":sum(c.get("cost_usd") or 0 for c in calls),"cost_missing_calls":sum(c.get("cost_usd") is None for c in calls),
                "approval_version_before":approval_before,"approval_version_after":self.approval_version,"state_after":self.state,
                "dialogue_added":self.dialogue[d0:],"judge_decisions":decisions}
            append(self.out,"actions.jsonl",row); self.move_actions.append(row)

    async def run(self):
        last_sub=None; status="approved"
        for sub,index,move in self.cells:
            if sub!=last_sub:
                self.evidence={}; self.approval_version=0; last_sub=sub
            self.sub=sub; self.index=index; self.move=move; self.guided=move["learner_response_policy"]=="guided"
            self.last_move=index==len(study.contract()["subsections"][sub]["moves_by_pedagogy"][self.meta["pedagogy"]])-1
            self.instance=study.c1_instance(sub,self.meta["pedagogy"]); self.move_actions=[]; d0=len(self.dialogue); self.state="TEACHING"
            self.mark("learner_begin_or_next",subsection=sub,index=index,previous_move=self.completed[-1] if self.completed else None)
            scenario,replies=(ALT_GUIDED if self.alt else GUIDED).get(move["id"],(None,[]))
            status,stage=await self.action("initial","QUESTION" if self.guided else None,expected="QUESTION" if self.guided else None,scenario=scenario)
            for n,(text,expected) in enumerate(replies):
                if status!="awaiting_learner": break
                status,stage=await self.action("guided_reply",stage,n,text,expected,scenario)
            if status=="awaiting_learner": status="error"; self.mark("scripted_replies_exhausted")
            move_approved=status=="approved"; planned_doubts=DOUBTS.get(move["id"],[])
            for text in planned_doubts:
                if status!="approved": break
                status,_=await self.action("doubt",learner=text,scenario="post_approval_doubt")
            if status=="approved": self.completed.append(move["id"])
            row={**self.meta,"move":move["id"],"status":status,"move_approved":move_approved,"scenario":scenario,
                "planned_doubts":len(planned_doubts),"approved_doubts":sum(a["kind"]=="doubt" and a["status"]=="approved" for a in self.move_actions),
                "stage_deviations":sum(a["stage_match"] is False for a in self.move_actions),"calls":sum(a["calls"] for a in self.move_actions),
                "elapsed_ms":sum(a["elapsed_ms"] for a in self.move_actions),"rewrite_calls":sum(a["rewrite_calls"] for a in self.move_actions),
                "repair_calls":sum(a["repair_calls"] for a in self.move_actions),"reported_cost_usd":sum(a["reported_cost_usd"] for a in self.move_actions),
                "dialogue":self.dialogue[d0:],"finished_at":now()}
            append(self.out,"move_results.jsonl",row); summarize(self.out)
            if status!="approved":
                self.mark("path_blocked",reason="Cannot proceed without current move/doubt approval")
                break
        append(self.out,"paths.jsonl",{**self.meta,"status":"completed" if len(self.completed)==len(self.cells) else "blocked",
            "planned_moves":len(self.cells),"completed_moves":len(self.completed),"completed_move_ids":self.completed,
            "unreached_move_ids":[m["id"] for _,_,m in self.cells if m["id"] not in self.completed],"dialogue":self.dialogue,"finished_at":now()})


def preflight(plans):
    items=c1.overlay(); guided={k for k,v in items.items() if v["learner_response_policy"]=="guided"}
    if set(GUIDED)!=guided or not set(DOUBTS)<=set(items): raise ValueError("Scenario IDs do not match installed C1 overlay")
    if len(items)!=52: raise ValueError("Expected 52 C1 moves")
    for path,p,cells,alt in plans:
        for sub,i,m in cells:
            inst=study.c1_instance(sub,p); g=m["id"] in guided
            stage="QUESTION" if g else None
            c1.tutor_prompt(None,None,[],None,inst,m,i,p2_stage=stage)
            dialogue=[{"id":"dry-tutor","role":"TUTOR","content":"dry run placeholder","instructional_trace":{"pilot_move_id":m["id"]}}]
            for phase in ("prompt","complete"): c1.visual_descriptor(m,inst,phase)
            if g:
                if len((ALT_GUIDED if alt else GUIDED)[m["id"]][1])!=3: raise ValueError("Need three bounded scripted replies")
                dialogue.append({"id":"dry-reply","role":"LEARNER","content":"dry run placeholder"})
                for h,st in enumerate(("QUESTION","HINT_1","HINT_2")):
                    c1.tutor_prompt(None,None,dialogue,None,inst,m,i,p2_stage=st,p2_hint_count=h,has_learner_reply=True)
                c1.tutor_prompt(None,None,dialogue,{"last_action":"CONTINUE","next_allowed_instruction":"dry repair"},inst,m,i,p2_stage="FINAL")
            c1.judge_prompt(None,None,dialogue,inst,m,i,False,{})
            d={"learner_message_id":"dry-doubt","text":"dry doubt","move_id":m["id"]}
            c1.tutor_prompt(None,None,dialogue,None,inst,m,i,response_mode="DOUBT",pending_doubt=d)
            c1.judge_prompt(None,None,dialogue,inst,m,i,False,{},review_mode="DOUBT_REVIEW",pending_doubt=d)


async def main_async(args):
    document=json.loads(args.input.read_text(encoding="utf-8-sig")); configs=source_configs(document)
    plans=make_plans(not args.no_alternate_branch)
    plans=[p for p in plans if p[1] in args.pedagogies]
    preflight(plans)
    n=sum(len(p[2]) for p in plans); d=sum(len(DOUBTS.get(m["id"],[])) for p in plans for _,_,m in p[2]); g=sum(m["id"] in GUIDED for p in plans for _,_,m in p[2])
    print(f"{len(plans)} paths | {n} move trials | {g} guided | {d} scheduled doubts | {2*n+g+2*d} nominal calls before hints, repairs, rewrites",flush=True)
    print(f"Tutor={args.tutor_effort}; Conversation Judge={args.judge_effort}; output={args.output_dir.resolve()}",flush=True)
    if args.dry_run:
        print("Dry run passed. No API calls."); return
    key=os.environ.get("OPENROUTER_API_KEY") or dotenv_values("dev.env").get("EKAGRA_DEV_OPENROUTER_API_KEY")
    if not key: raise ValueError("Set OPENROUTER_API_KEY or EKAGRA_DEV_OPENROUTER_API_KEY in dev.env")
    out=args.output_dir; out.mkdir(parents=True,exist_ok=True)
    # Resume at whole-path boundaries; no splice of unfinished conversations.
    manifest={"version":VERSION,"source_sha256":hashfile(args.input),"script_sha256":hashfile(__file__),"contract_sha256":study.contract_hash(),
        "execution_overlay_sha256":context.execution_overlay_hash(),"prompt_builder_sha256":hashfile(c1.__file__),"context_sha256":hashfile(context.__file__),
        "study_module_sha256":hashfile(study.__file__),"pilot_overlay_sha256":hashfile(Path(study.__file__).with_name("controlled_c1_isolated_pilot_overlay_v1.json")),
        "tutor_effort":args.tutor_effort,"judge_effort":args.judge_effort,"timeout":args.timeout,
        "paths":[{"path_id":p,"pedagogy":ped,"moves":[m["id"] for _,_,m in cells],"alternate":alt} for p,ped,cells,alt in plans],
        "configs":{p:{role:{"id":c["id"],"model":c["model"],"parameters":c["parameters"]} for role,c in conf.items()} for p,conf in configs.items()},
        "planned_guided":GUIDED,"alternate_guided":ALT_GUIDED,"planned_doubts":DOUBTS,"assessment":"not exercised"}
    mp=out/"manifest.json"
    if mp.exists():
        if json.loads(mp.read_text(encoding="utf-8"))!=json.loads(json.dumps(manifest)): raise ValueError("Output directory belongs to another audit; choose a fresh directory")
    else:
        if any(out.iterdir()): raise ValueError("Use an empty output directory")
        mp.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    done={r["path_id"] for r in load_rows(out,"paths.jsonl")}
    run_id=str(uuid.uuid4())
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(args.timeout,connect=15)) as client:
            for path,ped,cells,alt in plans:
                if path in done: continue
                await PathRun(client,key,out,path,ped,cells,alt,configs[ped],args,run_id).run()
    finally:
        summarize(out)
    print(f"Audit finished. Inspect path_summary.csv for blocked paths. Output: {out.resolve()}",flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--output-dir",type=Path,required=True)
    p.add_argument("--pedagogies",nargs="+",choices=("P1","P2","P3"),default=["P1","P2","P3"])
    p.add_argument("--tutor-effort",choices=("low","default"),default="low")
    p.add_argument("--judge-effort",choices=("low","default"),default="low")
    p.add_argument("--no-alternate-branch",action="store_true")
    p.add_argument("--timeout",type=float,default=120)
    p.add_argument("--dry-run",action="store_true")
    args=p.parse_args()
    if args.timeout<=0: p.error("timeout must be positive")
    asyncio.run(main_async(args))


if __name__=="__main__": main()
