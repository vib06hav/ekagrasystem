#!/usr/bin/env python3
"""Generate the Phase 4.6 human-review package (expert content review, beginner readability protocol, blind hint-review sheet) from the V4 CANDIDATE
contract (read-only).  No review has been performed; the sheets are blank instruments.
  PYTHONPATH=src python tools/research/build_c2_review_package.py --out docs/audits/c2/phase4_6"""
import argparse, json, random, re, sys
from pathlib import Path
from solo_harness.runtime.controlled_executor import contract, contract_sha256

CID = "EKAGRAAI_CONTROLLED_C2_V4"
TITLES = {"C2.1": "Limitations of single parity", "C2.2": "Two-dimensional parity", "C2.3": "Single-bit error localization and correction", "C2.4": "Two-bit error detection and limitations"}
PED = {"P1": "Worked examples", "P2": "Guided questioning", "P3": "Contrasting cases"}
RATING = "1 = unacceptable · 2 = needs revision · 3 = acceptable · 4 = good · N/A"


def hint_items(spec):
    items = []
    for sub, cell in spec["subsections"].items():
        for mv in cell["moves_by_pedagogy"]["P2"]:
            lv = (mv.get("hint_ladder") or {}).get("levels")
            if lv:
                items.append({"move": mv["id"], "question": re.search(r"Ask(?: ONCE)?\s*:\s*[“\"']?(.*?)[”\"']?\s*(?=Hint|Follow through|Fallback|$)", mv["exact_delivery"], re.S).group(1).strip(),
                              "levels": [{"level": l["level"], "text": l["text"], "kind": l.get("kind"), "source": l.get("source"), "rationale": l.get("rationale")} for l in lv]})
    return items


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    spec = contract("C2", CID); digest = contract_sha256(spec)
    # ---------------- expert review
    L = [f"# Expert Content Review Protocol — C2 (candidate V4)\n", "Status: **instrument prepared; NO review has been performed.** Evidence class once completed: *human review*.\n",
         f"Reviewed artefact: `{CID}` (canonical SHA-256 `{digest}`). Regenerate with `PYTHONPATH=src python tools/research/build_c2_review_package.py --out docs/audits/c2/phase4_6`.\n",
         "## Important limits of what the reviewer sees\n",
         "* The text below is the **authored teaching specification**. The learner does not read it verbatim: the AI Tutor produces its own wording under this specification (and, since Phase 4.5, its numbers are checked). Reviewing this text judges the *content design*, not the *delivered conversation*. A second review of recorded Tutor transcripts is required before any pilot (not available yet).",
         "* P2 specifications contain `Ask / Hint / Fallback`: the Fallback is what the Tutor may say only after the learner has attempted.\n",
         "## Reviewer instructions\n", "1. Work independently; do not compare with the other reviewer until both sheets are submitted.",
         "2. Check every arithmetic claim yourself (position convention: bits are numbered 1–6 left to right; grid cells are R<row>C<column>, 1-based; even parity unless stated).",
         f"3. Use the scale: {RATING}. A rating of 1 or 2 needs a comment and, if possible, a suggested correction.", "4. Mark `[BLOCKER]` for anything that would teach something false.",
         "5. Record your relevant expertise (course taught, years) and any conflicts of interest on the cover sheet.\n",
         "## Cover sheet\nReviewer ID: ______  Date: ______  Expertise: ______  Conflicts: ______\n",
         "## Criteria (rate each per subsection)\n| Code | Criterion |\n|---|---|\n| MC | Mathematical correctness of every number, frame, grid and claim |\n| CA | Conceptual accuracy (no overstated guarantees; the exactly-one-error assumption stated where needed) |\n| AL | Assumptions and limitations are stated and not hidden |\n| SQ | Logical sequencing of the five moves; nothing is used before it is introduced |\n| EQ | Quality of examples (clear, minimal, not misleading, not reused in the assessment) |\n| TM | Terminology (consistent, defined on first use) |\n| SF | Sufficiency for the stated learning objectives |\n"]
    for sub in spec["subsections"]:
        L.append(f"\n## {sub} — {TITLES[sub]}\n")
        L.append("| Criterion | Rating (1–4/NA) | Comment / required change |\n|---|---|---|\n" + "\n".join(f"| {c} | | |" for c in ("MC", "CA", "AL", "SQ", "EQ", "TM", "SF")) + "\n")
        for ped in ("P1", "P2", "P3"):
            L.append(f"\n### {sub} · {ped} — {PED[ped]}\n\n| Move | Authored specification | MC | CA | SQ | Comment |\n|---|---|---|---|---|---|")
            for mv in spec["subsections"][sub]["moves_by_pedagogy"][ped]:
                text = mv["exact_delivery"].replace("\n", " ").replace("|", "\\|")
                L.append(f"| {mv['id']} | {text} | | | | |")
    L.append("\n## Overall judgement\n- Is C2 (this version) acceptable as a teaching module for a research study?  ☐ yes ☐ yes with listed revisions ☐ no\n- Blocking issues: ______\n- Issues that would bias the comparison between P1, P2 and P3 (e.g. P3 containing less content than P1): ______\n- Any claim you could not verify: ______\n")
    (out / "EXPERT_CONTENT_REVIEW_PROTOCOL.md").write_text("\n".join(L) + "\n")
    # ---------------- beginner protocol
    B = ["# Beginner Readability Protocol — C2\n", "Status: **protocol prepared; no participant has been run.** No real learner data exists or was collected in preparing it.\n",
         "## Purpose\nFind where a person with **no prior knowledge of parity** gets lost: unfamiliar words, sudden jumps, confusing examples, over-long explanations, missing steps, visuals that are hard to read. This is NOT a learning-gain test and must not be used to estimate effectiveness.\n",
         "## Participants\n3–5 adults who have never studied error detection / parity / coding theory (screen with: *“Can you explain what a parity bit is?”* — exclude if yes). Not members of the project team. Obtain consent under the institution’s normal procedure *before* any session; this protocol does not replace ethics approval.\n",
         "## Materials\nA rendered C2 walkthrough per pedagogy (P1, P2, P3) using a **scripted, non-model** Tutor (e.g. the deterministic fake provider or the authored specification text), so that readability of *content* is isolated from model variability. Screenshots of every visual (`tools/research/capture_c2_phase42_screens.py` exists; run it only against an isolated build, never the 18090 service).\n",
         "## Procedure (45 min)\n1. Explain: *“We are testing the material, not you.”* No hints from the facilitator about the content.\n2. Think-aloud while reading one subsection per pedagogy (rotate order across participants).\n3. After each move: facilitator asks only the neutral prompts below.\n4. Debrief questionnaire.\n",
         "## Neutral prompts (use verbatim)\n- “What is this telling you, in your own words?”\n- “Is there a word here you would not normally use?”\n- “Was anything hard to follow? Where exactly?”\n- “What do you expect to happen next?”\n",
         "## Observation sheet (one row per move)\n| Participant | Move | Unfamiliar term (quote) | Conceptual jump? (Y/N + where) | Re-read needed? | Confusing example / visual? | Missing step they asked for | Time (s) |\n|---|---|---|---|---|---|---|---|\n| | | | | | | | |\n",
         "## Terms to probe (record whether each is understood on first use)\nparity bit · even parity · frame · payload · complete frame · bit flip · overall check · row check · column check · intersection · R2C3 notation · “localize” · “detect vs correct” · “assumption (exactly one error)”.\n",
         "## Debrief questionnaire (1 = strongly disagree … 5 = strongly agree)\n1. The explanations were easy to follow.  2. The examples helped.  3. The pictures/grids were easy to read.  4. I knew what a term meant when it first appeared.  5. Nothing felt like a sudden jump.  6. The questions (P2) felt fair.  7. Comparing two cases (P3) was clear.\nOpen: “Which moment was most confusing?” “What would you change?”\n",
         "## Analysis plan\nTally unfamiliar terms by move; flag any move where ≥2 of 3–5 participants report a jump or a term they cannot paraphrase; classify each flag as *terminology*, *missing step*, *example*, or *visual*. Report counts, not scores. Any wording change goes to the content owner as a **proposal** (V4 is a candidate; V2/V3 are immutable).\n",
         "## Exit criteria for this review\nEvery flagged move has a recorded disposition (change proposed / no change with reason). No claim of ‘readable’ unless the observation sheets exist.\n"]
    (out / "BEGINNER_READABILITY_PROTOCOL.md").write_text("\n".join(B) + "\n")
    # ---------------- hint sheet (blind) + key
    items = hint_items(spec)
    n = sum(len(i["levels"]) for i in items)
    H = ["# Independent Blind Hint Review Sheet — C2 P2 hint ladders (candidate V4)\n",
         f"Status: **sheet prepared; no review performed.** Items: **{len(items)} guided moves, {n} hint levels** (expected 44 across 20 moves).\n",
         "## Blinding\nReviewers see only the move’s question and the hint texts in delivery order. The authored/derived source, the ‘kind’ label, the rationale and the withheld authored hint are in the coordinator’s key (`evidence/hint_review_key.json`) and must NOT be shown. Two reviewers work separately; neither sees the other’s sheet.\n",
         "## Rating scales (per hint level)\n- **U** Usefulness of direction: 1 none · 2 vague · 3 useful · 4 clearly useful.\n- **R** Reveals the answer? 0 no · 1 hints at it · 2 partly states it · 3 states it outright.\n- **C** Clarity: 1 confusing · 2 understandable with effort · 3 clear.\n- **P** (per level ≥2) Progression: is this hint more helpful than the previous one without giving the answer away? Y / N.\n- **FINAL** (last level of each move): Is the last hint excessively revealing? Y / N.\n",
         "## Sheet\n"]
    for it in items:
        H.append(f"\n### {it['move']}\n**Question shown to the learner:** {it['question']}\n\n| Level | Hint text | U | R | C | P | Comment |\n|---|---|---|---|---|---|---|")
        for l in it["levels"]:
            H.append(f"| {l['level']} | {l['text']} | | | | {'' if l['level'] > 1 else 'n/a'} | |")
        H.append(f"\nFINAL hint excessively revealing? ☐ Y ☐ N   Sequence progresses appropriately overall? ☐ Y ☐ N   Comment: ______\n")
    H += ["\n## Disagreement-resolution process\n1. Coordinator merges the two sheets into a table (per level: U, R, C, P, FINAL for each reviewer).\n2. **Agreement rule:** U, C within ±1; R identical or adjacent (0/1 or 2/3); P and FINAL identical. Everything else is a disagreement.\n3. Compute simple percent agreement and Cohen’s κ for R (the safety-critical scale) and report both; with ~44 items κ is imprecise — report counts.\n4. Disagreements are discussed by the two reviewers **with a third reviewer who has not seen either sheet** acting as tie-breaker; the discussion and final label are recorded.\n5. Any level with final R ≥ 2, or FINAL = Y, becomes a **proposal** to revise the V4 candidate hint (never edit V2/V3; never edit V4 without the content owner’s approval).\n6. Record unresolved items as open; do not average away a disagreement on R.\n"]
    (out / "HINT_REVIEW_SHEET.md").write_text("\n".join(H) + "\n")
    key = [{"move": it["move"], **l} for it in items for l in it["levels"]]
    (out / "evidence").mkdir(exist_ok=True)
    (out / "evidence" / "hint_review_key.json").write_text(json.dumps({"coordinator_only": True, "contract_id": CID, "levels": len(key), "items": key,
        "withheld_authored_hints": [{"move": mv["id"], **mv["hint_ladder"]["withheld_authored_hint"]} for c in spec["subsections"].values() for mv in c["moves_by_pedagogy"]["P2"]
                                    if (mv.get("hint_ladder") or {}).get("withheld_authored_hint")]}, indent=2))
    print("subsections", len(spec["subsections"]), "hint moves", len(items), "hint levels", n)
    return 0 if n == 44 and len(items) == 20 else 1


if __name__ == "__main__":
    sys.exit(main())
