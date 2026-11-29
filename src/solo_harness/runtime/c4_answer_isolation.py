"""Answer isolation for the C4 guided (P2) question stage.

On the FIRST guided turn of a P2 move the Tutor must ask the authored question without being able to state its answer.  Before this module the
C4 Tutor prompt carried the verified facts and the authored requirement for the move on that turn, and in 11 of the 15 C4 P2 moves those facts
(and in 8 the requirement text) ARE the answer: for example C4.2-P2-M02 held the FAIL results for the changed frame, and C4.3-P2-M04 held the
``reverse_target`` counterexample the learner is meant to find.  The visuals already conceal these results from the learner; this module removes
them from the Tutor's context on that one turn, so that not revealing the answer no longer depends on model compliance alone.

It mirrors ``c2_answer_isolation`` (same turn, same guarantees) with a C4-specific, explicit table:

* ``question_stage_facts``  verified facts minus the answer-bearing paths in ``WITHHELD``;
* ``question_stage_card``   the move card with the post-response requirement replaced by neutral text and the instructional action replaced by the
                            move's PREMISE instruction (``PREMISE``): what to state before asking, never what the answer is.

Real-model validation (Prompt 7) showed why the premise instruction is necessary: with a generic action the real Tutor asked questions whose
premise it never stated (the claim to test, the cases to predict, the groups of a new arrangement).  ``PREMISE`` is checked by tests to contain no
answer-bearing term and only values that remain in the question-stage facts.

It never alters stored data, the visual model, or the Judge.  The Judge keeps the full facts and the full authored requirement (they are its
ground truth); after the learner replies the Tutor receives the full facts again, because it needs them to explain.

Definition used for the table: a fact is *answer-bearing* when it is the correct response to the learner's question, or lets the Tutor state
that response, AND the question or its setup does not already state it.  A premise the setup gives (the valid frame, the group lists, the
change that is applied) is kept: it is what the Tutor needs in order to pose the question.

The module is switched on per contract by the top-level flag ``c4_question_stage_isolation`` (C4 deliberately carries no ``prompt_policy``).
"""
from __future__ import annotations

import copy

NEUTRAL_REQUIREMENT = "One genuine learner response opportunity; a correct explanation follows the learner's reply; a hint only if needed."
NEUTRAL_ACTION = ("State the premise given in the verified facts (the frame, the groups and the change, with no result of any check) and ask the "
                  "authored question once. Wait for the learner's reply. Do not state the answer or the result the question asks for.")
SUFFIX = (" Pose this premise in your own words and keep every value exactly; then ask the authored question once and wait for the learner's reply. "
          "Do not state or hint at the answer, and do not add a summary, conclusion or Key Takeaway on this turn.")

# (subsection, move number) -> what the Tutor must STATE before asking.  Each entry restates only premise (never the answer); a test checks it against the
# authored answer-bearing terms and against the facts that remain on this turn.
PREMISE: dict[tuple[str, int], str] = {
    ("C4.1", 1): ("Recall single parity (one group of all positions) and 2D parity (each row and each column its own group), then say that bits travel as one line "
                  "and that several checks could each cover only some positions of it, with different checks covering different selections and some positions "
                  "covered by more than one."),
    ("C4.1", 2): ("State the original data D1=1, D2=1, D3=0, D4=0; that Group A is the list D1, D2, D3 plus a new checking bit P, with D4 not on the list; and that "
                  "both sides use even parity. Do not give P's value or the group's reading."),
    ("C4.1", 3): ("State that Group A is D1, D2, D3, P and that a second agreed even-parity group, Group B, covers D2, D3, D4 and a new checking bit Q. Do not point out "
                  "which positions the lists share, do not give Q's value and do not give the full frame."),
    ("C4.1", 4): ("State that the receiver gets the frame 110001, knows the agreed lists (Group A: D1, D2, D3, P; Group B: D2, D3, D4, Q) and the even-parity rule, and "
                  "has no copy of the original message. Do not give any group's reading or result."),
    ("C4.1", 5): ("Remind the learner of three arrangements: single parity (one group of all positions), 2D parity (each row and each column a group) and the lists "
                  "A and B on a line. Do not summarise what they share or how they differ."),
    ("C4.2", 1): ("State that the valid frame is 110001 and that Group A (D1, D2, D3, P) and Group B (D2, D3, D4, Q) both follow even parity; define a bit flip as a "
                  "position changing value in transit, different from a sender building a group wrongly."),
    ("C4.2", 2): ("State that from the valid frame 110001 the instructor constructs a change: D2 flips from 1 to 0, so the received frame is 100001; restate the lists "
                  "for Group A (D1, D2, D3, P) and Group B (D2, D3, D4, Q); say that the receiver sees only the received frame and the lists. Do not give any check result."),
    ("C4.2", 3): ("State that from the valid frame 110001 the instructor constructs three changed frames: Case D, D1 and D2 flip, received 000001; Case E, D2 and D3 "
                  "flip, received 101001; Case F, D1, D2 and D4 flip, received 000101. Restate the lists for Group A and Group B. Do not give any check result or flip count."),
    ("C4.2", 4): ("Recall the six changes examined from the valid frame 110001: D1 alone, D2 alone, P alone, D1 and D2, D2 and D3, and D1, D2 and D4. State that two of "
                  "them, D2 and D3, and D1, D2 and D4, slipped past both checks and that the other four were caught. Do not state any per-group count or pattern."),
    ("C4.2", 5): ("State the claim a classmate makes: 'If an odd number of bits flip, the checks will always catch it.' Do not say whether it is true."),
    ("C4.3", 1): ("State the valid frame 110001 with no check reporting a problem; that D2 and D3 flip, giving 101001, and still no check reports a problem; and that the designers "
                  "want to add one new checking group, whose own checking bit does not flip, to catch this change. Do not say what the new group must contain."),
    ("C4.3", 2): ("Define Candidate A: a new checking bit R and an even-parity Group C = D1, D2, D4, R; the extended valid frame is 1100010; the instructor flips D2 and D3, "
                  "with R unchanged, giving 1010010. Do not give Group C's reading or result."),
    ("C4.3", 3): ("Define Candidate B as an alternative to A, not an extra bit: a new checking bit S and an even-parity Group C = D2, D3, S, the extended valid frame 1100011, "
                  "and the same change (D2 and D3 flip, S unchanged) giving 1010011. Do not give Group C's reading or result."),
    ("C4.3", 4): ("Recall that each candidate adds exactly one transmitted bit and that, for the change that flips D2 and D3, Candidate A's new group fails and Candidate B's "
                  "does not; then present a teammate's claim that Candidate A is simply the better design. Do not mention any other change."),
    ("C4.3", 5): ("Define the new arrangement: X1, X2, X3, X4 are data and T, U are checking bits; Group X is X1, X3, T and Group Y is X2, X3, X4, U, both with even parity; "
                  "the valid frame is 100111 and both groups pass; the instructor flips X1 and T, giving 000101. Do not give any check result for the changed frame."),
}
NOTICE = ("On this first turn the facts that answer the question are withheld from you. Pose the premise, ask the authored question exactly as "
          "given, and do not state, confirm or hint at its answer. Do not add a summary, conclusion or Key Takeaway. The full facts are provided once the "
          "learner has replied.")

