"""Static V4 hint-ladder audit (Phase 4.4).  Computes, for every one of the 44 levels, measurable properties that help a human reviewer; it does NOT
rate leakage or helpfulness (that needs human blind review and learner data).  Also writes a blind-review sheet (levels shuffled, no model/author ratings).
Usage (repo root): PYTHONPATH=src python tools/research/audit_c2_hints.py [--out DIR]"""
from __future__ import annotations

import csv
import json
import random
import re
import sys
from pathlib import Path

from solo_harness.runtime.controlled_executor import contract

V4 = "EKAGRAAI_CONTROLLED_C2_V4"
STOP = set("the a an of to in is are and or that this it its be as at by for on with from what which when how do does did you your we our can will would if then than so not no only each any all one two both into about".split())


def words(t):
    return {w for w in re.findall(r"[a-z0-9]+", t.lower()) if w not in STOP and len(w) > 2}


def rows():
    spec = contract("C2", V4)
    out = []
    for sub in spec["subsections"].values():
        for m in sub["moves_by_pedagogy"]["P2"]:
            d = m["exact_delivery"]
            q = re.search(r"Ask: “(.*?)” Hint", d, re.S).group(1)
            fb = d.split("Fallback:")[-1]
            fb_only = words(fb) - words(q)
            prev = set()
            lad = m["hint_ladder"]
            for lv in lad["levels"]:
                hw = words(lv["text"])
                new_vs_q = hw - words(q)
                overlap_fb = len(hw & fb_only) / max(1, len(hw))
                jacc_prev = (len(hw & prev) / max(1, len(hw | prev))) if prev else None
                out.append({"move": m["id"], "level": lv["level"], "kind": lv["kind"], "source": lv["source"], "text": lv["text"], "words": len(lv["text"].split()),
                            "is_question": "?" in lv["text"], "new_content_words_vs_question": len(new_vs_q), "answer_vocab_overlap": round(overlap_fb, 2),
                            "jaccard_with_previous_level": None if jacc_prev is None else round(jacc_prev, 2),
                            "digits_or_coords": bool(re.search(r"\bR\dC\d\b|\b[01]{3,}\b|\d", lv["text"])), "is_last_level": lv["level"] == len(lad["levels"]),
                            "withheld_authored_hint_exists": "withheld_authored_hint" in lad})
                prev |= hw
    return out


def main(argv):
    r = rows()
    out = Path(argv[argv.index("--out") + 1]) if "--out" in argv else Path("docs/audits/c2/phase4_4/evidence")
    out.mkdir(parents=True, exist_ok=True)
    (out / "hint_static_audit.json").write_text(json.dumps(r, indent=1), encoding="utf-8")
    md = ["| Move | L | Kind | Source | Words | Question? | New content words vs question | Answer-vocabulary overlap | Overlap with earlier levels | Digits/coords |", "|---|---|---|---|---|---|---|---|---|---|"]
    for x in r:
        md.append(f"| {x['move']} | {x['level']} | {x['kind']} | {x['source']} | {x['words']} | {x['is_question']} | {x['new_content_words_vs_question']} | {x['answer_vocab_overlap']} | {x['jaccard_with_previous_level']} | {x['digits_or_coords']} |")
    (out / "hint_static_audit.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    rng = random.Random(44)                                                  # fixed seed: the shuffled order is reproducible
    sheet = [{"review_id": f"H{i+1:02d}", "move_question": next(re.search(r"Ask: “(.*?)” Hint", m["exact_delivery"], re.S).group(1) for s in contract("C2", V4)["subsections"].values()
                                                                for m in s["moves_by_pedagogy"]["P2"] if m["id"] == x["move"]), "hint_text": x["text"]} for i, x in enumerate(rng.sample(r, len(r)))]
    key = {s["review_id"]: {"move": next(x for x in r if x["text"] == s["hint_text"] and True)["move"]} for s in sheet}
    with open(out / "hint_blind_review_sheet.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["review_id", "move_question_shown_to_learner", "hint_text", "reveals_answer_0to3", "names_answer_bearing_detail_yes_no", "introduces_new_concept_yes_no", "helps_progress_0to3", "comments"])
        for s in sheet:
            w.writerow([s["review_id"], s["move_question"], s["hint_text"], "", "", "", "", ""])
    (out / "hint_blind_review_key.json").write_text(json.dumps(key, indent=1), encoding="utf-8")
    n = len(r)
    print(f"{n} levels; last levels: {sum(x['is_last_level'] for x in r)}; with digits/coords: {sum(x['digits_or_coords'] for x in r)}; "
          f"mean answer-vocab overlap {sum(x['answer_vocab_overlap'] for x in r)/n:.2f}; max {max(x['answer_vocab_overlap'] for x in r):.2f}")
    top = sorted(r, key=lambda x: -x["answer_vocab_overlap"])[:8]
    for x in top:
        print(f"  {x['answer_vocab_overlap']:.2f} {x['move']} L{x['level']} {x['text'][:90]}")


if __name__ == "__main__":
    main(sys.argv[1:])
