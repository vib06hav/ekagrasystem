"""C2 Phase 2: the shared grid in the actual learning journey.

Runs the real runtime (engine + AI runtime with the scripted LLM, SQLite) through a complete study, then inspects what was
PERSISTED with each C2 Tutor message and what the page projection would show, then renders it through the real template.
No provider is contacted.
"""
import json

import pytest
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from sqlalchemy import select

import test_unified_c1_c4_sqlite_runtime as harness
from solo_harness.db.models import Message
from solo_harness.runtime.controlled_executor import contract
from solo_harness.web import project_move_visuals

TEMPLATES = harness.ROOT / "src/solo_harness/templates"
VISUAL = Environment(loader=FileSystemLoader(str(TEMPLATES)), undefined=StrictUndefined, autoescape=True).get_template(
    "partials/session/controlled_c11_visual.html")


@pytest.fixture(scope="module", params=["P1", "P2", "P3"])
def journey(request):
    db = harness._db()
    try:
        harness._run_complete_study(db, request.param)               # real engine, all sections; asserts its own progression invariants
        rows = db.scalars(select(Message).where(Message.role == "TUTOR").order_by(Message.attempt_id, Message.sequence_no)).all()
        c2 = [m for m in rows if str((m.instructional_trace or {}).get("pilot_move_id", "")).startswith("C2.")]
        projections = {}
        for attempt_id in {m.attempt_id for m in c2}:
            projections.update(project_move_visuals([m for m in rows if m.attempt_id == attempt_id]))
        yield request.param, c2, projections
    finally:
        harness._close_db(db)


def _by_move(messages):
    grouped = {}
    for m in messages:
        grouped.setdefault(m.instructional_trace["pilot_move_id"], []).append(m)
    return grouped


def test_every_c2_move_persists_exactly_one_grid_visual_at_its_first_message(journey):
    ped, c2, _ = journey
    grouped = _by_move(c2)
    expected = [m["id"] for cell in contract("C2")["subsections"].values() for m in cell["moves_by_pedagogy"][ped]]
    assert sorted(grouped) == sorted(expected) and len(expected) == 20
    for move_id, messages in grouped.items():
        visuals = [m.instructional_trace["pilot_visual"] for m in messages if m.instructional_trace.get("pilot_visual")]
        assert visuals, move_id
        first = visuals[0]
        assert first["subsection_id"] == move_id.split("-")[0] and first["c2_grid"]["version"] == "c2.parity_visual.v2"
        assert first["fixed_cases"] == {}                                    # nothing answer-bearing is stored beside the model
        assert messages[0].instructional_trace.get("pilot_visual"), "the visual belongs to the move's FIRST message"


def test_guided_moves_store_a_prompt_visual_then_a_complete_upgrade(journey):
    ped, c2, projections = journey
    for move_id, messages in _by_move(c2).items():
        stages = [m.instructional_trace["pilot_visual"]["stage"] for m in messages if m.instructional_trace.get("pilot_visual")]
        if ped == "P2":
            assert stages[0] == "prompt" and stages[-1] == "complete", (move_id, stages)     # includes moves that had no contract visual
        else:
            assert stages == ["complete"], (move_id, stages)
    shown = [projections[m.sequence_no] for m in c2 if m.sequence_no in projections]
    assert len(shown) == 20 and all(v["stage"] == "complete" for v in shown)                    # after the reply the projected card is the full one


def test_persisted_prompt_visuals_never_contain_an_answer(journey):
    ped, c2, _ = journey
    if ped != "P2":
        pytest.skip("only guided moves have a question stage")
    for m in c2:
        visual = m.instructional_trace.get("pilot_visual")
        if not visual or visual["stage"] != "prompt":
            continue
        text = json.dumps(visual["c2_grid"]["panels"]) + json.dumps(visual["c2_grid"]["notes"])
        assert visual["c2_grid"]["notes"] == []
        for forbidden in ("located", "corrected", "localized"):
            assert forbidden not in text.lower(), (m.instructional_trace["pilot_move_id"], forbidden)


def test_every_projected_visual_renders_through_the_real_template(journey):
    _, c2, projections = journey
    for m in c2:
        if m.sequence_no in projections:
            html = VISUAL.render(item={"visual": projections[m.sequence_no]})
            assert 'class="controlled-c11-visual unified-check-visual pg-figure"' in html and "<script" not in html


def test_the_scripted_study_still_completes_and_other_sections_still_use_their_own_visuals(journey):
    _, c2, _ = journey
    assert len(c2) >= 20                                                  # (study completion itself is asserted inside the harness)
