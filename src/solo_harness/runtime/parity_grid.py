"""Single source of truth for parity arithmetic used by the C2 grid visuals.

Pure functions, no I/O.  Bits are ints (0/1).  A *grid* is a list of equal-length lists of bits, indexed [row][col]
(0-based internally; the learner-facing 1-based labels are R1C1... and are produced by ``label``).

Definitions (even parity unless ``convention="odd"``):
* a *group* (a complete row or a complete column, including its checking cell) is valid when its number of 1s is even
  (odd for the odd convention), i.e. when the XOR of its bits is 0 (1 for odd);
* the parity bit that makes a group of bits valid is ``parity_bit(bits)``;
* in a full 2-D grid the last column holds the row-parity bits, the last row holds the column-parity bits and the
  bottom-right *corner* is a single cell that completes BOTH the bottom row and the rightmost column.

Important facts verified by the tests (and stated honestly by the visuals):
* for the EVEN convention the corner computed from the row-parity bits always equals the corner computed from the
  column-parity bits, so the construction is consistent; for the ODD convention the two can disagree, so ``encode``
  refuses to build an odd grid whose corner would be ambiguous;
* every pair of distinct flipped cells of the 3x4 grid is detected, yet no pair is uniquely correctable.
"""
from __future__ import annotations

from itertools import combinations
from typing import Iterable, Sequence

Grid = list[list[int]]
Cell = tuple[int, int]
CONVENTIONS = ("even", "odd")


def _bits(value: str | Sequence[int]) -> list[int]:
    return [int(ch) for ch in value] if isinstance(value, str) else [int(b) for b in value]


def parse_grid(rows: Iterable[str | Sequence[int]]) -> Grid:
    grid = [_bits(r) for r in rows]
    if not grid or any(len(r) != len(grid[0]) for r in grid) or any(b not in (0, 1) for r in grid for b in r):
        raise ValueError("a grid must be a non-empty rectangle of 0/1 bits")
    return grid


def format_grid(grid: Grid) -> list[str]:
    return ["".join(str(b) for b in row) for row in grid]


def label(cell: Cell) -> str:
    """Learner-facing 1-based coordinate, e.g. (0, 1) -> 'R1C2'."""
    return f"R{cell[0] + 1}C{cell[1] + 1}"


def xor_of(bits: Sequence[int]) -> int:
    value = 0
    for bit in bits:
        value ^= bit
    return value


def count_ones(bits: Sequence[int]) -> int:
    return sum(bits)


def _check_convention(convention: str) -> None:
    if convention not in CONVENTIONS:
        raise ValueError("convention must be 'even' or 'odd'")


def parity_bit(bits: Sequence[int], convention: str = "even") -> int:
    """The bit that, appended to ``bits``, makes the whole group valid under the convention."""
    _check_convention(convention)
    return xor_of(bits) ^ (1 if convention == "odd" else 0)


def group_valid(bits: Sequence[int], convention: str = "even") -> bool:
    """Is a COMPLETE group (checking cell included) valid?  Even: XOR == 0.  Odd: XOR == 1."""
    _check_convention(convention)
    return xor_of(bits) == (1 if convention == "odd" else 0)


def columns(grid: Grid) -> list[list[int]]:
    return [[row[c] for row in grid] for c in range(len(grid[0]))]


def corner_candidates(data: Grid, convention: str = "even") -> tuple[int, int]:
    """(corner from the row-parity bits, corner from the column-parity bits)."""
    row_bits = [parity_bit(row, convention) for row in data]
    col_bits = [parity_bit(col, convention) for col in columns(data)]
    return parity_bit(row_bits, convention), parity_bit(col_bits, convention)


def encode(data: Grid, convention: str = "even") -> Grid:
    """Append row-parity bits, column-parity bits and the corner; returns the complete (rows+1) x (cols+1) grid."""
    _check_convention(convention)
    from_rows, from_cols = corner_candidates(data, convention)
    if from_rows != from_cols:
        raise ValueError("the corner bit would be ambiguous for this data under the odd convention")
    with_rows = [row + [parity_bit(row, convention)] for row in data]
    col_bits = [parity_bit(col, convention) for col in columns(data)]
    return with_rows + [col_bits + [from_rows]]


