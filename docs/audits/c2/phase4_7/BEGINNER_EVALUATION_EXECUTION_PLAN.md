# Beginner Readability Evaluation — Execution Plan (Objective B)

**Status: ready to execute with conditions. No participant has been run; no learner information was collected; nothing in this plan estimates effectiveness.** Labels: [AUTO] · [SRC] · [HUMAN] · [OWNER].

## 1. Existing material inspected and what was missing
`docs/audits/c2/phase4_6/BEGINNER_READABILITY_PROTOCOL.md` (43 lines) defined purpose, screening, procedure, neutral prompts, an observation sheet and a term list. Not practical as written because: (1) it assumed a "scripted, non-model Tutor" existed — it did not; (2) its probes did not map to the nine comprehension aspects now required; (3) it did not code *why* a participant struggled (reading / conceptual / visual / missing prerequisite / sequencing); (4) no analysis template. This plan keeps its principles (neutral prompts, "testing the material, not you", no hints) and supplies the missing pieces.

## 2. The scripted, non-model Tutor  [AUTO]
* `tools/research/c2_scripted_tutor_stub.py` — an OpenAI-compatible stub (extends the existing e2e stub) that returns the **authored text** of the active move: P1/P3 sentences verbatim; P2 the authored question, then the authored hint ladder level, then the authored explanation. It accepts only a dummy key; no provider is reachable.
* `tools/research/run_scripted_walkthrough_server.py` — starts an **isolated throwaway** app (own PostgreSQL database, dropped on exit; research-version selection enabled only inside that process) using that stub. Verified: starts, answers `/health/ready` 200, terminates cleanly on `kill`/Ctrl-C, leaves no process or database behind.
* `tests/e2e_c2/test_scripted_tutor_walkthrough.py` — **real app + real Chrome** (2 tests, pass): the learner sees the authored P1 sentences in order, and the authored P2 question followed by the authored hint level 1 with the visual rendered; no technical hold, all Tutor calls succeeded, with the runtime validator in its default `enforce` mode (the authored text passes it).
* Run it for people (engineer/owner step): start a throwaway PostgreSQL on a spare loopback port, then `EKAGRA_E2E_PG_ADMIN_URL=postgresql+psycopg://<user>@127.0.0.1:<port>/postgres PYTHONPATH=src:tests python tools/research/run_scripted_walkthrough_server.py`; open the printed `…/internal/master`, choose configuration and pedagogy, **Launch**, hand the browser to the participant. **Never use the Docker 18090 service** (pre-Phase-2 build; also must stay untouched).
* **Limits you must keep in the write-up:** (a) authored text is terse specification prose; a real Tutor writes longer, chattier prose, so findings about *prose style* do not transfer — this evaluation tests **content, sequence, examples and visuals**; (b) 4 P2 explanations still contain specification phrasing even after cleaning (C2.1-P2-M04 "Use 100101 …", C2.2-P2-M01 "do not claim localization …", C2.3-P2-M04 "Recheck … and show that they pass", C2.3-P2-M05 "Contrast … defer … to C3") — the facilitator must treat difficulty on these four as a stimulus artefact, not a content finding, or replace those four turns by a facilitator reading of the authored explanation; (c) the scripted Tutor cannot answer participants' doubts (a fixed neutral line) — the facilitator answers outside the system and logs it.

## 3. Participants, consent, data  [OWNER]
3–6 adults with **no prior knowledge of parity/error detection** (screen: "Can you explain what a parity bit is?" — exclude if yes); not project members. **Explicit approval and the institution's consent/ethics procedure are required before any participant is run; this document does not grant it.** Pseudonymous participant IDs only; no names, emails, demographics beyond what the owner approves; no audio/video unless separately approved; no physiological data. Data collected = the observation CSVs below (no learner telemetry from the app is needed; the throwaway database is dropped).

## 4. Rotation
Each participant works through **one subsection per pedagogy** with the pedagogy order rotated: participant *p*, subsection *s* → pedagogy index *(p + s) mod 3* (P1,P2,P3). With 6 participants each (subsection × pedagogy) cell is seen by 2 people. This is for *coverage of content*, not for comparing pedagogies; the sample cannot support such a comparison and none must be drawn.

