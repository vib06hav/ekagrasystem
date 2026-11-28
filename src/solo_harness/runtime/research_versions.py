"""Phase 4.3: auditable, session-level selection of the C2 teaching contract and the C2 assessment bank.

Two INDEPENDENT factors, each with an explicit, hash-pinned registry (no dynamic paths, no user-supplied files):

  teaching contract : ``V3`` (default, active)  |  ``V4`` (experimental candidate)          -> ``TEACHING_VERSIONS``
  assessment bank   : ``C2_BANK_V1`` (default, original)  |  ``C2_BANK_V2`` (experimental) -> ``ASSESSMENT_BANKS``

Rules that this module enforces and that the tests prove:
  * nothing here changes ``ACTIVE_CONTRACT_ID`` or the default bank; an absent selection means V3 + original bank;
  * any non-default choice needs authorization (``enable_research_version_selection`` plus the caller's own channel check);
  * an explicitly requested version that is unknown, unreadable, mismatching its pinned hash or schema FAILS; it never falls back;
  * an accepted selection is pinned once, in ``Session.runtime_config_snapshot["research_selection"]``, and is re-verified whenever it is used;
  * every experimental selection (accepted or rejected) is appended to a hash-chained audit file; if that write fails the selection is refused.
"""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from solo_harness.runtime import controlled_executor as executor
from solo_harness.runtime import fixed_assessment as fa

PIN_KEY = "research_selection"
PIN_SCHEMA = "ekagra.research_selection.v1"
AUDIT_FILE = "research_selection_audit.jsonl"
AUDIT_SCHEMA = "ekagra.research_selection_audit.v1"
STUDIES_DIR = Path(__file__).resolve().parents[1] / "studies"             # the only place a teaching contract is read from (tests may redirect)
ORIGINAL_BANK_FILE_KEY = "11_FIXED_ASSESSMENTS/C2.json"

TEACHING_VERSIONS = {
    "V3": {"contract_id": "EKAGRAAI_CONTROLLED_C2_V3", "label": "V3", "experimental": False,
           "file_sha256": "e16748d69f0f441e5a376a51b10b49086bf20d58761b283314d093644ef3c384",
           "contract_sha256": "e81e7e6a7300e5c9f789ab2b23d875025c0f68544b0de4deeb1ef165a4648092",
           "status": "DESIGN_REVIEWED_C2_1_TO_C2_4_V2_2__RUNTIME_NOT_IMPLEMENTED"},
    "V4": {"contract_id": "EKAGRAAI_CONTROLLED_C2_V4", "label": "V4", "experimental": True,
           "file_sha256": "dfb9dc347cc99489fba81a2ef4fc10714c180d54f3f5126761cdd850697b8153",
           "contract_sha256": "75765cdffb847479b2ed619092dfc802e77d2a324773b7acaa43afdc5d5a2a53",
           "status": "CANDIDATE_NOT_ACTIVE_PENDING_OWNER_APPROVAL"},
}
ASSESSMENT_BANKS = {
    fa.C2_BANK_V1: {"label": "Original bank", "experimental": False, "schema_version": fa.C2_SCHEMA_V1,
                    "bank_sha256": "43c737592c17ba97a3d3263e0449345d8e66fbe2677b938e3adc4aeed792f7c4"},
    fa.C2_BANK_V2: {"label": "C2_BANK_V2", "experimental": True, "schema_version": fa.C2_SCHEMA_V2,
                    "bank_sha256": fa.CANDIDATE_BANKS[fa.C2_BANK_V2]["sha256"]},
}
DEFAULT_TEACHING = "V3"
DEFAULT_BANK = fa.C2_BANK_V1
CONFIGURATIONS = {("V3", fa.C2_BANK_V1): "A", ("V3", fa.C2_BANK_V2): "B", ("V4", fa.C2_BANK_V1): "C", ("V4", fa.C2_BANK_V2): "D"}
REQUIRED_CONTRACT_KEYS = {"contract_id", "status", "fixed_cases", "subsections", "prompt_policy", "control_boundary"}


