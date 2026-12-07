"""Pure grading rules; the session engine persists the returned decision.

No legacy Phase-2 rubric or keyword-scoring dependency. A Judge review hold is
never converted to a zero or a failed SOLO transition.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from solo_harness.runtime.native_contracts import SubjectiveJudgment, validate_judge_quotes
from solo_harness.runtime.v051_judge import V05SubjectiveJudgment


@dataclass(frozen=True)
class F1Score:
    mcq_points: int
    subjective_points: int
    passed: bool
    mcq_evidence: dict[str, Any]
    judge_evidence: dict[str, Any]


def evaluate_f1_response(
    frozen_public: dict,
    frozen_private: dict,
    mcq_answers: dict[str, str],
    exact_subjective_answer: str | dict[str, str],
    judgment: SubjectiveJudgment | V05SubjectiveJudgment | dict[str, V05SubjectiveJudgment],
) -> F1Score:
    is_v3 = "subjectives" in frozen_public or isinstance(judgment, dict)
    if is_v3:
        subj_items = frozen_public.get("subjectives", [])
        expected_subj_ids = [item["id"] for item in subj_items]
        if not isinstance(judgment, dict) or set(judgment) != set(expected_subj_ids):
            raise ValueError("incomplete multi-item subjective judgment")
        for item_id in expected_subj_ids:
            item_judgment = judgment[item_id]
            if not isinstance(item_judgment, V05SubjectiveJudgment) or item_judgment.subjective_points is None:
                raise ValueError("REVIEW_REQUIRED: no learner score or failure may be recorded")
        if not isinstance(exact_subjective_answer, dict) or set(exact_subjective_answer) != set(expected_subj_ids) or any(
            not str(exact_subjective_answer[sid]).strip() for sid in expected_subj_ids
        ):
            raise ValueError("incomplete learner assessment")
    else:
        if isinstance(judgment, V05SubjectiveJudgment):
            if judgment.subjective_points is None:
                raise ValueError("REVIEW_REQUIRED: no learner score or failure may be recorded")
        else:
            if judgment.gradable_status != "GRADABLE":
                raise ValueError("REVIEW_REQUIRED: no learner score or failure may be recorded")
            validate_judge_quotes(judgment, exact_subjective_answer)
    public_items = frozen_public.get("mcqs", [])
    private_items = frozen_private.get("mcqs", [])
    expected_mcq_ids = [f"MCQ{i}" for i in range(1, 9)] if (is_v3 and len(public_items) == 8) else ["MCQ1", "MCQ2", "MCQ3"]
    if [x.get("id") for x in public_items] != expected_mcq_ids:
        raise ValueError("invalid grouped public MCQ package")
    if [x.get("id") for x in private_items] != expected_mcq_ids:
        raise ValueError("invalid private key package")
    if not is_v3 and (set(mcq_answers) != set(expected_mcq_ids) or not str(exact_subjective_answer).strip()):
        raise ValueError("incomplete learner assessment")
    if is_v3 and set(mcq_answers) != set(expected_mcq_ids):
        raise ValueError("incomplete learner assessment")
    results = {}
    for pub, priv in zip(public_items, private_items):
        question = pub["id"]
        possible = {o["id"] for o in pub["options"]}
        if len(possible) != 4 or priv["correct_option_id"] not in possible:
            raise ValueError("corrupted frozen option mapping")
        choice = mcq_answers[question]
        if choice not in possible:
            raise ValueError("submitted answer is not a displayed option")
        results[question] = {"selected_option_id": choice, "correct": choice == priv["correct_option_id"]}
    points = sum(item["correct"] for item in results.values())
    if is_v3:
        subjective = sum(j.subjective_points for j in judgment.values() if j.subjective_points is not None)
        passed = points >= 5 and subjective >= 2
        judge_evidence = {k: j.model_dump(mode="json") for k, j in judgment.items()}
    else:
        subjective = judgment.subjective_points
        assert subjective is not None
        passed = points >= 2 and subjective >= 1
        judge_evidence = judgment.model_dump(mode="json")
    return F1Score(mcq_points=points, subjective_points=subjective,
                   passed=passed,
                   mcq_evidence=results, judge_evidence=judge_evidence)
