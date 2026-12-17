# C4 complete reference-scaffold authorship — Phase 4

This supersedes the Phase 3-only activation warning in README.md. All authored visual phases are populated. This package is ready for the architecture consistency gate, then Codex integration; no application wiring or deployment has been performed.

## Production contents and boundaries

The same six Phase 3 production files are included. Only the execution overlay's `visual_cases` and the pilot overlay's `learner_visible_visual_context` plus its execution-overlay hash have changed. All three Python modules and the isolated scientific contract are byte-identical to Phase 3. No existing repository file has been modified. The seventh production file is `src/solo_harness/templates/partials/session/controlled_c4_isolated_visual.html`, directly adapted from the committed C2 passive template. It uses the existing C1 frame and C3 grid/result CSS classes. The only presentation adaptations are C4 section captions, a general checking-bit role and symmetric PASS/FAIL table styling using existing classes. No new stylesheet, runtime visual model generator, serialization layer or friend-specific code.

The execution overlay contains 55 actual phase entries: 42 complete and 13 prompt. The 3 C4.1 M05 recaps and initial C4.2/C4.1 P2 M05 questions are text-only. The stored reference descriptions were authored offline from the rendered panels (including visible cell labels, highlights, headings, results and captions). They are static authored strings, read by the unchanged C2-derived persisted-attachment mechanism. The review HTML headings identify moves and phases for the developer only; these are not part of the application visual.

Scientific position names D1–D4, P, Q, R, S, X1–X4, T and U retain their scientific meaning. All internal identifiers stay outside visible content. In the comparison table, original Groups A and B share a column because their counts/results are identical for the selected patterns; the header explicitly specifies each group separately. The phase plans and actual descriptions are recorded in reference/C4_PHASE4_VISUAL_AUDIT.json. No changes to questions, goals, caps, facts, completion criteria or visual reveal flags.

## Integration requirements (not performed)

Follow the actual committed C2 integration at 216a7bf8c757905533af6fb1d7663a16d4278f46. Mirror the C2-specific flag, source selection/pin, instance creation, Tutor/Judge reservation, guided persistence, cap enforcement, retries, visual attachment, review and doubt paths, without refactoring existing pilots. Use the supplied isolated C4 source rather than the legacy contract when the C4 pilot is enabled. Keep the legacy contract, fixed assessments and PAAS unchanged. Use `source.new_c4_state()` and `source.c4_instance()` through the established ledger/instance path; verify the contract and execution-overlay hashes. The execution-overlay hash is c55390e703ff2e8c831d8a6063333258891d97504ddf67f080ffb28eac312a32.

In the existing `templates/partials/session/controlled_c11_visual.html`, mirror the C2 isolated include for `visual.c4_isolated_pilot` and exclude that flag from the legacy C2–C4 renderer condition (currently only excludes isolated C2). Otherwise an isolated C4 attachment could fall through to legacy rendering. No shared CSS changes are needed. Call the unchanged pilot descriptor at actual QUESTION and FINAL only, and for ordinary complete teaching. Text-only phases return None. No new attachment on hints, repair or doubt. Preserve message identity and existing `instructional_trace.pilot_visual` persistence. Do not use normative plans or raw cases as displayed references. Verify actual integrated lifecycle, including attachment routing and absence of duplicate/legacy visual output, in application browser tests with scripted providers.

Do not introduce the friend's deterministic verifier, fixed hint ladders, answer-isolation mechanism, renderer or styles. Preserve all authored files; report any integration incompatibility before changing them. Retain `google/gemini-3.8-flash` for Tutor and Judge, temperatures 0.2 and 0, and other existing settings. No paid calls for integration tests. Export full source for independent inspection before live testing.

## Verified offline

In an extracted copy of the committed repo, with the package's source/tests added:

```
PYTHONPATH=src python -m pytest --noconftest -q tests/test_c4_isolated_prompt_authorship.py tests/test_c4_isolated_visual_authorship.py tests/test_c2_isolated_prompt_authorship.py
```

602 passed: 208 C4 prompt, 121 C4 visual, 273 existing C2 prompt checks. No database fixture initialization. Visual tests exercise all 90 move/phase combinations (55 enabled, 35 disabled), actual pinned instances, rendered cell/table contents, concealed answers, complete-only extensions, source hash rejection, and actual descriptor references through the Tutor/Judge prompt builders with synthetic messages. They do not prove actual application message persistence or live teaching quality.

All 55 figures were rendered with the actual template and original visual CSS in a standalone Chromium preview using Playwright set_content at 320, 360, 768 and 1280 px. No horizontal overflow after narrowing the comparison table. The preview is not a full application browser test. Representative figures were captured for inspection. The original repository's 340 files are byte-for-byte unchanged in the extracted test copy. Phase 3 compiled examples remain historical synthetic fixtures (not live logs). The updated source-alignment audit from Phase 3 is not needed; its earlier missing-visual observation is superseded by this report.
