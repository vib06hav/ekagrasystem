# Count-driven C1/C2 assessment banks: configuration and deployment

C1 and C2 can be delivered as **6 multiple-choice + 2 written questions**, drawn from a fixed candidate set
(A, B or C) that is frozen per learner. The question banks contain answer keys and scoring contracts, so they are
**never baked into a Docker image**: a deployment mounts them at runtime. This page covers how the app finds them and
how to supply them to a deployment.

> **Banks live outside the repository, but these four were already published.** The C1 V3.3, C2 V1.0, C3 V1.7 and C4 V2.0
> banks were committed to this public repository under `assessment/banks/` and `local-artifacts/`. Both locations are
> no longer tracked and are ignored, so a fresh clone contains no banks: install them privately (see "Team setup").
> Untracking a file does not remove it from Git history, old clones or downloads, so treat these answer keys and rubrics as
> exposed. Whether to make the repository private or replace the questions before a learner study is an open owner decision.

Status: the banks are *candidates pending independent human approval*. Passing tests is not content approval, and
no pass/fail policy or progression rule exists (`passed` stays NULL).

> **Scope of this release: development Compose only.** Count-driven C1/C2 is configured in `compose.dev.yaml`
> (`dev.env`, port 18080). Participant Compose (`compose.yaml`, `.env`, port 8000) is deliberately **unchanged**: it
> sets no `COUNT_DRIVEN_*` variables and still serves the old 3+1 C1/C2 assessments. Enabling it for participants is a
> separate, explicit decision.

## Settings

| Variable | Default | Meaning |
|---|---|---|
| `COUNT_DRIVEN_BANK_DIR` | unset | Directory holding the candidate banks. Unset means C1/C2 use the **old 3+1 fixed banks**. C3/C4 are affected only when also listed in `COUNT_DRIVEN_OPTIN_SECTIONS`. The app has no bundled copy to fall back to. |
| `REQUIRE_COUNT_DRIVEN_ASSESSMENT` | `false` | When `true`, startup **fails** unless the directory exists and holds one valid bank per section, and C1/C2 can never fall back to 3+1. |
| `COUNT_DRIVEN_MANIFEST` | unset | Optional `sha256sum`-style file. When set, each deployed bank must match its listed hash byte for byte or startup fails. `compose.dev.yaml` sets it to the repository's `assessment/count_driven_banks.sha256`. |

| `COUNT_DRIVEN_OPTIN_SECTIONS` | empty | Comma-separated `C3`, `C4`. A listed section uses its review-candidate bank; an unlisted one keeps the legacy assessment and its bank is never read. |

What happens at startup:

| Configuration | Result |
|---|---|
| Nothing set | Starts without any bank; every section uses the legacy 3+1 assessment. |
| `REQUIRE_COUNT_DRIVEN_ASSESSMENT=true` | Fails with a clear error unless valid C1 and C2 banks are in `COUNT_DRIVEN_BANK_DIR`. |
| `C3`/`C4` opted in | Fails with a clear error unless that section's bank is there too. |
| Only `COUNT_DRIVEN_BANK_DIR` set | **Not checked at startup.** A missing C1/C2 bank then fails when that assessment is prepared (no silent 3+1), so always set `REQUIRE_COUNT_DRIVEN_ASSESSMENT=true` with it. |

Without `REQUIRE_COUNT_DRIVEN_ASSESSMENT`, forgetting `COUNT_DRIVEN_BANK_DIR` silently serves the old 3+1
assessment. Set it to `true` in every environment that must deliver 6+2.

## Bank files

The directory must contain exactly one file per section, matched by name:

- `EKAGRAAI_C1_ASSESSMENT_BANK_A_B_C_*CONTENT_CANDIDATE*.json`
- `EKAGRAAI_C2_ASSESSMENT_BANK_A_B_C_*CONTENT_CANDIDATE*.json`
- `EKAGRAAI_C3_ASSESSMENT_BANK_A_B_C_*REVIEW_CANDIDATE*.json` (only when C3 is opted in)
- `EKAGRAAI_C4_ASSESSMENT_BANK_A_B_C_*REVIEW_CANDIDATE*.json` (only when C4 is opted in)