# (subsection, move number) -> dotted paths into the verified facts that are answer-bearing.  "*" matches every key of a mapping.
WITHHELD: dict[tuple[str, int], tuple[str, ...]] = {
    # C4.1 - M01 and M05 ask conceptual questions whose facts are only labels or the established groups: nothing to withhold.
    ("C4.1", 2): ("initial_complete_sequence", "groups.A.initial_group_bits", "groups.A.initial_ones", "groups.A.initial_result",
                  "hypothetical_group_A_parity_contrast"),                       # P, the group's reading and the PASS/FAIL contrast ARE the answer
    ("C4.1", 3): ("initial_complete_sequence", "groups.B.initial_group_bits", "groups.B.initial_ones", "groups.B.initial_result"),
    ("C4.1", 4): ("groups.*.initial_group_bits", "groups.*.initial_ones", "groups.*.initial_result"),       # the receiver's readings and results
    # C4.2 - M01 asks which facts about a position matter: nothing to withhold.
    ("C4.2", 2): ("error_cases.case_A_D1", "error_cases.case_C_P",                 # the contrasts are shown only after the response
                  "error_cases.*.group_results", "error_cases.*.group_flip_counts"),
    ("C4.2", 3): ("error_cases.*.group_results", "error_cases.*.group_flip_counts"),
    ("C4.2", 4): ("general_rule", "error_cases.*.group_flip_counts"),            # the per-group parity pattern IS the answer; which cases slipped past is the premise
    ("C4.2", 5): ("error_cases.case_F_D1_D2_D4", "error_cases.case_G_D1_D2_D3"),  # the counterexamples to the claim under test
    # C4.3 - M01 asks what an added group must do: the criterion is conceptual, not a fact value.
    ("C4.3", 2): ("additional_check_alternatives.candidate_A.target_group_results", "additional_check_alternatives.candidate_A.new_group_target_flip_count"),
    ("C4.3", 3): ("additional_check_alternatives.candidate_B.target_group_results", "additional_check_alternatives.candidate_B.new_group_target_flip_count"),
    ("C4.3", 4): ("reverse_target",),                                              # the counterexample the learner is asked to look for
    ("C4.3", 5): ("transfer_arrangement.cases.X1_only", "transfer_arrangement.cases.X1_and_T.group_results",
                  "transfer_arrangement.cases.X1_and_T.group_flip_counts"),
}


def _parts(move):
    section, pedagogy, number = move["id"].split("-")
    return section, pedagogy, int(number[1:])


def applies(move) -> bool:
    """True for every C4 guided move: its question-stage card is always neutralised, even where no fact is withheld."""
    section, pedagogy, _ = _parts(move)
    return section.startswith("C4.") and pedagogy == "P2"


def _delete(node, path):
    head, *rest = path
    if not isinstance(node, dict):
        return
    keys = list(node) if head == "*" else ([head] if head in node else [])
    for key in keys:
        if not rest:
            node.pop(key, None)
        elif isinstance(node.get(key), dict):
            _delete(node[key], rest)


def withheld_paths(move) -> tuple[str, ...]:
    section, _, number = _parts(move)
    return WITHHELD.get((section, number), ())


def question_stage_facts(move, facts):
    result = copy.deepcopy(facts)
    for dotted in withheld_paths(move):
        _delete(result, dotted.split("."))
    return result


def question_stage_card(move, card):
    result = copy.deepcopy(card)
    result["delivery_requirement"] = NEUTRAL_REQUIREMENT
    section, _, number = _parts(move)
    premise = PREMISE.get((section, number))
    result["instructional_action"] = (premise + SUFFIX) if premise else NEUTRAL_ACTION
    return result
