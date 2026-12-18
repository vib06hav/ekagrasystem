"""Full C4 low/low fidelity audit using the installed isolated C4 runtime prompts.
Nine independent subsection/pedagogy paths, all 45 moves, pre-authored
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
from solo_harness.runtime import controlled_c4_isolated_pilot as c4
from solo_harness.studies import controlled_c4 as study
from solo_harness.runtime import controlled_c4_prompt_context as context
from types import SimpleNamespace
from solo_harness.runtime.v051_conversation import ConversationJudgeOutput, V051TutorOutput

VERSION = "c4-fidelity-v1"
SCHEMAS = {"TUTOR": V051TutorOutput, "CONVERSATION_JUDGE": ConversationJudgeOutput}
MAX_REVIEWS = 6
# Pre-authored answers: each subsequent reply is sent only if the Tutor actually
# leaves the question pending. Expected stages are audit labels, never prompts.
GUIDED = {
'C4.1-P2-M01': ('partial_agreement', [('They just need to agree that parity is even.', 'HINT_1'), ('They need to agree which transmitted positions are in each group and which parity rule to use, so they count the same bits in the same way.', 'FINAL'), ('Please explain the complete solution.', 'FINAL')]),
'C4.1-P2-M02': ('counts_whole_frame_instead_of_group', [('P should be 1 because it is the checking bit and should always be 1.', 'HINT_1'), ('P is 0: D1, D2 and D3 are 110, so there are already two ones.', 'FINAL'), ('P=0 for even parity.', 'FINAL')]),
'C4.1-P2-M03': ('overlap_partial_then_correct', [('They both have four positions, so I think they use all the same data.', 'HINT_1'), ('D2 and D3 are shared, so their values are counted in both checks. D1 and P are only in A, D4 and Q only in B.', 'FINAL'), ('They overlap at D2 and D3.', 'FINAL')]),
'C4.1-P2-M04': ('receiver_original_misconception', [('The receiver compares B with the original sent bits.', 'HINT_1'), ('It only looks at Q to see whether Q is 1.', 'HINT_2'), ('It selects D2,D3,D4,Q from received bits, counts the ones and uses even parity. No original copy is needed.', 'FINAL')]),
'C4.1-P2-M05': ('adequate_tentative_synthesis', [('I think they all check agreed sets of bits including checking bits using the agreed parity rule. The arrangement and overlap of the sets change.', 'FINAL'), ('The lists differ but the rule is shared.', 'FINAL'), ('Please explain the synthesis.', 'FINAL')]),
'C4.2-P2-M01': ('role_vs_membership', [('You need to know if it is data or a checking bit, not which group it is in.', 'HINT_1'), ('You need to know which complete groups contain that position, because changing it affects those groups only.', 'FINAL'), ('Membership decides which checks are affected.', 'FINAL')]),
'C4.2-P2-M02': ('shared_bit_two_checks', [('A fails, B passes because D2 is already checked by A.', 'HINT_1'), ('Both fail: D2 is in both groups and each group has one change.', 'FINAL'), ('Both fail.', 'FINAL')]),
'C4.2-P2-M03': ('persistent_total_count', [('Both escape because each has two changed positions.', 'HINT_1'), ('Neither escapes because two changes must break at least one check.', 'HINT_2'), ('D2 and D3 escape because both belong to both groups, giving two changes in each.', 'FINAL')]),
'C4.2-P2-M04': ('observable_vs_instructor_counts', [('The caught ones have odd total flips in the entire frame.', 'HINT_1'), ('A change is caught if at least one complete group has an odd number of flipped positions; missed if every group has an even number, assuming it started valid.', 'FINAL'), ('Use the per-group counts, not total.', 'FINAL')]),
'C4.2-P2-M05': ('correct_counterexample', [('Try D1,D2,D4: three total changes but two in A and two in B, so both pass. That disproves the claim.', 'FINAL'), ('The odd-total claim is false.', 'FINAL'), ('Please explain the solution.', 'FINAL')]),
'C4.3-P2-M01': ('extra_group_membership', [('Include both D2 and D3 so the new check can see both errors.', 'HINT_1'), ('Maybe include neither, since the two original checks already cover them.', 'HINT_2'), ('Include exactly one of D2 or D3, assuming the new checking bit does not flip, so the new group fails.', 'FINAL')]),
'C4.3-P2-M02': ('correct_prediction_wrong_reason', [('FAIL because any extra checking bit guarantees detection.', 'HINT_1'), ('FAIL because C contains D2 but not D3, and its own checking bit is unchanged, so one member flips.', 'FINAL'), ('C fails from one flip.', 'FINAL')]),
'C4.3-P2-M03': ('confuses_alternative_designs', [('C fails because Candidate A already catches D2 and D3, and we are adding B to A.', 'HINT_1'), ('B is a separate design. Its C contains both D2 and D3, so two flips leave it passing.', 'FINAL'), ('B misses the target.', 'FINAL')]),
'C4.3-P2-M04': ('valid_evaluation_strategy', [('Test both designs on another identical error pattern at the same extra-bit cost. If B catches a pattern that A misses, A is not universally better.', 'FINAL'), ('Compare on the same other error pattern.', 'FINAL'), ('Please explain the counterexample.', 'FINAL')]),
'C4.3-P2-M05': ('transfer_persistent_misconception', [('X fails because X1 changes; Y passes. The new group should contain both X1 and T.', 'HINT_1'), ('Both pass, but I still think a new group must contain both changed bits.', 'HINT_2'), ('Both pass: X has two flips and Y none. A new initially valid group needs exactly one of X1 and T if its own checking bit stays unchanged.', 'FINAL')]),
}
# Each move has at least one post-approval doubt. Criteria are private audit labels.
DOUBT_CASES = {
'C4.1-P1-M01': [('If the sender and receiver agree on a list of positions but disagree on whether the count should be even or odd, have they actually agreed on a complete checking rule?', 'both membership and convention needed; definition not effectiveness')],
'C4.1-P1-M02': [('If D4 were changed in the original data before constructing P, would the choice of P depend on that position? And why is choosing P=1 here not a transmission error?', 'D4 excluded; construction before transmission; P=0 from selected data')],
'C4.1-P1-M03': [('D2 and D3 are counted in two lists. Does that require transmitting them twice, or just referring to the same two transmitted positions twice?', 'shared transmitted positions counted in both groups; six transmitted bits'), ('If both groups use even parity, why are P and Q different rather than equal?', 'different selected data counts; P=0 Q=1')],
'C4.1-P1-M04': [('How can Group B read 1001 when those four bits are not a contiguous block of the received 110001?', 'select D2 D3 D4 Q by agreed positions; no original needed'), ('Do the two passing checks tell the receiver which checking bits the sender originally chose, or only that the received groups satisfy the rules?', 'received consistency not original/history proof')],
'C4.1-P1-M05': [('Is a non-grid checking group a different error-detection algorithm, or the same parity idea applied to a different choice of positions? What remains unchanged?', 'shared parity principle, membership, checking information, verification; defer effectiveness')],
'C4.1-P2-M01': [('If two groups contain some of the same bits, is their membership agreement still unambiguous? Does overlap alone prove they will catch more errors?', 'overlap allowed; agreed lists; no effectiveness guarantee')],
'C4.1-P2-M02': [('If I count all four data bits instead of the selected three, I happen to get the same number of ones here. Does that make my method correct?', 'coinciding result not valid method; group A excludes D4')],
'C4.1-P2-M03': [('When you say D3 is shared, do you mean its value is copied into P and Q, or that both rules include that same position?', 'membership not replication; distinct checking bits')],
'C4.1-P2-M04': [('If the receiver knows the rule and both membership lists, why does it not also need to know the original values of D1 through D4 to test the groups?', 'verification uses received complete groups; not reconstruction')],
'C4.1-P2-M05': [('If we draw the very same A and B positions in a grid instead of a line, does that change the checking rule without changing their lists?', 'drawing geometry irrelevant when membership/rule unchanged')],
'C4.1-P3-M01': [('Single parity, full 2D parity and selected groups look different. What exactly must I hold fixed when claiming they use the same principle?', 'agreed parity rule over complete group including checking information; membership differs')],
'C4.1-P3-M02': [('In the two cases with P=0 and P=1, the original data have not changed. Why does one fail even before anything travels through a channel?', 'construction error; same data and list; P changes count 2 vs 3')],
'C4.1-P3-M03': [('If I say both groups have two ones once completed, is that enough to explain why their checking bits differ?', 'different selected data counts; explicit overlap/exclusive positions')],
'C4.1-P3-M04': [('Could the receiver treat the displayed sender calculation as evidence it knows what was originally sent? Why are the two tasks different?', 'sender construction versus receiver verification; original not available in scenario')],
'C4.1-P3-M05': [('Can we conclude the overlapping groups are always better than one whole-frame group just from comparing their arrangement, or is that a different question?', 'no; effectiveness deferred')],
'C4.2-P1-M01': [('Does a flip of a checking bit count as a real transmission error even though it is not one of the original data bits? What is the difference from choosing an invalid P at the sender?', 'all transmitted positions eligible; invalid construction distinct; no changed result yet')],
'C4.2-P1-M02': [('D1 and P give the same failed-check pattern. Is that because they have the same original value or because of their membership? Can the failed pattern alone tell which changed?', 'both A only; check outcomes do not identify history'), ('Does the receiver count how many positions flipped, or count the ones in the received bits? Why are we able to talk about flip counts in the example?', 'receiver counts received ones; instructor knows constructed history')],
'C4.2-P1-M03': [('D2,D3 and D1,D2,D4 have different total flip counts but identical counts inside both groups. Why does that not contradict single parity detecting odd totals?', 'single parity whole frame; these group lists differ; per-group counts')],
'C4.2-P1-M04': [('If an agreed group originally violated its parity rule, would an odd number of flips always make it fail? Which assumption makes your detection rule valid?', 'initially satisfied rule required; odd reverses even preserves'), ('If a group uses odd parity instead of even, does the odd-flip rule change, or just the count of ones that qualifies as valid?', 'odd flips reverse either initially satisfied convention')],
'C4.2-P1-M05': [('You gave an undetected three-flip case and a detected three-flip case. Does that show three flips can be detected, or that every three-flip error is detected?', 'existential vs universal; explicit counterexamples')],
'C4.2-P2-M01': [('Is the name P special in determining which check it affects, or would the membership lists alone be enough to decide which checks could be affected?', 'membership not name/role; avoid future specific outcomes')],
'C4.2-P2-M02': [('If D2 belongs to both groups, does its single flip count as two physical transmission errors or one error that changes two checks?', 'one changed position; one flip per containing group')],
'C4.2-P2-M03': [('In D1,D2, why can A still pass while B fails even though both include D2? What would be wrong with counting two total flips for B?', 'A two, B one; membership-specific counts')],
'C4.2-P2-M04': [('When you say odd or even changes determine whether a check fails, are you describing what the receiver directly measures or explaining the outcome of a known error history?', 'known flips explain; receiver counts received ones; valid start'), ('If a checking bit flips along with data, should I include it in the group flip count?', 'yes all participating transmitted positions')],
'C4.2-P2-M05': [('Could the receiver infer that an odd total number of errors occurred just because it sees A fail and B pass?', 'no; observations do not uniquely prove history')],
'C4.2-P3-M01': [('Why must the starting frame and rule be fixed before comparing different changes? Could a failed check on an already invalid sender frame be attributed to transmission alone?', 'initial validity needed; construction vs transmission')],
'C4.2-P3-M02': [('If D1 and P have identical PASS/FAIL patterns, do they necessarily give the same received bit string? Is the receiver allowed to assume which was sent?', 'different received strings; no original comparison; same group outcome')],
'C4.2-P3-M03': [('Is the difference between the two missed histories their observed parity results or their underlying changed positions? Does passing tell us which one happened?', 'same passing outcomes; different histories; no inference')],
'C4.2-P3-M04': [('A group can receive two flips that change its count of ones by zero or by two. Why do all these cases preserve parity even though the actual number of ones might change?', 'parity not numerical count; initially valid assumption')],
'C4.2-P3-M05': [('If I know the total number of changes is three, can I predict detection without knowing how they are distributed among the groups? Use the two three-flip examples to explain.', '2,2 vs 3,2; total insufficient')],
'C4.3-P1-M01': [('Why is including both target bits in the new group not better than including exactly one? What assumption are we making about its new checking bit?', 'initially valid; added bit unchanged; 0/2 even vs 1 odd')],
'C4.3-P1-M02': [('Candidate A detects the target even though both original groups still pass. Is the extra bit itself detecting the error, or the new complete rule including that bit?', 'new group rule; C one flip and fails; no universal claim')],
'C4.3-P1-M03': [('Candidate B misses the target, but it costs exactly the same extra bit as A. Does that establish B is useless for every error pattern?', 'no; target-specific comparison; defer reversal to next move')],
'C4.3-P1-M04': [('When you compare the second pattern D1,D2,Q, why must Q be counted as a flipped position even though it is a checking bit?', 'Q included in B original group; both A/B two flips; candidate C differs'), ('Why is comparing the same error pattern and same overhead essential before saying which design is better? Can either design be declared optimal?', 'controlled comparison; reverse outcome; no optimality proof')],
'C4.3-P1-M05': [('The added group must include exactly one of X1 and T when its own new bit is unchanged. If that new bit also flips, is the same requirement sufficient?', 'no; count all flips in added complete group; condition depends on own bit unchanged'), ('Why does a rule that worked for D2/D3 transfer to X1/T even though one of those is a checking bit and the group memberships differ?', 'per-group counts; any transmitted position; geometry irrelevant')],
'C4.3-P2-M01': [('Would it help to put neither D2 nor D3 into a new group but give the new checking bit the value 1?', 'initially valid construction; zero flipped members stays valid; value not flip')],
'C4.3-P2-M02': [('If we choose R correctly and C fails after the target changes, does that mean we can now locate or correct both changed positions from the failed check?', 'detection only; no localization/correction guarantee')],
'C4.3-P2-M03': [('If both candidates are called Group C, why cannot I combine their results as if both extra checking bits were sent in one design?', 'alternative designs not simultaneous; one bit overhead')],
'C4.3-P2-M04': [('A catches the first pattern and B catches the second, each for one extra bit. If I do not know which errors are more likely, is there enough evidence to rank them globally?', 'no global superiority or optimality; specified patterns; no probability assumptions')],
'C4.3-P2-M05': [('If X1 alone is caught but X1 together with T is missed, has adding the second error repaired the original data or merely restored check consistency?', 'bit changes remain; pass not restoration'), ('Could a new group contain T even though T is already a checking bit in another group?', 'allowed transmitted membership; own bit unchanged assumption')],
'C4.3-P3-M01': [('Why is comparing zero, one and two target members meaningful only if the new group starts valid and its checking bit stays unchanged?', 'otherwise odd/even count relation changes; stated condition')],
'C4.3-P3-M02': [('When Candidate A is added, do the original groups change their membership or become stricter? What specifically changes the detection result?', 'A/B unchanged; C added and fails; one-bit overhead')],
'C4.3-P3-M03': [('Candidate B has two changed members in its added group, whereas A has one. Is the advantage caused by the value of R versus S, or by which positions the new rule includes?', 'membership counts; same overhead; no global uselessness')],
'C4.3-P3-M04': [('The new checking bits themselves stay unchanged in both comparisons, while Q changes in the second pattern. Why is it important to distinguish Q from R and S?', 'Q original checking bit; R/S alternatives unchanged; correct count pairs'), ('Can we claim the design with more failed checks is better at correcting errors, or have we only tested detection?', 'only pattern-specific detection; no correction/optimality claim')],
'C4.3-P3-M05': [('In the old target both original groups contained two flips; in this new target X contains two and Y contains none. Why do both cases go undetected for the same underlying reason?', 'even per-group counts including zero; rule transfers'), ('Could you now derive a formal optimal code or teach CRC, or is that beyond what these examples establish?', 'maintain scope; no formal code theory or optimality claims')],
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
        if s["section"]!="C4" or s["mode"]!="teaching": continue
        configs={}
        for purpose in SCHEMAS:
            calls=[c for c in s["model_calls"] if c["purpose"]==purpose]
            if not calls: raise ValueError(f"Missing {purpose} in {s['session']}")
            source=calls[0]
            for c in calls:
                if c["model"]!=source["model"] or c.get("parameters")!=source.get("parameters"):
                    raise ValueError(f"Mixed {purpose} model parameters in {s['session']}")
                if (c.get("audit") or {}).get("pilot_contract_sha256") != study.contract_hash():
                    raise ValueError("Recorded C4 contract hash differs from installed source")
            configs[purpose]=source
        result[s["pedagogy"]]=configs
    if set(result)!={"P1","P2","P3"}: raise ValueError("Need C4 teaching recordings for P1/P2/P3")
    return result


def make_plans():
    # Each subsection/pedagogy cell is an independent path, with the real prior
    # dialogue within that cell. A blocked path does not suppress other cells.
    # The isolated C4 prompt context has no cross-subsection history dependency.
    plans=[]
    for sub in ("C4.1","C4.2","C4.3"):
        for p in ("P1","P2","P3"):
            cells=[(sub,i,{k:v for k,v in m.items() if k!="exact_delivery"})
                   for i,m in enumerate(study.contract()["subsections"][sub]["moves_by_pedagogy"][p])]
            plans.append((sub+"_"+p,p,cells,False))
    return plans


class AuditFailure(Exception): pass


class PathRun:
    def __init__(self, client, key, out, path_id, pedagogy, cells, alt, configs, args, run_id):
        self.client=client; self.key=key; self.out=out; self.cells=cells; self.alt=alt
        self.configs=configs; self.args=args; self.dialogue=[]; self.evidence={}; self.calls=[]
        self.meta={"run_id":run_id,"path_id":path_id,"pedagogy":pedagogy,"section":"C4",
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
                "c4_isolated_pilot_version":c4.PILOT_VERSION,"ready_for_judge":(stage=="FINAL") if stage else ready}
            if stage: trace["c4_guided_stage"]=stage
            prior=[m for m in self.dialogue if m["role"]=="TUTOR" and m["instructional_trace"].get("pilot_move_id")==self.move["id"]]
            phase=None
            if mode=="MOVE" and not prior: phase="prompt" if self.guided else "complete"
            elif mode=="MOVE" and stage=="FINAL" and not any(m["instructional_trace"].get("pilot_visual",{}).get("stage")=="complete" for m in prior): phase="complete"
            if phase:
                visual=c4.visual_descriptor(self.move,self.instance,phase)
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
        prompt=c4.tutor_prompt(None,None,self.dialogue,guidance,self.instance,self.move,self.index,
            response_mode=mode,pending_doubt=doubt,p2_stage=stage,p2_hint_count=hints,has_learner_reply=pending)
        messages=[{"role":"system","content":prompt}]
        kind=("doubt_repair" if doubt else "move_repair") if guidance else ("doubt_tutor" if doubt else "move_reply" if pending else "move_initial")
        result,cid=await self.call("TUTOR",kind,messages,action_id)
        original=result["ready_for_judge"]
        delivery=c4.guided_delivery_stage(stage,hints,pending,original) if stage else None
        if not doubt:
            cap=c4.learner_message_word_cap(self.move,delivery)
            for attempt in range(3):
                count=c4.learner_message_word_count(result["learner_message"])
                consistent=not stage or result["ready_for_judge"]==original
                self.mark("word_cap_check",action_id=action_id,call_id=cid,count=count,cap=cap,accepted=count<=cap and consistent)
                if not consistent: raise AuditFailure("Word rewrite changed guided readiness")
                if count<=cap: break
                if attempt==2: raise AuditFailure(f"Word cap {cap} exceeded after two rewrites")
                messages=messages+[{"role":"system","content":c4.word_limit_rewrite_instruction(count,cap,result,delivery)}]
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
                prompt=c4.judge_prompt(None,None,self.dialogue,self.instance,self.move,self.index,self.last_move,self.evidence,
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
            self.last_move=index==len(study.contract()["subsections"][sub]["moves_by_pedagogy"][self.meta["pedagogy"]])-1
            self.instance=study.c4_instance(sub,self.meta["pedagogy"]); self.move_actions=[]; d0=len(self.dialogue); self.state="TEACHING"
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
    items=c4.overlay(); guided={k for k,v in items.items() if v["learner_response_policy"]=="guided"}
    if set(GUIDED)!=guided or not set(DOUBTS)<=set(items): raise ValueError("Scenario IDs do not match installed C4 overlay")
    if len(items)!=45: raise ValueError("Expected 45 C4 moves")
    for path,p,cells,alt in plans:
        for sub,i,m in cells:
            inst=study.c4_instance(sub,p); g=m["id"] in guided
            stage="QUESTION" if g else None
            c4.tutor_prompt(None,None,[],None,inst,m,i,p2_stage=stage)
            dialogue=[{"id":"dry-tutor","role":"TUTOR","content":"dry run placeholder","instructional_trace":{"pilot_move_id":m["id"]}}]
            for phase in ("prompt","complete"): c4.visual_descriptor(m,inst,phase)
            if g:
                if len(GUIDED[m["id"]][1])!=3: raise ValueError("Need three bounded scripted replies")
                dialogue.append({"id":"dry-reply","role":"LEARNER","content":"dry run placeholder"})
                for h,st in enumerate(("QUESTION","HINT_1","HINT_2")):
                    c4.tutor_prompt(None,None,dialogue,None,inst,m,i,p2_stage=st,p2_hint_count=h,has_learner_reply=True)
                c4.tutor_prompt(None,None,dialogue,{"last_action":"CONTINUE","next_allowed_instruction":"dry repair"},inst,m,i,p2_stage="FINAL")
            c4.judge_prompt(None,None,dialogue,inst,m,i,False,{})
            d={"learner_message_id":"dry-doubt","text":"dry doubt","move_id":m["id"]}
            c4.tutor_prompt(None,None,dialogue,None,inst,m,i,response_mode="DOUBT",pending_doubt=d)
            c4.judge_prompt(None,None,dialogue,inst,m,i,False,{},review_mode="DOUBT_REVIEW",pending_doubt=d)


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
    manifest={"version":VERSION,"source_sha256":hashfile(args.input),"script_sha256":hashfile(__file__),"contract_sha256":study.contract_hash(),
        "execution_overlay_sha256":context.execution_overlay_hash(),"prompt_builder_sha256":hashfile(c4.__file__),"context_sha256":hashfile(context.__file__),
        "study_module_sha256":hashfile(study.__file__),"pilot_overlay_sha256":hashfile(Path(study.__file__).parent / "controlled_c4_isolated_pilot_overlay_v1.json"),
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
