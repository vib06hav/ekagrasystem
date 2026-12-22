"""C3 V1.7 REVIEW CANDIDATE: MCQ key verification by brute force, option-cue checks, rule R2 (mechanism-aware) scoring and its
backend validation, and isolation of the V1.6 / C1 / C2 banks. Scripted Judge only: no provider or model is ever called.
V1.7 is not human-approved and the Judge is not calibrated. The tests need the private V1.7 bank (skipped when not installed)."""
import copy
import hashlib
import importlib.util
import itertools
import json
import re
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from test_count_driven_c1_c2 import JudgeLLM, env, frozen, full_post, launch, make_bank, post, evaluation   # noqa: F401  (env is a fixture)

from sqlalchemy import select

from solo_harness.db.models import LLMCall
from solo_harness.runtime import c3_contract_judge as c3
from solo_harness.runtime import count_driven_assessment as cd

ROOT = Path(__file__).resolve().parents[1]
DEV = ROOT / "local-artifacts" / "c3_content_development"
V17_NAME = "EKAGRAAI_C3_ASSESSMENT_BANK_A_B_C_V1.7_4MCQ_1SUB_REVIEW_CANDIDATE.json"
V16_NAME = "EKAGRAAI_C3_ASSESSMENT_BANK_A_B_C_V1.6_4MCQ_1SUB_REVIEW_CANDIDATE.json"
V17_FILE = DEV / "v1_7" / V17_NAME
V16_FILE = DEV / "v1_6" / V16_NAME
V16_SHA = "693a23bc3b473099794ec2648322170a4e1251e630fdf5635d8e7d23f7353285"
needs_v17 = pytest.mark.skipif(not V17_FILE.is_file(), reason="private C3 V1.7 bank is not installed")
ROWS, COLS = (1, 2, 3), (1, 2, 3, 4)
CELLS = [(r, c) for r in ROWS for c in COLS]
SUBSETS = [frozenset(s) for n in range(13) for s in itertools.combinations(CELLS, n)]
KEYS = {"A": "BAD", "B": "DBC", "C": "ACB"}            # MCQ1, MCQ3, MCQ4 key letters (unchanged from V1.6)


def odd_lines(s):
    return ([r for r in ROWS if sum(1 for a, _ in s if a == r) % 2], [c for c in COLS if sum(1 for _, b in s if b == c) % 2])


@pytest.fixture(scope="module")
def bank():
    return json.loads(V17_FILE.read_bytes())


@pytest.fixture
def bank_dir(tmp_path):
    d = tmp_path / "banks"; d.mkdir()
    for section in ("C1", "C2"):
        (d / f"EKAGRAAI_{section}_ASSESSMENT_BANK_A_B_C_TEST_CONTENT_CANDIDATE.json").write_text(json.dumps(make_bank(section)))
    if V17_FILE.is_file():
        shutil.copyfile(V17_FILE, d / V17_NAME)
    return d


# ===================================================================================================== MCQ keys: brute force
def _mcq(bank, sid, i): return bank["sets"][sid]["public"]["mcqs"][i], bank["sets"][sid]["private"]["mcqs"][i]


def _nums(text): return [int(x) for x in re.findall(r"\d", text)]