The exact current file names, with their SHA-256 hashes, are the four entries in `assessment/count_driven_banks.sha256`.

The app only reads them (never copies, edits or approves). Each learner's frozen assessment records the bank file's
SHA-256 (`fixed_bank_source_hash`) and the set, so any score can be traced to the exact bank version.

## Development

`compose.dev.yaml` mounts the host folder named by `EKAGRA_DEV_CANDIDATE_BANK_DIR` read-only at
`/var/lib/ekagra-dev/candidate-banks` and sets `COUNT_DRIVEN_BANK_DIR` to that mount. Set the variable in `dev.env` to the
absolute path of your private folder outside the repository. If it is unset, the older in-repository location
`./local-artifacts/assessment_banks` (docker-ignored) is mounted, so existing setups keep working. The dev compose sets `REQUIRE_COUNT_DRIVEN_ASSESSMENT=true` (opt out with
`EKAGRA_DEV_REQUIRE_COUNT_DRIVEN=false`), so a missing or invalid bank stops the app at startup instead of failing
during a learner's session.

### Running the tests against the real banks

Point `EKAGRA_CANDIDATE_BANK_DIR` at a folder holding all four banks:

```
EKAGRA_CANDIDATE_BANK_DIR="$HOME/EkagraAI_Private_Assessment_Banks" python -m pytest
```

Without it, tests that need the real C3 V1.7 / C4 V2.0 banks are skipped and the skip reason names this variable; the rest still run.

## Team setup: getting the exact banks

The repository is **public** and banks hold answer keys and rubrics, so banks are not stored in it (for the copies already
published, see the note at the top). The policy for every bank is: commit only its line in `assessment/count_driven_banks.sha256` (file name and SHA-256 hash, no
content), and send the bank itself as a separate private package that is verified against that manifest.

| Option | Verdict |
|---|---|
| Private package shared out of band (private repo, shared drive or direct transfer) | **Recommended.** The manifest makes every copy verifiable. |
| GitHub release asset on this repo | Not suitable: assets of a public repo are public. |
| Banks tracked in Git | Not suitable: it publishes the answer keys, and history cannot be un-published. |

**Maintainer** (once per bank version; the folder must already match the manifest):

```
python scripts/assessment_banks.py package <private bank folder> <folder outside the repo>/EKAGRAAI_C1_C2_count_driven_banks_package.zip
```

Add `--include-c3 --include-c4` before `package` to include all four banks.

Share the zip privately and tell teammates its printed `package sha256` through a second channel. If a bank
changes, update the manifest in the same commit as the code and issue a new package.

**Teammate** (after cloning the branch; the package file is in `<package.zip>`). `dev.env` comes from `dev.env.example`
(not `.env.example`, which is the participant template); set the two `replace-with-...` secrets in it, and set
`EKAGRA_DEV_CANDIDATE_BANK_DIR` to the absolute path used for `--dest`. Choose any folder outside the repository (and outside
shared or cloud-synced folders), readable only by you:

```
cp dev.env.example dev.env                                    # Windows PowerShell: Copy-Item dev.env.example dev.env
mkdir -m 700 "$HOME/EkagraAI_Private_Assessment_Banks"
python scripts/assessment_banks.py install <package.zip> --dest "$HOME/EkagraAI_Private_Assessment_Banks"    # verifies every hash first
docker compose --env-file dev.env -f compose.dev.yaml up --build -d --wait
```

`install` refuses a missing, tampered or unlisted file and leaves existing files untouched.
To re-check the folder at any time, run `python scripts/assessment_banks.py verify <folder>` (C1/C2), or for all four banks:

