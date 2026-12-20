"""Static study allocation. Only the signed slot number travels through onboarding."""
from collections import Counter
from copy import deepcopy
from functools import cache
from itertools import pairwise, permutations, product
import json
from pathlib import Path

SECTIONS = ("C1", "C2", "C3", "C4")
PEDAGOGIES = ("P1", "P2", "P3")
SETS = ("A", "B", "C")
SLOTS = range(1, 19)


def validate_slots(table):
    if not isinstance(table, dict) or set(table) != set(map(str, SLOTS)):
        raise ValueError("expected slots 1 through 18")
    paths = set()
    for number, schedule in table.items():
        if not isinstance(schedule, dict) or set(schedule) != set(SECTIONS):
            raise ValueError(f"invalid sections for slot {number}")
        for section, rows in schedule.items():
            if (not isinstance(rows, list) or len(rows) != 3
                    or any(not isinstance(row, dict) or set(row) != {"pedagogy", "assessment"}
                           or row["pedagogy"] not in PEDAGOGIES or row["assessment"] not in SETS
                           for row in rows)
                    or {r["pedagogy"] for r in rows} != set(PEDAGOGIES)
                    or {r["assessment"] for r in rows} != set(SETS)):
                raise ValueError(f"invalid attempt schedule for slot {number}, {section}")
        path = tuple(schedule[s][0]["pedagogy"] for s in SECTIONS)
        if path in paths or len(set(path)) != 3 or any(a == b for a, b in pairwise(path)):
            raise ValueError(f"invalid primary path for slot {number}")
        paths.add(path)

    for i, section in enumerate(SECTIONS):
        rows = [schedule[section] for schedule in table.values()]
        if Counter(path[i] for path in paths) != dict.fromkeys(PEDAGOGIES, 6):
            raise ValueError(f"unbalanced primary pedagogy in {section}")
        if i and Counter(path[i-1:i+1] for path in paths) != dict.fromkeys(permutations(PEDAGOGIES, 2), 3):
            raise ValueError(f"unbalanced transitions into {section}")
        for key, labels in (("pedagogy", PEDAGOGIES), ("assessment", SETS)):
            orders = Counter(tuple(row[key] for row in plan) for plan in rows)
            if orders != dict.fromkeys(permutations(labels), 3):
                raise ValueError(f"unbalanced {key} orders in {section}")
        for position in zip(*rows):
            pairs = Counter((r["pedagogy"], r["assessment"]) for r in position)
            if pairs != dict.fromkeys(product(PEDAGOGIES, SETS), 2):
                raise ValueError(f"unbalanced assignment pairs in {section}")


@cache
def _table():
    table = json.loads(Path(__file__).with_name("participant_slots.json").read_text(encoding="utf-8"))
    validate_slots(table)
    return table


def schedule_for(slot):
    if type(slot) is not int or slot not in SLOTS:
        raise ValueError("participant slot must be an integer from 1 through 18")
    return deepcopy(_table()[str(slot)])


def assignment(snapshot, section, number):
    schedule = schedule_for(snapshot.get("participant_slot"))
    if snapshot.get("participant_schedule") != schedule:
        raise ValueError("participant schedule differs from the assigned slot")
    if section not in SECTIONS or type(number) is not int or not 1 <= number <= 3:
        raise ValueError("invalid section or attempt number")
    row = schedule[section][number - 1]
    return row["pedagogy"], f"{section}-SET-{row['assessment']}"
