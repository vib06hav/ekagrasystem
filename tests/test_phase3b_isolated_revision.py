"""Focused checks for the isolated Phase 3B review corrections."""
import json

from solo_harness.runtime import controlled_c1_isolated_pilot as c1
from solo_harness.runtime import controlled_c2_isolated_pilot as c2
from solo_harness.runtime import controlled_c3_pilot_prompts as c3
from solo_harness.runtime import controlled_c4_isolated_pilot as c4
from solo_harness.runtime.controlled_c4_prompt_context import canonical_move, selected_facts
from solo_harness.runtime.controlled_executor import contract


def test_corrected_completion_requirements_reach_isolated_builders():
    assert 'depends on the payload' in c1.overlay()['C1.3-P3-M01']['judge_requirements']['completion_evidence']
    assert 'displayed full grid' in c2.overlay()['C2.2-P3-M04']['judge_requirements']['completion_evidence']
    assert 'exactly one transmitted flip' in c2.overlay()['C2.3-P3-M05']['judge_requirements']['completion_evidence']
    for mid in ('C3.2-P2-M03', 'C3.2-P3-M03'):
        section, pedagogy, number = mid.split('-')
        move = contract('C3')['subsections'][section]['moves_by_pedagogy'][pedagogy][int(number[1:]) - 1]
        prompt = c3.judge_prompt(None, {}, [], None, move, int(number[1:]) - 1, False, {})
        assert 'exactly one transmitted flip' in prompt
    evidence = c4.overlay()['C4.3-P2-M01']['judge_requirements']['completion_evidence']
    assert 'initially valid' in evidence and 'unchanged' in evidence


def test_c3_hint_substitution_and_doubt_scope_are_preserved():
    needle = ("Otherwise give the targeted authored hint and return ready_for_judge=false. "
              "At a HINT stage, use the learner's actual statement to address its specific gap. "
              "Use the authored hint as a guide, not as a reason to ignore the learner's actual answer.")
    assert c3.TUTOR_RULES.count(needle) == 1
    assert needle not in c3.P2_ADAPTIVE_TUTOR_RULES
    assert c3.P2_ADAPTIVE_TUTOR_RULES.count('Formulate the hint from the learner') == 1
    assert 'wrong or unsure' not in c3.JUDGE_P2_RULES
    assert 'For DOUBT_REVIEW' in c3.JUDGE_P2_RULES
    assert 'explicitly requests the solution' in c3.TUTOR_RULES


def test_c4_known_history_is_distinct_from_receiver_evaluation_without_question_leak():
    move = {k: v for k, v in canonical_move('C4.2-P2-M04').items() if k != 'exact_delivery'}
    first = selected_facts(move, first_guided_turn=True)
    assert 'rule' not in first
    rule = selected_facts(move)['rule']
    assert 'known error history' in rule and 'receiver evaluates' in rule
    assert 'not total flips or number of received ones' not in rule
    assert 'receiver directly observes the flip history' in c4.JUDGE_RULES
    question = c4.tutor_prompt(None, {}, [], None, None, move, 3)
    payload = json.loads(question.split('[ISOLATED_C4_TUTOR_CONTEXT]\n')[1].split('\n[OUTPUT_SCHEMA]')[0])
    assert payload['verified_facts'] == first
    assert payload['active_move']['guided_question'] == c4.overlay()[move['id']]['guided_question']
