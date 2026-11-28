"""C2 visual models (Phase 2): passive, server-owned view-models rendered by ``partials/session/parity_grid.html``.

Every value shown is computed by ``parity_grid`` (single source of truth) and cross-checked against the audited C2 contract
fixed cases, so a visual can never disagree with the verified facts.  The models are SEPARATE from ``_selected_facts``
(which feeds the Tutor/Judge prompts): changing a visual never changes a live prompt.

Hidden-answer rule.  A guided (P2) move is first shown at ``stage="prompt"``.  At that stage the model must not contain the
answer to the move's question in ANY form: no flag, note, caption or value that names it.  The model is persisted with the Tutor
message, so the rule is enforced in the data, not only in the markup.  ``stage="complete"`` is attached after the learner's
reply (P1/P3 moves are always ``complete``).

Model shape::

    {"version", "layout": "single|side|stack", "stage", "panels": [panel...], "notes": [str...]}
    grid panel : {"kind": "grid", "title", "col_headers", "row_headers", "rows": [[cell]], "row_checks", "col_checks", ...}
    frame panel: {"kind": "frame", "title", "cells": [cell], "result"}
    table panel: {"kind": "table", "title", "headers", "rows"}
    card panel : {"kind": "card", "title", "items"}
    cell       : {"v", "role": data|row_parity|col_parity|corner|slot, "flags": [...], "label"}
Flags: changed (an error was introduced), located (intersection of the failed row/column), corrected, selected (given in the
question), pending (value hidden), slot (not part of the figure yet).
"""
from __future__ import annotations

from contextvars import ContextVar
from functools import lru_cache

from solo_harness.runtime import parity_grid as pg

VERSION = "c2.parity_visual.v2"      # v2 (Phase 3): adds the "steps" panel and the "differs" flag; v1 records still render
CONVENTION = "even"

# one stable component name per subsection: the projection that upgrades prompt -> complete keys on (move, component)
COMPONENT = {"C2.1": "parity", "C2.2": "parity_grid", "C2.3": "parity_grid", "C2.4": "parity_grid"}
LEGEND = {"changed": "Δ changed bit", "located": "◎ located cell", "corrected": "✓ corrected bit",
          "selected": "▣ given in the question", "pending": "? hidden until you answer",
          "differs": "≠ (not equal to): the checking bit that differs between the two cases"}


# --------------------------------------------------------------------------------------------------------- contract data
_CONTRACT_ID: ContextVar = ContextVar("c2_visual_contract_id", default=None)


def _facts(contract_id=None) -> dict:
    """Verified facts of the contract version being rendered: the explicit id, else the one ``build`` is working for, else the active one."""
    from solo_harness.runtime import controlled_executor as executor
    return _facts_for(contract_id or _CONTRACT_ID.get() or executor.ACTIVE_CONTRACT_ID["C2"])


@lru_cache(maxsize=4)
def _facts_for(contract_id: str) -> dict:
    from solo_harness.runtime import controlled_executor as executor
    fixed = executor.contract("C2", contract_id)["fixed_cases"]
    data = pg.parse_grid(fixed["C2.2"]["data_grid"])
    full = pg.encode(data, CONVENTION)
    # the visual layer must agree with the audited contract; fail loudly (at first use) if it ever stops doing so
    assert pg.format_grid(full) == fixed["C2.2"]["complete_transmitted_grid"], "C2.2 grid differs from the contract"
    assert pg.format_grid(pg.parse_grid(fixed["C2.3"]["initial_grid"])) == pg.format_grid(full)
    assert pg.format_grid(pg.parse_grid(fixed["C2.4"]["initial_grid"])) == pg.format_grid(full)
    cells = {}
    for subsection in ("C2.2", "C2.3"):                       # each subsection owns its corruption example; they may differ
        corruption = fixed[subsection]["receiver_corruption"]
        cells[subsection] = _cell_of(corruption["changed_position"])
        assert pg.format_grid(pg.flip(full, [cells[subsection]])) == corruption["received_grid"], subsection
        assert pg.locate_single(pg.flip(full, [cells[subsection]]), CONVENTION) == cells[subsection], subsection
        check = pg.check(pg.flip(full, [cells[subsection]]), CONVENTION)
        assert [f"R{i + 1}" for i in check["failed_rows"]] + [f"C{j + 1}" for j in check["failed_cols"]] == corruption["failed_groups"], subsection
    assert fixed["C2.3"]["localized_position"] == fixed["C2.3"]["receiver_corruption"]["changed_position"]
    arrangements = []
    for case in fixed["C2.4"]["two_bit_cases"]:
        pair = tuple(_cell_of(p) for p in case["flipped_positions"])
        r_f, c_f = pg.syndrome(pg.flip(full, pair), CONVENTION)
        assert [f"R{i + 1}" for i in r_f] == case["failed_rows"] and [f"C{j + 1}" for j in c_f] == case["failed_columns"], case["name"]
        assert pg.relation(*pair) == case["name"], case["name"]
        arrangements.append((case["name"], _ARRANGEMENT_NAME[case["name"]], pair))
    assert [a[0] for a in arrangements] == ["same_row", "same_column", "different_rows_and_columns"]
    frame = [int(b) for b in fixed["C2.1"]["initial_valid_complete_transmitted_frame"]]
    assert pg.group_valid(frame, CONVENTION)
    return {"fixed": fixed, "data": data, "full": full, "cell22": cells["C2.2"], "cell23": cells["C2.3"], "arrangements": tuple(arrangements), "frame": frame,
            "payload": fixed["C2.1"]["payload"], "parity_bit": fixed["C2.1"]["appended_parity_bit"]}


