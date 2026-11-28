"""Phase 4.3: the research-version selector - registry, resolution, authorization, pin, audit chain and failure scenarios (unit level)."""
import copy
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from solo_harness.runtime import controlled_executor as executor
from solo_harness.runtime import fixed_assessment as fa
from solo_harness.runtime import research_versions as rv
from solo_harness.studies.scientific_v051 import load_scientific_v051
from solo_harness.studies.v051_native_compiler import compile_v051

ROOT = Path(__file__).resolve().parents[1]
STUDIES = ROOT / "src/solo_harness/studies"
OP = rv.operator_identity("test", credential="secret-credential", authentication="test")


@pytest.fixture(scope="module")
def compiled():
    return compile_v051(load_scientific_v051(ROOT / "studies/networks_error_detection_parity_f1/v0.5"))


def settings(tmp_path, enabled=True, env="development"):
    return SimpleNamespace(enable_research_version_selection=enabled, app_environment=env, research_data_dir=tmp_path)


def fake_session(snapshot=None):
    return SimpleNamespace(runtime_config_snapshot=snapshot if snapshot is not None else {}, id="00000000-0000-0000-0000-000000000001")


# ------------------------------------------------------------------------------------------------------------- defaults and identity
def test_defaults_are_v3_and_the_original_bank_and_global_activation_is_untouched(compiled):
    assert (rv.DEFAULT_TEACHING, rv.DEFAULT_BANK) == ("V3", "C2_BANK_V1")
    assert executor.ACTIVE_CONTRACT_ID == {"C2": "EKAGRAAI_CONTROLLED_C2_V3"}
    selection = rv.resolve_selection(compiled=compiled)                           # nothing requested, nothing authorized
    assert selection["configuration_id"] == "A" and not selection["experimental"]
    assert selection["teaching"]["contract_id"] == "EKAGRAAI_CONTROLLED_C2_V3"


def test_registry_hashes_match_the_files_and_the_runtime(compiled):
    for key, spec in rv.TEACHING_VERSIONS.items():
        identity = rv.verify_teaching(key)
        assert identity["contract_sha256"] == executor.contract_sha256(executor.contract("C2", spec["contract_id"]))
        assert len(identity["contract_sha256"]) == len(identity["file_sha256"]) == 64
    assert rv.verify_bank(fa.C2_BANK_V1, compiled)["bank_sha256"] == "43c737592c17ba97a3d3263e0449345d8e66fbe2677b938e3adc4aeed792f7c4"
    assert rv.verify_bank(fa.C2_BANK_V2)["bank_sha256"] == fa.CANDIDATE_BANKS[fa.C2_BANK_V2]["sha256"]


def test_the_two_factors_are_independent_and_all_four_configurations_resolve(compiled):
    seen = {}
    for t in ("V3", "V4"):
        for b in (fa.C2_BANK_V1, fa.C2_BANK_V2):
            s = rv.resolve_selection(t, b, authorized=True, compiled=compiled)
            seen[(t, b)] = s["configuration_id"]
            assert s["teaching"]["version"] == t and s["assessment"]["bank_version"] == b
    assert seen == {("V3", "C2_BANK_V1"): "A", ("V3", "C2_BANK_V2"): "B", ("V4", "C2_BANK_V1"): "C", ("V4", "C2_BANK_V2"): "D"}
    assert rv.resolve_selection("V4", None, authorized=True, compiled=compiled)["assessment"]["bank_version"] == "C2_BANK_V1"     # V4 does not pull in V2
    assert rv.resolve_selection(None, "C2_BANK_V2", authorized=True, compiled=compiled)["teaching"]["version"] == "V3"            # V2 does not pull in V4


# ----------------------------------------------------------------------------------------------------------------- authorization
@pytest.mark.parametrize("teaching,bank", [("V4", None), (None, "C2_BANK_V2"), ("V4", "C2_BANK_V2"), ("V3", "C2_BANK_V2"), ("V4", "C2_BANK_V1")])
def test_every_experimental_choice_is_refused_without_authorization(compiled, teaching, bank):
    with pytest.raises(rv.SelectionError) as info:
        rv.resolve_selection(teaching, bank, authorized=False, compiled=compiled)
    assert info.value.code == "UNAUTHORIZED"


