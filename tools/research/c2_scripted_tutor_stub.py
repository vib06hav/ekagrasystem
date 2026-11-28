#!/usr/bin/env python3
"""A SCRIPTED, NON-MODEL Tutor for beginner-readability sessions (and zero-cost canaries).

It is the deterministic OpenAI-compatible stub already used by the e2e tests, extended so that the Tutor's learner-visible text is the AUTHORED
specification text of the active move instead of a '[stub]' marker.  No model, no network beyond 127.0.0.1, no real credential (the stub only accepts
the dummy key 'e2e-c2-stub-not-a-secret'; nothing can reach a provider).

  PYTHONPATH=src:. python tools/research/c2_scripted_tutor_stub.py --port 8765
  then start an ISOLATED copy of the app (never the 18090 service) whose provider base URL is http://127.0.0.1:8765 with that dummy key.

What the learner sees:  P1/P3 moves: the authored sentence(s) verbatim.  P2: the authored question; after a reply the authored hint (if the learner is stuck)
or the authored explanation (the Fallback sentence with its leading instruction verb removed).  Doubts get a fixed neutral line.
LIMIT: authored text is terse specification prose, not what a real Tutor writes; readability findings concern content, sequence and visuals only.
"""
import argparse, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

DOUBT_LINE = "That is a fair question. In this scripted walkthrough the facilitator will answer it; please tell them."


LEAD_VERBS = r"(?:Explain that|Clarify that|State that|Show that|Reveal|Identify|Introduce the comparison that|Then show that)"
META_SENTENCE = re.compile(r"^(?:Continue\b|Do not\b|Contrast with\b|Take the points in order\b|Follow through\b|These are instructor-constructed)", re.I)


def explanation_text(mv):
    """Authored explanation for a guided move = its Fallback with specification phrasing removed: leading instruction verbs are dropped and sentences that are
    pure instructions to a tutor ('Continue to the next move...', 'Do not claim...') are omitted.  Lossy by design; see the module LIMIT."""
    text = mv["exact_delivery"]
    fb = text.split("Fallback:")[-1] if "Fallback:" in text else text.split("Follow through:")[-1]
    parts = re.split(r"(?<=[.!?])\s+", fb.strip())
    kept = []
    for sent in parts:
        if META_SENTENCE.match(sent):
            continue
        sent = re.sub(r"^Identify (\S+) as (the .*)$", r"\1 is \2", sent)
        sent = re.sub(r"^Reveal the received grid (.*)$", r"The received grid is \1", sent)
        sent = re.sub(r"^" + LEAD_VERBS + r",?\s+", "", sent)
        kept.append(sent[:1].upper() + sent[1:] if sent else sent)
    return " ".join(kept).strip()


SPEC_RESIDUE = re.compile(r"\b(?:Explain|Reveal|Identify|Contrast|Introduce|Clarify|do not|Do not|Show that|Use \d)", re.I)


def residual_spec_phrasing(mv):
    """Sentences of the scripted P2 explanation that still read like an instruction to a tutor (so a facilitator can pre-check/explain them)."""
    return [x for x in re.split(r"(?<=[.!?])\s+", explanation_text(mv)) if SPEC_RESIDUE.search(x)]


def authored_turn(mv, *, first_guided_question_turn, hint_text, response_mode):
    """(learner_message, ready_for_judge) for one Tutor turn of ``mv``."""
    if response_mode == "DOUBT":
        return DOUBT_LINE, True
    if mv["learner_response_policy"] != "guided":
        return mv["exact_delivery"], True
    if first_guided_question_turn:
        q = re.search(r"Ask(?: ONCE)?\s*:\s*[“\"']?(.*?)[”\"']?\s*(?=Hint|Follow through|Fallback|$)", mv["exact_delivery"], re.S).group(1).strip()
        return q, False
    if hint_text:
        return hint_text, False
    return explanation_text(mv), True


def make_stub():
    from tests.e2e_c2.c2_support.stub_c2 import StubC2, START, END
    from solo_harness.runtime import controlled_executor as ce

    by_hash = {}
    for cid in ce.CONTRACT_FILES["C2"]:
        spec = ce.contract("C2", cid)
        by_hash[ce.contract_sha256(spec)] = {m["id"]: m for c in spec["subsections"].values() for ped in c["moves_by_pedagogy"].values() for m in ped}

    class Scripted(StubC2):
        def tutor_payload(self, system):
            ctx = json.loads(system.split(START, 1)[1].split(END, 1)[0])
            self.seen_contract_hashes.add(ctx.get("source_contract_sha256", "?"))
            move = by_hash[ctx["source_contract_sha256"]][ctx["active_move"]["id"]]
            hint = (ctx.get("hint_policy") or {}).get("permitted_hint")
            text, ready = authored_turn(move, first_guided_question_turn=bool(ctx.get("first_guided_question_turn")), hint_text=(hint or {}).get("text"),
                                        response_mode=ctx.get("response_mode", "MOVE"))
            return {"learner_message": text, "ready_for_judge": ready}
    return Scripted()


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--port", type=int, default=0); a = ap.parse_args(argv)
    from http.server import ThreadingHTTPServer
    stub = make_stub()
    stub._server = ThreadingHTTPServer(("127.0.0.1", a.port), stub._handler())
    print(f"scripted authored-text Tutor on http://127.0.0.1:{stub._server.server_address[1]}  (dummy key only; no provider reachable)  Ctrl-C to stop", flush=True)
    try:
        stub._server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