_facts.cache_clear = _facts_for.cache_clear                       # tests that swap the contract clear this


def _ones(n: int) -> str:
    return f"{n} one" if n == 1 else f"{n} ones"


_ARRANGEMENT_NAME = {"same_row": "Same row", "same_column": "Same column", "different_rows_and_columns": "Different rows and columns"}


def _group_list(rows, cols, n_rows) -> str:
    """'row 1 and column 2' / 'row 2, the bottom row and columns 1, 3 and 4' (generated from the computed checks)."""
    items = [("the bottom row" if i == n_rows - 1 else f"row {i + 1}") for i in rows]
    if len(cols) == 1:
        items.append(f"column {cols[0] + 1}")
    elif cols:
        items.append("columns " + ", ".join(str(c + 1) for c in cols[:-1]) + f" and {cols[-1] + 1}")
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _word(n: int) -> str:
    words = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
    return words[n] if 0 <= n < len(words) else str(n)


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def _cell_of(text: str) -> pg.Cell:
    return int(text[1]) - 1, int(text[3]) - 1


def _frame_case(name: str) -> dict:
    return next(c for c in _facts()["fixed"]["C2.1"]["cases"] if c["name"] == name)


def _received_frame(case: dict) -> list[int]:
    frame = _facts()["frame"][:]
    for position in case["flipped_positions"]:
        frame[position - 1] ^= 1
    assert "".join(map(str, frame)) == case["received_frame"] and pg.group_valid(frame) == (case["result"] == "PASS")
    return frame


# ------------------------------------------------------------------------------------------------------------ panel kits
def _result(bits, *, hide=False) -> dict | None:
    if hide:
        return {"state": "pending", "ones": None, "parity": None}
    ones = pg.count_ones(bits)
    return {"state": "pass" if pg.group_valid(bits, CONVENTION) else "fail", "ones": ones, "parity": "even" if ones % 2 == 0 else "odd"}


def frame_panel(bits, *, title=None, changed=(), selected=(), pending=(), result=True, parity_from=6) -> dict:
    """A single-parity frame (C2.1). ``changed``/``selected``/``pending`` are 1-based positions."""
    cells = []
    for index, bit in enumerate(bits, start=1):
        flags = [f for f, group in (("changed", changed), ("selected", selected), ("pending", pending)) if index in group]
        cells.append({"pos": index, "v": "?" if index in pending else str(bit), "role": "row_parity" if index == parity_from else "data",
                      "flags": flags, "label": f"position {index}"})
    return {"kind": "frame", "title": title, "cells": cells,
            "result": _result(bits) if result is True else (None if result is None else _result(bits, hide=True))}


def _chip(group_bits, *, pending=False) -> dict:
    if pending:
        return {"state": "pending", "ones": None}
    return {"state": "pass" if pg.group_valid(group_bits, CONVENTION) else "fail", "ones": pg.count_ones(group_bits)}


