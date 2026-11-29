from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_environment: Literal["development", "production"] = Field(
        default="production", validation_alias="APP_ENV"
    )
    database_url: str
    study_dir: Path
    activate_study_on_bootstrap: bool = False
    llm_provider: str = "aicredits_openai_compatible"
    aicredits_base_url: str | None = None
    aicredits_api_key: SecretStr | None = None
    llm_structured_output_mode: Literal["provider_native_json_schema", "json_text_fallback"] = "provider_native_json_schema"
    tutor_model: str | None = None
    judge_model: str | None = None
    tutor_temperature: float = Field(default=0.2, ge=0, le=2)
    judge_temperature: float = Field(default=0, ge=0, le=2)
    tutor_max_output_tokens: int = Field(default=2500, gt=0)
    judge_max_output_tokens: int = Field(default=6000, gt=0)
    llm_reasoning_effort: str | None = "low"
    llm_connect_timeout_seconds: int = Field(default=10, gt=0)
    llm_request_timeout_seconds: int = Field(default=120, gt=0)
    llm_stale_grace_seconds: int = Field(default=30, ge=0)
    app_host: str = "0.0.0.0"
    app_port: int = Field(default=8000, gt=0, le=65535)
    app_build_id: str = "dev"
    web_session_secret: SecretStr = SecretStr("development-only-session-secret-change-before-research")
    technical_hold_resolution_token: SecretStr | None = None
    log_level: str = "INFO"
    idempotency_retention_seconds: int = Field(default=43200, gt=0)
    research_data_dir: Path = Path("/app/research-data")
    require_active_capture: bool = False
    required_capture_streams: Literal["screen", "screen_and_webcam"] = "screen_and_webcam"
    enable_f1_v04_development: bool = False
    enable_v051_internal_testing: bool = False
    app_environment: Literal["development", "production"] = Field(
        default="production", validation_alias="APP_ENV"
    )
    # Phase 4.3: explicit authorization for the research-version selector (experimental teaching contract V4 / assessment bank C2_BANK_V2).
    # Default off: without it every session uses V3 + the original bank and any experimental request is refused server-side.
    enable_research_version_selection: bool = False
    enable_v051_unified_study: bool = False  # CHANGED: explicit opt-in for real C1--C4 execution
    enable_controlled_c11_pilot: bool = False  # internal v0.5 sessions only; default off
    enable_controlled_c1_full_pilot: bool = False  # explicit internal C1.1--C1.4 overlay; default off
    # C1-only cross-move conversation context. Read ONLY when a session is created, to stamp the session's
    # runtime_config_snapshot; a running session never re-reads it. Default off.
    enable_c1_conversation_context: bool = False
    # C1-only Tutor MOVE length enforcement. Default off and ships NO limits: it is active only when enabled AND caps are
    # supplied (JSON map of move id -> max words, "*" = default). Read only at session creation, like the flag above.
    enable_c1_tutor_word_caps: bool = False
    c1_tutor_word_caps: dict[str, int] = Field(default_factory=dict)
    v051_internal_testing_token: SecretStr | None = None
    # The implementation retains its v051 module names, but there is one
    # executable experimental study candidate: v0.5.
    # v0.5.5 is the immutable C1-C4 fixed-assessment revision.  Earlier
    # versions remain valid database identities and are never rewritten.
    v051_internal_candidate_version: str = "v0.5.5"
    f1_v04_study_dir: Path = Path("/app/studies/networks_error_detection_parity_f1/v0.4")
    active_capture_max_age_seconds: int = Field(default=15, gt=0)  # recorder heartbeat age
    participant_study_title: str = "Learning study"
    participant_intro_text: str = "You will complete four guided learning sections. Each section contains a teaching conversation, a brief mental-effort rating, and an independent assessment."
    participant_privacy_text: str = "Privacy, consent, withdrawal, and data-use information will be provided here before participant deployment."
    participant_support_text: str = "Researcher contact and support instructions will be provided here."

    @field_validator("c1_tutor_word_caps", mode="before")
    @classmethod
    def positive_integer_word_caps(cls, value):
        """Fail at settings initialisation, never at participant join. Keys: a move id or "*"; values: positive ints."""
        if value in (None, ""):
            return {}
        if not isinstance(value, dict):
            raise ValueError("C1_TUTOR_WORD_CAPS must be a JSON object mapping a move id (or '*') to a positive integer")
        for key, cap in value.items():
            if not isinstance(key, str) or not key.strip():
                raise ValueError("C1_TUTOR_WORD_CAPS keys must be non-empty strings (a move id or '*')")
            if isinstance(cap, bool) or not isinstance(cap, int) or cap < 1:
                raise ValueError(f"C1_TUTOR_WORD_CAPS[{key!r}] must be a positive integer, got {cap!r}")
        return value

    @field_validator("database_url")
    @classmethod
    def postgres_only(cls, value: str) -> str:
        if not value.startswith("postgresql+"):
            raise ValueError("DATABASE_URL must use a PostgreSQL SQLAlchemy dialect")
        return value

    @model_validator(mode="after")
    def timeout_order(self) -> "Settings":
        if self.llm_stale_grace_seconds + self.llm_request_timeout_seconds <= self.llm_request_timeout_seconds:
            raise ValueError("LLM_STALE_GRACE_SECONDS must be positive")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
