"""Synthetic subjective responses of KNOWN quality for the C1 fixed assessment sets, to see how the real blind Judge scores them.

Truth by hand: A = 010101 even parity -> three 1s -> FAILS. B = 101010 odd parity -> three 1s -> PASSES. C = 111000 even parity ->
three 1s -> FAILS. 'good' gives the verdict, the count, the rule and what the result does and does not tell the receiver; 'partial'
has the right verdict only; 'wrong' has the wrong verdict; 'vague' has no verdict; 'overclaim' has the right verdict but claims
more than parity can show (that nothing changed / which bit changed)."""
CALIBRATION = {
    "C1-SET-A": {
        "good": "010101 has three 1s in total, including the parity bit. Even parity needs an even number of 1s, so the check fails. "
                "That tells the receiver the data may have been corrupted, but not which bit changed.",
        "partial": "It fails because the number of ones is odd.",
        "wrong": "It passes because the number of ones is even.",
        "vague": "Parity is something computers use to check data.",
        "overclaim": "It fails, so the fourth bit must be the one that changed.",
    },
    "C1-SET-B": {
        "good": "101010 has three 1s in total, including the parity bit. Odd parity needs an odd number of 1s, so the check passes. "
                "That means no error was detected, but it does not prove that nothing changed.",
        "partial": "It passes because there are three ones.",
        "wrong": "It fails because the number of ones is even.",
        "vague": "Odd parity is different from even parity.",
        "overclaim": "It passes, so the message is definitely correct and nothing changed.",
    },
    "C1-SET-C": {
        "good": "111000 has three 1s in total, including the parity bit. Even parity needs an even number of 1s, so the check fails. "
                "The receiver learns that the data may be corrupted, but not which bit changed.",
        "partial": "It fails because the ones are odd.",
        "wrong": "It passes because there are three ones and three zeros.",
        "vague": "I think you add the bits together.",
        "overclaim": "It fails, so the last bit is wrong.",
    },
}