def grid_panel(grid, *, title=None, parts=("rowpar", "colpar", "corner"), pending_parts=(), flags=None, checks="both",
               hide_checks=(), pending_checks=False, header_overrides=None, caption=None) -> dict:
    """A genuine 2-D grid.  ``grid`` is the full (m+1)x(n+1) integer grid (values of what is transmitted/received).

    parts          which checking cells are part of the figure: rowpar (right column), colpar (bottom row), corner
    pending_parts  parts whose VALUES are hidden ('?') because the learner is asked for them
    flags          {(r, c): [flag, ...]}
    checks         "none" | "rows" | "cols" | "both": show a pass/fail chip per COMPLETE group
    hide_checks    {"rowN"/"colN"} groups whose chip is shown as pending
    pending_checks every shown chip is pending ('?') until the learner answers
    """
    flags = flags or {}
    m, n = len(grid) - 1, len(grid[0]) - 1                       # data rows / data columns
    has_rowpar, has_colpar = "rowpar" in parts, "colpar" in parts
    has_corner = has_rowpar and has_colpar and "corner" in parts
    width = n + (1 if has_rowpar else 0)
    height = m + (1 if has_colpar else 0)
    rows = []
    for r in range(height):
        row = []
        for c in range(width):
            is_parity_row, is_parity_col = r == m, c == n
            role = ("corner" if is_parity_row and is_parity_col else "col_parity" if is_parity_row
                    else "row_parity" if is_parity_col else "data")
            part = {"corner": "corner", "col_parity": "colpar", "row_parity": "rowpar", "data": None}[role]
            if role == "corner" and not has_corner:                  # the corner is not part of the figure yet: an empty slot
                row.append({"v": "", "role": "slot", "flags": ["slot"], "label": "corner (not added yet)"})
                continue
            hidden = part in pending_parts
            cell_flags = list(flags.get((r, c), []))
            if hidden:
                cell_flags = ["pending"]
            row.append({"v": "?" if hidden else str(grid[r][c]), "role": role, "flags": cell_flags, "label": pg.label((r, c))})
        rows.append(row)
    # complete groups (a group is complete when its checking cell is part of the figure)
    row_checks, col_checks = [], []
    for r in range(height):
        complete = (r < m and has_rowpar) or (r == m and has_colpar and has_corner)
        if checks in ("rows", "both") and complete:
            bits = grid[r][:n + 1]
            hidden_group = f"row{r + 1}" in hide_checks or any("pending" in x["flags"] for x in rows[r] if x["role"] != "slot")
            row_checks.append(_chip(bits, pending=pending_checks or hidden_group))
        else:
            row_checks.append(None)
    for c in range(n + 1 if has_rowpar else n):
        complete = (c < n and has_colpar) or (c == n and has_rowpar and has_corner)
        if checks in ("cols", "both") and complete:
            bits = [grid[r][c] for r in range(m + 1)]
            hidden_group = f"col{c + 1}" in hide_checks or any("pending" in rows[r][c]["flags"] for r in range(height))
            col_checks.append(_chip(bits, pending=pending_checks or hidden_group))
        else:
            col_checks.append(None)
    col_headers = [{"text": f"C{c + 1}", "kind": "data"} for c in range(n)] + ([{"text": "Row parity", "kind": "parity"}] if has_rowpar else [])
    row_headers = [{"text": f"R{r + 1}", "kind": "data"} for r in range(m)] + ([{"text": "Column parity", "kind": "parity"}] if has_colpar else [])
    shown_rows = any(x for x in row_checks)
    shown_cols = any(x for x in col_checks)
    return {"kind": "grid", "title": title, "caption": caption, "col_headers": col_headers, "row_headers": row_headers, "rows": rows,
            "row_checks": row_checks if shown_rows else [], "col_checks": col_checks if shown_cols else [],
            "failed_rows": [i for i, ch in enumerate(row_checks) if ch and ch["state"] == "fail"],
            "failed_cols": [j for j, ch in enumerate(col_checks) if ch and ch["state"] == "fail"],
            "dims": f"{height} rows by {width} columns"}


def custom_grid(rows_bits, *, row_roles, title=None, col_header="C1", flags=None, col_check=True) -> dict:
    """A small hand-shaped panel (used for the one-column parity demo)."""
    flags = flags or {}
    rows = [[{"v": str(bit), "role": role, "flags": list(flags.get((r, 0), [])), "label": pg.label((r, 0))}]
            for r, (bit, role) in enumerate(zip(rows_bits, row_roles))]
    return {"kind": "grid", "title": title, "caption": None, "col_headers": [{"text": col_header, "kind": "data"}],
            "row_headers": [{"text": f"R{r + 1}" if role == "data" else "Column parity", "kind": "data" if role == "data" else "parity"}
                            for r, role in enumerate(row_roles)],
            "rows": rows, "row_checks": [], "col_checks": [_chip(rows_bits)] if col_check else [], "failed_rows": [],
            "failed_cols": [0] if col_check and not pg.group_valid(rows_bits) else [], "dims": f"{len(rows_bits)} rows by 1 column"}


def table_panel(headers, rows, *, title=None) -> dict:
    return {"kind": "table", "title": title, "headers": headers, "rows": rows}


def card_panel(items, *, title=None) -> dict:
    return {"kind": "card", "title": title, "items": items}


def steps_panel(steps, *, title=None) -> dict:
    """An ordered explanation, one idea per step (used to restructure dense consolidation moves, not to add content)."""
    return {"kind": "steps", "title": title, "items": [{"n": i, "text": text} for i, text in enumerate(steps, start=1)]}