## 5. What is measured — the nine aspects → instruments
| # | Aspect | Primary instrument (blank templates in `materials/`) |
|---|---|---|
| 1 | Understand the terminology | per-move `unfamiliar_term` + term probe B8 |
| 2 | Teaching sequence intuitive | per-move `conceptual_jump`, "what do you expect next?" |
| 3 | Examples understandable | per-move paraphrase + `difficulty_type` |
| 4 | Diagrams communicate the concept | `visual_confusion` + probe B5 (read the failed checks from the picture) |
| 5 | Can explain the reasoning behind parity checks | probes B1, B2 |
| 6 | Limitation of single parity | probe B3 (after C2.1) |
| 7 | Two-dimensional parity | probes B4, B5 (after C2.2) |
| 8 | Single-bit localisation | probe B6 (after C2.3) |
| 9 | Multi-bit limits | probe B7 (after C2.4) |
Files: `materials/beginner_observation_per_move.csv`, `materials/beginner_concept_probes.csv`.

## 6. Procedure (≈45 min per participant)
1. Brief: "We are testing the material, not you." No content hints, no confirming/denying answers.
2. Participant reads one subsection (five moves) with think-aloud; facilitator uses **only** the neutral prompts: "What is this telling you, in your own words?" · "Is there a word here you would not normally use?" · "Was anything hard to follow? Where exactly?" · "What do you expect to happen next?"
3. After each subsection: the matching concept probes (B1–B7), verbatim answers recorded, then B8 once at the end.
4. Debrief: five-point agreement items (easy to follow; examples helped; pictures easy to read; I knew each word when it appeared; nothing felt like a jump) + "most confusing moment / what would you change".

## 7. Coding difficulty — five categories (assign exactly one primary, optionally one secondary)
| Code | Definition | Typical evidence |
|---|---|---|
| **Reading** | Words/sentence structure impede understanding although the idea is simple | re-reads a sentence; stumbles on phrasing; understands when the facilitator rephrases |
| **Conceptual misunderstanding** | Reads fluently but forms a wrong idea | confident wrong paraphrase (e.g. "any flip makes the check fail") |
| **Visual confusion** | Cannot map the picture to the claim | looks for a bit that is not there; misreads highlighted cell/group; colour/legend problem |
| **Missing prerequisite** | Needs a fact the material assumes | asks what "binary" / "parity" / "payload" means; prior-knowledge gap the lesson never supplies |
| **Sequencing** | Understands each step but not why this step now | "why are we doing this?"; expects the next idea earlier |
Rule: confusion that disappears after a **neutral re-read** is Reading; after **seeing the picture** is Visual; when it persists with correct vocabulary it is Conceptual or Sequencing.

## 8. Analysis template (no inferential statistics)
Per move: number of participants with ≥1 coded difficulty, split by the five codes, with verbatim quotes. **Flag a move** when ≥2 participants show the *same* code on it. Per concept probe: counts of correct / partly / incorrect / no response, split by difficulty code for incorrect ones. Output a table of flagged moves with proposed *categories* of change (terminology, add step, change example, change visual) — each is a **proposal to the content owner**; V3 and V2 are immutable and V4 is changed only on owner approval.
**Interpretation rules:** (1) confusion on a move does not show the pedagogy is ineffective — it shows that the *material as delivered here* was hard for that person; (2) similar difficulty across pedagogies on the same concept points to the concept or visual, not to the pedagogy; (3) a probe answered correctly does not show learning gain (no pre-test, no delay); (4) n ≈ 6 is formative.

## 9. Ready-to-run status
Instruments, scripted-Tutor environment and analysis template exist and are tested. **Outcome status: Evidence unavailable.** Conditions before running: owner approval + consent procedure; an engineer sets up the isolated environment on the participant machine; facilitator trained on the neutral prompts and the four residual-phrasing moves.
