"""Capture offline C1 pilot prompts and server-rendered visuals for review."""
from __future__ import annotations

import argparse
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from solo_harness.runtime.controlled_c1_isolated_pilot import judge_prompt, tutor_prompt, visual_descriptor
from solo_harness.studies.controlled_c1 import c1_instance, contract


def main(output: Path):
    output.mkdir(parents=True, exist_ok=False)
    root = Path(__file__).resolve().parents[2]
    template = Environment(loader=FileSystemLoader(root / "src/solo_harness/templates"),
                           undefined=StrictUndefined).get_template("partials/session/controlled_c11_visual.html")
    for subsection, block in contract()["subsections"].items():
        for pedagogy, moves in block["moves_by_pedagogy"].items():
            instance = c1_instance(subsection, pedagogy)
            for index, move in enumerate(moves):
                label = move["id"].replace(".", "_").replace("-", "_")
                stages = (("QUESTION", 0, False), ("QUESTION_REPLY", 0, True), ("HINT_1", 1, True),
                          ("HINT_2", 2, True), ("FINAL", 2, False)) if move["learner_response_policy"] == "guided" else (("MOVE", 0, False),)
                for name, count, reply in stages:
                    stage = "QUESTION" if name == "QUESTION_REPLY" else None if name == "MOVE" else name
                    prompt = tutor_prompt(None, {}, [], None, instance, move, index,
                                          p2_stage=stage, p2_hint_count=count, has_learner_reply=reply)
                    (output / f"{label}_{name}_TUTOR.txt").write_text(prompt, encoding="utf-8")
                judge = judge_prompt(None, {}, [], instance, move, index, index == len(moves) - 1, {})
                (output / f"{label}_JUDGE.txt").write_text(judge, encoding="utf-8")
                for stage in ("prompt", "complete"):
                    visual = visual_descriptor(move, instance, stage)
                    if visual:
                        html = template.render(item={"visual": visual})
                        (output / f"{label}_{stage}.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    main(parser.parse_args().output)