def wholly_true_options(bank, sid, i):
    """The options whose every claim holds in every consistent history, from the PUBLIC text only (independent of the builder)."""
    pub, _ = _mcq(bank, sid, i); stem = pub["stem"]; texts = {o["id"]: o["text"] for o in pub["options"]}; out = []
    if i == 0:                                                         # MCQ1: failed rows only
        rows = _nums(re.search(r"Failed rows: ([R\d, ]+)\. Failed columns: none", stem).group(1))
        hist = [s for s in SUBSETS if odd_lines(s) == (rows, [])]; assert len(hist) == 64
        claims = {"at least two": lambda h: len(h) >= 2, "exactly two": lambda h: len(h) == 2,
                  "every failed row has a flipped bit": lambda h: all(any(a == f for a, _ in h) for f in rows),
                  "every flipped bit lies in a failed row": lambda h: all(a in rows for a, _ in h)}
        for L, t in texts.items():
            used = [k for k in claims if k in t.lower()]; assert len(used) == 2, t
            out += [L] if all(claims[k](h) for k in used for h in hist) else []
    elif i == 2:                                                       # MCQ3: three proposed histories
        m = re.search(r"Failed rows: ([R\d, ]+)\. Failed columns: ([C\d, ]+)\.", stem); rows, cols = _nums(m.group(1)), _nums(m.group(2))
        named = {lab: frozenset((int(a[1]), int(a[3])) for a in re.findall(r"R\dC\d", line)) for lab, line in re.findall(r"History ([XYZ]): ([^\n]+)", stem)}
        fit = sorted(lab for lab, s in named.items() if odd_lines(s) == (rows, cols))
        for L, t in texts.items():
            pair = sorted(re.search(r"Histories ([XYZ]) and ([XYZ]) are valid", t).groups())
            ok = pair == fit
            if "cannot tell" in t: ok = ok and len(fit) >= 2
            else:
                lab = re.search(r"History ([XYZ]) is the one that happened", t).group(1); ok = ok and fit == [lab]
            out += [L] if ok else []
    else:                                                              # MCQ4: exactly three flips
        m = re.search(r"Failed rows: R(\d)\. Failed columns: C(\d)\.", stem); r, c = int(m.group(1)), int(m.group(2))
        hist = [s for s in SUBSETS if len(s) == 3 and odd_lines(s) == ([r], [c])]
        for L, t in texts.items():
            first = all((r, c) in h for h in hist) if "flipped," in t else all((r, c) not in h for h in hist)
            second = len(hist) > 1 if "several sets" in t else len(hist) == 1
            out += [L] if first and second else []
    return out


@needs_v17
@pytest.mark.parametrize("sid", "ABC")
@pytest.mark.parametrize("i", (0, 2, 3))
def test_each_revised_mcq_has_exactly_one_wholly_true_option_and_it_is_the_recorded_key(bank, sid, i):
    pub, prv = _mcq(bank, sid, i)
    assert wholly_true_options(bank, sid, i) == [prv["correct_option_id"]] == [KEYS[sid][{0: 0, 2: 1, 3: 2}[i]]]
    assert prv["correct_answer"] == next(o["text"] for o in pub["options"] if o["id"] == prv["correct_option_id"])
    assert [o["id"] for o in pub["options"]] == list("ABCD") and len({o["text"] for o in pub["options"]}) == 4


@needs_v17
@pytest.mark.parametrize("sid", "ABC")
def test_every_distractor_is_false_for_a_reason_of_its_own_and_the_oracle_agrees(bank, sid):
    for i in (0, 2, 3):
        _, prv = _mcq(bank, sid, i); checks = prv["oracle"]["option_checks"]
        assert [L for L, v in checks.items() if v["wholly_true"]] == [prv["correct_option_id"]]
        assert set(prv["option_feedback"]) == set("ABCD") and prv["oracle"]["wording_version"] == "V1.7_factorial"
        assert sum(1 for v in checks.values() if v["wholly_true"]) == 1


PRE = DEV / "v1_7" / "pre_clarity" / V17_NAME


@needs_v17
@pytest.mark.skipif(not V16_FILE.is_file(), reason="V1.6 bank is not installed")
def test_key_letters_cases_and_mcq2_options_are_unchanged_from_v16():
    old, new = json.loads(V16_FILE.read_bytes()), json.loads(V17_FILE.read_bytes())
    for sid in "ABC":
        assert old["sets"][sid]["public"]["mcqs"][1]["options"] == new["sets"][sid]["public"]["mcqs"][1]["options"]
        assert old["sets"][sid]["private"]["mcqs"][1] == new["sets"][sid]["private"]["mcqs"][1]
        for i in range(4):
            assert old["sets"][sid]["private"]["mcqs"][i]["correct_option_id"] == new["sets"][sid]["private"]["mcqs"][i]["correct_option_id"]
        assert old["sets"][sid]["private"]["subjectives_resolved"][0]["case"] == new["sets"][sid]["private"]["subjectives_resolved"][0]["case"]


def _mathematical_tokens(text):
    return sorted(re.findall(r"R\dC\d|\b[01]{4} / [01]{4} / [01]{4}\b|\b[RC]\d\b", text))