def test_defaults_never_need_authorization(compiled, tmp_path):
    assert not rv.selection_authorized(settings(tmp_path, enabled=False))
    s = rv.select_for_new_session(teaching=None, bank=None, settings=settings(tmp_path, enabled=False), operator=OP, compiled=compiled)
    assert s["configuration_id"] == "A" and not (tmp_path / rv.AUDIT_FILE).exists()                  # a default writes no audit line
    s = rv.select_for_new_session(teaching="V3", bank="C2_BANK_V1", settings=settings(tmp_path, enabled=False), operator=OP, compiled=compiled)
    assert s["configuration_id"] == "A"


def test_the_selector_setting_defaults_off():
    from solo_harness.config import Settings
    assert Settings.model_fields["enable_research_version_selection"].default is False


@pytest.mark.parametrize("teaching,bank,code", [("V9", None, "UNKNOWN_TEACHING_VERSION"), ("v4", None, "UNKNOWN_TEACHING_VERSION"),
                                                ("EKAGRAAI_CONTROLLED_C2_V4", None, "UNKNOWN_TEACHING_VERSION"), ("V2", None, "UNKNOWN_TEACHING_VERSION"),
                                                (None, "C2_BANK_V9", "UNKNOWN_ASSESSMENT_BANK"), (None, "c2_bank_v2", "UNKNOWN_ASSESSMENT_BANK"),
                                                (None, "", "UNKNOWN_ASSESSMENT_BANK")])
def test_unknown_versions_fail_even_for_an_authorized_operator_and_never_fall_back(compiled, teaching, bank, code):
    if bank == "":
        bank = ""                                                                                      # an empty string is not "absent"
    with pytest.raises(rv.SelectionError) as info:
        rv.resolve_selection(teaching, bank, authorized=True, compiled=compiled)
    assert info.value.code == code


# --------------------------------------------------------------------------------------------- artifact / hash / schema failures
def tampered_studies(tmp_path, mutate):
    target = tmp_path / "studies"
    target.mkdir()
    for name in executor.CONTRACT_FILES["C2"].values():
        shutil.copy(STUDIES / name, target / name)
    mutate(target)
    return target


def test_missing_contract_artifact_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(rv, "STUDIES_DIR", tampered_studies(tmp_path, lambda d: (d / "controlled_c2_contracts_v4.json").unlink()))
    with pytest.raises(rv.SelectionError) as info:
        rv.verify_teaching("V4")
    assert info.value.code == "TEACHING_ARTIFACT_MISSING"
    assert rv.verify_teaching("V3")["version"] == "V3"                                                  # the default is unaffected


def test_a_changed_contract_file_fails_on_its_file_hash(tmp_path, monkeypatch):
    def edit(d):
        p = d / "controlled_c2_contracts_v4.json"
        p.write_text(p.read_text(encoding="utf-8").replace("Think back to how", "Think again about how", 1), encoding="utf-8")
    monkeypatch.setattr(rv, "STUDIES_DIR", tampered_studies(tmp_path, edit))
    with pytest.raises(rv.SelectionError) as info:
        rv.verify_teaching("V4")
    assert info.value.code == "TEACHING_HASH_MISMATCH"


def test_a_canonical_hash_mismatch_fails_even_if_the_file_hash_is_repinned(tmp_path, monkeypatch):
    spec = dict(rv.TEACHING_VERSIONS["V4"], contract_sha256="0" * 64)
    monkeypatch.setitem(rv.TEACHING_VERSIONS, "V4", spec)
    with pytest.raises(rv.SelectionError) as info:
        rv.verify_teaching("V4")
    assert info.value.code == "TEACHING_HASH_MISMATCH"


def test_a_wrong_contract_identity_or_schema_fails(tmp_path, monkeypatch):
    def swap(d):                                                    # V3's bytes served as V4: the id/status will not match the V4 pin
        shutil.copy(d / "controlled_c2_contracts_v3.json", d / "controlled_c2_contracts_v4.json")
    monkeypatch.setattr(rv, "STUDIES_DIR", tampered_studies(tmp_path, swap))
    monkeypatch.setitem(rv.TEACHING_VERSIONS, "V4", dict(rv.TEACHING_VERSIONS["V4"], file_sha256=rv.TEACHING_VERSIONS["V3"]["file_sha256"]))
    with pytest.raises(rv.SelectionError) as info:
        rv.verify_teaching("V4")
    assert info.value.code == "TEACHING_SCHEMA_INVALID"
    spec = dict(rv.TEACHING_VERSIONS["V3"], status="SOMETHING_ELSE")
    monkeypatch.setitem(rv.TEACHING_VERSIONS, "V3", spec)
    with pytest.raises(rv.SelectionError) as info:
        rv.verify_teaching("V3")
    assert info.value.code == "TEACHING_SCHEMA_INVALID"


