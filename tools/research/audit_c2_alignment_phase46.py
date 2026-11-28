#!/usr/bin/env python3
"""Phase 4.6 (Objective F): READ-ONLY teaching-to-assessment alignment audit of the original C2 bank vs C2_BANK_V2, for contracts V3 and V4 and all three
pedagogies.  Neither bank nor any contract is modified.  Everything here is a heuristic/structural measurement; difficulty, construct validity and
equivalence need learner data and expert review.   PYTHONPATH=src python tools/research/audit_c2_alignment_phase46.py --out <dir>"""
import argparse, itertools, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ORIGINAL = ROOT / "studies/networks_error_detection_parity_f1/v0.5/11_FIXED_ASSESSMENTS/C2.json"
CANDIDATE = ROOT / "src/solo_harness/studies/c2_assessment_bank_v2_candidate.json"
sys.path.insert(0, str(Path(__file__).parent))
from solo_harness.runtime.controlled_executor import CONTRACT_FILES, contract  # noqa: E402
from solo_harness.runtime import c2_math as m  # noqa: E402

# Concepts an item needs (hand-authored from the item roles; independent of the validator) and the pattern that evidences it being TAUGHT in move text.
CONCEPTS = {
    "K1_two_flips_preserve_single_parity": r"two flips? (?:preserve|leave|change the 1-count)|even (?:number of flips|flip counts?|counts?)|flips? preserve|passes despite corruption|odd (?:number of flips|flip counts?)",
    "K2_failed_row_and_column_pattern": r"row \d and column \d fail|rows? and columns? fail|row 1 and column 2 fail",
    "K3_intersection_locates_under_one_error": r"intersect",
    "K4_reverse_value_to_correct": r"revers",
    "K5_same_row_two_flips_row_passes_columns_fail": r"row 1 passes|same row|contains two flips|contains both flips",
    "K6_two_bit_pattern_not_uniquely_localised": r"r1c2 and r2c1|would also|not (?:be )?unique|cannot distinguish|same four failed|cannot (?:identify|locate)",
    "K7_construct_row_column_corner_parity": r"parity bits? (?:is|are|for)|corner",
    "K8_detection_is_not_localisation_or_correction": r"not (?:prove|identify|guarantee)|does not (?:identify|locate)|cannot (?:identify|locate|correct)|only (?:detects|detection)",
}
SLOT_NEEDS = {
    "original": {"MCQ1": ["K1_two_flips_preserve_single_parity"], "MCQ2": ["K2_failed_row_and_column_pattern", "K3_intersection_locates_under_one_error"],
                 "MCQ3": ["K5_same_row_two_flips_row_passes_columns_fail"],
                 "SUB1": ["K5_same_row_two_flips_row_passes_columns_fail", "K6_two_bit_pattern_not_uniquely_localised", "K8_detection_is_not_localisation_or_correction"]},
    "C2_BANK_V2": {"MCQ1": ["K1_two_flips_preserve_single_parity"], "MCQ2": ["K2_failed_row_and_column_pattern", "K3_intersection_locates_under_one_error", "K4_reverse_value_to_correct"],
                   "MCQ3": ["K7_construct_row_column_corner_parity"],
                   "SUB1": ["K5_same_row_two_flips_row_passes_columns_fail", "K6_two_bit_pattern_not_uniquely_localised", "K8_detection_is_not_localisation_or_correction"]},
}
TOKEN = re.compile(r"(?<![01])[01]{4,6}(?![01])|R\d+C\d+")


def moves_of(cid, ped):
    out = []
    for sub, cell in contract("C2", cid)["subsections"].items():
        out += cell["moves_by_pedagogy"][ped]
    return sorted(out, key=lambda mv: (mv["id"].split("-")[0], int(mv["id"][-2:])))


def text_of(mv, include_fallback=True):
    t = " ".join(mv.get(k, "") for k in ("exact_delivery", "source_instructional_action", "completion_evidence"))
    return t if include_fallback else t.split("Fallback:")[0]


