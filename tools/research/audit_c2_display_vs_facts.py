"""O-1 audit (Phase 4.4): what the learner SEES in a move's visual versus what the Tutor/Judge are GIVEN.

For each of the 60 C2 moves of a contract version, at the complete stage, extract the grid rows, flagged cells (changed / located / corrected / failed
groups) and note text the visual shows, and compare with the tokens in (a) the facts selected for the move, (b) the move's action text.  A displayed
token that appears in neither is 'invisible to the Tutor'.  Tokens = grid row strings (3-4 bits, 5-6 bit frames) and R<r>C<c> labels.
Usage (repo root): PYTHONPATH=src python tools/research/audit_c2_display_vs_facts.py [--version V4] [--out DIR]
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from solo_harness.runtime.controlled_executor import contract, visual_descriptor
from solo_harness.runtime.controlled_unified_prompts import _selected_facts

TOKEN = re.compile(r"\\b[01]{3,6}\\b|R\\dC\\d".replace("\\\\", "\\"))
SUBS, PEDS = ("C2.1", "C2.2", "C2.3", "C2.4"), ("P1", "P2", "P3")


def tokens(text: str) -> set[str]:
    return set(re.findall(r"\b[01]{3,6}\b|R\dC\d", text))


def displayed(descriptor: dict) -> dict:
    grids, flagged, notes, frames = set(), set(), [], set()
    grid = descriptor.get("c2_grid") or {}

    def walk(node):
        if isinstance(node, dict):
            if "rows" in node and node.get("kind") == "grid":
                for row in node["rows"]:
                    grids.add("".join(c["v"] for c in row))
                    for c in row:
                        if set(c.get("flags") or []) & {"changed", "located", "corrected"}:
                            flagged.add(c["label"])
            for key, value in node.items():
                if key in ("notes",) and isinstance(value, list):
                    notes.extend(str(x) for x in value)
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)
    walk(grid)
    text = json.dumps(grid)
    for match in re.findall(r'"v": "([01]{5,6})"', text):
        frames.add(match)
    return {"grids": grids, "flagged": flagged, "notes": notes, "text_tokens": tokens(" ".join(notes))}


def audit(contract_id: str) -> list[dict]:
    spec = contract("C2", contract_id)
    rows = []
    for ped in PEDS:
        for sub in SUBS:
            for move in spec["subsections"][sub]["moves_by_pedagogy"][ped]:
                mv = {**{k: v for k, v in move.items() if k != "exact_delivery"}, "contract_id": contract_id}
                d = displayed(visual_descriptor(mv, {}, "complete"))
                facts = _selected_facts(mv)
                fact_tokens = tokens(json.dumps({k: v for k, v in facts.items() if k != "position_roles"}))
                action = tokens(move["source_instructional_action"] + " " + move["completion_evidence"])
                shown = d["grids"] | d["flagged"] | d["text_tokens"]
                missing_facts = sorted(shown - fact_tokens)
                invisible = sorted(shown - fact_tokens - action)
                rows.append({"move": move["id"], "displayed_grids": sorted(d["grids"]), "flagged": sorted(d["flagged"]),
                             "note_tokens": sorted(d["text_tokens"]), "fact_keys": sorted(facts), "missing_from_facts": missing_facts,
                             "invisible_to_tutor": invisible})
    return rows


def render(contract_id, rows):
    out = [f"# O-1 display-vs-facts audit — `{contract_id}`", "", "| Move | Displayed grids | Flagged cells | Missing from facts | Missing from facts AND action text |", "|---|---|---|---|---|"]
    f = lambda xs: ", ".join(xs) if xs else "—"  # noqa: E731
    for r in rows:
        out.append(f"| {r['move']} | {f(r['displayed_grids'])} | {f(r['flagged'])} | {f(r['missing_from_facts'])} | {f(r['invisible_to_tutor'])} |")
    bad = [r["move"] for r in rows if r["invisible_to_tutor"]]
    out += ["", f"Moves: {len(rows)}; with displayed values invisible to the Tutor: {len(bad)} ({', '.join(bad) or 'none'})."]
    return "\n".join(out) + "\n"


def main(argv):
    version = argv[argv.index("--version") + 1] if "--version" in argv else "V4"
    cid = f"EKAGRAAI_CONTROLLED_C2_{version}"
    rows = audit(cid)
    text = render(cid, rows)
    if "--out" in argv:
        d = Path(argv[argv.index("--out") + 1]); d.mkdir(parents=True, exist_ok=True)
        (d / f"o1_display_vs_facts_{version}.md").write_text(text, encoding="utf-8")
        (d / f"o1_display_vs_facts_{version}.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main(sys.argv[1:])
