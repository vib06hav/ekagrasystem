"""C2 content-integrity suite as a permanent test: independent arithmetic, the screenshot defect as a regression, mutation tests proving the validator
detects corrupted content, the known-defect registry for the immutable versions, and the exit-code contract.  Deterministic; no provider."""
import copy
import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/research"))
import c2_content_integrity as ci  # noqa: E402

V3, V4 = "EKAGRAAI_CONTROLLED_C2_V3", "EKAGRAAI_CONTROLLED_C2_V4"


def findings_of(fn, *args, extra=()):
    out = []
    fn(*args, lambda m, c, s, msg, w="", e="": out.append({"move": m, "category": c, "severity": s, "message": msg}), *extra)
    return out


def fake_move(text, action="", evidence="", panels=None, visual_mode="single_vs_double", mid="C2.1-P3-M02"):
    return {"id": mid, "ped": "P3", "sub": "C2.1", "n": 2, "cid": V4, "facts": {},
            "raw": {"exact_delivery": text, "source_instructional_action": action, "completion_evidence": evidence, "visual": {"component": "parity", "mode": visual_mode},
                    "learner_response_policy": "compare"},
            "visual": {"complete": {"c2_grid": {"panels": panels or []}}, "prompt": {"c2_grid": {"panels": panels or []}}}}


def frame_panel(title, bits, changed, ones_=None):
    return {"kind": "frame", "title": title, "cells": [{"pos": i + 1, "v": b, "role": "data", "flags": ["changed"] if i + 1 in changed else [], "label": f"position {i + 1}"} for i, b in enumerate(bits)],
            "result": {"state": "pass" if ci.even_ok(bits) else "fail", "ones": ci.ones(bits) if ones_ is None else ones_, "parity": "even" if ci.even_ok(bits) else "odd"}}


# ------------------------------------------------------------------------------------------------------------------ independent arithmetic
def test_independent_arithmetic_known_values():
    assert ci.ones("101101") == 4 and ci.even_ok("101101") and not ci.even_ok("100101") and ci.ones("100101") == 3
    assert ci.flip_frame("101101", [3]) == "100101" and ci.flip_frame("101101", [1]) == "001101" and ci.flip_frame("101101", [1, 3]) == "000101"
    assert ci.flip_frame("101101", [2, 5]) == "111111" and ci.diff_positions("101101", "111111") == [2, 5]
    assert ci.build_2d(["101", "010"]) == ["1010", "0101", "1111"] and ci.grid_failed(["1010", "0101", "1111"]) == ([], [])
    assert ci.grid_failed(["1010", "0111", "1111"]) == ([2], [3]) and ci.cell("R2C3") == (2, 3)
    valid = ci.build_2d(["101", "010"])
    assert len(ci.pairs_fitting(valid, [1, 2], [1, 2])) == 2 and len(ci.pairs_fitting(valid, [], [1, 2])) == 3 and len(ci.pairs_fitting(valid, [1, 2], [])) == 4


def test_the_user_stated_example_is_arithmetically_consistent():
    base = "101101"
    assert ci.even_ok(base) and ci.ones(base) == 4
    assert (ci.flip_frame(base, [3]), ci.ones(ci.flip_frame(base, [3]))) == ("100101", 3)
    assert (ci.flip_frame(base, [1]), ci.ones(ci.flip_frame(base, [1]))) == ("001101", 3)
    assert (ci.flip_frame(base, [1, 3]), ci.ones(ci.flip_frame(base, [1, 3]))) == ("000101", 2) and ci.even_ok("000101")


# ------------------------------------------------------------------------------------------------------------ the screenshot defect, permanently
@pytest.mark.parametrize("text", [
    "The original frame is 100101, which contains an even number of ones.",
    "Start from the valid frame 100101: it has four 1s.",
    "The original even-parity frame is 100101.",
    "Flip position 3: 101101 becomes 100101 (four 1s); the even-parity check fails.",
    "Flipping positions 1 and 3 gives 000101, which has three 1s.",
    "100101 passes the even-parity check.",
])
def test_claim_verifier_rejects_false_arithmetic_of_the_screenshot_kind(text):
    assert any(sev == "critical" for sev, _, _ in ci.verify_claims(text))


