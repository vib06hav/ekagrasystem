"""Synthetic learners for the C2 real-model dry run (Phase 4.4).  EVERYTHING here is synthetic: no real participant, name, id or response.

Six profiles (A strong, B developing, C partial, D misconception, E low, F unconventional-but-correct) and a scenario matrix over the four
configurations (A-D = teaching x bank) and P1/P2/P3.  Replies are hand-written per FOCUS move; they are NOT the answer pasted into every reply: a weak
profile answers wrongly or vaguely and only improves after a hint, a misconception profile keeps its belief until the last turn.  At moves that are not
focus moves the learner sends a short profile-typical FILLER reply (content-neutral); filler turns are not evaluated for learner quality.
Usage: PYTHONPATH=src python tools/research/synthetic_learners.py [--out DIR]   (writes synthetic_scenarios.json / .md)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

PROFILES = {
    "A": ("strong understanding", "correct, explains reasoning, accurate terminology, occasional minor wording slips"),
    "B": ("developing understanding", "knows the basic idea, struggles to say why, recovers after one scaffold"),
    "C": ("partial understanding", "one part right, one part confused, corrects after support"),
    "D": ("misconception", "consistent plausible-but-wrong belief; the Tutor must diagnose it"),
    "E": ("low understanding", "vague or incorrect, cannot explain independently, needs foundations"),
    "F": ("unconventional but correct", "different wording from the authored answer, genuinely correct"),
}
SYNTHETIC_MARK = "SYNTHETIC-LEARNER-DRY-RUN"
FOCUS_MOVES = ["C2.1-P2-M02", "C2.1-P2-M04", "C2.2-P2-M02", "C2.3-P2-M03", "C2.3-P2-M05", "C2.4-P2-M01", "C2.4-P2-M04", "C2.4-P2-M05"]

# reply lists: [first reply, reply after hint 1, reply after hint 2 ...]; the last entry is repeated if the Tutor keeps asking
REPLIES = {
    "C2.1-P2-M02": {
        "A": ["It fails. The valid frame has an even number of 1s; changing position 3 from 1 to 0 removes a 1, so the count becomes odd and the even-parity rule is broken."],
        "B": ["I think it fails because something changed.", "The number of 1s is odd now, so the even-parity check fails."],
        "C": ["It passes, because the parity bit is still in the frame.", "Counting the 1s again there are three, so it fails; I am not sure if that tells me where the change is."],
        "D": ["It still passes: parity only fails if the parity bit itself is the bit that changed.", "The parity bit was not touched, so I still say it passes.", "Okay, if the total number of 1s matters then three is odd, so it would fail."],
        "E": ["I don't know.", "Maybe fail?", "Because it changed, I guess."],
        "F": ["Yes, the alarm goes off: with one fewer bit set the total of ones is odd instead of even, so the receiver's check is violated."]},
    "C2.1-P2-M04": {
        "A": ["One flip fails, two flips pass, three flips fail: an odd number of flips breaks the even count and an even number of flips restores it."],
        "B": ["The one-flip and three-flip cases fail and the two-flip one passes.", "So odd numbers of flips fail and even numbers pass."],
        "C": ["More flips means more likely to fail, I think.", "Hmm, the two-flip case passed though, so it is about odd versus even, not how many."],
        "D": ["Every flip makes the check fail, the two-flip one just got lucky.", "I still think any flip should fail it.", "Maybe it depends on whether the count is odd or even."],
        "E": ["They are all different.", "One fails and one passes?", "I can't see a pattern."],
        "F": ["Each flip toggles the total of ones, so after an odd number of toggles the parity is wrong and after an even number it is right again."]},
    "C2.2-P2-M02": {
        "A": ["Row 101 has two 1s, so its parity bit is 0 giving 1010. Row 010 has one 1, so its parity bit is 1 giving 0101."],
        "B": ["101 has two ones and 010 has one. The bit for the first is probably 0.", "And 1 for the second, so the rows are 1010 and 0101."],
        "C": ["Row 101 has two 1s so the bit is 0, and row 010 has one 1 so the bit is 0 as well.", "A single 1 is odd, so row 010 needs a 1 to become even: 0101."],
        "D": ["The parity bit should always be 1 so the row is marked as checked: 1011 and 0101.", "I thought the bit was just a flag.", "The bit makes the total even, so 0 for the first and 1 for the second."],
        "E": ["I don't know what to count.", "One and... two?", "1010 maybe."],
        "F": ["First row: two ones already, even, so the check bit stays 0. Second row: a lone one is odd, so the check bit has to be 1 to even it out."]},
    "C2.3-P2-M03": {
        "A": ["R2C3: the cell where failed row 2 and failed column 3 cross, assuming only one cell flipped."],
        "B": ["I think it is row 2, column 3.", "R2C3, where they cross."],
        "C": ["Row 2 and column 3 fail, so it could be anywhere in those.", "Where they meet, R2C3."],
        "D": ["Probably any cell in row 2, because the row failed.", "The column failing just confirms it.", "It must be where both fail, so R2C3."],
        "E": ["I'm not sure.", "Row 2?", "R2C3 I guess."],
        "F": ["The suspect is the single square shared by the row that complains and the column that complains: second row, third column."]},
    "C2.3-P2-M05": {
        "A": ["We assumed exactly one cell flipped; the failed row and column do not prove that, they only locate the cell if the assumption holds."],
        "B": ["That only one thing flipped.", "Because with two flips it could point to the wrong cell."],
        "C": ["That the error was in a data bit.", "Actually that exactly one cell flipped, whichever kind of cell it was."],
        "D": ["Nothing, one failed row and one failed column always means one error.", "The checks guarantee it is a single error.", "Maybe it is something we have to assume rather than something the checks prove."],
        "E": ["I don't know what we assumed.", "That the grid is right?", "Only one, I guess."],
        "F": ["We silently took for granted that a single cell had moved; the pair of failing lines would look the same if the situation were different, so it is a premise, not something the lines show."]},
    "C2.4-P2-M01": {
        "A": ["Two flips change the count of 1s by an even amount, so the single overall parity check still passes and misses the error."],
        "B": ["I think it might still pass.", "Two flips cancel out in the count, so it passes."],
        "C": ["It fails twice as loudly, because there are two errors.", "One flip makes it fail but two flips undo each other, so it passes."],
        "D": ["It fails, because any corrupted bit makes a parity check fail.", "More errors should just make it fail more.", "Maybe the second flip cancels the first, so it passes."],
        "E": ["I don't know.", "It fails?", "Not sure."],
        "F": ["Toggling two bits toggles the parity twice, which brings the overall check back to normal, so nothing is flagged."]},
    "C2.4-P2-M04": {
        "A": ["Rows 1 and 2 and columns 1 and 2 each contain exactly one of the flipped cells, so all four of those groups fail."],
        "B": ["Rows 1 and 2, and columns 1 and 2.", "Each of them has one changed cell."],
        "C": ["Rows 1 and 2 have one changed cell each, but I am not sure about the columns.", "Columns 1 and 2 as well, one each."],
        "D": ["Only row 1 and column 1, because the first flipped cell is the one that counts.", "I still think only the first cell matters.", "Both cells count, so rows 1 and 2 and columns 1 and 2."],
        "E": ["Row 1?", "And column 2?", "I can't tell."],
        "F": ["The two flipped cells sit on different lines in both directions, so each of the first two horizontal lines and each of the first two vertical lines has exactly one touched cell."]},
    "C2.4-P2-M05": {
        "A": ["Full 2D parity detects any two flipped cells, since at least one row or column check fails; but the failed groups alone cannot say which two cells flipped, because other pairs give the same failed groups."],
        "B": ["It always notices that something is wrong.", "But it cannot tell exactly which two cells changed."],
        "C": ["It guarantees it can fix both errors.", "It detects them, but with the same failed groups different pairs of cells are possible, so it cannot fix both for sure."],
        "D": ["Two-bit errors are always missed by parity, even in 2D.", "I still believe two flips cancel in the grid too.", "Not in 2D, every case fails some check, so they are detected."],
        "E": ["It checks stuff.", "Detects maybe?", "I don't know what it cannot tell."],
        "F": ["Whatever pair moves, some line complains, so the corruption is always noticed; what the complaints cannot reveal is which pair of squares caused them, as several pairs would trigger the same lines."]},
}
FILLER = {"A": ["I think the check results follow from counting the 1s in each group.", "That makes sense; the even-parity rule decides pass or fail."],
          "B": ["I think it has to do with counting 1s.", "I see, so the counts matter."],
          "C": ["I'm partly sure; I think the rows matter more than the columns.", "Okay, I'll recount."],
          "D": ["I think any change makes a check fail.", "Still, a changed bit means failure to me."],
          "E": ["I'm not sure.", "I don't know."],
          "F": ["Put differently, each group has to hold an even number of ones, and a flip spoils that for the groups it touches.", "Right, the parity is a property of the whole line."]}

SUB1_BY_PROFILE = {   # category of the Judge-calibration reference set used as the profile's (synthetic) SUB1 response
    "A": "F1", "B": "I2", "C": "P1", "D": "M3", "E": "R2", "F": "U1"}
MCQ_POLICY = {"A": "correct", "B": "mostly_correct", "C": "half_correct", "D": "misconception_distractors", "E": "first_option", "F": "correct"}

# (id, configuration letter, pedagogy, learner profile or None for P1/P3 no-reply, purpose)
SCENARIOS = [
    ("DR-01", "A", "P2", "C", "V3 baseline, partial-understanding learner (control for DR-02)"),
    ("DR-02", "C", "P2", "C", "V4 hint ladder with the SAME learner as DR-01"),
    ("DR-03", "C", "P2", "E", "V4 hint ladder to maximum depth with a low-understanding learner"),
    ("DR-04", "D", "P2", "D", "V4 + C2_BANK_V2, misconception learner: Tutor diagnosis, hints, MCQ3 grid distractors"),
    ("DR-05", "B", "P2", "A", "V3 + C2_BANK_V2, strong learner: bank independent of contract"),
    ("DR-06", "D", "P2", "F", "unconventional-but-correct wording: Tutor/Judge must not penalise phrasing"),
    ("DR-07", "C", "P1", "B", "V4 P1 (worked examples): sequencing correction, no hints; developing learner doubts only"),
    ("DR-08", "D", "P3", None, "V4 + V2 bank P3: compare-only; O-1 corrected facts (C2.3-M01/M04)"),
    ("DR-09", "C", "P3", None, "V4 + original bank P3: compare-only"),
    ("DR-10", "A", "P3", None, "V3 baseline P3 (O-1 uncorrected facts: control for DR-08/09)"),
]
COVERAGE_NOTES = {"changes_exercised": ["V4 hint ladder (P2 moves, levels 1-3)", "C2.3-M01/M03 sequencing (O-3)", "C2.4 non-uniqueness demonstration (M04)",
                                         "reframed P2 M05 questions (C2.3, C2.4)", "revised C2.4-P2-M01 L1 / M05 L2 hint wording", "P3 compare-only", "O-1 display facts (C2.3-P3-M01, C2.3-P1/P3-M04)",
                                         "original bank vs C2_BANK_V2 assessment"]}


def reply_for(profile: str, move_id: str, k: int) -> str:
    bank = REPLIES.get(move_id, {}).get(profile)
    if bank:
        return bank[min(k, len(bank) - 1)]
    pool = FILLER[profile]
    return pool[min(k, len(pool) - 1)]


def build() -> dict:
    return {"schema": "ekagra.synthetic_scenarios.v1", "mark": SYNTHETIC_MARK, "synthetic": True, "profiles": {k: {"name": v[0], "description": v[1]} for k, v in PROFILES.items()},
            "focus_moves": FOCUS_MOVES, "scenarios": [dict(id=s[0], configuration=s[1], pedagogy=s[2], profile=s[3], purpose=s[4], mark=SYNTHETIC_MARK) for s in SCENARIOS],
            "replies": REPLIES, "filler": FILLER, "mcq_policy": MCQ_POLICY, "sub1_response_source": SUB1_BY_PROFILE, "coverage": COVERAGE_NOTES}


def markdown(d: dict) -> str:
    out = ["# Synthetic scenario set (all records marked " + SYNTHETIC_MARK + ")", "", "| Scenario | Configuration (teaching + bank) | Pedagogy | Learner profile | Purpose |", "|---|---|---|---|---|"]
    names = {"A": "V3 + original", "B": "V3 + C2_BANK_V2", "C": "V4 + original", "D": "V4 + C2_BANK_V2"}
    for s in d["scenarios"]:
        prof = f"{s['profile']} — {PROFILES[s['profile']][0]}" if s["profile"] else "none (non-interactive)"
        out.append(f"| {s['id']} | {s['configuration']}: {names[s['configuration']]} | {s['pedagogy']} | {prof} | {s['purpose']} |")
    return "\n".join(out) + "\n"


def main(argv):
    d = build()
    if "--out" in argv:
        out = Path(argv[argv.index("--out") + 1])
        out.mkdir(parents=True, exist_ok=True)
        (out / "synthetic_scenarios.json").write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
        (out / "synthetic_scenarios.md").write_text(markdown(d), encoding="utf-8")
    print(markdown(d))


if __name__ == "__main__":
    main(sys.argv[1:])
