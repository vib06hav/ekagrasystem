"""Contract-driven C3 (4 MCQ + 1 subjective) Judge support: ``fixed_c3_contract_driven``.

Scope and status
----------------
Opt-in only (``COUNT_DRIVEN_OPTIN_SECTIONS=C3``). The legacy ``fixed_c3_relational_causal`` mode, C1/C2 and
C4 never reach this module. The C3 V1.6 bank is a REVIEW CANDIDATE: it is not human-approved and the live
Judge has not been calibrated.

What lives here
---------------
* ``V05C3ContractJudgment`` - structured Judge output (a subclass of ``V05SubjectiveJudgment`` so every
  existing ``isinstance`` check and the base field-set test keep working).
* Cell reading and parity rules, identical to the contract's ``cell_validation_rule``: valid grid
  coordinates (R1-R3, C1-C4), distinct cells, odd/even counts per row and column.
* ``validate_judgment`` - the backend re-reads the cells the Judge reports, recomputes E1 and E2 by parity,
  recomputes the final score from the validated element decisions and rejects any inconsistent output.
  The Judge's own score is never trusted.
* ``judge_messages`` - the Judge request for this mode: a code-resident system text (so no legacy C3 or
  generic scoring sentence is inherited), the WHOLE item-specific contract and verified case, and a payload
  guard that refuses to build a message containing offline fixture / calibration / intended-score material.
* ``findings_view`` - the element-level decisions that are persisted in the evaluation row. Learner-derived
  evidence text and the Judge's explanation are kept only in the protected ``LLMCall.parsed_response``.

Nothing in this module logs learner text or evidence.
"""
from __future__ import annotations

import json
import re
from typing import Any, Literal, Mapping

from pydantic import BaseModel, ConfigDict

from solo_harness.runtime.v051_judge import V05SubjectiveJudgment

MODE = "fixed_c3_contract_driven"
SCHEMA_NAME = "V05C3ContractJudgment"
VALIDATOR_VERSION = "c3.contract_driven.1"
SCORING_RULE_ID = "R1"
SCORING_FORMULA = "points = 2 if (E1 and E2 and E3a and E3b and E3c) else 1 if (E1 or E2) else 0"
# Rule R2 (V1.7 candidate): mechanism-aware scoring. R1 stays fully supported so the V1.6 bank keeps working unchanged.
SCORING_RULE_ID_R2 = "R2"
SCORING_FORMULA_R2 = "points = 2 if (M and A and E3a and E3b and N) else 1 if (E1 or E2 or M) else 0"
SCORING_RULES = {SCORING_RULE_ID: SCORING_FORMULA, SCORING_RULE_ID_R2: SCORING_FORMULA_R2}
MIN_QUOTE_WORDS = 6
ROWS, COLS = (1, 2, 3), (1, 2, 3, 4)

# Judge-facing contract fields the bank must provide (the complete contract is still sent as-is).
REQUIRED_CONTRACT_FIELDS = (
    "judge_instruction", "score_procedure", "output_requirements", "output_schema", "scoring_rule", "score_anchor",
    "element_scoring_anchors", "cell_validation_rule", "contradiction_policy", "null_review_hold_cases",
    "score_zero_not_null_cases", "multiple_examples_rule")
# Key names that must never appear inside the Judge-facing contract/case or the built payload.
OFFLINE_KEY_FRAGMENTS = (
    "offline_", "intended_", "expected_outcome", "developer_reference", "scoring_test_cases", "calibration_examples",
    "reference_answer_for_calibration_only", "hypothetical", "fixture")


# --------------------------------------------------------------------------- structured output
class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class TextElement(_Strict):
    decision: Literal["satisfied", "not_satisfied"]
    evidence: str


class CellElement(_Strict):
    decision: Literal["satisfied", "not_satisfied"]
    evidence: str
    cells_read: list[str]
    cell_reading: Literal["none", "valid_names", "out_of_range", "duplicate_cell", "unreadable"]


class Elements(_Strict):
    E1: CellElement
    E2: CellElement
    E3a: TextElement
    E3b: TextElement
    E3c: TextElement


class PartFindings(_Strict):
    part1: Literal["applied", "general_only", "missing", "incorrect", "ambiguous"]
    part2: Literal["valid", "invalid", "missing", "incorrect_conclusion", "ambiguous"]
    part3: Literal["valid", "invalid", "missing", "incorrect_conclusion", "ambiguous"]