@pytest.mark.parametrize("text", [
    "101101 is the valid complete even-parity frame; it contains four 1s.",
    "Flip position 3, 1→0: 101101 becomes 100101 (three 1s); the even-parity check fails.",
    "Flip positions 2 and 5, both 0→1: 101101 becomes 111111 (six 1s); the check passes despite corruption.",
    "One flip: 100101 FAIL; two: 111111 PASS; three flips at positions 1,2,5: 011111 (five 1s) FAIL.",
    "Flipping positions 1 and 3 of 101101 gives 000101, which has two 1s and passes.",
])
def test_claim_verifier_accepts_correct_arithmetic(text):
    assert ci.verify_claims(text) == []


def test_two_bit_text_with_a_visual_of_two_alternative_single_flips_is_rejected():
    """The exact structure of the screenshot: the text explains a two-bit error, the visual shows two ALTERNATIVE one-bit flips."""
    panels = [frame_panel("One flip", "100101", [3]), frame_panel("One flip (alternative)", "001101", [1])]
    move = fake_move("Two flips at positions 2 and 5 give 111111 PASS; a two-bit error can go undetected.", panels=panels)
    out = findings_of(ci.check_cross_modal, move, extra=('101101',))
    assert any(f["severity"] == "critical" and "2-flip" in f["message"] for f in out), out
    # the same text with a genuine one-vs-two contrast passes the cross-modal check
    good = fake_move("One flip at position 3 gives 100101 FAIL; two flips at positions 2 and 5 give 111111 PASS.",
                     panels=[frame_panel("One flip", "100101", [3]), frame_panel("Two flips", "111111", [2, 5])])
    assert [f for f in findings_of(ci.check_cross_modal, good, extra=('101101',)) if f["severity"] in ("critical", "high")] == []


def test_a_panel_titled_two_flips_must_mark_exactly_two_changes():
    bad = fake_move("Two flips give 111111.", panels=[frame_panel("Two flips", "111111", [2])])
    assert any(f["severity"] == "critical" for f in findings_of(ci.check_cross_modal, bad, extra=('101101',)))


def test_a_panel_whose_changed_marks_disagree_with_its_bits_is_rejected():
    bad = fake_move("One flip at position 3 gives 100101.", panels=[frame_panel("One flip", "100101", [4])])
    assert any(f["severity"] == "critical" for f in findings_of(ci.check_cross_modal, bad, extra=('101101',)))


def test_visual_arithmetic_errors_are_detected():
    wrong_ones = fake_move("x", panels=[frame_panel("One flip", "100101", [3], ones_=4)])
    assert any(f["category"] == "VISUAL" and f["severity"] == "critical" for f in findings_of(ci.check_visual, wrong_ones))
    bad_state = frame_panel("One flip", "100101", [3])
    bad_state["result"]["state"] = "pass"
    assert any(f["severity"] == "critical" for f in findings_of(ci.check_visual, fake_move("x", panels=[bad_state])))


def test_every_c2_descriptor_has_the_structured_model_so_the_legacy_card_never_renders_for_c2():
    for version in (V3, V4):
        _, _, moves, _ = ci.load(version.rsplit("_", 1)[-1])
        for m in moves:
            for stage, d in m["visual"].items():
                assert d.get("c2_grid"), (version, m["id"], stage)                # a descriptor without c2_grid would fall back to the facts-driven "Checking groups" card


def test_the_corrected_c2_1_p3_m02_shows_one_flip_versus_two_flips_in_v4():
    _, _, moves, _ = ci.load("V4")
    m = next(x for x in moves if x["id"] == "C2.1-P3-M02")
    panels = m["visual"]["complete"]["c2_grid"]["panels"]
    assert [p["title"] for p in panels] == ["One flip", "Two flips"] and [len(ci.p_changed(p)) for p in panels] == [1, 2]
    assert {c["received_frame"] for c in m["facts"]["cases"]} == {"100101", "111111"}            # Tutor/Judge facts match the displayed experiment
    assert "001101" not in json.dumps(m["facts"])


def test_v3_still_carries_the_documented_fact_defect_and_it_is_registered():
    _, _, moves, _ = ci.load("V3")
    m = next(x for x in moves if x["id"] == "C2.1-P3-M02")
    assert {c["received_frame"] for c in m["facts"]["cases"]} == {"100101", "001101"}            # two one-flip cases, no two-flip case (C2-029), V3 immutable
    known = ci.load_known()
    assert any(k.startswith("V3|C2.1-P3-M02|FACTS|") for k in known)


