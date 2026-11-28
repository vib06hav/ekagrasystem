"""C2-029 cross-move audit (Phase 4.2): which evidence tokens reach each move's Tutor facts, Judge facts and full prompts?

For every one of the 60 C2 moves of a contract version, collect the *evidence tokens* (bit strings of 4-6 digits and R<r>C<c>
coordinates) that appear in (a) the facts selected for the move, (b) the serialized Tutor prompt and (c) the serialized Judge prompt, at both
the question stage and the replied stage, and compare them with the tokens that the SAME pedagogy has already shown to the learner (the
authored text of every earlier subsection, plus moves 1..n of the current subsection).

  FOREIGN  = token in the prompt/facts that no authored text of this pedagogy has shown yet (a case belonging to a later move, or another move)
  MISSING  = token in this move's own authored text that is absent from its facts (the Judge/Tutor lacks ground truth the move relies on)

No provider is called; nothing is written except the markdown/json named by --out.
Usage (repo root):  PYTHONPATH=src python tools/research/audit_c2_cross_move_facts.py [--version V4] [--out DIR]
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from solo_harness.runtime.controlled_executor import contract, instance
from solo_harness.runtime.controlled_unified_prompts import _selected_facts, judge_prompt, tutor_prompt

TOKEN = re.compile(r"\b[01]{4,6}\b|R\dC\d")
SUBS = ("C2.1", "C2.2", "C2.3", "C2.4")
PEDS = ("P1", "P2", "P3")


def tokens(text: str) -> set[str]:
    return set(TOKEN.findall(text))


def prompts(contract_id: str, move: dict, replied: bool):
    sub, ped, num = move["id"].split("-")
    dialogue = [{"id": "t", "role": "TUTOR", "content": "q",
                 "instructional_trace": {"pilot_move_id": move["id"], "pilot_response_mode": "MOVE"}}]
    if replied:
        dialogue.append({"id": "l", "role": "LEARNER", "content": "x", "instructional_trace": None})
    mv = {**{k: v for k, v in move.items() if k != "exact_delivery"}, "contract_id": contract_id}
    index = int(num[1:]) - 1
    tutor = tutor_prompt(None, {}, dialogue, None, instance(sub, ped, contract_id), mv, index)
    judge = judge_prompt(None, {}, dialogue, instance(sub, ped, contract_id), mv, index, num == "M05", {})
    return mv, str(tutor), str(judge)


def audit(contract_id: str) -> list[dict]:
    spec = contract("C2", contract_id)
    # The coordinate legend (position_roles) names every grid cell; it defines the notation, it is not case evidence.
    legend = {sub: tokens(json.dumps(spec["fixed_cases"][sub].get("position_roles", {}))) for sub in SUBS}
    rows = []
    for ped in PEDS:
        shown: set[str] = set()
        for sub in SUBS:
            for move in spec["subsections"][sub]["moves_by_pedagogy"][ped]:
                own = tokens(move["exact_delivery"])
                shown |= own
                mv, _, _ = prompts(contract_id, move, False)
                facts = _selected_facts(mv)
                fact_tokens = tokens(json.dumps({k: v for k, v in facts.items() if k != "position_roles"}, ensure_ascii=False))
                per_prompt = {}
                for replied in (False, True):
                    _, t, j = prompts(contract_id, move, replied)
                    per_prompt[("replied" if replied else "question")] = (tokens(t), tokens(j))
                foreign_facts = sorted(fact_tokens - shown)
                allowed = shown | legend[sub]
                foreign_by_stage = {stage: sorted({x for s in pair for x in s} - allowed) for stage, pair in per_prompt.items()}
                foreign_prompts = sorted(set(foreign_by_stage["question"]) | set(foreign_by_stage["replied"]))
                missing = sorted(own - fact_tokens)
                rows.append({
                    "move": move["id"], "pedagogy": ped, "fact_keys": sorted(facts),
                    "facts_tokens": sorted(fact_tokens), "own_tokens": sorted(own),
                    "foreign_in_facts": foreign_facts, "foreign_in_prompts": foreign_prompts, "foreign_question_stage": foreign_by_stage["question"], "foreign_replied_stage": foreign_by_stage["replied"], "missing_from_facts": missing,
                    "interactive": bool(move.get("learner_response_policy", {}).get("opportunities_to_respond")
                                        if isinstance(move.get("learner_response_policy"), dict) else False),
                })
    return rows


def render(contract_id: str, rows: list[dict]) -> str:
    out = [f"# C2-029 move-by-move evidence audit — `{contract_id}`", "",
           "FOREIGN = token in the facts/prompts that this pedagogy has not yet shown. MISSING = token in the move's own text that is not in its facts.", "",
           "| Move | Fact keys | Tokens in facts | FOREIGN in facts | FOREIGN in any prompt | MISSING from facts |", "|---|---|---|---|---|---|"]
    for r in rows:
        f = lambda xs: ", ".join(xs) if xs else "—"  # noqa: E731
        out.append(f"| {r['move']} | {', '.join(r['fact_keys'])} | {f(r['facts_tokens'])} | {f(r['foreign_in_facts'])} | {f(r['foreign_in_prompts'])} | {f(r['missing_from_facts'])} |")
    bad = [r for r in rows if r["foreign_in_facts"] or r["foreign_in_prompts"]]
    out += ["", f"Moves: {len(rows)}. Moves with FOREIGN evidence: {len(bad)} ({', '.join(r['move'] for r in bad) or 'none'}).",
            f"Moves with MISSING evidence: {len([r for r in rows if r['missing_from_facts']])}."]
    return "\n".join(out) + "\n"


def main(argv) -> int:
    version = "V4"
    out_dir = None
    if "--version" in argv:
        version = argv[argv.index("--version") + 1]
    if "--out" in argv:
        out_dir = Path(argv[argv.index("--out") + 1])
    contract_id = f"EKAGRAAI_CONTROLLED_C2_{version}"
    rows = audit(contract_id)
    text = render(contract_id, rows)
    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / f"c2_029_audit_{version}.md").write_text(text, encoding="utf-8")
        (out_dir / f"c2_029_audit_{version}.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