```
python scripts/assessment_banks.py --include-c3 --include-c4 verify "$HOME/EkagraAI_Private_Assessment_Banks"
```

To install all four, use `--include-c3 --include-c4 --allow-review-candidate` before `install`. If the banks are absent or
differ, the app does not start (`docker compose ... logs app` names the problem) instead of serving the old 3+1
assessment. The startup log shows `count-driven C1 candidate bank verified sha256=...` for both sections.

## What the Docker images contain

- `Dockerfile` and `Dockerfile.dev` copy only the hash manifest, `assessment/count_driven_banks.sha256`. `.dockerignore`
  also excludes `assessment/banks`, `local-artifacts`, ZIP files and any `EKAGRAAI_*_ASSESSMENT_BANK_*.json`, so those copies
  never enter the build context. Renamed copies or reviewer documents left elsewhere in the repo folder would still be sent
  to the Docker daemon (though not copied into an image); keep them outside the repo.
- An image therefore starts with the old 3+1 assessments unless banks are mounted and `COUNT_DRIVEN_BANK_DIR` is set. Tests
  that need the real banks skip inside the `Dockerfile.dev` image.
- The old 3+1 fixed assessments under `studies/.../11_FIXED_ASSESSMENTS`, including their answer keys, **are** in both
  images: the legacy assessment path reads them. Do not publish the images.

## Supplying banks to a deployment

1. **Distribute out of band.** Deliver the package (see "Team setup") through the team's private artefact store or
   a secure copy, never through the image, the build context or Git. The pinned hashes are in
   `assessment/count_driven_banks.sha256`; for a production deployment also set `COUNT_DRIVEN_MANIFEST`.
2. **Place them outside the repo** on the host (for example `/srv/ekagra/candidate-banks`), readable by the
   service account only (`0750` directory, `0640` files).
3. **Mount read-only** into the app container and point `COUNT_DRIVEN_BANK_DIR` at the mount.
4. **Set `REQUIRE_COUNT_DRIVEN_ASSESSMENT=true`.** For a deployment that uses `compose.yaml`, and only once the owner has
   approved count-driven delivery there, steps 3 and 4 fit in an untracked override file passed with a second `-f`:

   ```yaml
   services:
     app:
       environment:
         COUNT_DRIVEN_BANK_DIR: /run/ekagra/candidate-banks
         COUNT_DRIVEN_MANIFEST: /app/assessment/count_driven_banks.sha256
         REQUIRE_COUNT_DRIVEN_ASSESSMENT: "true"
       volumes:
         - ${EKAGRA_BANK_DIR:?set EKAGRA_BANK_DIR to the absolute path of the private bank folder}:/run/ekagra/candidate-banks:ro
   ```
5. **Verify after start.** The startup log prints `count-driven C1/C2 candidate bank verified sha256=...`.
   Compare both hashes with the release record. A mismatch, a missing file or an invalid bank means the app does
   not become ready (`/health/ready` stays 503).
6. **Rollout and rollback** replace the files and restart. Sessions already started keep their frozen copy; new
   sessions use the new files.

Never put API keys, calibration data or learner data in the bank directory or this repo.

## Open owner decisions (details are in private review notes, not in Git)

Pass gate and progression rule; independent human approval of both banks; bank file and version naming; the even/odd
convention varying by set in C1 SUB1; one C1 multiple-choice wording-pattern concern; anchor wording for a few
ambiguous written-answer cases found in calibration; which Judge model to use; curriculum alignment of the banks.

---

# Contract-driven C3 (4 MCQ + 1 subjective) - development runtime, REVIEW CANDIDATE

**Update 2026-12-22:** the development manifest and the dev site now pin **C3 V1.7** (rule R2); see "C3 V1.7" at the end of this document. The V1.6 text below is kept as history and still describes rule R1, which the backend still supports.

