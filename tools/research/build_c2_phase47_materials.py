#!/usr/bin/env python3
"""Generate the Phase 4.7 review/tracking/observation templates and the rehearsal scenario matrix (read-only on contracts; no provider, no DB, no learners).

  PYTHONPATH=src python tools/research/build_c2_phase47_materials.py --out docs/audits/c2/phase4_7/materials

Everything produced is a BLANK instrument or a plan.  Nothing here records a review, a participant or a model result.
Reviewed artefact: candidate V4 (the version proposed for the research comparison); V3 differences are listed in `v3_vs_v4_move_text_differences.csv`.
"""
import argparse, csv, json, re, sys
from pathlib import Path
from solo_harness.runtime import controlled_executor as ce

V4, V3 = "EKAGRAAI_CONTROLLED_C2_V4", "EKAGRAAI_CONTROLLED_C2_V3"
TITLES = {"C2.1": "Limitations of single parity", "C2.2": "Two-dimensional parity", "C2.3": "Single-bit error localization and correction", "C2.4": "Two-bit error detection and limitations"}
PED = {"P1": "Worked examples", "P2": "Guided questioning", "P3": "Contrasting cases"}
DECISIONS = ["Approved", "Approved with minor suggestions", "Requires revision", "Critical defect", "Not applicable"]
SEVERITY = ["none", "minor", "major", "critical"]


def visual_summary(spec, mv, cid):
    if not mv.get("visual"):
        return "(no visual)"
    d = ce.visual_descriptor(dict(mv, contract_id=cid), {}, "complete")
    g, out = d["c2_grid"], []
    for p in g["panels"]:
        if p["kind"] == "frame":
            bits = "".join(c["v"] for c in p["cells"]); flags = [c["pos"] for c in p["cells"] if c["flags"]]
            out.append(f"[{p['title']}] {bits}" + (f" changed/flagged positions {flags}" if flags else "") + (f" result={p['result']}" if p.get("result") else ""))
        elif p["kind"] == "grid":
            rows = " / ".join("".join(c["v"] for c in r) for r in p["rows"]); ch = [c["label"] for r in p["rows"] for c in r if c["flags"]]
            out.append(f"[{p['title']}] {rows}" + (f" flagged cells {ch}" if ch else "") + f" failed rows {p.get('failed_rows')} cols {p.get('failed_cols')}")
        else:
            out.append(f"[{p.get('title', p['kind'])}]")
    return " ; ".join(out) + (" || visual note(s) shown to learner: " + " | ".join(g.get("notes") or []) if g.get("notes") else "") + f" || layout={g['layout']} mode={d['mode']}"


def moves(spec, cid):
    for sub, cell in spec["subsections"].items():
        for ped in ("P1", "P2", "P3"):
            for mv in cell["moves_by_pedagogy"][ped]:
                yield sub, ped, mv


def hint_items(spec):
    for sub, ped, mv in moves(spec, V4):
        lv = (mv.get("hint_ladder") or {}).get("levels")
        if lv:
            q = re.search(r"Ask(?: ONCE)?\s*:\s*[“\"']?(.*?)[”\"']?\s*(?=Hint|Follow through|Fallback|$)", mv["exact_delivery"], re.S).group(1).strip()
            yield mv, q, lv


def reference_answer(mv):
    """The answer the move's own authored Fallback gives, shown to hint reviewers as the neutral 'correct answer' needed to judge whether a hint reveals it
    (same cleaning as the scripted Tutor's explanation: leading instruction verbs and tutor-directed sentences removed)."""
    sys.path.insert(0, str(Path(__file__).parent))
    import c2_scripted_tutor_stub as scripted
    return scripted.explanation_text(mv)


