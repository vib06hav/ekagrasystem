"""Independent mathematical verification of the C2_BANK_V2 candidate (Phase 4.2, Workstream D).

Re-implements even parity from first principles (it does NOT import the runtime validator or helpers) and writes a per-set / per-item evidence
table.  Exit status 0 only if every check passes.   Usage (repo root):  python tools/research/verify_c2_bank_v2.py [--out FILE]
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAND = ROOT / "src/solo_harness/studies/c2_assessment_bank_v2_candidate.json"
ACTIVE = ROOT / "studies/networks_error_detection_parity_f1/v0.5/11_FIXED_ASSESSMENTS/C2.json"
TEACH = {"rows": {"101", "010"}, "grids": {"1010 / 0101 / 1111"}, "cells": {"R1C2", "R2C3"}}
FAILS: list[str] = []


def ok(cond: bool, message: str) -> str:
    if not cond:
        FAILS.append(message)
    return "PASS" if cond else "**FAIL**"


def groups(grid):
    rows = {f"R{i+1}": row.count("1") % 2 == 0 for i, row in enumerate(grid)}
    cols = {f"C{c+1}": sum(int(r[c]) for r in grid) % 2 == 0 for c in range(len(grid[0]))}
    return rows, cols


def failed(grid):
    rows, cols = groups(grid)
    return [k for k, v in {**rows, **cols}.items() if not v]


def complete(data):
    rows = [r + str(r.count("1") % 2) for r in data]
    cols = "".join(str(sum(int(r[c]) for r in data) % 2) for c in range(3))
    return rows + [cols + str(cols.count("1") % 2)]


def flip(grid, cell):
    r, c = int(cell[1]) - 1, int(cell[3]) - 1
    g = [list(x) for x in grid]
    g[r][c] = "1" if g[r][c] == "0" else "0"
    return ["".join(x) for x in g]


def mcq1_row(set_id, q, p):
    o = p["oracle"]
    sent, recv = o["valid_complete_frame"], o["received_frame"]
    pos = o["flipped_positions_1_based"]
    flipped = list(sent)
    for x in pos:
        flipped[x - 1] = "1" if flipped[x - 1] == "0" else "0"
    checks = [ok(sent.count("1") % 2 == 0 and sent == o["payload"] + str(o["payload"].count("1") % 2), f"{set_id} MCQ1 sent frame"),
              ok("".join(flipped) == recv and recv != sent, f"{set_id} MCQ1 received frame"),
              ok(recv.count("1") % 2 == 0, f"{set_id} MCQ1 two flips keep parity even (check PASSES)"),
              ok(all(str(x) in q["stem"] for x in pos), f"{set_id} MCQ1 stem names positions")]
    key = next(x["text"] for x in q["options"] if x["id"] == p["correct_option_id"])
    keyok = ok(key == "It passes, even though the received frame is corrupted.", f"{set_id} MCQ1 key text")
    claims = {"A": "It fails (false: two flips keep the count of 1s even)", "C": "It identifies both positions (false: one pass/fail bit cannot locate)",
              "D": "It corrects both bits (false: parity detects, never corrects here)"}
    return (f"| {set_id} | MCQ1 | frame `{sent}` → positions {pos[0]},{pos[1]} → `{recv}` | ones {sent.count('1')} → {recv.count('1')} (even) | check **passes** | "
            f"key = '{key}' {keyok}; distractors: " + "; ".join(f"{k}: {v}" for k, v in claims.items()) + f" | {' '.join(checks)} |")


def mcq2_rows(set_id, q, p):
    o = p["oracle"]
    recv, valid, cell = o["received_grid"], o["valid_grid"], o["flipped_position"]
    f = failed(recv)
    fr, fc = [x for x in f if x[0] == "R"], [x for x in f if x[0] == "C"]
    checks = [ok(q["grid"] == recv, f"{set_id} MCQ2 public grid"), ok(flip(valid, cell) == recv, f"{set_id} MCQ2 received = valid with one flip"),
              ok(len(fr) == 1 and len(fc) == 1, f"{set_id} MCQ2 one failed row and one failed column"),
              ok(cell == fr[0] + fc[0], f"{set_id} MCQ2 intersection"),
              ok(int(recv[int(cell[1]) - 1][int(cell[3]) - 1]) == o["received_value_at_flipped_cell"], f"{set_id} MCQ2 received value"),
              ok(flip(recv, cell) == valid and failed(flip(recv, cell)) == [], f"{set_id} MCQ2 reversal reconstructs a fully valid grid")]
    out = [f"| {set_id} | MCQ2 | grid `{' / '.join(recv)}` | failed {fr[0]}, {fc[0]} → cell **{cell}**, received {o['received_value_at_flipped_cell']} → reverse to {1 - o['received_value_at_flipped_cell']} | reconstructed `{' / '.join(flip(recv, cell))}` valid | — | {' '.join(checks)} |"]
    correct = 0
    for opt in q["options"]:
        c = re.search(r"R\dC\d", opt["text"]).group(0)
        act = "reverse" if "reverse" in opt["text"] else "leave"
        if c == cell and act == "reverse":
            kind, correct = "CORRECT", correct + 1
        elif c == cell:
            kind = "right_cell_wrong_action (the parity bits do not repair a bit)"
        elif c[1] == cell[1]:
            kind = "right_row_wrong_column (adjacent_column)"
        elif c[3] == cell[3]:
            kind = "right_column_wrong_row (adjacent_row)"
        else:
            kind = "wrong_row_and_column"
        wrong_is_wrong = (kind == "CORRECT") == (opt["id"] == p["correct_option_id"])
        oid, otext = opt["id"], opt["text"]
        label = f"{set_id} MCQ2 option {oid} verdict matches key"
        out.append(f"| | | option {oid}: {otext} | | | {kind} | {ok(wrong_is_wrong, label)} |")
    out.append(f"| | | exactly one correct option | | | {correct} | {ok(correct == 1, f'{set_id} MCQ2 exactly one correct')} |")
    return out


def mcq3_rows(set_id, q, p):
    o = p["oracle"]
    data, comp = o["data_grid"], o["complete_grid"]
    ours = complete(data)
    checks = [ok(ours == comp, f"{set_id} MCQ3 oracle equals independent completion"), ok(failed(comp) == [], f"{set_id} MCQ3 every row and column even"),
              ok(" / ".join(data) in q["stem"], f"{set_id} MCQ3 stem shows data")]
    out = [f"| {set_id} | MCQ3 | data `{' / '.join(data)}` | row bits {[r[3] for r in comp[:2]]}, column bits `{comp[2][:3]}`, corner `{comp[2][3]}` | complete `{' / '.join(comp)}`, 7 groups even | — | {' '.join(checks)} |"]
    valid = 0
    for opt in q["options"]:
        rows = [x.strip() for x in opt["text"].split(" / ")]
        preserved = rows[0][:3] == data[0] and rows[1][:3] == data[1]
        bad = failed(rows)
        if rows == comp:
            kind, valid = "CORRECT", valid + 1
        else:
            tags = []
            if rows[:2] == comp[:2] and rows[2][:3] == comp[2][:3] and rows[2][3] != comp[2][3]:
                tags.append("corner_inverted")
            if all(r[3] != c[3] for r, c in zip(rows[:2], comp[:2])):
                tags.append("odd_row_bits")
            if rows[:2] == comp[:2] and all(a != b for a, b in zip(rows[2][:3], comp[2][:3])):
                tags.append("odd_column_bits")
            kind = ", ".join(tags) or "other_wrong_grid"
        oid = opt["id"]
        label = f"{set_id} MCQ3 option {oid}"
        verdict = ok(preserved and ((kind == "CORRECT") == (oid == p["correct_option_id"])) and ((not bad) == (kind == "CORRECT")), label)
        out.append(f"| | | option {oid}: `{opt['text']}` | data preserved: {preserved} | failing groups: {bad or 'none'} | {kind} | {verdict} |")
    out.append(f"| | | exactly one fully valid grid | | | {valid} | {ok(valid == 1, f'{set_id} MCQ3 exactly one valid')} |")
    return out


def main(argv) -> int:
    bank, active = json.loads(CAND.read_text()), json.loads(ACTIVE.read_text())
    lines = ["# C2_BANK_V2 independent verification (generated by tools/research/verify_c2_bank_v2.py)", "",
             f"Candidate `{hashlib.sha256(CAND.read_bytes()).hexdigest()}`; original `{hashlib.sha256(ACTIVE.read_bytes()).hexdigest()}`.", "",
             "| Set | Item | Case | Working | Result | Option / misconception | Checks |", "|---|---|---|---|---|---|---|"]
    for s in "ABC":
        rec = bank["sets"][s]
        for q, p in zip(rec["public"]["mcqs"], rec["private"]["mcqs"]):
            if q["id"] == "MCQ1":
                lines.append(mcq1_row(rec["set_id"], q, p))
            elif q["id"] == "MCQ2":
                lines += mcq2_rows(rec["set_id"], q, p)
            else:
                lines += mcq3_rows(rec["set_id"], q, p)
    lines += ["", "## Cross-set and cross-bank checks", "", "| Check | Result |", "|---|---|"]
    for s in "ABC":
        a, b = active["sets"][s], bank["sets"][s]
        same = json.dumps(a["public"]["subjective"], sort_keys=True) == json.dumps(b["public"]["subjective"], sort_keys=True) and \
            json.dumps(a["private"]["subjective_resolved"], sort_keys=True) == json.dumps(b["private"]["subjective_resolved"], sort_keys=True)
        lines.append(f"| SUB1 of set {s} byte-identical to the original (prompt, rubric, anchors, calibration, case) | {ok(same, f'SUB1 set {s}')} |")
    text = json.dumps(bank)
    for s in "ABC":
        pub = json.dumps(bank["sets"][s]["public"])
        reused = [r for r in TEACH["rows"] if f'"{r}"' in pub or f"({r} " in pub or f" {r})" in pub] + [g for g in TEACH["grids"] if g in pub] \
            + [c for q in bank["sets"][s]["public"]["mcqs"][1:2] for c in TEACH["cells"] if any(c in o["text"] and f"flipped cell is {c}" in o["text"] for o in q["options"])]
        lines.append(f"| Set {s} reuses no teaching example (rows 101/010, grid 1010/0101/1111, cells R1C2/R2C3 in MCQ2 options) | {ok(not reused, f'set {s} reuse {reused}')} |")
    lines.append(f"| Public snapshots contain no answer-bearing key | {ok(all(k not in json.dumps([bank['sets'][s]['public'] for s in 'ABC']) for k in ('correct_option_id', 'oracle', 'option_feedback', 'correct_answer')), 'public leak')} |")
    shapes = {s: [(len(bank['sets'][s]['public']['mcqs'][i]['options']), bank['sets'][s]['private']['mcqs'][i]['role']) for i in range(3)] for s in "ABC"}
    lines.append(f"| Parallel structure: same roles and 4 options per MCQ in all three sets | {ok(shapes['A'] == shapes['B'] == shapes['C'], 'parallel structure')} |")
    keys = {s: [m['correct_option_id'] for m in bank['sets'][s]['private']['mcqs']] for s in 'ABC'}
    lines.append(f"| Authored key positions (before per-learner shuffle) A/B/C: {keys} | informational |")
    lines += ["", f"**Failures: {len(FAILS)}**" + ("" if not FAILS else " — " + "; ".join(FAILS))]
    out = "\n".join(lines) + "\n"
    if "--out" in argv:
        Path(argv[argv.index("--out") + 1]).write_text(out, encoding="utf-8")
    print(out)
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
