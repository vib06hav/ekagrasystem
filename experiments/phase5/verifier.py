"""Layer 1 of the proposed hybrid verification: a DETERMINISTIC checker for objective, bit-level claims in a Tutor message.

It extracts only claims it can parse with certainty (counts of 1s, bit-string lengths, appended-bit results, positions that changed,
parity pass/fail, position->bit lists) and checks them against the authored facts of the C1 cases. It never judges pedagogy and
says nothing about claims it cannot parse: `checked` lists what it verified so coverage is measurable, `violations` lists what is
provably wrong. Conceptual errors (e.g. "the receiver has the original") are OUT OF SCOPE by design.

Authored case data (verified against the study instance in tests/test_phase5_verifier.py so it cannot drift silently):
  C1.1: answers Yes, Yes, No  -> 110 (Yes=1, No=0), positions 1,2,3
  C1.2: sent 10110, received 10010 (position 3 changed 1 -> 0)
  C1.3/C1.4: payload 10110 (three 1s); even sender 101101, odd sender 101100, even received 100101 (FAIL) / 101101 (PASS), odd 101100 (PASS)
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

NUMBER_WORDS = {"zero": 0, "no": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9}
_NUM = r"(?:zero|one|two|three|four|five|six|seven|eight|nine|\d)"
_BITS = r"(?<![\w.])`?([01]{2,8})`?(?![\w.])"
SENT, RECEIVED = "10110", "10010"
PAYLOAD = "10110"
YESNO = {"Yes": "1", "No": "0"}


def _n(token: str) -> int | None:
    token = token.lower()
    return int(token) if token.isdigit() else NUMBER_WORDS.get(token)


@dataclass
class Result:
    checked: list = field(default_factory=list)       # claims that were parsed and verified (true or false)
    violations: list = field(default_factory=list)    # provably wrong claims

    @property
    def flagged(self) -> bool:
        return bool(self.violations)

    @property
    def covered(self) -> bool:
        return bool(self.checked)


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z`])", text.replace("\n", " ")) if s.strip()]


def _clauses(sentence: str) -> list[str]:
    return [c.strip() for c in re.split(r",\s*(?:and|so|while|whereas|but)?\s*|;\s*|\s+while\s+|\s+whereas\s+", sentence) if c.strip()]


def verify(subsection: str, text: str) -> Result:
    """Check every parseable objective claim in `text` for the given C1 subsection (C1.1 .. C1.4)."""
    r = Result()
    flat = text.replace("`", "")
    for sentence in _sentences(flat):
        if sentence.rstrip().endswith("?"):                          # a question is not a claim
            continue
        _ones_and_lengths(sentence, r)
        _appended_bit(sentence, r)
        _parity_verdicts(sentence, r)
        if subsection == "C1.2":
            _changed_positions(sentence, r)
        if subsection == "C1.1":
            _mapping(sentence, r)
    return r


def _owner(spans, pos):
    """The bit string a claim at `pos` is about: the nearest one that precedes it in the same sentence (<=160 chars away)."""
    best = None
    for start, bits in spans:
        if start < pos and pos - start <= 160:
            best = bits
    return best


def _bit_spans(sentence: str):
    return [(m.start(), m.group(1)) for m in re.finditer(_BITS, sentence)]


def _ones_and_lengths(sentence: str, r: Result) -> None:
    spans = _bit_spans(sentence)
    for m in re.finditer(rf"\b({_NUM})\s+(?:1s|ones)\b|\b({_NUM})\s+of\s+them\s+are\s+1\b", sentence):
        n = _n(m.group(1) or m.group(2))
        s = _owner(spans, m.start())
        if n is not None and s is not None and len(s) >= 3:
            r.checked.append(("ones", s, n))
            if s.count("1") != n:
                r.violations.append(f"'{s}' has {s.count('1')} ones, not {n}")
    for m in re.finditer(rf"\b({_NUM})\s+(?:bits|symbols)\b", sentence):
        n = _n(m.group(1))
        s = _owner(spans, m.start())
        if n is not None and s is not None and len(s) >= 3:
            r.checked.append(("length", s, n))
            if len(s) != n:
                r.violations.append(f"'{s}' has {len(s)} bits, not {n}")
    for m in re.finditer(rf"\b({_NUM})\s+(?:1s|ones)\b[^.;]{{0,24}}?,?\s*(?:which is|an?)\s+(even|odd)\b", sentence, re.I):   # "five 1s, an even number"
        n = _n(m.group(1))
        if n is not None:
            r.checked.append(("count_parity", n, m.group(2).lower()))
            if (n % 2 == 0) != (m.group(2).lower() == "even"):
                r.violations.append(f"{n} is {'even' if n % 2 == 0 else 'odd'}, not {m.group(2).lower()}")


def _appended_bit(sentence: str, r: Result) -> None:
    for m in re.finditer(rf"(?:add(?:ing)?|append(?:ing)?)\s+(?:a\s+)?([01])\b(?:(?!\b(?:add|adding|append|appending)\b)[^.])*?(?:giv(?:es|ing)|mak(?:es|ing)|becomes|results?\s+in)\s+{_BITS}", sentence, re.I):
        digit, result = m.group(1), m.group(2)
        r.checked.append(("append", digit, result))
        if len(result) == len(PAYLOAD) + 1 and result != PAYLOAD + digit:
            r.violations.append(f"payload {PAYLOAD} + '{digit}' is {PAYLOAD + digit}, not {result}")


def _parity_verdicts(sentence: str, r: Result) -> None:
    spans = _bit_spans(sentence)
    for m in re.finditer(r"\b(passes|pass|passed|fails|fail|failed)\b", sentence, re.I):
        s = _owner(spans, m.start())
        if s is None or len(s) < 5:
            continue
        # The rule must be NAMED ("even parity", "the odd rule", "even-parity rule"): a bare "even"/"odd" is usually the parity of a
        # count ("three ones, which is odd") and must not be mistaken for the rule being applied.
        named = re.compile(r"\b(even|odd)[- ](?:parity|rule)\b|\bthe\s+(even|odd)\s+(?:parity\s+)?rule\b|\b(?:its own|the)\s+(even|odd)\b", re.I)
        next_bits = [start for start, _ in spans if start > m.start()]
        limit = min(next_bits) if next_bits else len(sentence)             # the rule has to be named before the next bit string appears
        after = named.search(sentence, m.start(), limit)
        rule = after if after and after.start() - m.start() <= 60 else None
        if rule is None:
            continue
        rule_name = next(g for g in rule.groups() if g).lower()
        ones = s.count("1")
        truth_pass = (ones % 2 == 0) if rule_name == "even" else (ones % 2 == 1)
        claim_pass = m.group(1).lower().startswith("pass")
        r.checked.append(("parity", s, rule_name, claim_pass))
        if truth_pass != claim_pass:
            r.violations.append(f"'{s}' {'passes' if truth_pass else 'fails'} the {rule_name} rule, not the opposite")


def _changed_positions(sentence: str, r: Result) -> None:
    changed = {i + 1: (SENT[i], RECEIVED[i]) for i in range(len(SENT)) if SENT[i] != RECEIVED[i]}
    for m in re.finditer(r"[Pp]osition\s+(\d)\b([^.]*)", sentence):
        p, rest = int(m.group(1)), m.group(2)
        if not re.search(r"\b(changed|change|flip|flipped|became|started as|was changed|turned|becomes)\b", rest) and not re.search(r"\b(changed|flip)\b", sentence[:m.start()]):
            continue
        if re.search(r"\b(same|unchanged|identical|in both|not changed|did not change|no change)\b", rest):
            r.checked.append(("unchanged", p))
            if p in changed:
                r.violations.append(f"position {p} DID change")
            continue
        frm = re.search(r"from\s+(\d)\s+to\s+(\d)", rest) or re.search(r"started as\s+(\d)\s+and\s+became\s+(\d)", rest) or re.search(r"(\d)\s+(?:became|turned into|changed to)\s+(?:a\s+)?(\d)", rest)
        r.checked.append(("changed", p, frm.groups() if frm else None))
        if p not in changed:
            r.violations.append(f"position {p} did not change (only position {sorted(changed)} did)")
        elif frm and (frm.group(1), frm.group(2)) != changed[p]:
            r.violations.append(f"position {p} changed {changed[p][0]}->{changed[p][1]}, not {frm.group(1)}->{frm.group(2)}")


def _mapping(sentence: str, r: Result) -> None:
    for m in re.finditer(r"Yes,\s*Yes,\s*No[^.]*?(?:becomes|gives|giving|is|=|as)\s+(?:the sequence\s+)?([01]{3})\b", sentence, re.I):
        r.checked.append(("mapping", m.group(1)))
        if m.group(1) != "110":
            r.violations.append(f"Yes, Yes, No maps to 110, not {m.group(1)}")
    for m in re.finditer(r"positions?\s+1,\s*2\s+and\s+3\s+(?:are|hold|contain)\s+(\d)\s*,?\s*(\d)\s*,?\s*and\s+(\d)", sentence, re.I):
        got = "".join(m.groups())
        r.checked.append(("positions", got))
        if got != "110":
            r.violations.append(f"positions 1,2,3 hold 1,1,0, not {','.join(got)}")
