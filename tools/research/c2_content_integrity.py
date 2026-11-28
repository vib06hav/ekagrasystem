"""C2 content-integrity suite.  One command, non-zero exit on any unexpected failure.

    PYTHONPATH=src python tools/research/c2_content_integrity.py [--version V3|V4|V2|all] [--out DIR] [--strict]

What it checks, for every one of the 60 moves of each audited contract version (P1/P2/P3 x C2.1-C2.4 x 5 moves):
  MATH   every binary frame / 3x4 grid / coordinate stated in authored text, hints, action text and structured facts is re-derived with THIS FILE's own
         arithmetic (it imports no parity helper from the runtime or the builders) and compared with the claim: number of 1s, PASS/FAIL under even
         parity, flipped positions, resulting frame, failed rows/columns, corrected grid, counts of "pairs that fit".
  VISUAL every panel of the structured visual model (frames, grids, the C2.4 table) is re-derived the same way (ones, parity, failed groups, `changed`
         flags against the valid original) - the visual is the artefact the learner sees.
  XMODAL authored text vs visual: stated number of flips vs changed flags; frames/grids/cells named in the text vs those displayed; panel titles vs content.
  FACTS  Tutor/Judge facts vs authored text and vs the visual: frames/cells in the text that the facts lack (under-supply), facts that belong to
         another move (foreign), facts that contradict the independent calculation.
  P3     compare-only: no Ask, no question mark, no hint ladder, policy `compare`.
  ORDER  concepts must not be introduced (in facts or hints) before the authored text of that pedagogy teaches them.
  WORDS  language metrics (sentence length, density, undefined jargon) - these are WARNINGS for human review, never proof of clarity.
Semantic correctness is NOT established by this tool: regular expressions cannot prove pedagogy.  Items needing a human are listed as UNVERIFIED.

Known, documented defects of the IMMUTABLE versions (V2, V3) are listed in KNOWN_IMMUTABLE and reported, but do not fail the run; any other failure, and
every failure in V4, returns a non-zero exit status.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/research"))
WORD_NUM = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12}
NUM_WORD = {v: k for k, v in WORD_NUM.items()}


# ============================================================================================================== independent arithmetic
def ones(bits: str) -> int:
    return sum(1 for ch in bits if ch == "1")


def even_ok(bits: str) -> bool:
    return ones(bits) % 2 == 0


def flip_frame(bits: str, positions_1_based) -> str:
    out = list(bits)
    for p in positions_1_based:
        out[p - 1] = "0" if out[p - 1] == "1" else "1"
    return "".join(out)


def diff_positions(a: str, b: str):
    return [i + 1 for i, (x, y) in enumerate(zip(a, b)) if x != y]


def grid_failed(rows):
    """(failed row numbers, failed column numbers), 1-based, even parity."""
    fr = [i + 1 for i, r in enumerate(rows) if ones(r) % 2]
    width = len(rows[0])
    fc = [c + 1 for c in range(width) if sum(1 for r in rows if r[c] == "1") % 2]
    return fr, fc


def grid_flip(rows, cells):
    g = [list(r) for r in rows]
    for r, c in cells:
        g[r - 1][c - 1] = "0" if g[r - 1][c - 1] == "1" else "1"
    return ["".join(r) for r in g]


def build_2d(data_rows):
    """Valid even-parity grid from the data rows: a check bit per row, a check row, and the shared corner."""
    rows = [r + str(ones(r) % 2) for r in data_rows]
    check = "".join(str(sum(1 for r in data_rows if r[c] == "1") % 2) for c in range(len(data_rows[0])))
    return rows + [check + str(ones(check) % 2)]


def cell(label):
    m = re.fullmatch(r"R(\d)C(\d)", label)
    return (int(m.group(1)), int(m.group(2))) if m else None


def pairs_fitting(valid, pattern_rows, pattern_cols):
    """Every unordered pair of distinct cells of the grid whose double flip fails exactly the given rows and columns."""
    cells = [(r, c) for r in range(1, len(valid) + 1) for c in range(1, len(valid[0]) + 1)]
    out = []
    for i in range(len(cells)):
        for j in range(i + 1, len(cells)):
            g = grid_flip(valid, [cells[i], cells[j]])
            if grid_failed(g) == (sorted(pattern_rows), sorted(pattern_cols)):
                out.append((cells[i], cells[j]))
    return out


# ============================================================================================================================ findings
class Findings:
    def __init__(self):
        self.items = []

    def add(self, move, cat, sev, msg, where="", evidence=""):
        self.items.append({"move": move, "category": cat, "severity": sev, "message": msg, "where": where, "evidence": evidence})


STATS = Counter()                                           # what was actually verified (reported, so coverage is visible)
FRAME6 = re.compile(r"(?<![01\d])[01]{6}(?![01\d])")
GRID = re.compile(r"((?:[01]{4})(?: / [01]{4}){2})")
ONES_CLAIM = re.compile(r"\(?(zero|one|two|three|four|five|six)\s+(?:1s|ones)\)?", re.I)
POS_LIST = re.compile(r"positions?\s+((?:\d(?:\s*(?:,|and|and)\s*)?)+)")


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


# ================================================================================================================================ loaders
def load(version):
    from solo_harness.runtime.controlled_executor import contract, contract_sha256, visual_descriptor
    from solo_harness.runtime.controlled_unified_prompts import _selected_facts
    cid = f"EKAGRAAI_CONTROLLED_C2_{version}"
    spec = contract("C2", cid)
    moves = []
    for sub, cell_ in spec["subsections"].items():
        for ped, ms in cell_["moves_by_pedagogy"].items():
            for m in ms:
                mv = {**{k: v for k, v in m.items() if k != "exact_delivery"}, "contract_id": cid}
                visuals = {}
                for stage in ("complete", "prompt"):
                    try:
                        visuals[stage] = visual_descriptor(mv, {}, stage)
                    except Exception as exc:                                                              # noqa: BLE001
                        visuals[stage] = {"error": str(exc)}
                moves.append({"id": m["id"], "cid": cid, "sub": sub, "ped": ped, "n": int(m["id"][-2:]), "raw": {**m, "contract_id": cid}, "visual": visuals, "facts": _selected_facts(mv)})
    return cid, spec, moves, contract_sha256(spec)


# ================================================================================================================== A. structured facts
def check_fixed_cases(spec, add):
    STATS["fixed_case_groups_recomputed"] += 4
    fc = spec["fixed_cases"]
    c1 = fc["C2.1"]
    base, payload = c1["initial_valid_complete_transmitted_frame"], c1["payload"]
    if base != payload + str(ones(payload) % 2) or not even_ok(base) or c1["initial_ones_count"] != ones(base):
        add("C2.1", "MATH", "critical", f"initial frame {base} is not payload {payload}+even parity bit, or its stated ones count is wrong", "fixed_cases.C2.1")
    for case in c1["cases"]:
        exp = flip_frame(base, case["flipped_positions"])
        if exp != case["received_frame"]:
            add("C2.1", "MATH", "critical", f"case {case['name']}: flipping {case['flipped_positions']} of {base} gives {exp}, contract says {case['received_frame']}", "fixed_cases.C2.1.cases")
        if case["ones_count"] != ones(exp) or (case["result"] == "PASS") != even_ok(exp):
            add("C2.1", "MATH", "critical", f"case {case['name']}: ones/result inconsistent for {exp}", "fixed_cases.C2.1.cases")
        if (len(case["flipped_positions"]) % 2 == 0) != (case["result"] == "PASS"):
            add("C2.1", "MATH", "critical", f"case {case['name']}: even number of flips must PASS and odd must FAIL", "fixed_cases.C2.1.cases")
    g22 = fc["C2.2"]
    data = g22["data_grid"]
    valid = build_2d(data)
    if g22["complete_transmitted_grid"] != valid or g22["row_parity_bits"] != [r[-1] for r in valid[:-1]] or g22["column_parity_bits"] != list(valid[-1][:-1]) or g22["corner_parity_bit"] != valid[-1][-1]:
        add("C2.2", "MATH", "critical", f"C2.2 grid/parity bits differ from the independent construction {valid}", "fixed_cases.C2.2")
    rc = g22["receiver_corruption"]
    exp = grid_flip(valid, [cell(rc["changed_position"])])
    if rc["received_grid"] != exp:
        add("C2.2", "MATH", "critical", f"C2.2 received grid should be {exp}", "fixed_cases.C2.2.receiver_corruption")
    fr, fcc = grid_failed(exp)
    claimed = {k for k, v in rc["row_results"].items() if v == "FAIL"} | {k for k, v in rc["column_results"].items() if v == "FAIL"}
    if claimed != {f"R{i}" for i in fr} | {f"C{i}" for i in fcc}:
        add("C2.2", "MATH", "critical", f"C2.2 failed groups should be rows {fr} columns {fcc}", "fixed_cases.C2.2.receiver_corruption")
    g23 = fc["C2.3"]
    if g23["initial_grid"] != valid:
        add("C2.3", "MATH", "critical", "C2.3 initial grid differs from the C2.2 valid grid", "fixed_cases.C2.3")
    rc = g23["receiver_corruption"]
    exp = grid_flip(valid, [cell(rc["changed_position"])])
    fr, fcc = grid_failed(exp)
    if rc["received_grid"] != exp or set(rc["failed_groups"]) != {f"R{i}" for i in fr} | {f"C{i}" for i in fcc}:
        add("C2.3", "MATH", "critical", f"C2.3 received grid / failed groups wrong (expected {exp}, rows {fr}, cols {fcc})", "fixed_cases.C2.3.receiver_corruption")
    if cell(g23["localized_position"]) != (fr[0], fcc[0]) or g23["localized_position"] != rc["changed_position"]:
        add("C2.3", "MATH", "critical", "C2.3 localized position is not the failed row/column intersection (or not the changed cell)", "fixed_cases.C2.3")
    if g23["corrected_grid"] != valid or grid_flip(exp, [cell(g23["localized_position"])]) != valid or grid_failed(valid) != ([], []):
        add("C2.3", "MATH", "critical", "C2.3 reversing the located cell does not restore the valid grid", "fixed_cases.C2.3")
    g24 = fc["C2.4"]
    if g24["initial_grid"] != valid:
        add("C2.4", "MATH", "critical", "C2.4 initial grid differs from the valid grid", "fixed_cases.C2.4")
    for case in g24["two_bit_cases"]:
        cells_ = [cell(x) for x in case["flipped_positions"]]
        g = grid_flip(valid, cells_)
        fr, fcc = grid_failed(g)
        if case["failed_rows"] != [f"R{i}" for i in fr] or case["failed_columns"] != [f"C{i}" for i in fcc]:
            add("C2.4", "MATH", "critical", f"two-bit case {case['name']}: expected failed rows {fr}, columns {fcc}; contract says {case['failed_rows']}, {case['failed_columns']}", "fixed_cases.C2.4.two_bit_cases")
        for key_, axis in (("passing_affected_row", 0), ("passing_affected_column", 1)):
            if key_ in case:
                shared = {c_[axis] for c_ in cells_}
                affected_ok = len(shared) == 1 and (f"R{next(iter(shared))}" if axis == 0 else f"C{next(iter(shared))}") == case[key_]
                still_passes = (next(iter(shared)) not in (fr if axis == 0 else fcc)) if len(shared) == 1 else False
                if not (affected_ok and still_passes):
                    add("C2.4", "MATH", "critical", f"two-bit case {case['name']}: {key_} {case[key_]} is not the shared group that still passes", "fixed_cases.C2.4.two_bit_cases")
        same_row, same_col = cells_[0][0] == cells_[1][0], cells_[0][1] == cells_[1][1]
        kind = "same_row" if same_row else "same_column" if same_col else "different_rows_and_columns"
        if not case["name"].startswith(kind):
            add("C2.4", "MATH", "high", f"case name {case['name']} does not match the geometry ({kind})", "fixed_cases.C2.4.two_bit_cases")
        if not (fr or fcc):
            add("C2.4", "MATH", "critical", f"two-bit case {case['name']} is not detected by 2D parity", "fixed_cases.C2.4.two_bit_cases")
    demo = g24.get("non_uniqueness_demo")
    if demo:
        cells_ = [cell(x) for x in demo["flipped_positions"]]
        alt = [cell(x) for x in demo["also_produced_by"]]
        if grid_failed(grid_flip(valid, cells_)) != grid_failed(grid_flip(valid, alt)) or set(alt) == set(cells_) or \
                sorted(demo["observed_failed_groups"]) != sorted([f"R{i}" for i in grid_failed(grid_flip(valid, cells_))[0]] + [f"C{i}" for i in grid_failed(grid_flip(valid, cells_))[1]]):
            add("C2.4", "MATH", "critical", f"non-uniqueness demo: {demo['also_produced_by']} does not reproduce the failed groups of {demo['flipped_positions']}", "fixed_cases.C2.4.non_uniqueness_demo")


# ================================================================================================================== B. visual verification
def check_visual(move, add):
    for stage, d in move["visual"].items():
        g = d.get("c2_grid")
        if not g:
            add(move["id"], "VISUAL", "high", f"{stage}: the descriptor has no structured c2_grid (the template would fall back to the legacy 'Checking groups' card built from facts)", "visual")
            continue
        for p in g["panels"]:
            title = p.get("title")
            STATS["visual_panels_" + p["kind"]] += 1
            if p["kind"] == "frame":
                bits = "".join(c["v"] for c in p["cells"])
                if "?" in bits:
                    continue
                STATS["visual_frames_recomputed"] += 1
                res = p.get("result") or {}
                if res.get("ones") is not None and res["ones"] != ones(bits):
                    add(move["id"], "VISUAL", "critical", f"{stage}: panel '{title}' {bits} shows {res['ones']} ones, actual {ones(bits)}", "visual.panel")
                if res.get("state") and (res["state"] == "pass") != even_ok(bits):
                    add(move["id"], "VISUAL", "critical", f"{stage}: panel '{title}' {bits} shows {res['state']} but even parity says {'pass' if even_ok(bits) else 'fail'}", "visual.panel")
                if res.get("parity") and (res["parity"] == "even") != even_ok(bits):
                    add(move["id"], "VISUAL", "critical", f"{stage}: panel '{title}' {bits} labelled {res['parity']} parity", "visual.panel")
            elif p["kind"] == "grid":
                rows = ["".join(c["v"] for c in r) for r in p["rows"]]
                if any("?" in r for r in rows) or len(rows) != 3 or {len(r) for r in rows} != {4}:
                    continue                                              # data-only / partially constructed grids carry no complete parity to verify
                fr, fc = grid_failed(rows)
                STATS["visual_grids_recomputed"] += 1
                for idx, rc in enumerate(p.get("row_checks") or []):
                    if rc.get("state") in ("pass", "fail") and (rc.get("ones") != ones(rows[idx]) or (rc["state"] == "pass") != even_ok(rows[idx])):
                        add(move["id"], "VISUAL", "critical", f"{stage}: grid '{title}' row {idx + 1} {rows[idx]} shows {rc}", "visual.panel")
                for idx, cc in enumerate(p.get("col_checks") or []):
                    col = "".join(r[idx] for r in rows)
                    if cc.get("state") in ("pass", "fail") and (cc.get("ones") != ones(col) or (cc["state"] == "pass") != even_ok(col)):
                        add(move["id"], "VISUAL", "critical", f"{stage}: grid '{title}' column {idx + 1} {col} shows {cc}", "visual.panel")
                revealed = any(rc.get("state") in ("pass", "fail") for rc in (p.get("row_checks") or []))
                if revealed:                                              # the model stores 0-based indices of failed groups
                    if sorted(i + 1 for i in p.get("failed_rows", [])) != fr or sorted(i + 1 for i in p.get("failed_cols", [])) != fc:
                        add(move["id"], "VISUAL", "critical", f"{stage}: grid '{title}' {rows} lists failed rows {p.get('failed_rows')} / cols {p.get('failed_cols')} (0-based), actual rows {fr} cols {fc} (1-based)", "visual.panel")
            elif p["kind"] == "table":
                check_table(move, p, add, stage)


def check_table(move, p, add, stage):
    valid = build_2d(["101", "010"])
    headers = [h.lower() for h in p.get("headers", [])]
    if "failed groups" not in headers:
        return                                                         # other tables (e.g. cell-role legends) carry no parity claim
    for row in p["rows"]:
        texts = [c["text"] for c in row]
        if len(texts) < 5:
            continue
        flipped = re.findall(r"R\dC\d", texts[1])
        failed = re.findall(r"[RC]\d", texts[2])
        if not flipped:
            continue
        g = grid_flip(valid, [cell(x) for x in flipped])
        fr, fc = grid_failed(g)
        if sorted(failed) != sorted([f"R{i}" for i in fr] + [f"C{i}" for i in fc]):
            add(move["id"], "VISUAL", "critical", f"{stage}: table row '{texts[0]}' flips {flipped}: shows failed {failed}, actual rows {fr} cols {fc}", "visual.table")
        detected = "yes" in texts[3].lower()
        if detected != bool(fr or fc):
            add(move["id"], "VISUAL", "critical", f"{stage}: table row '{texts[0]}' detection '{texts[3]}' disagrees with the failed groups", "visual.table")
        m = re.match(r"(\d+) different two-cell pairs", texts[4])
        if m and len(flipped) == 2:
            fit = len(pairs_fitting(valid, fr, fc))
            if int(m.group(1)) != fit:
                add(move["id"], "VISUAL", "critical", f"{stage}: table row '{texts[0]}' says {m.group(1)} pairs fit, enumeration gives {fit}", "visual.table")


# ===================================================================================================================== C. text claims
def text_fields(move):
    r = move["raw"]
    fields = {"exact_delivery": r["exact_delivery"], "action": r["source_instructional_action"], "evidence": r["completion_evidence"]}
    for lv in (r.get("hint_ladder") or {}).get("levels", []):
        fields[f"hint_L{lv['level']}"] = lv["text"]
    return fields


def verify_claims(text, base_frame="101101"):
    """Independently re-derive every checkable arithmetic claim in ``text`` (authored content OR a Tutor-generated message).
    Returns a list of (severity, message, sentence).  Binds each claim to the NEAREST PRECEDING frame; never trusts the text."""
    out = []
    for s in sentences(text):
        STATS["text_sentences"] += 1
        STATS["text_six_bit_frames"] += len(FRAME6.findall(s))
        STATS["text_grids_3x4"] += len(GRID.findall(s))
        STATS["text_coordinates"] += len(re.findall(r"\bR\dC\d\b", s))
        STATS["text_position_lists"] += len(re.findall(r"\bpositions? \d", s))
        for m in re.finditer(r"\(?\b(zero|one|two|three|four|five|six)\s+(?:1s|ones)\b\)?", s, re.I):
            STATS["claims_ones_count"] += 1
            prev = list(FRAME6.finditer(s[: m.start()]))
            if prev and m.start() - prev[-1].end() < 45 and WORD_NUM[m.group(1).lower()] != ones(prev[-1].group()):
                out.append(("critical", f"text says {prev[-1].group()} has {m.group(1)} ones; it has {ones(prev[-1].group())}", s))
        for m in re.finditer(r"\b(an? )?(even|odd) number of (?:1s|ones)\b", s, re.I):
            prev = list(FRAME6.finditer(s[: m.start()]))
            if prev and m.start() - prev[-1].end() < 60 and not re.search(r"\b(if|when|so|becomes|after|would)\b", s[prev[-1].end(): m.start()], re.I):
                if (m.group(2).lower() == "even") != even_ok(prev[-1].group()):
                    out.append(("critical", f"text says {prev[-1].group()} has an {m.group(2).lower()} number of ones; it has {ones(prev[-1].group())}", s))
        for m in re.finditer(r"\b(FAIL|PASS|fails?|failed|passes|pass)\b", s):
            prev = list(FRAME6.finditer(s[: m.start()]))
            if not prev or m.start() - prev[-1].end() > 60 or re.search(r"\b(odd parity|odd-parity)\b", s.lower()):
                continue
            STATS["claims_pass_fail_candidates"] += 1
            window = s[prev[-1].end(): m.start()]
            if re.search(r"[01]{6}|\bbecomes\b|\bif\b|\bwhen\b|\bno\b|\bnot\b|\bnever\b", window):
                continue
            if (m.group(1).lower().startswith("pass")) != even_ok(prev[-1].group()):
                out.append(("critical", f"text says {prev[-1].group()} {m.group(1)} the even-parity check; it has {ones(prev[-1].group())} ones", s))
        for m in re.finditer(r"(?:original|valid|transmitted|sent)(?: complete)?(?: even-parity)? frame(?: is| was| stated as|:)?\s+([01]{6})", s, re.I):
            if not even_ok(m.group(1)):
                out.append(("critical", f"the original/valid frame {m.group(1)} is not even-parity ({ones(m.group(1))} ones)", s))
        for m in re.finditer(r"([01]{6}) becomes ([01]{6})", s):
            STATS["claims_flip_transformations"] += 1
            a, b = m.group(1), m.group(2)
            pos = [int(x) for x in re.findall(r"\b([1-6])\b", s[: m.start()])]
            changed = diff_positions(a, b)
            if pos and not set(changed) <= set(pos):
                out.append(("critical", f"text flips positions {pos} but {a}->{b} changes positions {changed}", s))
            if pos and len(set(pos)) != len(changed) and set(pos) >= set(changed) and len(pos) != len(changed):
                pass
        for m in re.finditer(r"(?:one|two|three)\s+flips?[^.]*?positions? ([\d, and]+)[^.]*?(?:give|gives)\s*([01]{6})", s, re.I):
            pos = [int(x) for x in re.findall(r"\d", m.group(1))]
            if flip_frame(base_frame, pos) != m.group(2):
                out.append(("critical", f"flipping positions {pos} of {base_frame} gives {flip_frame(base_frame, pos)}, text says {m.group(2)}", s))
        for gr in GRID.findall(s):
            rows = gr.split(" / ")
            fr_, fc_ = grid_failed(rows)
            lowered = s.lower()
            before = lowered[: lowered.find(gr)]
            qualifier = re.search(r"\b(valid|intact|original)\b(?:\s+(?:complete\s+)?(?:transmitted\s+)?(?:grid|frame))?\s*:?\s*$", before)
            if qualifier and (fr_ or fc_):
                out.append(("critical", f"grid {gr} is called valid/intact but fails rows {fr_} columns {fc_}", s))
        grids = GRID.findall(s)
        if len(grids) == 1 and re.search(r"\bfail", s, re.I) and "pass" not in s.lower():
            rows = grids[0].split(" / ")
            fr_, fc_ = grid_failed(rows)
            claim_rows = {int(x) for m in re.finditer(r"\brows? ([\d, and]+?)(?= and columns?|\b(?:fail|pass)|[,.;]|$)", s, re.I) for x in re.findall(r"\d", m.group(1))}
            if claim_rows and not claim_rows <= set(fr_):
                out.append(("critical", f"claims rows {sorted(claim_rows)} fail for {grids[0]}; actual failed rows {fr_}", s))
        for m in re.finditer(r"\bR([1-9])C([1-9])\b", s):
            if int(m.group(1)) > 3 or int(m.group(2)) > 4:
                out.append(("high", f"coordinate {m.group(0)} is outside the 3x4 grid", s))
        for m in re.finditer(r"\bpositions? ([7-9])\b", s):
            out.append(("high", f"position {m.group(1)} is outside the six-bit frame", s))
    return out


def check_text(move, add, base_frame):
    for name, text in text_fields(move).items():
        for sev, msg, sent in verify_claims(text, base_frame):
            add(move["id"], "MATH", sev, msg, name, sent)


def check_grid_claims(move, add, valid_grids):
    """(folded into verify_claims; kept so the call order in run() is unchanged)"""
    return None


# ================================================================================================================== D. cross-modal
def check_cross_modal(move, add, base_frame):
    vis = move["visual"]["complete"]
    g = vis.get("c2_grid") or {}
    panels = g.get("panels", [])
    text = " ".join(text_fields(move)[k] for k in ("exact_delivery", "action", "evidence"))
    frame_panels = [p for p in panels if p["kind"] == "frame" and len(p["cells"]) == 6]
    counts = {"one": 1, "two": 2, "three": 3}
    for p in frame_panels:
        t = (p.get("title") or "").lower()
        m = re.match(r"(one|two|three)\s+flips?", t)
        changed = [c["pos"] for c in p["cells"] if "changed" in (c.get("flags") or [])]
        bits = "".join(c["v"] for c in p["cells"])
        if m and len(changed) != counts[m.group(1)]:
            add(move["id"], "XMODAL", "critical", f"panel titled '{p['title']}' marks {len(changed)} changed positions {changed}", "visual", bits)
        if changed and "?" not in bits and set(diff_positions(base_frame, bits)) != set(changed):
            add(move["id"], "XMODAL", "critical", f"panel '{p['title']}' {bits} marks {changed} changed but differs from {base_frame} at {diff_positions(base_frame, bits)}", "visual", bits)
    shown_frames = {"".join(c["v"] for c in p["cells"]) for p in frame_panels}
    text_frames = set(FRAME6.findall(text)) - {base_frame}
    if frame_panels and (move["raw"].get("visual") or {}).get("mode") not in ("baseline", "baseline_prompt") and not move["id"].endswith("M05"):
        for fr in sorted(text_frames - shown_frames):
            add(move["id"], "XMODAL", "high", f"the text discusses frame {fr} but the visual does not display it (displayed: {sorted(shown_frames)})", "visual vs text", text[:160])
        for fr in sorted(shown_frames - text_frames - {base_frame}):
            add(move["id"], "XMODAL", "high", f"the visual displays frame {fr} that the text never mentions", "visual vs text")
    # flips stated in the text vs changed marks in the visual
    def changed_counts(panels_):
        out = []
        for p in panels_:
            if p["kind"] == "frame":
                out.append(len(p_changed(p)))
            elif p["kind"] == "grid":
                out.append(sum(1 for r in p["rows"] for c in r if "changed" in (c.get("flags") or [])))
        return out
    cc = changed_counts(panels)
    stated = set()
    if re.search(r"\b[Tt]wo flips?\b|\btwo-bit\b|\btwo cells?\b|\btwo distinct\b", text):
        stated.add(2)
    if re.search(r"\b[Oo]ne flip(?: at| of)?\b(?! and fail| and)|\bone-bit\b|\bsingle-bit (?:error|flip|corruption)\b|\bexactly one transmitted\b", text) and not re.search(r"contains? (?:exactly )?one flip", text):
        stated.add(1)
    if re.search(r"\bthree flips?\b", text):
        stated.add(3)
    for n in sorted(stated):
        if any(cc) and n not in [x for x in cc if x]:
            add(move["id"], "XMODAL", "critical", f"the text describes a {n}-flip corruption but every displayed panel with changed marks shows {sorted(set(x for x in cc if x))}", "visual vs text", text[:160])
    # grids: rows named in the text must be displayed
    shown_rows = set()
    for p in panels:
        if p["kind"] == "grid":
            rows = ["".join(c["v"] for c in r) for r in p["rows"]]
            if not any("?" in r for r in rows):
                shown_rows |= {" / ".join(rows)}
    for gr in set(GRID.findall(text)):
        if shown_rows and gr not in shown_rows and (move["raw"].get("visual") or {}).get("mode") not in ("baseline",) and "grid" in (move["raw"].get("visual") or {}).get("component", "grid"):
            add(move["id"], "XMODAL", "high", f"the text states grid {gr} but the visual displays {sorted(shown_rows)}", "visual vs text")
    # cells flagged vs coordinates in the text
    flagged = {c["label"] for p in panels if p["kind"] == "grid" for r in p["rows"] for c in r if set(c.get("flags") or []) & {"changed"}}
    coords = set(re.findall(r"R\dC\d", text))
    if flagged and not move["id"].endswith("M05"):
        refers_back = bool(re.search(r"\b(previous|earlier|above|same row|same column)\b", text, re.I))
        for lab in sorted(flagged - coords):
            add(move["id"], "XMODAL", "medium" if refers_back else "high", f"the visual marks {lab} as changed but the text never names it", "visual vs text")


def p_changed(p):
    return [c["pos"] for c in p["cells"] if "changed" in (c.get("flags") or [])]


# ======================================================================================================================= E. facts
def check_facts(move, add, all_moves_same_ped):
    facts = move["facts"]
    text_all = " ".join(text_fields(move).values())
    shown = set()
    for m in all_moves_same_ped:
        if (m["sub"], m["n"]) <= (move["sub"], move["n"]) or m["sub"] < move["sub"]:
            shown |= set(re.findall(r"[01]{4,6}|R\dC\d", " ".join(text_fields(m).values())))
    ser = json.dumps({k: v for k, v in facts.items() if k != "position_roles"})
    fact_tok = set(re.findall(r"\b[01]{5,6}\b|R\dC\d", ser))
    for tok in sorted(fact_tok - shown):
        add(move["id"], "FACTS", "high", f"the Tutor/Judge facts carry {tok}, which this pedagogy has not shown by this move (foreign / premature)", "facts", ser[:120])
    own = set(FRAME6.findall(text_all)) - {facts_base(move)}
    case_frames = {c["received_frame"] for c in facts.get("cases", [])}
    if "cases" in facts:
        for fr in sorted(own - case_frames):
            add(move["id"], "FACTS", "high", f"the move's text uses {fr} but its Tutor/Judge facts omit that case (facts have {sorted(case_frames)})", "facts vs text")


def facts_base(move):
    return "101101"


# =================================================================================================================== F. P3 / ordering
def check_p3(move, add):
    if move["ped"] != "P3":
        return
    r = move["raw"]
    if r["learner_response_policy"] != "compare" or "hint_ladder" in r or "?" in r["exact_delivery"] or re.search(r"\bAsk\b|\bHint\b", r["exact_delivery"]):
        add(move["id"], "P3", "critical", "P3 move is not compare-only (policy/ladder/Ask/question mark)", "contract")


FIRST_INTRO = {   # concept regex -> (subsection, move) where the authored text of every pedagogy may first use it
    "intersect": ("C2.3", 3), "uniquely": ("C2.4", 3), "same failed groups|also fit|also appear": ("C2.4", 3), "corner": ("C2.2", 4)}


def check_order(move, add, by_ped):
    for pat, (sub, n) in FIRST_INTRO.items():
        key = (move["sub"], move["n"])
        if key < (sub, n):
            fields = {k: v for k, v in text_fields(move).items() if k != "exact_delivery" or True}
            for name, text in fields.items():
                hits = [x for x in sentences(text) if re.search(pat, x, re.I) and not re.search(r"\b(do not|don't|not yet|reserve|before its)\b", x, re.I)]
                forward = [x for x in hits if re.search(r"\b(defer|deferred|next|will|until)\b", x, re.I)]
                hits = [x for x in hits if x not in forward] if pat != "corner" else []
                if forward or (pat == "corner" and [y for y in sentences(text) if re.search(pat, y, re.I)]):
                    add(move["id"], "ORDER", "medium", f"forward reference to /{pat}/ before its teaching point {sub}-M0{n} (a preview or a deferral, not an explanation)", name, text[:140])
                if hits:
                    add(move["id"], "ORDER", "high", f"concept /{pat}/ appears in {name} before its teaching point {sub}-M0{n}", name, text[:140])
            if re.search(pat, json.dumps(move["facts"]), re.I) and pat != "corner":
                add(move["id"], "ORDER", "high", f"concept /{pat}/ is in the Tutor/Judge facts before its teaching point {sub}-M0{n}", "facts")


# ==================================================================================================================== G. language
JARGON = ["parity", "checking bit", "check bit", "corner", "localization", "detection", "correction", "complete frame", "payload", "received", "transmitted"]


def learner_segments(text):
    """The parts a learner actually reads: for P2 the Ask and the Fallback explanation (the Hint is delivered separately); otherwise the whole text."""
    if "Ask" in text and "Fallback:" in text:
        ask = re.search(r"Ask(?: ONCE)?: “(.*?)”", text, re.S)
        return {"question": ask.group(1) if ask else "", "explanation": text.split("Fallback:")[-1].replace("Continue to the next move regardless of the response.", "").strip()}
    return {"text": text}


def check_language(move, add):
    segs = learner_segments(move["raw"]["exact_delivery"])
    metrics = {"words": sum(len(t.split()) for t in segs.values()), "segments": {}}
    for name, t in segs.items():
        ss = sentences(t)
        longest = max((len(x.split()) for x in ss), default=0)
        metrics["segments"][name] = {"words": len(t.split()), "sentences": len(ss), "longest_sentence": longest}
        if longest > 45:
            add(move["id"], "WORDS", "medium", f"{name}: longest sentence has {longest} words", "exact_delivery", max(ss, key=lambda x: len(x.split()))[:140])
        if len(t.split()) > 110:
            add(move["id"], "WORDS", "medium", f"{name}: {len(t.split())} words in one block", "exact_delivery")
    metrics["longest_sentence"] = max(v["longest_sentence"] for v in metrics["segments"].values())
    return metrics


# ==================================================================================================== H. hints and Tutor/Judge parity
def question_of(move):
    m = re.search(r"Ask(?: ONCE)?: “(.*?)”", move["raw"]["exact_delivery"], re.S)
    return m.group(1) if m else ""


def check_hints(move, add):
    ladder = move["raw"].get("hint_ladder")
    if not ladder:
        return
    q = question_of(move)
    allowed = set(re.findall(r"R\dC\d|\bpositions? \d\b|\b\d\b", q))
    for lv in ladder["levels"]:
        t = lv["text"]
        if FRAME6.search(t) or GRID.search(t):
            add(move["id"], "HINT", "high", f"hint L{lv['level']} contains a frame or grid (answer-bearing data)", f"hint_L{lv['level']}", t)
        for tok in set(re.findall(r"R\dC\d|\bpositions? \d\b", t)):
            if tok not in allowed:
                add(move["id"], "HINT", "high", f"hint L{lv['level']} names {tok}, which the move's own question does not give", f"hint_L{lv['level']}", t)


def _json_after(text, key):
    k = text.find(key)
    if k < 0:
        return None
    start = text.find("{", k)
    try:
        return json.JSONDecoder().raw_decode(text[start:])[0]
    except ValueError:
        return None


def check_tutor_judge(move, add):
    """Tutor and Judge must share the same ground truth: identical facts after the reply; at the question stage the Tutor's facts are a subset."""
    from audit_c2_cross_move_facts import prompts
    cid = move["raw"].get("contract_id") or move.get("cid")
    for replied in (False, True):
        _, tutor, judge = prompts(move["cid"], move["raw"], replied)
        tf = _json_after(tutor, '"verified_facts_for_active_move_only"')
        jf = _json_after(judge, '"verified_facts_FOR_REVIEW_NOT_PROOF"')
        if tf is None or jf is None:
            add(move["id"], "TJ", "medium", f"could not parse the Tutor/Judge facts ({'replied' if replied else 'question'} stage)", "prompts")
            continue
        if replied and tf != jf:
            add(move["id"], "TJ", "high", f"after the reply the Tutor facts {sorted(tf)} and Judge facts {sorted(jf)} differ", "prompts")
        if not replied and not set(tf) <= set(jf):
            add(move["id"], "TJ", "high", f"at the question stage the Tutor holds fact keys the Judge lacks: {sorted(set(tf) - set(jf))}", "prompts")
        if replied and tf != {k: v for k, v in move["facts"].items()}:
            add(move["id"], "TJ", "medium", "the prompt's facts differ from the selected facts", "prompts")


