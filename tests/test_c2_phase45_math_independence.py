"""The runtime validator's arithmetic is an independent implementation; prove it agrees with the offline audit's arithmetic (exhaustively for 6-bit
frames, all single/double cell flips of the grids) and that it does not import the modules that generate the facts."""
import itertools
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/research"))
import c2_content_integrity as ci  # noqa: E402

from solo_harness.runtime import c2_math as m  # noqa: E402


def test_runtime_math_matches_audit_math_exhaustively():
    for bits in ("".join(p) for p in itertools.product("01", repeat=6)):
        assert m.ones(bits) == ci.ones(bits) and m.passes_even_parity(bits) == ci.even_ok(bits)
        for k in (1, 2, 3):
            for pos in itertools.combinations(range(1, 7), k):
                f = m.flip(bits, pos)
                assert f == ci.flip_frame(bits, pos) and m.changed_positions(bits, f) == ci.diff_positions(bits, f)


def test_grid_arithmetic_matches_audit_for_every_one_and_two_cell_flip():
    grid = ["1010", "0101", "1111"]
    cells = [(r, c) for r in (1, 2, 3) for c in (1, 2, 3, 4)]
    for k in (1, 2):
        for combo in itertools.combinations(cells, k):
            a, b = m.flip_cells(grid, combo), ci.grid_flip(grid, combo)
            assert a == b and m.failed_groups(a) == tuple(ci.grid_failed(b))
    assert m.pairs_producing(grid, [1, 2], [1, 2]) == ci.pairs_fitting(grid, [1, 2], [1, 2])


def test_runtime_math_shares_no_implementation_with_fact_generators():
    source = (ROOT / "src/solo_harness/runtime/c2_math.py").read_text()
    for forbidden in ("parity_grid", "controlled_c2_visuals", "c2_content_integrity", "controlled_unified_prompts", "controlled_executor"):
        assert f"import {forbidden}" not in source and f"from solo_harness.runtime.{forbidden}" not in source and f"from {forbidden}" not in source
