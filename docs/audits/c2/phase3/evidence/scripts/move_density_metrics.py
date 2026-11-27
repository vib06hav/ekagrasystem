"""Reproduces evidence/move_metrics.json: objective density metrics for all 60 C2 moves (composite = mean z-score of six text measures)."""
import json, re, statistics as st
from solo_harness.runtime.controlled_executor import contract
C = contract("C2")
TERMS = ["detect", "locali", "correct", "limitation", "even-flip", "odd", "parity", "checking", "corner", "intersection", "complete", "exactly-one",
         "guarantee", "unique", "assumption", "single parity", "two-dimensional", "row-parity", "column-parity", "transmitted"]
rows = []
for sid, cell in C["subsections"].items():
    for ped, moves in cell["moves_by_pedagogy"].items():
        for m in moves:
            t = m["exact_delivery"]
            rows.append(dict(id=m["id"], ped=ped, idx=int(m["id"][-2:]), words=len(t.split()),
                             sents=len([s for s in re.split(r"(?<=[.?!])\s+", t) if len(s) > 3]), refs=len(m["required_content_refs"]),
                             numbers=len(set(re.findall(r"\b[01]{3,6}\b", t))) + len(set(re.findall(r"\bR\d?C\d\b|\bR\d\b|\bC\d\b", t))),
                             terms=sum(1 for x in TERMS if x in t.lower()),
                             claims=len(re.findall(r"\b(?:fails?|passes?|pass|FAIL|PASS|detect\w*|locat\w*|correct\w*|identif\w*)\b", t))))
for k in ("words", "sents", "refs", "numbers", "terms", "claims"):
    vals = [r[k] for r in rows]; mu, sd = st.mean(vals), st.pstdev(vals) or 1
    for r in rows: r.setdefault("z", []).append((r[k] - mu) / sd)
for r in rows: r["load"] = round(sum(r.pop("z")) / 6, 2)
rows.sort(key=lambda r: -r["load"])
print(json.dumps(rows[:10], indent=1))
