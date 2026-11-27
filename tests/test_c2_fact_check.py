"""C2 Phase 3: the offline deterministic fact checker (runtime/c2_fact_check.py).  It is DORMANT: nothing live uses it."""
import re
from pathlib import Path

import pytest

from solo_harness.runtime import controlled_c2_visuals as v
from solo_harness.runtime.c2_fact_check import check_text
from solo_harness.runtime.controlled_executor import contract

ROOT = Path(__file__).resolve().parents[1]
MOVES = [m for cell in contract("C2")["subsections"].values() for t in cell["moves_by_pedagogy"].values() for m in t]


V2, V3 = "EKAGRAAI_CONTROLLED_C2_V2", "EKAGRAAI_CONTROLLED_C2_V3"


def test_it_accepts_correct_claims_and_rejects_wrong_ones():
    assert check_text("C2.1", "100101 has three 1s, so it fails the even rule.").covered
    assert not check_text("C2.1", "100101 has three 1s, so it fails the even rule.").flagged
    assert check_text("C2.1", "100101 has four 1s, so it fails the even rule.").violations == ["'100101' has 3 ones, not 4"]
    assert check_text("C2.3", "R3C3 flips and the checks change.").violations == ["R3C3 is not a cell flipped in C2.3"]


def test_claims_are_judged_against_the_contract_version_they_belong_to():
    assert not check_text("C2.3", "Row 1 and column 2 fail; row 2 passes.", V2).flagged             # V2: R1C2 flipped
    assert check_text("C2.3", "Row 1 and column 2 fail; row 2 passes.", V3).flagged                # ... which is wrong for V3
    assert not check_text("C2.3", "Row 2 and column 3 fail; row 1 passes.", V3).flagged
    assert check_text("C2.3", "Row 2 and column 3 fail.", V2).flagged
    assert not check_text("C2.3", "After R1C2 flips 0→1 the grid is 1110.", V2).flagged
    assert not check_text("C2.3", "After R2C3 flips 0→1 the grid is 0111 in its second row.", V3).flagged
    assert check_text("C2.3", "After R1C2 flips the checks change.", V3).violations == ["R1C2 is not a cell flipped in C2.3"]


def test_it_says_nothing_about_text_it_cannot_parse():
    for text in ("Detection does not guarantee unique localization or correction of both changed cells.",
                 "A pass does not prove the frame is error-free.", "The corner belongs to two checking groups."):
        r = check_text("C2.4", text)
        assert not r.covered and not r.flagged


def test_a_bit_string_is_never_mistaken_for_a_row_number():
    assert not check_text("C2.2", "Compare row 101 with appended 0 (1010: two 1s, PASS) against appended 1 (1011: three 1s, FAIL).").flagged


def test_no_false_positives_on_any_authored_text_or_visual_note():
    flagged = []
    for m in MOVES:
        sub = m["id"].split("-")[0]
        texts = [m["exact_delivery"]] + [n for st in ("prompt", "complete") for n in v.build(m["id"], st)["notes"]]
        for t in texts:
            r = check_text(sub, t)
            if r.flagged:
                flagged.append((m["id"], r.violations))
    assert not flagged, flagged


def _mutations(text):
    out = {}
    m = re.search(r"\b(\d+|one|two|three|four|five|six|seven|eight|nine)\s+(1s|ones?)\b", text, re.I)
    if m:
        words = {"one": "two", "two": "three", "three": "four", "four": "five", "five": "six", "six": "seven", "seven": "eight", "eight": "nine", "nine": "ten"}
        tok = m.group(1)
        new = str(int(tok) + 1) if tok.isdigit() else words[tok.lower()]
        out["ones"] = text[:m.start(1)] + new + text[m.end(1):]
    m = re.search(r"(R\dC\d)(\s*(?:\([^)]*\)\s*)?(?:,?\s*(?:both|each))?\s*(?:flips?|flipped|changes?|changed)\b)", text)
    if m:
        out["cell"] = text[:m.start(1)] + "R3C3" + text[m.end(1):]
    for clause in re.finditer(r"[^;.]+", text):
        if re.search(r"\b(fails?|FAIL)\b", clause.group(0)):
            g = re.search(r"\b([Rr]ows?)\s+(\d)(?!\d)", clause.group(0))
            if g:
                out["groups"] = text[:clause.start() + g.start(2)] + "3" + text[clause.start() + g.end(2):]
                break
    return out


def test_every_corrupted_claim_that_the_checker_can_attribute_is_detected():
    """Precision/recall on deliberately corrupted authored text.  Claims it cannot attribute are reported separately, not hidden."""
    stats = {"ones": [0, 0], "cell": [0, 0], "groups": [0, 0]}
    unattributable = 0
    for m in MOVES:
        sub = m["id"].split("-")[0]
        text = m["exact_delivery"]
        original = check_text(sub, text)
        kinds = {c[0] for c in original.checked}
        for kind, mutated in _mutations(text).items():
            if kind not in kinds:
                unattributable += 1
                continue
            stats[kind][0] += 1
            stats[kind][1] += 1 if check_text(sub, mutated).flagged else 0
    assert all(total > 0 and hit == total for total, hit in stats.values()), stats
    assert stats["groups"][0] >= 10 and stats["ones"][0] >= 6 and stats["cell"][0] >= 4       # measured 14 / 8 / 6 attributable claims; 4 unattributable


def test_measured_coverage_of_the_authored_c2_text():
    covered = {m["id"] for m in MOVES if check_text(m["id"].split("-")[0], m["exact_delivery"]).covered}
    covered_any = {m["id"] for m in MOVES if m["id"] in covered or any(
        check_text(m["id"].split("-")[0], n).covered for st in ("prompt", "complete") for n in v.build(m["id"], st)["notes"])}
    assert len(covered) >= 22 and len(covered_any) >= 25                                  # measured 24 / 27 of 60; a floor, not a target


def test_the_checker_is_dormant_nothing_in_the_live_code_imports_it():
    offenders = [str(p.relative_to(ROOT)) for p in (ROOT / "src").rglob("*.py") if "c2_fact_check" in p.read_text() and p.name != "c2_fact_check.py"]
    assert offenders == []