class SelectionError(ValueError):
    """A refused or invalid selection.  ``code`` is a stable machine-readable reason; the message never contains a secret."""

    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code, self.reason = code, message


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ----------------------------------------------------------------------------------------------------------------------- verification
def verify_teaching(version: str) -> dict:
    """Validate a teaching version against its pinned identity.  Returns the identity; raises ``SelectionError`` on any mismatch."""
    spec = TEACHING_VERSIONS.get(version) if isinstance(version, str) else None
    if spec is None:
        raise SelectionError("UNKNOWN_TEACHING_VERSION", f"unknown teaching version {version!r}")
    name = executor.CONTRACT_FILES["C2"].get(spec["contract_id"])
    path = STUDIES_DIR / name if name else None
    if path is None or not path.is_file():
        raise SelectionError("TEACHING_ARTIFACT_MISSING", f"contract artifact for {version} is not available")
    raw = path.read_bytes()
    if _sha(raw) != spec["file_sha256"]:
        raise SelectionError("TEACHING_HASH_MISMATCH", f"{version} contract file does not match its pinned SHA-256")
    try:
        data = json.loads(raw.decode("utf-8"))
    except ValueError as exc:
        raise SelectionError("TEACHING_SCHEMA_INVALID", f"{version} contract is not valid JSON") from exc
    if (not isinstance(data, dict) or not REQUIRED_CONTRACT_KEYS <= set(data) or data.get("contract_id") != spec["contract_id"]
            or data.get("status") != spec["status"]):
        raise SelectionError("TEACHING_SCHEMA_INVALID", f"{version} contract identity/schema is not the expected one")
    canonical = executor.contract_sha256(data)
    if canonical != spec["contract_sha256"]:
        raise SelectionError("TEACHING_HASH_MISMATCH", f"{version} canonical contract hash does not match its pin")
    try:
        executor.contract("C2", spec["contract_id"])                     # the runtime's own structural validation (60 moves, ids, refs)
    except ValueError as exc:
        raise SelectionError("TEACHING_SCHEMA_INVALID", f"{version} failed the runtime contract validation") from exc
    return {"version": version, "contract_id": spec["contract_id"], "contract_sha256": canonical, "file_sha256": spec["file_sha256"],
            "status": spec["status"]}


def verify_bank(version: str, compiled: Any = None) -> dict:
    """Validate an assessment bank.  ``compiled`` (the compiled study) is needed to check the ORIGINAL bank's source hash and content."""
    spec = ASSESSMENT_BANKS.get(version) if isinstance(version, str) else None
    if spec is None:
        raise SelectionError("UNKNOWN_ASSESSMENT_BANK", f"unknown assessment bank {version!r}")
    try:
        if version == fa.C2_BANK_V2:
            bank, digest = fa.load_candidate_bank(version)
            if digest != spec["bank_sha256"]:
                raise SelectionError("BANK_HASH_MISMATCH", f"{version} does not match its pinned SHA-256")
            fa.validate_c2_bank_v2(bank)
        else:
            if compiled is None:
                raise SelectionError("BANK_ARTIFACT_MISSING", "the compiled study is required to verify the original bank")
            v051 = compiled.authored["v051"]
            digest = v051["source_hashes"][ORIGINAL_BANK_FILE_KEY]
            if digest != spec["bank_sha256"]:
                raise SelectionError("BANK_HASH_MISMATCH", f"{version} source hash does not match its pin")
            bank = v051["fixed_assessment_banks"]["C2"]
            fa.validate_fixed_bank(bank, "C2")
    except SelectionError:
        raise
    except (OSError, KeyError) as exc:
        raise SelectionError("BANK_ARTIFACT_MISSING", f"{version} artifact is not available") from exc
    except fa.FixedAssessmentError as exc:
        code = "BANK_HASH_MISMATCH" if "pinned" in str(exc) else "BANK_SCHEMA_INVALID"
        raise SelectionError(code, f"{version}: {exc}") from exc
    if bank.get("schema_version") != spec["schema_version"]:
        raise SelectionError("BANK_SCHEMA_INVALID", f"{version} schema version is not the expected one")
    return {"bank_version": version, "schema_version": spec["schema_version"], "bank_sha256": digest}


# -------------------------------------------------------------------------------------------------------------------------- resolution
def is_default(teaching: str, bank: str) -> bool:
    return (teaching, bank) == (DEFAULT_TEACHING, DEFAULT_BANK)


