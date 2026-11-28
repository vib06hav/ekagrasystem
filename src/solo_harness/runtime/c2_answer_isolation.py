"""Answer isolation for the C2 guided (P2) question stage.

On the FIRST guided turn of a P2 move the Tutor must ask the authored question without being able to state its answer.  Today the Tutor
prompt carries the verified facts and the authored requirement for the move, and several of them ARE the answer.  This module removes
exactly those items from the Tutor's context on that turn, and only that turn:

* ``question_stage_facts``   verified facts minus the answer-bearing paths below;
* ``question_stage_card``    the move card with the authored requirement and action replaced by neutral text.

It never alters stored data, the visual model, or the Judge: the Judge keeps the full facts and the full authored requirement (they are
its ground truth), and after the learner replies the Tutor receives the full facts again (it needs them to explain).

Definition used for the table (applied move by move): a fact is *answer-bearing* when it is the correct response to the learner's
question, or lets the Tutor state that response, AND the question text does not already state it.  A premise the question itself gives
(for example "If R1C2 flips 0->1 ...") is not answer-bearing and is kept.  Objective statements and authored instruction text are
conceptual guidance and are retained by design; this module withholds concrete values and the requirement text that names them.

The table is explicit and auditable so it can be reviewed, restricted, or extended in one place.  It is switched on per contract
version by ``prompt_policy.question_stage_answer_isolation``; V2 sessions are never affected.
"""
from __future__ import annotations

import copy

NEUTRAL_REQUIREMENT = ("One genuine learner response opportunity; a correct explanation follows the learner's reply; a hint only if needed.")
NEUTRAL_ACTION = ("Ask the authored question once and wait for the learner's reply. Do not state the answer or the result the question asks for.")
NOTICE = ("On this first turn the facts that answer the question are withheld from you. Ask the authored question exactly as given; do not "
          "state, confirm or hint at its answer. The full facts are provided once the learner has replied.")

# (subsection, move number) -> dotted paths into the verified facts that are answer-bearing.  "*" matches every list element.
WITHHELD: dict[tuple[str, int], tuple[str, ...]] = {
    # C2.1 - single parity
    ("C2.1", 1): ("initial_valid_complete_transmitted_frame", "initial_ones_count", "position_roles"),   # the frame IS the answer
    ("C2.1", 2): ("cases",),                                                                              # received frame, ones, PASS/FAIL
    ("C2.1", 3): ("cases",),
    ("C2.1", 4): ("rule",),                                                                               # the odd/even rule IS the answer
    # C2.1 M05: the question states its premise (both frames fail); the facts are not the answer -> not isolated
    # C2.2 - two-dimensional construction
    ("C2.2", 1): ("data_grid", "position_roles"),                                                         # the arrangement IS the answer
    ("C2.2", 2): ("row_parity_bits",),
    ("C2.2", 3): ("column_parity_bits",),
    ("C2.2", 4): ("complete_transmitted_grid", "complete_rows", "complete_columns", "corner_parity_bit"),
    ("C2.2", 5): ("receiver_corruption.row_results", "receiver_corruption.column_results", "receiver_corruption.failed_groups"),
    # C2.3 - localization (M01 asks a general question: not isolated)
    ("C2.3", 2): ("receiver_corruption.changed_position", "receiver_corruption.change", "receiver_corruption.failed_groups",
                  "receiver_corruption.all_other_groups", "initial_grid"),                                 # original grid would reveal the diff
    ("C2.3", 3): ("receiver_corruption.changed_position", "receiver_corruption.change", "localized_position"),
    ("C2.3", 4): ("correction", "corrected_grid"),
    ("C2.3", 5): ("condition", "localized_position"),                                                     # the assumption IS the answer; the cell is not needed

    # C2.4 - two-bit arrangements
    ("C2.4", 1): ("single_parity_comparison",),
    # each arrangement carries its own result keys: same row -> passing_affected_row; same column -> passing_affected_column; different -> neither
    ("C2.4", 2): ("two_bit_cases.*.failed_rows", "two_bit_cases.*.failed_columns", "two_bit_cases.*.passing_affected_row", "two_bit_cases.*.other_groups"),
    ("C2.4", 3): ("two_bit_cases.*.failed_rows", "two_bit_cases.*.failed_columns", "two_bit_cases.*.passing_affected_column", "two_bit_cases.*.other_groups"),
    ("C2.4", 4): ("two_bit_cases.*.failed_rows", "two_bit_cases.*.failed_columns", "two_bit_cases.*.other_groups"),
    ("C2.4", 5): ("guarantee", "limitation"),
}