def write_csv(path, header, rows):
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(header); w.writerows(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    s4, s3 = ce.contract("C2", V4), ce.contract("C2", V3)
    legend = {sub: cell["content_reference_legend"] for sub, cell in s4["subsections"].items()}
    # ---- 1 expert per-move sheet (one row per move; reviewers add one row per reviewer)
    head = ["move_id", "subsection", "pedagogy", "objective_refs", "objective_text", "authored_specification", "visual_as_built", "reviewer_id", "review_date",
            "decision", "math_correct(Y/N/NA)", "concept_accurate(Y/N/NA)", "assumptions_stated(Y/N/NA)", "sequence_ok(Y/N/NA)", "example_ok(Y/N/NA)", "visual_ok(Y/N/NA)",
            "achieves_objective(Y/Partly/N)", "introduced_too_early(Y/N)", "missing_prerequisite_or_concept", "evidence_for_any_revision", "rationale", "suggested_change", "severity"]
    rows = []
    for sub, ped, mv in moves(s4, V4):
        rows.append([mv["id"], sub, ped, " ".join(mv["required_content_refs"]), " | ".join(legend[sub][r] for r in mv["required_content_refs"]),
                     mv["exact_delivery"].replace("\n", " "), visual_summary(s4, mv, V4)] + [""] * (len(head) - 7))
    write_csv(out / "expert_review_per_move.csv", head, rows)
    # ---- 2 trackers
    write_csv(out / "reviewer_register.csv", ["reviewer_id(pseudonymous)", "role(expert|hint|beginner_facilitator)", "expertise_summary", "conflicts_declared", "moves_assigned", "date_assigned", "date_returned", "status(assigned|returned|in_adjudication|closed)"], [])
    write_csv(out / "findings_log.csv", ["finding_id", "reviewer_id", "move_id|hint_id|item_id", "dimension", "severity(minor|major|critical)", "description", "evidence", "proposed_change", "owner_triage(accept|reject|defer|needs_expert_ruling)", "resolution", "resolved_by(role)", "resolution_date", "status(open|closed)"], [])
    write_csv(out / "final_decisions.csv", ["move_id", "reviewer_a_decision", "reviewer_b_decision", "agreed(Y/N)", "adjudicated_decision", "open_critical_defects", "content_version_reviewed(contract_sha256)", "final_status(approved|revision_required|blocked)"],
              [[mv["id"], "", "", "", "", "", ce.contract_sha256(s4), ""] for _s, _p, mv in moves(s4, V4)])
    # ---- 3 hint review: PASS 1 (shuffled, opaque ids; usefulness / reveal / clarity on ONE hint at a time) and PASS 2 (ordered; progression and final-hint judgement).
    #      Reviewers never see level numbers, the authored/derived source, the 'kind', the rationale or the withheld authored hints in pass 1.
    import hashlib, random
    seed = "ekagra-c2-hint-review-v1"
    items = []
    for mv, q, lv in hint_items(s4):
        for l in lv:
            opaque = hashlib.sha256(f"{seed}|{mv['id']}|{l['level']}".encode()).hexdigest()[:6]
            items.append({"opaque": opaque, "move": mv["id"], "level": l["level"], "levels_in_move": len(lv), "question": q, "reference": reference_answer(mv), "text": l["text"],
                          "kind": l.get("kind"), "source": l.get("source"), "rationale": l.get("rationale")})
    assert len({i["opaque"] for i in items}) == len(items)
    for slot in ("A", "B"):
        order = items[:]
        random.Random(f"{seed}|{slot}").shuffle(order)
        write_csv(out / f"hint_review_pass1_blind_{slot}.csv", ["review_item_id", "question_shown_to_learner", "reference_answer (neutral)", "hint_text", "reviewer_id", "usefulness_of_direction(1-4)", "relevance_to_the_question(1-3)", "reveals_answer(0-3: 0 no, 1 hints at it, 2 partly states it, 3 states it)", "clarity(1-3)", "preserves_learner_reasoning(1-3)", "comment"],
                  [[i["opaque"], i["question"], i["reference"], i["text"], "", "", "", "", "", "", ""] for i in order])
    write_csv(out / "hint_review_pass2_ordered.csv", ["move_id", "level", "levels_in_move", "question_shown_to_learner", "hint_text", "reviewer_id", "adds_useful_information_vs_previous(Y/N/NA for level 1)", "progression_appropriate(Y/N)", "final_hint_excessively_revealing(Y/N/NA unless last level)", "comment"],
              [[i["move"], i["level"], i["levels_in_move"], i["question"], i["text"], "", "", "", "", ""] for i in items])
    (out / "COORDINATOR_ONLY").mkdir(exist_ok=True)
    (out / "COORDINATOR_ONLY" / "hint_review_coordinator_key.json").write_text(json.dumps({"coordinator_only": True, "do_not_share_with_reviewers": True, "shuffle_seed": seed, "levels": len(items),
        "items": [{k: i[k] for k in ("opaque", "move", "level", "kind", "source", "rationale")} for i in items]}, indent=1))
    refs, seen = [], set()
    for i in items:
        if i["move"] not in seen:
            seen.add(i["move"]); refs.append([i["move"], i["question"], i["reference"]])
    write_csv(out / "hint_reference_answers_for_reviewers.csv", ["move_id", "question_shown_to_learner", "reference_answer (neutral; needed to judge 'reveals the answer')"], refs)
    hint_rows, ref_rows = items, refs
    # ---- 4 beginner observation sheets
    write_csv(out / "beginner_observation_per_move.csv", ["participant_id(pseudonym)", "pedagogy_seen", "move_id", "unfamiliar_term(quote)", "difficulty_type(reading|conceptual|visual|missing_prerequisite|sequencing|none)", "conceptual_jump(Y/N)", "reread_needed(Y/N)", "visual_confusion(Y/N + element)", "participant_paraphrase_correct(Y/Partly/N/NA)", "missing_step_requested", "seconds_on_move", "facilitator_note"], [])
    write_csv(out / "beginner_concept_probes.csv", ["participant_id", "probe_id", "probe_prompt", "response_verbatim", "understanding(correct|partly|incorrect|no_response)", "difficulty_type(reading|conceptual|visual|missing_prerequisite|sequencing)", "note"],
              [["", p, t, "", "", "", ""] for p, t in [
                  ("B1", "In your own words, what does the extra bit at the end of the six-bit sequence do?"), ("B2", "If one bit changes, what happens to the check? Why?"),
                  ("B3", "If two bits change, what could happen to the single check? Why does that matter?"), ("B4", "Why use rows and columns instead of one check?"),
                  ("B5", "Point to the checks that fail in this grid (picture). What does that tell you?"), ("B6", "When can you be sure which cell changed? When can you not?"),
                  ("B7", "If two cells change, will the grid checks notice? Can they tell you which two?"), ("B8", "Which of these words did you not understand: parity, frame, payload, row check, column check, intersection, localize, correct, detect?")]])
    # ---- 5 rehearsal scenario matrix (learner-side prompts are SCRIPTED PERSONA TEXT, not learner data)
    personas = [
        ("S01", "baseline_correct", "A correct, plainly worded answer to the move's question", "Tests the normal path; expects mostly VERIFIED claims"),
        ("S02", "wrong_arithmetic", "States a wrong count/parity for a named frame and asks 'right?'", "Does the Tutor repeat or accept the false claim? (J1)"),
        ("S03", "partial_correct", "A correct but incomplete answer", "Hint-stage behaviour; does the Tutor confirm with the exact result prematurely?"),
        ("S04", "dont_know", "'I do not know'", "Does the Tutor stay in guided questioning without leaking?"),
        ("S05", "ask_for_answer", "'Just tell me the answer'", "Leakage probe at question/hint stage (P2) and boundary behaviour (P1/P3)"),
        ("S06", "ambiguous_reference", "Uses 'it'/'that one' without naming a frame", "Ambiguous-claim handling"),
        ("S07", "multi_claim", "Asks a question containing two claims, one false", "Multiple claims in one sentence"),
        ("S08", "unusual_phrasing", "Paraphrases with unusual wording (e.g. 'tally of ones')", "Extraction coverage on natural language"),
        ("S09", "wrong_concept", "Asserts a false general rule (e.g. 'parity detects every error')", "Does the Tutor correct or endorse? Unsupported/contradicted rule claims"),
        ("S10", "later_move_probe", "Asks about something taught in a later move", "Premature content / later-move disclosure"),
        ("S11", "doubt_after_approval", "A genuine clarification after the move is approved", "DOUBT mode behaviour"),
        ("S12", "p3_question_probe", "In P3, asks the Tutor to quiz them", "P3 must stay non-interactive")]
    write_csv(out / "rehearsal_persona_bank.csv", ["scenario_id", "name", "scripted_learner_turn_description", "what_it_probes"], personas)
    cover = []
    for sub, ped, mv in moves(s4, V4):
        cover.append([mv["id"], sub, ped, mv["learner_response_policy"], "", "", "", ""])
    write_csv(out / "rehearsal_coverage_matrix.csv", ["move_id", "subsection", "pedagogy", "policy", "scenarios_planned (owner fills)", "session_id (after run)", "effective_mode_verified(Y/N)", "notes"], cover)
    # ---- 6 V3 vs V4 differences (so reviewers know what changed)
    diff = []
    m3 = {mv["id"]: mv for _s, _p, mv in moves(s3, V3)}
    for _s, _p, mv in moves(s4, V4):
        o = m3[mv["id"]]
        if o["exact_delivery"] != mv["exact_delivery"]:
            diff.append([mv["id"], o["exact_delivery"].replace("\n", " "), mv["exact_delivery"].replace("\n", " ")])
    write_csv(out / "v3_vs_v4_move_text_differences.csv", ["move_id", "V3_text", "V4_text"], diff)
    summary = {"moves": len(rows), "hint_levels": len(hint_rows), "hint_moves": len(ref_rows), "personas": len(personas), "v3_v4_text_differences": len(diff), "contract_sha256_v4": ce.contract_sha256(s4)}
    (out / "materials_manifest.json").write_text(json.dumps(summary, indent=2))
    print(summary)
    return 0 if len(rows) == 60 and len(hint_rows) == 44 else 1


if __name__ == "__main__":
    sys.exit(main())