def _model(layout, panels, notes=(), *, stage) -> dict:
    return {"version": VERSION, "layout": layout, "stage": stage, "panels": panels, "notes": [n for n in notes if n]}


def _flag(*cells, flag):
    return {cell: [flag] for cell in cells}


# ----------------------------------------------------------------------------------------------------------------- C2.1
def _c21(ped, idx, stage):
    f = _facts()
    base = f["frame"]
    one, two, three, alt = (_received_frame(_frame_case(n)) for n in
                            ("one_flip_position_3", "two_flips_positions_2_and_5", "three_flips_positions_1_2_and_5", "alternative_one_flip_position_1"))
    prompt = stage == "prompt"
    parity_note = (f"Positions 1–5 hold the payload {f['payload']}; position 6 holds the appended even-parity bit {f['parity_bit']}. "
                   f"The frame has {pg.count_ones(base)} ones, an even number, so the check passes.")
    if idx == 1:
        if prompt:
            return _model("single", [frame_panel(base, title="Frame the receiver checks", pending=(6,), result=False)], (), stage=stage)
        return _model("single", [frame_panel(base, title="Valid complete frame (parity bit included)")], [parity_note], stage=stage)
    if idx == 2:
        if ped == "P3":
            return _model("side", [frame_panel(one, title="One flip", changed=(3,)), frame_panel(two, title="Two flips", changed=(2, 5))],
                          ["One flip leaves an odd number of 1s and fails the check; two flips leave an even number and pass it."], stage=stage)
        if prompt:
            return _model("single", [frame_panel(base, title="Valid frame, before the flip", selected=(3,), result=None)], (), stage=stage)
        return _model("stack", [frame_panel(base, title="Sent (valid)", result=None), frame_panel(one, title="Received: position 3 flipped 1→0", changed=(3,))],
                      [f"One flip leaves {pg.count_ones(one)} ones, an odd number, so the check fails. "
                       "A failed check detects a violation; it does not say which position changed."], stage=stage)
    if idx == 3:
        if ped == "P3":
            return _model("side", [frame_panel(one, title="Receiver sees: check FAILS"), frame_panel(two, title="Receiver sees: check PASSES")],
                          ["FAIL: the receiver detects that the rule is violated. PASS: the rule is satisfied, which does not mean the transmission was error-free."],
                          stage=stage)
        if prompt:
            return _model("single", [frame_panel(base, title="Valid frame, before the flips", selected=(2, 5), result=None)], (), stage=stage)
        return _model("stack", [frame_panel(base, title="Sent (valid)", result=None), frame_panel(two, title="Received: positions 2 and 5 flipped 0→1", changed=(2, 5))],
                      [f"Two flips leave {pg.count_ones(two)} ones, still even, so the check passes although the frame is corrupted. "
                       "A pass does not prove the frame is error-free."], stage=stage)
    if idx == 4:
        panels = [frame_panel(one, title="1 flip (position 3)", changed=(3,)), frame_panel(two, title="2 flips (positions 2, 5)", changed=(2, 5)),
                  frame_panel(three, title="3 flips (positions 1, 2, 5)", changed=(1, 2, 5))]
        return _model("stack", panels, [] if prompt else ["From an initially valid frame, an odd number of flips fails the check and an even number "
                                                          "passes it (for even or odd parity). Count the flips, not only the 1s."], stage=stage)
    # idx == 5
    panels = [frame_panel(one, title="Position 3 flipped" if not prompt else "Received frame A", changed=() if prompt else (3,)),
              frame_panel(alt, title="Position 1 flipped" if not prompt else "Received frame B", changed=() if prompt else (1,))]
    if prompt:
        return _model("side", panels, (), stage=stage)
    case_a, case_b = _frame_case("one_flip_position_3"), _frame_case("alternative_one_flip_position_1")
    steps = [f"Both frames fail the same check, yet different positions changed (position {case_a['flipped_positions'][0]} and position "
             f"{case_b['flipped_positions'][0]}), so one overall result cannot say which.",
             "Detection notices that the rule is violated; localization names which position changed; correction restores the original value.",
             "Single parity therefore has two limitations: it cannot locate a changed bit, and it misses every even number of flips."]
    return _model("stack", [panels[0], panels[1], steps_panel(steps, title="Putting it together")], [
        "These are instructor-built alternatives; a receiver sees only one frame."], stage=stage)


