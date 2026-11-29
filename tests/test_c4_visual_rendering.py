"""C4 visual rendering: the two confirmed renderer defects (C4-RENDER-1, C4-RENDER-2), per-group flip counts, and the six C4 science visuals.

Everything is rendered through the real template.  Both Jinja autoescape modes are exercised, because the application renders with autoescaping.
Synthetic descriptors are used only to prove behaviour the real contract never exercises (inconsistent or missing data); contract-driven tests
re-derive every expected value from the contract's own fixed cases, never from the rendered output.
"""
import itertools
import json
import re

import pytest
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from solo_harness.runtime.controlled_executor import contract, instance, visual_descriptor

C4 = contract("C4")
SUBS = C4["subsections"]
PEDS = ("P1", "P2", "P3")
NEW_MODES = {"grid_bridge": ("C4.1", 1), "arrangements_summary": ("C4.1", 5), "group_flip_tally": ("C4.2", 4),
             "detected_vs_undetected_summary": ("C4.2", 5), "new_group_membership_criterion": ("C4.3", 1),
             "design_comparison_two_changes": ("C4.3", 4)}


@pytest.fixture(params=[False, True], ids=["plain", "autoescape"])
def render(request):
    env = Environment(loader=FileSystemLoader("src/solo_harness/templates"), undefined=StrictUndefined, autoescape=request.param)
    template = env.get_template("partials/session/controlled_c11_visual.html")
    return lambda visual: template.render(item={"visual": visual})


def _descriptor(sid, ped, number, stage):
    move = SUBS[sid]["moves_by_pedagogy"][ped][number - 1]
    return move, visual_descriptor(move, instance(sid, ped), stage)


