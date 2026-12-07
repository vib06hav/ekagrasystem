"""Deterministic local stand-in for the AI provider (OpenAI-compatible /chat/completions).

It runs in-process on an ephemeral 127.0.0.1 port. The app under test is pointed at it explicitly, with a dummy API key that this
stub verifies, so no request can reach an external provider. Replies are scripted from the real prompt (move id, response mode,
whether the learner has answered) - this exercises the UI, backend and database, NOT tutoring quality.

Modes (set from the test, thread-safe enough for a single sequential browser):
    tutor: "ok" | "fail500" (transport error, retried by the app then FAILED) | "malformed" (schema-invalid JSON)
    judge: "advance" | "continue" (always asks for a repair)
    subjective_points: the score the blind assessment Judge returns (0, 1, 2, or None meaning "cannot score")
"""
from __future__ import annotations

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

API_KEY = "e2e-stub-not-a-secret"
TUTOR_MARKER = "[CONTROLLED_C1_CURRENT_TUTOR_CONTEXT_V3]\n"
_MOVE = re.compile(r"C[1-4]\.\d-P[123]-M\d\d")


class StubProvider:
    def __init__(self) -> None:
        self.tutor = "ok"
        self.judge = "advance"
        self.subjective_points = 2              # score the assessment Judge returns (0, 1, 2, or None = "cannot score")
        self.requests: list[dict] = []          # every request the stub served, for "only the stub was contacted" assertions
        self.rejected_auth = 0
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self._server.server_address[1]}"

    def start(self) -> "StubProvider":
        self._thread.start()
        return self

    def stop(self) -> None:
        self._server.shutdown()
        self._server.server_close()

    def reset(self) -> None:
        self.tutor, self.judge, self.subjective_points = "ok", "advance", 2

    def count(self, schema: str) -> int:
        return sum(1 for r in self.requests if r["schema"] == schema)

    # -- scripted replies -------------------------------------------------------------------------------------------
    @staticmethod
    def tutor_payload(system: str) -> dict:
        move, mode, guided, answered, fact = (_MOVE.findall(system) or ["?"])[0], "MOVE", False, False, None
        if TUTOR_MARKER in system:
            try:
                data = json.JSONDecoder().raw_decode(system.split(TUTOR_MARKER, 1)[1])[0]
                move, mode = data["active_move"]["id"], data.get("response_mode", "MOVE")
                answered = any(m["role"] == "LEARNER" for m in data.get("current_move_dialogue_only", []))
                guided = data["active_move"].get("response_policy") == "guided"      # P2: M02-M04 guided; M01/M05 explain
                fact = data.get("verified_learner_reply_fact_check")
            except (ValueError, KeyError, IndexError):
                pass
        if mode == "DOUBT":
            return {"learner_message": f"[stub] Good question - a short clarification for {move}.", "ready_for_judge": True}
        if guided and not answered:
            return {"learner_message": f"[stub] Question for {move}: what do you think happens here?", "ready_for_judge": False}
        note = "" if not fact else (" Your sequence matches." if fact.get("matches") else f" Your sequence {fact.get('submitted')} does not match.")
        return {"learner_message": f"[stub] Complete explanation for {move}.{note}", "ready_for_judge": True}

    def _handler(self):
        stub = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):          # keep test output quiet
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
                    stub.rejected_auth += 1                       # the app was not using the test configuration
                    return self._send(401, {"error": "unexpected credentials"})
                schema = body["response_format"]["json_schema"]["name"]
                stub.requests.append({"schema": schema, "path": self.path})
                system = body["messages"][0]["content"]
                if schema == "V051TutorOutput":
                    if stub.tutor == "fail500":
                        return self._send(500, {"error": "stub injected failure"})
                    payload = {"unexpected": True} if stub.tutor == "malformed" else stub.tutor_payload(system)
                elif schema == "ConversationJudgeOutput":
                    decision = "CONTINUE" if stub.judge == "continue" else "ADVANCE"
                    payload = {"decision": decision, "guidance": "Please add the missing relationship." if decision == "CONTINUE"
                               else "Move delivered accurately."}
                elif schema == "V05SubjectiveJudgment":          # blind assessment Judge for the subjective response
                    payload = {"subjective_points": stub.subjective_points,
                               "reason": "Stub score for the subjective response." if stub.subjective_points is not None
                               else "Stub cannot score this response."}
                else:
                    return self._send(400, {"error": f"stub has no script for {schema}"})
                self._send(200, {"choices": [{"message": {"parsed": payload}, "finish_reason": "stop"}], "usage": {}})

        return Handler