# ----------------------------------------------------------------------------------------------------------------- C2.2
def _c22(ped, idx, stage):
    f = _facts()
    data, full = f["data"], f["full"]
    prompt = stage == "prompt"
    rp, cp = pg.row_parities(data), pg.column_parities(data)
    corner = full[2][3]
    cell = f["cell22"]
    received = pg.flip(full, [cell])
    if idx == 1:
        if ped == "P3":
            flat = [b for row in data for b in row]
            left = grid_panel([r[:3] + [0] for r in data] + [[0, 0, 0, 0]], title="One overall check", parts=(), checks="none",
                              caption=f"All {len(flat)} bits form a single group.")
            left["note_group"] = "all"
            right = grid_panel([r[:3] + [0] for r in data] + [[0, 0, 0, 0]], title="Separate row and column checks",
                               parts=("rowpar", "colpar"), pending_parts=("rowpar", "colpar"), checks="none",
                               caption="Each row and each column gets its own check cell (added next).")
            return _model("side", [left, right], [], stage=stage)
        if prompt:
            flat = [b for row in data for b in row]
            return _model("single", [frame_panel(flat, title="The six data bits in one line", result=None, parity_from=0)], (), stage=stage)
        return _model("single", [grid_panel(full, title="The six data bits as rows and columns", parts=(), checks="none")],
                      ["The six data bits fill rows R1–R2 and columns C1–C3. The check cells are added outside this block."], stage=stage)
    if idx == 2:
        if ped == "P3":
            good = [r[:3] + [rp[i]] for i, r in enumerate(data)]
            bad = [r[:3] + [1 - rp[i]] for i, r in enumerate(data)]
            mk = lambda rows, t: grid_panel([r + [0] * 0 for r in rows] + [[0, 0, 0, 0]], title=t, parts=("rowpar",), checks="rows",
                                            flags=_flag((0, 3), (1, 3), flag="differs"))
            return _model("side", [mk(good, "Correct row-parity bits"), mk(bad, "Incorrect row-parity bits")],
                          [f"Row {''.join(map(str, data[0]))}: appending {rp[0]} gives {pg.count_ones(data[0]) + rp[0]} ones (PASS); appending {1 - rp[0]} gives "
                           f"{pg.count_ones(data[0]) + 1 - rp[0]} (FAIL). Row {''.join(map(str, data[1]))}: appending {rp[1]} gives {pg.count_ones(data[1]) + rp[1]} (PASS); "
                           f"appending {1 - rp[1]} gives {pg.count_ones(data[1]) + 1 - rp[1]} (FAIL)."], stage=stage)
        panel = grid_panel(full, title="Row-parity bits", parts=("rowpar",), pending_parts=("rowpar",) if prompt else (), checks="rows")
        return _model("single", [panel], [] if prompt else [
            f"Row {''.join(map(str, data[0]))} has {pg.count_ones(data[0])} ones, so its row-parity bit is {rp[0]}; row {''.join(map(str, data[1]))} has "
            f"{pg.count_ones(data[1])}, so its bit is {rp[1]}. Each complete row now has an even number of 1s."], stage=stage)
    if idx == 3:
        if ped == "P3":
            col = [r[0] for r in data]
            good = custom_grid(col + [cp[0]], row_roles=["data", "data", "col_parity"], title="Correct bit", flags=_flag((2, 0), flag="differs"))
            bad = custom_grid(col + [1 - cp[0]], row_roles=["data", "data", "col_parity"], title="Incorrect bit", flags=_flag((2, 0), flag="differs"))
            return _model("side", [good, bad], [f"Column C1 holds {''.join(map(str, col))}. Appending {cp[0]} gives {pg.count_ones(col) + cp[0]} ones (PASS); appending "
                                               f"{1 - cp[0]} gives {pg.count_ones(col) + 1 - cp[0]} (FAIL). All three correct column-parity bits are {', '.join(map(str, cp))}."], stage=stage)
        panel = grid_panel(full, title="Column-parity bits", parts=("rowpar", "colpar"), pending_parts=("colpar",) if prompt else (), checks="both")
        return _model("single", [panel], [] if prompt else [
            f"Columns {', '.join(''.join(str(r[c]) for r in data) for c in range(3))} each hold one 1, so each column-parity bit is 1. "
            "Every complete column now has two 1s. The corner is added in the next step."], stage=stage)
    if idx == 4:
        if ped == "P3":
            right = pg.flip(full, [(2, 3)])
            return _model("side", [grid_panel(full, title=f"Corner = {corner}", flags=_flag((2, 3), flag="differs")),
                                   grid_panel(right, title=f"Corner = {1 - corner}", flags=_flag((2, 3), flag="differs"))],
                          [f"Corner {corner}: bottom row {''.join(map(str, full[2]))} ({_ones(pg.count_ones(full[2]))}) and rightmost column "
                           f"{''.join(str(r[3]) for r in full)} ({_ones(pg.count_ones([r[3] for r in full]))}) both pass. Corner {1 - corner}: bottom row "
                           f"{''.join(map(str, right[2]))} ({_ones(pg.count_ones(right[2]))}) and rightmost column {''.join(str(r[3]) for r in right)} "
                           f"({_ones(pg.count_ones([r[3] for r in right]))}) both fail."], stage=stage)
        panel = grid_panel(full, title="Complete grid", pending_parts=("corner",) if prompt else (), hide_checks=("row3", "col4") if prompt else ())
        if prompt:
            return _model("single", [panel], (), stage=stage)
        right_col = [r[3] for r in full]
        steps = [f"Rightmost column: the row-parity bits are {', '.join(map(str, rp))} ({_ones(pg.count_ones(rp))}), so the corner must be {corner} "
                 "for this column to hold an even number of 1s.",
                 f"Bottom row: the column-parity bits are {', '.join(map(str, cp))} ({_ones(pg.count_ones(cp))}), so the corner must be {corner} "
                 "for this row to hold an even number of 1s.",
                 f"Both derivations give {corner}: one corner bit completes the bottom row ({''.join(map(str, full[2]))}, {_ones(pg.count_ones(full[2]))}) and the "
                 f"rightmost column ({''.join(map(str, right_col))}, {_ones(pg.count_ones(right_col))}). All seven groups pass."]
        return _model("stack", [panel, steps_panel(steps, title="Why the corner is " + str(corner))], (), stage=stage)
    # idx == 5
    fl = _flag(cell, flag="changed")
    check = pg.check(received, CONVENTION)
    n_rows, n_cols = len(received), len(received[0])
    failed = _group_list(check["failed_rows"], check["failed_cols"], n_rows)
    passing = _group_list([i for i in range(n_rows) if i not in check["failed_rows"]], [j for j in range(n_cols) if j not in check["failed_cols"]], n_rows)
    if ped == "P3":
        before, after = full[cell[0]][cell[1]], received[cell[0]][cell[1]]
        return _model("side", [grid_panel(full, title="Valid grid"), grid_panel(received, title="Received grid", flags=fl)],
                      [f"Valid: all seven groups pass. After {pg.label(cell)} flips {before}→{after}, {failed} fail; the other "
                       f"{_word(n_rows + n_cols - len(check['failed_rows']) - len(check['failed_cols']))} groups still pass."], stage=stage)
    panel = grid_panel(received, title="Received grid", flags=fl, pending_checks=prompt)
    return _model("single", [panel], [] if prompt else [
        f"{_cap(failed)} fail; {passing} pass. The receiver checks all seven complete groups, including those that contain checking cells."], stage=stage)


