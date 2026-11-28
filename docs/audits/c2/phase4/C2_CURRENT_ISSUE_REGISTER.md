# C2 Current Issue Register (after Phase 4)

Built by re-checking each issue against the **current code** (HEAD `224e86a` + Phase 4 working tree), not by trusting older reports. Sources: the original audit register (C2-001…C2-021), Phase 3 findings (C2-022…C2-025), Phase 4 discoveries (C2-026…C2-028).

| ID | Issue | Origin | State now | Evidence |
|---|---|---|---|---|
| C2-001 | No real 2D grid | Audit | **Resolved** (Phase 2) | shared grid component; browser walks 60/60 |
| C2-002 | P3 contrasts one-sided | Audit | **Resolved** (Phase 2) | 11/11 two-sided |
| C2-003 | Assessment CSS not loaded | Audit | **Resolved** (Phase 1) | computed-style tests |
| C2-004 | C2.3 answer shown | Audit | **Resolved** (Phase 3, V3 active) | R2C3; prompt-stage visual has no flags (re-verified: corner shows `?`) |
| C2-005 | No fact check / Judge hardening for C2 | Audit | **Open P1** | checker built, dormant, 27/60 moves; wiring needs approval |
| C2-006 | C2.1 no PASS/FAIL | Audit | **Resolved** (Phase 2) | |
| C2-007 | Later-move example previewed | Audit | **Resolved for visuals** (Phase 2); **still true for Tutor/Judge facts** → see C2-026 | |
| C2-008 | P2 prompt-stage visual reveals data | Audit | **Resolved** (Phase 2/3) | re-checked C2.1-M02, M03, C2.2-M04: hidden |
| C2-009 | 14 moves without a visual | Audit | **Resolved** (Phase 2) | |
| C2-010 | Seven dense moves | Audit | **Partly resolved**: 5 restructured (steps); C2.4-P1-M05, C2.4-P2-M05 (117 words, longest), C2.4-P3-M04 remain | text rework not approved |
| C2-011 | Assessment reuses teaching examples | Audit | **Open P2** → proposal (and V3 made it worse for Set C, see C2-027) | |
| C2-012 | Blueprint misses objectives | Audit | **Open P2** → proposal | 16 of 23 objectives unassessed |
| C2-013 | Subjective Judge calibration unvalidated | Audit | **Open P2** | needs human review |
| C2-014 | Test coverage gaps | Audit | **Resolved** (Phases 1–4) | |
| C2-015 | Stale status metadata | Audit | **Open P3** | V2/V3 still say `RUNTIME_NOT_IMPLEMENTED` / `design_only` (V2 must not change; V3 is in use and hash-pinned) |
| C2-016 | Whitespace-only answer ignored | Audit | **Open P3** (shared with C1) | |
| C2-017 | "does not generally" wording | Audit | **Open P3** | source text locked |
| C2-018 | P1/P3 need no learner action | Audit | **By design** | documented in the SOLO report |
| C2-019 | Visual consistency | Audit | **Resolved** (Phase 2) | |
| C2-020 | Favicon 404 | Audit | **Open P3** (shared) | |
| C2-021 | Multi-part guided questions | Audit | **Open P3** | C2.2-M02/M03, C2.4-M05; Phase 3 restored the truncated parts, which *adds* multi-part questions |
| C2-022 | No hint delivery; half the hints give the answer | Phase 3 | **Resolved in candidate V4 (inactive)**; V3 unchanged | `C2_HINT_ARCHITECTURE_REPORT.md`; needs approval |
| C2-023 | Two P2 moves ask a concept before it is shown | Phase 3 | **Open P2** (design decision); ladder scaffolds it in V4 | C2.3-P2-M05, C2.4-P2-M05 |
| C2-024 | Question-stage answer exposure to Tutor | Phase 3 | **Resolved** (Phase 3, V3 active) for 18 moves + wording protection; **C2.4-M05 evidence residual resolved in V4 only** → C2-028 | |
| C2-025 | Four truncated questions | Phase 3 | **Resolved** (V3) | |
| **C2-026** | **New.** The Tutor *and* Judge facts for C2.1-M02 (P1, P2, P3) include `alternative_one_flip_position_1` (001101), which belongs to M05, violating the runtime rule `no_later_move_content` | Phase 4 | **Open P2** (verified by building the facts); fix = exact-name case selection, a prompt-content change that needs a version | |
| **C2-027** | **New.** V3's C2.3 example pair (R2, C3) is a distractor in Set C MCQ2; Set A MCQ2's key (R1, C2) equals the C2.2 example pair; Set A MCQ1/MCQ3 repeat teaching cases | Phase 4 | **Open P2** → proposal | |
| **C2-028** | **New.** C2.4-P2-M05's per-case outcomes let a Tutor derive both halves of the expected conclusion (every case is detected; each failed-group pattern is shared by 2–4 candidate pairs) | Phase 4 | **Resolved in candidate V4**; **open in active V3** | `evidence/c2_4_m05_derivability.json` |

**Totals after Phase 4 (against the *active* V3):** P1 open 1 (C2-005) · P2 open 7 (C2-011, 012, 013, 023, 026, 027, 028-in-V3; C2-010 partly) · P3 open 5. **Resolved by Phase 4 work in a candidate version, not active:** C2-022, C2-028. Nothing resolved by Phase 4 is live until V4 is approved and activated.