def row_parities(data: Grid, convention: str = "even") -> list[int]:
    return [parity_bit(row, convention) for row in data]


def column_parities(data: Grid, convention: str = "even") -> list[int]:
    return [parity_bit(col, convention) for col in columns(data)]


def check(grid: Grid, convention: str = "even") -> dict:
    """Verify every complete row and column of a transmitted grid.  Checking cells are part of their groups."""
    rows = [group_valid(row, convention) for row in grid]
    cols = [group_valid(col, convention) for col in columns(grid)]
    return {"rows": rows, "cols": cols,
            "row_ones": [count_ones(r) for r in grid], "col_ones": [count_ones(c) for c in columns(grid)],
            "failed_rows": [i for i, ok in enumerate(rows) if not ok], "failed_cols": [j for j, ok in enumerate(cols) if not ok],
            "valid": all(rows) and all(cols)}


def flip(grid: Grid, cells: Iterable[Cell]) -> Grid:
    out = [row[:] for row in grid]
    for r, c in cells:
        out[r][c] ^= 1
    return out


def syndrome(grid: Grid, convention: str = "even") -> tuple[tuple[int, ...], tuple[int, ...]]:
    """What the receiver can see: the failed rows and failed columns (the parity-check pattern)."""
    result = check(grid, convention)
    return tuple(result["failed_rows"]), tuple(result["failed_cols"])


def locate_single(grid: Grid, convention: str = "even") -> Cell | None:
    """Intersection of the failed row and failed column.  It identifies the changed cell ONLY under the assumption that
    exactly one transmitted cell flipped; the checks alone cannot establish that assumption."""
    rows, cols = syndrome(grid, convention)
    return (rows[0], cols[0]) if len(rows) == 1 and len(cols) == 1 else None


def correct(grid: Grid, cell: Cell) -> Grid:
    return flip(grid, [cell])


def all_cells(grid: Grid) -> list[Cell]:
    return [(r, c) for r in range(len(grid)) for c in range(len(grid[0]))]


def two_flip_analysis(valid_grid: Grid, convention: str = "even", cells: Iterable[Cell] | None = None) -> dict:
    """Flip every pair of distinct cells and report detection and ambiguity.

    ``cells`` defaults to ALL transmitted cells (12 for the 3x4 grid -> 66 pairs).  A pair is *uniquely correctable* when
    no other pair produces the same failed-group pattern."""
    if not check(valid_grid, convention)["valid"]:
        raise ValueError("the starting grid must be a valid transmitted grid")
    pool = list(cells) if cells is not None else all_cells(valid_grid)
    by_pattern: dict[tuple, list[tuple[Cell, Cell]]] = {}
    detected = 0
    pairs = list(combinations(pool, 2))
    for pair in pairs:
        pattern = syndrome(flip(valid_grid, pair), convention)
        by_pattern.setdefault(pattern, []).append(pair)
        detected += 1 if pattern != ((), ()) else 0
    unique = sum(1 for group in by_pattern.values() if len(group) == 1)
    return {"pairs": len(pairs), "detected": detected, "undetected": len(pairs) - detected,
            "uniquely_correctable": unique, "patterns": by_pattern}


def pairs_sharing_pattern(valid_grid: Grid, pair: Sequence[Cell], convention: str = "even") -> int:
    """How many distinct two-cell flips give exactly the same failed-group pattern as ``pair``."""
    target = syndrome(flip(valid_grid, pair), convention)
    return len(two_flip_analysis(valid_grid, convention)["patterns"][target])


def relation(a: Cell, b: Cell) -> str:
    """Positional relationship of two distinct cells; these three are exhaustive."""
    if a == b:
        raise ValueError("cells must be distinct")
    return "same_row" if a[0] == b[0] else "same_column" if a[1] == b[1] else "different_rows_and_columns"