def resolve_selection(teaching: str | None = None, bank: str | None = None, *, authorized: bool = False, compiled: Any = None) -> dict:
    """Resolve and validate one configuration.  ``None`` for a factor means its default.  A non-default factor needs ``authorized``.
    Raises ``SelectionError``; never substitutes a different version."""
    teaching = teaching if teaching is not None else DEFAULT_TEACHING
    bank = bank if bank is not None else DEFAULT_BANK
    if teaching not in TEACHING_VERSIONS:
        raise SelectionError("UNKNOWN_TEACHING_VERSION", f"unknown teaching version {teaching!r}")
    if bank not in ASSESSMENT_BANKS:
        raise SelectionError("UNKNOWN_ASSESSMENT_BANK", f"unknown assessment bank {bank!r}")
    experimental = TEACHING_VERSIONS[teaching]["experimental"] or ASSESSMENT_BANKS[bank]["experimental"]
    if experimental and not authorized:
        raise SelectionError("UNAUTHORIZED", "experimental versions need an authorized operator and the explicit selector setting")
    identity_t, identity_b = verify_teaching(teaching), verify_bank(bank, compiled)
    return {"configuration_id": CONFIGURATIONS[(teaching, bank)], "configuration_label": f"Teaching: {teaching} | Assessment: {bank}",
            "experimental": experimental, "teaching": identity_t, "assessment": identity_b}


def selection_authorized(settings: Any) -> bool:
    return bool(getattr(settings, "enable_research_version_selection", False))


# -------------------------------------------------------------------------------------------------------------------------------- pin
def build_pin(selection: dict, *, operator: dict, environment: str) -> dict:
    now = _now()
    pin = {"schema": PIN_SCHEMA, "configuration_id": selection["configuration_id"], "configuration_label": selection["configuration_label"],
           "experimental": selection["experimental"],
           "teaching": {**selection["teaching"], "selected_at": now},
           "assessment": {**selection["assessment"], "selected_at": now},
           "operator": operator, "environment": environment, "pinned_at": now}
    pin["pin_sha256"] = _pin_digest(pin)
    return pin


def _pin_digest(pin: dict) -> str:
    return _sha(json.dumps({k: v for k, v in pin.items() if k != "pin_sha256"}, sort_keys=True, separators=(",", ":")).encode())


def pin_session(session: Any, selection: dict, *, operator: dict, environment: str) -> dict:
    """Write the pin into the session's runtime snapshot (a session is pinned once; re-pinning a pinned session is refused)."""
    config = dict(session.runtime_config_snapshot or {})
    if PIN_KEY in config:
        raise SelectionError("SESSION_ALREADY_PINNED", "a session's research configuration can never be changed")
    pin = build_pin(selection, operator=operator, environment=environment)
    session.runtime_config_snapshot = {**config, PIN_KEY: pin}
    return pin


def session_pin(session: Any) -> dict | None:
    """The validated pin of a session, ``None`` for a session without one (historical or ordinary).  A pin that is present but incomplete,
    tampered with, or no longer matching the registry raises ``SelectionError``: the session is never run on a different version."""
    config = getattr(session, "runtime_config_snapshot", None)
    pin = config.get(PIN_KEY) if isinstance(config, dict) else None
    if pin is None:
        return None
    try:
        t, a = pin["teaching"], pin["assessment"]
        needed = (pin["schema"], pin["configuration_id"], pin["pin_sha256"], t["version"], t["contract_id"], t["contract_sha256"], t["selected_at"],
                  a["bank_version"], a["schema_version"], a["bank_sha256"], a["selected_at"], pin["operator"], pin["environment"], pin["pinned_at"])
    except (KeyError, TypeError) as exc:
        raise SelectionError("PIN_INCOMPLETE", "the session's research configuration record is incomplete") from exc
    if any(v in (None, "") for v in needed) or pin["schema"] != PIN_SCHEMA:
        raise SelectionError("PIN_INCOMPLETE", "the session's research configuration record is incomplete")
    if pin["pin_sha256"] != _pin_digest(pin):
        raise SelectionError("PIN_TAMPERED", "the session's research configuration record does not match its digest")
    spec_t, spec_b = TEACHING_VERSIONS.get(t["version"]), ASSESSMENT_BANKS.get(a["bank_version"])
    if (spec_t is None or spec_b is None or t["contract_id"] != spec_t["contract_id"] or t["contract_sha256"] != spec_t["contract_sha256"]
            or a["bank_sha256"] != spec_b["bank_sha256"] or pin["configuration_id"] != CONFIGURATIONS[(t["version"], a["bank_version"])]):
        raise SelectionError("PIN_MISMATCH", "the session's pinned versions are not registered versions")
    return pin


