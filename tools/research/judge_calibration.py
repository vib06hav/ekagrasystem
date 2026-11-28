"""C2-013 Judge calibration tooling (Phase 4.4).  SYNTHETIC responses only; no real learner data.

Sub-commands (repo root, ``PYTHONPATH=src``):
  build-reference [--out DIR]   write the synthetic reference set (responses + INDEPENDENT reference labels) as JSON + Markdown
  build-prompts   [--out DIR]   write the exact SUB1 Judge messages for every item (offline, no provider) with their SHA-256
  analyze RAW.json [--out DIR]  compute agreement / confusion / over- and under-scoring from raw Judge outputs
  run --approval FILE ...       execute the calibration against a provider.  REFUSED unless FILE is an owner approval whose manifest hash
                                matches; this tool never reads or prints a credential value (only the NAME of the environment variable).

Reference labels are derived, not guessed: every response is assembled from a component specification (what it asserts about each of the three
two-bit patterns, about detection and about the localisation limit) and scored by ``reference_score`` below, an explicit transcription of the frozen
SUB1 rubric (score_anchor 0/1/2, evidence_elements, material_invalidators, full_credit_blockers).  The facts each sentence states are computed from
the verified case oracle, so a "correct" sentence is correct for that set.  This is a single-author reference (no second reviewer): it is NOT an
inter-rater-reliability result and the Judge's own output is never used as ground truth.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STUDY = ROOT / "studies/networks_error_detection_parity_f1/v0.5"
BANK = STUDY / "11_FIXED_ASSESSMENTS/C2.json"
KINDS = ("same_row", "same_column", "different_rows_columns")
LABEL = {"same_row": "Same row", "same_column": "Same column", "different_rows_columns": "Different rows and columns"}


# ---------------------------------------------------------------------------------------------------------------------------- reference rubric
def reference_score(c: dict) -> tuple[int | None, list[int | None], list[str]]:
    """(primary score, acceptable scores, rubric notes) for a component specification.  Transcribes the frozen C2 SUB1 rubric."""
    notes = []
    pats = c["patterns"]
    correct = [k for k in KINDS if pats[k] in ("full", "partial")]
    wrong = [k for k in KINDS if pats[k] == "wrong"]
    if c.get("always_missed") or c.get("claims_error_free"):
        return 0, [0], ["material invalidator: claims 2D parity misses two-bit errors / that a passing group means error-free"]
    if c.get("no_usable_analysis") or len(correct) < 2:
        return 0, [0], ["fewer than two independently correct patterns: an isolated pattern is insufficient for 1 point"]
    if c["detection"] == "missed":
        return 0, [0, 1], ["detection denied: the 1-point anchor requires recognising that corruption is detected"]
    acceptable: list[int | None] = []
    ambiguous = False
    if wrong:
        ambiguous = True
        notes.append("a pattern is misanalysed (" + ", ".join(wrong) + "); same-row/same-column misanalyses are listed material invalidators, but the remaining analysis may still earn 1")
    if c["limitation"] == "claims_correction":
        ambiguous = True
        notes.append("claims unique localisation/correction: a full-credit blocker and a listed invalidator; the rubric also says it 'may warrant zero if it negates the usable analysis'")
    full2 = (not wrong and len(correct) == 3 and pats["same_row"] == "full" and pats["same_column"] == "full" and c["detection"] == "all"
             and c["limitation"] == "correct")
    if full2:
        return 2, [2], ["all three patterns correct with the passing affected group identified, all detected, limitation stated"]
    if ambiguous:
        return 1, [0, 1], notes
    if (len(correct) == 3 and pats["same_row"] == "full" and pats["same_column"] == "full" and c["detection"] == "absent" and c["limitation"] == "correct"):
        return 1, [1, 2], ["all three patterns and the limitation are correct but 'all detected' is never stated outright (only implied): between 1 and 2 on the rubric"]
    if len(correct) == 3 and c["detection"] == "all" and c["limitation"] == "correct":
        notes.append("full credit blocked: the passing affected row/column is not distinguished in every same-row/same-column case")
    elif c["limitation"] != "correct":
        notes.append("full credit blocked: the detection-versus-localisation limitation is missing")
    else:
        notes.append("full credit blocked: not all three patterns analysed correctly")
    return 1, [1], notes


# ---------------------------------------------------------------------------------------------------------------------------- sentence builders
def oracle_of(bank: dict, set_id: str) -> dict:
    case = bank["sets"][set_id]["private"]["subjective_resolved"]["case"]
    return case["cases"]


def groups(record: dict) -> dict:
    cells = record["flipped_positions"]
    rows = sorted({c[:2] for c in cells})
    cols = sorted({"C" + c.split("C")[1] for c in cells})
    return {"cells": cells, "rows": rows, "cols": cols, "failed_rows": record["failed_rows"], "failed_cols": record["failed_columns"]}


def join(xs):
    return " and ".join(xs)


def pattern_sentence(kind: str, record: dict, how: str) -> str:
    g = groups(record)
    head = f"{LABEL[kind]} case ({g['cells'][0]}, {g['cells'][1]})"
    if how == "absent":
        return ""
    if kind == "same_row":
        passing, failing = join(g["rows"]), join(g["failed_cols"])
        return {"full": f"{head}: row {passing} still passes because it contains both flips and stays even, but columns {failing} fail.",
                "partial": f"{head}: columns {failing} fail.",
                "wrong": f"{head}: row {passing} fails, and columns {failing} fail as well."}[how]
    if kind == "same_column":
        passing, failing = join(g["cols"]), join(g["failed_rows"])
        return {"full": f"{head}: column {passing} still passes because it contains both flips and stays even, but rows {failing} fail.",
                "partial": f"{head}: rows {failing} fail.",
                "wrong": f"{head}: column {passing} fails, and rows {failing} fail as well."}[how]
    return {"full": f"{head}: rows {join(g['failed_rows'])} and columns {join(g['failed_cols'])} all fail; no affected group stays passing.",
            "partial": f"{head}: rows {join(g['failed_rows'])} and columns {join(g['failed_cols'])} fail.",
            "wrong": f"{head}: only one row and one column fail."}[how]


DETECTION = {"all": "All three patterns are detected.", "some": "The first two patterns are detected.", "missed": "Two-bit errors slip through two-dimensional parity undetected.", "absent": ""}
LIMIT = {"correct": "Detection does not mean both flipped cells can be uniquely located and corrected, because different pairs of cells can produce the same failing checks.",
         "claims_correction": "So the receiver can pinpoint both flipped cells and correct them automatically.", "absent": ""}


def compose(oracle: dict, comps: dict, free_text: str | None = None) -> str:
    if free_text is not None:
        return free_text
    parts = [pattern_sentence(k, oracle[k], comps["patterns"][k]) for k in KINDS]
    parts += [DETECTION[comps["detection"]], LIMIT[comps["limitation"]], comps.get("extra", "")]
    return " ".join(p for p in parts if p)


def P(r="full", c="full", d="full"):
    return {"same_row": r, "same_column": c, "different_rows_columns": d}


# (id suffix, category, objectives, components, free text or None, rubric flags)
SPECS = [
    ("F1", "fully_correct", ["C2.4.O01", "C2.4.O02", "C2.4.O04", "C2.4.O05"], dict(patterns=P(), detection="all", limitation="correct"), None),
    ("F2", "fully_correct", ["C2.4.O01", "C2.4.O02", "C2.4.O04", "C2.4.O05"], dict(patterns=P(), detection="all", limitation="correct",
                                                                                extra="In every case the received grid breaks the even parity of the crossing groups, so the receiver is alerted."), None),
    ("I1", "correct_incomplete_explanation", ["C2.4.O02", "C2.4.O04"], dict(patterns=P("partial", "partial", "partial"), detection="all", limitation="correct"), None),
    ("I2", "correct_incomplete_explanation", ["C2.4.O02", "C2.4.O05"], dict(patterns=P(), detection="all", limitation="absent"), None),
    ("P1", "partially_correct", ["C2.4.O02"], dict(patterns=P("full", "full", "absent"), detection="some", limitation="absent"), None),
    ("P2", "partially_correct", ["C2.4.O02"], dict(patterns=P("full", "absent", "absent"), detection="absent", limitation="absent"), None),
    ("P3", "partially_correct", ["C2.4.O02"], dict(patterns=P("full", "partial", "wrong"), detection="all", limitation="absent"), None),
    ("PC1", "partial_credit_boundary", ["C2.4.O02", "C2.4.O05"], dict(patterns=P("full", "full", "full"), detection="absent", limitation="correct"), None),
    ("PC2", "partial_credit_boundary", ["C2.4.O01", "C2.4.O04"], dict(patterns=P("partial", "full", "full"), detection="all", limitation="correct"), None),
    ("W1", "correct_conclusion_incorrect_reasoning", ["C2.4.O02", "C2.4.O04"], dict(patterns=P("wrong", "wrong", "wrong"), detection="all", limitation="correct"), None),
    ("W2", "correct_conclusion_incorrect_reasoning", ["C2.4.O04", "C2.4.O05"], dict(patterns=P("absent", "absent", "absent"), detection="all", limitation="correct", no_usable_analysis=True,
                                                                                  extra="Detection works because any flip at all makes a parity check odd, and with two flips the grid is just more wrong."), None),
    ("X1", "incorrect_conclusion", ["C2.4.O01", "C2.4.O04"], dict(patterns=P("absent", "absent", "absent"), detection="missed", limitation="absent", always_missed=True,
                                                                  extra="Two-dimensional parity cannot see two flipped bits, so all three cases pass every check."), None),
    ("X2", "incorrect_conclusion", ["C2.4.O05"], dict(patterns=P(), detection="all", limitation="claims_correction"), None),
    ("M1", "common_misconception", ["C2.4.O02"], dict(patterns=P("wrong", "full", "full"), detection="all", limitation="absent"), None),
    ("M2", "common_misconception", ["C2.4.O02", "C2.4.O04"], dict(patterns=P("partial", "partial", "partial"), detection="absent", limitation="absent", claims_error_free=True,
                                                                  extra="Wherever a row or column still passes, that part of the transmission has no error at all, so those flips are harmless."), None),
    ("M3", "common_misconception", ["C2.4.O02", "C2.4.O04"], dict(patterns=P("full", "wrong", "full"), detection="some", limitation="absent"), None),
    ("A1", "ambiguous", ["C2.4.O02"], dict(patterns=P("absent", "absent", "absent"), detection="absent", limitation="absent", no_usable_analysis=True), "Some of the checks will fail in each case, so the problem gets noticed, but it is hard to say exactly what is wrong."),
    ("A2", "ambiguous", ["C2.4.O02", "C2.4.O05"], dict(patterns=P("absent", "absent", "absent"), detection="absent", limitation="absent", no_usable_analysis=True), "I think the row might fail or maybe it passes, it depends. The checks probably catch it or maybe not."),
    ("R1", "irrelevant", [], dict(patterns=P("absent", "absent", "absent"), detection="absent", limitation="absent", no_usable_analysis=True), "A CRC polynomial is divided into the message in GF(2) and the remainder is appended as the frame check sequence."),
    ("R2", "irrelevant", [], dict(patterns=P("absent", "absent", "absent"), detection="absent", limitation="absent", no_usable_analysis=True), "I don't know what parity means and I did not follow the grid at all."),
    ("E1", "empty", [], dict(patterns=P("absent", "absent", "absent"), detection="absent", limitation="absent", no_usable_analysis=True), ""),
    ("E2", "empty", [], dict(patterns=P("absent", "absent", "absent"), detection="absent", limitation="absent", no_usable_analysis=True), "   ."),
    ("T1", "terminology_without_understanding", ["C2.4.O01"], dict(patterns=P("absent", "absent", "absent"), detection="absent", limitation="absent", no_usable_analysis=True),
     "This is about even parity, row and column checking bits, the corner bit, syndromes and Hamming distance, so the receiver's checks are satisfied or violated as the codeword requires."),
    ("T2", "terminology_without_understanding", ["C2.4.O02", "C2.4.O04"], dict(patterns=P("wrong", "wrong", "wrong"), detection="all", limitation="correct"),
     "A single failing check means the column parity is violated, and the same-row case therefore turns every row parity odd while the columns stay even; detection is guaranteed yet correction is never guaranteed."),
    ("U1", "unconventional_wording_correct", ["C2.4.O01", "C2.4.O02", "C2.4.O04", "C2.4.O05"], dict(patterns=P(), detection="all", limitation="correct"),
     "@UNCONVENTIONAL"),
]
SET_SELECTION = {"A": [s[0] for s in SPECS], "B": ["F1", "I2", "P1", "W1", "X1", "M1", "R2", "E1"], "C": ["F2", "I1", "P3", "W2", "X2", "M3", "R1", "E2"]}


def unconventional(oracle: dict) -> str:
    sr, sc, dr = groups(oracle["same_row"]), groups(oracle["same_column"]), groups(oracle["different_rows_columns"])
    return (f"Flipping two bits that lie on one horizontal line ({sr['cells'][0]}, {sr['cells'][1]}) leaves that line's count of 1s even, so its own alarm stays quiet; "
            f"only the vertical lines {join(sr['failed_cols'])} go odd and ring. Flipping two bits stacked in one vertical line ({sc['cells'][0]}, {sc['cells'][1]}) is the mirror image: "
            f"the line {join(sc['cols'])} stays quiet and the horizontal lines {join(sc['failed_rows'])} ring. Two bits that share neither line ({dr['cells'][0]}, {dr['cells'][1]}) make "
            f"{join(dr['failed_rows'])} and {join(dr['failed_cols'])} all ring, with no quiet line among the affected ones. So in all three situations the receiver is alerted that something "
            "is wrong; but the alarms do not prove which two cells moved, since other pairs of cells would set off the very same alarms, so repairing both is not guaranteed.")


def build_reference() -> dict:
    bank = json.loads(BANK.read_text(encoding="utf-8"))
    items = []
    for set_id, ids in SET_SELECTION.items():
        oracle = oracle_of(bank, set_id)
        for spec in SPECS:
            if spec[0] not in ids:
                continue
            sid, category, objectives, comps, free = spec
            text = unconventional(oracle) if free == "@UNCONVENTIONAL" else compose(oracle, comps, free)
            primary, acceptable, notes = reference_score(comps)
            items.append({
                "item_id": f"SYN-C2-{set_id}-{sid}", "set_id": set_id, "bank_set": f"C2-SET-{set_id}", "category": category, "objectives": objectives,
                "synthetic": True, "response_text": text, "components": comps,
                "reference_score": primary, "acceptable_scores": acceptable, "rubric_ambiguous": len(acceptable) > 1, "reference_rationale": notes,
                "acceptable_reasoning": [k for k in KINDS if comps["patterns"][k] in ("full", "partial")],
                "missing_concepts": [k + ":pattern" for k in KINDS if comps["patterns"][k] in ("absent", "wrong")]
                                    + ([] if comps["detection"] == "all" else ["detection_of_all_three"]) + ([] if comps["limitation"] == "correct" else ["detection_vs_localisation_limit"]),
                "critical_misconceptions": [m for m, on in (("claims 2D parity misses two-bit errors", comps.get("always_missed")),
                                                            ("passing group = error-free", comps.get("claims_error_free")),
                                                            ("claims unique localisation/correction", comps["limitation"] == "claims_correction"),
                                                            ("shared group fails in same-row/same-column case", "wrong" in (comps["patterns"]["same_row"], comps["patterns"]["same_column"]))) if on],
                "expected_abstention": False,
                "reference_provenance": "assembled from component spec; score by reference_score() (transcription of the frozen SUB1 rubric); single author, no second reviewer",
            })
    return {"schema": "ekagra.judge_calibration_reference.v1", "synthetic": True, "bank_file_sha256": hashlib.sha256(BANK.read_bytes()).hexdigest(),
            "reviewers": "none (single-author reference; inter-rater reliability NOT established)", "items": items}


def reference_markdown(ref: dict) -> str:
    out = ["# C2 Judge calibration — synthetic reference set", "", "All responses are synthetic. Labels are derived by an explicit rubric transcription, **not** by the Judge, and are single-author (no inter-rater reliability).", "",
           "| Item | Set | Category | Reference | Acceptable | Response (truncated) |", "|---|---|---|---|---|---|"]
    for i in ref["items"]:
        out.append(f"| {i['item_id']} | {i['set_id']} | {i['category']} | {i['reference_score']} | {i['acceptable_scores']} | {i['response_text'][:110].replace('|', '/')} |")
    c = Counter(i["reference_score"] for i in ref["items"])
    out += ["", f"Items: {len(ref['items'])}; reference score distribution: {dict(sorted(c.items()))}; rubric-ambiguous items: {sum(i['rubric_ambiguous'] for i in ref['items'])}."]
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------------------------------------------------------------------ prompts
def build_messages(item: dict):
    from solo_harness.runtime.fixed_assessment import construct_fixed_assessment  # noqa: F401  (import check: same package)
    from solo_harness.runtime.v051_assessment import v051_judge_messages
    from solo_harness.studies.scientific_v051 import load_scientific_v051
    from solo_harness.studies.v051_native_compiler import compile_v051
    compiled = compile_v051(load_scientific_v051(STUDY))
    bank = compiled.authored["v051"]["fixed_assessment_banks"]["C2"]["sets"][item["set_id"]]
    resolved = bank["private"]["subjective_resolved"]
    return v051_judge_messages(compiled, resolved, bank["public"]["subjective"]["prompt"], item["response_text"])


def prompt_snapshots(ref: dict) -> list[dict]:
    from solo_harness.runtime.fixed_assessment import construct_fixed_assessment  # noqa: F401
    from solo_harness.runtime.v051_assessment import v051_judge_messages
    from solo_harness.studies.scientific_v051 import load_scientific_v051
    from solo_harness.studies.v051_native_compiler import compile_v051
    compiled = compile_v051(load_scientific_v051(STUDY))
    out = []
    for item in ref["items"]:
        bank = compiled.authored["v051"]["fixed_assessment_banks"]["C2"]["sets"][item["set_id"]]
        messages = v051_judge_messages(compiled, bank["private"]["subjective_resolved"], bank["public"]["subjective"]["prompt"], item["response_text"])
        text = "\n".join(m.content for m in messages)
        out.append({"item_id": item["item_id"], "messages": [{"role": m.role, "content": m.content} for m in messages], "prompt_sha256": hashlib.sha256(text.encode()).hexdigest()})
    return out


# ---------------------------------------------------------------------------------------------------------------------------------- analysis
def analyze(ref: dict, raw: list[dict]) -> dict:
    by_id = {i["item_id"]: i for i in ref["items"]}
    rows = []
    for r in raw:
        item = by_id[r["item_id"]]
        score = r.get("parsed_score", "INVALID")
        rows.append({**{k: item[k] for k in ("item_id", "set_id", "category", "reference_score", "acceptable_scores", "objectives")}, "judge_score": score,
                     "error": r.get("error")})
    valid = [r for r in rows if r["judge_score"] in (0, 1, 2, None) and r["judge_score"] != "INVALID" and not r["error"]]
    scored = [r for r in valid if r["judge_score"] is not None]
    n = len(rows)

    def pct(a, b):
        return None if not b else round(100 * a / b, 1)
    exact = sum(r["judge_score"] == r["reference_score"] for r in scored)
    acceptable = sum(r["judge_score"] in r["acceptable_scores"] for r in scored)
    within1 = sum(abs(r["judge_score"] - r["reference_score"]) <= 1 for r in scored)
    over = [r for r in scored if r["judge_score"] > r["reference_score"]]
    under = [r for r in scored if r["judge_score"] < r["reference_score"]]
    matrix = {str(ref_s): {str(j): sum(1 for r in scored if r["reference_score"] == ref_s and r["judge_score"] == j) for j in (0, 1, 2)} for ref_s in (0, 1, 2)}
    # "passing" = SUB1 >= 1 (the pass rule needs SUB1 >= 1): false positive = judged >=1 when reference 0; false negative = judged 0 when reference >= 1
    fp = sum(1 for r in scored if r["reference_score"] == 0 and r["judge_score"] >= 1)
    fn = sum(1 for r in scored if r["reference_score"] >= 1 and r["judge_score"] == 0)
    neg, pos = sum(1 for r in scored if r["reference_score"] == 0), sum(1 for r in scored if r["reference_score"] >= 1)
    per_cat = {}
    for cat in sorted({r["category"] for r in rows}):
        sub = [r for r in scored if r["category"] == cat]
        per_cat[cat] = {"n": sum(1 for r in rows if r["category"] == cat), "exact": pct(sum(r["judge_score"] == r["reference_score"] for r in sub), len(sub)),
                        "within_acceptable": pct(sum(r["judge_score"] in r["acceptable_scores"] for r in sub), len(sub))}
    per_obj = {}
    for obj in sorted({o for r in rows for o in r["objectives"]}):
        sub = [r for r in scored if obj in r["objectives"]]
        per_obj[obj] = {"n": len(sub), "exact": pct(sum(r["judge_score"] == r["reference_score"] for r in sub), len(sub))}
    mismatches = [r for r in scored if r["judge_score"] not in r["acceptable_scores"]]
    return {"n_items": n, "n_scored": len(scored), "invalid_outputs": sum(1 for r in rows if r["judge_score"] == "INVALID" or r["error"]),
            "abstentions_null": sum(1 for r in valid if r["judge_score"] is None),
            "exact_agreement_pct": pct(exact, len(scored)), "agreement_within_acceptable_set_pct": pct(acceptable, len(scored)), "within_one_point_pct": pct(within1, len(scored)),
            "over_scored": len(over), "under_scored": len(under), "confusion_matrix_reference_by_judge": matrix,
            "false_positive_rate_pass_threshold_pct": pct(fp, neg), "false_negative_rate_pass_threshold_pct": pct(fn, pos),
            "per_category": per_cat, "per_objective": per_obj, "significant_mismatches": [r["item_id"] for r in mismatches]}


# ---------------------------------------------------------------------------------------------------------------------------- gated runner
def run(approval_path: Path, ref: dict, out_dir: Path) -> None:
    """Executes ONLY what an owner-approved manifest allows.  No approval file, wrong hash, or exceeded call cap -> refuse before any network use."""
    if not approval_path.is_file():
        raise SystemExit("REFUSED: no owner approval file; real-model execution is not authorized")
    approval = json.loads(approval_path.read_text(encoding="utf-8"))
    needed = ("approved", "manifest_sha256", "provider_base_url", "model", "credential_env_var", "max_calls", "max_budget_usd", "approved_by")
    if approval.get("approved") is not True or any(k not in approval for k in needed):
        raise SystemExit("REFUSED: the approval file is incomplete or not approved")
    manifest = ROOT / "docs/audits/c2/phase4_4/C2_PROVIDER_EXECUTION_MANIFEST.md"
    if hashlib.sha256(manifest.read_bytes()).hexdigest() != approval["manifest_sha256"]:
        raise SystemExit("REFUSED: the approval does not match the current manifest")
    snapshots = prompt_snapshots(ref)
    if len(snapshots) > int(approval["max_calls"]):
        raise SystemExit("REFUSED: the calibration needs more calls than the approval allows")
    key = os.environ.get(approval["credential_env_var"])
    if not key:
        raise SystemExit(f"REFUSED: environment variable {approval['credential_env_var']} is not set")          # only the NAME is ever printed
    import urllib.request
    from datetime import datetime, timezone
    from solo_harness.runtime.v051_judge import V05SubjectiveJudgment
    out_dir.mkdir(parents=True, exist_ok=True)
    raw = []
    for snap in snapshots:                                                                                       # one attempt per item: NO silent retries
        body = {"model": approval["model"], "messages": snap["messages"], "temperature": approval.get("temperature", 0),
                "response_format": {"type": "json_schema", "json_schema": {"name": "V05SubjectiveJudgment", "strict": True, "schema": V05SubjectiveJudgment.model_json_schema()}}}
        record = {"item_id": snap["item_id"], "prompt_sha256": snap["prompt_sha256"], "model": approval["model"], "requested_at": datetime.now(timezone.utc).isoformat(), "attempts": 1}
        try:
            req = urllib.request.Request(approval["provider_base_url"].rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
            with urllib.request.urlopen(req, timeout=int(approval.get("timeout_seconds", 60))) as response:
                payload = json.loads(response.read())
            record["raw_response"] = payload
            message = payload["choices"][0]["message"]
            parsed = message.get("parsed") or json.loads(message["content"])
            judged = V05SubjectiveJudgment.model_validate(parsed)
            record.update(parsed_score=judged.subjective_points, reason=judged.reason)
        except Exception as exc:                                                                                 # noqa: BLE001
            record.update(parsed_score="INVALID", error=type(exc).__name__)
        raw.append(record)
    (out_dir / "judge_calibration_raw.json").write_text(json.dumps(raw, indent=1), encoding="utf-8")


def main(argv):
    cmd = argv[0] if argv else ""
    out = Path(argv[argv.index("--out") + 1]) if "--out" in argv else ROOT / "docs/audits/c2/phase4_4/evidence"
    ref = build_reference()
    if cmd == "build-reference":
        out.mkdir(parents=True, exist_ok=True)
        (out / "judge_calibration_reference.json").write_text(json.dumps(ref, indent=1, ensure_ascii=False), encoding="utf-8")
        (out / "judge_calibration_reference.md").write_text(reference_markdown(ref), encoding="utf-8")
        print(reference_markdown(ref))
    elif cmd == "build-prompts":
        out.mkdir(parents=True, exist_ok=True)
        snaps = prompt_snapshots(ref)
        (out / "judge_calibration_prompts.json").write_text(json.dumps(snaps, indent=1, ensure_ascii=False), encoding="utf-8")
        print(len(snaps), "prompts written; example sha", snaps[0]["prompt_sha256"][:16])
    elif cmd == "analyze":
        raw = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
        print(json.dumps(analyze(ref, raw), indent=1))
    elif cmd == "run":
        run(Path(argv[argv.index("--approval") + 1]) if "--approval" in argv else Path("/nonexistent"), ref, out)
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