@needs_v17
@pytest.mark.skipif(not PRE.is_file(), reason="pre-clarity V1.7 bank is not installed")
def test_the_clarity_revision_changed_wording_only_never_mathematics_keys_contract_or_fixtures():
    """The learner-facing clarity revision may change sentences, not grids, failed checks, flip coordinates, histories, keys, oracle, contract, scoring or fixtures."""
    old, new = json.loads(PRE.read_bytes()), json.loads(V17_FILE.read_bytes())
    for sid in "ABC":
        po, pn = old["sets"][sid]["public"], new["sets"][sid]["public"]
        for i in range(4):
            assert _mathematical_tokens(po["mcqs"][i]["stem"]) == _mathematical_tokens(pn["mcqs"][i]["stem"]), (sid, i)     # every grid, cell and check name survives
            assert [o["id"] for o in po["mcqs"][i]["options"]] == [o["id"] for o in pn["mcqs"][i]["options"]]
            assert [_mathematical_tokens(o["text"]) for o in po["mcqs"][i]["options"]] == [_mathematical_tokens(o["text"]) for o in pn["mcqs"][i]["options"]]
            ro, rn = old["sets"][sid]["private"]["mcqs"][i], new["sets"][sid]["private"]["mcqs"][i]
            assert {k: v for k, v in ro.items() if k not in ("correct_answer",)} == {k: v for k, v in rn.items() if k not in ("correct_answer",)}
        for i in (1, 3):
            assert po["mcqs"][i]["options"] == pn["mcqs"][i]["options"]                                                      # MCQ2 and MCQ4 options keep their wording
        assert _mathematical_tokens(po["subjectives"][0]["prompt"]) == _mathematical_tokens(pn["subjectives"][0]["prompt"])
        assert old["sets"][sid]["private"]["subjectives_resolved"] == new["sets"][sid]["private"]["subjectives_resolved"]    # case, R2 contract, fixtures: byte-identical
        assert old["sets"][sid]["scientific_review"] == new["sets"][sid]["scientific_review"]
    assert old["scoring"] == new["scoring"] and old["blueprint"] == new["blueprint"] and old["randomization"] == new["randomization"]
    assert new["revision_history"][-1]["version"] == "1.7-c3-learner-clarity" and new["revision_history"][:-1] == old["revision_history"]


@needs_v17
def test_no_option_cue_in_the_revised_mcqs_singles_out_the_key_and_hedging_appears_in_distractors(bank):
    path = DEV / "v1_7" / "scripts" / "mcq_cues.py"
    if not path.is_file(): pytest.skip("cue battery not installed")
    spec = importlib.util.spec_from_file_location("mcq_cues_v17", path); cues = importlib.util.module_from_spec(spec); spec.loader.exec_module(cues)
    cues.HEDGE = cues.HEDGE + ("at least", "one or more", "several", "cannot tell", "do not settle", "or more", "can't")
    for sid in "ABC":
        for i in (0, 2, 3):
            pub, prv = _mcq(bank, sid, i); texts = {o["id"]: o["text"] for o in pub["options"]}; key = prv["correct_option_id"]
            H, _, _ = cues.battery(texts, pub["stem"])
            assert [h for h, sel in H.items() if sel == {key}] == [], (sid, i)
            hedged = [L for L, t in texts.items() if any(h in t.lower() for h in ("at least", "cannot tell", "several"))]
            assert len(hedged) == 2 and any(L != key for L in hedged), (sid, i, hedged)        # the hedge cue is not a key marker
            lengths = [len(t) for t in texts.values()]; assert max(lengths) / min(lengths) < 1.2


# ===================================================================================================== bank / contract structure
@needs_v17
def test_v17_is_a_separate_candidate_and_v16_and_c1_c2_banks_are_untouched():
    assert V17_FILE != V16_FILE and hashlib.sha256(V17_FILE.read_bytes()).hexdigest() != V16_SHA
    if V16_FILE.is_file(): assert hashlib.sha256(V16_FILE.read_bytes()).hexdigest() == V16_SHA
    manifest = {}
    for line in (ROOT / "assessment" / "count_driven_banks.sha256").read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            digest, name = line.split(None, 1); manifest[name.strip().lstrip("*")] = digest
    live = ROOT / "local-artifacts" / "assessment_banks"
    for name, digest in manifest.items():
        if (live / name).is_file(): assert hashlib.sha256((live / name).read_bytes()).hexdigest() == digest, name
    # the dev manifest pins V1.7 (V1.6 is backed up outside the active directory); exactly one C3 bank is active
    assert V17_NAME in manifest and V16_NAME not in manifest and manifest[V17_NAME] == hashlib.sha256(V17_FILE.read_bytes()).hexdigest()
    if live.is_dir(): assert sorted(p.name for p in live.glob("EKAGRAAI_C3_*REVIEW_CANDIDATE*.json")) == [V17_NAME]