def pinned_contract_id(session: Any) -> str | None:
    pin = session_pin(session)
    if pin is None:
        return None
    verify_teaching(pin["teaching"]["version"])                    # the artifact on disk must still be the pinned one
    return pin["teaching"]["contract_id"]


def pinned_bank_version(session: Any) -> str | None:
    pin = session_pin(session)
    return pin["assessment"]["bank_version"] if pin else None


def blueprint_with_pinned_bank(session: Any, blueprint: dict) -> dict:
    """The blueprint to freeze: for a pinned session's C2 assessment, name its pinned bank explicitly; anything else is returned unchanged."""
    bank = pinned_bank_version(session)
    if bank is None or not isinstance(blueprint, dict) or blueprint.get("transition_id") != "C2":
        return blueprint
    existing = blueprint.get("assessment_bank_version")
    if existing not in (None, bank):
        raise SelectionError("SESSION_PIN_MISMATCH", "the blueprint names a bank other than the session's pinned bank")
    return {**blueprint, "assessment_bank_version": bank}


def check_frozen_matches_pin(session: Any, package: dict) -> None:
    """A frozen C2 package of a pinned session must carry exactly the pinned bank identity (guards the ORIGINAL bank's source hash too)."""
    pin = session_pin(session)
    if pin is None:
        return
    meta, a = package["metadata"], pin["assessment"]
    if (meta.get("assessment_bank_version"), meta.get("assessment_bank_sha256"), meta.get("assessment_schema_version")) != (
            a["bank_version"], a["bank_sha256"], a["schema_version"]):
        raise SelectionError("SESSION_PIN_MISMATCH", "the frozen assessment does not carry the session's pinned bank identity")


# ------------------------------------------------------------------------------------------------------------------------------ audit
def operator_identity(channel: str, *, credential: str | None = None, authentication: str) -> dict:
    """Who acted.  There are no per-person accounts in this application, so the record names the CHANNEL and a short fingerprint of the
    credential used (never the credential).  ``authentication`` states honestly how the channel was authorized."""
    return {"channel": channel, "authentication": authentication,
            "credential_fingerprint": _sha(credential.encode())[:12] if credential else None}


class AuditWriteError(OSError):
    pass


def audit_path(research_dir: Any) -> Path:
    return Path(research_dir) / AUDIT_FILE


def append_audit(research_dir: Any, record: dict) -> dict:
    """Append one tamper-evident record: each line carries the SHA-256 of the previous line, so a silent edit or deletion breaks the chain."""
    path = audit_path(research_dir)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a+b") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            try:
                handle.seek(0)
                lines = [line for line in handle.read().splitlines() if line.strip()]
                previous = json.loads(lines[-1])["record_sha256"] if lines else "0" * 64
                body = {"schema": AUDIT_SCHEMA, "audit_seq": len(lines) + 1, "recorded_at": _now(), **record, "prev_sha256": previous}
                body["record_sha256"] = _sha(json.dumps(body, sort_keys=True, separators=(",", ":")).encode())
                handle.write((json.dumps(body, sort_keys=True) + "\n").encode())
                handle.flush()
                os.fsync(handle.fileno())
            finally:
                fcntl.flock(handle, fcntl.LOCK_UN)
    except (OSError, ValueError, KeyError) as exc:
        raise AuditWriteError("the research-selection audit log could not be written") from exc
    return body


def verify_audit_chain(research_dir: Any) -> tuple[bool, int, str]:
    path = audit_path(research_dir)
    if not path.exists():
        return True, 0, "no audit file"
    previous, count = "0" * 64, 0
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        record = json.loads(line)
        digest = record.pop("record_sha256")
        if record.get("prev_sha256") != previous or _sha(json.dumps(record, sort_keys=True, separators=(",", ":")).encode()) != digest:
            return False, count, f"chain broken at record {number}"
        previous, count = digest, count + 1
    return True, count, "ok"


def audit_record(*, outcome: str, requested: dict, operator: dict, environment: str, selection: dict | None = None,
                 session_id: Any = None, code: str | None = None, reason: str | None = None) -> dict:
    return {"event": "RESEARCH_VERSION_SELECTION", "outcome": outcome, "failure_code": code, "failure_reason": reason,
            "requested": requested, "operator": operator, "environment": environment,
            "session_id": str(session_id) if session_id else None,
            "configuration_id": selection["configuration_id"] if selection else None,
            "teaching": ({k: selection["teaching"][k] for k in ("version", "contract_id", "contract_sha256")} if selection else None),
            "assessment": ({k: selection["assessment"][k] for k in ("bank_version", "schema_version", "bank_sha256")} if selection else None)}