# ----------------------------------------------------------------------------------------------------------------- C2.3
def _c23(ped, idx, stage):
    f = _facts()
    full, cell = f["full"], f["cell23"]
    received = pg.flip(full, [cell])
    check = pg.check(received, CONVENTION)
    prompt = stage == "prompt"
    flat = [b for row in received for b in row]
    if idx == 1:
        if ped == "P3":
            return _model("side", [grid_panel(full, title="Instructor's intact grid", checks="none"), grid_panel(received, title="Receiver's received grid", checks="none")],
                          ["The receiver sees only the received grid and does not know which cell, if any, changed."], stage=stage)
        return _model("single", [grid_panel(full, title="Valid grid before transmission")],
                      [] if prompt else ["Assume exactly one transmitted cell flips. Any of the 12 cells can flip, including row-check, column-check and corner cells; "
                                         "the receiver does not know which."], stage=stage)
    if idx == 2:
        panel = grid_panel(received, title="Received grid", pending_checks=prompt)
        return _model("single", [panel], [] if prompt else [
            f"Row {check['failed_rows'][0] + 1} has {_ones(check['row_ones'][check['failed_rows'][0]])} and column {check['failed_cols'][0] + 1} has "
            f"{_ones(check['col_ones'][check['failed_cols'][0]])}, so both fail; every other row and column has an even number of 1s."], stage=stage)
    if idx == 3:
        located = _flag(cell, flag="located")
        if ped == "P3":
            single = frame_panel(flat, title="One overall check", parity_from=0)
            return _model("side", [single, grid_panel(received, title="Row and column checks", flags=located)],
                          ["One overall check says only that something changed. A failed row and a failed column cross at one cell — which is the changed cell "
                           "only if exactly one transmitted cell flipped."], stage=stage)
        panel = grid_panel(received, title="Received grid", flags={} if prompt else located)
        return _model("single", [panel], [] if prompt else [
            f"Failed row {check['failed_rows'][0] + 1} and failed column {check['failed_cols'][0] + 1} cross at {pg.label(cell)}. That cell is the changed one "
            "only if exactly one transmitted cell flipped; the checks alone cannot prove that. It may be a data cell or any checking cell."], stage=stage)
    if idx == 4:
        corrected = pg.correct(received, cell)
        assert corrected == full
        before = grid_panel(received, title="Before correction", flags=_flag(cell, flag="selected" if prompt else "located"))
        after = grid_panel(corrected, title="After reversing the received value", flags=_flag(cell, flag="corrected"))
        if prompt:
            return _model("single", [before], (), stage=stage)
        return _model("side", [before, after], [
            f"Reverse the received value at {pg.label(cell)}: {received[cell[0]][cell[1]]} → {corrected[cell[0]][cell[1]]}. All seven groups pass again, "
            "so the grid is the valid original."], stage=stage)
    # idx == 5: the exactly-one-flip assumption
    items = [{"icon": "✓", "text": "Exactly one transmitted cell flipped → the failed row and failed column meet at that cell, and reversing it corrects the grid."},
             {"icon": "✗", "text": "One failed row and one failed column do not prove that exactly one cell flipped: other error patterns can look the same (developed in C3)."},
             {"icon": "↔", "text": "Single parity gives no position at all; 2-D parity gives one, but only under the exactly-one-flip assumption."}]
    grid = grid_panel(received, title="One failed row and one failed column")
    if prompt:
        return _model("single", [grid], (), stage=stage)
    return _model("stack", [grid, card_panel(items, title="What the checks can and cannot show")], (), stage=stage)


