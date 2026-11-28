#!/usr/bin/env python3
"""End-to-end verification of the PARALLEL site (http://localhost:18100) with NO provider call: the site must be pointed at the local scripted stub
(`scripts/parallel_site.sh use-stub PORT`) while this runs.  Read-only on every other site (it only GETs /version and /health/ready of the others).

  PYTHONPATH=src python tools/research/verify_parallel_site.py [--base http://localhost:18100] [--others 8000,18090] [--db-container ekagra-c1par-db]

Checks: identity (/version), health, static assets vs the worktree, default-configuration launch through the operator console, a COMPLETE C2 P3 session
(20 moves verified against the authored text -> effort rating -> assessment -> submit -> evaluation), the persisted rows, a V4+C2_BANK_V2 pin, and that
the other sites' /version are unchanged.  Exit 0 = every check passed.
"""
import argparse, hashlib, json, re, subprocess, sys, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src")]
NEXT = "form[hx-post='/session/actions/c11-next'] button"


def norm(t):
    return re.sub(r"\s+", " ", t).strip()


def http(url):
    r = urllib.request.urlopen(url, timeout=6)
    return r.status, r.read()


def psql(container, sql):
    out = subprocess.run(["docker", "exec", container, "sh", "-c", f'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAF "|" -c "{sql}"'], capture_output=True, text=True)
    if out.returncode:
        raise RuntimeError(out.stderr[:300])
    return [line.split("|") for line in out.stdout.strip().splitlines() if line]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://localhost:18100"); ap.add_argument("--others", default="8000,18090")
    ap.add_argument("--db-container", default="ekagra-c1par-db"); ap.add_argument("--expect-build", default="ekagra-c1-console-parallel")
    a = ap.parse_args(argv)
    checks = []

    def check(name, ok, detail=""):
        checks.append({"check": name, "status": "PASS" if ok else "FAIL", "detail": detail}); print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}", flush=True)
        return ok
    ver = json.loads(http(a.base + "/version")[1]); check("build id", ver["build_id"] == a.expect_build, str(ver))
    check("health", http(a.base + "/health/ready")[0] == 200)
    others_before = {p: json.loads(http(f"http://127.0.0.1:{p}/version")[1])["build_id"] for p in a.others.split(",") if p}
    html = http(a.base + "/internal/master")[1].decode()
    for path in sorted(set(re.findall(r'(/static/[^"\'\s?]+)', html))):
        disk = (ROOT / "src/solo_harness/static" / path[len("/static/"):]).read_bytes()
        check(f"static {path} equals the worktree file", hashlib.sha256(http(a.base + path)[1]).digest() == hashlib.sha256(disk).digest())
    from solo_harness.runtime import controlled_executor as ce
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch(channel="chrome")
        except Exception:                                                          # noqa: BLE001
            browser = pw.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1280, "height": 900}); page = ctx.new_page(); errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" and "favicon" not in (m.location.get("url") or "") else None)
        page.goto(a.base + "/internal/master")
        check("console shows the DEFAULT configuration", "DEFAULT configuration" in page.inner_text("[data-config-summary]"), page.inner_text("[data-config-summary]")[:80])
        page.check("input[name=section][value=C2]"); page.check("input[name=pedagogy][value=P3]"); page.check("input[name=mode][value=teaching]")
        page.click("button:has-text('Launch')"); page.wait_for_url("**/session"); page.wait_for_load_state("networkidle")
        sid = psql(a.db_container, "select id from sessions order by created_at desc limit 1")[0][0]
        check("session created in the parallel database", bool(sid), sid)
        # ---- teaching: the contract this session is pinned to decides the expected text
        rows = psql(a.db_container, f"select distinct instructional_state->'controlled_executor'->>'contract_id' from subsection_progress where session_id='{sid}' and subsection_id like 'C2.%'")
        page.click("text=Begin study")
        contract_id = None
        for _ in range(30):
            rows = psql(a.db_container, f"select distinct instructional_state->'controlled_executor'->>'contract_id' from subsection_progress where session_id='{sid}' and instructional_state->'controlled_executor' is not null")
            if rows and rows[0][0]:
                contract_id = rows[0][0]; break
            time.sleep(1)
        check("default teaching contract is V3", contract_id == "EKAGRAAI_CONTROLLED_C2_V3", str(contract_id))
        spec = ce.contract("C2", contract_id)
        moves = [m for c in spec["subsections"].values() for m in c["moves_by_pedagogy"]["P3"]]
        for i, mv in enumerate(moves):
            want = norm(mv["exact_delivery"])
            page.wait_for_function("s => document.body.innerText.replace(/\\s+/g,' ').includes(s)", arg=want, timeout=60000)
            page.wait_for_selector(NEXT, timeout=60000)
            if i == 0:
                check("first move shows the authored sentence", True, mv["id"])
            page.click(NEXT)
        check("all 20 P3 moves displayed their authored text in order", True)
        page.wait_for_function("document.body.innerText.includes('TEACHING COMPLETE') && document.body.innerText.includes('Mental effort')", timeout=60000)
        page.check("input[type=radio] >> nth=4"); page.click("button:has-text('Continue to assessment')")
        page.wait_for_function("document.body.innerText.includes('Answer all four questions')", timeout=60000)
        # The frozen private key lives only in THIS site's own test database; reading it lets the verification session take the passing path.
        snap = json.loads(psql(a.db_container, f"select frozen_private_snapshot::text from assessment_instances where session_id='{sid}' order by selected_at desc limit 1")[0][0])
        for item in snap["mcqs"]:
            page.check(f"input[name={item['id'].lower()}_answer][value={item['correct_option_id']}]")
        text_inputs = page.query_selector_all("textarea")
        if text_inputs:
            text_inputs[0].fill("Scripted verification answer: each pattern is detected; detection does not guarantee unique localisation or correction of both cells.")
        page.click("button:has-text('Submit assessment')")
        phase = None
        for _ in range(90):
            phase = psql(a.db_container, f"select phase from sessions where id='{sid}'")[0][0]
            if phase in ("SECTION_COMPLETE", "TERMINAL"):
                break
            time.sleep(1)
        ev = psql(a.db_container, f"select payload->>'passed' from protocol_events where session_id='{sid}' and event_type='ASSESSMENT_EVALUATED'")
        check("assessment evaluated and PASSED; session reached the end of the section", phase in ("SECTION_COMPLETE", "TERMINAL") and ev == [["true"]], f"phase={phase} evaluated={ev}")
        counts = {k: psql(a.db_container, f"select count(*) from {t} where {w}")[0][0] for k, (t, w) in {
            "assessment_responses": ("assessment_responses r join assessment_instances i on i.id=r.assessment_instance_id", f"i.session_id='{sid}'"),
            "paas_responses": ("paas_responses", f"session_id='{sid}'"), "messages": ("messages m join attempts a on a.id=m.attempt_id", f"a.session_id='{sid}'")}.items()}
        check("learner records persisted (one assessment response, one effort rating, tutor messages)", counts["assessment_responses"] == "1" and counts["paas_responses"] == "1" and int(counts["messages"]) >= 20, str(counts))
        bad = psql(a.db_container, f"select count(*) from llm_calls where session_id='{sid}' and status <> 'SUCCEEDED'")[0][0]
        check("every model/stub call succeeded; no technical hold", bad == "0", f"non-succeeded calls: {bad}")
        check("no browser console/page errors", not errors, str(errors[:2]))
        ctx.close()
        # ---- a V4 + C2_BANK_V2 pin through the operator console
        ctx = browser.new_context(viewport={"width": 1280, "height": 900}); page = ctx.new_page()
        page.goto(a.base + "/internal/master")
        page.check("input[name=teaching_version][value=V4]"); page.check("input[name=assessment_bank][value=C2_BANK_V2]")
        page.check("input[name=section][value=C2]"); page.check("input[name=pedagogy][value=P3]"); page.check("input[name=mode][value=teaching]")
        check("console shows the EXPERIMENTAL configuration in words", "EXPERIMENTAL" in page.inner_text("[data-config-summary]"), page.inner_text("[data-config-summary]")[:90])
        page.click("button:has-text('Launch')"); page.wait_for_url("**/session"); page.wait_for_load_state("networkidle")
        sid2 = psql(a.db_container, "select id from sessions order by created_at desc limit 1")[0][0]
        pin = psql(a.db_container, f"select runtime_config_snapshot->'research_selection'->>'configuration_id' from sessions where id='{sid2}'")[0][0]
        check("second session is pinned to configuration D (V4 + C2_BANK_V2)", pin == "D" and sid2 != sid, f"pin={pin}")
        ctx.close(); browser.close()
    now = {p: json.loads(http(f"http://127.0.0.1:{p}/version")[1])["build_id"] for p in a.others.split(",") if p}
    check("other sites unchanged (/version build ids)", now == others_before, str(now))
    out = {"checks": checks, "session_id": sid, "second_session_id": sid2}
    (ROOT / "docs/audits/c2/phase4_7/evidence").mkdir(parents=True, exist_ok=True)
    (ROOT / "docs/audits/c2/phase4_7/evidence/parallel_site_verification.json").write_text(json.dumps(out, indent=2))
    return 0 if all(c["status"] == "PASS" for c in checks) else 1


if __name__ == "__main__":
    sys.exit(main())
