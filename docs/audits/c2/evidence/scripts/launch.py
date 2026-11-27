"""Audit-only launcher: disposable DB + local stub provider + the console-branch app in APP_ENV=development. No external calls."""
import os, subprocess, sys, time, urllib.request, tempfile, socket
from pathlib import Path
CONSOLE = Path("/Users/arghjain/Desktop/ILGC MAIN PROJECT/Code/ekagra-c1-console")
sys.path.insert(0, "/Users/arghjain/Desktop/ILGC MAIN PROJECT/Code/ekagra-c1-phase4/tests/e2e")
from c1_e2e_support.safety import build_app_env
from c1_e2e_support.stub_provider import API_KEY, StubProvider
import psycopg
ADMIN = "postgresql://%s@127.0.0.1:54329/postgres" % "ekagra_test"
db = "c2audit_%d" % int(time.time())
with psycopg.connect(ADMIN, autocommit=True) as c: c.execute(f'CREATE DATABASE "{db}"')
stub = StubProvider().start()
work = Path(tempfile.mkdtemp(prefix="c2audit-"))
(work/"alembic.ini").symlink_to(CONSOLE/"alembic.ini"); (work/"migrations").symlink_to(CONSOLE/"migrations"); (work/"research").mkdir()
port = int(sys.argv[1]) if len(sys.argv) > 1 else 8790
env = build_app_env(path=os.environ["PATH"], src=str(CONSOLE/"src"), workdir=str(work),
    database_url=f"postgresql+psycopg://ekagra_test@127.0.0.1:54329/{db}", study_dir=str(CONSOLE/"studies/networks_error_detection_parity_f1/v0.5"),
    internal_token="audit-token-not-a-secret", research_dir=str(work/"research"), provider_url=stub.base_url, provider_key=API_KEY, port=port)
env["APP_ENV"] = "development"
log = open(work/"app.log", "w")
proc = subprocess.Popen([sys.executable, "-m", "solo_harness"], cwd=work, env=env, stdout=log, stderr=subprocess.STDOUT)
for _ in range(240):
    try:
        if urllib.request.urlopen(f"http://127.0.0.1:{port}/health/ready", timeout=2).status == 200: break
    except Exception: time.sleep(0.5)
print(f"READY http://127.0.0.1:{port} db={db} stub={stub.base_url} log={work/'app.log'}", flush=True)
try: proc.wait()
finally: proc.terminate(); stub.stop()