# Final audit: learning-objective statements that ARE (or directly entail) the answer to the question, withheld on the question turn.  Objectives
# phrased as tasks ("Distinguish ...", "Contrast ...") and objectives that state only the premise are kept, so the Tutor still has scaffolding context.
OBJECTIVE_WITHHELD: dict[tuple[str, int], tuple[str, ...]] = {
    ("C2.1", 2): ("C2.1.O02",), ("C2.1", 3): ("C2.1.O02",), ("C2.1", 4): ("C2.1.O02",),                 # the odd-flip/even-flip rule decides the prediction
    ("C2.1", 5): ("C2.1.O03", "C2.1.O05"),                                                                 # both state the answer (cannot localize)
    ("C2.3", 5): ("C2.3.O05",),                                                                            # the exactly-one-error assumption IS the answer
    ("C2.4", 1): ("C2.4.O03",),
    ("C2.4", 5): ("C2.4.O02", "C2.4.O03", "C2.4.O05"),                                                     # the guarantee and the limitation
}
# Profile "p4" (contract V4 only): C2.4-P2-M05's per-case outcomes are withheld like those of C2.4-P2-M02..04 (the data of the "different rows and
# columns" case shows two failed rows and two failed columns, i.e. four candidate cells: the limitation the question asks for), and the two
# objectives that frame its answer (detection vs unique localization; "guaranteed two-bit detection") are withheld too.
PROFILE_P4_PATHS = {("C2.4", 5): ("guarantee", "limitation", "two_bit_cases.*.failed_rows", "two_bit_cases.*.failed_columns",
                                   "two_bit_cases.*.passing_affected_row", "two_bit_cases.*.passing_affected_column", "two_bit_cases.*.other_groups")}
PROFILE_P4_PATHS[("C2.4", 4)] = WITHHELD[("C2.4", 4)] + ("non_uniqueness_demo",)       # the demonstration repeats M04's own answer (the failed groups)
PROFILE_P4_OBJECTIVES = {("C2.4", 5): ("C2.4.O02", "C2.4.O03", "C2.4.O04", "C2.4.O05", "C2.4.O06")}
# P2 moves whose FACTS are not answer-bearing (so none are withheld) but whose authored requirement / objective wording is.
WORDING_ONLY = {("C2.1", 5)}


def _key(move_id: str) -> tuple[str, int]:
    subsection, pedagogy, number = move_id.split("-")
    return subsection, int(number[1:])


def isolation_applies(move: dict) -> bool:
    """Is this a P2 move whose question-stage context must be isolated?"""
    return move["id"].split("-")[1] == "P2" and _key(move["id"]) in WITHHELD


def wording_only(move: dict) -> bool:
    return move["id"].split("-")[1] == "P2" and _key(move["id"]) in WORDING_ONLY


def affected_moves() -> list[str]:
    return [f"{sub}-P2-M0{n}" for (sub, n) in sorted(WITHHELD)]


def withheld_paths(move_id: str, profile: str = "p3") -> tuple[str, ...]:
    if profile == "p4" and _key(move_id) in PROFILE_P4_PATHS:
        return PROFILE_P4_PATHS[_key(move_id)]
    return WITHHELD.get(_key(move_id), ())


def _drop(node, parts):
    if not parts or not isinstance(node, (dict, list)):
        return
    head, rest = parts[0], parts[1:]
    if head == "*":
        for item in (node if isinstance(node, list) else node.values()):
            _drop(item, rest)
    elif isinstance(node, dict) and head in node:
        if not rest:
            del node[head]
        else:
            _drop(node[head], rest)


def question_stage_facts(move: dict, facts: dict, profile: str = "p3") -> dict:
    """A deep copy of ``facts`` without the answer-bearing paths for this move."""
    out = copy.deepcopy(facts)
    for path in withheld_paths(move["id"], profile):
        _drop(out, path.split("."))
    return out


CONCEPT_WITHHELD = "(objective wording withheld on this turn: it states the answer to the question)"
_MIN_SENTENCE = 12                                          # only whole statements are compared; short labels are not answers by themselves


def _answer_texts(move: dict, full_facts: dict, profile: str = "p3") -> set[str]:
    found: set[str] = set()

    def walk(node):
        if isinstance(node, dict):
            for x in node.values():
                walk(x)
        elif isinstance(node, list):
            for x in node:
                walk(x)
        elif isinstance(node, str) and len(node) >= _MIN_SENTENCE:
            found.add(node)
    for path in withheld_paths(move["id"], profile):
        values: list = [full_facts]
        for part in path.split("."):
            nxt = []
            for node in values:
                if part == "*":
                    nxt += node if isinstance(node, list) else list(node.values()) if isinstance(node, dict) else []
                elif isinstance(node, dict) and part in node:
                    nxt.append(node[part])
            values = nxt
        for value in values:
            walk(value)
    return found


def question_stage_card(move: dict, card: dict, full_facts: dict | None = None, profile: str = "p3") -> dict:
    """The move card for the first guided turn: neutral requirement and action, and any learning-objective wording that is itself the
    answer (it repeats a withheld fact word for word) replaced.  Objectives that do not state the answer are kept."""
    out = dict(card)
    out["delivery_requirement"] = NEUTRAL_REQUIREMENT
    out["instructional_action"] = NEUTRAL_ACTION
    if out.get("required_concepts"):
        answers = _answer_texts(move, full_facts, profile) if full_facts is not None else set()
        listed = (PROFILE_P4_OBJECTIVES if profile == "p4" and _key(move["id"]) in PROFILE_P4_OBJECTIVES else OBJECTIVE_WITHHELD).get(_key(move["id"]), ())
        out["required_concepts"] = {ref: (CONCEPT_WITHHELD if ref in listed or any(a in text or text in a for a in answers) else text)
                                    for ref, text in out["required_concepts"].items()}
    return out