@needs_v17
def test_v17_is_a_valid_c3_bank_with_rule_r2_and_the_gate_stays_proposed_and_inactive(bank):
    cd.validate_or_raise(bank, "C3")
    assert bank["bank_version"] == "C3_BANK_V1_7_4PLUS1" and bank["status"] == "CONTENT_CANDIDATE_PENDING_INDEPENDENT_HUMAN_APPROVAL"
    gate = bank["scoring"]["proposed_gate"]
    assert gate["status"] == "PROPOSED_NOT_CONFIRMED" and "INACTIVE" in gate["note"] and "mcq_correct_minimum" in gate
    for sid in "ABC":
        sub = bank["sets"][sid]["private"]["subjectives_resolved"][0]; k = sub["contract"]
        assert k["scoring_rule"]["id"] == "R2" and k["scoring_rule"]["formula"] == c3.SCORING_FORMULA_R2 and c3.check_item(k, sub["case"]) == []
        assert {"M", "A", "N"} <= set(k["element_scoring_anchors"]) and k["scoring_rule"]["owner_decided"] is False
        prompt = bank["sets"][sid]["public"]["subjectives"][0]["prompt"]
        assert [prompt.count(f"Part {n} - ") for n in (1, 2, 3, 4)] == [1, 1, 1, 1] and prompt.count("Part 4 - Explain why") == 1


@needs_v17
def test_offline_material_stays_out_of_the_judge_facing_contract_and_case(bank):
    for sid in "ABC":
        sub = bank["sets"][sid]["private"]["subjectives_resolved"][0]
        assert c3._offline_paths(sub["contract"]) == [] and c3._offline_paths(sub["case"]) == []
        assert {"offline_test_fixtures", "offline_calibration_examples", "developer_reference"} <= set(sub)


# ===================================================================================================== R2 scoring: learner responses
def _ctx(bank, sid, fixture):
    sub = bank["sets"][sid]["private"]["subjectives_resolved"][0]
    return sub["case"], {"rule": "R2", "response": fixture["response_text"], "prompt": bank["sets"][sid]["public"]["subjectives"][0]["prompt"]}


def _judge(bank, sid, fixture, mutate=None):
    case, ctx = _ctx(bank, sid, fixture); data = copy.deepcopy(fixture["intended_judgment"])
    if mutate: mutate(data)
    return c3.validate_judgment(c3.V05C3ContractJudgment.model_validate(data), case, ctx)


def _fx(bank, sid, n): return next(f for f in bank["sets"][sid]["private"]["subjectives_resolved"][0]["offline_test_fixtures"] if f["id"] == f"{sid}-F{n:02d}")


@needs_v17
@pytest.mark.parametrize("sid", "ABC")
def test_every_fixture_is_accepted_by_the_backend_and_gets_its_intended_score(bank, sid):
    for f in bank["sets"][sid]["private"]["subjectives_resolved"][0]["offline_test_fixtures"]:
        problems, score = _judge(bank, sid, f)
        assert problems == [] and score == f["intended_score"], (f["id"], problems, score)
        if f["intended_score"] is not None:       # the quoted evidence really is in the response (the backend checks this too)
            m = f["intended_judgment"]["mechanism"]
            for part in ("toggle", "cancel"):
                if m[part]["decision"] == "satisfied": assert c3._tokens(m[part]["quote"]) in c3._tokens(f["response_text"])


@needs_v17
@pytest.mark.parametrize("sid", "ABC")
def test_the_five_required_learner_profiles_are_scored_differently(bank, sid):
    got = {name: _judge(bank, sid, _fx(bank, sid, n))[1] for name, n in
           (("memorised_template_without_mechanism", 2), ("mechanism_without_cell_names", 3), ("genuine_relational", 1), ("superficially_plausible_but_wrong", 4), ("minor_cell_typo", 5))}
    assert got == {"memorised_template_without_mechanism": 1, "mechanism_without_cell_names": 2, "genuine_relational": 2,
                   "superficially_plausible_but_wrong": 0, "minor_cell_typo": 2}
    assert len(set(got.values())) == 3
    template = _fx(bank, sid, 2)["intended_judgment"]["elements"]
    assert template["E1"]["decision"] == "satisfied" and template["E2"]["decision"] == "satisfied" and template["E3a"]["decision"] == "satisfied"   # a perfect template still caps at 1
    assert _fx(bank, sid, 3)["intended_judgment"]["elements"]["E1"]["cells_read"] == []                                                          # full credit with no cell names
    assert _judge(bank, sid, _fx(bank, sid, 6))[1] == 1 and _judge(bank, sid, _fx(bank, sid, 8))[1] == 1                                         # keywords / copied question
    assert _judge(bank, sid, _fx(bank, sid, 11))[1] is None                                                                                      # contradiction is a hold


