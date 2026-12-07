"""# CHANGED: static C1 bank, private scoring and placeholder lifecycle contracts."""
from copy import deepcopy
from pathlib import Path

import pytest

from jinja2 import Environment, FileSystemLoader
from types import SimpleNamespace

from solo_harness.runtime.assessment_grading import evaluate_f1_response
from solo_harness.runtime.fixed_assessment import (  # CHANGED
    FixedAssessmentError, construct_fixed_c1_assessment, validate_c1_bank,
)
from solo_harness.runtime.v051_assessment import v051_judge_messages  # CHANGED
from solo_harness.runtime.v051_judge import V05SubjectiveJudgment
from solo_harness.studies.scientific_v051 import load_scientific_v051  # CHANGED
from solo_harness.studies.v051_native_compiler import compile_v051  # CHANGED

ROOT = Path(__file__).resolve().parents[1] / 'studies/networks_error_detection_parity_f1/v0.5'  # CHANGED


def _study():  # CHANGED
    return compile_v051(load_scientific_v051(ROOT))


def test_three_fixed_sets_have_correct_parity_and_private_keys():  # CHANGED
    compiled = _study()
    bank = compiled.authored['v051']['fixed_assessment_banks']['C1']
    validate_c1_bank(bank)
    assert [bank['sets'][x]['private']['subjectives_resolved'][0]['case']['receiver_check_result'] for x in 'ABC'] == ['FAIL', 'FAIL', 'FAIL']
    for blueprint in compiled.assessment_families['C1']['forms']:
        frozen = construct_fixed_c1_assessment(compiled, blueprint)
        assert [item['id'] for item in frozen['public']['mcqs']] == [f'MCQ{i}' for i in range(1, 9)]
        assert [item['id'] for item in frozen['public']['subjectives']] == ['SUB1', 'SUB2']
        assert frozen['metadata']['generation_method'] == 'verified_authored_fixed_no_writer_reviewer'
        assert 'correct_option_id' not in repr(frozen['public'])
        assert 'calibration_only' not in repr(frozen['private'])
        for mcq, answer in zip(frozen['public']['mcqs'], frozen['private']['mcqs']):
            original = bank['sets'][blueprint['fixed_bank_set_id']]['private']['mcqs'][int(mcq['id'][-1])-1]
            actual = next(o['text'] for o in mcq['options'] if o['id'] == answer['correct_option_id'])
            assert actual == original['correct_answer']
            assert [o['id'] for o in mcq['options']] == ['A','B','C','D']


def test_randomized_display_order_never_changes_scoring_truth():  # CHANGED
    compiled = _study()
    form = compiled.assessment_families['C1']['forms'][0]
    orders = set()
    for _ in range(25):
        package = construct_fixed_c1_assessment(compiled, form)
        orders.add(tuple(o['text'] for o in package['public']['mcqs'][0]['options']))
        correct = package['private']['mcqs'][0]['correct_option_id']
        assert next(o['text'] for o in package['public']['mcqs'][0]['options'] if o['id']==correct) == compiled.authored['v051']['fixed_assessment_banks']['C1']['sets']['A']['private']['mcqs'][0]['correct_answer']
    assert len(orders) > 1


def test_assessment_judge_gets_item_specific_rubric_without_mcq_keys():  # CHANGED
    compiled = _study()
    pkg = construct_fixed_c1_assessment(compiled, compiled.assessment_families['C1']['forms'][1])
    for idx, expected_mode in enumerate(('fixed_c1_receiver_only', 'fixed_c1_sender_construction')):
        resolved = pkg['private']['subjectives_resolved'][idx]
        message = v051_judge_messages(compiled, resolved, pkg['public']['subjectives'][idx], 'My written parity explanation.')[0].content
        assert 'FIXED_C1_ITEM_SCORING_PRIORITY' in message
        assert expected_mode in message
        assert 'correct_option_id' not in message
        assert 'global_pedagogy' not in message
        assert 'calibration_only' not in message


