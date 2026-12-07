"""Database and research-export consistency checks, run against a disposable session after a browser journey.

Every check reads the database that the application wrote (no rows are modified). They are written so that a violation names the
broken invariant. `stack` is the e2e_stack fixture (query(), db_url)."""
from __future__ import annotations

import json


def one(stack, sql, params=()):
    return stack.query(sql, params)[0][0]


def check_session(stack, session_id: str, *, allow_failed_calls: bool = True) -> dict:
    q = lambda sql, p=(session_id,): stack.query(sql, p)          # noqa: E731
    out = {}
    # 1/2. messages: no duplicate sequence numbers; no learner message stored twice in a row with the same text
    assert q("select count(*) from (select 1 from messages m join attempts a on a.id=m.attempt_id where a.session_id=%s "
             "group by m.attempt_id, m.sequence_no having count(*)>1) d")[0][0] == 0, "duplicate (attempt, sequence_no)"
    rows = q("select m.attempt_id, m.sequence_no, m.role, m.content_text from messages m join attempts a on a.id=m.attempt_id "
             "where a.session_id=%s order by m.attempt_id, m.sequence_no")
    out["messages"] = len(rows)
    for (a1, s1, r1, t1), (a2, s2, r2, t2) in zip(rows, rows[1:]):
        assert not (a1 == a2 and r1 == "LEARNER" and r2 == "LEARNER" and t1 == t2), f"learner message duplicated at {s2}: {t2!r}"
    # 3. calls: every Judge decision belongs to a SUCCEEDED Judge call and vice versa
    judge_ok = one(stack, "select count(*) from llm_calls c join attempts a on a.id=c.attempt_id where a.session_id=%s "
                          "and c.purpose='CONVERSATION_JUDGE' and c.status='SUCCEEDED'", (session_id,))
    decisions = one(stack, "select count(*) from conversation_judge_decisions where session_id=%s", (session_id,))
    assert judge_ok == decisions, f"Judge calls SUCCEEDED={judge_ok} but decisions recorded={decisions}"
    out["judge_decisions"] = decisions
    # 3b. role separation: a Judge call never appears as a message author; every decision references a Tutor message that exists
    assert one(stack, "select count(*) from messages m join attempts a on a.id=m.attempt_id join llm_calls c on c.id=m.llm_call_id "
                      "where a.session_id=%s and c.purpose<>'TUTOR'", (session_id,)) == 0, "a non-Tutor call authored a message"
    assert one(stack, "select count(*) from llm_calls c join attempts a on a.id=c.attempt_id where a.session_id=%s "
                      "and c.purpose='CONVERSATION_JUDGE' and (c.request_payload->'audit'->>'reviewed_tutor_message_id') is not null "
                      "and not exists (select 1 from messages m where m.id::text = c.request_payload->'audit'->>'reviewed_tutor_message_id')",
               (session_id,)) == 0, "a Judge call references a Tutor message that does not exist"
    # 4. failed provider responses never became visible Tutor messages
    assert one(stack, "select count(*) from messages m join attempts a on a.id=m.attempt_id join llm_calls c on c.id=m.llm_call_id "
                      "where a.session_id=%s and c.status<>'SUCCEEDED'", (session_id,)) == 0, "a message is backed by a non-SUCCEEDED call"
    # 5. retry records link to an earlier call of the same session and retry group
    assert one(stack, "select count(*) from llm_calls c join attempts a on a.id=c.attempt_id where a.session_id=%s and c.retry_number>0 "
                      "and not exists (select 1 from llm_calls o where o.id::text = c.request_payload->>'retry_of' and o.session_id=c.session_id "
                      "and o.retry_group_id=c.retry_group_id and o.retry_number < c.retry_number)", (session_id,)) == 0, "retry link broken"
    # 6. delivery exceptions are recorded once per paused subsection
    paused = one(stack, "select count(*) from subsection_progress where session_id=%s and status='DELIVERY_EXCEPTION'", (session_id,))
    events = one(stack, "select count(*) from protocol_events where session_id=%s and event_type='V051_SUBSECTION_DELIVERY_EXCEPTION'", (session_id,))
    assert paused == events, f"delivery exceptions: {paused} paused subsections vs {events} events"
    out["delivery_exceptions"] = events
    # 7/8. Paas: at most one rating per attempt, within the instrument range; one assessment response per instance
    assert one(stack, "select count(*) from (select 1 from paas_responses where session_id=%s group by attempt_id having count(*)>1) d", (session_id,)) == 0
    assert one(stack, "select count(*) from paas_responses where session_id=%s and (rating<1 or rating>9)", (session_id,)) == 0
    assert one(stack, "select count(*) from (select 1 from assessment_responses r join assessment_instances i on i.id=r.assessment_instance_id "
                      "where i.session_id=%s group by r.assessment_instance_id having count(*)>1) d", (session_id,)) == 0
    assert one(stack, "select count(*) from (select 1 from phase2_evaluations e join assessment_responses r on r.id=e.assessment_response_id "
                      "join assessment_instances i on i.id=r.assessment_instance_id where i.session_id=%s group by e.assessment_response_id "
                      "having count(*)>1) d", (session_id,)) == 0, "an assessment response has more than one evaluation"
    out["paas"] = one(stack, "select count(*) from paas_responses where session_id=%s", (session_id,))
    out["assessment_responses"] = one(stack, "select count(*) from assessment_responses r join assessment_instances i on i.id=r.assessment_instance_id where i.session_id=%s", (session_id,))
    out["evaluations"] = one(stack, "select count(*) from phase2_evaluations e join assessment_responses r on r.id=e.assessment_response_id "
                                    "join assessment_instances i on i.id=r.assessment_instance_id where i.session_id=%s", (session_id,))
    # 9. protocol event sequence numbers are unique and gap-free
    seqs = [r[0] for r in q("select sequence_no from protocol_events where session_id=%s order by sequence_no")]
    assert seqs == list(range(seqs[0], seqs[0] + len(seqs))), "protocol event sequence has gaps or duplicates"
    # 10. no demographics were persisted on the session row (the join form collects them, but this branch must not store them)
    assert one(stack, "select count(*) from information_schema.columns where table_name='sessions' "
                      "and column_name in ('age','gender','educational_qualification')") == 0
    return out


