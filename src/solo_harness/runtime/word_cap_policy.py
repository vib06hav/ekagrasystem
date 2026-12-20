"""Versioned backend-only tolerance for ordinary Tutor move delivery."""

WORD_CAP_POLICY = "bounded-margin-v1"


def enforcement_cap(target: int, policy: str | None) -> int:
    if policy is None:
        return target
    if policy != WORD_CAP_POLICY:
        raise ValueError("Unknown word-cap policy")
    return target + min(15, (target + 4) // 5)
