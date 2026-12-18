"""Verified move-scoped C3 facts shared by prompts and visual rendering."""
from solo_harness.runtime.controlled_executor import contract


def _selected_facts(move):
    subsection = move["id"].split("-")[0]
    section = subsection.split(".")[0]
    index = int(move["id"].split("-M")[-1])
    facts = contract(section)["fixed_cases"][subsection]
    # CHANGED: never send the entire section's casebook, next-move examples,
    # or exact_delivery. Map the fixed case bank to the current move stage.
    selections = {
        "C3.1": {1: ["initial_valid_grid", "checking_groups", "position_roles"],
                 2: ["case_A", "case_B", "initial_valid_grid"], 3: ["case_C", "initial_valid_grid"],
                 4: ["case_D", "case_E", "initial_valid_grid"], 5: ["general_relationship"]},
        "C3.2": {1: ["receiver_evidence", "checking_groups", "initial_valid_grid"],
                 2: ["case_B_same_row_two_bit", "case_C_different_rows_and_columns_two_bit"],
                 3: ["case_D_same_received_grid_one_flip_history", "case_E_same_received_grid_three_flip_history"],
                 4: ["case_F_four_corner_rectangle"], 5: ["interpretive_rules"]},
    }
    allowed = selections[subsection][index]
    # C3.1 P3 compares matched cases rather than reusing the worked/guided
    # move's single-case fact slice.  Keep this server-side so the grid and
    # Tutor receive the same active comparison, without exposing later cases.
    if subsection == "C3.1" and "-P3-" in move["id"]:
        allowed = {
            1: ["initial_valid_grid", "case_A", "checking_groups", "position_roles"],
            2: ["case_A", "case_B", "initial_valid_grid"],
            3: ["case_C", "case_D", "initial_valid_grid"],
            4: ["case_C", "case_E", "initial_valid_grid"],
            5: ["general_relationship"],
        }[index]
    if subsection == "C3.2" and "-P2-" in move["id"] and index == 5:
        allowed = ["case_D_same_received_grid_one_flip_history", "interpretive_rules"]
    if subsection == "C3.2" and "-P3-" in move["id"]:
        allowed = {
            1: ["receiver_evidence", "checking_groups", "initial_valid_grid"],
            2: ["case_B_same_row_two_bit", "case_C_different_rows_and_columns_two_bit"],
            3: ["case_D_same_received_grid_one_flip_history", "case_E_same_received_grid_three_flip_history"],
            4: ["case_D_same_received_grid_one_flip_history", "case_E_same_received_grid_three_flip_history", "case_F_four_corner_rectangle"],
            5: ["case_D_same_received_grid_one_flip_history", "case_F_four_corner_rectangle", "interpretive_rules"],
        }[index]
    selected = {key: facts[key] for key in allowed if key in facts}
    return selected


def _dialogue_for_move(dialogue, move_id):
    first = next((i for i, row in enumerate(dialogue) if row["role"] == "TUTOR"
                  and (row.get("instructional_trace") or {}).get("pilot_move_id") == move_id), None)
    return dialogue[first:] if first is not None else []
