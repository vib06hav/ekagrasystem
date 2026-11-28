# Beginner Readability Protocol — C2

Status: **protocol prepared; no participant has been run.** No real learner data exists or was collected in preparing it.

## Purpose
Find where a person with **no prior knowledge of parity** gets lost: unfamiliar words, sudden jumps, confusing examples, over-long explanations, missing steps, visuals that are hard to read. This is NOT a learning-gain test and must not be used to estimate effectiveness.

## Participants
3–5 adults who have never studied error detection / parity / coding theory (screen with: *“Can you explain what a parity bit is?”* — exclude if yes). Not members of the project team. Obtain consent under the institution’s normal procedure *before* any session; this protocol does not replace ethics approval.

## Materials
A rendered C2 walkthrough per pedagogy (P1, P2, P3) using a **scripted, non-model** Tutor (e.g. the deterministic fake provider or the authored specification text), so that readability of *content* is isolated from model variability. Screenshots of every visual (`tools/research/capture_c2_phase42_screens.py` exists; run it only against an isolated build, never the 18090 service).

## Procedure (45 min)
1. Explain: *“We are testing the material, not you.”* No hints from the facilitator about the content.
2. Think-aloud while reading one subsection per pedagogy (rotate order across participants).
3. After each move: facilitator asks only the neutral prompts below.
4. Debrief questionnaire.

## Neutral prompts (use verbatim)
- “What is this telling you, in your own words?”
- “Is there a word here you would not normally use?”
- “Was anything hard to follow? Where exactly?”
- “What do you expect to happen next?”

## Observation sheet (one row per move)
| Participant | Move | Unfamiliar term (quote) | Conceptual jump? (Y/N + where) | Re-read needed? | Confusing example / visual? | Missing step they asked for | Time (s) |
|---|---|---|---|---|---|---|---|
| | | | | | | | |

## Terms to probe (record whether each is understood on first use)
parity bit · even parity · frame · payload · complete frame · bit flip · overall check · row check · column check · intersection · R2C3 notation · “localize” · “detect vs correct” · “assumption (exactly one error)”.

## Debrief questionnaire (1 = strongly disagree … 5 = strongly agree)
1. The explanations were easy to follow.  2. The examples helped.  3. The pictures/grids were easy to read.  4. I knew what a term meant when it first appeared.  5. Nothing felt like a sudden jump.  6. The questions (P2) felt fair.  7. Comparing two cases (P3) was clear.
Open: “Which moment was most confusing?” “What would you change?”

## Analysis plan
Tally unfamiliar terms by move; flag any move where ≥2 of 3–5 participants report a jump or a term they cannot paraphrase; classify each flag as *terminology*, *missing step*, *example*, or *visual*. Report counts, not scores. Any wording change goes to the content owner as a **proposal** (V4 is a candidate; V2/V3 are immutable).

## Exit criteria for this review
Every flagged move has a recorded disposition (change proposed / no change with reason). No claim of ‘readable’ unless the observation sheets exist.

