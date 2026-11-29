"""Unified C4 (C4.1-C4.3) contract verification.

Independent of any earlier verification script: every mathematical fact is re-derived here from the fixed cases' own groups and sequences.
Leakage checks are structural (what information a question introduces that only the post-response explanation contains), not phrase blacklists,
so ordinary wording such as "exactly one transmitted bit" or a learner being asked to evaluate a teammate's claim is never a false positive.

Pins below (C1-C3 contract files, C4 guards, pre-existing fixed cases) are INTEGRITY pins: they change only when someone deliberately edits
that material.  Re-pin them in the same change, with a justification.
"""
import hashlib
import itertools
import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from jinja2 import Environment, FileSystemLoader, StrictUndefined

from solo_harness.runtime import c4_answer_isolation as isolation4
from solo_harness.runtime import controlled_unified_prompts as prompts
from solo_harness.runtime.controlled_executor import contract, instance, visual_descriptor

STUDIES = Path("src/solo_harness/studies")
C4 = contract("C4")
SUBS = C4["subsections"]
PEDS = ("P1", "P2", "P3")

# --- integrity pins -------------------------------------------------------------------------------------------------------------------------
FILE_PINS = {
    "controlled_c1_contracts.json": "d5ac63ad5507e0c15c19152b767f1cff98f24603417024d1b6a6d08667eff94c",
    "controlled_c1_execution_overlay.json": "f1106711e1c2411e10a70752d4b3be53e724eb43460b188a2b180ccff1d5d1b6",
    "controlled_c2_contracts.json": "c174aee42768504036fe3e027754c32d82ace14e03b6032a284eae02293068dd",
    "controlled_c2_contracts_v3.json": "e16748d69f0f441e5a376a51b10b49086bf20d58761b283314d093644ef3c384",
    "controlled_c2_contracts_v4.json": "dfb9dc347cc99489fba81a2ef4fc10714c180d54f3f5126761cdd850697b8153",
    "controlled_c3_contracts.json": "6e6790e70739d23c500aff935db78eeb547001872fce0d8aaa0e849bfc2f6c96",
}
C4_PINS = {"guards": "7052388a5046c35a302349133fba25e8f573bf0fbb3fb72fc21d26390da89ec6",
           "C4.1 fixed case": "79a1a6dbcb098689248c0e72897d54878f41758128272923ba00a0aabb14f2e9",
           "C4.2 fixed case, six original error cases": "462f0f6a9a9a625ae6cb180e943d71ce21c19451a7fac36b4a1c4be3805c8f64",
           "C4.3 fixed case, keys that pre-date reverse_target": "1a6a2c50142a1f7794e8d86743d602c8edc4ec65f963520f4a24ea055645605e"}
ADDITIVE_CASES = {"C4.2": {"case_F_D1_D2_D4", "case_G_D1_D2_D3"}, "C4.3": {"reverse_target"}}
# Prompt 5: all six former spec-only visuals are rendered (see tests/test_c4_visual_rendering.py).  Two older C4.3 modes are superseded by one of them.
RENDERED_NEW = {"C4.1": {"grid_bridge", "arrangements_summary"}, "C4.2": {"group_flip_tally", "detected_vs_undetected_summary"},
                "C4.3": {"new_group_membership_criterion", "design_comparison_two_changes"}}
SUPERSEDED = {"C4.1": set(), "C4.2": set(), "C4.3": {"undetected_target", "baseline_vs_corrupted"}}
# Fact scoping that the contract promises (no later-move answers in earlier moves).  Keys are 1-based move numbers.
C42_CASES = {2: {"baseline", "case_A_D1", "case_B_D2", "case_C_P"}, 3: {"case_D_D1_D2", "case_E_D2_D3", "case_F_D1_D2_D4"},
             4: {"case_A_D1", "case_B_D2", "case_C_P", "case_D_D1_D2", "case_E_D2_D3", "case_F_D1_D2_D4"},
             5: {"case_D_D1_D2", "case_E_D2_D3", "case_F_D1_D2_D4", "case_G_D1_D2_D3"}}