def test_bank_hash_mismatch_and_missing_artifact_fail(compiled, monkeypatch, tmp_path):
    monkeypatch.setitem(fa.CANDIDATE_BANKS, fa.C2_BANK_V2, dict(fa.CANDIDATE_BANKS[fa.C2_BANK_V2], sha256="0" * 64))
    with pytest.raises(rv.SelectionError) as info:
        rv.verify_bank(fa.C2_BANK_V2)
    assert info.value.code == "BANK_HASH_MISMATCH"
    monkeypatch.setitem(fa.CANDIDATE_BANKS, fa.C2_BANK_V2, dict(fa.CANDIDATE_BANKS[fa.C2_BANK_V2], file=tmp_path / "absent.json"))
    with pytest.raises(rv.SelectionError) as info:
        rv.verify_bank(fa.C2_BANK_V2)
    assert info.value.code == "BANK_ARTIFACT_MISSING"
    with pytest.raises(rv.SelectionError) as info:
        rv.verify_bank(fa.C2_BANK_V1, None)                                                              # the original bank needs the compiled study
    assert info.value.code == "BANK_ARTIFACT_MISSING"


def test_original_bank_source_hash_mismatch_and_invalid_schema_fail(compiled):
    broken = copy.deepcopy(compiled.authored)
    broken["v051"]["source_hashes"][rv.ORIGINAL_BANK_FILE_KEY] = "1" * 64
    with pytest.raises(rv.SelectionError) as info:
        rv.verify_bank(fa.C2_BANK_V1, SimpleNamespace(authored=broken))
    assert info.value.code == "BANK_HASH_MISMATCH"
    broken = copy.deepcopy(compiled.authored)
    broken["v051"]["fixed_assessment_banks"]["C2"]["schema_version"] = "ekagra.c2.fixed_assessment_bank.v9"
    with pytest.raises(rv.SelectionError) as info:
        rv.verify_bank(fa.C2_BANK_V1, SimpleNamespace(authored=broken))
    assert info.value.code == "BANK_SCHEMA_INVALID"


def test_invalid_candidate_schema_fails(monkeypatch, tmp_path):
    bank = json.loads((STUDIES / "c2_assessment_bank_v2_candidate.json").read_text(encoding="utf-8"))
    bank["schema_version"] = "ekagra.c2.fixed_assessment_bank.v3"
    path = tmp_path / "bank.json"
    path.write_text(json.dumps(bank), encoding="utf-8")
    raw = path.read_bytes()
    import hashlib
    spec = dict(fa.CANDIDATE_BANKS[fa.C2_BANK_V2], file=path, sha256=hashlib.sha256(raw).hexdigest())
    monkeypatch.setitem(fa.CANDIDATE_BANKS, fa.C2_BANK_V2, spec)
    monkeypatch.setitem(rv.ASSESSMENT_BANKS, fa.C2_BANK_V2, dict(rv.ASSESSMENT_BANKS[fa.C2_BANK_V2], bank_sha256=spec["sha256"]))
    with pytest.raises(rv.SelectionError) as info:
        rv.verify_bank(fa.C2_BANK_V2)
    assert info.value.code == "BANK_SCHEMA_INVALID"


def test_an_invalid_experimental_selection_never_becomes_the_default(compiled, tmp_path, monkeypatch):
    monkeypatch.setitem(rv.TEACHING_VERSIONS, "V4", dict(rv.TEACHING_VERSIONS["V4"], contract_sha256="0" * 64))
    with pytest.raises(rv.SelectionError):
        rv.select_for_new_session(teaching="V4", bank=None, settings=settings(tmp_path), operator=OP, compiled=compiled)
    rejected = json.loads((tmp_path / rv.AUDIT_FILE).read_text().splitlines()[-1])
    assert rejected["outcome"] == "REJECTED" and rejected["failure_code"] == "TEACHING_HASH_MISMATCH" and rejected["configuration_id"] is None
    assert rv.select_for_new_session(teaching=None, bank=None, settings=settings(tmp_path), operator=OP, compiled=compiled)["configuration_id"] == "A"