def concept_map(cid, ped):
    """First move at which each concept is taught, and whether it is taught only inside a guided move's Fallback (i.e. only if the learner did not produce it)."""
    mv_list, res = moves_of(cid, ped), {}
    for k, pat in CONCEPTS.items():
        first = next((mv["id"] for mv in mv_list if re.search(pat, text_of(mv).lower())), None)
        stated = next((mv["id"] for mv in mv_list if re.search(pat, text_of(mv, False).lower())), None)
        res[k] = {"first_move": first, "stated_outside_fallback": stated is not None, "first_move_outside_fallback": stated}
    return res


def item_tokens(item):
    tokens = set()
    blob = json.dumps(item["oracle"])
    for g in ("valid_grid", "received_grid"):
        for row in item["oracle"].get(g, []) or []:
            tokens.add(row)
    for k in ("valid_complete_frame", "received_frame"):
        if item["oracle"].get(k):
            tokens.add(item["oracle"][k])
    tokens.update(re.findall(r"R\d+C\d+", blob))
    return tokens


def alignment(bank_name, bank):
    needs, rows = SLOT_NEEDS[bank_name], []
    for cid in CONTRACT_FILES["C2"]:
        if cid.endswith("V2"):
            continue
        for ped in ("P1", "P2", "P3"):
            cm = concept_map(cid, ped)
            taught_tokens = set()
            for mv in moves_of(cid, ped):
                taught_tokens |= set(TOKEN.findall(text_of(mv)))
            for slot, ks in needs.items():
                gaps = [k for k in ks if cm[k]["first_move"] is None]
                fb_only = [k for k in ks if cm[k]["first_move"] and not cm[k]["stated_outside_fallback"]]
                rows.append({"bank": bank_name, "contract": cid, "pedagogy": ped, "slot": slot, "required": ks, "not_taught_anywhere": gaps,
                             "taught_only_inside_guided_fallback": fb_only, "first_moves": {k: cm[k]["first_move"] for k in ks}})
    reuse = []
    for cid in CONTRACT_FILES["C2"]:
        if cid.endswith("V2"):
            continue
        fx = contract("C2", cid)["fixed_cases"]
        base = fx["C2.1"]["initial_valid_complete_transmitted_frame"]
        taught_frame_flips = [set(c["flipped_positions"]) for c in fx["C2.1"]["cases"]]
        taught_grids = {tuple(fx["C2.2"]["receiver_corruption"]["received_grid"]), tuple(fx["C2.3"]["receiver_corruption"]["received_grid"])}
        valid = fx["C2.2"]["complete_transmitted_grid"]
        for case in fx["C2.4"]["two_bit_cases"]:
            taught_grids.add(tuple(m.flip_cells(valid, [m.parse_cell(x) for x in case["flipped_positions"]])))
        taught_cells = {fx["C2.2"]["receiver_corruption"]["changed_position"], fx["C2.3"]["localized_position"]}
        for sid in "ABC":
            for item in bank["sets"][sid]["private"]["mcqs"]:
                o = item["oracle"]
                if o.get("valid_complete_frame"):
                    flips = set(o["flipped_positions_1_based"])
                    level = ("EXACT_TAUGHT_CASE" if o["valid_complete_frame"] == base and flips in taught_frame_flips
                             else "SAME_FLIP_POSITIONS_DIFFERENT_FRAME" if flips in taught_frame_flips else "SAME_FRAME_NEW_FLIPS" if o["valid_complete_frame"] == base else "NOVEL")
                    detail = {"frame": o["valid_complete_frame"], "flips": sorted(flips)}
                else:
                    grid = tuple(o.get("received_grid") or [])
                    cells = o.get("flipped_positions") or ([o["flipped_position"]] if o.get("flipped_position") else [])
                    level = ("EXACT_TAUGHT_CASE" if grid in taught_grids else "SAME_CELL_LABEL_DIFFERENT_GRID" if set(cells) & taught_cells else "NOVEL")
                    detail = {"received_grid": list(grid), "cells": cells}
                reuse.append({"bank": bank_name, "set": sid, "item": item["id"], "contract": cid, "reuse_level": level, **detail})
    return rows, reuse