# ----------------------------------------------------------------------------------------------------------------- C2.4
def _arrangements():
    return _facts()["arrangements"]


def _arrangement_note(key, cells) -> str:
    (r1, c1), (r2, c2) = cells
    if key == "same_row":
        return (f"Row {r1 + 1} contains both flips, so it still has an even number of 1s (PASS). Columns {c1 + 1} and {c2 + 1} each contain one flip (FAIL). "
                "The corruption is detected.")
    if key == "same_column":
        return (f"Rows {r1 + 1} and {r2 + 1} each contain one flip (FAIL); column {c1 + 1} contains both flips (PASS). The corruption is detected.")
    return (f"Rows {r1 + 1} and {r2 + 1} and columns {c1 + 1} and {c2 + 1} each contain exactly one flip, so four groups fail. The corruption is detected.")


def _demonstrates_non_uniqueness() -> bool:
    """Contract V4 (prerequisite_demonstrations): the different-rows case also shows that the same failed groups fit another pair, BEFORE the
    consolidation move asks about it.  Older versions are unchanged."""
    from solo_harness.runtime import controlled_executor as executor
    return bool(executor.contract("C2", _CONTRACT_ID.get()).get("prompt_policy", {}).get("prerequisite_demonstrations"))


def _other_pair_note(full, cells) -> str:
    target = pg.syndrome(pg.flip(full, cells), CONVENTION)
    others = [pair for pair in pg.two_flip_analysis(full)["patterns"][target] if set(pair) != set(cells)]
    pair = others[0]
    return (f"The same failed groups would also appear if {pg.label(pair[0])} and {pg.label(pair[1])} had flipped instead, so the checks show that "
            "corruption happened but not which two cells changed.")


def _flip_panel(full, cells, title, *, pending=False):
    return grid_panel(pg.flip(full, cells), title=title, flags=_flag(*cells, flag="changed"), pending_checks=pending)


def _c24(ped, idx, stage):
    full = _facts()["full"]
    prompt = stage == "prompt"
    if idx == 1:
        if ped == "P3":
            flat = [b for row in full for b in row]
            return _model("side", [frame_panel(flat, title="Single parity: one check over all 12 bits", parity_from=0),
                                   grid_panel(full, title="2-D parity: seven separate checks")],
                          ["Two flips leave a single overall check satisfied; 2-D parity also checks each row and column. "
                           "Both work on every transmitted bit, checking cells included."], stage=stage)
        return _model("single", [grid_panel(full, title="Valid grid")],
                      [] if prompt else ["Two distinct transmitted cells will flip. They can be any two of the 12 cells: two data cells, two checking cells, or one of each."],
                      stage=stage)
    if idx in (2, 3, 4):
        key, name, cells = _arrangements()[idx - 2]
        if ped == "P3" and idx == 2:
            panels = [_flip_panel(full, _arrangements()[0][2], "Same row"), _flip_panel(full, _arrangements()[1][2], "Same column")]
            return _model("side", panels, ["Same row: the row passes and the two columns fail. Same column: the column passes and the two rows fail. Both are detected, in different ways."], stage=stage)
        if ped == "P3" and idx == 3:
            panels = [_flip_panel(full, c, n) for _, n, c in _arrangements()]
            notes = ["Every arrangement fails at least one group, so all three are detected. Different rows and columns fail two rows and two columns."]
            if _demonstrates_non_uniqueness():
                notes.append(_other_pair_note(full, _arrangements()[2][2]))
            return _model("side", panels, notes, stage=stage)
        if ped == "P3" and idx == 4:
            return _model("single", [_arrangement_table(full, with_pairs=False)], [
                f"Two distinct cells are in the same row, the same column, or neither, so every pair is one of these three. Each fails at least one group: "
                f"full 2-D parity detects all {pg.two_flip_analysis(full)['pairs']} pairs on this grid, while single parity misses every one."], stage=stage)
        original = grid_panel(full, title="Original (valid) grid", flags=_flag(*cells, flag="selected"), checks="none")
        if prompt:
            return _model("single", [original], (), stage=stage)
        notes = [_arrangement_note(key, cells)]
        if idx == 4 and _demonstrates_non_uniqueness():
            notes.append(_other_pair_note(full, cells))
        return _model("side", [original, _flip_panel(full, cells, f"Received: {name.lower()}")], notes, stage=stage)
    # idx == 5
    table = _arrangement_table(full, with_pairs=not prompt, with_verdict=not prompt, single_row=True)
    notes = [] if prompt else [
        "Detection is guaranteed for every pair; unique location is not: each pattern fits several different pairs, so both changed cells cannot be identified. "
        "Single-cell correction works only under the exactly-one-flip assumption."]
    return _model("single", [table], notes, stage=stage)