# ----------------------------------------------------------------------------------------------------------------------- the pin
def pinned(compiled, teaching="V4", bank="C2_BANK_V2"):
    selection = rv.resolve_selection(teaching, bank, authorized=True, compiled=compiled)
    session = fake_session()
    rv.pin_session(session, selection, operator=OP, environment="development")
    return session


def test_a_pin_records_everything_the_protocol_requires(compiled):
    pin = rv.session_pin(pinned(compiled))
    assert pin["configuration_id"] == "D" and pin["environment"] == "development" and pin["experimental"] is True
    t, a = pin["teaching"], pin["assessment"]
    assert (t["version"], t["contract_id"], len(t["contract_sha256"]), bool(t["selected_at"])) == ("V4", "EKAGRAAI_CONTROLLED_C2_V4", 64, True)
    assert (a["bank_version"], a["schema_version"], len(a["bank_sha256"]), bool(a["selected_at"])) == ("C2_BANK_V2", fa.C2_SCHEMA_V2, 64, True)
    assert pin["operator"]["channel"] == "test" and pin["operator"]["credential_fingerprint"] and "secret-credential" not in json.dumps(pin)


def test_a_session_is_pinned_once_and_cannot_be_re_pinned(compiled):
    session = pinned(compiled, "V3", "C2_BANK_V1")
    with pytest.raises(rv.SelectionError) as info:
        rv.pin_session(session, rv.resolve_selection("V4", "C2_BANK_V2", authorized=True, compiled=compiled), operator=OP, environment="x")
    assert info.value.code == "SESSION_ALREADY_PINNED"
    assert rv.session_pin(session)["configuration_id"] == "A"


def test_sessions_without_a_pin_are_readable_and_resolve_to_nothing_invented():
    for snapshot in ({}, {"unified_controlled_study": True}, None):
        session = fake_session(snapshot if snapshot is not None else {})
        assert rv.session_pin(session) is None and rv.pinned_contract_id(session) is None and rv.pinned_bank_version(session) is None
        blueprint = {"transition_id": "C2", "fixed_bank_set_id": "A"}
        assert rv.blueprint_with_pinned_bank(session, blueprint) is blueprint


@pytest.mark.parametrize("mutation", ["drop_teaching_hash", "drop_bank", "blank_operator", "wrong_schema", "tamper_value", "unregistered_version", "wrong_config_id"])
def test_a_damaged_or_tampered_pin_is_an_error_not_a_default(compiled, mutation):
    session = pinned(compiled)
    pin = copy.deepcopy(session.runtime_config_snapshot[rv.PIN_KEY])
    if mutation == "drop_teaching_hash":
        del pin["teaching"]["contract_sha256"]
    elif mutation == "drop_bank":
        del pin["assessment"]
    elif mutation == "blank_operator":
        pin["operator"] = None
    elif mutation == "wrong_schema":
        pin["schema"] = "other"
    elif mutation == "tamper_value":
        pin["teaching"]["version"] = "V3"                                         # digest no longer matches
    elif mutation == "unregistered_version":
        pin["teaching"]["version"] = "V7"
        pin["pin_sha256"] = rv._pin_digest(pin)
    elif mutation == "wrong_config_id":
        pin["configuration_id"] = "A"
        pin["pin_sha256"] = rv._pin_digest(pin)
    session.runtime_config_snapshot = {rv.PIN_KEY: pin}
    with pytest.raises(rv.SelectionError):
        rv.session_pin(session)
    with pytest.raises(rv.SelectionError):
        rv.pinned_contract_id(session)


def test_a_pinned_session_refuses_if_its_contract_artifact_changed(compiled, tmp_path, monkeypatch):
    session = pinned(compiled)
    monkeypatch.setattr(rv, "STUDIES_DIR", tampered_studies(tmp_path, lambda d: (d / "controlled_c2_contracts_v4.json").write_text("{}")))
    with pytest.raises(rv.SelectionError):
        rv.pinned_contract_id(session)