def _canon(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def _moves():
    return [m for s in SUBS.values() for p in PEDS for m in s["moves_by_pedagogy"][p]]


# --- independent parity model ---------------------------------------------------------------------------------------------------------------
class Arrangement:
    def __init__(self, order, groups, sequence):
        self.order, self.groups, self.valid = list(order), {k: list(v) for k, v in groups.items()}, dict(zip(order, sequence))

    def received(self, flips):
        bits = dict(self.valid)
        for position in flips:
            bits[position] = "1" if bits[position] == "0" else "0"
        return bits

    def outcome(self, flips):
        bits = self.received(flips)
        result = {name: {"flips": len(set(flips) & set(members)), "reading": "".join(bits[p] for p in members),
                         "status": "PASS" if sum(int(bits[p]) for p in members) % 2 == 0 else "FAIL"}
                  for name, members in self.groups.items()}
        return "".join(bits[p] for p in self.order), result

    def is_valid(self):
        return all(sum(int(self.valid[p]) for p in m) % 2 == 0 for m in self.groups.values())

    def detected(self, flips):
        return any(v["status"] == "FAIL" for v in self.outcome(flips)[1].values())


def _arr(case, extra=None, order=None, sequence=None):
    groups = {k: v["members"] for k, v in case["groups"].items()}
    groups.update(extra or {})
    return Arrangement(order or case["position_order"], groups, sequence or case["initial_complete_sequence"])


def _all_systems():
    f = C4["fixed_cases"]
    base = _arr(f["C4.2"])
    alt = f["C4.3"]["additional_check_alternatives"]
    cand_a = _arr(f["C4.3"], {"C": alt["candidate_A"]["added_group_members"]}, alt["candidate_A"]["position_order"], alt["candidate_A"]["initial_complete_sequence"])
    cand_b = _arr(f["C4.3"], {"C": alt["candidate_B"]["added_group_members"]}, alt["candidate_B"]["position_order"], alt["candidate_B"]["initial_complete_sequence"])
    t = f["C4.3"]["transfer_arrangement"]
    xy = Arrangement(t["position_order"], {k: v["members"] for k, v in t["groups"].items()}, t["initial_complete_sequence"])
    return base, cand_a, cand_b, xy


# ============================================================================== 1. structure
def test_exactly_45_scripts_five_moves_three_pedagogies():
    assert set(SUBS) == {"C4.1", "C4.2", "C4.3"}
    for sid, sub in SUBS.items():
        assert set(sub["moves_by_pedagogy"]) == set(PEDS)
        for ped in PEDS:
            assert [m["id"] for m in sub["moves_by_pedagogy"][ped]] == [f"{sid}-{ped}-M0{i}" for i in range(1, 6)]
    assert len(_moves()) == 45 and len({m["id"] for m in _moves()}) == 45


def test_required_fields_are_present_and_non_trivial():
    for m in _moves():
        for field in ("exact_delivery", "source_instructional_action", "completion_evidence"):
            assert isinstance(m[field], str) and len(m[field].split()) >= 12, (m["id"], field)
        assert m["learner_response_policy"] == {"P1": "model", "P2": "guided", "P3": "compare"}[m["id"].split("-")[1]]
        assert "TODO" not in json.dumps(m) and "content to be added" not in json.dumps(m).lower()


def test_objective_references_are_valid_and_fully_covered_in_every_pedagogy():
    for sid, sub in SUBS.items():
        legend = set(sub["content_reference_legend"])
        assert legend == {f"{sid}.O0{i}" for i in range(1, {"C4.1": 5, "C4.2": 6, "C4.3": 7}[sid] + 1)}
        for ped in PEDS:
            refs = [r for m in sub["moves_by_pedagogy"][ped] for r in m["required_content_refs"]]
            assert set(refs) <= legend and set(refs) == legend, (sid, ped, legend - set(refs))


def test_solo_target_matches_the_locked_curriculum_section_level_transition():
    locked = Path("studies/networks_error_detection_parity_f1/v0.5/CURRICULUM_SOURCE_LOCKED.md").read_text(encoding="utf-8")
    assert re.search(r"C4 — Generalizing and Evaluating Parity-Based Error Detection\*\* \| Relational → Extended Abstract \(R → EA\)", locked)
    assert "does not create additional formal SOLO transitions" in locked        # subsections carry no separate transition
    assert {s["solo_target"] for s in SUBS.values()} == {"R_to_EA"}


# ============================================================================== 2. independent mathematics
def test_c41_fixed_case_is_correct_and_the_p1_contrast_is_a_construction_case():
    case = C4["fixed_cases"]["C4.1"]
    arr = _arr(case)
    assert arr.is_valid() and case["initial_complete_sequence"] == "110001" and case["data_sequence"] == "1100"
    _, res = arr.outcome([])
    assert (res["A"]["reading"], res["A"]["status"], res["B"]["reading"], res["B"]["status"]) == ("1100", "PASS", "1001", "PASS")
    a, b = set(case["groups"]["A"]["members"]), set(case["groups"]["B"]["members"])
    assert a & b == {"D2", "D3"} and a - b == {"D1", "P"} and b - a == {"D4", "Q"}
    bad = case["hypothetical_group_A_parity_contrast"]["incorrect"]
    assert bad["group_A_bits"] == "1101" and bad["ones"] == 3 and bad["result"] == "FAIL" and "not a known transmission history" in bad["note"]


def test_c42_every_stored_case_recomputes_and_the_odd_even_principle_holds_for_all_63_patterns():
    case = C4["fixed_cases"]["C4.2"]
    base = _arr(case)
    assert base.is_valid()
    for name, stored in case["error_cases"].items():
        seq, res = base.outcome(stored["flipped_positions"])
        assert seq == stored["received_sequence"], name
        assert {g: v["status"] for g, v in res.items()} == stored["group_results"], name
        assert {g: v["flips"] for g, v in res.items()} == stored["group_flip_counts"], name
    undetected = []
    for n in range(1, 7):
        for flips in itertools.combinations(case["position_order"], n):
            _, res = base.outcome(list(flips))
            assert all((v["status"] == "FAIL") == (v["flips"] % 2 == 1) for v in res.values())
            assert base.detected(list(flips)) == any(v["flips"] % 2 == 1 for v in res.values())
            if not base.detected(list(flips)):
                undetected.append(flips)
    assert len(undetected) == 15 and sum(len(f) == 3 for f in undetected) == 8   # three-flip: 8 of 20 escape, so neither "always" nor "never"
    f_case, g_case = case["error_cases"]["case_F_D1_D2_D4"], case["error_cases"]["case_G_D1_D2_D3"]
    assert not base.detected(f_case["flipped_positions"]) and base.detected(g_case["flipped_positions"])


def test_c43_target_candidates_reverse_target_and_transfer_are_correct():
    base, cand_a, cand_b, xy = _all_systems()
    c3 = C4["fixed_cases"]["C4.3"]
    assert cand_a.is_valid() and cand_b.is_valid() and xy.is_valid()
    target = c3["specified_target"]["flipped_positions"]
    assert target == ["D2", "D3"] and not base.detected(target)
    assert cand_a.detected(target) and not cand_b.detected(target)
    alt = c3["additional_check_alternatives"]
    for key, system in (("candidate_A", cand_a), ("candidate_B", cand_b)):
        seq, res = system.outcome(target)
        assert seq == alt[key]["target_received_sequence"]
        assert {g: v["status"] for g, v in res.items()} == alt[key]["target_group_results"]
        assert res["C"]["flips"] == alt[key]["new_group_target_flip_count"]
    # the added-group criterion taught in C4.3: it fails for the change exactly when it holds an odd number of the flipped positions
    for key, system in (("candidate_A", cand_a), ("candidate_B", cand_b)):
        members = set(alt[key]["added_group_members"])
        assert (len(members & set(target)) % 2 == 1) == system.detected(target)
    rev = c3["reverse_target"]
    assert set(rev["flipped_positions"]) <= set(c3["position_order"])            # only positions that exist in BOTH designs
    assert not base.detected(rev["flipped_positions"])                           # a genuinely previously-undetected pattern (O04)
    for key, system in (("candidate_A", cand_a), ("candidate_B", cand_b)):
        seq, res = system.outcome(rev["flipped_positions"])
        assert seq == rev[key]["received_sequence"]
        assert {g: v["status"] for g, v in res.items()} == rev[key]["group_results"]
        assert {g: v["flips"] for g, v in res.items()} == rev[key]["group_flip_counts"]
    assert not cand_a.detected(rev["flipped_positions"]) and cand_b.detected(rev["flipped_positions"])
    shared = [f for n in range(1, 7) for f in itertools.combinations(c3["position_order"], n)]
    only_a = [f for f in shared if cand_a.detected(list(f)) and not cand_b.detected(list(f))]
    only_b = [f for f in shared if cand_b.detected(list(f)) and not cand_a.detected(list(f))]
    assert only_a and only_b                                                      # neither design dominates: the lesson's central evidence claim
    t = c3["transfer_arrangement"]
    for stored in t["cases"].values():
        seq, res = xy.outcome(stored["flipped_positions"])
        assert seq == stored["received_sequence"] and {g: v["status"] for g, v in res.items()} == stored["group_results"]
        assert {g: v["flips"] for g, v in res.items()} == stored["group_flip_counts"]
    assert xy.detected(["X1"]) and not xy.detected(["X1", "T"])


def test_teaching_sequences_never_coincide_with_an_assessment_arrangement():
    teaching = {s for s in re.findall(r"\b[01]{6,7}\b", json.dumps(C4["fixed_cases"]))}
    bank = json.loads(Path("studies/networks_error_detection_parity_f1/v0.5/11_FIXED_ASSESSMENTS/C4.json").read_text(encoding="utf-8"))
    sent = set()
    for st in bank["sets"].values():
        for q in st["public"]["mcqs"] + [st["public"]["subjective"]]:
            if q.get("arrangement"):
                sent.add(q["arrangement"]["sent_sequence"])
    assert sent and not (teaching & sent)


def test_every_quoted_frame_and_group_reading_in_every_script_is_a_real_value():
    base, cand_a, cand_b, xy = _all_systems()
    readings, frames = set(), set()
    for system in (base, cand_a, cand_b, xy):
        for n in range(0, len(system.order) + 1):
            for flips in itertools.combinations(system.order, n):
                seq, res = system.outcome(list(flips))
                frames.add(seq)
                for v in res.values():
                    readings.add(v["reading"]); readings.add(", ".join(v["reading"]))
    for m in _moves():
        text = " ".join((m["exact_delivery"], m["completion_evidence"], m["source_instructional_action"]))
        assert set(re.findall(r"\b[01]{6,7}\b", text)) <= frames, m["id"]
        said = re.findall(r"\breads? ((?:[01], ){1,5}[01]|[01]{3,5})\b", text)
        assert set(said) <= readings, (m["id"], set(said) - readings)


# ============================================================================== 3. P2 extraction and structural leakage
def _parts(delivery):
    pre, rest = delivery.split("ASK ONCE:", 1)
    question, rest = re.split(r"\bHINT IF NEEDED:|\bEXPLAIN AFTER RESPONSE:", rest, maxsplit=1)[0], rest
    post = rest.split("EXPLAIN AFTER RESPONSE:", 1)[1]
    return pre, question, post


ANSWER_VOCABULARY = {"pass", "passes", "fail", "fails", "detected", "undetected", "caught", "missed", "odd", "even", "both", "neither", "none"}


def _tokens(text):
    return set(re.findall(r"[a-z]+|[01]{3,7}", text.lower()))


@pytest.mark.parametrize("move", [m for m in _moves() if m["id"].split("-")[1] == "P2"], ids=lambda m: m["id"])
def test_p2_question_extracts_cleanly_and_introduces_no_answer_information(move):
    text = move["exact_delivery"]
    assert text.count("ASK ONCE:") == 1 and text.index("ASK ONCE:") < text.index("EXPLAIN AFTER RESPONSE:")
    extracted = prompts.guided_question(move)
    assert extracted.endswith("?") and extracted.count("?") == 1 and 8 <= len(extracted.split()) <= 45
    assert not re.match(r"(?i)(is|are|does|do|can|must|will|would|could|should)\b", extracted)       # not a bare yes/no stem
    pre, question, post = _parts(text)
    answer_tokens = ((_tokens(post) & (ANSWER_VOCABULARY | set(re.findall(r"[01]{3,7}", post)))) - _tokens(pre))
    leaked = _tokens(question) & answer_tokens
    assert not leaked, f"the question itself introduces answer information: {leaked}"
    # nothing answer-bearing is stated before the learner can respond, other than what the setup itself established
    assert "EXPLAIN AFTER RESPONSE" not in pre


# ============================================================================== 4. Tutor / Judge consistency and scoping
@pytest.mark.parametrize("move", _moves(), ids=lambda m: m["id"])
def test_tutor_and_judge_receive_the_same_move_card_and_never_the_script(move):
    sid, ped, idx = move["id"].split("-")[0], move["id"].split("-")[1], int(move["id"][-2:]) - 1
    inst = instance(sid, ped)
    tutor = prompts.tutor_prompt(SimpleNamespace(), {}, [], None, inst, move, idx)
    judge = prompts.judge_prompt(SimpleNamespace(), {}, [], inst, move, idx, idx == 4, {})
    full_card = prompts._card(move)
    tutor_card = isolation4.question_stage_card(move, full_card) if ped == "P2" else full_card      # P2 question stage: neutral requirement for the Tutor only
    dump = lambda c: json.dumps(c, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    assert dump(tutor_card) in tutor and dump(full_card) in judge                                  # the Judge ALWAYS receives the full requirement
    if ped != "P2":
        assert dump(full_card) in tutor
    assert "exact_delivery" not in tutor and "exact_delivery" not in judge
    facts = prompts._selected_facts(move)
    available = set(re.findall(r"\b[01]{6,7}\b", json.dumps(facts)))
    quoted = set(re.findall(r"\b[01]{6,7}\b", " ".join((move["exact_delivery"], move["completion_evidence"], move["source_instructional_action"]))))
    assert quoted <= available, f"{move['id']} quotes frames absent from its scoped facts: {sorted(quoted - available)}"


@pytest.mark.parametrize("ped", PEDS)
def test_scoped_cases_do_not_leak_later_moves(ped):
    c42, c43 = SUBS["C4.2"]["moves_by_pedagogy"][ped], SUBS["C4.3"]["moves_by_pedagogy"][ped]
    for number, expected in C42_CASES.items():
        assert set(prompts._selected_facts(c42[number - 1]).get("error_cases", {})) == expected
    for i, move in enumerate(c43, 1):
        facts = prompts._selected_facts(move)
        assert ("reverse_target" in facts) == (i == 4)                          # the counterexample is available to M04 only
        assert ("transfer_arrangement" in facts) == (i == 5)
        if i == 2:
            assert set(facts["additional_check_alternatives"]) == {"candidate_A"}
    for move in SUBS["C4.1"]["moves_by_pedagogy"][ped][:1]:
        assert "error_cases" not in prompts._selected_facts(move)
    c41_m2 = prompts._selected_facts(SUBS["C4.1"]["moves_by_pedagogy"][ped][1])
    assert set(c41_m2["groups"]) == {"A"} and "Q" not in c41_m2["position_order"]    # Group B / Q are not previewed in C4.1-M02


def test_c1_c3_contract_files_are_unchanged():
    for name, sha in FILE_PINS.items():
        assert hashlib.sha256((STUDIES / name).read_bytes()).hexdigest() == sha, f"{name} changed: re-pin deliberately if intended"


def test_c4_guards_and_pre_existing_fixed_cases_are_unchanged_and_changes_are_only_additive():
    f = C4["fixed_cases"]
    assert _canon(C4["shared_guards"]) == C4_PINS["guards"]
    assert _canon(f["C4.1"]) == C4_PINS["C4.1 fixed case"]
    c42 = f["C4.2"]
    original = {**c42, "error_cases": {k: v for k, v in c42["error_cases"].items() if k not in ADDITIVE_CASES["C4.2"]}}
    assert _canon(original) == C4_PINS["C4.2 fixed case, six original error cases"]
    assert set(c42["error_cases"]) - set(original["error_cases"]) == ADDITIVE_CASES["C4.2"]
    c43 = f["C4.3"]
    assert _canon({k: v for k, v in c43.items() if k not in ADDITIVE_CASES["C4.3"]}) == C4_PINS["C4.3 fixed case, keys that pre-date reverse_target"]


# ============================================================================== 5. scope vocabulary and claims
def test_no_out_of_scope_material_and_no_universal_detection_claim_is_asserted():
    corpus = " ".join(m["exact_delivery"] for m in _moves())
    for term in (r"\bCRC\b", r"\bHamming\b", r"\bmatri(x|ces)\b", r"linear algebra", r"coding theory", r"\bsyndrome\b", r"\bchecksum\b"):
        assert not re.search(term, corpus, re.I), term
    # a universal statement may appear only as a claim being refuted (quoted) or explicitly negated
    for m in _moves():
        for sentence in re.split(r"(?<=[.!?])\s+", m["exact_delivery"]):
            if re.search(r"\b(always|every|all) (?:change|error|two-flip|three-flip)s? (?:is|are|will be|gets?) (?:caught|detected|missed|undetected)", sentence, re.I):
                assert re.search(r"false|not warranted|not justified|unjustified|claim|says", sentence, re.I), (m["id"], sentence)


def test_c41_makes_no_detection_claim_and_keeps_construction_mistakes_separate_from_transmission_errors():
    for ped in PEDS:
        for m in SUBS["C4.1"]["moves_by_pedagogy"][ped]:
            text = m["exact_delivery"]
            assert not re.search(r"\b(flipped|corrupt\w*|undetected|error pattern)\b", text, re.I), m["id"]
        m2 = SUBS["C4.1"]["moves_by_pedagogy"][ped][1]
        assert re.search(r"construction mistake|built the group wrongly|wrongly built|mistake in building", m2["exact_delivery"]) and "transmission error" in m2["exact_delivery"]


# ============================================================================== 6. visual inventory
ENV = Environment(loader=FileSystemLoader("src/solo_harness/templates"), undefined=StrictUndefined)
TEMPLATE = ENV.get_template("partials/session/controlled_c11_visual.html")


def test_every_referenced_visual_mode_has_a_spec_and_nothing_is_specified_but_unrendered():
    for sid, sub in SUBS.items():
        specs = sub["visual_mode_specs"]
        referenced = {m["visual"]["mode"] for p in PEDS for m in sub["moves_by_pedagogy"][p] if m["visual"]}
        assert referenced <= set(specs), (sid, referenced - set(specs))
        assert set(specs) - referenced == SUPERSEDED[sid], (sid, set(specs) - referenced)    # no spec-only visual remains
        assert RENDERED_NEW[sid] <= referenced
        for mode in RENDERED_NEW[sid]:
            assert specs[mode]["status"].startswith("RENDERED") and "SPECIFIED_NOT_RENDERED" not in specs[mode]["status"]
        for mode in SUPERSEDED[sid]:
            assert specs[mode]["status"].startswith("SUPERSEDED")
        assert all({"component", "description"} <= set(v) for v in specs.values())


def test_every_referenced_visual_renders_and_guided_visuals_conceal_answers_until_the_response():
    for sid, sub in SUBS.items():
        for ped in PEDS:
            for m in sub["moves_by_pedagogy"][ped]:
                if not m["visual"]:
                    continue
                prompt = TEMPLATE.render(item={"visual": visual_descriptor(m, instance(sid, ped), "prompt")})
                complete = TEMPLATE.render(item={"visual": visual_descriptor(m, instance(sid, ped), "complete")})
                assert "data-unified-visual=" in prompt and "<script" not in complete
                if ped == "P2":
                    assert prompt != complete, m["id"]            # every guided visual conceals something until the response


def test_c42_p2_prompt_stage_visuals_do_not_reveal_group_results():
    for number in (2, 3):
        m = SUBS["C4.2"]["moves_by_pedagogy"]["P2"][number - 1]
        html = TEMPLATE.render(item={"visual": visual_descriptor(m, instance("C4.2", "P2"), "prompt")})
        assert not re.search(r"chip-(pass|fail)|verdict-(un)?detected", html), m["id"]


# ================================================================================ Prompt 8: C4-only concise Tutor formatting override
def _c4_rules(move_id):
    from types import SimpleNamespace
    from solo_harness.runtime.controlled_executor import contract as unified, instance
    from solo_harness.runtime.controlled_unified_prompts import tutor_prompt
    sub, ped, _ = move_id.split("-")
    block = unified("C4")["subsections"][sub]["moves_by_pedagogy"][ped]
    i = next(k for k, m in enumerate(block) if m["id"] == move_id)
    return tutor_prompt(SimpleNamespace(), {}, [], None, instance(sub, ped, None), block[i], i).split("\n[ACTIVE_MOVE_CONTEXT]\n", 1)[0]


def test_c4_formatting_override_is_concise_pedagogy_specific_and_has_no_blanket_takeaway():
    for ped, band in (("P1", "120-180"), ("P2", "60-120"), ("P3", "120-180")):
        rules = _c4_rules(f"C4.1-{ped}-M01")
        assert "(concise delivery)" in rules and f"about {band} words" in rules and "under 30 words" in rules
        assert "Bold selectively" in rules and "Do not add a Key Takeaway" in rules
        assert "Conclude every move" not in rules and "Crisp Hook" not in rules and "Bold bit positions" not in rules   # the verbose block is gone
        assert "Keep every calculation" in rules and "Shorten the wording, never the mathematics" in rules              # substance preserved


def test_c1_to_c3_formatting_is_unchanged_by_the_c4_override():
    from types import SimpleNamespace
    from solo_harness.runtime.controlled_executor import contract as unified, instance, LEGACY_CONTRACT_ID
    from solo_harness.runtime.controlled_unified_prompts import tutor_prompt
    for section in ("C2", "C3"):
        legacy = LEGACY_CONTRACT_ID.get(section)
        for sub, block in unified(section, legacy)["subsections"].items():
            for ped in ("P1", "P2", "P3"):
                move = {**block["moves_by_pedagogy"][ped][0], **({"contract_id": legacy} if legacy else {})}
                text = tutor_prompt(SimpleNamespace(), {}, [], None, instance(sub, ped, legacy), move, 0)
                assert "FORMATTING RULES FOR SECTION C4" not in text and "(concise delivery)" not in text


def test_c4_override_leaves_p2_isolation_and_all_45_scripts_intact():
    from solo_harness.runtime import c4_answer_isolation as isolation4
    assert "do not add a summary, conclusion or Key Takeaway" in isolation4.SUFFIX.lower().replace("  ", " ") or "Key Takeaway" in isolation4.SUFFIX
    assert sum(len(m) for s in C4["subsections"].values() for m in s["moves_by_pedagogy"].values()) == 45
