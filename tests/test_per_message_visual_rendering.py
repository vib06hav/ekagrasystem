"""Per-message visual rendering on the consolidated runtime.

Every Tutor message renders exactly the visual persisted in its own trace (`pilot_visual`); there is no projection
layer that moves or merges visuals between messages. Guided moves persist at most one prompt-stage and one
complete-stage visual, and building the participant view never mutates stored traces.

Drives the real runtime and the real `ParticipantApplication.view` on the in-memory SQLite harness. No provider,
database server or service is involved.
"""
import asyncio
import contextlib
import copy
import json
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from solo_harness.runtime import controlled_executor as executor
from test_guided_readiness_invariants import _Client, _ai, _out, _start, _world

SECTIONS = ["C1", "C2", "C3", "C4"]


def _application(db, runtime, client):
    from solo_harness.web import ParticipantApplication
    from test_unified_c1_c4_sqlite_runtime import _settings
    app = object.__new__(ParticipantApplication)
    app.settings = _settings()
    app.execution = _ai(runtime, client)
    app.factory = lambda: contextlib.nullcontext(db)
    return app


def _tutor_messages(db):
    from solo_harness.db.models import Message
    return db.scalars(select(Message).where(Message.role == "TUTOR").order_by(Message.sequence_no)).all()


def _timeline_visuals(view):
    return {item["sequence_no"]: item["visual"] for item in view["timeline"]
            if item.get("kind") == "message" and item["role"] == "TUTOR"}


def _run_guided_move(db, runtime, session, steps):
    ai = _ai(runtime, _Client([out for _, out in steps]))
    for learner, _ in steps:
        asyncio.run(ai.execute(db, ai.reserve_tutor(db, session.id, learner_text=learner)))
    return ai


def _first_guided_with_visual(section):
    """(db, version, runtime, session) on the first guided move of the section that carries a visual."""
    from solo_harness.db.models import SubsectionProgress
    db, version, runtime = _world()
    session, move = _start(db, version, runtime, section, "P2", guided=True)
    progress = db.scalar(select(SubsectionProgress).where(SubsectionProgress.session_id == session.id,
                                                           SubsectionProgress.subsection_id == f"{section}.1"))
    moves = executor.moves(progress)
    index = next((i for i, m in enumerate(moves) if m["learner_response_policy"] == "guided" and m.get("visual")), None)
    if index is None:
        return db, version, runtime, session, None
    key = executor.state_key(progress)
    record = dict(progress.instructional_state[key])
    record["move_index"] = index
    progress.instructional_state = {**progress.instructional_state, key: record}
    db.commit()
    return db, version, runtime, session, moves[index]


@pytest.mark.parametrize("section", SECTIONS)
def test_each_tutor_message_renders_its_own_persisted_visual(section):
    from test_unified_c1_c4_sqlite_runtime import _close_db
    db, version, runtime, session, move = _first_guided_with_visual(section)
    try:
        if move is None:
            pytest.skip(f"{section}.1 has no guided move with a visual")
        steps = [(None, _out(False)), ("not sure", _out(False)), ("a try", _out(True))]
        _run_guided_move(db, runtime, session, steps)
        messages = _tutor_messages(db)
        assert len(messages) == 3
        view = _application(db, runtime, None).view(session.id)
        rendered = _timeline_visuals(view)
        assert set(rendered) == {m.sequence_no for m in messages}
        for message in messages:
            assert rendered[message.sequence_no] == (message.instructional_trace or {}).get("pilot_visual")
    finally:
        _close_db(db)


@pytest.mark.parametrize("section", SECTIONS)
def test_a_guided_move_persists_at_most_one_prompt_and_one_complete_visual(section):
    from test_unified_c1_c4_sqlite_runtime import _close_db
    db, version, runtime, session, move = _first_guided_with_visual(section)
    try:
        if move is None:
            pytest.skip(f"{section}.1 has no guided move with a visual")
        _run_guided_move(db, runtime, session, [(None, _out(False)), ("not sure", _out(False)), ("a try", _out(True))])
        stages = [(m.instructional_trace or {}).get("pilot_visual", {}).get("stage") for m in _tutor_messages(db)]
        shown = [s for s in stages if s]
        assert shown.count("prompt") <= 1 and shown.count("complete") <= 1
        assert shown.count("prompt") == 1 and shown.count("complete") == 1     # the move declares a visual
        assert stages[0] == "prompt"                                           # the question carries the prompt stage
        assert stages[1] is None                                               # a hint adds no visual
        assert stages[2] == "complete"                                         # the FINAL delivery completes it
    finally:
        _close_db(db)


@pytest.mark.parametrize("section", SECTIONS)
def test_building_the_view_does_not_mutate_stored_traces(section):
    from test_unified_c1_c4_sqlite_runtime import _close_db
    db, version, runtime, session, move = _first_guided_with_visual(section)
    try:
        if move is None:
            pytest.skip(f"{section}.1 has no guided move with a visual")
        _run_guided_move(db, runtime, session, [(None, _out(False)), ("not sure", _out(False)), ("a try", _out(True))])
        before = [copy.deepcopy(m.instructional_trace) for m in _tutor_messages(db)]
        app = _application(db, runtime, None)
        for _ in range(2):
            app.view(session.id)
        assert [m.instructional_trace for m in _tutor_messages(db)] == before
        assert not db.dirty
    finally:
        _close_db(db)


def test_non_guided_move_renders_a_single_complete_visual_on_its_only_message():
    from solo_harness.db.models import SubsectionProgress
    from test_unified_c1_c4_sqlite_runtime import _close_db
    db, version, runtime = _world()
    try:
        session, _ = _start(db, version, runtime, "C1", "P1", guided=False)
        progress = db.scalar(select(SubsectionProgress).where(SubsectionProgress.session_id == session.id,
                                                               SubsectionProgress.subsection_id == "C1.1"))
        moves = executor.moves(progress)
        index = next(i for i, m in enumerate(moves) if m["learner_response_policy"] != "guided" and m.get("visual"))
        key = executor.state_key(progress)
        progress.instructional_state = {**progress.instructional_state, key: {**progress.instructional_state[key], "move_index": index}}
        db.commit()
        ai = _ai(runtime, _Client([_out(False)]))
        asyncio.run(ai.execute(db, ai.reserve_tutor(db, session.id)))
        [message] = _tutor_messages(db)
        assert message.instructional_trace["pilot_visual"]["stage"] == "complete"
        assert _timeline_visuals(_application(db, runtime, None).view(session.id)) == {
            message.sequence_no: message.instructional_trace["pilot_visual"]}
    finally:
        _close_db(db)
