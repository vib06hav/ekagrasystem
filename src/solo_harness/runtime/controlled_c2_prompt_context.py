"""Verified, move-scoped context for C2; follows the C1 context-module boundary."""
from __future__ import annotations
import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path
from solo_harness.studies.controlled_c2 import contract

class C2PromptContractError(ValueError):
    """Scientific case, source contract, or delivery overlay is inconsistent."""

@lru_cache(maxsize=1)
def execution_overlay():
    data = json.loads((Path(__file__).parent.parent / "studies" / "controlled_c2_isolated_execution_overlay.json").read_text(encoding="utf-8"))
    expected = {m["id"] for s in contract()["subsections"].values() for g in s["moves_by_pedagogy"].values() for m in g}
    if data["source_contract_id"] != contract()["contract_id"] or set(data["moves"]) != expected or len(expected) != 60 or set(data["visual_cases"]) != expected:
        raise C2PromptContractError("C2 execution overlay does not match approved contract")
    return data

def execution_overlay_hash() -> str:
    return hashlib.sha256(json.dumps(execution_overlay(), sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()


def canonical_move(move_id: str) -> dict:
    match = re.fullmatch(r"(C2\.[1-4])-(P[123])-M(\d\d)", move_id)
    if not match:
        raise C2PromptContractError(f"invalid controlled C2 move identifier: {move_id}")
    subsection, pedagogy, _ = match.groups()
    matches = [m for m in contract()["subsections"][subsection]["moves_by_pedagogy"][pedagogy]
               if m["id"] == move_id]
    if len(matches) != 1:
        raise C2PromptContractError(f"unknown controlled C2 move: {move_id}")
    return matches[0]


def validate_move(move: dict, index: int) -> tuple[str, str]:
    move_id = move.get("id", "")
    original = canonical_move(move_id)
    if move != {k: v for k, v in original.items() if k != "exact_delivery"}:
        raise C2PromptContractError(f"move content differs from the 60-move source contract: {move_id}")
    sub, pedagogy = move_id.split("-")[:2]
    moves = contract()["subsections"][sub]["moves_by_pedagogy"][pedagogy]
    if type(index) is not int or not (0 <= index < len(moves)) or moves[index]["id"] != move_id:
        raise C2PromptContractError("move index does not match authored order")
    return sub, pedagogy


def delivery_spec(move):
    return execution_overlay()["moves"][move["id"]]

def science_library(subsection):
    return execution_overlay()["verified_fact_library"][subsection]

def selected_facts(move: dict, *, first_guided_turn: bool = False) -> dict[str, str]:
    spec = delivery_spec(move)
    keys = (spec["first_guided_fact_keys"] if first_guided_turn else spec["verified_fact_keys"])
    library = science_library(move["id"].split("-")[0])
    if keys is None:
        raise C2PromptContractError("missing first-guided fact set")
    missing = set(keys) - library.keys()
    if missing:
        raise C2PromptContractError(f"unknown scientific fact selector(s) {missing} for {move['id']}")
    return {("question_premises" if key.endswith("_question_premises") else key): library[key] for key in keys}


def current_move_dialogue(dialogue: list[dict], move_id: str) -> list[dict]:
    start = next((i for i, message in enumerate(dialogue) if message.get("role") == "TUTOR"
                  and (message.get("instructional_trace") or {}).get("pilot_move_id") == move_id), None)
    if start is None:
        return []
    return [{"id": m.get("id"), "role": m.get("role"), "content": m.get("content")}
            for m in dialogue[start:] if m.get("role") in ("TUTOR", "LEARNER")]


def conditional_prior_exchange(dialogue, move):
    # No C2 move has C1.2's authored conditional prior-exchange exception.
    return []
