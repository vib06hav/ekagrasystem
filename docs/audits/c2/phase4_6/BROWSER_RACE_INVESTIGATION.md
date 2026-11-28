# Browser E2E Timing Failure — Root-Cause Investigation (Objective D)

Test: `tests/e2e_c2/test_live_sessions.py::test_live_full_p3_section_then_the_real_freeze_uses_the_pinned_bank[D]`
Labels: **[SRC]** source inspection · **[AUTO]** automated run · **[INF]** inferred.

## Observation
First run inside the Phase 4.5 `tests/e2e_c2` process (34 tests, ~3 min): failed at
`assert "TEACHING COMPLETE" in body(page) and "Mental effort" in body(page)`. The failure body showed the *last teaching move* with its button **"Continue to effort rating"**. Two later isolated re-runs passed. [AUTO]

## What the failing assertion tells us
In the same test, immediately before the failing line, `assert len(rows) == 4 and {r[0] for r in rows} == {pin["teaching"]["contract_id"]}` **passed**: the PostgreSQL ledger already held the four C2 rows bound to the pinned V4 contract, and `assert_pin(...)` at the start had passed. So the **pinned teaching/bank identity was persisted correctly**; the question is only what the browser showed at that instant. [AUTO/SRC]

## Root cause (verified by source inspection; failure not deterministically reproduced)
1. The loop clicks the section's final-move button 20 times (`NEXT = "form[hx-post='/session/actions/c11-next'] button"`). The 20th click is the button labelled **"Continue to effort rating"** (`templates/partials/session_main.html:51`, rendered when `is_section_final_move`). [SRC]
2. The test then waited with `document.body.innerText.includes('effort') || includes('Answer all four questions')`. The word "effort" is **already on the page before the click is processed** (it is the button's own label, and again in its disabled placeholder at line 54). The wait is therefore satisfiable by the *old* page. [SRC]
3. The click is an htmx POST; the swap to the PAAS screen is asynchronous. `c2_binding` (a DB read) takes some milliseconds, so on a slow/loaded run `body(page)` was read before the swap and lacked "TEACHING COMPLETE". Fast runs (the isolated ones) win the race. [INF — consistent with every observation; the race window is real by construction]
4. Not P3-specific and not freeze-specific: any pedagogy's final move has the same label. The test happens to be the one that waits on this word. Asynchronous *server* persistence is not involved (the DB assertion passed). [SRC/INF]

## Fix (smallest, test-only; no timeout increased)
Wait for the state that only the *post-transition* page has:
`innerText.includes('TEACHING COMPLETE') && innerText.includes('Mental effort')` (same 60 s ceiling). No application code changed. [AUTO: diff in `tests/e2e_c2/test_live_sessions.py`]

## Evidence after the fix
* 5 consecutive isolated executions of the test: **5 / 5 passed** (≈57–61 s each) against a disposable PostgreSQL 16 cluster. [AUTO]
* Full `tests/e2e_c2` and `tests/e2e` runs: see FINAL_REPORT §G (run after the change).

## Status
**Resolved at the level of root cause by inspection; empirical confirmation is weaker than I would like**: the original failure was seen once and never reproduced, so "5/5 passes" cannot by itself prove the race is gone (a race that fails ~1 in 30 runs would pass 5/5 about 85% of the time). The argument rests on the demonstrable property that the old predicate was true *before* the transition. Recommended follow-up (cheap): run the e2e_c2 suite repeatedly under CPU load in CI. [INF]
