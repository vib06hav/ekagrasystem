#!/usr/bin/env python3
"""Start an ISOLATED, throwaway copy of the app whose Tutor is the SCRIPTED authored-text Tutor, for beginner-readability sessions.

It reuses the e2e harness (same safety model): loopback-only disposable PostgreSQL database that is dropped on exit, minimal explicit environment (no .env,
no inherited secrets), research-version selection enabled ONLY inside this throwaway process, a stub provider that accepts only a dummy key.  It never touches
the Docker 18090 service, makes no provider call and handles no real credential.

  EKAGRA_E2E_PG_ADMIN_URL=postgresql+psycopg://<user>@127.0.0.1:<port>/postgres \\
  PYTHONPATH=src:tests python tools/research/run_scripted_walkthrough_server.py
  -> prints the URL.  Open <url>/internal/master, choose a configuration/pedagogy, Launch, hand the browser to the participant.  Ctrl-C stops everything.
Requires a local throwaway PostgreSQL you start yourself (e.g. initdb + pg_ctl on a spare port) and a built virtualenv with the project dependencies.
"""
import os, signal, sys, tempfile, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests"), str(ROOT / "tests" / "e2e_c2"), str(ROOT / "tools" / "research")]


class _TmpFactory:
    def __init__(self, base):
        self.base, self.n = Path(base), 0

    def mktemp(self, name):
        self.n += 1
        path = self.base / f"{name}{self.n}"
        path.mkdir(parents=True)
        return path


def main():
    if not os.environ.get("EKAGRA_E2E_PG_ADMIN_URL"):
        print("set EKAGRA_E2E_PG_ADMIN_URL to the loopback admin URL of a throwaway PostgreSQL (see the module docstring)", file=sys.stderr)
        return 2
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))     # `kill <pid>` and Ctrl-C both clean up (background jobs ignore SIGINT)
    import conftest as harness                       # tests/e2e_c2/conftest.py: plain generator _live_app is reused, pytest fixtures are not
    import c2_scripted_tutor_stub as scripted
    with tempfile.TemporaryDirectory() as tmp:
        gen = harness._live_app(_TmpFactory(tmp), lambda: scripted.make_stub().start())
        live = next(gen)
        print(f"\nISOLATED scripted-Tutor app: {live.base_url}\n  launcher: {live.base_url}/internal/master\n  database: disposable ({live.db_name}), dropped on exit\n  Ctrl-C to stop.", flush=True)
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        finally:
            gen.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