@needs_v17
def test_scores_follow_the_documented_rule_for_every_flag_combination():
    for e1, e2, e3a, e3b, m, a, n in itertools.product((False, True), repeat=7):
        want = 2 if (m and a and e3a and e3b and n) else 1 if (e1 or e2 or m) else 0
        assert c3.score_r2(e1, e2, e3a, e3b, m, a, n) == want
    assert c3.score_r2(True, True, True, True, False, False, True) == 1         # perfect cell lists and Part 1 and a conclusion, no mechanism
    assert c3.score_r2(False, False, True, True, False, True, True) == 0        # Part 1 and application alone never score


# ===================================================================================================== R2: backend is authoritative
@needs_v17
@pytest.mark.parametrize("name,mutate,expect", [
    ("toggle quote not in the response", lambda d: d["mechanism"]["toggle"].update(quote="One flipped bit changes exactly the checks that the learner never wrote anywhere."), "not found verbatim"),
    ("quote too short", lambda d: d["mechanism"]["toggle"].update(quote="One flipped bit changes"), "shorter than"),
    ("toggle and cancel are the same passage", lambda d: d["mechanism"]["cancel"].update(quote=d["mechanism"]["toggle"]["quote"]), "two different statements"),
    ("score does not follow the elements", lambda d: d.update(subjective_points=1), "score does not follow"),
    ("explained claimed with no quotes", lambda d: d["mechanism"].update(toggle={"decision": "not_satisfied", "quote": ""}), "disagrees"),
    ("applied claimed with wrong counts", lambda d: d["mechanism"].update(applied=[{"line": "R1", "flip_count": 2, "outcome": "fails", "about": "observed_checks", "quote": "R1 holds 1 flip so it fails"}]), "applied_decision disagrees"),
    ("applied count contradicts the learner's own cells", lambda d: d["mechanism"].update(applied=[{"line": "R1", "flip_count": 3, "outcome": "fails", "about": "part2_example", "quote": "R1 holds 1 flip so it fails"}, {"line": "R2", "flip_count": 4, "outcome": "passes", "about": "part2_example", "quote": "R2 holds 2 flips so it passes"}]), "applied_decision disagrees"),
    ("mechanism section missing", lambda d: d.update(mechanism=None), "requires mechanism"),
    ("number conclusion missing", lambda d: d.update(number_conclusion=None), "requires mechanism"),
    ("exactly one accepted as the conclusion", lambda d: d["number_conclusion"].update(stance="exactly_one"), "stance is not a correct"),
    ("an unreadable E1 not held", lambda d: d["elements"]["E1"].update(cells_read=["R12", "R1C3"], cell_reading="unreadable"), "must be held"),
])
def test_backend_rejects_judge_output_that_the_learner_response_does_not_support(bank, name, mutate, expect):
    problems, _ = _judge(bank, "A", _fx(bank, "A", 1), mutate)
    assert any(expect in p for p in problems), (name, problems)


@needs_v17
def test_quotes_must_be_the_learners_own_words_not_the_question_and_not_a_list_of_terms(bank):
    f = _fx(bank, "A", 1); prompt = bank["sets"]["A"]["public"]["subjectives"][0]["prompt"]; resp = f["response_text"]
    assert c3.quote_problem("One flipped bit changes the check of its own row and the check of its own column, and no other check.", resp, prompt) is None
    assert "question" in c3.quote_problem("What does one flipped bit do to the check of its own row and the check of its own column", prompt + " the learner's own", prompt)
    assert "list of terms" in c3.quote_problem("parity row column flip even odd cancel toggle check", "parity row column flip even odd cancel toggle check", "x")
    assert "verbatim" in c3.quote_problem("A flipped bit changes only the checks of its row and column always", resp, prompt)
    assert c3.quote_problem("ONE flipped bit, changes the check of its OWN row and the check of its own column and no other check", resp, prompt) is None     # case, punctuation, spacing


