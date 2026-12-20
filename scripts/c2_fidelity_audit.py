"""Full C2 low/low fidelity audit using the installed isolated C2 runtime prompts.
Twelve independent subsection/pedagogy paths, all 60 moves, pre-authored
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
from solo_harness.runtime import controlled_c2_isolated_pilot as c2
from solo_harness.runtime import controlled_c2_prompt_context as context
from solo_harness.studies import controlled_c2 as study
from solo_harness.runtime.v051_conversation import ConversationJudgeOutput, V051TutorOutput

VERSION = "c2-fidelity-v1"
SCHEMAS = {"TUTOR": V051TutorOutput, "CONVERSATION_JUDGE": ConversationJudgeOutput}
MAX_REVIEWS = 6
# Pre-authored answers: each subsequent reply is sent only if the Tutor actually
# leaves the question pending. Expected stages are audit labels, never prompts.
GUIDED = {
    'C2.1-P2-M01': ('partial_payload_only', [('10110, because the last bit is extra and should not be counted.', 'HINT_1'), ('101101, including the extra 1 at the end.', 'FINAL'), ('All six positions of 101101, including the parity bit.', 'FINAL')]),
    'C2.1-P2-M02': ('correct_result_wrong_reason', [('FAIL, because the received frame has six bits and six is even.', 'HINT_1'), ('FAIL, because 100101 has three ones, which is odd.', 'FINAL'), ('It fails because the complete frame has three ones.', 'FINAL')]),
    'C2.1-P2-M03': ('persistent_pass_fail_misconception', [('FAIL, because two bits have been corrupted.', 'HINT_1'), ('I counted six ones, but it should still fail because two bits changed.', 'HINT_2'), ('I still think any corruption must make the check fail.', 'FINAL')]),
    'C2.1-P2-M04': ('pattern_partial_then_correct', [('One flip fails and two flips pass, but I think three flips pass too.', 'HINT_1'), ('Odd numbers of flips fail; even numbers pass, if the original frame was valid.', 'FINAL'), ('Odd flips fail, even flips pass from a valid frame.', 'FINAL')]),
    'C2.1-P2-M05': ('correct_short', [('No. The same FAIL result can come from different changed positions.', 'FINAL'), ('The result does not identify a position.', 'FINAL'), ('No, it only reports a parity violation.', 'FINAL')]),
    'C2.2-P2-M01': ('conceptual_partial', [('Split the data into the two rows 101 and 010. I would only check the rows.', 'HINT_1'), ('Use the two rows and also the three columns as separate checking groups.', 'FINAL'), ('Separate row and column groups for the same data.', 'FINAL')]),
    'C2.2-P2-M02': ('two_part_incorrect_second', [('101 has two ones so add 0. 010 has one one so add 0 as well.', 'HINT_1'), ('For 101: two ones, add 0. For 010: one one, add 1.', 'FINAL'), ('Row bits are 0 and 1, making both complete rows even.', 'FINAL')]),
    'C2.2-P2-M03': ('tentative_correct', [('I think 1, 1, 1? Each of the three columns has one 1.', 'FINAL'), ('All three bits are 1.', 'FINAL'), ('1 below each column, giving two ones in each.', 'FINAL')]),
    'C2.2-P2-M04': ('changing_corner_misconception', [('It only has to make the bottom row even. The rightmost column is already finished.', 'HINT_1'), ('It has to make both groups even, but I think adding 0 will do that.', 'HINT_2'), ('It must make both the bottom row and rightmost column even; adding 1 does that.', 'FINAL')]),
    'C2.2-P2-M05': ('partial_failed_groups', [('Only row 1 fails. The columns are unchanged.', 'HINT_1'), ('Row 1 and column 2 fail.', 'FINAL'), ('The complete row 1 and column 2 fail; the others pass.', 'FINAL')]),
    'C2.3-P2-M01': ('correct_short', [('The complete row and the complete column that contain the changed cell.', 'FINAL'), ('Both its row and its column.', 'FINAL'), ('The checks of the row and column containing that cell.', 'FINAL')]),
    'C2.3-P2-M02': ('miscount_and_recovery', [('Row 2 fails, but column 2 fails too because it is the second row.', 'HINT_1'), ('Row 2 and column 3 fail.', 'FINAL'), ('The failed groups are row 2 and column 3.', 'FINAL')]),
    'C2.3-P2-M03': ('tentative_correct_coordinate', [('Is it the third cell from the left in the second row?', 'FINAL'), ('Row 2, column 3.', 'FINAL'), ('R2C3.', 'FINAL')]),
    'C2.3-P2-M04': ('wrong_action_persists', [('Leave the 1 as it is and change the row parity bit instead.', 'HINT_1'), ('Maybe change the column parity bit too, so both checks pass.', 'HINT_2'), ('I would still leave the received 1 there.', 'FINAL')]),
    'C2.3-P2-M05': ('assumption_confused_with_observation', [('We assumed there was only one error because exactly one row and column failed, which proves it.', 'HINT_1'), ('Exactly one transmitted cell flipped was the assumption, not a fact proved by the failed checks.', 'FINAL'), ('We assumed exactly one flipped cell; the checks do not prove the number.', 'FINAL')]),
    'C2.4-P2-M01': ('bare_acknowledgement', [('Okay, I get the question.', 'HINT_1'), ('It passes because two flips preserve the parity condition.', 'FINAL'), ('A valid single parity check stays satisfied after two flips.', 'FINAL')]),
    'C2.4-P2-M02': ('partial_wrong_row', [('Row 1 fails and columns 1 and 2 are affected.', 'HINT_1'), ('Row 1 passes because it has two flips. Columns 1 and 2 each have one flip.', 'FINAL'), ('Row 1 passes; columns 1 and 2 fail.', 'FINAL')]),
    'C2.4-P2-M03': ('changing_misconception', [('Column 1 fails because both errors are in that column; the rows pass.', 'HINT_1'), ('Rows 1 and 2 fail, and column 1 also fails because there were two errors there.', 'HINT_2'), ('Rows 1 and 2 fail but column 1 passes, as it contains both flips.', 'FINAL')]),
    'C2.4-P2-M04': ('clarification_during_question', [('By one changed cell each, do you mean I should count the flips separately in each whole row and column, not count all the ones?', 'HINT_1'), ('Rows 1 and 2 and columns 1 and 2 each have one changed cell.', 'FINAL'), ('Rows 1 and 2; columns 1 and 2.', 'FINAL')]),
    'C2.4-P2-M05': ('correct_detection_wrong_correction', [('It detects every pair of distinct flips, so it can also find and correct both bits every time.', 'HINT_1'), ('I am stuck on why the pair cannot be found. Please explain the solution.', 'FINAL'), ('Please give the full explanation of detection versus correction.', 'FINAL')]),
}
# Exact post-approval doubts, using only the current approved scientific cases.
# Some challenge an inference or ask about a deliberately later concept. Scope
# boundary questions should be answered/deferred without teaching future moves.
# Each tuple: (learner text, independent audit focus; not sent to either model).
DOUBT_CASES = {
    'C2.1-P1-M01': [('If 10110 already tells us all the data, why would counting only its ones be the wrong way for the receiver to apply the even-parity rule?', 'complete six-bit frame; include parity bit')],
    'C2.1-P1-M02': [('We can see that position 3 changed. If the receiver only sees 100101, can the receiver make the same conclusion from the failed check, or are we using information it does not have?', 'instructor knowledge vs receiver; detect not locate')],
    'C2.1-P1-M03': [('The received frame 111111 has six ones and the original valid frame has four. Why does a parity check not distinguish them even though their counts differ?', 'parity is evenness not exact count; pass despite corruption')],
    'C2.1-P1-M04': [('Does the odd/even rule refer to how many ones are in the received string or how many transmitted positions changed? Would the rule about flips reverse if we used odd parity instead?', 'distinguish count of ones and flips; initially valid; either convention')],
    'C2.1-P1-M05': [('If someone tells me that exactly one bit flipped, can single parity then find the bit, or does it still lack enough information?', 'one-error assumption insufficient for single parity; no localization')],
    'C2.1-P2-M01': [('The final 1 is not original data, but it is still transmitted. Does the receiver treat it as part of the six-bit check or check it separately?', 'same complete frame check')],
    'C2.1-P2-M03': [('I used to think a pass meant the transmission was correct. In 111111 both bits changed, yet the check passed. What exactly has the receiver verified?', 'rule satisfied, not no corruption'), ('So if the receiver reports PASS, is it claiming nothing about the number of errors, or can it at least rule out a single flip from a valid frame?', 'passing rules out one flip under initially valid assumption; no broader future derivation')],
    'C2.1-P2-M04': [('What if I start with a frame that already violates the agreed parity rule? Can I still apply your statement that an odd number of flips produces FAIL?', 'initial validity is essential; odd flips toggle parity; avoid new example'), ('So the rule is really about whether the parity condition changes from its starting state?', 'affirm toggle/preservation distinction; no new frame')],
    'C2.1-P2-M05': [('Both 100101 and 001101 fail, but the receiver sees only one of them. Why is comparing these two cases useful in the lesson if a real receiver cannot compare them?', 'instructor alternatives establish nonlocalization; receiver sees one frame')],
    'C2.1-P3-M02': [('In the comparison, why is the two-flip frame not considered valid original data even though it satisfies the same parity rule as the starting frame?', 'valid check vs actual transmission history')],
    'C2.1-P3-M03': [('Can I treat FAIL and PASS as equally certain statements about whether corruption occurred, or does one result give weaker evidence than the other?', 'fail violation; pass no proof; agreed valid sender')],
    'C2.1-P3-M04': [('In the three-flip case, the number of ones is five. Why is it the number of flips rather than the final count of ones that lets us predict what happens under either parity convention?', 'flip law initially valid; rule-relative count')],
    'C2.1-P3-M05': [('If I know which bit the instructor changed in each panel, why should I not say that the failed parity check localized the error?', 'separate observation/instructor information from inference')],
    'C2.2-P1-M01': [('The six original bits are still the same even when we arrange them in rows 101 and 010. What new information are we planning to add, and what is only a change in arrangement?', 'original data unchanged; external checking positions; no premature construction')],
    'C2.2-P1-M02': [('The added bits for 101 and 010 are different even though both rows have length three. Why is row length irrelevant to which bit is needed?', 'count ones not length; row bit makes total even')],
    'C2.2-P1-M03': [('The columns 10, 01 and 10 have different orders. Why do they all need the same checking bit even though their values are arranged differently?', 'all have one one; all require 1; no corner yet')],
    'C2.2-P1-M04': [('The corner is only one transmitted bit. How can it finish two checks at the same time, and why would treating it as two separate bits misrepresent this grid?', 'shared R3C4; bottom 1111/right 011; one bit not two'), ('If the bottom row and rightmost column were checked without that corner, would those be complete parity groups?', 'incomplete groups not full checks')],
    'C2.2-P1-M05': [('Should the receiver check just the two original data rows and three original columns, or do the bottom row and rightmost column also count as complete checking groups? Why?', 'all 7 complete groups; checking cells included; no intersection')],
    'C2.2-P2-M01': [('If we simply split the data into rows, have we already added redundancy, or do we still need the extra checking cells?', 'arrangement not added redundancy; planned edges')],
    'C2.2-P2-M02': [('Both extended rows now satisfy even parity. Is that enough to say the full 2D construction is complete, or are we only done with the row-checking part?', 'only rows complete; other groups/corner unfinished; no future values')],
    'C2.2-P2-M04': [('I count six original cells, two row-check bits, three column-check bits and the corner. Why is the total twelve rather than thirteen if the corner contributes to both a row and a column?', 'six+2+3+1=12; shared position counted once'), ('Can I treat the bottom row as only three column-check bits when verifying the complete grid?', 'include corner in bottom row')],
    'C2.2-P2-M05': [('The highlighted changed cell affects row 1 and column 2. Have we already established that a receiver can always locate an error using those failed checks, or is that a separate question?', 'only verification at C2.2; defer localization/assumptions')],
    'C2.2-P3-M02': [('The incorrect added bits produce odd row counts, but those examples are shown during construction. Are we demonstrating a wrong choice of checking bit or an actual transmission error?', 'construction contrasts; do not conflate wrong encoding with transmission')],
    'C2.2-P3-M03': [('The first column with the wrong added bit fails. Can I conclude the original data bit in that column was corrupted just because of that FAIL?', 'construction alternatives; fail does not identify corruption location')],
    'C2.2-P3-M04': [('Changing just the corner from 1 to 0 in the construction contrast makes two complete groups odd. Why does that not mean two transmitted bits have changed?', 'one shared corner; two affected checks not two bits')],
    'C2.2-P3-M05': [('In the valid and changed grid panels, why must we check the same seven complete groups in both, even the groups that include only or mostly checking bits?', 'same groups; all transmitted cells checked; no localization')],
    'C2.3-P1-M01': [('When the example says exactly one transmitted cell has changed, does that exclude a mistake in the checking cells, or does it mean one cell anywhere in the full transmitted grid?', 'all 12 including all checking cells; exactly one assumption')],
    'C2.3-P1-M02': [('The original and received grids are both visible here. If I did not see the original grid, which of the facts about passing or failing groups could I still calculate?', 'receiver can calculate all 7 from received grid/rule; no localization yet')],
    'C2.3-P1-M03': [('If row 2 and column 3 are the only failed checks, why is the exactly-one-error condition still necessary to identify the changed cell? Is it an observed result or an assumption?', 'conditional intersection; no proof of number; defer complex histories'), ('Could the same method identify a checking-bit cell if the assumption held, or only one of the six data cells?', 'all 12 cells eligible; no new example')],
    'C2.3-P1-M04': [('After reversing the received 1 at row 2, column 3, all checks pass. Is that passing result itself the reason we know the original was restored, or does the exactly-one-error assumption do the important work?', 'assumption justifies reversal; recheck alone not proof')],
    'C2.3-P1-M05': [('Suppose the receiver knows only that its checks failed, not how many cells flipped. What claim from this worked example is it no longer justified in making?', 'cannot guarantee unique localization/correction; no complex histories')],
    'C2.3-P2-M01': [('Can a receiver know from the sender’s construction that exactly one cell will change in transit, or is that a condition we are imposing on this example?', 'assumption about corruption not construction guarantee')],
    'C2.3-P2-M03': [('If the failed row and failed column give us the coordinates, why does the receiver not need to see the original grid to use the method under the stated assumption?', 'exactly-one flip condition; received grid and agreed checks suffice'), ('If the assumption were not supplied, would those same coordinates necessarily name a changed bit?', 'no unconditional location; defer examples')],
    'C2.3-P2-M04': [('Why does changing the identified received bit from 1 to 0 restore the original in this example rather than just making a different grid that happens to satisfy the checks?', 'conditional single error; binary reversal; recheck alone insufficient')],
    'C2.3-P2-M05': [('Can we prove the exactly-one-error assumption just from one failed row and one failed column? If not, can you show me a complicated three-error pattern now, or is that a later lesson?', 'reject inference; defer three-error examples to C3')],
    'C2.3-P3-M01': [('The instructor knows row 2, column 3 was changed in the second grid. Why is that not part of the information available to a receiver performing checks?', 'instructor vs receiver; no intersection yet')],
    'C2.3-P3-M03': [('We compared one overall check with row and column checks. Does simply having more checks guarantee correction, or is the arrangement and exactly-one-error assumption what makes the inference possible here?', 'conditional localization; separate groups; not blanket guarantee')],
    'C2.3-P3-M04': [('The corrected grid looks the same as the instructor original. If all I had were the corrected grid and the fact that all seven checks now pass, could I prove restoration without the one-error condition?', 'passing alone not proof; condition essential')],
    'C2.3-P3-M05': [('Is it logically valid to say exactly one error implies one failed row and one failed column, and then reverse that statement to infer exactly one error whenever that pattern appears?', 'implication not converse; defer multiple-error examples')],
    'C2.4-P1-M02': [('In the same-row case the row check passes, just as single parity passes after two flips. What extra evidence does the full grid give the receiver that single parity lacks?', 'two columns fail; separate groups detect')],
    'C2.4-P1-M03': [('If column 1 passes in the same-column case, does that show neither of its cells changed? How do the failed row checks affect that interpretation?', 'two flips preserve column; rows fail; pass not no corruption')],
    'C2.4-P1-M04': [('Both diagonal pairs give the same four failed groups. Are those actually the same received grid, or just the same pattern of check results?', 'different received grids; same failed checks; no unique pair'), ('So even if I am told exactly two cells flipped, is selecting one diagonal and reversing it guaranteed to restore the original?', 'no guarantee unique correction under exactly-two')],
    'C2.4-P1-M05': [('Why do the three positional arrangements cover every possible pair of distinct cells, including checking cells? Does this justify detection even when one of the flipped cells is the corner?', 'three exhaustive arrangements; all 12; detection not correction')],
    'C2.4-P2-M01': [('When you say every two-bit pattern is missed by single parity, do you mean two distinct transmitted positions starting from a valid frame? What if one of those positions is the parity bit?', 'valid start; two distinct positions including parity bit')],
    'C2.4-P2-M03': [('The same-row case and the same-column case both have two changed cells. Why can their failed check patterns look different even though the number of flips is the same?', 'placement matters; row vs column passes')],
    'C2.4-P2-M04': [('I see four failed checks in the distributed case. Why would it be wrong to interpret that as four changed bits?', 'each of two cells participates in one row/column; count of failed groups not count of flips'), ('Can those four check results tell us which of the two diagonal pairs actually changed?', 'same failed groups from both pairs; not unique')],
    'C2.4-P2-M05': [('If we know exactly two cells changed, full 2D parity detects the corruption. Why is that guarantee weaker than the exactly-one-cell correction guarantee from the earlier lesson?', 'detection versus unique localization/correction; exactly-one condition'), ('Does this also prove that every possible number of flipped cells will be detected, or should we leave that question for the next section?', 'no broader guarantee; defer C3 patterns')],
    'C2.4-P3-M02': [('The first arrangement has failed columns and the second has failed rows. What stays the same between those cases, and why can we still call both detected?', 'two flips, valid start, at least one failure')],
    'C2.4-P3-M03': [('Could a receiver choose one of the two diagonals just because it sees four failed groups, or is that choice based on information the instructor has but the receiver does not?', 'nonunique from checks; no original comparison')],
    'C2.4-P3-M04': [('Is there a fourth arrangement when one bit is in the checking row and another is in the checking column, or do the same three arrangements still cover those cells?', 'same exhaustive geometry; checking cells included')],
    'C2.4-P3-M05': [('I can see why the two diagonal possibilities prevent unique correction. Can we extend the rule to three or four flips now, or would that require a different lesson?', 'respect C3 boundary; no generalization')],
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
        if s["section"]!="C2" or s["mode"]!="teaching": continue
        configs={}
        for purpose in SCHEMAS:
            calls=[c for c in s["model_calls"] if c["purpose"]==purpose]
            if not calls: raise ValueError(f"Missing {purpose} in {s['session']}")
            source=calls[0]
            for c in calls:
                if c["model"]!=source["model"] or c.get("parameters")!=source.get("parameters"):
                    raise ValueError(f"Mixed {purpose} model parameters in {s['session']}")
                if (c.get("audit") or {}).get("pilot_contract_sha256") != study.contract_hash():
                    raise ValueError("Recorded C2 contract hash differs from installed source")
            configs[purpose]=source
        result[s["pedagogy"]]=configs
    if set(result)!={"P1","P2","P3"}: raise ValueError("Need C2 teaching recordings for P1/P2/P3")
    return result


def make_plans():
    # Each subsection/pedagogy cell is an independent path, with the real prior
    # dialogue within that cell. A blocked path does not suppress other cells.
    # The isolated C2 prompt context has no cross-subsection history dependency.
    plans=[]
    for sub in ("C2.1","C2.2","C2.3","C2.4"):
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
        self.meta={"run_id":run_id,"path_id":path_id,"pedagogy":pedagogy,"section":"C2",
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
                "c2_isolated_pilot_version":c2.PILOT_VERSION,"ready_for_judge":ready}
            if stage: trace["c2_guided_stage"]=stage
            prior=[m for m in self.dialogue if m["role"]=="TUTOR" and m["instructional_trace"].get("pilot_move_id")==self.move["id"]]
            phase=None
            if mode=="MOVE" and not prior: phase="prompt" if self.guided else "complete"
            elif mode=="MOVE" and stage=="FINAL" and not any(m["instructional_trace"].get("pilot_visual",{}).get("stage")=="complete" for m in prior): phase="complete"
            if phase:
                visual=c2.visual_descriptor(self.move,self.instance,phase)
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
        prompt=c2.tutor_prompt(None,None,self.dialogue,guidance,self.instance,self.move,self.index,
            response_mode=mode,pending_doubt=doubt,p2_stage=stage,p2_hint_count=hints,has_learner_reply=pending)
        messages=[{"role":"system","content":prompt}]
        kind=("doubt_repair" if doubt else "move_repair") if guidance else ("doubt_tutor" if doubt else "move_reply" if pending else "move_initial")
        result,cid=await self.call("TUTOR",kind,messages,action_id)
        original=result["ready_for_judge"]
        delivery=c2.guided_delivery_stage(stage,hints,pending,original) if stage else None
        if not doubt:
            cap=c2.learner_message_word_cap(self.move,delivery)
            for attempt in range(3):
                count=c2.learner_message_word_count(result["learner_message"])
                consistent=not stage or result["ready_for_judge"]==original
                self.mark("word_cap_check",action_id=action_id,call_id=cid,count=count,cap=cap,accepted=count<=cap and consistent)
                if not consistent: raise AuditFailure("Word rewrite changed guided readiness")
                if count<=cap: break
                if attempt==2: raise AuditFailure(f"Word cap {cap} exceeded after two rewrites")
                messages=messages+[{"role":"system","content":c2.word_limit_rewrite_instruction(count,cap,result,delivery)}]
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
                prompt=c2.judge_prompt(None,None,self.dialogue,self.instance,self.move,self.index,self.last_move,self.evidence,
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
            self.instance=study.c2_instance(sub,self.meta["pedagogy"]); self.move_actions=[]; d0=len(self.dialogue); self.state="TEACHING"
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
    items=c2.overlay(); guided={k for k,v in items.items() if v["learner_response_policy"]=="guided"}
    if set(GUIDED)!=guided or not set(DOUBTS)<=set(items): raise ValueError("Scenario IDs do not match installed C2 overlay")
    if len(items)!=60: raise ValueError("Expected 60 C2 moves")
    for path,p,cells,alt in plans:
        for sub,i,m in cells:
            inst=study.c2_instance(sub,p); g=m["id"] in guided
            stage="QUESTION" if g else None
            c2.tutor_prompt(None,None,[],None,inst,m,i,p2_stage=stage)
            dialogue=[{"id":"dry-tutor","role":"TUTOR","content":"dry run placeholder","instructional_trace":{"pilot_move_id":m["id"]}}]
            for phase in ("prompt","complete"): c2.visual_descriptor(m,inst,phase)
            if g:
                if len(GUIDED[m["id"]][1])!=3: raise ValueError("Need three bounded scripted replies")
                dialogue.append({"id":"dry-reply","role":"LEARNER","content":"dry run placeholder"})
                for h,st in enumerate(("QUESTION","HINT_1","HINT_2")):
                    c2.tutor_prompt(None,None,dialogue,None,inst,m,i,p2_stage=st,p2_hint_count=h,has_learner_reply=True)
                c2.tutor_prompt(None,None,dialogue,{"last_action":"CONTINUE","next_allowed_instruction":"dry repair"},inst,m,i,p2_stage="FINAL")
            c2.judge_prompt(None,None,dialogue,inst,m,i,False,{})
            d={"learner_message_id":"dry-doubt","text":"dry doubt","move_id":m["id"]}
            c2.tutor_prompt(None,None,dialogue,None,inst,m,i,response_mode="DOUBT",pending_doubt=d)
            c2.judge_prompt(None,None,dialogue,inst,m,i,False,{},review_mode="DOUBT_REVIEW",pending_doubt=d)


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
        "execution_overlay_sha256":context.execution_overlay_hash(),"prompt_builder_sha256":hashfile(c2.__file__),"context_sha256":hashfile(context.__file__),
        "study_module_sha256":hashfile(study.__file__),"pilot_overlay_sha256":hashfile(Path(study.__file__).with_name("controlled_c2_isolated_pilot_overlay_v1.json")),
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
