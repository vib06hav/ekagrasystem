"""C2 Phase 2: independent tests of the parity arithmetic that every C2 grid visual is built from."""
import itertools
import json
from pathlib import Path

import pytest

from solo_harness.runtime import parity_grid as pg

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = json.loads((ROOT / "src/solo_harness/studies/controlled_c2_contracts.json").read_text())["fixed_cases"]
VALID = pg.parse_grid(CONTRACT["C2.4"]["initial_grid"])           # the audited 3x4 grid 1010/0101/1111


def _all_data_grids(rows, cols):
    for bits in itertools.product((0, 1), repeat=rows * cols):
        yield [list(bits[r * cols:(r + 1) * cols]) for r in range(rows)]


def test_parity_bit_even_and_odd_match_the_ones_count_definition():
    for n in range(0, 7):
        for bits in itertools.product((0, 1), repeat=n):
            ones = sum(bits)
            assert pg.parity_bit(bits, "even") == ones % 2                 # makes the total even
            assert pg.parity_bit(bits, "odd") == 1 - ones % 2              # makes the total odd
            assert pg.group_valid(list(bits) + [pg.parity_bit(bits, "even")], "even")
            assert pg.group_valid(list(bits) + [pg.parity_bit(bits, "odd")], "odd")
            assert pg.xor_of(bits) == ones % 2                              # XOR == parity of the count


def test_group_validity_is_xor_zero_for_even_and_one_for_odd():
    assert pg.group_valid([1, 0, 1, 0], "even") and not pg.group_valid([1, 0, 1, 1], "even")
    assert pg.group_valid([1, 0, 1, 1], "odd") and not pg.group_valid([1, 0, 1, 0], "odd")
    with pytest.raises(ValueError):
        pg.parity_bit([1], "mark")


def test_contract_construction_is_reproduced_exactly():
    c = CONTRACT["C2.2"]
    data = pg.parse_grid(c["data_grid"])
    assert pg.row_parities(data) == [int(b) for b in c["row_parity_bits"]] == [0, 1]
    assert pg.column_parities(data) == [int(b) for b in c["column_parity_bits"]] == [1, 1, 1]
    assert pg.format_grid(pg.encode(data)) == c["complete_transmitted_grid"] == ["1010", "0101", "1111"]
    assert pg.corner_candidates(data) == (1, 1)                              # via row bits == via column bits
    assert pg.check(pg.encode(data))["valid"]


def test_even_corner_is_always_consistent_for_every_2x3_and_3x3_data_grid():
    for rows, cols in ((2, 3), (3, 3), (2, 2)):
        for data in _all_data_grids(rows, cols):
            from_rows, from_cols = pg.corner_candidates(data, "even")
            assert from_rows == from_cols
            assert pg.check(pg.encode(data, "even"))["valid"]


def test_odd_convention_corner_is_well_defined_only_when_rows_and_columns_have_the_same_parity():
    """Odd 2-D parity: corner-from-rows = 1^X^(m mod 2) and corner-from-columns = 1^X^(n mod 2) (X = XOR of all data), so they
    agree iff the number of data rows m and columns n have the same parity.  The audited 2x3 block (m=2, n=3) is therefore
    ALWAYS ambiguous under the odd convention, which is why C2 only uses even parity for its 2-D grids."""
    assert all(len(set(pg.corner_candidates(d, "odd"))) == 2 for d in _all_data_grids(2, 3))
    with pytest.raises(ValueError):
        pg.encode(pg.parse_grid(["101", "010"]), "odd")
    for rows, cols in ((2, 2), (3, 3)):
        for data in _all_data_grids(rows, cols):
            assert len(set(pg.corner_candidates(data, "odd"))) == 1
            assert pg.check(pg.encode(data, "odd"), "odd")["valid"]


def test_check_includes_the_checking_cells_in_their_groups():
    valid = pg.encode(pg.parse_grid(["101", "010"]))
    assert pg.check(valid) ["row_ones"] == [2, 2, 4] and pg.check(valid)["col_ones"] == [2, 2, 2, 2]
    received = pg.parse_grid(CONTRACT["C2.3"]["receiver_corruption"]["received_grid"])
    result = pg.check(received)
    assert (result["failed_rows"], result["failed_cols"]) == ([0], [1])      # R1 and C2
    assert result["row_ones"] == [3, 2, 4] and result["col_ones"] == [2, 3, 2, 2]


@pytest.mark.parametrize("cell", pg.all_cells(VALID))
def test_every_single_flip_is_located_and_corrected_including_checking_cells_and_the_corner(cell):
    received = pg.flip(VALID, [cell])
    assert not pg.check(received)["valid"]
    assert pg.locate_single(received) == cell                                # intersection of the one failed row and column
    assert pg.correct(received, pg.locate_single(received)) == VALID


