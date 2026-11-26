"""Optional, per-session cap on the length of a C1 Tutor MOVE reply.

Technique transferred from the C3 isolated pilot (length is enforced by the backend before a message becomes visible,
not merely requested in the prompt), generalised so that it carries NO limits of its own. It is inert unless an
operator both enables it and supplies caps; the decision is stamped on the session at creation and a running session
never re-reads settings (the same rule as the C1 conversation-context flag).
"""
from __future__ import annotations
import re

SESSION_CONFIG_KEY = "c1_tutor_word_caps"
DEFAULT_CAP_KEY = "*"
MAX_REWRITES = 2
_WORD_RE = re.compile(r"[A-Za-z0-9]+(?:[’'-][A-Za-z0-9]+)*")


def word_count(text: str) -> int:
    return len(_WORD_RE.findall(text or ""))


def snapshot_entry(enabled: bool, caps: dict | None) -> dict:
    """Session-snapshot fragment. Empty (feature absent) unless enabled AND caps were configured."""
    if not enabled or not caps:
        return {}
    clean = {}
    for key, value in caps.items():
        if not isinstance(key, str) or isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError(f"invalid C1 tutor word cap {key!r}: caps must map a move id (or '*') to a positive integer")
        clean[key] = value
    return {SESSION_CONFIG_KEY: clean}


def cap_for_move(snapshot: dict | None, move_id: str) -> int | None:
    caps = (snapshot or {}).get(SESSION_CONFIG_KEY)
    if not isinstance(caps, dict):
        return None
    cap = caps.get(move_id, caps.get(DEFAULT_CAP_KEY))
    return cap if isinstance(cap, int) and not isinstance(cap, bool) and cap > 0 else None


def rewrite_instruction(count: int, cap: int, previous_output: dict) -> str:
    return (f"LENGTH REWRITE REQUIRED. Your previous learner_message used {count} words; the limit for this reply is {cap} words. "
            "Rewrite learner_message so it is within the limit, keeping every instructionally required idea, the same facts and the "
            "same teaching intent. Do not add new content. Keep ready_for_judge exactly as in your previous output. "
            "Return only the same JSON schema. Previous output: "
            + __import__("json").dumps(previous_output, ensure_ascii=False, sort_keys=True))
