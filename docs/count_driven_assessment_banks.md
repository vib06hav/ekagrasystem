# Count-driven C1/C2 assessment banks: configuration and deployment

C1 and C2 can be delivered as **6 multiple-choice + 2 written questions**, drawn from a fixed candidate set
(A, B or C) that is frozen per learner. The question banks contain answer keys and scoring contracts, so they are
**private**: they are never committed to Git and never baked into the Docker image. This page covers how the app
finds them and how to supply them to a deployment.

Status: the banks are *candidates pending independent human approval*. Passing tests is not content approval, and
no pass/fail policy or progression rule exists (`passed` stays NULL).

> **Scope of this release: development Compose only.** Count-driven C1/C2 is configured in `compose.dev.yaml`
> (`dev.env`, port 18080). Participant Compose (`compose.yaml`, `.env`, port 8000) is deliberately **unchanged**: it
> sets no `COUNT_DRIVEN_*` variables and still serves the old 3+1 C1/C2 assessments. Enabling it for participants is a
> separate, explicit decision.

## Settings

| Variable | Default | Meaning |
|---|---|---|
| `COUNT_DRIVEN_BANK_DIR` | unset | Directory holding the candidate banks. Unset means C1/C2 use the **old 3+1 fixed banks**. C3/C4 are never affected. |
| `REQUIRE_COUNT_DRIVEN_ASSESSMENT` | `false` | When `true`, startup **fails** unless the directory exists and holds one valid bank per section, and C1/C2 can never fall back to 3+1. |
| `COUNT_DRIVEN_MANIFEST` | unset | Optional `sha256sum`-style file. When set, each deployed bank must match its listed hash byte for byte or startup fails. `compose.dev.yaml` sets it to the repository's `assessment/count_driven_banks.sha256`. |

Without `REQUIRE_COUNT_DRIVEN_ASSESSMENT`, forgetting `COUNT_DRIVEN_BANK_DIR` silently serves the old 3+1
assessment. Set it to `true` in every environment that must deliver 6+2.

## Bank files

The directory must contain exactly one file per section, matched by name:

- `EKAGRAAI_C1_ASSESSMENT_BANK_A_B_C_*CONTENT_CANDIDATE*.json`
- `EKAGRAAI_C2_ASSESSMENT_BANK_A_B_C_*CONTENT_CANDIDATE*.json`

The app only reads them (never copies, edits or approves). Each learner's frozen assessment records the bank file's
SHA-256 (`fixed_bank_source_hash`) and the set, so any score can be traced to the exact bank version.

## Development

`compose.dev.yaml` mounts `./local-artifacts/assessment_banks` (git-ignored and docker-ignored) read-only at
`/var/lib/ekagra-dev/candidate-banks` and sets `COUNT_DRIVEN_BANK_DIR` to it. Override the host folder with
`EKAGRA_DEV_CANDIDATE_BANK_DIR`. The dev compose sets `REQUIRE_COUNT_DRIVEN_ASSESSMENT=true` (opt out with
`EKAGRA_DEV_REQUIRE_COUNT_DRIVEN=false`), so a missing or invalid bank stops the app at startup instead of failing
during a learner's session. Tests that read the real banks skip automatically when the folder is absent.

## Team setup: getting the exact banks

The repository is **public**, so the banks (answer keys and rubrics) cannot be committed or attached to a public
release. The repository holds only `assessment/count_driven_banks.sha256` (file names and SHA-256 hashes, no
content). The banks travel as a separate private package and are verified against that manifest.

| Option | Verdict |
|---|---|
| Private package shared out of band (private repo, shared drive or direct transfer) | **Recommended.** Nothing secret enters the public repo; the manifest makes every copy verifiable. |
| GitHub release asset on this repo | Not suitable: assets of a public repo are public. |
| Banks tracked in Git | Only if the research owner approves publishing answer keys and rubrics and the repo is made private. History cannot be un-published. |

**Maintainer** (once per bank version; the folder must already match the manifest):

```
python scripts/assessment_banks.py package local-artifacts/assessment_banks EKAGRAAI_C1_C2_count_driven_banks_package.zip
```

Share the zip privately and tell teammates its printed `package sha256` through a second channel. If a bank
changes, update the manifest in the same commit as the code and issue a new package.

**Teammate** (after cloning the branch; the package file is in `<package.zip>`). `dev.env` comes from `dev.env.example`
(not `.env.example`, which is the participant template); set the two `replace-with-...` secrets in it:

```
cp dev.env.example dev.env                                    # Windows PowerShell: Copy-Item dev.env.example dev.env
python scripts/assessment_banks.py install <package.zip>      # verifies every hash, then copies into local-artifacts/assessment_banks
docker compose --env-file dev.env -f compose.dev.yaml up --build -d --wait
```

`install` refuses a missing, tampered or unlisted file and leaves existing files untouched.
`python scripts/assessment_banks.py verify` re-checks the installed folder at any time. If the banks are absent or
differ, the app does not start (`docker compose ... logs app` names the problem) instead of serving the old 3+1
assessment. The startup log shows `count-driven C1 candidate bank verified sha256=...` for both sections.

## Supplying banks to a deployment

1. **Distribute out of band.** Deliver the package (see "Team setup") through the team's private artefact store or
   a secure copy, never through Git, the image or the build context. The pinned hashes are in
   `assessment/count_driven_banks.sha256`; for a production deployment also set `COUNT_DRIVEN_MANIFEST`.
2. **Place them outside the repo** on the host (for example `/srv/ekagra/candidate-banks`), readable by the
   service account only (`0750` directory, `0640` files).
3. **Mount read-only** into the app container and point `COUNT_DRIVEN_BANK_DIR` at the mount.
4. **Set `REQUIRE_COUNT_DRIVEN_ASSESSMENT=true`.**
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