@needs_v17
def test_a_judge_that_accepts_the_question_text_as_the_learners_mechanism_is_rejected_by_the_backend(bank):
    f = _fx(bank, "A", 8); copied = "What does one flipped bit do to the check of its own row and the check of its own column?"
    problems, _ = _judge(bank, "A", f, lambda d: d["mechanism"]["toggle"].update(decision="satisfied", quote=copied))
    assert any("copied from the question" in p for p in problems)


@needs_v17
def test_a_wrong_claim_is_not_verified_but_a_slip_in_one_cell_name_does_not_erase_the_other_claims(bank):
    case, _ = _ctx(bank, "A", _fx(bank, "A", 1))
    mk = lambda line, n, o, about: c3.AppliedLine(line=line, flip_count=n, outcome=o, about=about, quote="")
    claims = [mk("R1", 1, "fails", "observed_checks"), mk("C2", 1, "fails", "observed_checks"), mk("R2", 2, "passes", "observed_checks"),
              mk("R3", 1, "passes", "observed_checks"), mk("R1", 2, "passes", "observed_checks"), mk("R9", 1, "fails", "observed_checks")]
    good = c3.verified_applied(claims, 1, 2, None, None)
    assert [(g.line, g.flip_count) for g in good] == [("R1", 1), ("C2", 1), ("R2", 2)] and c3.applied_is_shown(good)
    typo_cells = [(1, 3), (4, 2), (2, 3)]
    own = c3.verified_applied([mk("R1", 1, "fails", "part2_example"), mk("R3", 5, "fails", "part2_example")], 1, 2, typo_cells, None)
    assert [(g.line, g.flip_count) for g in own] == [("R1", 1)]
    assert not c3.applied_is_shown(c3.verified_applied([mk("R1", 1, "fails", "observed_checks")], 1, 2, None, None))      # no passing line: not shown


@needs_v17
def test_mechanism_fields_are_rejected_under_rule_r1_and_r1_still_works_without_them(bank):
    f = _fx(bank, "A", 1); case, ctx = _ctx(bank, "A", f)
    out = c3.V05C3ContractJudgment.model_validate(f["intended_judgment"])
    problems, _ = c3.validate_judgment(out, case, dict(ctx, rule="R1"))
    assert any("only valid under rule R2" in p for p in problems)
    legacy = copy.deepcopy(f["intended_judgment"]); legacy["mechanism"] = None; legacy["number_conclusion"] = None; legacy["subjective_points"] = 2
    legacy_out = c3.V05C3ContractJudgment.model_validate(legacy)
    problems, score = c3.validate_judgment(legacy_out, case, None)             # no context: the V1.6 behaviour
    assert problems == [] and score == c3.score_from_elements(True, True, True, True, True) == 2


# ===================================================================================================== end to end through the app
@needs_v17
def test_end_to_end_the_app_verifies_the_judge_quotes_against_the_stored_learner_response(env, bank):
    env.settings.count_driven_optin_sections = "C3"
    f = _fx(bank, "A", 3)
    session = launch(env, "C3", "A"); item = frozen(env, session)
    env.state.llm = JudgeLLM({"SUB1": [f["intended_judgment"]], "SUB2": []})
    response = post(env, full_post(env, item, extra={"sub1_response": "RESP-SUB1 " + f["response_text"]}))
    assert response.status_code == 200
    _, row = evaluation(env, session)
    only = row.judge_findings["items"][0]
    assert (row.status, only["status"], only["points"]) == ("FINALIZED", "SCORED", 2)
    assert only["contract_detail"]["scoring_rule"] == "R2" and only["contract_detail"]["mechanism"] == {"explained": "satisfied", "applied": "satisfied"}
    call = env.db.scalar(select(LLMCall).where(LLMCall.purpose == "JUDGE"))
    assert call.parsed_response["backend"]["scoring_rule"] == "R2" and call.parsed_response["backend"]["validated"] is True
    assert row.passed is None                                                  # no gate, pass policy or progression is introduced
    assert f["response_text"][:40] not in json.dumps(row.judge_findings)


