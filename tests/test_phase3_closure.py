from solo_harness.runtime import controlled_c2_isolated_pilot as c2
from solo_harness.runtime import controlled_c3_pilot_prompts as c3
from solo_harness.runtime.controlled_executor import contract


def test_receiver_rule_and_adaptive_substitution():
    assert 'receiver counts the 1s in each received row or column' in c3.TUTOR_RULES
    assert 'Reject claims that a check measures actual flips' in c3.JUDGE_P2_RULES
    assert 'correct shorthand scoped to a known history' in c3.JUDGE_P2_RULES
    assert c3.P2_ADAPTIVE_TUTOR_RULES.count("Formulate the hint from the learner's response") == 1
    assert 'combining verified cases into a new history during a repair' in c3.P2_ADAPTIVE_TUTOR_RULES


def test_synthesis_and_cumulative_repair_requirements():
    move = contract('C3')['subsections']['C3.2']['moves_by_pedagogy']['P2'][4]
    requirements = c3._judge_requirements(move, c3._overlay_move(move))
    assert 'separately the undetected rectangle' in requirements['completion_evidence']
    assert 'reversing it restores the original' in requirements['completion_evidence']
    assert 'Do not repeat examples already sufficiently explained' in requirements['completion_evidence']
    assert 'cumulative learner-visible delivery' in c2.JUDGE_RULES
    evidence = c2.overlay()['C2.3-P3-M05']['judge_requirements']['completion_evidence']
    assert 'exactly one transmitted flip' in evidence and 'reversing it restores the original' in evidence
