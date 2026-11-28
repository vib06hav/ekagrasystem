# C2 Content Correction Report

## 1. Decision
**No content in any contract was changed in this audit.** The brief says to fix confirmed critical and high-severity defects, not to make speculative changes. The evidence:
| Finding | Where | Action |
|---|---|---|
| The screenshot's wrong arithmetic (`100101` as an even-parity original) | generated Tutor text, not authored content (authored `101101`, four 1s, is correct; arithmetic of every frame re-derived) | no content edit possible or needed; **permanent detector added** (`verify_claims`) |
| The screenshot's visual (two alternative single flips under "Checking groups · Single vs double") | legacy facts-driven renderer in a **stale Docker build**; the working tree renders One flip vs Two flips | no code change needed (already structured since Phase 2); **regression tests** assert no C2 descriptor can fall back to the legacy card, and the browser shows the corrected visual |
| Tutor/Judge facts for C2.1-P3-M02 (two one-flip cases) and 11 related V2/V3 findings | V2, V3 (immutable) | **not edited**; already corrected in V4 (Phase 4.1/4.2/4.3/4.4); registered as CI-IMM-001…012 |
| V4: any critical or high finding | none found by the independent suite over all 60 moves; 0 in the rendered DOM | nothing to fix |
| V4 medium/low (forward references, terminology, density, odd-parity assertion) | authored text | **proposed only** (see the sequence and language audits); no speculative edit |
**V4 hash is unchanged:** file `dfb9dc347cc99489fba81a2ef4fc10714c180d54f3f5126761cdd850697b8153`, canonical `75765cdffb847479b2ed619092dfc802e77d2a324773b7acaa43afdc5d5a2a53`. V2 `c174aee4…`, V3 `e16748d6…`, both banks unchanged.

## 2. What the user's proposed correction would have done
The brief suggested relabelling the example as `101101` and demonstrating `100101`, `001101` and `000101`. The contract **already** uses `101101` with 1-based left-to-right positions; one flip at 3 gives `100101`, at 1 gives `001101`, and the two-flip demonstration is positions 2 and 5 (`111111`, six 1s). `000101` (positions 1 and 3) is arithmetically valid (two 1s, even, PASS) and would be an acceptable alternative, but changing the authored example would alter every C2.1 move, the visual model, the fixed cases, the Tutor facts and the isolation tests for no correctness gain. **I did not apply it.**

## 3. Proposals for the owner (none applied)
1. **Dev site:** rebuild the Docker dev image from this tree (not done: instructed not to disturb 18090). Until then manual testing there shows the old visuals and V2-era facts — the likely origin of the reported screenshot.
2. **Default V3:** V3 still carries SS-002 (C2.1-P3-M02 facts) and 11 related defects. V3 is immutable; options: activate V4 (owner decision), or create a minimal **V3.1** containing only the fact-selection corrections already in V4.
3. **Generated-text guard:** run `verify_claims()` on every Tutor message before delivery (or in review); it would have rejected the screenshot message. Requires `ai.py`/engine changes → separate approval.
4. Medium/low wording edits (register CI-LANG/CI-V4/CI-LOW): to a human editor.
5. Schema extension (claims / directives / introduces) described in the framework document.
