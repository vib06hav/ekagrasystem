"""Judge routing for count-driven C1/C2 subjective items: the frozen item score_anchor is the only scoring
authority; generic C2 anchors and legacy 3+1 priority text must not reach the Judge. Prompt construction only:
no LLM is called."""
import json
import os
from pathlib import Path

import pytest

from solo_harness.runtime import count_driven_assessment as cd
from solo_harness.runtime.assessment_snapshot import thaw
from solo_harness.runtime.v051_assessment import COUNT_DRIVEN_ITEM_MODES, v051_judge_messages
from solo_harness.studies.scientific_v051 import load_scientific_v051
from solo_harness.studies.v051_native_compiler import compile_v051

ROOT = Path(__file__).resolve().parents[1]
REAL_DIR = Path(os.environ.get("EKAGRA_CANDIDATE_BANK_DIR", ROOT / "local-artifacts" / "assessment_banks"))
pytestmark = pytest.mark.skipif(not REAL_DIR.is_dir(), reason="candidate bank directory not available")

GENERIC_C2 = [
    "At least two distinct, materially correct properties spanning both parity families",   # judge.yaml C2 min_1
    "Three or more precise distinct applicable properties",                                  # judge.yaml C2 full_2
    "A list of 1D and 2D facts is M even when",                                               # judge.yaml C2 borderline
    "Two distinct correct properties spanning 1D and full 2D may earn 1",                     # prompt generic C2 line
    "two independently correct patterns are required",                                       # legacy 3+1 C2 priority text
    "Do not require an unasked 1D discussion",                                               # legacy 3+1 C2 replacement
]
MARK = "[V051_BLIND_SUBJECTIVE_JUDGE_CONTEXT]\n"


@pytest.fixture(scope="module")
def compiled():
    return compile_v051(load_scientific_v051(ROOT / "studies/networks_error_detection_parity_f1/v0.5"))


def _messages(compiled, section, set_id, index, response="RESP learner text"):
    bank, sha = cd.load_candidate_bank(REAL_DIR, section)
    package = cd.freeze_candidate_set(bank, sha, section, set_id)
    subjectives = [q for q in package["private"]["questions"] if q["type"] == "SUBJECTIVE"]
    public = [q for q in package["public"]["questions"] if q["type"] == "SUBJECTIVE"]
    resolved = subjectives[index]["resolved"]
    content = v051_judge_messages(compiled, thaw(resolved), public[index]["prompt"], response)[0].content
    payload = json.loads(content.split(MARK, 1)[1].split("\n\n[OUTPUT_SCHEMA]", 1)[0])
    return content, payload, resolved, package, public


@pytest.mark.parametrize("set_id", ["A", "B", "C"])
@pytest.mark.parametrize("index", [0, 1])
def test_c2_items_use_only_their_own_anchors(compiled, set_id, index):
    content, payload, resolved, package, public = _messages(compiled, "C2", set_id, index)
    anchor = resolved["contract"]["score_anchor"]
    assert resolved["contract"]["assessment_mode"] == "fixed_c2_count_driven"
    c2 = next(a for a in payload["judge_contract"]["transition_anchors"] if a["transition_id"] == "C2")
    assert (c2["zero"], c2["min_1"], c2["full_2"]) == (anchor["0"], anchor["1"], anchor["2"])
    assert "borderline" not in c2
    for text in GENERIC_C2:
        assert text not in content, text
    assert "apply ONLY its item-specific score_anchor" in content and "[FIXED_ITEM_SCORING_PRIORITY]" in content
    assert payload["subjective_item"]["contract"]["score_anchor"] == anchor
    assert payload["subjective_item"]["prompt"] == public[index]["prompt"]


def test_c2_sub1_and_sub2_receive_different_item_specific_criteria(compiled):
    _, p1, r1, *_ = _messages(compiled, "C2", "A", 0)
    _, p2, r2, *_ = _messages(compiled, "C2", "A", 1)
    assert r1["contract"]["id"].endswith("SUB1") and r2["contract"]["id"].endswith("SUB2")
    assert r1["contract"]["score_anchor"] != r2["contract"]["score_anchor"]
    assert "expected_complete_grid" in p1["verified_scenario"] and "expected" in p2["verified_scenario"]
    assert "exactly one deficiency" in p1["subjective_item"]["contract"]["score_anchor"]["1"].lower()
    assert "case-level" in p2["subjective_item"]["contract"]["score_anchor"]["1"]


@pytest.mark.parametrize("set_id", ["A", "B", "C"])
def test_c1_sender_item_uses_its_own_anchors_and_not_the_receiver_only_text(compiled, set_id):
    content, payload, resolved, *_ = _messages(compiled, "C1", set_id, 1)
    assert resolved["contract"]["assessment_mode"] in COUNT_DRIVEN_ITEM_MODES
    anchor = resolved["contract"]["score_anchor"]
    c1 = next(a for a in payload["judge_contract"]["transition_anchors"] if a["transition_id"] == "C1")
    assert (c1["zero"], c1["min_1"], c1["full_2"]) == (anchor["0"], anchor["1"], anchor["2"])
    assert "sender reconstruction is NOT required" not in content      # that sentence is for the receiver-only item
    assert "Correctly explains how sender rule and receiver check are coupled" not in content


