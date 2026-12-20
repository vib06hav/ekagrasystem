"""Regression fingerprints from the pre-consolidation isolated implementations."""
from pathlib import Path
import hashlib
import json
import pytest
from solo_harness.runtime import controlled_executor as engine
from solo_harness.runtime import controlled_c1_isolated_pilot as c1
from solo_harness.runtime import controlled_c2_isolated_pilot as c2
from solo_harness.runtime import controlled_c3_pilot_prompts as c3
from solo_harness.runtime import controlled_c4_isolated_pilot as c4


def deliveries():
    for section, module in zip(engine.SECTIONS, (c1, c2, c3, c4)):
        source = engine.contract(section)
        for sub, cell in source["subsections"].items():
            for ped, moves in cell["moves_by_pedagogy"].items():
                instance = engine.instance(sub, ped)
                for index, move in enumerate(moves):
                    if section != "C1":
                        move = {k: v for k, v in move.items() if k != "exact_delivery"}
                    yield module, instance, move, index, index == len(moves) - 1


def fingerprint(module, instance, move, index, last):
    guided = move["learner_response_policy"] == "guided"
    prompts = [module.tutor_prompt(None, {}, [], None, instance, move, index,
                                   p2_stage="QUESTION" if guided else None),
               module.judge_prompt(None, {}, [], instance, move, index, last, {})]
    doubt = {"learner_message_id": "1", "text": "Why?", "move_id": move["id"]}
    prompts.extend([module.tutor_prompt(None, {}, [], None, instance, move, index,
                                      response_mode="DOUBT", pending_doubt=doubt),
                    module.judge_prompt(None, {}, [], instance, move, index, last, {},
                                        review_mode="DOUBT_REVIEW", pending_doubt=doubt)])
    if guided:
        for stage, count in (("QUESTION", 0), ("HINT_1", 1), ("HINT_2", 2)):
            prompts.append(module.tutor_prompt(None, {}, [], None, instance, move, index,
                                               p2_stage=stage, p2_hint_count=count,
                                               has_learner_reply=True))
    assert all("exact_delivery" not in prompt for prompt in prompts)
    visual = getattr(module, "visual_descriptor", engine.visual_descriptor)
    visuals = [visual(move, instance, stage) for stage in ("prompt", "complete")]
    return hashlib.sha256(json.dumps([prompts, visuals], sort_keys=True).encode()).hexdigest()


EXPECTED = json.loads(Path(__file__).with_name("fixtures").joinpath("isolated_delivery_sha256.json").read_text())


@pytest.mark.parametrize("args", list(deliveries()), ids=lambda args: args[2]["id"])
def test_isolated_prompts_and_visuals_preserved(args):
    move_id = args[2]["id"]
    assert engine.implementation(move_id[:2]) is args[0]
    assert fingerprint(*args) == EXPECTED[move_id]


def test_complete_coverage():
    actual = [args[2]["id"] for args in deliveries()]
    assert len(set(mid.split("-")[0] for mid in actual)) == 13
    assert len(actual) == len(EXPECTED) == 187
    assert set(actual) == set(EXPECTED)