def distractors(bank_name, bank):
    """For grid-localisation MCQs: is every distractor pair a REAL single-flip outcome (a meaningful misconception) rather than nonsense?"""
    out = []
    for sid in "ABC":
        for q, p in zip(bank["sets"][sid]["public"]["mcqs"], bank["sets"][sid]["private"]["mcqs"]):
            grid = q.get("grid")
            if not grid or "failed_rows" not in p["oracle"] or p["oracle"].get("flipped_positions"):
                continue
            rows = [r.replace(" ", "") for r in grid]
            actual = m.failed_groups(rows) if all(m.is_bits(r) for r in rows) else None
            opts = []
            for o in q["options"]:
                mt = re.fullmatch(r"R(\d)\s*(?:and|,)\s*C(\d)", o["text"].strip())
                opts.append({"id": o["id"], "text": o["text"], "is_key": o["id"] == p["correct_option_id"],
                             "is_pair": bool(mt), "within_grid": bool(mt) and 1 <= int(mt.group(1)) <= len(rows) and 1 <= int(mt.group(2)) <= len(rows[0]),
                             "is_actual_failure": bool(mt) and actual == ([int(mt.group(1))], [int(mt.group(2))])})
            if not any(o["is_pair"] for o in opts):
                out.append({"bank": bank_name, "set": sid, "item": q["id"], "grid": rows, "not_evaluated": "options are not 'R<i> and C<j>' pairs (different item format)"})
                continue
            out.append({"bank": bank_name, "set": sid, "item": q["id"], "grid": rows, "recomputed_failed_groups": actual, "authored_key": p["correct_option_id"],
                        "keyed_option_matches_recomputation": any(o["is_key"] and o["is_actual_failure"] for o in opts),
                        "number_of_options_matching_recomputation": sum(o["is_actual_failure"] for o in opts), "options": opts})
    return out


def coverage(bank):
    return {slot: sorted({tuple(x) for x in [m_.get("subsection_refs") for sid in "ABC" for m_ in bank["sets"][sid]["private"]["mcqs"] if m_["id"] == slot]})
            for slot in ("MCQ1", "MCQ2", "MCQ3")}


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    banks = {"original": json.loads(ORIGINAL.read_text()), "C2_BANK_V2": json.loads(CANDIDATE.read_text())}
    report = {"read_only": True, "banks": {}, "coverage_difference": {}}
    for name, bank in banks.items():
        rows, reuse = alignment(name, bank)
        report["banks"][name] = {"slots": {s["slot"]: {"role": s["role"], "subsections": s["subsections"]} for s in bank["blueprint"]["slots"]},
                                 "alignment": rows, "example_reuse": reuse, "distractors": distractors(name, bank),
                                 "gaps": [r for r in rows if r["not_taught_anywhere"]], "fallback_only": [r for r in rows if r["taught_only_inside_guided_fallback"]]}
    o, v = report["banks"]["original"]["slots"], report["banks"]["C2_BANK_V2"]["slots"]
    report["coverage_difference"] = {s: {"original": [o[s]["role"], o[s]["subsections"]], "C2_BANK_V2": [v[s]["role"], v[s]["subsections"]], "same_role": o[s]["role"] == v[s]["role"]} for s in o}
    (out / "alignment_phase46.json").write_text(json.dumps(report, indent=2))
    for name in banks:
        b = report["banks"][name]
        print(name, "alignment rows", len(b["alignment"]), "gaps", len(b["gaps"]), "fallback_only", len(b["fallback_only"]),
              "exact taught-case items", sum(1 for r in b["example_reuse"] if r["reuse_level"] == "EXACT_TAUGHT_CASE"), "of", len(b["example_reuse"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