def select_for_new_session(*, teaching: str | None, bank: str | None, settings: Any, operator: dict, compiled: Any,
                           research_dir: Any = None) -> dict:
    """The one entry point used by the operator channels.  Resolves, authorizes and (for experimental choices) audits BEFORE any session exists.
    Default selections need no authorization and write no audit line.  Experimental ones: a refused/invalid request is audited best-effort and
    raises; an accepted one is audited FIRST (fail closed: if the audit cannot be written the selection is refused)."""
    requested = {"teaching": teaching or DEFAULT_TEACHING, "assessment_bank": bank or DEFAULT_BANK}
    environment = getattr(settings, "app_environment", "production")
    research_dir = research_dir if research_dir is not None else getattr(settings, "research_data_dir", None)
    wants_experimental = ((teaching not in (None, DEFAULT_TEACHING)) or (bank not in (None, DEFAULT_BANK)))
    try:
        selection = resolve_selection(teaching, bank, authorized=selection_authorized(settings), compiled=compiled)
    except SelectionError as exc:
        if wants_experimental:
            try:
                append_audit(research_dir, audit_record(outcome="REJECTED", requested=requested, operator=operator, environment=environment,
                                                         code=exc.code, reason=exc.reason))
            except AuditWriteError:
                pass                                              # the request is refused either way
        raise
    if selection["experimental"]:
        try:
            append_audit(research_dir, audit_record(outcome="ACCEPTED", requested=requested, operator=operator, environment=environment,
                                                     selection=selection))
        except AuditWriteError as exc:
            raise SelectionError("AUDIT_WRITE_FAILED", "the selection was refused because the audit log could not be written") from exc
    return selection


def finalize_audit(research_dir: Any, *, selection: dict, operator: dict, environment: str, session_id: Any) -> None:
    """After the session exists: record its id (experimental selections only).  Failure here is raised to the caller, which rolls back."""
    if not selection["experimental"]:
        return
    try:
        append_audit(research_dir, audit_record(outcome="SESSION_PINNED", requested={"teaching": selection["teaching"]["version"],
                      "assessment_bank": selection["assessment"]["bank_version"]}, operator=operator, environment=environment,
                      selection=selection, session_id=session_id))
    except AuditWriteError as exc:
        raise SelectionError("AUDIT_WRITE_FAILED", "the session was not created because the audit log could not be written") from exc


def pin_and_record(db: Any, runtime: Any, session: Any, attempt_id: Any, selection: dict, *, operator: dict, environment: str, research_dir: Any) -> dict:
    """Pin a freshly created, not yet committed session and record the pin in the protocol-event ledger and (experimental) the audit file.
    The caller commits afterwards; any failure here must make the caller roll back, so no session exists without its audit trail."""
    pin = pin_session(session, selection, operator=operator, environment=environment)
    runtime._event(db, session, "RESEARCH_VERSIONS_PINNED", {
        "configuration_id": pin["configuration_id"], "experimental": pin["experimental"], "teaching_version": pin["teaching"]["version"],
        "contract_id": pin["teaching"]["contract_id"], "contract_sha256": pin["teaching"]["contract_sha256"],
        "bank_version": pin["assessment"]["bank_version"], "bank_schema_version": pin["assessment"]["schema_version"],
        "bank_sha256": pin["assessment"]["bank_sha256"], "environment": environment, "pin_sha256": pin["pin_sha256"]}, attempt_id)
    # The engine pre-creates the section's subsection rows bound to the GLOBALLY active contract.  Rebind every pristine C2 row now, so the stored
    # state agrees with the pin from the first moment (rows created later are rebound at first use by ``pin_to_session_version``).
    from sqlalchemy import select
    from solo_harness.db.models import SubsectionProgress
    db.flush()
    for row in db.scalars(select(SubsectionProgress).where(SubsectionProgress.session_id == session.id,
                                                           SubsectionProgress.subsection_id.like("C2.%"))).all():
        executor.pin_to_session_version(db, row)
    finalize_audit(research_dir, selection=selection, operator=operator, environment=environment, session_id=session.id)
    return pin
