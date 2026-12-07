"""Opt-in real-provider support: a loopback proxy in front of the real OpenAI-compatible gateway.

Why a proxy: the app under test is configured with a DUMMY key and this proxy's loopback URL, so the real API key lives only in the
test process's memory (never in the app's environment, logs, screenshots or database). The proxy also
  * enforces a hard budget (calls and cost) so a bug can never run up an unbounded bill,
  * records per-call latency, tokens and the gateway-reported cost,
  * injects realistic provider faults IN FRONT of the real provider (429/5xx, malformed/empty/wrong-schema bodies, slow responses),
    because a real provider cannot be made to fail on demand.
Nothing here ever prints or stores the API key. Provider settings come from an explicit env file or environment variables."""
from __future__ import annotations

import json
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx

PROXY_KEY = "proxy-key-not-a-secret"


def load_provider_config(env_file: str | None = None, environ=None) -> dict:
    """Return {base_url, api_key, tutor_model, judge_model}. Never echoes values; errors name the missing setting only."""
    import os
    environ = environ if environ is not None else os.environ
    values: dict[str, str] = {}
    if env_file:
        for line in Path(env_file).read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                values[k.strip()] = v.strip().strip('"').strip("'")
    pick = lambda *names: next((values.get(n) or environ.get(n) for n in names if values.get(n) or environ.get(n)), None)   # noqa: E731
    cfg = {"base_url": pick("EKAGRA_E2E_REAL_BASE_URL", "AICREDITS_BASE_URL"), "api_key": pick("EKAGRA_E2E_REAL_API_KEY", "AICREDITS_API_KEY"),
           "tutor_model": pick("EKAGRA_E2E_REAL_TUTOR_MODEL", "TUTOR_MODEL"), "judge_model": pick("EKAGRA_E2E_REAL_JUDGE_MODEL", "JUDGE_MODEL")}
    missing = [k for k, v in cfg.items() if not v]
    if missing:
        raise RuntimeError(f"real-provider configuration is incomplete: missing {', '.join(missing)}")
    cfg["base_url"] = cfg["base_url"].rstrip("/")
    return cfg


class RealProviderProxy:
    def __init__(self, base_url: str, api_key: str, *, max_calls: int = 400, max_cost: float = 150.0, upstream_timeout: float = 120.0):
        self._upstream, self._key = base_url, api_key
        self.max_calls, self.max_cost = max_calls, max_cost
        self.calls, self.spent = 0, 0.0                 # spent is in the gateway's reported currency units (INR for the AICredits gateway)
        self.log: list[dict] = []
        self.faults: deque = deque()
        self.budget_exhausted = False
        self.rejected_auth = 0
        self._lock = threading.Lock()
        self._client = httpx.Client(timeout=upstream_timeout)
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self._server.server_address[1]}"

    def start(self):
        self._thread.start()
        return self

    def stop(self):
        self._server.shutdown()
        self._server.server_close()
        self._client.close()

    def inject(self, kind: str, count: int = 1, schema: str | None = None) -> None:
        """Queue `count` faults. kind: http429 | http500 | http503 | malformed | empty | wrong_schema | slow:<seconds> | judge_continue.
        `schema` limits the fault to one response schema (e.g. 'V051TutorOutput'); other requests pass through untouched."""
        for _ in range(count):
            self.faults.append({"kind": kind, "schema": schema})

    def clear_faults(self) -> None:
        self.faults.clear()

    def summary(self) -> dict:
        real = [r for r in self.log if not r["injected"]]
        return {"calls": self.calls, "real_calls": len(real), "injected": len(self.log) - len(real), "spent": round(self.spent, 4),
                "prompt_tokens": sum(r.get("prompt_tokens", 0) for r in real), "completion_tokens": sum(r.get("completion_tokens", 0) for r in real),
                "mean_latency_ms": int(sum(r["latency_ms"] for r in real) / max(1, len(real))), "budget_exhausted": self.budget_exhausted}

    def _handler(self):
        proxy = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _send(self, code, body, raw=False):
                data = body if raw else json.dumps(body).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                if self.headers.get("Authorization") != f"Bearer {PROXY_KEY}":
                    proxy.rejected_auth += 1
                    return self._send(401, {"error": "unexpected credentials"})
                schema = body.get("response_format", {}).get("json_schema", {}).get("name", "?")
                with proxy._lock:
                    if proxy.calls >= proxy.max_calls or proxy.spent >= proxy.max_cost:
                        proxy.budget_exhausted = True
                        return self._send(402, {"error": "test budget exhausted (harness safety stop)"})   # 402 is not retried by the app
                    fault = None
                    if proxy.faults and proxy.faults[0]["schema"] in (None, schema):
                        fault = proxy.faults.popleft()
                    proxy.calls += 1
                    number = proxy.calls
                entry = {"n": number, "schema": schema, "model": body.get("model"), "injected": bool(fault), "fault": fault and fault["kind"],
                         "started": time.time()}
                try:
                    if fault:
                        kind = fault["kind"]
                        if kind.startswith("slow:"):
                            time.sleep(float(kind.split(":")[1]))
                        elif kind in ("http429", "http500", "http503"):
                            entry.update(status=int(kind[4:]), latency_ms=0)
                            proxy.log.append(entry)
                            return self._send(int(kind[4:]), {"error": f"injected {kind}"})
                        elif kind == "judge_continue":                       # a well-formed Judge reply asking for a repair (synthetic)
                            content = json.dumps({"decision": "CONTINUE", "guidance": "Please add the missing relationship."})
                            entry.update(status=200, latency_ms=0)
                            proxy.log.append(entry)
                            return self._send(200, {"choices": [{"message": {"content": content}, "finish_reason": "stop"}], "usage": {}})
                        else:
                            content = {"malformed": '{"learner_message": "This reply is cut off mid-', "empty": "", "wrong_schema": '{"unexpected": true}'}[kind]
                            entry.update(status=200, latency_ms=0)
                            proxy.log.append(entry)
                            return self._send(200, {"choices": [{"message": {"content": content}, "finish_reason": "stop"}], "usage": {}})
                    t = time.perf_counter()
                    response = proxy._client.post(proxy._upstream + "/chat/completions", json=body,
                                                  headers={"Authorization": "Bearer " + proxy._key, "Content-Type": "application/json"})
                    entry["latency_ms"] = int((time.perf_counter() - t) * 1000)
                    entry["status"] = response.status_code
                    try:
                        usage = response.json().get("usage") or {}
                        entry.update(prompt_tokens=usage.get("prompt_tokens", 0), completion_tokens=usage.get("completion_tokens", 0), cost=usage.get("cost") or 0)
                        with proxy._lock:
                            proxy.spent += float(usage.get("cost") or 0)
                    except ValueError:
                        pass
                    proxy.log.append(entry)
                    self._send(response.status_code, response.content, raw=True)
                except httpx.HTTPError as exc:
                    entry.update(status=599, latency_ms=0, error=type(exc).__name__)
                    proxy.log.append(entry)
                    self._send(502, {"error": "upstream unreachable"})

        return Handler