**Status (V1.6, historical).** C3 V1.6 (`EKAGRAAI_C3_ASSESSMENT_BANK_A_B_C_V1.6_4MCQ_1SUB_REVIEW_CANDIDATE.json`, sha256
`693a23bc3b473099794ec2648322170a4e1251e630fdf5635d8e7d23f7353285`) is a **review candidate. It is not human-approved**
and the live Judge has **not been calibrated** against it. Enabling it is a development/review step, not a release.
The legacy `fixed_c3_relational_causal` (3+1) assessment, C1, C2 and C4 are unchanged and stay the default.

## Enabling it

1. **Install the bank** (never commit banks):
   `python3 scripts/assessment_banks.py --only-c3 install <folder-or-zip-containing-the-V1.6-file>`
   This copies the file to `local-artifacts/assessment_banks/` only after its SHA-256 matches
   `assessment/count_driven_banks.sha256`, and leaves the C1/C2 files alone. `python3 scripts/assessment_banks.py
   --include-c3 verify` checks all three. Without `--include-c3`/`--only-c3` the script behaves exactly as before.
2. **Configure** (`.env` or environment):
   - `COUNT_DRIVEN_BANK_DIR=<dir holding the C1, C2 and C3 files>` (existing setting)
   - `COUNT_DRIVEN_OPTIN_SECTIONS=C3` (new; comma separated; default empty; only `C3` is accepted, anything else stops startup)
   - `COUNT_DRIVEN_MANIFEST=assessment/count_driven_banks.sha256` (existing; recommended - the C3 hash is then enforced at startup)
   `REQUIRE_COUNT_DRIVEN_ASSESSMENT` keeps its meaning (C1 and C2 only). Opting C3 in additionally makes the startup
   guard load and hash-check the C3 file, and an opted-in section with no bank directory is a configuration error,
   never a silent fall-back to the legacy bank.
3. **Redeploy** the dev site with the usual command (see the dev-site notes), then launch C3 from the master console.

C1/C2-only deployments need no change: with `COUNT_DRIVEN_OPTIN_SECTIONS` empty the C3 bank is not read, not required
and not offered, and `REQUIRE_COUNT_DRIVEN_ASSESSMENT=true` does not demand it.

### Bank discovery
C1/C2 banks are found by `*CONTENT_CANDIDATE*`; C3 by `*REVIEW_CANDIDATE*` through an explicit per-section pattern
(`BANK_FILE_PATTERN`). Exactly one file per section must match; a C3 file with C1/C2 naming is not found; two C3
candidates are refused. The hash check and the startup guard are not relaxed.

## What the Judge receives
Mode `fixed_c3_contract_driven` has its own request builder (`c3_contract_judge.py`). It does not use the legacy C3
priority text or the generic subjective prompt's scoring sentences. The request contains: the learner-facing question,
the **entire** item contract (every key, including `scoring_rule` R1, `score_anchor`, `element_scoring_anchors`,
`cell_validation_rule`, `contradiction_policy`, `null_review_hold_cases`, `score_zero_not_null_cases`,
`multiple_examples_rule`), the verified case, the learner answer and the structured output schema.
Offline fixtures, hypothetical responses, calibration examples and intended scores are never in the frozen snapshot or
the request; the bank validator rejects offline-style keys inside the Judge-facing item and the request builder
refuses to build a payload containing them.

## Structured scoring (rule R1)
`points = 2 if (E1 and E2 and E3a and E3b and E3c) else 1 if (E1 or E2) else 0`. E3a/b/c are diagnostic and never
earn a point. The Judge returns E1, E2, E3a, E3b, E3c decisions with evidence, the cells it read for E1/E2, part
findings, a contradiction classification and a proposed score. The **backend never trusts the score**: it re-reads
the cells (R1-R3 x C1-C4, distinct, well-formed), recounts parity (E1: odd only in the failed row and column and not
just their intersection; E2: non-empty and even everywhere), checks each decision against the recount, recomputes the
score from the element decisions and rejects any disagreement. A rejected output follows the existing invalid-output
retry path (`INVALID_OUTPUT` / `VALIDATION_FAILURE`) and is never scored.
Ordinary wrong answers, missing evidence, out-of-range or repeated cells are **scored** (0 or 1 as the rule gives),
not held.