class Contradiction(_Strict):
    classification: Literal["none", "contradictory_conclusions", "contradictory_examples", "ambiguous_or_unreadable_evidence"]
    parts: list[Literal["part1", "part2", "part3"]]
    retraction_applied: bool
    explanation: str


class Quote(_Strict):
    """A decision backed by words the learner actually wrote (``quote`` is verbatim learner text; empty if not satisfied)."""
    decision: Literal["satisfied", "not_satisfied"]
    quote: str


class AppliedLine(_Strict):
    """One claim the learner makes about one row or column check: how many flipped bits it holds and whether it passes."""
    line: str
    flip_count: int
    outcome: Literal["passes", "fails"]
    about: Literal["observed_checks", "part2_example", "part3_example"]
    quote: str                    # the learner's own words stating this claim, verbatim; must name the line and the count


class Mechanism(_Strict):
    """R2 only. ``explained``: the learner states BOTH that one flip changes exactly one row check and one column check
    (toggle) AND that two flips in one line cancel so an even pattern passes (cancel). ``applied``: the learner reasons about
    concrete lines with counts, and the backend verifies them."""
    toggle: Quote
    cancel: Quote
    explained: Literal["satisfied", "not_satisfied"]
    applied: list[AppliedLine]
    applied_decision: Literal["satisfied", "not_satisfied"]


class NumberConclusion(_Strict):
    """R2 only. The learner's conclusion about the number of flipped bits, and what supports it."""
    decision: Literal["satisfied", "not_satisfied"]
    stance: Literal["odd_and_undetermined", "at_least_one_undetermined", "exactly_one", "other", "missing"]
    justified_by: Literal["valid_example", "mechanism", "none"]
    evidence: str


class V05C3ContractJudgment(V05SubjectiveJudgment):
    """Adds the element-level record. ``subjective_points``/``reason`` are inherited unchanged. ``mechanism`` and
    ``number_conclusion`` must be filled under rule R2 and must be null under rule R1."""
    elements: Elements
    part_findings: PartFindings
    contradiction: Contradiction
    mechanism: Mechanism | None          # required but nullable (strict output): null under rule R1
    number_conclusion: NumberConclusion | None


# --------------------------------------------------------------------------- cell reading and parity
def read_cell(name) -> tuple[int, int] | None:
    """(row, column) for any well-formed ``R<digits>C<digits>`` (case-insensitive); None if it is not a cell name."""
    match = re.fullmatch(r"R(\d+)C(\d+)", str(name).strip().upper())
    return (int(match[1]), int(match[2])) if match else None


def read_example(names) -> tuple[str, list[tuple[int, int]]]:
    """Classify a reported list of cell names: ``empty | ok | unreadable | out_of_range | duplicate``."""
    if not names:
        return "empty", []
    cells = [read_cell(n) for n in names]
    if any(c is None for c in cells):
        return "unreadable", []
    if any(r not in ROWS or c not in COLS for r, c in cells):
        return "out_of_range", cells
    if len(set(cells)) != len(cells):
        return "duplicate", cells
    return "ok", cells


_READING = {"empty": "none", "ok": "valid_names", "out_of_range": "out_of_range", "duplicate": "duplicate_cell", "unreadable": "unreadable"}


def parity(cells) -> tuple[list[int], list[int]]:
    """(rows with an odd number of flipped cells, columns with an odd number)."""
    return ([r for r in ROWS if sum(1 for x in cells if x[0] == r) % 2],
            [c for c in COLS if sum(1 for x in cells if x[1] == c) % 2])


def failed_checks(case: Mapping) -> tuple[int, int]:
    """The single failed row and column of the frozen case. Raises ValueError for any other shape."""
    observed = case.get("observed_results") if isinstance(case, Mapping) else None
    rows = observed.get("failed_rows") if isinstance(observed, Mapping) else None
    cols = observed.get("failed_columns") if isinstance(observed, Mapping) else None
    if not (isinstance(rows, list) and isinstance(cols, list) and len(rows) == 1 and len(cols) == 1
            and all(isinstance(x, int) and not isinstance(x, bool) for x in (rows[0], cols[0]))
            and rows[0] in ROWS and cols[0] in COLS):
        raise ValueError("case does not define exactly one failed row and one failed column")
    return rows[0], cols[0]


