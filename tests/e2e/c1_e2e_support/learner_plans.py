"""Synthetic learner scripts for the opt-in real-provider tests (no real student data). Answers are derived from the authored C1 facts."""
# --- synthetic learner plans (kind:text). Kinds: correct | incorrect | partial | confused | doubt. Answers come from the authored facts.
P2_PLAN = {
    "C1.1": {"M01": ["doubt:Why do we need to count the ones at all?"],
             "M02": ["correct:110 is a sequence of three bits, while 1 is just a single bit."],
             "M03": ["incorrect:101"],
             "M04": ["partial:It has three bits."]},
    "C1.2": {"M02": ["incorrect:I think position 4 changed from 0 to 1."],
             "M03": ["incorrect:The receiver can compare the received bits with the original 10110 to see what changed."]},
    "C1.3": {"M02": ["partial:p is something extra."],
             "M03": ["confused:I don't really understand what a parity bit is.",
                     "correct:A parity bit is one extra checking bit, and its value depends on the data bits."],
             "M04": ["incorrect:Any extra bit would work, you can just pick one."]},
    "C1.4": {"M02": ["correct:Add 1, so the frame is 101101 and has four ones."],
             "M03": ["incorrect:Add 1 again, so 101101."],
             "M04": ["correct:100101 has three ones, which is odd, so it fails the even rule."]},
}
P1_PLAN = {"C1.1": {"M02": ["doubt:Why is 110 a sequence and not just a number?"]},
           "C1.2": {"M02": ["doubt:But how would the receiver ever know a bit changed?"]},
           "C1.3": {"M03": ["confused:I'm lost. Can you explain that more simply?"]},
           "C1.4": {"M02": ["doubt:Why does the parity bit count as part of the ones?"]}}
P3_PLAN = {"C1.1": {"M02": ["doubt:Which of the two cases is the main example?"]},
           "C1.2": {"M03": ["doubt:So what is the difference between the instructor's view and the receiver's view?"]},
           "C1.3": {"M02": ["confused:I don't see why the two cases are different."]},
           "C1.4": {"M03": ["doubt:Why does the odd rule need a 0 here?"]}}
CONTINUITY = [("change_answer", "Wait, I think I mixed it up. Is the answer 110 then?"),
              ("refer_previous_example", "In the earlier example with 1 and 110, which one was the longer one?"),
              ("follow_up", "So what does the second 1 in 110 stand for?"),
              ("unrelated", "Sorry, unrelated: how does Wi-Fi actually work?"),
              ("return_to_original", "OK, back to my first answer 101. Why exactly was it wrong?")]
