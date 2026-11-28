"""Phase 4.5 / Workstream H: the C2 visual is version-aware, carries its identity, and the obsolete facts-driven fallback is never rendered."""
import pytest

from solo_harness.runtime import controlled_executor as ce

IDS = list(ce.CONTRACT_FILES["C2"])


def moves(cid):
    spec = ce.contract("C2", cid)
    return [dict(m, contract_id=cid) for c in spec["subsections"].values() for ped in c["moves_by_pedagogy"].values() for m in ped]


@pytest.mark.parametrize("cid", IDS)
def test_every_c2_descriptor_has_a_grid_model_and_a_matching_visual_identity(cid):
    spec_hash = ce.contract_sha256(ce.contract("C2", cid))[:12]
    for mv in moves(cid):
        for stage in ("prompt", "complete"):
            d = ce.visual_descriptor(mv, {}, stage)
            assert d["c2_grid"] and d["visual_identity"]["contract_id"] == cid and d["visual_identity"]["contract_sha256_12"] == spec_hash
            assert d["visual_identity"]["schema"] == "c2_grid" and d["fixed_cases"] == {}


def test_v3_and_v4_visuals_differ_where_the_examples_differ_and_never_cross():
    # The screenshot defect: a V4 session showing V2/V3 facts.  The identity must make a cross-version render detectable.
    a = ce.visual_descriptor(next(m for m in moves(IDS[1]) if m["id"] == "C2.3-P1-M02"), {}, "complete")
    b = ce.visual_descriptor(next(m for m in moves(IDS[2]) if m["id"] == "C2.3-P1-M02"), {}, "complete")
    assert a["visual_identity"]["contract_id"] != b["visual_identity"]["contract_id"]
    assert a["visual_identity"]["contract_sha256_12"] != b["visual_identity"]["contract_sha256_12"]
