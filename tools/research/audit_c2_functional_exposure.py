#!/usr/bin/env python3
"""Phase 4.7: FUNCTIONAL exposure analysis - does an assessment item ask about a situation whose ANSWER the lessons already showed?
For parity items the answer depends on WHICH positions flipped, not on the surrounding bit values, so reuse is judged by flipped positions/cells (the Phase 4.6
audit compared whole grids and therefore under-reported reuse).  Read-only; no bank or contract is modified.
  PYTHONPATH=src python tools/research/audit_c2_functional_exposure.py --out docs/audits/c2/phase4_7/evidence"""
import argparse, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from solo_harness.runtime import controlled_executor as ce  # noqa: E402

ORIGINAL = ROOT / "studies/networks_error_detection_parity_f1/v0.5/11_FIXED_ASSESSMENTS/C2.json"
CANDIDATE = ROOT / "src/solo_harness/studies/c2_assessment_bank_v2_candidate.json"


def taught(cid):
    fx = ce.contract("C2", cid)["fixed_cases"]
    frames = [(fx["C2.1"]["initial_valid_complete_transmitted_frame"], tuple(sorted(c["flipped_positions"]))) for c in fx["C2.1"]["cases"]]
    single_cells = {fx["C2.2"]["receiver_corruption"]["changed_position"], fx["C2.3"]["receiver_corruption"]["changed_position"]}
    pairs = {tuple(sorted(c["flipped_positions"])) for c in fx["C2.4"]["two_bit_cases"]}
    return frames, single_cells, pairs


def cells_in(text):
    return re.findall(r"R\d+C\d+", text)


def rows_for(bank_name, bank, cid):
    frames, singles, pairs = taught(cid)
    taught_flip_sets = {f for _b, f in frames}
    out = []
    for sid in "ABC":
        priv, pub = bank["sets"][sid]["private"], bank["sets"][sid]["public"]
        for item in priv["mcqs"]:
            o = item["oracle"]
            if "flipped_positions_1_based" in o:
                flips = tuple(sorted(o["flipped_positions_1_based"]))
                level = "SAME_FLIPS_AS_A_TAUGHT_CASE" if flips in taught_flip_sets else "NEW_FLIPS"
                out.append({"bank": bank_name, "set": sid, "item": item["id"], "contract": cid, "flips": list(flips), "functional_reuse": level,
                            "same_frame_and_flips": (o["valid_complete_frame"], flips) in frames})
            elif o.get("flipped_positions"):
                pr = tuple(sorted(o["flipped_positions"]))
                out.append({"bank": bank_name, "set": sid, "item": item["id"], "contract": cid, "cells": list(pr), "functional_reuse": "SAME_CELLS_AS_A_TAUGHT_CASE" if pr in pairs else "NEW_CELLS"})
            elif o.get("flipped_position"):
                out.append({"bank": bank_name, "set": sid, "item": item["id"], "contract": cid, "cells": [o["flipped_position"]],
                            "functional_reuse": "SAME_CELL_AS_A_TAUGHT_CASE" if o["flipped_position"] in singles else "NEW_CELL"})
            else:
                out.append({"bank": bank_name, "set": sid, "item": item["id"], "contract": cid, "functional_reuse": "NO_FLIP_SCENARIO (construction item)"})
        prompt = pub["subjective"]["prompt"]
        found = re.findall(r"\d\.\s*(Same row|Same column|Different rows and different columns):\s*(R\d+C\d+),\s*(R\d+C\d+)", prompt)
        for kind, a, b in found:
            pr = tuple(sorted((a, b)))
            out.append({"bank": bank_name, "set": sid, "item": f"SUB1:{kind}", "contract": cid, "cells": list(pr), "functional_reuse": "SAME_CELLS_AS_A_TAUGHT_CASE" if pr in pairs else "NEW_CELLS"})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    banks = {"original": json.loads(ORIGINAL.read_text()), "C2_BANK_V2": json.loads(CANDIDATE.read_text())}
    rows = []
    for cid in ("EKAGRAAI_CONTROLLED_C2_V3", "EKAGRAAI_CONTROLLED_C2_V4"):
        for name, bank in banks.items():
            rows += rows_for(name, bank, cid)
    summary = {}
    for r in rows:
        if r["contract"].endswith("V4"):
            summary.setdefault(r["bank"], {}).setdefault(r["functional_reuse"], []).append(f"{r['set']}:{r['item']}")
    rep = {"basis": "functional reuse = the flipped positions/cells of the item equal those of a taught case (the answer is then already shown by the lessons)", "rows": rows, "summary_v4": summary}
    (out / "functional_exposure.json").write_text(json.dumps(rep, indent=1))
    for bank, d in summary.items():
        print(bank)
        for k, v in d.items():
            print("  ", k, len(v), v)
    return 0


if __name__ == "__main__":
    sys.exit(main())