## Review holds
`subjective_points = null` is allowed only with a contradiction classification other than `none`
(`contradictory_conclusions`, `contradictory_examples`, `ambiguous_or_unreadable_evidence`, e.g. an unparseable cell
name such as `R12`). A hold is never converted to 0, shown to the learner as "under review" only, and needs a human.

## Persistence and privacy
- No schema change and no migration. `LLMCall.parsed_response` (existing, JSON) holds the full structured output,
  including learner-derived evidence text and cells, plus the backend-recomputed score and `backend.validated`.
- `V04Evaluation.judge_findings` (existing, JSON) holds only element-level **decisions** per item (`contract_detail`:
  E1..E3c decisions, cell-reading status, part findings, contradiction classification/parts) - no evidence text, no cells.
- The research export already withholds/hashes `parsed_response` and `error_message` for assessment-linked calls and
  strips private keys from `judge_findings`; this change adds no export path. Nothing here writes learner answers or
  evidence to ordinary logs, and backend rejection messages contain no learner or Judge text (tested).
- **Not verifiable from code (needs the operator):** database access control (who can read `llm_calls`), at-rest
  encryption, backup scope and the retention period for `parsed_response`. Treat `llm_calls` as protected assessment
  data under the same policy as the existing Judge records until the data-protection owner confirms.

## Known limitations of V1.6 (content) and outstanding work
- Not human-approved; no independent review sign-off has been given.
- No live Judge calibration; the strict nested output schema has been validated offline only, not with a provider.
- MCQ4 keeps a measured residual cue (the key is the most hedged option; a fewest-words heuristic also selects it).
- A memorised, topic-agnostic template can still reach 2.
- Consent/evidence-retention wording for the stored evidence text is pending owner decision.
- Pass gate/progression rule is undefined for C3 (`passed` stays `NULL`, as for C1/C2).


---

# C3 V1.7 (rule R2) - development deployment, REVIEW CANDIDATE

**Status.** `EKAGRAAI_C3_ASSESSMENT_BANK_A_B_C_V1.7_4MCQ_1SUB_REVIEW_CANDIDATE.json`, sha256
`829008dbf39075fd5728f1412ab768ecb2945f3ece639c07492ad6f69c999729`. It is pinned in `assessment/count_driven_banks.sha256`
and runs on the **development** site only. It is **not human-approved**, the live Judge is **not calibrated**, and nothing below
is a research decision. V1.6 (`693a23bc...3285`) is unchanged and kept in `local-artifacts/c3_content_development/v1_6/` and in
`local-artifacts/assessment_banks_backup/pre_v1_7_swap_2026-12-22/`; the builder is `v1_7/scripts/build_c3_v1_7.py`.

## Implemented versus decided
| Item | Implemented in code/bank | Human-approved |
|---|---|---|
| Rule R2 scoring and backend verification | yes (`c3_contract_judge.py`) | **no** (provisional working decision) |
| Part 4 "Explain why" | yes | **no** |
| MCQ1/MCQ3/MCQ4 revisions (MCQ2 unchanged) | yes | **no** |
| `>=3/4` MCQ gate | **no**: recorded in the bank as `PROPOSED_NOT_CONFIRMED`, inactive; `passed` stays `NULL`; no progression policy | **no** |
| Judge calibration | harness prepared, never run against a real provider | **no** |

