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
    llm_provider: str = "openrouter"
    aicredits_base_url: str | None = None
    aicredits_api_key: SecretStr | None = None
    openrouter_api_key: SecretStr | None = None
    llm_structured_output_mode: Literal["provider_native_json_schema", "json_text_fallback"] = "provider_native_json_schema"
    tutor_model: str | None = None
    judge_model: str | None = None
    tutor_temperature: float = Field(default=0.2, ge=0, le=2)
    judge_temperature: float = Field(default=0, ge=0, le=2)
    tutor_max_output_tokens: int = Field(default=2500, gt=0)
    judge_max_output_tokens: int = Field(default=6000, gt=0)
    # Applies only to controlled teaching calls, not assessment judging.
    llm_reasoning_effort: Literal["low", "medium", "high"] = "low"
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
    enable_v051_internal_testing: bool = False
    v051_internal_testing_token: SecretStr | None = None
    # The implementation retains its v051 module names, but there is one
    # executable experimental study candidate: v0.5.
    # v0.5.5 is the immutable C1-C4 fixed-assessment revision.  Earlier
    # versions remain valid database identities and are never rewritten.
    v051_internal_candidate_version: str = "v0.5.5"
    f1_v04_study_dir: Path = Path("/app/studies/networks_error_detection_parity_f1/v0.4")
    # Directory holding the C1/C2 6+2 candidate banks. Unset (default) keeps the existing 3+1 fixed
    # banks for every section. Setting it activates count-driven C1/C2 delivery only; banks are read,
    # never copied or approved by the runtime.
    count_driven_bank_dir: Path | None = None
    # When true (REQUIRE_COUNT_DRIVEN_ASSESSMENT), the app refuses to start unless valid C1/C2 banks are available in
    # count_driven_bank_dir, and C1/C2 never fall back to the old 3+1 banks. Default false changes nothing.
    require_count_driven_assessment: bool = False
    # Optional "<sha256>  <file name>" manifest (COUNT_DRIVEN_MANIFEST). When set, startup also requires each deployed
    # C1/C2 bank to match its listed hash exactly, so every machine runs byte-identical banks.
    count_driven_manifest: Path | None = None
    # Comma-separated extra sections that become count-driven ONLY when listed here (COUNT_DRIVEN_OPTIN_SECTIONS), e.g.
    # "C3" for the contract-driven C3 REVIEW candidate (4 MCQ + 1 subjective). Default empty: C1/C2-only behaviour is unchanged.
    count_driven_optin_sections: str = ""
    active_capture_max_age_seconds: int = Field(default=15, gt=0)  # recorder heartbeat age
    participant_study_title: str = "Learning study"
    participant_intro_text: str = "You will complete four guided learning sections. Each section contains a teaching conversation, a brief mental-effort rating, and an independent assessment."
    participant_privacy_text: str = "Privacy, consent, withdrawal, and data-use information will be provided here before participant deployment."
    participant_support_text: str = "Researcher contact and support instructions will be provided here."

    @field_validator("count_driven_bank_dir", "count_driven_manifest", mode="before")
    @classmethod
    def _blank_path_is_unset(cls, value):
        # An empty COUNT_DRIVEN_BANK_DIR= / COUNT_DRIVEN_MANIFEST= must mean "not configured", never Path("."), which is truthy.
        return None if isinstance(value, str) and not value.strip() else value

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