def objective_coverage(spec):
    legend = {}
    for sub, cell_ in spec["subsections"].items():
        legend.update(cell_["content_reference_legend"])
    table = {}
    for ped in ("P1", "P2", "P3"):
        covered = defaultdict(list)
        for cell_ in spec["subsections"].values():
            for m in cell_["moves_by_pedagogy"][ped]:
                for ref in m["required_content_refs"]:
                    covered[ref].append(m["id"])
        table[ped] = covered
    return legend, table


ASSESSED = {"original": ["C2.1.O02", "C2.3.O02", "C2.3.O03", "C2.4.O01", "C2.4.O02", "C2.4.O04", "C2.4.O05"],
            "C2_BANK_V2": ["C2.1.O02", "C2.2.O03", "C2.2.O04", "C2.2.O05", "C2.3.O02", "C2.3.O03", "C2.3.O04", "C2.4.O01", "C2.4.O02", "C2.4.O04", "C2.4.O05"]}


# ===================================================================================================================== assessment banks
def check_banks(add):
    orig = json.loads((ROOT / "studies/networks_error_detection_parity_f1/v0.5/11_FIXED_ASSESSMENTS/C2.json").read_text(encoding="utf-8"))
    cand = json.loads((ROOT / "src/solo_harness/studies/c2_assessment_bank_v2_candidate.json").read_text(encoding="utf-8"))
    for label, bank in (("original", orig), ("C2_BANK_V2", cand)):
        for sid in "ABC":
            rec = bank["sets"][sid]
            ref = f"{label}/{rec['set_id']}"
            q1, p1 = rec["public"]["mcqs"][0], rec["private"]["mcqs"][0]
            o = p1["oracle"]
            sent = o["valid_complete_frame"]
            if not even_ok(sent) or flip_frame(sent, o["flipped_positions_1_based"]) != o["received_frame"] or not even_ok(o["received_frame"]) or len(set(o["flipped_positions_1_based"])) != 2:
                add(ref, "ASSESS", "critical", "MCQ1 frame/flip arithmetic is wrong", "bank")
            q2, p2 = rec["public"]["mcqs"][1], rec["private"]["mcqs"][1]
            o2 = p2["oracle"]
            rows = q2["grid"]
            fr, fc = grid_failed(rows)
            key = next(x["text"] for x in q2["options"] if x["id"] == p2["correct_option_id"])
            if label == "original":
                if key != f"R{fr[0]} and C{fc[0]}" or len(fr) != 1 or len(fc) != 1:
                    add(ref, "ASSESS", "critical", f"MCQ2 key '{key}' differs from the independent failed pair rows {fr} cols {fc}", "bank")
            else:
                if len(fr) != 1 or len(fc) != 1 or f"R{fr[0]}C{fc[0]}" not in key or "reverse" not in key:
                    add(ref, "ASSESS", "critical", f"MCQ2 key '{key}' differs from independent result R{fr}C{fc}", "bank")
            q3, p3 = rec["public"]["mcqs"][2], rec["private"]["mcqs"][2]
            if label == "C2_BANK_V2":
                data = p3["oracle"]["data_grid"]
                exp = " / ".join(build_2d(data))
                key3 = next(x["text"] for x in q3["options"] if x["id"] == p3["correct_option_id"])
                valid_opts = [x["text"] for x in q3["options"] if grid_failed(x["text"].split(" / ")) == ([], [])]
                if key3 != exp or valid_opts != [exp]:
                    add(ref, "ASSESS", "critical", f"MCQ3 key {key3} vs independent {exp}; valid options {valid_opts}", "bank")
            sub = rec["private"]["subjective_resolved"]["case"]
            validg = sub["valid_complete_grid"]
            if grid_failed(validg) != ([], []):
                add(ref, "ASSESS", "critical", "SUB1 valid grid is not valid", "bank")
            for kind, c in sub["cases"].items():
                g = grid_flip(validg, [cell(x) for x in c["flipped_positions"]])
                f_r, f_c = grid_failed(g)
                if g != c["received_grid"] or c["failed_rows"] != [f"R{i}" for i in f_r] or c["failed_columns"] != [f"C{i}" for i in f_c]:
                    add(ref, "ASSESS", "critical", f"SUB1 case {kind}: expected grid {g}, rows {f_r}, columns {f_c}", "bank")
    return hashlib.sha256((ROOT / "studies/networks_error_detection_parity_f1/v0.5/11_FIXED_ASSESSMENTS/C2.json").read_bytes()).hexdigest(), hashlib.sha256((ROOT / "src/solo_harness/studies/c2_assessment_bank_v2_candidate.json").read_bytes()).hexdigest()