def test_a_blueprint_naming_another_bank_is_refused_for_a_pinned_session(compiled):
    session = pinned(compiled, "V3", "C2_BANK_V2")
    ok = rv.blueprint_with_pinned_bank(session, {"transition_id": "C2", "fixed_bank_set_id": "B"})
    assert ok["assessment_bank_version"] == "C2_BANK_V2"
    with pytest.raises(rv.SelectionError):
        rv.blueprint_with_pinned_bank(session, {"transition_id": "C2", "fixed_bank_set_id": "B", "assessment_bank_version": "C2_BANK_V1"})
    other = {"transition_id": "C3", "fixed_bank_set_id": "B"}
    assert rv.blueprint_with_pinned_bank(session, other) is other                                       # only C2 is affected


# -------------------------------------------------------------------------------------------------------------------------- audit
def test_experimental_selections_are_audited_with_every_required_field_and_no_secret(compiled, tmp_path):
    cfg = settings(tmp_path)
    s = rv.select_for_new_session(teaching="V4", bank="C2_BANK_V2", settings=cfg, operator=OP, compiled=compiled)
    rv.finalize_audit(tmp_path, selection=s, operator=OP, environment="development", session_id="sess-1")
    lines = [json.loads(x) for x in (tmp_path / rv.AUDIT_FILE).read_text().splitlines()]
    assert [r["outcome"] for r in lines] == ["ACCEPTED", "SESSION_PINNED"]
    last = lines[-1]
    for key in ("recorded_at", "operator", "environment", "session_id", "configuration_id", "teaching", "assessment", "outcome", "failure_code", "prev_sha256", "record_sha256"):
        assert key in last
    assert last["teaching"]["contract_sha256"] == s["teaching"]["contract_sha256"] and last["assessment"]["bank_sha256"] == s["assessment"]["bank_sha256"]
    assert last["session_id"] == "sess-1" and last["environment"] == "development" and last["operator"]["credential_fingerprint"]
    assert "secret-credential" not in (tmp_path / rv.AUDIT_FILE).read_text()
    assert rv.verify_audit_chain(tmp_path) == (True, 2, "ok")


def test_the_audit_chain_detects_silent_edits_and_deletions(compiled, tmp_path):
    for t in ("V4", "V4", "V4"):
        rv.select_for_new_session(teaching=t, bank=None, settings=settings(tmp_path), operator=OP, compiled=compiled)
    path = tmp_path / rv.AUDIT_FILE
    original = path.read_text()
    assert rv.verify_audit_chain(tmp_path)[0]
    path.write_text(original.replace('"V4"', '"V3"', 1))
    assert not rv.verify_audit_chain(tmp_path)[0]
    path.write_text("\n".join(original.splitlines()[1:]) + "\n")                                         # delete the first record
    assert not rv.verify_audit_chain(tmp_path)[0]
    path.write_text(original)
    assert rv.verify_audit_chain(tmp_path)[0]


def test_an_audit_write_failure_refuses_an_experimental_selection_but_not_a_default(compiled, tmp_path):
    blocked = tmp_path / "not-a-directory"
    blocked.write_text("x")                                                                               # a FILE where the directory must be
    with pytest.raises(rv.SelectionError) as info:
        rv.select_for_new_session(teaching="V4", bank=None, settings=settings(blocked), operator=OP, compiled=compiled)
    assert info.value.code == "AUDIT_WRITE_FAILED"
    assert rv.select_for_new_session(teaching=None, bank=None, settings=settings(blocked), operator=OP, compiled=compiled)["configuration_id"] == "A"


def test_unauthorized_attempts_are_audited_as_rejected(compiled, tmp_path):
    with pytest.raises(rv.SelectionError) as info:
        rv.select_for_new_session(teaching="V4", bank="C2_BANK_V2", settings=settings(tmp_path, enabled=False), operator=OP, compiled=compiled)
    assert info.value.code == "UNAUTHORIZED"
    record = json.loads((tmp_path / rv.AUDIT_FILE).read_text())
    assert record["outcome"] == "REJECTED" and record["failure_code"] == "UNAUTHORIZED" and record["requested"] == {"teaching": "V4", "assessment_bank": "C2_BANK_V2"}


def test_this_module_never_changes_the_global_activation():
    before = dict(executor.ACTIVE_CONTRACT_ID)
    rv.verify_teaching("V4")
    assert executor.ACTIVE_CONTRACT_ID == before == {"C2": "EKAGRAAI_CONTROLLED_C2_V3"}
