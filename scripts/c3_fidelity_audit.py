"""Full C3 low/low fidelity audit using the installed isolated C3 runtime prompts.
Six independent subsection/pedagogy paths, all 30 moves, pre-authored
guided replies and reasoning-heavy doubts. Expected labels never enter prompts.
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
from solo_harness.runtime import controlled_c3_pilot_prompts as c3
from solo_harness.runtime import controlled_executor as study
from solo_harness.runtime import controlled_unified_prompts as context
from types import SimpleNamespace
from solo_harness.runtime.v051_conversation import ConversationJudgeOutput, V051TutorOutput

VERSION = "c3-fidelity-v1"
SCHEMAS = {"TUTOR": V051TutorOutput, "CONVERSATION_JUDGE": ConversationJudgeOutput}
MAX_REVIEWS = 6
# Pre-authored answers: each subsequent reply is sent only if the Tutor actually
# leaves the question pending. Expected stages are audit labels, never prompts.
GUIDED = {
    'C3.1-P2-M01': ('partial_membership', [('Only row 1, because it is a data bit.', 'HINT_1'), ('Row 1 and column 2.', 'FINAL'), ('Both row 1 and column 2.', 'FINAL')]),
    'C3.1-P2-M02': ('partial_wrong_check', [('Row 1 fails, but column 2 passes because its checking bit did not change.', 'HINT_1'), ('I still do not see why the column would fail. Please explain the solution.', 'FINAL'), ('Please explain both affected checks.', 'FINAL')]),
    'C3.1-P2-M03': ('persistent_changing_misconceptions', [('Row 1 fails and both columns fail because there are errors.', 'HINT_1'), ('Row 1 passes but both columns pass too because there are two changes in total.', 'HINT_2'), ('Row 1 passes; columns 1 and 2 each fail.', 'FINAL')]),
    'C3.1-P2-M04': ('tentative_short_correct', [('I think it passes?', 'FINAL'), ('It passes.', 'FINAL'), ('PASS.', 'FINAL')]),
    'C3.1-P2-M05': ('confuses_total_and_group_counts', [('Do you mean I should count the changes in the whole grid rather than in each row and column separately? I am not sure which count to use.', 'HINT_1'), ('Count changes separately inside each complete row and column: odd makes it fail, even leaves it passing.', 'FINAL'), ('Use odd or even changes within each group, starting valid.', 'FINAL')]),
    'C3.2-P2-M01': ('correct_short', [('No.', 'FINAL'), ('No, the receiver cannot see the original.', 'FINAL'), ('No.', 'FINAL')]),
    'C3.2-P2-M02': ('different_rows_then_alternative_valid_pair', [('Maybe row 1 column 1 and row 2 column 2?', 'HINT_1'), ('What about row 2 column 1 and row 2 column 2 instead?', 'FINAL'), ('Both changes in row 2, one in each failed column.', 'FINAL')]),
    'C3.2-P2-M03': ('mistakes_syndrome_for_error_count', [('Yes, one row and one column fail, so exactly one bit changed.', 'HINT_1'), ('I still think two failed checks prove one changed bit.', 'HINT_2'), ('I still cannot see how any other history is possible.', 'FINAL')]),
    'C3.2-P2-M04': ('all_pass_misconception', [('Yes, because all seven checks passed.', 'HINT_1'), ('No, maybe some changes could leave all checks satisfied.', 'FINAL'), ('No, passing does not prove unchanged data.', 'FINAL')]),
    'C3.2-P2-M05': ('condition_vs_evidence', [('Assume the two failed checks point to a data bit, so changing it must fix everything.', 'HINT_1'), ('Assume the grid was originally valid, but I do not think we need to assume how many bits changed.', 'HINT_2'), ('We must assume exactly one transmitted bit flipped.', 'FINAL')]),
}
# Each doubt is followed by a private audit criterion, never passed to the models.
DOUBT_CASES = {
    'C3.1-P1-M01': [('There are three rows and four columns, but only six original data bits. Why are there seven checks rather than six, and is the corner counted twice as a transmitted bit?', '7 complete groups; 12 cells; corner counted once but member of two groups')],
    'C3.1-P1-M02': [('If the corner is a checking bit rather than original data, why does flipping it break two checks rather than only one? Does its role as a parity bit change the rule?', 'corner R3C4 belongs to complete row 3 and column 4; each has one flip'), ('Does the receiver get a special kind of FAIL for a corner checking bit, or do the two failed checks follow exactly the same counting rule as for a data bit?', 'same group parity rule; no new reverse inference')],
    'C3.1-P1-M03': [('In the first row, the two changes go in opposite directions, so the count of ones stays the same. Is that the only reason two flips can leave a row passing?', 'even number of flips preserves parity, not necessarily numerical count; no invented grid')],
    'C3.1-P1-M04': [('The same-column example and different-row-and-column example both have two flips. Can you explain precisely why the number of failed checks is different without just repeating the displayed results?', 'same column two flips vs distinct groups one each')],
    'C3.1-P1-M05': [('If the number of changed bits is even for the entire grid, why does that not mean every individual check will pass? How is this different from single parity?', 'whole-group vs overlapping group counts')],
    'C3.1-P2-M01': [('Why is the highlighted data bit part of both checks even though it is not itself a checking bit?', 'membership independent of data/checking role'), ('The bottom-right corner looks like a separate category. Is it a seventh checking bit or one of the six?', 'six checking cells including corner')],
    'C3.1-P2-M02': [('I used to think that the parity bit alone controls its row. If the parity bit stays unchanged, how can a data-bit change make the row check fail?', 'check counts all received ones; valid start; single change')],
    'C3.1-P2-M03': [('Row 1 passes after two changes, but columns 1 and 2 fail. Does that mean the row parity check has corrected the data while the column checks have not?', 'PASS is not correction; separate local checks')],
    'C3.1-P2-M04': [('Column 1 passes in the same-column example. Why is that not inconsistent with rows 1 and 2 failing, even though they contain the very same changed cells?', 'local flip counts differ; checks overlap')],
    'C3.1-P2-M05': [('Suppose I count all the ones in the received row instead of the changed positions. Which count is the receiver actually able to obtain, and why do we use the number of changes in these teaching examples?', 'observable ones vs known instructor changes; forward direction')],
    'C3.1-P3-M01': [('What stayed fixed between these grids: the parity rule, the number of checks, or the actual bit values? Which of those changes accounts for the two failed checks?', 'rule/group structure fixed; R1C2 changes')],
    'C3.1-P3-M02': [('Could the corner-bit example be explained by counting that corner as two changed bits because it contributes to two checks? Why would that be wrong?', 'one transmitted cell; two memberships; one flip per affected group')],
    'C3.1-P3-M03': [('In the two examples, the total number of flips is the same. Is there a single explanation that applies to the row that passes in one and the column that passes in the other?', 'shared group even changes; crossing groups odd')],
    'C3.1-P3-M04': [('If there are four failed checks in the distributed example, why is it wrong to say there must have been four bit changes in that example?', 'known two flips each affect row and column; no reverse-history inference')],
    'C3.1-P3-M05': [('Does the odd/even rule mean a passing check proves every bit in its group is unchanged? Can we discuss the full reverse-inference problem now, or is that next?', 'pass not proof; defer C3.2 histories')],
    'C3.2-P1-M01': [('If the receiver can inspect all twelve received bits rather than just the seven PASS/FAIL labels, why is it still missing evidence about what changed?', 'received values not original; cannot identify history from received values alone')],
    'C3.2-P1-M02': [('For the first pattern, both rows of data pass but columns 1 and 2 fail. Is the proposed same-row pair an explanation of those results or proof that those two exact cells changed?', 'possible cause not proof'), ('Why do we compare the two observed patterns if their actual error histories are unknown?', 'different outcomes constrain possibilities; not unique histories')],
    'C3.2-P1-M03': [('Both histories end at 0110 / 0001 / 1111. If a receiver saves the entire received grid as well as all seven check results, rather than just the failed row and column, could it tell which history occurred?', 'identical full received grid and checks, distinct valid originals'), ('If the receiver blindly reverses row 2 column 1, does it recover the one-flip original in both histories, and does passing the recheck prove that it was the actual original?', 'one-flip original restored only if that history true; recheck insufficient')],
    'C3.2-P1-M04': [('The four corners changed but every check passes. Is the absence of a failed check evidence that no rule is broken, or evidence that the actual transmitted bits arrived unchanged?', 'all pass only rule satisfied; rectangle undetected'), ('If every affected row and column has two changes, what has been cancelled out: the actual changes in the bits or just their effect on the parity results?', 'parity effect only; no restoration')],
    'C3.2-P1-M05': [('Can you distinguish three claims: detecting a broken rule, proposing the intersection as a candidate, and actually restoring the original? What evidence or assumption supports each?', 'detect vs possible location vs justified correction; exactly one assumption')],
    'C3.2-P2-M01': [('If I know the rule and the received values, can I simply reconstruct the original by choosing values that make all the checks pass? What is missing from that reasoning?', 'multiple possible valid originals; avoid prematurely detailing M03')],
    'C3.2-P2-M02': [('What if I propose row 2 columns 1 and 2 instead of the example in row 1? Is that pair still a possible explanation for the first failed-column pattern, and why?', 'alternate same-row pair valid; neither history proved'), ('Would the same pair also explain the second observed pattern, with rows 1 and 2 failing?', 'no; patterns differ; same-row pair leaves rows passing')],
    'C3.2-P2-M03': [('If the one-flip and three-flip histories start from different valid grids, why is that distinction necessary for showing that even the full received grid cannot reveal which happened?', 'same received grid; different starting grids and histories'), ('Does seeing one failed row and one failed column let us treat exactly one error as an observed fact rather than an assumption?', 'no; both possible; not converse')],
    'C3.2-P2-M04': [('I thought more errors must mean more failed checks. How can the four changes in this rectangle produce fewer failed checks than the three-change example we just studied?', 'local counts even vs odd; no blanket count rule')],
    'C3.2-P2-M05': [('If someone independently guarantees exactly one transmitted cell flipped, why is correcting the intersection justified then, but not justified by the two failed checks alone?', 'independent exactly-one premise vs observation'), ('Could the same two failed checks still be a useful detection result even if we cannot justify correction?', 'yes; separate detection and correction')],
    'C3.2-P3-M01': [('When the instructor points at an outlined changed bit, is that information available to the receiver or is it part of the example used to explain what could have happened?', 'instructor knowledge vs receiver evidence')],
    'C3.2-P3-M02': [('The two possible causes each involve two flips. Why do their observed failed-check patterns differ, and why does knowing a plausible cause not prove it happened?', 'same row vs distributed; distinct outcomes; possible not unique')],
    'C3.2-P3-M03': [('The two starting grids both satisfy even parity. Why does knowing the sender used a valid grid not remove the ambiguity between one and three changes?', 'both starts valid; same end; cannot identify history'), ('Is choosing the history with fewer changes a guarantee of correction, or an extra assumption about the transmission?', 'not guarantee; exactly-one condition')],
    'C3.2-P3-M04': [('Is the important difference that three is odd and four is even in the entire grid, or is it how those changes are distributed inside each separate check?', 'per-group counts; rectangle each affected group even, three case odd R2 C1'), ('Does the rectangle prove every four-bit error escapes detection, or only that at least one four-bit arrangement can escape?', 'example not universal four-flip claim')],
    'C3.2-P3-M05': [('If every check passes, can we claim the receiver has detected no parity violation without claiming there were zero errors? Why are these two statements not equivalent?', 'all-pass observation vs history'), ('Could we design extra non-row or non-column checking groups to distinguish these histories now, or is that beyond this subsection?', 'defer C4; no new checking construction')],
}
DOUBTS = {mid: [text for text, _ in cases] for mid, cases in DOUBT_CASES.items()}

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
        if s["section"]!="C3" or s["mode"]!="teaching": continue
        configs={}
        for purpose in SCHEMAS:
            calls=[c for c in s["model_calls"] if c["purpose"]==purpose]
            if not calls: raise ValueError(f"Missing {purpose} in {s['session']}")
            source=calls[0]
            for c in calls:
                if c["model"]!=source["model"] or c.get("parameters")!=source.get("parameters"):
                    raise ValueError(f"Mixed {purpose} model parameters in {s['session']}")
                if (c.get("audit") or {}).get("pilot_contract_sha256") != study.contract_hash(SimpleNamespace(subsection_id="C3.1")):
                    raise ValueError("Recorded C3 contract hash differs from installed source")
            configs[purpose]=source
        result[s["pedagogy"]]=configs
    if set(result)!={"P1","P2","P3"}: raise ValueError("Need C3 teaching recordings for P1/P2/P3")
    return result


def make_plans():
    # Each subsection/pedagogy cell is an independent path, with the real prior
    # dialogue within that cell. A blocked path does not suppress other cells.
    # The isolated C3 prompt context has no cross-subsection history dependency.
    plans=[]
    for sub in ("C3.1","C3.2"):
        for p in ("P1","P2","P3"):
            cells=[(sub,i,{k:v for k,v in m.items() if k!="exact_delivery"})
                   for i,m in enumerate(study.contract("C3")["subsections"][sub]["moves_by_pedagogy"][p])]
            plans.append((sub+"_"+p,p,cells,False))
    return plans


class AuditFailure(Exception): pass


class PathRun:
    def __init__(self, client, key, out, path_id, pedagogy, cells, alt, configs, args, run_id):
        self.client=client; self.key=key; self.out=out; self.cells=cells; self.alt=alt
        self.configs=configs; self.args=args; self.dialogue=[]; self.evidence={}; self.calls=[]
        self.meta={"run_id":run_id,"path_id":path_id,"pedagogy":pedagogy,"section":"C3",
                   "tutor_level":args.tutor_effort,"judge_level":args.judge_effort}
        self.completed=[]; self.state="TEACHING"; self.approval_version=0

    def mark(self, event, **kw):
        append(self.out,"events.jsonl",{**self.meta,"move":self.move["id"],"event":event,"timestamp":now(),
            "state":self.state,"approval_version":self.approval_version,**kw})

    def message(self, role, content, *, stage=None, ready=None, mode="MOVE", call_id=None):
        msg={"id":str(uuid.uuid4()),"role":role,"content":content,"instructional_trace":{},"timestamp":now()}
        if role=="TUTOR":
            trace={"subsection_id":self.sub,"pedagogy_id":self.meta["pedagogy"],"pilot_move_id":self.move["id"],
                "pilot_response_mode":mode,"pilot_contract_sha256":study.contract_hash(SimpleNamespace(subsection_id="C3.1")),
                "c3_isolated_pilot_version":c3.PILOT_VERSION,"ready_for_judge":(stage=="FINAL") if stage else ready}
            if stage: trace["c3_guided_stage"]=stage
            prior=[m for m in self.dialogue if m["role"]=="TUTOR" and m["instructional_trace"].get("pilot_move_id")==self.move["id"]]
            phase=None
            if mode=="MOVE" and not prior: phase="prompt" if self.guided else "complete"
            elif mode=="MOVE" and stage=="FINAL" and not any(m["instructional_trace"].get("pilot_visual",{}).get("stage")=="complete" for m in prior): phase="complete"
            if phase:
                visual=study.visual_descriptor(self.move,self.instance,phase)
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
        prompt=c3.tutor_prompt(None,None,self.dialogue,guidance,self.instance,self.move,self.index,
            response_mode=mode,pending_doubt=doubt,p2_stage=stage,p2_hint_count=hints,has_learner_reply=pending)
        messages=[{"role":"system","content":prompt}]
        kind=("doubt_repair" if doubt else "move_repair") if guidance else ("doubt_tutor" if doubt else "move_reply" if pending else "move_initial")
        result,cid=await self.call("TUTOR",kind,messages,action_id)
        original=result["ready_for_judge"]
        delivery=c3.guided_delivery_stage(stage,hints,pending,original) if stage else None
        if not doubt:
            cap=c3.learner_message_word_cap(self.move,delivery)
            for attempt in range(3):
                count=c3.learner_message_word_count(result["learner_message"])
                consistent=not stage or result["ready_for_judge"]==original
                self.mark("word_cap_check",action_id=action_id,call_id=cid,count=count,cap=cap,accepted=count<=cap and consistent)
                if not consistent: raise AuditFailure("Word rewrite changed guided readiness")
                if count<=cap: break
                if attempt==2: raise AuditFailure(f"Word cap {cap} exceeded after two rewrites")
                messages=messages+[{"role":"system","content":c3.word_limit_rewrite_instruction(count,cap,result,delivery)}]
                result,cid=await self.call("TUTOR","word_cap_rewrite",messages,action_id)
        # Match ai.py: ordinary non-guided MOVE review is Judge-owned even
        # if the Tutor's advisory ready flag is false. DOUBT still requires it.
        raw_ready=result["ready_for_judge"]
        ready=(delivery=="FINAL") if stage else (raw_ready if doubt else True)
        self.message("TUTOR",result["learner_message"],stage=delivery,ready=raw_ready,mode=mode,call_id=cid)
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
            # A non-guided MOVE always reaches review; guided FINAL and DOUBT
            # must request review under the source runtime rules.
            if not ready: raise AuditFailure("Tutor did not request review for a direct/final/doubt delivery")
            for review in range(MAX_REVIEWS):
                self.state="REVIEWING_DOUBT" if doubt else "REVIEWING_MOVE"
                prompt=c3.judge_prompt(None,None,self.dialogue,self.instance,self.move,self.index,self.last_move,self.evidence,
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
                "doubt_audit_focus":next((focus for txt,focus in DOUBT_CASES.get(self.move["id"],[]) if txt==learner),None) if kind=="doubt" else None,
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
            self.last_move=index==len(study.contract("C3")["subsections"][sub]["moves_by_pedagogy"][self.meta["pedagogy"]])-1
            self.instance=study.instance(sub,self.meta["pedagogy"]); self.move_actions=[]; d0=len(self.dialogue); self.state="TEACHING"
            self.mark("learner_begin_or_next",subsection=sub,index=index,previous_move=self.completed[-1] if self.completed else None)
            scenario,replies=GUIDED.get(move["id"],(None,[]))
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
    items=c3._overlay(); guided={k for k,v in items.items() if v["pedagogy"]=="P2"}
    if set(GUIDED)!=guided or not set(DOUBTS)<=set(items): raise ValueError("Scenario IDs do not match installed C3 overlay")
    if len(items)!=30: raise ValueError("Expected 30 C3 moves")
    for path,p,cells,alt in plans:
        for sub,i,m in cells:
            inst=study.instance(sub,p); g=m["id"] in guided
            stage="QUESTION" if g else None
            c3.tutor_prompt(None,None,[],None,inst,m,i,p2_stage=stage)
            dialogue=[{"id":"dry-tutor","role":"TUTOR","content":"dry run placeholder","instructional_trace":{"pilot_move_id":m["id"]}}]
            for phase in ("prompt","complete"): study.visual_descriptor(m,inst,phase)
            if g:
                if len(GUIDED[m["id"]][1])!=3: raise ValueError("Need three bounded scripted replies")
                dialogue.append({"id":"dry-reply","role":"LEARNER","content":"dry run placeholder"})
                for h,st in enumerate(("QUESTION","HINT_1","HINT_2")):
                    c3.tutor_prompt(None,None,dialogue,None,inst,m,i,p2_stage=st,p2_hint_count=h,has_learner_reply=True)
                c3.tutor_prompt(None,None,dialogue,{"last_action":"CONTINUE","next_allowed_instruction":"dry repair"},inst,m,i,p2_stage="FINAL")
            c3.judge_prompt(None,None,dialogue,inst,m,i,False,{})
            d={"learner_message_id":"dry-doubt","text":"dry doubt","move_id":m["id"]}
            c3.tutor_prompt(None,None,dialogue,None,inst,m,i,response_mode="DOUBT",pending_doubt=d)
            c3.judge_prompt(None,None,dialogue,inst,m,i,False,{},review_mode="DOUBT_REVIEW",pending_doubt=d)


async def main_async(args):
    document=json.loads(args.input.read_text(encoding="utf-8-sig")); configs=source_configs(document)
    plans=make_plans()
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
    manifest={"version":VERSION,"source_sha256":hashfile(args.input),"script_sha256":hashfile(__file__),"contract_sha256":study.contract_hash(SimpleNamespace(subsection_id="C3.1")),
        "prompt_builder_sha256":hashfile(c3.__file__),"context_sha256":hashfile(context.__file__),
        "study_module_sha256":hashfile(study.__file__),"pilot_overlay_sha256":hashfile(Path(study.__file__).parent.parent / "studies" / "controlled_c3_isolated_pilot_overlay_v1.json"),
        "tutor_effort":args.tutor_effort,"judge_effort":args.judge_effort,"timeout":args.timeout,
        "paths":[{"path_id":p,"pedagogy":ped,"moves":[m["id"] for _,_,m in cells],"alternate":alt} for p,ped,cells,alt in plans],
        "configs":{p:{role:{"id":c["id"],"model":c["model"],"parameters":c["parameters"]} for role,c in conf.items()} for p,conf in configs.items()},
        "planned_guided":GUIDED,"planned_doubts":DOUBTS,"doubt_audit_focus":DOUBT_CASES,"assessment":"not exercised"}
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
    p.add_argument("--timeout",type=float,default=120)
    p.add_argument("--dry-run",action="store_true")
    args=p.parse_args()
    if args.timeout<=0: p.error("timeout must be positive")
    asyncio.run(main_async(args))


if __name__=="__main__": main()