def test_v3_grading_gate_and_template_rendering():
    compiled = _study()
    pkg = construct_fixed_c1_assessment(compiled, compiled.assessment_families['C1']['forms'][0])
    correct_answers = {m['id']: m['correct_option_id'] for m in pkg['private']['mcqs']}
    def _wrong(mcq_id: str) -> str:
        c = correct_answers[mcq_id]
        return next(x for x in ('A', 'B', 'C', 'D') if x != c)
    # 5/8 MCQs + 2/4 written points passes
    five_correct = {**correct_answers, 'MCQ1': _wrong('MCQ1'), 'MCQ2': _wrong('MCQ2'), 'MCQ3': _wrong('MCQ3')}
    passing = evaluate_f1_response(
        pkg['public'], pkg['private'], five_correct,
        {'SUB1': 'Receiver fails check.', 'SUB2': 'Sender appends 1.'},
        {
            'SUB1': V05SubjectiveJudgment(subjective_points=1, reason='partial receiver'),
            'SUB2': V05SubjectiveJudgment(subjective_points=1, reason='partial sender'),
        },
    )
    assert passing.mcq_points == 5 and passing.subjective_points == 2 and passing.passed is True
    # 4/8 MCQs fails
    four_correct = {**five_correct, 'MCQ4': _wrong('MCQ4')}
    failing = evaluate_f1_response(
        pkg['public'], pkg['private'], four_correct,
        {'SUB1': 'Receiver fails check.', 'SUB2': 'Sender appends 1.'},
        {
            'SUB1': V05SubjectiveJudgment(subjective_points=2, reason='full receiver'),
            'SUB2': V05SubjectiveJudgment(subjective_points=2, reason='full sender'),
        },
    )
    assert failing.mcq_points == 4 and failing.subjective_points == 4 and failing.passed is False

    env = Environment(loader=FileSystemLoader('src/solo_harness/templates'))
    view = dict(
        phase='ASSESSMENT_ACTIVE', status='ACTIVE', is_current=True,
        sections=[dict(enabled=True, state='current', number=1)],
        section_number=1, timeline=[], started_at=None, ended_at=None,
        pending=False, retryable=False, technical_hold=False,
        f1_public_assessment=pkg['public'], f1_assessment_submitted=False, f1_assessment_unavailable=False,
        v051_subsections=[], active_subsection=None, controlled_c11=None, delivery_exception=False,
    )
    rendered = env.get_template('partials/session_main.html').render(
        view=view, settings=SimpleNamespace(enable_f1_v04_development=False), new_key='abc'
    )
    assert 'Question 1 of 10' in rendered
    assert 'Question 9 of 10' in rendered
    assert 'Question 10 of 10' in rendered
    assert 'Written questions' in rendered
    assert 'Explain your reasoning' not in rendered
    assert 'name="sub1_response"' in rendered
    assert 'name="sub2_response"' in rendered
    assert 'name="mcq8_answer"' in rendered


def test_bank_mutation_is_rejected_and_placeholders_have_no_forms():  # CHANGED
    compiled = _study()
    bank = deepcopy(compiled.authored['v051']['fixed_assessment_banks']['C1'])
    bank['sets']['B']['private']['subjectives_resolved'][0]['case']['receiver_check_result'] = 'PASS'
    with pytest.raises(FixedAssessmentError, match='receiver answer oracle'):
        validate_c1_bank(bank)
    for section in ('C2','C3'):  # CHANGED: both newly verified banks are active.
        assert len(compiled.assessment_families[section]['forms']) == 3
    section = 'C4'  # CHANGED: final fixed bank replaces last placeholder.
    assert len(compiled.assessment_families[section]['forms']) == 3
    holder = compiled.authored['v051']['fixed_assessment_banks'][section]
    assert set(holder['sets']) == {'A', 'B', 'C'}