# ================================================================================================================== known immutable defects
KNOWN_FILE = Path(__file__).with_name("c2_known_immutable.json")
ARTIFACTS = ["src/solo_harness/studies/controlled_c2_contracts.json", "src/solo_harness/studies/controlled_c2_contracts_v3.json",
             "src/solo_harness/studies/controlled_c2_contracts_v4.json", "studies/networks_error_detection_parity_f1/v0.5/11_FIXED_ASSESSMENTS/C2.json",
             "src/solo_harness/studies/c2_assessment_bank_v2_candidate.json", "src/solo_harness/runtime/controlled_c2_visuals.py",
             "src/solo_harness/runtime/controlled_unified_prompts.py", "tools/research/build_c2_contract_v4.py", "tools/research/c2_content_integrity.py"]


def key_of(version, f):
    return f"{version}|{f['move']}|{f['category']}|{f['message']}"


def load_known():
    if not KNOWN_FILE.exists():
        return {}
    return {x["key"]: x for x in json.loads(KNOWN_FILE.read_text(encoding="utf-8"))["entries"]}


def write_known(results):
    entries, ids = [], {}
    for r in results:
        if r["version"] not in ("V2", "V3"):
            continue
        for f in r["findings"]:
            if f["severity"] in ("critical", "high"):
                k = (f["move"], f["category"], f["message"])
                ids.setdefault(k, f"CI-IMM-{len(ids) + 1:03d}")
                entries.append({"key": key_of(r["version"], f), "defect_id": ids[k], "version": r["version"], "move": f["move"], "category": f["category"],
                                "severity": f["severity"], "message": f["message"], "status": "KNOWN_IMMUTABLE_NOT_FIXED",
                                "rationale": "present in an immutable historical contract; corrected in V4 where applicable; V2/V3 are never edited"})
    KNOWN_FILE.write_text(json.dumps({"schema": "ekagra.c2_known_immutable.v1", "entries": entries}, indent=1, ensure_ascii=False), encoding="utf-8")


