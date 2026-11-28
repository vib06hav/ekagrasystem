#!/usr/bin/env python3
"""Offline preflight and post-run audit for a C2 real-model rehearsal.  Makes NO provider call, opens NO network connection, reads NO credential and does
not instantiate the application Settings (which would read the environment/.env).  It cannot start, stop or inspect your server.

  static       PYTHONPATH=src python tools/research/c2_rehearsal_preflight.py static --expect-mode observe
               -> checks THIS process's environment + the checked-out code (mode rule, immutables, defaults).  Run it in the SAME shell/environment that starts
                  the server.  It proves what this environment would do; it does not prove what an already-running server was started with (see audit-export).
  audit-export PYTHONPATH=src python tools/research/c2_rehearsal_preflight.py audit-export --export <session_export.json> --expect-mode observe \\
                 [--expect-config A|B|C|D] [--expect-teaching V3|V4] [--expect-bank <bank version>] [--out report.json]
               -> checks what a session ACTUALLY did, from its research export: per-call mode, pinned identity, coverage, no holds/corrections in observe.
Exit code 0 = all machine checks pass; 1 = at least one FAIL.  MANUAL items are printed and never auto-passed."""
import argparse, hashlib, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))


def result(rows, name, ok, detail, kind="AUTO"):
    rows.append({"check": name, "status": "PASS" if ok else "FAIL", "kind": kind, "detail": detail})


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def static(expect_mode):
    from solo_harness.runtime import tutor_claims as tc
    from solo_harness.runtime import research_versions as rv
    from solo_harness.runtime import controlled_executor as ce
    from solo_harness.runtime import fixed_assessment as fa
    rows = []
    eff = tc.effective_mode()
    result(rows, "effective validation mode in THIS environment", eff["valid"] and eff["mode"] == expect_mode,
           f"mode={eff['mode']} source={eff['source']} (expected {expect_mode}; code default is enforce; an unrecognised value silently means OFF)")
    result(rows, "validator version", True, tc.VALIDATOR_VERSION)
    for v, rec in rv.TEACHING_VERSIONS.items():
        try:
            rv.verify_teaching(v); ok, d = True, "file and canonical hashes match the pin"
        except Exception as exc:     # noqa: BLE001
            ok, d = False, f"{type(exc).__name__}: {str(exc)[:160]}"
        result(rows, f"teaching {v} identity", ok, d)
    studies = ROOT / "src/solo_harness/studies"
    banks = {fa.C2_BANK_V1: ROOT / "studies/networks_error_detection_parity_f1/v0.5/11_FIXED_ASSESSMENTS/C2.json", fa.C2_BANK_V2: studies / "c2_assessment_bank_v2_candidate.json"}
    for b, path in banks.items():
        pin = rv.ASSESSMENT_BANKS[b]["bank_sha256"]
        result(rows, f"assessment bank {b} identity", sha(path) == pin, f"file sha256 {'matches' if sha(path) == pin else 'DIFFERS from'} the pin {pin[:12]}…")
    result(rows, "default teaching contract is V3", ce.ACTIVE_CONTRACT_ID["C2"] == "EKAGRAAI_CONTROLLED_C2_V3" and rv.DEFAULT_TEACHING == "V3", ce.ACTIVE_CONTRACT_ID["C2"])
    result(rows, "default assessment bank is the original", rv.DEFAULT_BANK == fa.C2_BANK_V1 and fa.resolve_bank_version("C2") in (None, fa.C2_BANK_V1), str(rv.DEFAULT_BANK))
    from solo_harness.config import Settings
    result(rows, "research version selection is OFF by default in code", Settings.model_fields["enable_research_version_selection"].default is False,
           "class default only; the effective value in your server environment is a MANUAL check below")
    result(rows, "configuration table", dict((f"{t}|{b}", c) for (t, b), c in rv.CONFIGURATIONS.items()) == {f"V3|{fa.C2_BANK_V1}": "A", f"V3|{fa.C2_BANK_V2}": "B", f"V4|{fa.C2_BANK_V1}": "C", f"V4|{fa.C2_BANK_V2}": "D"}, "A=V3+original, B=V3+V2bank, C=V4+original, D=V4+V2bank")
    manual = ["The SERVER process was started with the environment checked above (this tool cannot see a running server).",
              "The server runs the build of THIS worktree (not the Docker 18090 pre-Phase-2 image): a first canary call's trace must show validator_version " + tc.VALIDATOR_VERSION + ".",
              "A canary session against the deterministic stub provider (zero cost) was exported and passed `audit-export` BEFORE any paid call.",
              "Research version selection is enabled ONLY for the rehearsal environment and the intended configuration is the one pinned (visible in the master console / export).",
              "Provider, model, credential source, maximum call count and budget were chosen by the OWNER and written in the run record. (Not chosen by this tool.)",
              "Only scripted persona text is typed into the sessions; no real learner, no personal data, no physiological data.",
              "Enforce mode is NOT enabled for any normal-learner environment."]
    return rows, manual