@needs_v17
def test_end_to_end_a_quote_the_learner_never_wrote_is_rejected_and_nothing_is_scored(env, bank):
    env.settings.count_driven_optin_sections = "C3"
    f = _fx(bank, "A", 3); bad = copy.deepcopy(f["intended_judgment"])
    bad["mechanism"]["toggle"]["quote"] = "A single flipped bit always changes exactly one row check and exactly one column check."
    session = launch(env, "C3", "A"); item = frozen(env, session)
    env.state.llm = JudgeLLM({"SUB1": [bad, bad, bad, bad], "SUB2": []})
    response = post(env, full_post(env, item, extra={"sub1_response": "RESP-SUB1 " + f["response_text"]}))
    assert response.status_code == 200
    _, row = evaluation(env, session)
    call = env.db.scalars(select(LLMCall).where(LLMCall.purpose == "JUDGE").order_by(LLMCall.started_at.desc())).first()
    assert call.status == "INVALID_OUTPUT" and call.error_class == "VALIDATION_FAILURE"
    if row is not None:
        assert row.subjective_score is None and all(i["status"] != "SCORED" for i in row.judge_findings["items"])


# ===================================================================================================== adversarial fast-track validation (V1.7)
def _lines(f): return f["intended_judgment"]["mechanism"]["applied"]


@needs_v17
@pytest.mark.parametrize("sid", "ABC")
def test_a_judge_cannot_invent_line_claims_the_learner_never_wrote(bank, sid):
    f = _fx(bank, sid, 2)                                          # template answer: no mechanism, no counts in the response
    donor = _lines(_fx(bank, sid, 1))
    def forge(d):
        d["mechanism"].update(applied=donor, applied_decision="satisfied", toggle={"decision": "satisfied", "quote": _fx(bank, sid, 1)["intended_judgment"]["mechanism"]["toggle"]["quote"]},
                              cancel={"decision": "satisfied", "quote": _fx(bank, sid, 1)["intended_judgment"]["mechanism"]["cancel"]["quote"]}, explained="satisfied")
    problems, _ = _judge(bank, sid, f, forge)
    assert any("rejected" in p or "disagrees" in p for p in problems)           # quotes and lines the learner never wrote are refused
    only_lines = lambda d: d["mechanism"].update(applied=donor, applied_decision="satisfied")
    assert any("applied_decision disagrees" in p for p in _judge(bank, sid, f, only_lines)[0])


@needs_v17
@pytest.mark.parametrize("sid", "ABC")
def test_line_claim_quotes_must_name_the_line_and_the_count(bank, sid):
    f = _fx(bank, sid, 1); r, c = c3.failed_checks(bank["sets"][sid]["private"]["subjectives_resolved"][0]["case"])
    other = f"R{r % 3 + 1}"
    def swap(d):          # a real learner sentence, but about a different line or a different count than the claim reports
        d["mechanism"]["applied"] = [dict(x, quote=f"{other} holds 2 flips so it passes") if x["line"] == f"R{r}" else dict(x, quote=x["quote"].replace("holds 1", "holds 2")) for x in d["mechanism"]["applied"]]
    assert any("applied_decision disagrees" in p for p in _judge(bank, sid, f, swap)[0])
    assert _judge(bank, sid, f)[0] == []


@needs_v17
@pytest.mark.parametrize("sid", "ABC")
def test_adversarial_profiles_never_reach_score_2_without_a_verified_mechanism(bank, sid):
    """Every fixture that a correct Judge would score below 2 stays below 2 when the Judge is pushed to over-credit it."""
    for n in (2, 4, 6, 7, 8, 9, 10, 12):
        f = _fx(bank, sid, n)
        def inflate(d):
            d["subjective_points"] = 2
        problems, score = _judge(bank, sid, f, inflate)
        assert score is not None and score < 2 and any("score does not follow" in p for p in problems), (f["id"], score, problems)
    for n in (1, 3, 5):
        assert _judge(bank, sid, _fx(bank, sid, n))[1] == 2


@needs_v17
def test_keyword_lists_padded_with_connectives_and_paraphrases(bank):
    prompt = bank["sets"]["A"]["public"]["subjectives"][0]["prompt"]; q = lambda t: c3.quote_problem(t, t, prompt)
    assert "list of terms" in q("the row and the column and the flip and the check and the parity and the bit")
    assert "list of terms" in q("parity row column flip even odd cancel toggle check")
    for genuine in ("When a bit flips, the parity of its row and the parity of its column both change, and no other line is touched.",
                    "Flipping two bits in the same row changes that row twice, so it ends up looking untouched.",
                    "each flip toggles exactly one row and one column",
                    "Because every flip hits one row and one column, a rectangle of four flips hits each line twice and nothing fails."):
        assert q(genuine) is None, genuine