## R1 (V1.6) versus R2 (V1.7)
| | R1 (V1.6) | R2 (V1.7) |
|---|---|---|
| Formula | `2 if E1 and E2 and E3a and E3b and E3c else 1 if E1 or E2 else 0` | `2 if M and A and E3a and E3b and N else 1 if E1 or E2 or M else 0` |
| Valid cell lists (E1, E2) | can reach 2 together with Part 1 | **capped at 1**: a memorised cell template no longer earns 2 |
| Cell names | needed for any credit | **not required** for 2 |
| E3c | required for 2 | recorded, diagnostic only |
| Prompt | three parts | four parts (Part 4 added) |
| Judge output | `mechanism` and `number_conclusion` null | both filled |

## R2 elements (all re-checked by the backend; the Judge's own score is never trusted)
- **E1 / E2** as in R1 (valid alternative history / undetected pattern; parity recount by the backend).
- **E3a / E3b** (Part 1: what the failed checks establish; one thing left undetermined) are required for 2. **E3c** is diagnostic.
- **M, mechanism (Part 4):** `toggle` (one flip changes exactly one row check and one column check) and `cancel` (flips in one line
  cancel, so an even pattern passes). Each needs a quote that the backend finds **verbatim in the stored learner response**, of at least
  6 words, not taken from the question, not a list of terms (stop-words are ignored; at least 2 non-keyword content words), and the two
  quotes must differ. Cell names are not needed.
- **A, application:** line claims `{line, flip_count, outcome, about, quote}`. Each needs its own verbatim learner quote naming the line and
  the count; the outcome must follow from the count's parity; a claim about an observed check must match the observed result; a claim about
  the learner's own example must match the cells they named. A is satisfied by a verified failing line with an odd count and a verified
  passing line with an even count of two or more. A claim the learner did not write is never counted.
- **N, number conclusion:** the stance is "odd and not determined" (or "at least one, not determined"), justified by a valid example (E1) or by
  the explained **and** applied mechanism. "Exactly one", an unsupported conclusion, or none is not satisfied.

## Partial credit and holds
- Score 1: any of E1, E2 or M holds but not all of M, A, E3a, E3b, N. Valid cells without mechanism: 1. Mechanism alone: 1.
- Score 0: no valid example, no explained mechanism (including keyword lists, copied question text, a correct Part 1 alone, the intersection fallacy).
  A learner who states only half of the mechanism and gives no valid example scores 0: an **owner decision** (whether half a mechanism earns 1).
- A well-formed cell outside the grid or a repeated cell makes that example invalid (no E1/E2) but is scored, not held, and does not by itself
  remove credit for M, A or N (the backend still counts the listed cells).
- **Review hold** (`subjective_points = null`): contradictory conclusions (for example a valid alternative history together with "exactly one"),
  contradictory examples, or ambiguous/unreadable evidence (for example an unreadable cell name such as `R12`). The backend refuses any output
  that should have been held and was not.

## MCQ revisions
MCQ1, MCQ3 and MCQ4 were rewritten in all sets as two-by-two designs (one wholly true option, two half true, one wholly false; hedged wording in
exactly half of the options and false in one of them) so that "the hedged option" is no longer the key. Stems, MCQ2 and the bank's key letters
are unchanged, but **options are shuffled per session**, so the letters a learner sees differ from the bank (grading uses the frozen mapping).
Keys were verified by enumerating all 4,096 flip patterns from the public text (`tests/test_c3_v17.py`). A residual cue remains: an
"always choose the hedged option" strategy now succeeds about half the time on each revised MCQ (before: nearly always).

## Runtime and tests
- The scoring rule is selected by the contract (`scoring_rule.id`); `ai.py` passes the rule, the stored learner response and the frozen prompt to
  the validator. The Judge schema has two new required-but-nullable fields (`mechanism`, `number_conclusion`; null under R1).
- Tests: `tests/test_c3_v17.py`, `tests/test_dev_mock_judge.py`, `tests/test_c3_contract_driven.py` (V1.6/R1), `tests/test_c3_calibration_harness.py`.
- `scripts/dev_mock_judge.py` is the local deterministic stand-in Judge for R1 and R2 (no model); it proves wiring only.