def e1_valid(names, r: int, c: int) -> bool:
    """Alternative history: odd in the failed row and column, even elsewhere, not just the intersection cell."""
    status, cells = read_example(names)
    return status == "ok" and parity(cells) == ([r], [c]) and set(cells) != {(r, c)}


def e2_valid(names) -> bool:
    """Undetected pattern: non-empty and even in every row and column."""
    status, cells = read_example(names)
    return status == "ok" and bool(cells) and parity(cells) == ([], [])


def score_from_elements(e1: bool, e2: bool, e3a: bool, e3b: bool, e3c: bool) -> int:
    """Rule R1. E3a/E3b/E3c never earn score 1 alone or in any combination."""
    if e1 and e2 and e3a and e3b and e3c:
        return 2
    return 1 if (e1 or e2) else 0


def score_r2(e1: bool, e2: bool, e3a: bool, e3b: bool, m: bool, a: bool, n: bool) -> int:
    """Rule R2. 2 needs the mechanism explained AND applied to concrete lines, the observed checks interpreted (E3a, E3b)
    and a justified number-of-flips conclusion. A valid constructed example (E1/E2) or the mechanism alone earns 1, so a
    memorised cell template without the mechanism is capped at 1 and a typo in an example cannot erase the reasoning."""
    if m and a and e3a and e3b and n:
        return 2
    return 1 if (e1 or e2 or m) else 0


_KEYWORDS = frozenset("""row rows column columns flip flips flipped bit bits check checks parity even odd cancel cancels cancelled
toggle toggles changes change number count counts pass passes fail fails failed undetected""".split())


_STOPWORDS = frozenset("a an the and or of to in on at is are was were be it its this that these those as by for with so if then than".split())
_NUMBER_WORDS = {"zero": 0, "no": 0, "none": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}


def claim_quote_problem(entry, response: str, prompt: str) -> str | None:
    """Why the quote behind a line claim is not accepted, else None. It must be the learner's own words, must not come from the
    question, and must name the line (R2, or 'row 2') and the count (as a digit or a number word) that the claim reports."""
    q = _tokens(entry.quote)
    if len(q.split()) < 3 or f" {q} " not in f" {_tokens(response)} " or f" {q} " in f" {_tokens(prompt)} ":
        return "the quote is missing, not verbatim learner text, or copied from the question"
    kind, number = str(entry.line).strip().upper()[:1], str(entry.line).strip()[1:]
    named = re.search(rf"\b{kind.lower()}{number}\b", q) or re.search(rf"\b{'row' if kind == 'R' else 'column'} {number}\b", q)
    counts = {int(w) if w.isdigit() else _NUMBER_WORDS.get(w, -1) for w in q.split()}
    if not named or entry.flip_count not in counts:
        return "the quote does not name the line and the count that the claim reports"
    return None


