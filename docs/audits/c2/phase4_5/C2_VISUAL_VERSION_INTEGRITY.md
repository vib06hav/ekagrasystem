# C2 Visual Version Integrity (Workstream H)

Evidence class: **deterministic** (unit + render tests). **Browser/Docker validation of this change: not performed** — the Docker dev service on 18090 was deliberately not rebuilt or touched.

## Findings
* The server path for C2 (`controlled_executor.visual_descriptor` → `controlled_c2_visuals.build(move, stage, contract_id)`) is already version-aware: the grid model is built from the **session's bound** contract.
* The defect path is the legacy template branch in `controlled_c11_visual.html` that renders a facts-driven "Checking groups" card when a descriptor has no `c2_grid` (older persisted descriptors, or an older build that lacks the model — which is exactly the 18090 container).

## Changes
1. Template: a C2 descriptor without `c2_grid` is **rejected** — nothing visible is rendered and a hidden marker `data-visual-integrity="obsolete-c2-fallback-rejected"` is emitted. C3/C4 keep their card (they have no grid model).
2. Descriptor: every C2 descriptor now carries `visual_identity {schema, grid_version, contract_id, contract_sha256_12, move_id}`; `parity_grid.html` exposes it as `data-visual-schema / data-visual-contract / data-visual-contract-sha` on the figure → a stale or wrong-version render is detectable in the DOM and stored in the persisted trace (`pilot_visual`).
3. Superseded a Phase 2 test that required the old card to still render for old descriptors; it now asserts rejection.

## Build identifier
Per-figure contract identity is exposed (above). A global application build id is **not** exposed: there is no existing build-info mechanism and adding one would touch packaging/Docker. Deferred; listed under limitations.

## Impact
Sessions persisted before Phase 2 (V2, no `c2_grid`) lose their visual on replay (they previously showed facts-driven cards). That is intentional per the requirement; no data is modified.
Tests: `tests/test_c2_phase45_visual_integrity.py` (every move × stage × version has a grid + matching identity; V3/V4 identities differ), `tests/test_c2_visual_rendering.py`.
