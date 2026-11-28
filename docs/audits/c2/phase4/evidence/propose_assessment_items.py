"""Generates and machine-verifies the PROPOSED replacement items for the candidate C2 bank (Phase 4 proposal, revised in Phase 4.1).
NOT wired into the runtime.  Every distractor is computed from a named misconception and proven wrong; every keyed answer is proven unique.
Parallelism rules (Phase 4.1): the three sets share the same number of 1s in the data grid, the same corner value, a data (not checking) flipped cell
whose valid value is 0 (so the correction is always 1 -> 0, like the C2.3 teaching case), and distinct bottom rows; none reuses a teaching cell, grid or data row.
Run:  PYTHONPATH=src python docs/audits/c2/phase4/evidence/propose_assessment_items.py"""
import json
from itertools import product
from solo_harness.runtime import parity_grid as pg

TEACH_DATA = [[1, 0, 1], [0, 1, 0]]                       # the C2.2 teaching data grid
TEACH_CELLS = {"R1C2", "R2C3"}                            # C2.2 / V2 and V3 C2.3 example cells
CELLS = [(1, 0), (0, 2), (1, 1)]                          # R2C1, R1C3, R2C2: data cells, valid value must be 0
ONES, CORNER = 4, 0                                       # parallel difficulty profile


def full_text(g):
    return " / ".join(pg.format_grid(g))


def construction_options(data):
    full = pg.encode(data)
    rows, cols = pg.row_parities(data), pg.column_parities(data)
    corner = pg.parity_bit(rows)
    def grid(r, c, k):
        return [d + [r[i]] for i, d in enumerate(data)] + [c + [k]]
    opts = {"correct": full,
            "corner_inverted": grid(rows, cols, 1 - corner),                                    # misconception: wrong corner
            "odd_row_bits": grid([1 - b for b in rows], cols, corner),                          # misconception: odd parity for the row-checking bits
            "odd_column_bits": grid(rows, [1 - b for b in cols], corner)}                       # misconception: odd parity for the column-checking bits
    texts = {k: full_text(v) for k, v in opts.items()}
    assert len(set(texts.values())) == 4 and pg.check(opts["correct"])["valid"]
    assert all(not pg.check(v)["valid"] for k, v in opts.items() if k != "correct")
    return texts


def localization_options(full, cell):
    received = pg.flip(full, [cell])
    assert pg.locate_single(received) == cell and pg.correct(received, cell) == full
    r, c = cell
    rows, cols = len(full), len(full[0])
    lab = pg.label
    row_nb = next(x for x in (((r + 1) % rows, c), ((r - 1) % rows, c)) if lab(x) not in TEACH_CELLS)
    col_nb = next(x for x in ((r, (c + 1) % cols), (r, (c - 1) % cols)) if lab(x) not in TEACH_CELLS)
    texts = {"correct": f"The flipped cell is {lab(cell)}; reverse that bit.",
             "adjacent_row": f"The flipped cell is {lab(row_nb)}; reverse that bit.",
             "adjacent_column": f"The flipped cell is {lab(col_nb)}; reverse that bit.",
             "right_cell_wrong_action": f"The flipped cell is {lab(cell)}; leave it, because the parity bits will fix it."}
    assert len(set(texts.values())) == 4
    return received, texts


def search():
    candidates = [[], [], []]
    for bits in product((0, 1), repeat=6):
        if sum(bits) != ONES:
            continue
        data = [list(bits[:3]), list(bits[3:])]
        if data == TEACH_DATA or data[0] == data[1] or any(row in TEACH_DATA for row in data):
            continue
        full = pg.encode(data)
        if full[-1][-1] != CORNER or "".join(map(str, full[-1])) == "1111":
            continue
        for i, (r, c) in enumerate(CELLS):
            if full[r][c] == 0:
                candidates[i].append(data)
    for combo in product(*candidates):                                     # first combination (in enumeration order) with distinct bottom rows
        bottoms = {tuple(pg.encode(d)[-1]) for d in combo}
        if len(bottoms) == 3 and len({tuple(map(tuple, d)) for d in combo}) == 3:
            return list(combo)
    raise AssertionError("no parallel triple")


out = {}
for sid, data, cell in zip("ABC", search(), CELLS):
    full = pg.encode(data)
    received, loc = localization_options(full, cell)
    chk = pg.check(received)
    assert pg.label(cell) not in TEACH_CELLS and data != TEACH_DATA
    out[sid] = {"data_grid": pg.format_grid(data), "complete_grid": pg.format_grid(full), "construction": construction_options(data),
                "received_grid": pg.format_grid(received), "flipped_cell": pg.label(cell),
                "failed": [f"R{i + 1}" for i in chk["failed_rows"]] + [f"C{j + 1}" for j in chk["failed_cols"]],
                "received_value_at_cell": received[cell[0]][cell[1]], "localization": loc,
                "profile": {"ones_in_data": sum(map(sum, data)), "corner": full[-1][-1], "flipped_cell_type": "data", "correction": "1->0",
                            "bottom_row_ones": sum(full[-1])}}
print(json.dumps(out, indent=1))