# ---------------------------------------------------------------------------------------------------------------------- mutation tests
def spec_copy(version=V4):
    from solo_harness.runtime.controlled_executor import contract
    return copy.deepcopy(contract("C2", version))


def mutated(mutator):
    spec = spec_copy()
    mutator(spec)
    return findings_of(ci.check_fixed_cases, spec)


def test_unmodified_v4_fixed_cases_pass_the_independent_recomputation():
    assert findings_of(ci.check_fixed_cases, spec_copy()) == [] and findings_of(ci.check_fixed_cases, spec_copy(V3)) == []


@pytest.mark.parametrize("name,mutator", [
    ("frame_flip", lambda s: s["fixed_cases"]["C2.1"]["cases"][0].__setitem__("received_frame", "100111")),
    ("ones_count", lambda s: s["fixed_cases"]["C2.1"]["cases"][0].__setitem__("ones_count", 4)),
    ("result", lambda s: s["fixed_cases"]["C2.1"]["cases"][1].__setitem__("result", "FAIL")),
    ("initial_frame", lambda s: s["fixed_cases"]["C2.1"].__setitem__("initial_valid_complete_transmitted_frame", "100101")),
    ("corner", lambda s: s["fixed_cases"]["C2.2"].__setitem__("corner_parity_bit", "0")),
    ("complete_grid", lambda s: s["fixed_cases"]["C2.2"].__setitem__("complete_transmitted_grid", ["1010", "0101", "1110"])),
    ("received_grid", lambda s: s["fixed_cases"]["C2.3"]["receiver_corruption"].__setitem__("received_grid", ["1010", "0101", "1111"])),
    ("failed_groups", lambda s: s["fixed_cases"]["C2.3"]["receiver_corruption"].__setitem__("failed_groups", ["R2", "C2"])),
    ("localized", lambda s: s["fixed_cases"]["C2.3"].__setitem__("localized_position", "R2C2")),
    ("corrected", lambda s: s["fixed_cases"]["C2.3"].__setitem__("corrected_grid", ["1010", "0111", "1111"])),
    ("two_bit_failed_cols", lambda s: s["fixed_cases"]["C2.4"]["two_bit_cases"][0].__setitem__("failed_columns", ["C1", "C3"])),
    ("passing_affected_row", lambda s: s["fixed_cases"]["C2.4"]["two_bit_cases"][0].__setitem__("passing_affected_row", "R2")),
    ("non_uniqueness_pair", lambda s: s["fixed_cases"]["C2.4"]["non_uniqueness_demo"].__setitem__("also_produced_by", ["R1C3", "R2C1"])),
])
def test_corrupting_a_fixed_case_is_detected(name, mutator):
    out = mutated(mutator)
    assert any(f["severity"] == "critical" for f in out), name


def test_table_claims_are_recomputed():
    table = {"kind": "table", "title": "t", "headers": ["Arrangement", "Flipped cells", "Failed groups", "Detected", "Explanations that fit this pattern"],
             "rows": [[{"text": "Same row"}, {"text": "R1C1, R1C2"}, {"text": "C1, C2"}, {"text": "Yes"}, {"text": "3 different two-cell pairs"}]]}
    assert findings_of(ci.check_visual, fake_move("x", panels=[table])) == []
    for column, text in ((4, "5 different two-cell pairs"), (2, "C1, C3"), (3, "No")):
        broken = copy.deepcopy(table)
        broken["rows"][0][column] = {"text": text}
        assert any(f["severity"] == "critical" for f in findings_of(ci.check_visual, fake_move("x", panels=[broken]))), text