## Development deployment and Safari verification (2026-12-22, `ekagra-dev`, local mock Judge, no provider)
Deployed with the safe dev command (app 18080, DB 55433, `COUNT_DRIVEN_OPTIN_SECTIONS=C3`, aicredits to the local mock, blank OpenRouter key);
database container and volume untouched, no migration. In Safari: set A, B and C render (four MCQs, written question, Part 4), no scoring material
in the page; one valid set A submission reached the mock, was validated by the
backend under R2 and finalised (MCQ 4/4, subjective 2, `passed` null). C1 and C2 launch normally. The page was checked through
the DOM (a screenshot was blank), so no pixel-level visual review has been done.

## Calibration benchmark and harness (prepared, not run)
`local-artifacts/c3_content_development/v1_7/calibration/benchmark_v1_7.json` (26 synthetic, authored responses across sets A, B, C; 12 profiles) and
`scripts/c3_judge_calibration.py`. Dry run (default) builds the exact Judge requests with no network, database or key; `--score DIR` evaluates recorded
outputs; `--run` needs `--provider`, `--model`, `--max-calls` and `--confirm "I approve N provider calls to PROVIDER/MODEL"` and is refused otherwise.
Labels are references, not independent human ground truth (`label_status`); semantic ones are marked `needs_human_reference`.

## Known limitations and residual risks (V1.7)
- Not human-approved; R2, the Part 4 wording, the MCQ rewrites and the half-mechanism score are provisional.
- No real-Judge calibration. Whether a quote is an explanation or a slogan is the Judge's semantic call; the backend checks only that it is genuine
  learner text of the required shape.
- A learner who memorises both mechanism sentences together with consistent line counts can still reach 2 (known residual risk).
- Counts for observed checks are checked against the grid, not against hidden intent; the strict nested output schema is untested with a provider.
- Sets A, B and C remain structural clones. Benchmarks are synthetic and not equivalent to learner responses.
- Pass gate and progression for C3 remain undefined; consent and retention wording for stored evidence text is pending.

---

# C4 V2.0 (rule C4-R1) - REVIEW CANDIDATE, not deployed

**Status.** `EKAGRAAI_C4_ASSESSMENT_BANK_A_B_C_V2.0_3MCQ_1SUB_REVIEW_CANDIDATE.json`, sha256
`0b6867d33aaac00af33934ab148d90111ec3f1fa22aae0639da22e47247d8000`, 3 MCQ + 1 four-part written question per set, mode
`fixed_c4_contract_driven`. A **review candidate: not human-approved, Judge not calibrated with a real provider, not deployed.**

- Manifest: the C4 line in `assessment/count_driven_banks.sha256` is read by the app only when `COUNT_DRIVEN_OPTIN_SECTIONS` includes `C4`.
- Tooling: `scripts/assessment_banks.py --only-c4 verify <folder>` / `--include-c4 verify`. The default and the C3 views are unchanged.
  Installing a REVIEW candidate needs `--allow-review-candidate` (before the subcommand); without it the script refuses and changes nothing.
  The tooling cannot read approval from a bank: the `*REVIEW_CANDIDATE*` file name (also the runtime's C4 file pattern) is the marker, so an
  approved bank must arrive as a new file name, a new manifest hash and a deliberate pattern change.
- Never install the candidate into a folder an active deployment mounts (the dev site mounts `local-artifacts/assessment_banks`) before
  the owner approves that deployment; `EKAGRA_DEV_CANDIDATE_BANK_DIR` can point a deployment at a separate folder.
- Review package, calibration benchmark and annotation templates are private under `local-artifacts/c4_content_development/v2_0/`
  (`human_review_v1/`, `calibration/`). Harness: `scripts/c4_judge_calibration.py` (dry run by default; a real run needs an exact confirm text).
- Tests: `tests/test_c4_bank_distribution.py`, `tests/test_c4_calibration_harness.py`, plus the C4 oracle/Judge/bank/runtime/frontend/mock tests.