def _arrangement_table(full, *, with_pairs=True, with_verdict=True, single_row=False) -> dict:
    headers = ["Arrangement", "Flipped cells", "Failed groups"] + (["Detected"] if with_verdict else []) + (["Explanations that fit this pattern"] if with_pairs else [])
    rows = []
    for key, name, cells in _arrangements():
        r_f, c_f = pg.syndrome(pg.flip(full, cells), CONVENTION)
        failed = ", ".join([f"R{i + 1}" for i in r_f] + [f"C{j + 1}" for j in c_f])
        row = [{"text": name}, {"text": ", ".join(pg.label(c) for c in cells)}, {"text": failed}]
        if with_verdict:
            row.append({"text": "Yes", "chip": "pass"})
        if with_pairs:
            row.append({"text": f"{pg.pairs_sharing_pattern(full, cells)} different two-cell pairs", "chip": "warn"})
        rows.append(row)
    if single_row:
        cell = _facts()["cell23"]
        r_f, c_f = pg.syndrome(pg.flip(full, [cell]), CONVENTION)
        failed = ", ".join([f"R{i + 1}" for i in r_f] + [f"C{j + 1}" for j in c_f])
        same = sum(1 for x in pg.all_cells(full) if pg.syndrome(pg.flip(full, [x]), CONVENTION) == (r_f, c_f))
        row = [{"text": "One cell (C2.3)"}, {"text": pg.label(cell)}, {"text": failed}]
        if with_verdict:
            row.append({"text": "Yes", "chip": "pass"})
        if with_pairs:
            row.append({"text": f"{same} cell — if exactly one flipped", "chip": "pass"})
        rows.append(row)
    return table_panel(headers, rows, title="Two-cell errors: what the checks show")


# ---------------------------------------------------------------------------------------------------------------- public
_BUILDERS = {"C2.1": _c21, "C2.2": _c22, "C2.3": _c23, "C2.4": _c24}


def parse_move_id(move_id: str) -> tuple[str, str, int]:
    subsection, ped, number = move_id.split("-")
    if subsection not in _BUILDERS or ped not in ("P1", "P2", "P3") or not number.startswith("M"):
        raise ValueError(f"not a C2 move id: {move_id}")
    return subsection, ped, int(number[1:])


def has_visual(move_id: str) -> bool:
    try:
        parse_move_id(move_id)
    except ValueError:
        return False
    return True


def build(move_id: str, stage: str, contract_id: str | None = None) -> dict:
    """The view-model for ``move_id`` at ``stage`` ('prompt' only differs for guided P2 moves), for the given contract version
    (default: the active one).  A session passes the version it is bound to, so a V2 session keeps seeing its own example."""
    if stage not in ("prompt", "complete"):
        raise ValueError("invalid visual stage")
    subsection, ped, idx = parse_move_id(move_id)
    if not 1 <= idx <= 5:
        raise ValueError("invalid move number")
    token = _CONTRACT_ID.set(contract_id)
    try:
        model = _BUILDERS[subsection](ped, idx, stage if ped == "P2" else "complete")
    finally:
        _CONTRACT_ID.reset(token)
    model["legend"] = legend(model)
    return model


def legend(model: dict) -> list[str]:
    used = set()
    for panel in model["panels"]:
        cells = panel["cells"] if panel["kind"] == "frame" else [c for row in panel.get("rows", []) for c in row] if panel["kind"] == "grid" else []
        for cell in cells:
            used.update(cell["flags"])
    return [LEGEND[k] for k in ("changed", "located", "corrected", "selected", "differs", "pending") if k in used]