def test_grid_visual_errors_are_detected():
    cells = lambda rows: [[{"v": ch, "role": "data", "flags": [], "label": f"R{i + 1}C{j + 1}"} for j, ch in enumerate(r)] for i, r in enumerate(rows)]  # noqa: E731
    rows = ["1010", "0111", "1111"]
    grid = {"kind": "grid", "title": "Received", "rows": cells(rows), "row_checks": [{"state": "pass", "ones": 2}, {"state": "fail", "ones": 3}, {"state": "pass", "ones": 4}],
            "col_checks": [{"state": "pass", "ones": 2}, {"state": "pass", "ones": 2}, {"state": "fail", "ones": 3}, {"state": "pass", "ones": 2}], "failed_rows": [1], "failed_cols": [2]}
    assert findings_of(ci.check_visual, fake_move("x", panels=[grid])) == []
    for edit in (lambda g: g["row_checks"][1].__setitem__("state", "pass"), lambda g: g["col_checks"][2].__setitem__("ones", 2), lambda g: g.__setitem__("failed_cols", [1])):
        g2 = copy.deepcopy(grid)
        edit(g2)
        assert any(f["severity"] == "critical" for f in findings_of(ci.check_visual, fake_move("x", panels=[g2])))


def test_text_grid_claims_are_recomputed():
    assert any(s == "critical" for s, _, _ in ci.verify_claims("Row 3 and column 2 fail in 1010 / 0111 / 1111."))
    assert ci.verify_claims("Row 2 and column 3 fail in 1010 / 0111 / 1111.") == []
    assert any(s == "critical" for s, _, _ in ci.verify_claims("The valid grid 1010 / 0111 / 1111 passes every check."))
    assert any(s == "high" for s, _, _ in ci.verify_claims("Flip R4C1 and position 9."))


def test_hints_may_not_name_cells_the_question_does_not_give():
    move = fake_move("Ask: “If R1C1 and R1C2 flip, which columns fail?” Hint: “h” Fallback: x")
    move["raw"]["hint_ladder"] = {"levels": [{"level": 1, "text": "Look at row 1 and R1C1."}, {"level": 2, "text": "Check R2C2 first."}]}
    out = findings_of(ci.check_hints, move)
    assert [f["message"] for f in out if "R2C2" in f["message"]] and not [f for f in out if "R1C1" in f["message"]]
    move["raw"]["hint_ladder"]["levels"][0]["text"] = "Try 111111."
    assert any("frame or grid" in f["message"] for f in findings_of(ci.check_hints, move))


def test_p3_leakage_of_interaction_is_detected():
    for patch in ({"learner_response_policy": "guided"}, {"exact_delivery": "Ask: “Why?” Hint: “x”"}, {"exact_delivery": "What happens?"}, {"hint_ladder": {"levels": []}}):
        move = fake_move("text")
        move["raw"].update(patch)
        assert findings_of(ci.check_p3, move), patch


def test_premature_method_introduction_is_detected():
    _, _, moves, _ = ci.load("V4")
    by_ped = {}
    early = next(m for m in moves if m["id"] == "C2.3-P3-M01")
    bad = copy.deepcopy(early)
    bad["facts"] = {**early["facts"], "condition": "failed row/column intersection identifies it"}
    assert any("intersect" in f["message"] for f in findings_of(ci.check_order, bad, extra=(by_ped,)))
    assert not [f for f in findings_of(ci.check_order, early, extra=(by_ped,)) if f["severity"] == "high"]


# ------------------------------------------------------------------------------------------------------------ the suite itself and its exit contract
@pytest.fixture(scope="module")
def results():
    return {v: ci.run(v) for v in ("V2", "V3", "V4")}


def test_v4_has_no_critical_or_high_finding_in_any_of_the_60_moves(results):
    r = results["V4"]
    assert len(r["moves"]) == 60 and {m["ped"] for m in r["moves"]} == {"P1", "P2", "P3"} and {m["sub"] for m in r["moves"]} == {"C2.1", "C2.2", "C2.3", "C2.4"}
    assert [f for f in r["findings"] if f["severity"] in ("critical", "high")] == []


def test_immutable_versions_have_only_registered_defects_and_the_registry_is_not_stale(results):
    known = ci.load_known()
    for v in ("V2", "V3"):
        r = results[v]
        blocking = [f for f in r["findings"] if f["severity"] in ("critical", "high")]
        assert [f for f in blocking if ci.key_of(v, f) not in known] == [], v
        assert not [k for k, e in known.items() if e["version"] == v and k not in {ci.key_of(v, f) for f in r["findings"]}]


def test_banks_are_independently_verified_without_findings():
    out = findings_of(lambda add: ci.check_banks(add))
    assert out == []