def _tokens(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", str(text).lower()))


def quote_problem(quote: str, response: str, prompt: str) -> str | None:
    """Why a Judge-reported quote cannot be accepted as the learner's own words, else None. Verbatim (ignoring case,
    punctuation and spacing), long enough, and not copied from the question itself."""
    q = _tokens(quote)
    if len(q.split()) < MIN_QUOTE_WORDS:
        return f"shorter than {MIN_QUOTE_WORDS} words"
    if f" {q} " not in f" {_tokens(response)} ":
        return "not found verbatim in the learner response"
    if f" {q} " in f" {_tokens(prompt)} ":
        return "copied from the question"
    words = [w for w in q.split() if w not in _STOPWORDS]            # padding with connectives does not make a list of terms an explanation
    if len(words) < 4 or sum(1 for w in words if w not in _KEYWORDS) < 2 or sum(1 for w in words if w not in _KEYWORDS) / len(words) < 0.2:
        return "a list of terms, not an explanation"
    return None


def verified_applied(applied, r: int, c: int, e1_cells, e2_cells, response: str | None = None, prompt: str = "") -> list[AppliedLine]:
    """The learner's line claims that the backend can confirm. A wrong learner claim is simply not verified (it is the
    learner's error, never a Judge error). Counts about the learner's own examples must match the cells they named."""
    good = []
    for entry in applied:
        match = re.fullmatch(r"([RC])(\d)", str(entry.line).strip().upper())
        if not match or entry.flip_count < 0 or entry.flip_count > 12:
            continue
        kind, number = match[1], int(match[2])
        if number not in (ROWS if kind == "R" else COLS):
            continue
        if response is not None and claim_quote_problem(entry, response, prompt):
            continue                                              # the Judge reported a claim the learner never made
        if entry.outcome != ("fails" if entry.flip_count % 2 else "passes"):
            continue                                              # the stated outcome contradicts the stated count
        if entry.about == "observed_checks":
            failed = (kind == "R" and number == r) or (kind == "C" and number == c)
            if failed != (entry.outcome == "fails"):
                continue                                          # contradicts the observed result of this grid
        else:
            cells = e1_cells if entry.about == "part2_example" else e2_cells
            if cells is None:
                continue                                          # the example itself is unreadable, so nothing to check against
            index = 0 if kind == "R" else 1
            if sum(1 for x in cells if x[index] == number) != entry.flip_count:
                continue                                          # the count does not match the learner's own cells
        good.append(entry)
    return good


def applied_is_shown(good) -> bool:
    """The mechanism is APPLIED when verified claims show both a failing line (odd count) and a line that passes because an
    even number (two or more) of flips cancel."""
    return (any(x.outcome == "fails" and x.flip_count % 2 == 1 for x in good)
            and any(x.outcome == "passes" and x.flip_count >= 2 and x.flip_count % 2 == 0 for x in good))


# --------------------------------------------------------------------------- backend validation
def _rule_of(out: V05C3ContractJudgment, context: Mapping | None) -> str:
    return (context or {}).get("rule") or SCORING_RULE_ID


def _validate_r2(out, el, r, c, held, context, recomputed, problems):
    """Rule R2 additions: mechanism evidence is checked against the learner's own words and cells. Returns the
    backend-derived (M, A, N) flags (all False for a hold)."""
    response, prompt = context.get("response"), str(context.get("prompt") or "")
    mech, num = out.mechanism, out.number_conclusion
    if mech is None or num is None:
        problems.append("rule R2 requires mechanism and number_conclusion")
        return False, False, False
    if response is None:                                  # a blank answer is a legitimate answer; only a missing record is a fault
        problems.append("the learner response is unavailable, so the mechanism evidence cannot be verified")
        return False, False, False
    quotes_ok = {}
    for name, quote in (("toggle", mech.toggle), ("cancel", mech.cancel)):
        if quote.decision == "satisfied":
            why = quote_problem(quote.quote, response, prompt)
            if why:
                problems.append(f"mechanism.{name} quote rejected: {why}")
            quotes_ok[name] = why is None
        else:
            quotes_ok[name] = False
            if quote.quote.strip():
                problems.append(f"mechanism.{name} is not satisfied but carries a quote")
    if (quotes_ok["toggle"] and quotes_ok["cancel"]
            and (_tokens(mech.toggle.quote) in _tokens(mech.cancel.quote) or _tokens(mech.cancel.quote) in _tokens(mech.toggle.quote))):
        problems.append("the toggle and cancel quotes must be two different statements")
        quotes_ok["cancel"] = False
    m_bk = quotes_ok["toggle"] and quotes_ok["cancel"]
    if (mech.explained == "satisfied") != m_bk:
        problems.append("mechanism.explained disagrees with the backend verification of the two quotes")
    status1, cells1 = read_example(el.E1.cells_read)
    status2, cells2 = read_example(el.E2.cells_read)
    # a well-formed but out-of-range or repeated cell makes the example invalid (no E1/E2) but does not make the learner's
    # counting wrong, so a minor cell-name slip cannot erase correct reasoning; an unreadable name cannot be counted at all
    usable = ("ok", "out_of_range", "duplicate")
    good = verified_applied(mech.applied, r, c, cells1 if status1 in usable else None, cells2 if status2 in usable else None, response, prompt)
    a_bk = applied_is_shown(good)
    if (mech.applied_decision == "satisfied") != a_bk:
        problems.append("mechanism.applied_decision disagrees with the backend verification of the line claims")
    n_bk = False
    if num.decision == "satisfied":
        if num.stance not in ("odd_and_undetermined", "at_least_one_undetermined"):
            problems.append("number_conclusion is satisfied but the stance is not a correct, undetermined conclusion")
        elif num.justified_by == "valid_example":
            n_bk = recomputed["E1"]
            if not n_bk:
                problems.append("number_conclusion claims a valid example as justification but E1 is not valid")
        elif num.justified_by == "mechanism":
            n_bk = m_bk and a_bk
            if not n_bk:
                problems.append("number_conclusion claims the mechanism as justification but the mechanism is not verified and applied")
        else:
            problems.append("number_conclusion is satisfied without a justification")
        if num.decision == "satisfied" and not num.evidence.strip():
            problems.append("number_conclusion is satisfied without evidence")
    if (num.stance == "exactly_one" and recomputed["E1"] and not out.contradiction.retraction_applied and not held):
        problems.append("the learner names a valid alternative history and concludes exactly one flip: this must be a review hold")
    return m_bk, a_bk, n_bk


def validate_judgment(out: V05C3ContractJudgment, case: Mapping, context: Mapping | None = None) -> tuple[list[str], int | None]:
    """(problems, recomputed score). ``problems`` never quote the learner's or the Judge's text.

    An empty ``problems`` list means the output is consistent with what the backend itself derived from the
    reported cells and element decisions; the returned score is the backend's, ``None`` for a review hold.
    ``context`` carries ``rule`` (the contract's scoring rule id), ``response`` and ``prompt``; without it rule R1 applies.
    """
    r, c = failed_checks(case)
    problems: list[str] = []
    el = out.elements
    rule = _rule_of(out, context)
    if rule not in SCORING_RULES:
        problems.append(f"unknown scoring rule {rule!r}")
    if rule == SCORING_RULE_ID and (out.mechanism is not None or out.number_conclusion is not None):
        problems.append("mechanism and number_conclusion are only valid under rule R2")
    held = out.subjective_points is None
    classification = out.contradiction.classification
    if held != (classification != "none"):
        problems.append("score is null if and only if the contradiction classification is not 'none'")
    if classification == "none" and out.contradiction.parts:
        problems.append("contradiction.parts must be empty when the classification is 'none'")
    if classification != "none" and not out.contradiction.parts:
        problems.append("a held response must name the parts involved")
    recomputed: dict[str, bool] = {}
    for name, element, valid in (("E1", el.E1, lambda names: e1_valid(names, r, c)), ("E2", el.E2, e2_valid)):
        status, _ = read_example(element.cells_read)
        if _READING[status] != element.cell_reading:
            problems.append(f"{name}.cell_reading disagrees with the backend reading of cells_read")
        if status == "unreadable" and classification != "ambiguous_or_unreadable_evidence":
            problems.append(f"{name} cells cannot be read, so the response must be held as ambiguous_or_unreadable_evidence")
        ok = valid(element.cells_read)
        recomputed[name] = ok
        if not held and (element.decision == "satisfied") != ok:
            problems.append(f"{name} decision disagrees with the backend grid/parity recount")
        if element.decision == "satisfied" and not element.evidence.strip():
            problems.append(f"{name} is satisfied without evidence")
    for name, element in (("E3a", el.E3a), ("E3b", el.E3b), ("E3c", el.E3c)):
        if element.decision == "satisfied" and not element.evidence.strip():
            problems.append(f"{name} is satisfied without evidence")
    score = None
    mab = (False, False, False)
    if rule == SCORING_RULE_ID_R2:
        mab = _validate_r2(out, el, r, c, held, context, recomputed, problems)
    if not held:
        if rule == SCORING_RULE_ID_R2:
            score = score_r2(recomputed["E1"], recomputed["E2"], el.E3a.decision == "satisfied", el.E3b.decision == "satisfied", *mab)
        else:
            score = score_from_elements(recomputed["E1"], recomputed["E2"], el.E3a.decision == "satisfied",
                                        el.E3b.decision == "satisfied", el.E3c.decision == "satisfied")
        if out.subjective_points != score:
            problems.append(f"score does not follow from the validated element decisions (backend: {score})")
        for part, element in (("part2", el.E1), ("part3", el.E2)):
            if (getattr(out.part_findings, part) == "valid") != (element.decision == "satisfied"):
                problems.append(f"part_findings.{part} disagrees with the element decision")
    return problems, score


def validated(out: V05C3ContractJudgment, case: Mapping, context: Mapping | None = None) -> V05C3ContractJudgment:
    """Return ``out`` unchanged if the backend agrees with it, else raise ``ValueError``."""
    problems, _ = validate_judgment(out, case, context)
    if problems:
        raise ValueError("C3 contract-driven Judge output rejected by the backend: " + "; ".join(problems[:6]))
    return out


def persisted_payload(out: V05C3ContractJudgment, case: Mapping, context: Mapping | None = None) -> dict:
    """What goes to the protected ``LLMCall.parsed_response``: the full structured output plus the backend result."""
    problems, score = validate_judgment(out, case, context)
    if problems:
        raise ValueError("C3 contract-driven Judge output rejected by the backend")
    payload = out.model_dump(mode="json")
    payload["judge_reported_points"] = payload["subjective_points"]
    payload["subjective_points"] = score                           # the backend's value, never the Judge's claim
    payload["backend"] = {"validated": True, "validator_version": VALIDATOR_VERSION, "scoring_rule": _rule_of(out, context)}
    return payload


def findings_view(parsed: Mapping | None) -> dict | None:
    """Element-level decisions for the evaluation row (``judge_findings``). No evidence text, no explanation,
    no cells: those stay in the protected LLM-call record."""
    if not isinstance(parsed, Mapping) or "elements" not in parsed or not isinstance(parsed.get("backend"), Mapping):
        return None
    elements = parsed["elements"]
    view = {"scoring_rule": parsed["backend"].get("scoring_rule"), "validator_version": parsed["backend"].get("validator_version"),
            "backend_validated": bool(parsed["backend"].get("validated")),
            "elements": {k: {"decision": elements[k]["decision"], **({"cell_reading": elements[k]["cell_reading"]} if "cell_reading" in elements[k] else {})}
                         for k in ("E1", "E2", "E3a", "E3b", "E3c")},
            **({"mechanism": {"explained": parsed["mechanism"]["explained"], "applied": parsed["mechanism"]["applied_decision"]},
                "number_conclusion": {"decision": parsed["number_conclusion"]["decision"], "stance": parsed["number_conclusion"]["stance"],
                                      "justified_by": parsed["number_conclusion"]["justified_by"]}}
               if parsed.get("mechanism") and parsed.get("number_conclusion") else {}),
            "part_findings": dict(parsed["part_findings"]),
            "contradiction": {"classification": parsed["contradiction"]["classification"], "parts": list(parsed["contradiction"]["parts"]),
                              "retraction_applied": bool(parsed["contradiction"]["retraction_applied"])}}
    return view


# --------------------------------------------------------------------------- bank-level contract checks
def _offline_paths(value: Any, path: str = "$") -> list[str]:
    found: list[str] = []
    if isinstance(value, Mapping):
        for key, item in value.items():
            if any(fragment in str(key).lower() for fragment in OFFLINE_KEY_FRAGMENTS):
                found.append(f"{path}.{key}")
            found += _offline_paths(item, f"{path}.{key}")
    elif isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            found += _offline_paths(item, f"{path}[{index}]")
    return found


def check_item(contract: Mapping, case: Mapping) -> list[str]:
    """Problems with a C3 contract-driven subjective item (empty = usable)."""
    problems = []
    if contract.get("assessment_mode") != MODE:
        problems.append(f"assessment_mode must be {MODE}")
    for key in REQUIRED_CONTRACT_FIELDS:
        if key not in contract:
            problems.append(f"contract is missing {key}")
    if contract.get("output_schema") != SCHEMA_NAME:
        problems.append(f"output_schema must be {SCHEMA_NAME}")
    rule = contract.get("scoring_rule")
    if not (isinstance(rule, Mapping) and SCORING_RULES.get(rule.get("id")) is not None and rule.get("formula") == SCORING_RULES[rule["id"]]):
        problems.append("scoring_rule must be rule R1 or R2 with its approved formula")
    elif rule.get("id") == SCORING_RULE_ID_R2:
        anchors = contract.get("element_scoring_anchors")
        needed = ("E1", "E2", "E3a", "E3b", "E3c", "M", "A", "N")
        if not (isinstance(anchors, Mapping) and all(k in anchors for k in needed)):
            problems.append("rule R2 needs element_scoring_anchors for E1, E2, E3a, E3b, E3c, M, A and N")
    leaked = _offline_paths(contract, "contract") + _offline_paths(case, "case")
    if leaked:
        problems.append(f"offline material key inside the Judge-facing item at {leaked[0]}")
    try:
        failed_checks(case)
    except ValueError as exc:
        problems.append(str(exc))
    return problems


# --------------------------------------------------------------------------- Judge request
_SYSTEM_TEXT = """# Blind independent Subjective Judge - C3 contract-driven item (review candidate)

Your ONLY task is to evaluate the learner's answer to the exact frozen subjective question using the item-specific contract in `[V051_BLIND_SUBJECTIVE_JUDGE_CONTEXT]`. You are not the Conversation Judge and you never decide whether a learner advances.

The context holds `subjective_item.prompt` (the exact learner-facing question), `subjective_item.contract` (the COMPLETE item-specific scoring contract), `verified_scenario` (the verified case), `learner_response` (the exact answer) and a short `judge_contract` with only your role and input boundary. Do NOT receive or use: pedagogy assignment, Tutor conversation, MCQ questions/answers/scores, previous attempts or learner identity.

The contract is the ONLY scoring authority. Follow its `judge_instruction`, `score_procedure`, `scoring_rule`, `score_anchor`, `element_scoring_anchors`, `cell_validation_rule`, `contradiction_policy`, `null_review_hold_cases`, `score_zero_not_null_cases` and `multiple_examples_rule` exactly. Any other scoring convention you know of does not apply to this item. Judge meaning, not formatting; do not require exact wording.

Return the structured object described in `output_requirements` and in `[OUTPUT_SCHEMA]`: decisions and short evidence for E1, E2, E3a, E3b and E3c, the cells you read for E1 and E2, part findings, the contradiction classification, `subjective_points` (0, 1, 2 or null) and `reason`. `subjective_points` must follow the contract's scoring rule from your element decisions. The backend re-reads your cells, recounts the parity and recomputes the score from the validated element decisions, and rejects any output that disagrees; it never uses your score on trust. Use null only for the review-hold cases the contract lists. Do not output pass/fail, progression, pedagogy or any extra field.

When the contract's `scoring_rule.id` is R2, also fill `mechanism` and `number_conclusion` exactly as `element_scoring_anchors` M, A and N describe. Every quote, including the quote behind each line claim, must be words the learner actually wrote, copied exactly; never paraphrase, never quote the question, never quote a list of terms. The backend rejects any quote that is not in the learner's response, and it checks every line count you report against the learner's own cells. Under rule R1 leave `mechanism` and `number_conclusion` null."""

_R2_PROCEDURE = """

[R2_WORKING_PROCEDURE] (clarifies how to apply the contract above; it adds no element, threshold or hold)

Step 0 - extract before you decide. Read the whole learner response. For each part (1-4) list every cell name written anywhere in it: in parentheses, after a conclusion, in explanatory text. Put every cell of the Part 2 example in `elements.E1.cells_read` and every cell of the Part 3 example in `elements.E2.cells_read`. If an `evidence` quote contains cell names, the matching `cells_read` must contain them: correct it before you answer. Only then classify and decide.

Cell names. A cell name belongs to the part in which the learner wrote it: a cell mentioned in Part 1 is never the Part 2 or Part 3 example. Copy every cell name exactly as written into `cells_read`, including a malformed one such as `R12`; never drop, repair or guess a name. A well-formed name outside this 3 by 4 grid (for example R4C1) is an invalid example and is scored. A name that cannot be read as a cell of this grid at all (for example `R12`) makes that example unreadable: apply the contract's existing hold for unreadable evidence (classification `ambiguous_or_unreadable_evidence`, score null) and do not score the part from the other names. This adds no hold the contract does not already have.

Recount before you decide E1 and E2. From your `cells_read`, count how many listed cells lie in each of rows 1-3 and columns 1-4. E1 holds only if the rows with an odd count are exactly the failed row, the columns with an odd count are exactly the failed column, every other line is even, the cells are distinct and inside the grid, and they are not just the single intersection cell. E2 holds only if every row and every column count is even and the cells are distinct, inside the grid and not empty. Decide E1 and E2 from this recount, not from how the sentence sounds, and make `decision`, `cells_read`, `cell_reading` and `evidence` agree: never report a decision that your own recount contradicts.

Mechanism (M). Toggle = one flip changes the check of its own row and of its own column. Cancel = a second flip in the same line reverses the first flip's effect on that line's check, so paired flips leave the check passing. A tally of one-flip and two-flip outcomes is NOT a cancel explanation. Reject as cancel evidence: "R2 holds 2 flips so it passes." It reports an outcome and does not say why paired flips cancel. Accept as cancel evidence: "A second flip in the same row turns that row back to passing." One sentence that merely reports counts and outcomes cannot serve as both the cancel quote and the application claim: it is application evidence only. M is satisfied only when both a toggle passage and a separate cancel passage exist.

Application (A) - the `about` label of each line claim: label it by what the learner's own sentence says it is about. Words such as "the grid I was given", "the received grid" or "the failed checks" mean `observed_checks`. Use `observed_checks` for a claim about the observed failed or passing lines when its count is not computed from cells the learner named. Use `part2_example` only when Part 2 names cells and the claimed count is derived from those cells; use `part3_example` only when Part 3 names cells and the claimed count is derived from those cells. Never invent cells and never infer cell evidence from a general mechanism explanation. Do not use `observed_checks` as a workaround for a claim that needs cell evidence: if the claim depends on cells the learner did not name, do not report it under an example label. Report the learner's own numbers even when they contradict the named cells.

Number conclusion (N). Decide M and A first, then N. Accept: a statement that the receiver cannot conclude that exactly one bit flipped because the count is odd but not fixed (stance `odd_and_undetermined`); also "at least one bit flipped, but the number is not determined" (`at_least_one_undetermined`). Reject: "Exactly one bit flipped."; a conclusion with no support; no conclusion about the number. A statement that only says the receiver cannot conclude exactly one, without odd or at least one, is not clearly either stance: report what is written and do not add words the learner did not write. N needs support from EITHER a valid example (E1) OR a verified mechanism M together with application A. E1 is not required when the second route holds: if the learner states an odd-and-undetermined or at-least-one-undetermined conclusion and M and A are both satisfied, N is satisfied with `justified_by` = `mechanism`; do not return N not satisfied with `justified_by` = `none` while M and A are satisfied and the conclusion is stated. Use `valid_example` only when E1 is satisfied. Do not combine statements from different parts to build a conclusion the part itself does not state, except as the contract already permits. Read every part before you mark N missing: the conclusion is often in Part 2.

Contradictions. Before you return `contradiction.classification`, check the whole response, including parentheses and text after the main conclusion, for both (a) a valid alternative history and (b) a conclusion that exactly one bit flipped. If both are present and the learner does not retract either, the contract's existing hold rule applies (return null, classification as the contract names it). An explicit retraction removes the hold: then `classification` is `none`, `parts` is an empty list, `retraction_applied` is true and the explanation says what was retracted. `parts` may be non-empty only when `classification` is not `none`. Do not create any other hold.

Consistency. Your `reason` and your structured fields must agree. If your reason says M is not satisfied, `mechanism.explained` must not be satisfied. If you mark N missing, its `evidence` must not quote a sufficient conclusion unless you say why that quote fails the contract. Re-read your fields against your reasoning before you return.
"""


_JUDGE_CONTRACT_KEYS = ("role", "input_allowlist", "input_denylist", "backend_contract", "quality_boundary")


def assert_payload_clean(payload: Mapping) -> None:
    """Refuse to build a Judge request that carries offline fixture / calibration / intended-score material."""
    leaked = _offline_paths(payload)
    if leaked:
        raise ValueError(f"offline assessment material must never reach the Judge payload ({leaked[0]})")


def judge_messages(judge_yaml: Mapping, resolved: Mapping, frozen_question: str, learner_response: str):
    from solo_harness.runtime.ai import CanonicalMessage
    contract, case = dict(resolved["contract"]), dict(resolved["case"])
    case.pop("reference_answer_for_calibration_only", None)
    problems = check_item(contract, case)
    if problems:
        raise ValueError("C3 contract-driven item is not usable: " + "; ".join(problems[:3]))
    payload = {"subjective_item": {"prompt": frozen_question, "contract": contract}, "verified_scenario": case,
               "learner_response": learner_response,
               "judge_contract": {k: judge_yaml[k] for k in _JUDGE_CONTRACT_KEYS if k in judge_yaml}}
    assert_payload_clean({k: v for k, v in payload.items() if k != "learner_response"})
    compact = lambda value: json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    is_r2 = (contract.get("scoring_rule") or {}).get("id") == SCORING_RULE_ID_R2
    return (CanonicalMessage(role="system", content=_SYSTEM_TEXT + (_R2_PROCEDURE if is_r2 else "") + "\n\n[V051_BLIND_SUBJECTIVE_JUDGE_CONTEXT]\n" + compact(payload)
                             + "\n\n[OUTPUT_SCHEMA]\n" + compact(V05C3ContractJudgment.model_json_schema())),)
