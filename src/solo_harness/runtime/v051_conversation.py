"""Wire schemas shared by the four section-specific Tutor and Judge builders."""
from __future__ import annotations


from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _Wire(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class ConversationJudgeOutput(_Wire):
    """The Judge makes the semantic decision; persistence owns its provenance."""
    decision: Literal["CONTINUE", "ADVANCE", "HOLD"]
    guidance: str = Field(min_length=1, max_length=4000)


class V051TutorOutput(_Wire):
    """Natural learner-facing instruction plus a non-authoritative review hint."""
    learner_message: str = Field(min_length=1, max_length=4000)
    ready_for_judge: bool = False