def check_export_matches_database(stack, session_id: str) -> dict:
    """The research export must agree with the rows it claims to export. Returns the keys that exist in the database but not in the export."""
    import uuid
    import solo_harness.research_export as export
    document = export.build_session_export(stack.db_url, uuid.UUID(session_id))
    data = document["data"]
    assert document["export_schema_version"] == "1.6"
    counts = {
        "messages": ("select count(*) from messages m join attempts a on a.id=m.attempt_id where a.session_id=%s", "messages"),
        "llm_calls": ("select count(*) from llm_calls where session_id=%s", "llm_calls"),
        "attempts": ("select count(*) from attempts where session_id=%s", "attempts"),
        "protocol_events": ("select count(*) from protocol_events where session_id=%s", "protocol_events"),
        "paas_responses": ("select count(*) from paas_responses where session_id=%s", "paas_responses"),
        "subsection_progress": ("select count(*) from subsection_progress where session_id=%s", "subsection_progress"),
        "conversation_judge_decisions": ("select count(*) from conversation_judge_decisions where session_id=%s", "conversation_judge_decisions"),
        "assessment_instances": ("select count(*) from assessment_instances where session_id=%s", "assessment_instances"),
        "assessment_responses": ("select count(*) from assessment_responses r join assessment_instances i on i.id=r.assessment_instance_id where i.session_id=%s", "assessment_responses"),
        "phase2_evaluations": ("select count(*) from phase2_evaluations e join assessment_responses r on r.id=e.assessment_response_id "
                               "join assessment_instances i on i.id=r.assessment_instance_id where i.session_id=%s", "phase2_evaluations"),
    }
    for name, (sql, key) in counts.items():
        assert len(data[key]) == one(stack, sql, (session_id,)), f"export {key}: {len(data[key])} rows vs database {one(stack, sql, (session_id,))}"
    json.dumps(document, default=str)
    in_db = one(stack, "select count(*) from phase2_evaluations e join assessment_responses r on r.id=e.assessment_response_id "
                       "join assessment_instances i on i.id=r.assessment_instance_id where i.session_id=%s", (session_id,))
    return {"phase2_evaluations_in_database": in_db, "phase2_evaluations_in_export": len(data.get("phase2_evaluations", [])),
            "export_keys": sorted(data)}
