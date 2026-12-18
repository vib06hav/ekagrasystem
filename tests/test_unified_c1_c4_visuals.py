"""# CHANGED: all C2-C4 visuals derive from fixed backend cases, never LLM markup."""
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from solo_harness.runtime.controlled_executor import contract, instance, visual_descriptor


def test_all_unified_passive_visuals_render_at_both_reveal_stages():
    template = Environment(loader=FileSystemLoader('src/solo_harness/templates'),
        undefined=StrictUndefined).get_template('partials/session/controlled_c11_visual.html')
    counts = {}
    for section in ('C1', 'C2', 'C3', 'C4'):
        for subsection, block in contract(section)['subsections'].items():
            for pedagogy, moves in block['moves_by_pedagogy'].items():
                for move in moves:
                    for phase in ('prompt', 'complete'):
                        if section == 'C3' and phase == 'prompt' and pedagogy != 'P2':
                            continue
                        descriptor = visual_descriptor(move, instance(subsection, pedagogy), phase)
                        if descriptor is None:
                            continue
                        counts[section, phase] = counts.get((section, phase), 0) + 1
                        html = template.render(item={'visual': descriptor})
                        assert '<figure' in html and f'data-visual-stage="{phase}"' in html
                        assert 'exact_delivery' not in html and '<script' not in html
    assert [counts[s, 'complete'] for s in ('C1', 'C2', 'C3', 'C4')] == [22, 60, 27, 42]
    assert [counts[s, 'prompt'] for s in ('C1', 'C2', 'C3', 'C4')] == [8, 20, 9, 13]


def test_group_a_and_added_checks():
    for pedagogy in ('P1', 'P2', 'P3'):
        move = contract('C4')['subsections']['C4.1']['moves_by_pedagogy'][pedagogy][1]
        source = instance('C4.1', pedagogy)
        facts = visual_descriptor(move, source, 'complete')['learner_visible_visual_context']
        assert 'D1, D2, D3, P' in facts and 'Group B' not in facts and 'Q' not in facts
        if pedagogy == 'P2':
            assert 'P (parity) ?' in visual_descriptor(move, source, 'prompt')['learner_visible_visual_context']
            assert 'P (parity) 0' in facts
        if pedagogy == 'P3':
            assert 'PASS' in facts and 'FAIL' in facts
    move = contract('C4')['subsections']['C4.3']['moves_by_pedagogy']['P3'][2]
    facts = visual_descriptor(move, instance('C4.3', 'P3'), 'complete')['learner_visible_visual_context']
    assert 'FAIL | Detected' in facts and 'PASS | Undetected' in facts


def test_c2_correction_reveal():
    move = contract('C2')['subsections']['C2.3']['moves_by_pedagogy']['P2'][3]
    for stage in ('prompt', 'complete'):
        facts = visual_descriptor(move, instance('C2.3', 'P2'), stage)['learner_visible_visual_context']
        assert ('After reversing the received value' in facts) == (stage == 'complete')


def test_c3_receiver_inference_are_visible():
    template = Environment(loader=FileSystemLoader('src/solo_harness/templates'),
        undefined=StrictUndefined).get_template('partials/session/controlled_c11_visual.html')
    for subsection, pedagogy, move_index, marker, expected in (
        ('C3.2', 'P3', 4, 'data-receiver-inference-summary', 'Passing all checks does not prove'),
        ('C3.2', 'P2', 4, 'data-receiver-inference-summary', 'Passing all checks does not prove'),
    ):
        move = contract(subsection[:2])['subsections'][subsection]['moves_by_pedagogy'][pedagogy][move_index]
        source = instance(subsection, pedagogy)
        rendered = template.render(item={'visual': visual_descriptor(move,source,'complete')})
        assert marker in rendered
        assert expected in rendered
        prompt = template.render(item={'visual': visual_descriptor(move,source,'prompt')})
        assert marker in prompt
        assert expected not in prompt
