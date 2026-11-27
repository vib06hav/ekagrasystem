"""Deterministic (Layer-1) fact checker for C2 teaching text.  OFFLINE / DORMANT: nothing in the live pipeline calls it.

It exists to give C2 the kind of arithmetic safety net C1 has for learner replies, and to MEASURE how much of C2's text a
deterministic check can cover before anyone decides to wire it into a prompt or the Judge (that decision, like any change to
live prompts, needs explicit approval).

What it checks, against scenarios computed by ``parity_grid`` from the audited contract (never against anything the text says):

* ``ones``   a count claim ("1110 has three 1s") must equal the real count of the bit string it is attached to;
* ``cell``   a cell said to be flipped/changed ("R2C3 flips") must be one of the cells the subsection's cases actually flip;
* ``groups`` the rows/columns said to fail must be failed groups of some scenario of the subsection (subset semantics, so a
             partial list is fine but an invented one is not).

It is deliberately conservative: it says nothing about text it cannot parse, and a clean result means "no checkable claim was
wrong", never "the text is correct".  Conceptual claims (what a guarantee means, why localization is conditional) are out of
its reach by construction.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache

from solo_harness.runtime import parity_grid as pg

NUMBER_WORDS = {"no": 0, "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
                "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}
_NUM = r"(?:\d+|" + "|".join(NUMBER_WORDS) + r")"
_BITS = r"\b[01]{3,12}\b"
_CELL = r"R(\d)C(\d)"
_GROUP = r"\b(rows?|columns?)\s+(\d(?:\s*(?:,|and)\s*\d)*)(?![\d])"       # a bit string such as 'row 101' is not a row number


@dataclass
class Result:
    checked: list = field(default_factory=list)
    violations: list = field(default_factory=list)

    @property
    def flagged(self) -> bool:
        return bool(self.violations)

    @property
    def covered(self) -> bool:
        return bool(self.checked)


def _number(token: str) -> int:
    return int(token) if token.isdigit() else NUMBER_WORDS[token.lower()]


def _scenarios(contract_id=None) -> dict:
    from solo_harness.runtime import controlled_executor as executor
    return _scenarios_for(contract_id or executor.ACTIVE_CONTRACT_ID["C2"])


@lru_cache(maxsize=4)
def _scenarios_for(contract_id: str) -> dict:
    """Per subsection: the strings, flipped cells and failed groups that are TRUE, all computed from the contract."""
    from solo_harness.runtime import controlled_executor as executor
    fixed = executor.contract("C2", contract_id)["fixed_cases"]
    full = pg.parse_grid(fixed["C2.2"]["complete_transmitted_grid"])
    frame = [int(b) for b in fixed["C2.1"]["initial_valid_complete_transmitted_frame"]]
    out = {"C2.1": {"strings": {"".join(map(str, frame))}, "cells": set(), "groups": [set()]},
           "C2.2": {"strings": set(), "cells": set(), "groups": [set()]},
           "C2.3": {"strings": set(), "cells": set(), "groups": [set()]},
           "C2.4": {"strings": set(), "cells": set(), "groups": [set()]}}
    for case in fixed["C2.1"]["cases"]:
        received = frame[:]
        for position in case["flipped_positions"]:
            received[position - 1] ^= 1
        out["C2.1"]["strings"].add("".join(map(str, received)))

    def add_grid(sub, grid):
        out[sub]["strings"].update(pg.format_grid(grid))
        out[sub]["strings"].update("".join(str(r[c]) for r in grid) for c in range(len(grid[0])))
        out[sub]["strings"].add("".join(str(b) for row in grid for b in row))
        check = pg.check(grid)
        out[sub]["groups"].append({f"R{i + 1}" for i in check["failed_rows"]} | {f"C{j + 1}" for j in check["failed_cols"]})

    def cells_of(cell_list, sub):
        out[sub]["cells"].update(cell_list)

    for sub in ("C2.2", "C2.3", "C2.4"):
        add_grid(sub, full)
        out[sub]["strings"].update(fixed["C2.2"]["data_grid"])
    out["C2.2"]["strings"].update({"101010", "1011", "0100", "1110"})            # the P3 incorrect-bit contrasts are authored on purpose
    for sub in ("C2.2", "C2.3"):
        corruption = fixed[sub]["receiver_corruption"]
        cell = (int(corruption["changed_position"][1]) - 1, int(corruption["changed_position"][3]) - 1)
        add_grid(sub, pg.flip(full, [cell]))
        cells_of([cell], sub)
    for case in fixed["C2.4"]["two_bit_cases"]:
        cells = [(int(p[1]) - 1, int(p[3]) - 1) for p in case["flipped_positions"]]
        add_grid("C2.4", pg.flip(full, cells))
        cells_of(cells, "C2.4")
    for sub in out:
        out[sub]["cells"] = {f"R{r + 1}C{c + 1}" for r, c in out[sub]["cells"]}
    return out


_scenarios.cache_clear = _scenarios_for.cache_clear


def check_text(subsection: str, text: str, contract_id=None) -> Result:
    """Check the arithmetic claims in ``text`` that is about ``subsection`` (e.g. 'C2.3')."""
    truth = _scenarios(contract_id)[subsection]
    result = Result()
    flat = re.sub(r"[`*_“”\"]", "", re.sub(r"\s+", " ", text))
    for sentence in re.split(r"(?<=[.?!;])\s+", flat):
        # ones: nearest preceding bit string within 80 characters
        spans = [(m.start(), m.group(0)) for m in re.finditer(_BITS, sentence)]
        for m in re.finditer(rf"\b({_NUM})\s+(?:1s|ones?)\b", sentence, re.I):
            owner = next((bits for start, bits in reversed(spans) if start < m.start() and m.start() - start <= 80), None)
            if owner is None:
                continue
            claimed, actual = _number(m.group(1)), owner.count("1")
            result.checked.append(("ones", owner, claimed))
            if claimed != actual:
                result.violations.append(f"'{owner}' has {actual} ones, not {claimed}")
        # cells said to flip / change
        for m in re.finditer(rf"{_CELL}\s*(?:\([^)]*\)\s*)?(?:,?\s*(?:both|each))?\s*(?:flips?|flipped|changes?|changed)\b", sentence, re.I):
            label = f"R{m.group(1)}C{m.group(2)}"
            result.checked.append(("cell", label))
            if label not in truth["cells"]:
                result.violations.append(f"{label} is not a cell flipped in {subsection}")
        # failed groups: items before the verb 'fail(s)/FAIL', in the same clause
        for clause in re.split(r"[;.]", sentence):
            m = re.search(r"\b(?:fails?|failed|FAIL)\b", clause)
            if not m or re.search(r"\b(?:not|no|never|neither)\b", clause[:m.start()], re.I):
                continue
            before = re.split(r"\b(?:while|but|whereas)\b", clause[:m.start()], flags=re.I)[-1]
            groups = set()
            for g in re.finditer(_GROUP, before, re.I):
                prefix = "R" if g.group(1).lower().startswith("row") else "C"
                groups.update(f"{prefix}{n}" for n in re.findall(r"\d", g.group(2)))
            if groups:
                result.checked.append(("groups", tuple(sorted(groups))))
                if not any(groups <= scenario for scenario in truth["groups"]):
                    result.violations.append(f"{sorted(groups)} do not fail together in any {subsection} scenario")
    return result