def test_objectives_assessed_by_either_bank_are_taught_in_every_pedagogy(results):
    for v in ("V3", "V4"):
        assert not [f for f in results[v]["findings"] if f["category"] == "ASSESS"], v


def test_exit_code_is_zero_when_clean_and_non_zero_on_a_v4_failure(monkeypatch, tmp_path, capsys):
    assert ci.main(["--version", "V4", "--out", str(tmp_path)]) == 0
    assert (tmp_path / "c2_content_integrity_report.json").is_file() and (tmp_path / "c2_move_audit_V4.md").is_file()
    original = ci.run

    def broken(version):
        r = original(version)
        r["findings"].append({"move": "C2.1-P3-M02", "category": "MATH", "severity": "critical", "message": "injected", "where": "", "evidence": ""})
        return r
    monkeypatch.setattr(ci, "run", broken)
    assert ci.main(["--version", "V4"]) == 1
    assert ci.main(["--version", "V3"]) == 1                                                      # an unregistered V3 finding also fails


def test_report_records_hashes_and_what_was_verified(tmp_path):
    ci.main(["--version", "V4", "--out", str(tmp_path)])
    report = json.loads((tmp_path / "c2_content_integrity_report.json").read_text())
    assert report["artifact_sha256"]["src/solo_harness/studies/controlled_c2_contracts_v3.json"] == "e16748d69f0f441e5a376a51b10b49086bf20d58761b283314d093644ef3c384"
    assert report["artifact_sha256"]["studies/networks_error_detection_parity_f1/v0.5/11_FIXED_ASSESSMENTS/C2.json"].startswith("43c737592c17")
    assert report["verification_counts"]["visual_grids_recomputed"] > 50 and report["verification_counts"]["visual_frames_recomputed"] > 30


def test_immutable_artifacts_are_untouched():
    studies = ROOT / "src/solo_harness/studies"
    for name, digest in (("controlled_c2_contracts.json", "c174aee42768504036fe3e027754c32d82ace14e03b6032a284eae02293068dd"),
                         ("controlled_c2_contracts_v3.json", "e16748d69f0f441e5a376a51b10b49086bf20d58761b283314d093644ef3c384"),
                         ("c2_assessment_bank_v2_candidate.json", "cd6a5ec5be3f13156eb9b50110df0bd99a16635926e94b73b0d7f1c6822b4aad")):
        assert hashlib.sha256((studies / name).read_bytes()).hexdigest() == digest, name
    assert hashlib.sha256((ROOT / "studies/networks_error_detection_parity_f1/v0.5/11_FIXED_ASSESSMENTS/C2.json").read_bytes()).hexdigest().startswith("43c737592c17")


# ------------------------------------------------------------------------------------------------ exhaustive mathematical facts quoted by the audit
def test_every_pair_of_distinct_cells_is_detected_by_2d_parity_and_the_non_uniqueness_counts_hold():
    valid = ci.build_2d(["101", "010"])
    cells = [(r, c) for r in range(1, 4) for c in range(1, 5)]
    pairs = [(a, b) for i, a in enumerate(cells) for b in cells[i + 1:]]
    assert len(pairs) == 66
    assert all(ci.grid_failed(ci.grid_flip(valid, list(p))) != ([], []) for p in pairs)                  # 2D parity detects every two-bit pattern
    assert sorted(ci.pairs_fitting(valid, [1, 2], [1, 2])) == sorted([((1, 1), (2, 2)), ((1, 2), (2, 1))])  # the pair counts quoted in the C2.4 table
    # single overall parity misses every two-flip pattern
    assert all(ci.ones("".join(ci.grid_flip(valid, list(p)))) % 2 == 0 for p in pairs)


def test_one_failed_row_and_one_failed_column_do_not_prove_a_single_error():
    valid = ci.build_2d(["101", "010"])
    g = ci.grid_flip(valid, [(1, 1), (1, 2), (2, 1)])                                                    # three flips
    assert ci.grid_failed(g) == ([2], [2])                                                               # looks like one flip at R2C2, which was NOT flipped
    assert ci.grid_flip(g, [(2, 2)]) != valid


def test_tutor_judge_prompts_parse_for_every_move_so_the_parity_check_is_not_vacuous(results):
    for v in ("V3", "V4"):
        assert not [f for f in results[v]["findings"] if f["category"] == "TJ"], v