def _text(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<style.*?</style>", "", html, flags=re.S))).strip()


def _body(html):
    """The rendered markup without the stylesheet (class names such as c4v-odd live in the CSS text and must not be mistaken for output)."""
    return re.sub(r"<style.*?</style>", "", html, flags=re.S)


def _cards(html):
    out = []
    for card in re.findall(r'<div class="c11-case c4-error-card.*?(?=<div class="c11-case c4-error-card|\Z)', html, re.S):
        klass = re.search(r"c4-error-card ([\w-]+)", card).group(1)
        pill = re.search(r'verdict-\w+">\s*([^<]+?)\s*<', card)           # the visible label (the baseline card reuses the "detected" CSS class)
        chips = re.findall(r'chip-(pass|fail)">\s*([^<]+?)\s*<', card)
        out.append({"klass": klass, "pill": pill.group(1).lower() if pill else None, "chips": chips})
    return out


def _synthetic(mode, facts, stage="complete", sid="C4.2"):
    return {"component": "checking_groups", "mode": mode, "stage": stage, "subsection_id": sid, "fixed_cases": facts}


GROUPS = json.loads(json.dumps(C4["fixed_cases"]["C4.2"]["groups"]))      # the real, complete group blocks (the unchanged group cards need every field)


def _case(flips, results):
    counts = {g: len(set(flips) & set(v["members"])) for g, v in GROUPS.items()}
    return {"flipped_positions": flips, "received_sequence": "000000", "group_results": results, "group_flip_counts": counts}


# ===================================================================== C4-RENDER-1: verdict agrees with the group results
@pytest.mark.parametrize("results,flips,expected_pill,expected_class", [
    ({"A": "FAIL", "B": "PASS"}, ["D1"], "detected", "has-failed-groups"),                 # one failing group
    ({"A": "FAIL", "B": "FAIL"}, ["D2"], "detected", "has-failed-groups"),                 # several failing groups
    ({"A": "PASS", "B": "PASS"}, ["D2", "D3"], "undetected", "all-passed-groups"),         # every group passes, something changed
    ({"A": "PASS", "B": "PASS"}, [], None, "no-change"),                                   # the unchanged baseline: neither detected nor undetected
])
def test_card_verdict_is_derived_from_the_group_results(render, results, flips, expected_pill, expected_class):
    facts = {"groups": GROUPS, "error_cases": {"case_x": _case(flips, results)}}
    card = _cards(render(_synthetic("single_flips_worked", facts)))[0]
    assert card["klass"] == expected_class
    assert card["pill"] == (expected_pill or "baseline")
    assert [c[0] for c in card["chips"]] == [("fail" if v == "FAIL" else "pass") for v in results.values()]


def test_verdict_is_independent_of_case_names_and_order(render):
    cases = {"zzz_looks_undetected": _case(["D1"], {"A": "FAIL", "B": "PASS"}), "aaa_looks_detected": _case(["D2", "D3"], {"A": "PASS", "B": "PASS"})}
    got = {name: card["pill"] for name, card in zip(cases, _cards(render(_synthetic("two", {"groups": GROUPS, "error_cases": cases}))))}
    assert got == {"zzz_looks_undetected": "detected", "aaa_looks_detected": "undetected"}


@pytest.mark.parametrize("ped,number", [(p, n) for p in PEDS for n in (2, 3, 5)])
def test_real_contract_cards_never_contradict_their_own_chips(render, ped, number):
    _, desc = _descriptor("C4.2", ped, number, "complete")
    for card in _cards(render(desc)):
        if card["pill"] in ("detected", "undetected"):
            assert (card["pill"] == "detected") == any(kind == "fail" for kind, _ in card["chips"]), card


def test_every_real_c42_case_is_labelled_correctly_against_the_contract(render):
    """M02 and M03 are the C4.2 moves that still render error cards (M04/M05 have their own visuals, tested below)."""
    cases = C4["fixed_cases"]["C4.2"]["error_cases"]

    def want(key):
        c = cases[key]
        return ("detected" if "FAIL" in c["group_results"].values() else "undetected") if c["flipped_positions"] else "baseline"
    for ped in PEDS:
        for number, keys in ((2, ("baseline", "case_A_D1", "case_B_D2", "case_C_P")), (3, ("case_D_D1_D2", "case_E_D2_D3", "case_F_D1_D2_D4"))):
            _, desc = _descriptor("C4.2", ped, number, "complete")
            assert [c["pill"] for c in _cards(render(desc))] == [want(k) for k in keys], (ped, number)
    assert {want(k) for k in cases} == {"baseline", "detected", "undetected"}


def test_prompt_stage_cards_conceal_verdicts_and_chips(render):
    _, desc = _descriptor("C4.2", "P2", 3, "prompt")
    html = render(desc)
    assert _cards(html) and all(c["pill"] is None and not c["chips"] for c in _cards(html))


# ===================================================================== per-group flip counts on the cards
def test_chips_show_the_flip_count_when_it_matches_the_flip_pattern_and_membership(render):
    facts = {"groups": GROUPS, "error_cases": {"c": _case(["D1", "D2"], {"A": "PASS", "B": "FAIL"})}}
    chips = _cards(render(_synthetic("m", facts)))[0]["chips"]
    assert [t for _, t in chips] == ["A: 2 flips · PASS", "B: 1 flip · FAIL"]


def test_a_stale_count_is_never_displayed(render):
    case = _case(["D1", "D2"], {"A": "PASS", "B": "FAIL"})
    case["group_flip_counts"]["A"] = 1                       # disagrees with the membership
    chips = _cards(render(_synthetic("m", {"groups": GROUPS, "error_cases": {"c": case}})))[0]["chips"]
    assert [t for _, t in chips] == ["A: PASS", "B: 1 flip · FAIL"]


def test_counts_are_omitted_when_the_source_data_is_unavailable(render):
    case = _case(["D1"], {"A": "FAIL", "B": "PASS"})
    del case["group_flip_counts"]
    assert [t for _, t in _cards(render(_synthetic("m", {"groups": GROUPS, "error_cases": {"c": case}})))[0]["chips"]] == ["A: FAIL", "B: PASS"]
    case2 = _case(["D1"], {"A": "FAIL", "B": "PASS"})
    assert [t for _, t in _cards(render(_synthetic("m", {"error_cases": {"c": case2}})))[0]["chips"]] == ["A: FAIL", "B: PASS"]   # no group membership supplied


def test_real_contract_counts_match_the_contract(render):
    cases = C4["fixed_cases"]["C4.2"]["error_cases"]
    _, desc = _descriptor("C4.2", "P1", 3, "complete")
    for key, card in zip(("case_D_D1_D2", "case_E_D2_D3", "case_F_D1_D2_D4"), _cards(render(desc))):
        want = [f"{g}: {n} flip{'s' if n != 1 else ''} · {cases[key]['group_results'][g]}" for g, n in cases[key]["group_flip_counts"].items()]
        assert [t for _, t in card["chips"]] == want


# ===================================================================== C4-RENDER-2: data-driven checking-bit classification
def _roles(html):
    return dict(re.findall(r'<span class="c11-position">(\w+)</span>.*?<span class="c11-bit-tag">(\w+)</span>', html, re.S))


def test_xy_transfer_checking_bits_come_from_the_arrangement_metadata(render):
    t = C4["fixed_cases"]["C4.3"]["transfer_arrangement"]
    for ped in PEDS:
        _, desc = _descriptor("C4.3", ped, 5, "complete")
        roles = _roles(render(desc))
        assert {p: roles[p] for p in t["position_order"]} == {p: ("CHECK" if p in t["checking_bit_positions"] else "DATA") for p in t["position_order"]}
        assert roles["T"] == roles["U"] == "CHECK" and roles["X1"] == "DATA"


def test_explicit_metadata_overrides_the_name_based_fallback(render):
    facts = {"position_order": ["P", "Q", "W", "Z"], "initial_complete_sequence": "1010", "checking_bit_positions": ["W"], "data_positions": ["P", "Q", "Z"]}
    roles = _roles(render(_synthetic("anything", facts, sid="C4.3")))
    assert roles == {"P": "DATA", "Q": "DATA", "W": "CHECK", "Z": "DATA"}      # the legacy list would have called P, Q, Z checking bits


def test_fallback_applies_only_when_the_metadata_is_absent(render):
    facts = {"position_order": ["D1", "D2", "P", "Q", "R"], "initial_complete_sequence": "11000"}
    assert _roles(render(_synthetic("anything", facts, sid="C4.3"))) == {"D1": "DATA", "D2": "DATA", "P": "CHECK", "Q": "CHECK", "R": "CHECK"}


def test_earlier_c4_arrangements_keep_their_classification(render):
    for sid, number in (("C4.1", 3), ("C4.1", 4), ("C4.3", 3)):
        _, desc = _descriptor(sid, "P1", number, "complete")
        roles = _roles(render(desc))
        assert all(roles[p] == "DATA" for p in roles if p.startswith("D")) and all(roles[p] == "CHECK" for p in roles if p in ("P", "Q", "R", "S"))


# ===================================================================== the six new visuals
@pytest.mark.parametrize("mode,where", NEW_MODES.items())
@pytest.mark.parametrize("ped", PEDS)
def test_each_new_visual_is_wired_to_its_move_and_renders_at_both_stages(render, mode, where, ped):
    sid, number = where
    move, complete = _descriptor(sid, ped, number, "complete")
    assert move["visual"]["mode"] == mode and complete["mode"] == mode
    _, prompt = _descriptor(sid, ped, number, "prompt")
    html_c, html_p = render(complete), render(prompt)
    assert f'data-visual-mode="{mode}"' in html_c
    assert 'class="c4v-unavailable"' not in html_c and 'class="c4v-unavailable"' not in html_p
    assert "<script" not in html_c and "exact_delivery" not in html_c
    if ped == "P2":
        assert html_p != html_c                                  # a guided question is pending: something answer-bearing must differ


def test_grid_bridge_labels_come_from_the_contract_and_the_qualification_follows_the_response(render):
    fixed = C4["fixed_cases"]["C4.1"]
    _, c = _descriptor("C4.1", "P2", 1, "complete")
    _, p = _descriptor("C4.1", "P2", 1, "prompt")
    full, hidden = render(c), render(p)
    cells = re.findall(r'<span class="c4v-cell (?:is-check)?\s*">(\w+)</span>', full)
    assert cells == fixed["position_order"]
    assert len(re.findall(r'c4v-cell is-check">(\w+)<', full)) == len(fixed["checking_bit_positions"])
    assert "separate question" in full and "separate question" not in hidden and "any agreed selection" not in hidden
    assert "Which positions should each check cover?" in hidden
    sketch = _text(full.split('data-c4v-step="line"')[0])
    assert not re.search(r"\b(D[1-4]|P|Q)\b", sketch)            # steps 1-2 name no positions
    assert "is-gap" in full and "Simplified sketch of the row and column idea; not a complete 2D parity construction." in full   # the corner is a gap, not a cell


def test_arrangements_summary_uses_the_contract_groups_and_conceals_for_p2(render):
    groups = C4["fixed_cases"]["C4.1"]["groups"]
    shared = sorted(set(groups["A"]["members"]) & set(groups["B"]["members"]))
    _, desc = _descriptor("C4.1", "P1", 5, "complete")
    text = _text(render(desc))
    assert f"{shared[0]} and {shared[1]}" in text and "A and B" in text
    _, p = _descriptor("C4.1", "P2", 5, "prompt")
    hidden = _text(render(p))
    assert "after your answer" in hidden and "D2" not in hidden


def test_group_flip_tally_values_match_the_contract_and_p2_conceals_them(render):
    cases = C4["fixed_cases"]["C4.2"]["error_cases"]
    keys = ("case_A_D1", "case_B_D2", "case_C_P", "case_D_D1_D2", "case_E_D2_D3", "case_F_D1_D2_D4")
    for ped in ("P1", "P3"):
        _, desc = _descriptor("C4.2", ped, 4, "complete")
        html = render(desc)
        rows = re.findall(r'<tr data-c4v-case="(\w+)">(.*?)</tr>', html, re.S)
        assert [k for k, _ in rows] == list(keys)
        for key, row in rows:
            c = cases[key]
            cells = [_text(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
            for i, g in enumerate(("A", "B")):
                n = c["group_flip_counts"][g]
                assert cells[1 + i] == f"{n} ({'odd' if n % 2 else 'even'})"
                assert cells[3 + i] == c["group_results"][g]
            assert cells[5] == ("DETECTED" if "FAIL" in c["group_results"].values() else "UNDETECTED")
    _, p = _descriptor("C4.2", "P2", 4, "prompt")
    hidden = _text(render(p))
    assert not re.search(r"\b(odd|even|PASS|FAIL|DETECTED|UNDETECTED)\b", hidden)
    assert "follow your answer" in hidden and "D2 + D3" in hidden


def test_detected_vs_undetected_summary_partitions_the_contract_cases_correctly(render):
    cases = C4["fixed_cases"]["C4.2"]["error_cases"]
    want_det = {k for k in ("case_D_D1_D2", "case_E_D2_D3", "case_F_D1_D2_D4", "case_G_D1_D2_D3") if "FAIL" in cases[k]["group_results"].values()}
    for ped in ("P1", "P3"):
        _, desc = _descriptor("C4.2", ped, 5, "complete")
        html = render(desc)
        got = {col: set(re.findall(r'data-c4v-case="(\w+)"', blob)) for col, blob in re.findall(r'data-c4v-column="(\w+)">(.*?)(?=data-c4v-column|\Z)', html, re.S)}
        assert got["detected"] == want_det and got["undetected"] == {"case_E_D2_D3", "case_F_D1_D2_D4"}
        assert "not that the frame is unchanged" in html
    _, p = _descriptor("C4.2", "P2", 5, "prompt")
    assert "after your answer" in render(p) and "FAIL" not in render(p)


def test_new_group_criterion_rows_follow_the_parity_principle_and_conceal_for_p2(render):
    target = C4["fixed_cases"]["C4.3"]["specified_target"]
    n = len(target["flipped_positions"])
    _, desc = _descriptor("C4.3", "P1", 1, "complete")
    html = render(desc)
    rows = re.findall(r"<tr><th scope=\"row\">.*?</tr>", html, re.S)
    assert len(rows) == n + 1
    for k, row in enumerate(rows):
        text = _text(row)
        assert f"{k} of {n}" in text and (("odd" in text and "FAIL" in text) if k % 2 else ("even" in text and "PASS" in text))
    assert target["received_sequence"] in html and "Original checks: A PASS" in _text(html)
    _, p = _descriptor("C4.3", "P2", 1, "prompt")
    hidden = _body(render(p))
    assert target["received_sequence"] in hidden and "Original checks" not in hidden and "<table" not in hidden and "follows your answer" in hidden


def test_design_comparison_matches_the_contract_cells_and_hides_the_second_change_for_p2(render):
    c3 = C4["fixed_cases"]["C4.3"]; alts = c3["additional_check_alternatives"]; rv = c3["reverse_target"]
    for ped in ("P1", "P3"):
        _, desc = _descriptor("C4.3", ped, 4, "complete")
        html = render(desc)
        for key in ("candidate_A", "candidate_B"):
            row = re.search(rf'data-c4v-design="{key}">(.*?)</tr>', html, re.S).group(1)
            tds = re.findall(r"<td>(.*?)</td>", row, re.S)
            assert len(tds) == 2
            assert alts[key]["target_received_sequence"] in tds[0] and rv[key]["received_sequence"] in tds[1]
            det_t = "FAIL" in alts[key]["target_group_results"].values(); det_r = "FAIL" in rv[key]["group_results"].values()
            assert ("DETECTED" in _text(tds[0]) and "UNDETECTED" not in _text(tds[0])) == det_t
            assert ("DETECTED" in _text(tds[1]) and "UNDETECTED" not in _text(tds[1])) == det_r
        assert "two named changes only" in html
    # the lesson's point, stated by data not prose: the outcome of each design reverses between the two changes
    assert ("FAIL" in alts["candidate_A"]["target_group_results"].values()) != ("FAIL" in rv["candidate_A"]["group_results"].values())
    _, p = _descriptor("C4.3", "P2", 4, "prompt")
    hidden = _body(render(p))
    assert rv["candidate_A"]["received_sequence"] not in hidden and rv["candidate_B"]["received_sequence"] not in hidden and "after your answer" in hidden


# ===================================================================== fail-safe on missing or inconsistent data
@pytest.mark.parametrize("mode,sid", [(m, w[0]) for m, w in NEW_MODES.items()])
@pytest.mark.parametrize("facts", [{}, {"unrelated": 1}], ids=["empty", "unrelated"])
def test_missing_data_renders_a_neutral_notice_and_nothing_misleading(render, mode, sid, facts):
    html = render(_synthetic(mode, facts, sid=sid))
    text = _text(html)
    assert "unavailable" in text
    assert not re.search(r"\b(PASS|FAIL|DETECTED|UNDETECTED)\b", text) and "<table" not in _body(html)


def test_an_internally_inconsistent_tally_is_blocked(render):
    case = _case(["D1"], {"A": "PASS", "B": "PASS"})           # one flip in A cannot leave A passing
    for mode in ("group_flip_tally", "detected_vs_undetected_summary"):
        html = render(_synthetic(mode, {"groups": GROUPS, "error_cases": {"bad": case}}))
        assert "unavailable" in _text(html) and "UNDETECTED" not in _body(html)
    wrong_membership = _case(["D1"], {"A": "FAIL", "B": "PASS"}); wrong_membership["group_flip_counts"]["A"] = 2
    assert "unavailable" in _text(render(_synthetic("group_flip_tally", {"groups": GROUPS, "error_cases": {"bad": wrong_membership}})))


def test_a_comparison_whose_counts_contradict_their_results_is_blocked(render):
    c3 = C4["fixed_cases"]["C4.3"]
    import copy
    facts = {k: copy.deepcopy(c3[k]) for k in ("additional_check_alternatives", "specified_target", "reverse_target")}
    facts["reverse_target"]["candidate_B"]["group_flip_counts"]["C"] = 2           # two flips cannot FAIL
    html = render(_synthetic("design_comparison_two_changes", facts, sid="C4.3"))
    assert "unavailable" in _text(html) and "DETECTED" not in _body(html)


# ===================================================================== regression: nothing else changed
def test_every_existing_c2_to_c4_visual_still_renders_at_both_stages(render):
    count = 0
    for section in ("C2", "C3", "C4"):
        for sid, block in contract(section)["subsections"].items():
            for ped, moves in block["moves_by_pedagogy"].items():
                for move in moves:
                    if not move.get("visual"):
                        continue
                    for stage in ("prompt", "complete"):
                        html = render(visual_descriptor(move, instance(sid, ped), stage))
                        assert "data-unified-visual=" in html and "Undefined" not in html and "<script" not in html
                    count += 1
    assert count >= 110


def test_non_c4_visual_output_is_unaffected_by_the_c4_branch(render):
    """C3 visuals never take the new branch (only C4 modes do)."""
    for ped in PEDS:
        move = contract("C3")["subsections"]["C3.1"]["moves_by_pedagogy"][ped][1]
        if move.get("visual"):
            html = render(visual_descriptor(move, instance("C3.1", ped), "complete"))
            assert "c4v" not in html


# ===================================================================== real-browser findings (Prompt 7): learner-facing labels
def _headers(html):
    return [re.sub(r"\s+", " ", h).strip() for h in re.findall(r"<strong>([^<]+)</strong>", html)]


def test_error_card_and_transfer_case_labels_keep_the_contract_capitalisation(render):
    """`capitalize` used to lowercase the rest of the key: the position T became "t" ("X1 and t") and cases read "Case d d1 d2"."""
    _, desc = _descriptor("C4.2", "P1", 3, "complete")
    assert [h for h in _headers(render(desc)) if h.startswith("Case")] == ["Case D D1 D2", "Case E D2 D3", "Case F D1 D2 D4"]
    _, desc = _descriptor("C4.3", "P1", 5, "complete")
    headers = _headers(render(desc))
    assert "X1 only" in headers and "X1 and T" in headers and "X1 and t" not in headers


def test_c4_captions_do_not_show_internal_mode_names_but_c3_captions_are_unchanged(render):
    for sid in ("C4.1", "C4.2", "C4.3"):
        for ped in PEDS:
            for m in SUBS[sid]["moves_by_pedagogy"][ped]:
                if not m["visual"]:
                    continue
                html = render(visual_descriptor(m, instance(sid, ped), "complete"))
                caption = _text(re.search(r"<figcaption>(.*?)</figcaption>", html, re.S).group(1))
                mode_words = m["visual"]["mode"].replace("_", " ")
                assert mode_words not in caption.lower() and "prompt" not in caption.lower(), (m["id"], caption)
    c3 = contract("C3")["subsections"]["C3.1"]["moves_by_pedagogy"]["P1"]
    move = next(m for m in c3 if m.get("visual"))
    html = render(visual_descriptor(move, instance("C3.1", "P1"), "complete"))
    caption = _text(re.search(r"<figcaption>(.*?)</figcaption>", html, re.S).group(1))
    assert move["visual"]["mode"].replace("_", " ") in caption.lower()                # C3 is exactly as before


# ================================================================================ Prompt 8: mobile tally
def test_tally_is_relaid_out_for_narrow_screens_with_outcome_labelled_and_desktop_table_intact(render):
    _, desc = _descriptor("C4.2", "P1", 4, "complete")
    html = render(desc)
    assert 'class="c4v-table" data-c4v-tally' in html and "<thead>" in html                       # the desktop table and its headers are still there
    row = re.findall(r'<tr data-c4v-case="case_D_D1_D2">(.*?)</tr>', html, re.S)[0]
    labels = re.findall(r'<td data-label="([^"]+)"', row)
    assert labels == ["Changed positions", "Flips inside A", "Flips inside B", "A result", "B result", "Outcome"]   # every column is labelled for the stacked layout
    css = re.search(r"@media \(max-width:640px\)\{(.*?)\n\}", html, re.S).group(1)
    assert "display:block" in css and "attr(data-label)" in css                                       # a layout transformation, not a smaller table
    assert "overflow-x:visible" in css and "min-width:0" in css                                       # no sideways scrolling and no forced minimum width
    assert "28rem" in html and "min-width:28rem" in html                                              # desktop sizing is unchanged outside the media query


def test_concealed_p2_tally_has_no_outcome_cell_on_any_screen(render):
    _, p = _descriptor("C4.2", "P2", 4, "prompt")
    assert 'data-label="Outcome"' not in render(p)
