"""Deterministic local stand-in for the AI provider for the C2 live-session tests (OpenAI-compatible /chat/completions).

It listens on an ephemeral 127.0.0.1 port; the app under test is pointed at it with a dummy key this stub verifies, so nothing can reach a
real provider.  Replies are scripted from the REAL prompt the app built (active move, hint policy, contract hash) - this exercises session
orchestration, version resolution, prompt construction, rendering and persistence, NOT tutoring quality or real-model behaviour."""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

API_KEY = "e2e-c2-stub-not-a-secret"
START, END = "[ACTIVE_MOVE_CONTEXT]", "[OUTPUT_SCHEMA]"


class StubC2:
    def __init__(self) -> None:
        self.requests: list[dict] = []
        self.rejected_auth = 0
        self.seen_contract_hashes: set[str] = set()
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self._server.server_address[1]}"

    def start(self) -> "StubC2":
        self._thread.start()
        return self

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()

    def tutor_payload(self, system: str) -> dict:
        ctx = json.loads(system.split(START, 1)[1].split(END, 1)[0])
        move = ctx["active_move"]["id"]
        tag = f"[stub] {move} contract={ctx.get('source_contract_sha256', '?')[:8]}"
        self.seen_contract_hashes.add(ctx.get("source_contract_sha256", "?"))
        hint = (ctx.get("hint_policy") or {}).get("permitted_hint")
        if ctx.get("response_mode") == "DOUBT":
            return {"learner_message": f"{tag} clarification.", "ready_for_judge": True}
        if ctx.get("first_guided_question_turn"):
            return {"learner_message": f"{tag} QUESTION: {ctx['active_move']['guided_question']}", "ready_for_judge": False}
        if hint:
            return {"learner_message": f"{tag} HINT{hint['level']}: {hint['text']}", "ready_for_judge": False}
        return {"learner_message": f"{tag} EXPLANATION complete.", "ready_for_judge": True}

    def _handler(self):
        stub = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _send(self, code: int, body: dict) -> None:
                data = json.dumps(body).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                if self.headers.get("Authorization") != f"Bearer {API_KEY}":
                    stub.rejected_auth += 1
                    return self._send(401, {"error": "unexpected credentials"})
                schema = body["response_format"]["json_schema"]["name"]
                stub.requests.append({"schema": schema})
                system = body["messages"][0]["content"]
                if schema == "V051TutorOutput":
                    payload = stub.tutor_payload(system)
                elif schema == "ConversationJudgeOutput":
                    payload = {"decision": "ADVANCE", "guidance": "Move delivered accurately."}
                else:                                                   # the assessment Judge (subjective score)
                    payload = {"subjective_points": 1, "reason": "Scripted evidence matches the minimum rubric anchor."}
                self._send(200, {"choices": [{"message": {"parsed": payload}, "finish_reason": "stop"}], "usage": {}})

        return Handler
