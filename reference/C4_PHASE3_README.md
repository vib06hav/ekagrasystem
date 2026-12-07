**Updated status:** Phase 4 is complete; read PHASE4_README.md for current status and integration dependencies. The following Phase 3 report is retained as historical provenance.

# EkagraAI C4 Phase 3 — reference-scaffold prompt authorship

**Status: Phase 3 only. Not ready for Codex integration or activation.**

## Authoritative references

- Current repository snapshot: `current-c1-c2-c3-repository.zip` inside `c4-inspection.zip`, commit `216a7bf8c757905533af6fb1d7663a16d4278f46` (provenance from archive README).
- Primary implementation reference: its actual C2 isolated pilot, context module and scientific-source module. C1 and C3 remain unchanged.
- Scientific source: `reference/C4_PHASE1_CONTENT_BASELINE.json`, `content_baseline` object.
- Instructional source: `reference/C4_PHASE2_AUTHORED_MOVE_SPECIFICATIONS.json` and its readable review.

No friend's implementation, deterministic claim verifier, question-isolation module, renderer or fixed hint ladder is included.

## Authored production components

The package provides six candidate production files:

- `runtime/controlled_c4_isolated_pilot.py`: direct port of the current C2 Tutor and Judge builders, stage and cap helpers, visual-reference reader and descriptor interface.
- `runtime/controlled_c4_prompt_context.py`: direct port of C2's canonical move validation, fact selection and dialogue scope.
- `studies/controlled_c4.py`: direct port of C2's isolated scientific source, hash, state, instance and passive visual descriptor functions.
- `studies/controlled_c4_isolated_contracts.json`: Phase 1 `content_baseline` exactly, except for distinct pinned isolated contract ID `EKAGRAAI_C4_PHASE1_CONTENT_BASELINE_DRAFT_V1` (mirrors C2). The legacy contract must remain unchanged.
- `studies/controlled_c4_isolated_execution_overlay.json`: all 45 Phase 2 delivery controls and exact scientific fact library, with all 45 visual-case entries reserved but not populated.
- `studies/controlled_c4_isolated_pilot_overlay_v1.json`: C2's overlay schema with all 45 Phase 2 move specifications, draft phase descriptions and canonical source hashes.

Every authored Phase 2 field is preserved unchanged. The 25 function definitions across the three Python files are AST-identical to the committed C2 reference after section names, move count (60→45) and subsection range (1–4→1–3) are substituted. The only substantive prompt text difference is the C4 prerequisite/scientific paragraph in TUTOR_RULES. General pedagogy, adaptive assistance, Judge and visual-reference instructions, word limit rewrite text, schemas and dialogue selection are unchanged apart from section names. The original non-adaptive rule string remains as in C2, but actual pending guided responses eligible for hints receive the existing adaptive replacement. No authored fixed hints are supplied.

## Phase 4 is mandatory before integration

The overlay's `learner_visible_visual_context` strings are **draft Phase 2 visual plans**, not rendered or persisted visual descriptions. This lets the existing C2 overlay validation and prompt-compilation path remain unchanged, without introducing a new validation bypass. The execution overlay's `visual_cases` maps all 45 move IDs to empty objects; an attempted enabled visual descriptor fails at the missing phase rather than attaching unrendered content. Do not enable or integrate these artifacts as-is.

Phase 4 must fill 55 actual visual phases (13 prompt, 42 complete), build `controlled_c4_isolated_visual.html` using the existing C1/C2/C3 styles and passive architecture, and replace those draft descriptions with descriptions of actual rendered panels. Three C4.1 M05 recap moves are text-only; C4.2 P2 M05 starts text-only. Respect the Phase 2 reveal plans and use scientific position names D1, P, X1 etc., not implementation terms. No new visual framework or style system. Recompute the execution overlay hash in the pilot overlay after populating cases. Test actual rendered information and persisted grounding correspondence; do not pass unrendered plans to the live model. Do not edit prompt policy during Phase 4.

## Verification performed

In an extracted copy of the current repository with the new files added:

```
PYTHONPATH=src python -m pytest --noconftest -q tests/test_c4_isolated_prompt_authorship.py tests/test_c2_isolated_prompt_authorship.py
```

481 passed (208 C4 + 273 C2). The `--noconftest` flag excludes database fixtures for these offline tests. No LLM, database, full application or browser calls. Tests use synthetic messages and, where appropriate, simulated persisted visual attachments; they verify compiled prompt content and structural helpers, not teaching quality or live visual delivery. Real existing output schemas are used. The reference source alignment audit separately verifies all 340 original snapshot files are unchanged, every normalized function definition matches, all 45 authored records and selected facts are intact, and enabled visual phases cannot yet be attached. The compiled prompt examples are real strings from the builders with synthetic dialogue, not recorded API calls.

## Later integration (not performed)

After Phase 4 and the architecture consistency gate, Codex should wire the resulting complete package following actual C2 runtime integration paths: development-only enablement, pinned scientific source/instance and ledger hashes, Tutor/Judge routing, guided persistence and retries, existing bounded cap rewrites and review repairs, explicit Next, visual attachment and grounding, and post-approval doubts. Preserve C1/C2/C3, legacy C4, assessments and PAAS. Use Gemini 3.8 Flash for both roles with existing parameters. No extra semantic mechanism or prompt refinement. Verify actual integrated source before paid live validation.