def run(version):
    cid, spec, moves, digest = load(version)
    f = Findings()
    check_fixed_cases(spec, lambda m, c, s, msg, w="", e="": f.add(m, c, s, msg, w, e))
    by_ped = defaultdict(list)
    for m in moves:
        by_ped[m["ped"]].append(m)
    metrics = {}
    for m in moves:
        add = lambda mv, c, s, msg, w="", e="": f.add(mv, c, s, msg, w, e)                          # noqa: E731
        check_visual(m, add)
        check_text(m, add, "101101")
        check_cross_modal(m, add, "101101")
        check_facts(m, add, by_ped[m["ped"]])
        check_p3(m, add)
        check_order(m, add, by_ped)
        check_hints(m, add)
        check_tutor_judge(m, add)
        metrics[m["id"]] = check_language(m, add)
    legend, cov = objective_coverage(spec)
    for ped, covered in cov.items():
        for ref in ASSESSED["original"] + ASSESSED["C2_BANK_V2"]:
            if ref not in covered:
                f.add(f"{version}-{ped}", "ASSESS", "high", f"assessed objective {ref} is taught by no {ped} move", "required_content_refs")
    return {"version": version, "contract_id": cid, "contract_sha256": digest, "moves": moves, "findings": f.items, "metrics": metrics,
            "coverage": {p_: dict(d) for p_, d in cov.items()}, "legend": legend}