def test_single_flip_syndromes_are_all_distinct():
    patterns = {pg.syndrome(pg.flip(VALID, [c])) for c in pg.all_cells(VALID)}
    assert len(patterns) == 12


def test_one_failed_row_and_column_does_not_prove_a_single_error():
    # three flips can leave exactly one failed row and one failed column: the intersection then names the WRONG cell
    witnesses = [t for t in itertools.combinations(pg.all_cells(VALID), 3)
                 if len(pg.syndrome(pg.flip(VALID, t))[0]) == 1 and len(pg.syndrome(pg.flip(VALID, t))[1]) == 1
                 and pg.locate_single(pg.flip(VALID, t)) not in t]
    assert witnesses, "expected at least one misleading three-flip pattern"
    assert len([t for t in itertools.combinations(pg.all_cells(VALID), 3)
                if len(pg.syndrome(pg.flip(VALID, t))[0]) == 1 and len(pg.syndrome(pg.flip(VALID, t))[1]) == 1]) == 72


def test_all_66_two_cell_error_pairs_are_detected_and_none_is_uniquely_correctable():
    analysis = pg.two_flip_analysis(VALID)
    assert analysis["pairs"] == 66
    assert analysis["detected"] == 66 and analysis["undetected"] == 0
    assert analysis["uniquely_correctable"] == 0                              # every failed-group pattern is shared by >= 2 pairs
    assert min(len(v) for v in analysis["patterns"].values()) >= 2
    assert len(analysis["patterns"]) == 27


def test_two_flip_relations_are_exhaustive_and_each_is_detected():
    counts = {"same_row": 0, "same_column": 0, "different_rows_and_columns": 0}
    for a, b in itertools.combinations(pg.all_cells(VALID), 2):
        counts[pg.relation(a, b)] += 1
        rows, cols = pg.syndrome(pg.flip(VALID, [a, b]))
        kind = pg.relation(a, b)
        if kind == "same_row":
            assert rows == () and len(cols) == 2                              # the shared row still passes
        elif kind == "same_column":
            assert cols == () and len(rows) == 2                              # the shared column still passes
        else:
            assert len(rows) == 2 and len(cols) == 2
    assert counts == {"same_row": 18, "same_column": 12, "different_rows_and_columns": 36} and sum(counts.values()) == 66
    with pytest.raises(ValueError):
        pg.relation((0, 0), (0, 0))


def test_data_cells_only_subset_is_also_fully_detected():
    data_cells = [(r, c) for r in range(2) for c in range(3)]
    analysis = pg.two_flip_analysis(VALID, cells=data_cells)
    assert analysis["pairs"] == 15 and analysis["detected"] == 15


def test_contract_two_bit_cases_match_the_arithmetic_and_ambiguity_counts():
    for case in CONTRACT["C2.4"]["two_bit_cases"]:
        cells = [(int(p[1]) - 1, int(p[3]) - 1) for p in case["flipped_positions"]]
        rows, cols = pg.syndrome(pg.flip(VALID, cells))
        assert [f"R{r + 1}" for r in rows] == case["failed_rows"]
        assert [f"C{c + 1}" for c in cols] == case["failed_columns"]
        assert pg.pairs_sharing_pattern(VALID, cells) >= 2                    # location is ambiguous in every case
    # concrete numbers used by the C2.4 summary visual
    same_row = [(0, 0), (0, 1)]; same_col = [(0, 0), (1, 0)]; different = [(0, 0), (1, 1)]
    assert [pg.pairs_sharing_pattern(VALID, p) for p in (same_row, same_col, different)] == [3, 4, 2]


def test_single_parity_misses_every_two_flip_pattern():
    flat = [bit for row in VALID for bit in row]
    assert pg.group_valid(flat)
    for a, b in itertools.combinations(range(len(flat)), 2):
        changed = flat[:]; changed[a] ^= 1; changed[b] ^= 1
        assert pg.group_valid(changed)                                         # even number of flips -> still satisfied


def test_c2_1_frames_follow_the_same_rules():
    frame = [int(b) for b in CONTRACT["C2.1"]["initial_valid_complete_transmitted_frame"]]
    assert frame == [1, 0, 1, 1, 0, 1] and pg.group_valid(frame)
    for case in CONTRACT["C2.1"]["cases"]:
        received = frame[:]
        for p in case["flipped_positions"]:
            received[p - 1] ^= 1
        assert "".join(map(str, received)) == case["received_frame"]
        assert pg.group_valid(received) == (case["result"] == "PASS")
        assert pg.count_ones(received) == case["ones_count"]
        assert pg.group_valid(received) == (len(case["flipped_positions"]) % 2 == 0)   # odd flips fail, even flips pass


def test_invalid_inputs_are_rejected():
    with pytest.raises(ValueError):
        pg.parse_grid(["101", "01"])
    with pytest.raises(ValueError):
        pg.two_flip_analysis([[1, 0], [0, 0]])                                # not a valid starting grid