def audit_export(path, expect_mode, expect_config, expect_teaching, expect_bank):
    doc = json.loads(Path(path).read_text())
    data = doc["data"]
    rows = []
    section = data.get("tutor_claim_validation")
    result(rows, "export has a tutor_claim_validation section", section is not None,
           "absent means NO C2 Tutor call of this session was claim-validated (validation off, no C2 reached, or a build without the validator)")
    calls = [c for c in data.get("llm_calls", []) if c.get("purpose") == "TUTOR" and str(((c.get("request_payload") or {}).get("audit") or {}).get("pilot_move_id", "")).startswith("C2.")]
    result(rows, "C2 Tutor calls exist", len(calls) > 0, f"{len(calls)} C2 Tutor calls in llm_calls")
    if section is None:
        return rows, {"c2_tutor_calls": len(calls)}
    rec = {r["llm_call_id"]: r for r in section["calls"]}
    uncovered = [c["id"] for c in calls if c["id"] not in rec]
    result(rows, "every C2 Tutor call has a validation record", not uncovered, f"{len(uncovered)} without" if uncovered else "all covered")
    modes = sorted({r["validation_mode"] for r in section["calls"]})
    result(rows, f"every call ran in mode '{expect_mode}'", modes == [expect_mode], f"modes seen: {modes}")
    bad_obs = [r["llm_call_id"] for r in section["calls"] if expect_mode == "observe" and (r["correction_attempts"] > 0 or r["technical_hold"] or r["final_disposition"] != "OBSERVE_ONLY")]
    if expect_mode == "observe":
        result(rows, "observe mode never corrected, held or withheld a reply", not bad_obs, f"{len(bad_obs)} violating calls" if bad_obs else "none")
    result(rows, "no row counts as a learner outcome", all(r["counts_as_learner_outcome"] is False for r in section["calls"]), "counts_as_learner_outcome is false everywhere")
    cfg = section["configuration"]
    result(rows, "session is pinned to a research configuration", cfg["pinned"], f"configuration_id={cfg['configuration_id']}")
    if expect_config:
        result(rows, f"configuration is {expect_config}", cfg["configuration_id"] == expect_config, f"got {cfg['configuration_id']}")
    if expect_teaching:
        result(rows, f"teaching version is {expect_teaching}", cfg["teaching_version"] == expect_teaching, f"got {cfg['teaching_version']}")
    if expect_bank:
        result(rows, f"assessment bank is {expect_bank}", cfg["assessment_bank_version"] == expect_bank, f"got {cfg['assessment_bank_version']}")
    mism = [r["llm_call_id"] for r in section["calls"] if cfg["contract_id"] and r["contract_id_used"] != cfg["contract_id"]]
    result(rows, "validation used the pinned teaching contract on every call", not mism, f"{len(mism)} mismatches" if mism else "all match")
    versions = sorted({r["validator_version"] for r in section["calls"]})
    result(rows, "single validator version", len(versions) == 1, str(versions))
    summary = {"c2_tutor_calls": len(calls), "validated_calls": len(section["calls"]), "dispositions": {}, "outcomes": {}, "claim_verdicts": {}, "blocking_claims_in_observe": 0, "median_validation_ms": None}
    ms = []
    for r in section["calls"]:
        summary["dispositions"][r["final_disposition"]] = summary["dispositions"].get(r["final_disposition"], 0) + 1
        summary["outcomes"][str(r["outcome"])] = summary["outcomes"].get(str(r["outcome"]), 0) + 1
        if r.get("validation_ms") is not None:
            ms.append(r["validation_ms"])
        for a in r["attempts"]:
            for c in a["claims"]:
                summary["claim_verdicts"][c["verdict"]] = summary["claim_verdicts"].get(c["verdict"], 0) + 1
                if c["blocking"] and a["attempt_index"] == 0:
                    summary["blocking_claims_in_observe"] += 1
    if ms:
        summary["median_validation_ms"] = sorted(ms)[len(ms) // 2]
    return rows, summary


def show(rows, manual=None):
    for r in rows:
        print(f"[{r['status']}] {r['check']}: {r['detail']}")
    for m in manual or []:
        print(f"[MANUAL — not verified by this tool] {m}")


def main(argv=None):
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("static"); s.add_argument("--expect-mode", default="observe", choices=["observe", "enforce", "off"])
    e = sub.add_parser("audit-export"); e.add_argument("--export", required=True); e.add_argument("--expect-mode", default="observe", choices=["observe", "enforce"])
    e.add_argument("--expect-config"); e.add_argument("--expect-teaching"); e.add_argument("--expect-bank"); e.add_argument("--out")
    a = ap.parse_args(argv)
    if a.cmd == "static":
        rows, manual = static(a.expect_mode); show(rows, manual); summary = None
    else:
        rows, summary = audit_export(a.export, a.expect_mode, a.expect_config, a.expect_teaching, a.expect_bank); show(rows)
        if summary:
            print(json.dumps(summary, indent=1))
        if a.out:
            Path(a.out).write_text(json.dumps({"checks": rows, "summary": summary}, indent=2))
    return 0 if all(r["status"] == "PASS" for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