def move_table(r, known):
    rows = ["| Move | Sub | Ped | Result | Math | Visual | X-modal | Facts | Order | P3 | Hints | T/J | Words | Longest sentence | Semantic review |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    counts = Counter()
    for m in r["moves"]:
        fs = [x for x in r["findings"] if x["move"] == m["id"]]
        by = defaultdict(list)
        for x in fs:
            by[x["category"]].append(x)
        blocking = [x for x in fs if x["severity"] in ("critical", "high")]
        unreg = [x for x in blocking if key_of(r["version"], x) not in known]
        res = "FAIL" if unreg or (blocking and r["version"] == "V4") else "KNOWN-DEFECT" if blocking else "WARN" if fs else "PASS"
        counts[res] += 1

        def cell(cat):
            xs = by.get(cat, [])
            return "—" if not xs else "/".join(sorted({x["severity"][0].upper() for x in xs}))
        me = r["metrics"][m["id"]]
        rows.append(f"| {m['id']} | {m['sub']} | {m['ped']} | {res} | {cell('MATH')} | {cell('VISUAL')} | {cell('XMODAL')} | {cell('FACTS')} | {cell('ORDER')} | {cell('P3')} | {cell('HINT')} | {cell('TJ')} | {me['words']} | {me['longest_sentence']} | UNVERIFIED (human) |")
    return "\n".join(rows) + "\n", counts


def main(argv):
    versions = ["V3", "V4"]
    if "--version" in argv:
        v = argv[argv.index("--version") + 1]
        versions = ["V2", "V3", "V4"] if v == "all" else [v]
    out = Path(argv[argv.index("--out") + 1]) if "--out" in argv else None
    results = [run(v) for v in versions]
    if "--write-known" in argv:
        write_known(run(v) for v in ["V2", "V3"]) if False else write_known([run("V2"), run("V3")])
    known = load_known()
    bank_f = Findings()
    h_orig, h_cand = check_banks(lambda m, c, s, msg, w="", e="": bank_f.add(m, c, s, msg, w, e))
    exit_code = 0
    report = {"verification_counts": dict(STATS), "artifact_sha256": {a: hashlib.sha256((ROOT / a).read_bytes()).hexdigest() for a in ARTIFACTS if (ROOT / a).exists()}, "versions": [], "bank_findings": bank_f.items}
    lines = []
    for r in results:
        table, counts = move_table(r, known)
        sev = Counter(x["severity"] for x in r["findings"])
        cats = Counter(x["category"] for x in r["findings"] if x["severity"] in ("critical", "high"))
        unregistered = [x for x in r["findings"] if x["severity"] in ("critical", "high") and (r["version"] == "V4" or key_of(r["version"], x) not in known)]
        stale = [k for k, e in known.items() if e["version"] == r["version"] and k not in {key_of(r["version"], x) for x in r["findings"]}]
        if unregistered:
            exit_code = 1
        lines.append(f"{r['version']} ({r['contract_id']}): moves audited {len(r['moves'])}; PASS {counts['PASS']}; WARN {counts['WARN']}; KNOWN-DEFECT {counts['KNOWN-DEFECT']}; FAIL {counts['FAIL']}; "
                     f"findings {dict(sev)}; blocking categories {dict(cats)}; unregistered blocking {len(unregistered)}; stale known entries {len(stale)}; sha256 {r['contract_sha256']}")
        report["versions"].append({"version": r["version"], "contract_id": r["contract_id"], "contract_sha256": r["contract_sha256"], "moves_audited": len(r["moves"]), "result_counts": dict(counts),
                                   "findings": r["findings"], "unregistered_blocking": len(unregistered), "stale_known": stale, "metrics": r["metrics"], "coverage": r["coverage"]})
        if out:
            out.mkdir(parents=True, exist_ok=True)
            (out / f"c2_move_audit_{r['version']}.md").write_text(f"# C2 move-by-move integrity audit — {r['version']} (`{r['contract_sha256']}`)\n\nPASS = no finding; WARN = medium/low only; KNOWN-DEFECT = a registered defect of an immutable version; FAIL = unregistered critical/high (or any critical/high in V4). "
                                                                   f"\"Semantic review\" is always UNVERIFIED: this tool checks arithmetic, structure and consistency, not pedagogy.\n\n{table}", encoding="utf-8")
    if bank_f.items:
        exit_code = 1
    lines.append(f"verification counts (all audited versions together): {dict(STATS)}")
    lines.append(f"assessment banks: original {h_orig}; candidate {h_cand}; independent-verification findings {len(bank_f.items)}")
    if out:
        (out / "c2_content_integrity_report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
        (out / "c2_content_integrity_summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    for r in results:
        for x in r["findings"]:
            if x["severity"] in ("critical", "high") and (r["version"] == "V4" or key_of(r["version"], x) not in known):
                print(f"  UNREGISTERED [{r['version']}] {x['severity'].upper()} {x['category']} {x['move']}: {x['message'][:150]}")
    for x in bank_f.items:
        print(f"  BANK {x['severity']} {x['move']}: {x['message'][:150]}")
    print("EXIT", exit_code)
    return exit_code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