LEGACY_FIXED_TEXT = [
    "[FIXED_C1_ITEM_SCORING_PRIORITY]", "Receiver-only item scoring priority applies",
    "For fixed C2, one isolated pattern is INSUFFICIENT", "For fixed C3, one correctly explained case-linked causal direction",
    "For fixed C4, a justified generalized pattern", "sender reconstruction is NOT required for full credit",
]
GENERIC_C1 = [
    "At least one clearly usable and correct sender-parity or complete-frame receiver-check aspect",   # judge.yaml C1 min_1
    "Correctly explains how sender rule and receiver check are coupled",                               # judge.yaml C1 full_2
    "A correct isolated selection may demonstrate one relevant feature",                               # judge.yaml C1 borderline
    "One usable correct sender-parity or complete-frame receiver-check aspect may earn 1",             # prompt generic C1 line
]


@pytest.mark.parametrize("set_id", ["A", "B", "C"])
def test_c1_sub1_uses_only_its_own_anchors_in_all_sets(compiled, set_id):
    content, payload, resolved, *_ = _messages(compiled, "C1", set_id, 0)
    anchor = resolved["contract"]["score_anchor"]
    assert resolved["contract"]["assessment_mode"] == "fixed_c1_count_driven"
    c1 = next(a for a in payload["judge_contract"]["transition_anchors"] if a["transition_id"] == "C1")
    assert (c1["zero"], c1["min_1"], c1["full_2"]) == (anchor["0"], anchor["1"], anchor["2"])
    assert "borderline" not in c1
    for text in LEGACY_FIXED_TEXT + GENERIC_C1:
        assert text not in content, text
    assert "apply ONLY its item-specific score_anchor" in content and "[FIXED_ITEM_SCORING_PRIORITY]" in content
    # the exact, unchanged anchors reach the Judge twice: in the contract and in the item contract
    assert payload["subjective_item"]["contract"]["score_anchor"] == anchor
    assert "including the rightmost parity bit" in anchor["2"] and "Excluding the received parity bit" in " ".join(resolved["contract"]["material_invalidators"])


def test_negative_control_old_receiver_only_mode_carries_the_legacy_text(compiled):
    """Same contract under the OLD mode: this is what the Judge used to receive (test would fail on old routing)."""
    _, _, resolved, package, public = _messages(compiled, "C1", "A", 0)
    old = {**resolved, "contract": {**resolved["contract"], "assessment_mode": "fixed_c1_receiver_only"}}
    content = v051_judge_messages(compiled, thaw(old), public[0]["prompt"], "x")[0].content
    for text in ("[FIXED_C1_ITEM_SCORING_PRIORITY]", "For fixed C2, one isolated pattern is INSUFFICIENT", "For fixed C4, a justified generalized pattern"):
        assert text in content
    assert "apply ONLY its item-specific score_anchor" not in content


def test_new_mode_does_not_change_other_modes(compiled):
    _, _, resolved, _, public = _messages(compiled, "C1", "A", 0)
    for mode, must_have in (("fixed_c1_receiver_only", "[FIXED_C1_ITEM_SCORING_PRIORITY]"),
                            ("fixed_c2_multistructural_patterns", "Do not require an unasked 1D discussion"),
                            ("fixed_c3_relational_causal", "For fixed C3"), ("fixed_c4_extended_abstract", "For fixed C4")):
        contract = {**resolved["contract"], "assessment_mode": mode,
                    "transition_id": {"fixed_c2_multistructural_patterns": "C2", "fixed_c3_relational_causal": "C3", "fixed_c4_extended_abstract": "C4"}.get(mode, "C1")}
        content = v051_judge_messages(compiled, thaw({**resolved, "contract": contract}), public[0]["prompt"], "x")[0].content
        assert must_have in content and "apply ONLY its item-specific score_anchor" not in content, mode


@pytest.mark.parametrize("section", ["C1", "C2"])
def test_calls_stay_blinded_per_item(compiled, section):
    content0, _, r0, package, public = _messages(compiled, section, "B", 0, "RESP-ONE")
    content1, _, r1, *_ = _messages(compiled, section, "B", 1, "RESP-TWO")
    assert "RESP-ONE" in content0 and "RESP-TWO" not in content0
    assert "RESP-TWO" in content1 and "RESP-ONE" not in content1
    assert public[1]["prompt"] not in content0 and public[0]["prompt"] not in content1
    mcq = [q for q in package["public"]["questions"] if q["type"] == "MCQ"][0]
    for content in (content0, content1):
        context = content.split(MARK, 1)[1]          # the data the Judge is given (the base prompt's prose mentions 'oracle')
        for marker in ("correct_option_id", "calibration_examples", "option_feedback", '"oracle"', mcq["stem"]):
            assert marker not in context


def test_legacy_c2_mode_text_is_unchanged_for_the_old_bank():
    # the legacy 3+1 behaviour is still asserted by tests/test_c2_c3_fixed_assessment.py; this guards the mode list
    assert not {"fixed_c1_receiver_only", "fixed_c2_multistructural_patterns", "fixed_c3_relational_causal", "fixed_c4_extended_abstract"} & set(COUNT_DRIVEN_ITEM_MODES)
    assert set(COUNT_DRIVEN_ITEM_MODES) == {"fixed_c1_count_driven", "fixed_c1_sender_construction", "fixed_c2_count_driven"}
