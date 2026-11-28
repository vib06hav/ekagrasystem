"""Self-contained arithmetic for C2 claim validation (even parity, 6-bit frames, 3x4 grids).

Deliberately written WITHOUT importing ``parity_grid``, the visual model, the contract builders or ``tools/research/c2_content_integrity.py``: the runtime
validator must not share an implementation (and therefore a bug) with the thing that generates the facts, nor with the offline content audit.  A
differential test (``tests/test_c2_phase45_math_independence.py``) compares this module with the audit's arithmetic on exhaustive/random inputs.

Conventions (project-wide): even parity; bit positions are 1-based, counted left to right; grid cells are ``R<row>C<col>``, 1-based.
"""
from __future__ import annotations

import re

WORD_NUMBERS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}
NUMBER_WORDS = {v: k for k, v in WORD_NUMBERS.items()}


def is_bits(s: str) -> bool:
    return isinstance(s, str) and bool(s) and set(s) <= {"0", "1"}


def ones(bits: str) -> int:
    return bits.count("1")


def zeros(bits: str) -> int:
    return bits.count("0")


def parity_of_ones(bits: str) -> str:
    return "odd" if ones(bits) % 2 else "even"


def passes_even_parity(bits: str) -> bool:
    return ones(bits) % 2 == 0


def flip(bits: str, positions) -> str:
    out = list(bits)
    for p in positions:
        out[p - 1] = "1" if out[p - 1] == "0" else "0"
    return "".join(out)


def changed_positions(a: str, b: str) -> list[int]:
    if len(a) != len(b):
        raise ValueError("frames differ in length")
    return [i + 1 for i in range(len(a)) if a[i] != b[i]]


def split_grid(rows) -> list[str] | None:
    rows = list(rows)
    if len(rows) == 3 and all(is_bits(r) and len(r) == 4 for r in rows):
        return rows
    return None


def failed_rows(rows) -> list[int]:
    return [i + 1 for i, r in enumerate(rows) if ones(r) % 2]


def failed_columns(rows) -> list[int]:
    return [c + 1 for c in range(len(rows[0])) if sum(1 for r in rows if r[c] == "1") % 2]


def failed_groups(rows) -> tuple[list[int], list[int]]:
    return failed_rows(rows), failed_columns(rows)


def column(rows, c: int) -> str:
    return "".join(r[c - 1] for r in rows)


def flip_cells(rows, cells) -> list[str]:
    g = [list(r) for r in rows]
    for r, c in cells:
        g[r - 1][c - 1] = "1" if g[r - 1][c - 1] == "0" else "0"
    return ["".join(r) for r in g]


def changed_cells(a, b) -> list[tuple[int, int]]:
    return [(i + 1, j + 1) for i in range(len(a)) for j in range(len(a[0])) if a[i][j] != b[i][j]]


def parse_cell(label: str):
    m = re.fullmatch(r"R(\d+)C(\d+)", label)
    return (int(m.group(1)), int(m.group(2))) if m else None


def cell_label(r: int, c: int) -> str:
    return f"R{r}C{c}"


def in_grid(label: str) -> bool:
    cell = parse_cell(label)
    return bool(cell) and 1 <= cell[0] <= 3 and 1 <= cell[1] <= 4


def intersection(rows) -> tuple[int, int] | None:
    """The single failed row/column crossing, or None unless exactly one row and one column fail."""
    fr, fc = failed_groups(rows)
    return (fr[0], fc[0]) if len(fr) == 1 and len(fc) == 1 else None


def pairs_producing(valid_rows, fail_rows, fail_cols):
    cells = [(r, c) for r in range(1, len(valid_rows) + 1) for c in range(1, len(valid_rows[0]) + 1)]
    out = []
    for i, a in enumerate(cells):
        for b in cells[i + 1:]:
            if failed_groups(flip_cells(valid_rows, [a, b])) == (sorted(fail_rows), sorted(fail_cols)):
                out.append((a, b))
    return out
