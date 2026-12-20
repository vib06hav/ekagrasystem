"""PUBLIC export versus the REAL authored C1/C2 candidate banks (read-only; nothing is copied or modified).

Private-only strings are derived from each bank at run time (everything under ``sets.*.private`` that does not also
occur anywhere else in the bank), so the test does not depend on exact contents or ordering. Skipped when the
authored bank directory is not available (set EKAGRA_CANDIDATE_BANK_DIR to point at it).
"""
import json
import uuid

import pytest

import test_count_driven_c1_c2 as base
from test_count_driven_c1_c2 import env, frozen, full_post, launch, post  # noqa: F401  (fixtures and helpers)
from test_count_driven_c1_c2 import JudgeLLM, _ok
from solo_harness.db.models import StudyVersion
from solo_harness.research_export import build_session_export

REAL_DIR = base.REAL_DIR
pytestmark = pytest.mark.skipif(not REAL_DIR.is_dir(), reason=f"authored candidate bank directory not available: {REAL_DIR}")
MIN_LENGTH = 18


@pytest.fixture
def bank_dir():
    return REAL_DIR                                        # read by the runtime, never written


def leaves(value, out):
    if isinstance(value, dict):
        for item in value.values():
            leaves(item, out)
    elif isinstance(value, list):
        for item in value:
            leaves(item, out)
    elif isinstance(value, str):
        out.add(value.strip())
    return out


def private_only(bank):
    """Strings that occur only inside sets.*.private, never in public content, blueprint, scoring or metadata."""
    private, other = set(), set()
    for set_data in bank["sets"].values():
        leaves(set_data.get("private", {}), private)
        leaves({k: v for k, v in set_data.items() if k != "private"}, other)
    leaves({k: v for k, v in bank.items() if k != "sets"}, other)
    return {x for x in private if len(x) >= MIN_LENGTH and not any(x in o or o in x for o in other)}


def run(env, section):
    bank = json.loads(next(REAL_DIR.glob(f"EKAGRAAI_{section}_ASSESSMENT_BANK_*")).read_text(encoding="utf-8"))
    session = launch(env, section=section)
    item = frozen(env, session)
    env.state.llm = JudgeLLM({"SUB1": [_ok(2)], "SUB2": [{"subjective_points": None, "reason": "held for review"}, _ok(1)]})
    post(env, full_post(env, item, wrong=("MCQ2",)))
    env.client.post("/session/actions/retry", data={"idempotency_key": str(uuid.uuid4())})
    url = f"sqlite+pysqlite:///{env.engine.url.database}"
    return (bank, session, json.dumps(build_session_export(url, session.id), ensure_ascii=False),
            json.dumps(build_session_export(url, session.id, include_private_assessment_data=True), ensure_ascii=False))


@pytest.mark.parametrize("section", ["C1", "C2"])
def test_real_bank_private_text_is_absent_from_the_public_export(env, section):
    bank, session, public, full = run(env, section)
    secrets_ = private_only(bank)
    assert secrets_, "the bank must contain private-only text for this test to mean anything"
    leaked = sorted(x for x in secrets_ if x in public)
    assert not leaked, f"{len(leaked)} private bank strings in the PUBLIC export, e.g. {leaked[0][:80]!r}"
    # positive control: the FULL_PRIVATE export does carry private bank text, so the scan is capable of finding it
    assert any(x in full for x in secrets_)


@pytest.mark.parametrize("section", ["C1", "C2"])
def test_study_version_authored_banks_are_absent_from_the_public_export(env, section):
    _, session, public, full = run(env, section)
    version = env.db.get(StudyVersion, session.study_version_id)
    study_secrets = set()
    for bank in version.compiled_snapshot["authored"]["v051"]["fixed_assessment_banks"].values():
        study_secrets |= private_only(bank)
    assert study_secrets
    leaked = sorted(x for x in study_secrets if x in public)
    assert not leaked, f"{len(leaked)} authored bank strings in the PUBLIC export, e.g. {leaked[0][:80]!r}"
    assert any(x in full for x in study_secrets)


@pytest.mark.parametrize("section", ["C1", "C2"])
def test_real_bank_key_names_are_absent_from_the_public_export(env, section):
    _, _, public, _ = run(env, section)
    for key in ("correct_option_id", "correct_answer", "score_anchor", "oracle", "option_feedback", "subjective_resolved"):
        assert f'"{key}"' not in public, key
