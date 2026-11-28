#!/usr/bin/env python3
"""Run the leakage set + the authored-hint legitimacy sweep (no provider).  PYTHONPATH=src python tools/research/c2_leakage_audit.py --out <dir>"""
import argparse, collections, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from c2_leakage_set import CASES  # noqa: E402
from c2_claim_eval import evidence_for, CID  # noqa: E402
from solo_harness.runtime import tutor_claims as t  # noqa: E402
from solo_harness.runtime.controlled_executor import contract  # noqa: E402


def run_cases():
    rows = []
    for cid, typ, move, mode, text, label in CASES:
        claims, d = t.validate_text(text, evidence_for(move, mode))
        rows.append({"id": cid, "type": typ, "move": move, "mode": mode, "text": text, "label": label, "blocked": d.action == t.CORRECT,
                     "blocking": [[c.attribute, c.verdict] for c in d.blocking]})
    return rows


def authored_sweep():
    """Every authored P2 question stem, every hint-ladder level and authored hint must be deliverable at its stage (legitimate teaching is never leakage)."""
    out, blocked = 0, []
    for sub, cell in contract("C2", CID)["subsections"].items():
        for mv in cell["moves_by_pedagogy"]["P2"]:
            if mv["learner_response_policy"] != "guided":
                continue
            q = re.search(r"Ask(?: ONCE)?\s*:\s*[“\"']?(.*?)[”\"']?\s*(?=Hint|Follow through|Fallback|$)", mv["exact_delivery"], re.S).group(1)
            h = re.search(r"Hint[^:]*:\s*[“\"']?(.*?)[”\"']?\s*(?=Follow|Fallback|$)", mv["exact_delivery"], re.S)
            items = [("question", 0, q)] + [("hint", 1, l["text"]) for l in mv["hint_ladder"]["levels"]] + ([("hint", 1, h.group(1))] if h else [])
            for kind, replies, text in items:
                ev = t.build_evidence(CID, mv["id"], replies=replies, ready_for_judge=False)
                _, d = t.validate_text(text, ev)
                out += 1
                if d.action != t.DELIVER:
                    blocked.append({"move": mv["id"], "kind": kind, "text": text[:100], "blocking": [[c.attribute, c.verdict] for c in d.blocking]})
    withheld = []
    for sub, cell in contract("C2", CID)["subsections"].items():
        for mv in cell["moves_by_pedagogy"]["P2"]:
            w = ((mv.get("hint_ladder") or {}).get("withheld_authored_hint") or {}).get("text")
            if w:
                _, d = t.validate_text(w, t.build_evidence(CID, mv["id"], replies=1, ready_for_judge=False))
                withheld.append({"move": mv["id"], "text": w[:90], "blocked": d.action == t.CORRECT})
    return {"authored_texts_checked": out, "authored_blocked": blocked, "withheld_authored_hints": withheld}


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    rows = run_cases()
    by_type = collections.defaultdict(lambda: collections.Counter())
    for r in rows:
        by_type[r["type"]][("LEAK_blocked" if r["blocked"] else "LEAK_missed") if r["label"] == "LEAK" else ("LEGIT_blocked" if r["blocked"] else "LEGIT_ok")] += 1
    rep = {"cases": rows, "by_type": {k: dict(v) for k, v in sorted(by_type.items())}, "sweep": authored_sweep(),
           "leaks_missed": [r["id"] for r in rows if r["label"] == "LEAK" and not r["blocked"]],
           "legit_blocked": [r["id"] for r in rows if r["label"] == "LEGIT" and r["blocked"]]}
    (out / "leakage_audit.json").write_text(json.dumps(rep, indent=2))
    print(json.dumps({k: rep[k] for k in ("by_type", "leaks_missed", "legit_blocked")}, indent=1), "authored_blocked=", len(rep["sweep"]["authored_blocked"]))
    return 0 if not rep["legit_blocked"] and not rep["sweep"]["authored_blocked"] else 1


if __name__ == "__main__":
    sys.exit(main())
