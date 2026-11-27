"""Applies the PROPOSED C2-004 change to an in-memory COPY of the contract and verifies it (loader invariants, visual models, fact checker,
independence from other examples).  The real contract file is never written.  Run from the repo root with PYTHONPATH=src."""
import copy, json, re, hashlib
from solo_harness.runtime import parity_grid as pg
from solo_harness.runtime import controlled_executor as ex
from solo_harness.runtime.controlled_executor import contract
C=contract("C2"); FULL=pg.parse_grid(C["fixed_cases"]["C2.4"]["initial_grid"])
NEW=copy.deepcopy(C)
# ---- fixed case
r,c=1,2; rec=pg.flip(FULL,[(r,c)]); chk=pg.check(rec)
case=NEW["fixed_cases"]["C2.3"]["receiver_corruption"]
case.update(changed_position="R2C3",change="0_to_1",received_grid=pg.format_grid(rec),failed_groups=["R2","C3"])
NEW["fixed_cases"]["C2.3"]["localized_position"]="R2C3"
# ---- text replacements (ordered); only C2.3 moves
RULES=[("1110 / 0101 / 1111","1010 / 0111 / 1111"),
 ("row 2, bottom row and columns 1,3,4 pass","row 1, bottom row and columns 1,2,4 pass"),
 ("row 2, the bottom row, and columns 1, 3 and 4 pass","row 1, the bottom row, and columns 1, 2 and 4 pass"),
 ("row 2, the bottom row and columns 1, 3 and 4 pass","row 1, the bottom row and columns 1, 2 and 4 pass"),
 ("row 2, the bottom row, and columns 1, 3 and 4","row 1, the bottom row, and columns 1, 2 and 4"),
 ("failed row 1 and failed column 2","failed row 2 and failed column 3"),
 ("Failed row 1 and column 2 intersect","Failed row 2 and column 3 intersect"),
 ("Row 1 and column 2 fail","Row 2 and column 3 fail"),("row 1 and column 2 fail","row 2 and column 3 fail"),
 ("row 1 and column 2 intersect","row 2 and column 3 intersect"),
 ("R1C2","R2C3")]
changes=[]
for ped,moves in NEW["subsections"]["C2.3"]["moves_by_pedagogy"].items():
    for m in moves:
        for fld in ("exact_delivery","completion_evidence"):
            old=m[fld]; new=old
            for a,b in RULES: new=new.replace(a,b)
            if fld=="completion_evidence":
                new=new.replace("the R2C3 intersection","the intersection cell").replace("reversing R2C3","reversing the located cell")
            if new!=old: m[fld]=new; changes.append((m["id"],fld,old,new))
# make the M01 'new transmission' framing explicit (P1/P3); P2-M01 asks about groups in general
for ped in ("P1","P3"):
    m=NEW["subsections"]["C2.3"]["moves_by_pedagogy"][ped][0]; old=m["exact_delivery"]
    if ped=="P1": new=old.replace("Assume exactly one transmitted cell has flipped;","Consider a NEW transmission of this grid in which exactly one transmitted cell flips;")
    else: new=old.replace("Compare 1010 / 0101 / 1111 with","Compare the valid grid 1010 / 0101 / 1111 with")
    if new!=old: m["exact_delivery"]=new; changes.append((m["id"],"exact_delivery",old,new))
json.dump({"changes":changes,"count":len(changes)},open("proposal_changes.json","w"),indent=1,ensure_ascii=False)
print("fields changed:",len(changes),"| moves:",sorted({c[0] for c in changes}))
# ---- verification against the in-memory copy
ex.contract.cache_clear() if hasattr(ex.contract,"cache_clear") else None
orig=ex.contract
ex.contract=lambda s: NEW if s=="C2" else orig(s)
from solo_harness.runtime import controlled_c2_visuals as v
from solo_harness.runtime import c2_fact_check as fc
v._facts.cache_clear(); fc._scenarios.cache_clear()
print("grid:",pg.format_grid(rec),"| failed:",chk["failed_rows"],chk["failed_cols"],"| row ones",chk["row_ones"],"col ones",chk["col_ones"])
print("locate:",pg.label(pg.locate_single(rec)),"| corrected==valid:",pg.correct(rec,(1,2))==FULL)
bad=[]
for ped,moves in NEW["subsections"]["C2.3"]["moves_by_pedagogy"].items():
    for m in moves:
        for fld in ("exact_delivery",):
            r_=fc.check_text("C2.3",m[fld])
            if r_.flagged: bad.append((m["id"],r_.violations))
print("fact-check of proposed C2.3 authored text: flagged =",bad or "none","| covered moves:",sum(1 for ped,moves in NEW["subsections"]["C2.3"]["moves_by_pedagogy"].items() for m in moves if fc.check_text("C2.3",m["exact_delivery"]).covered))
left=[m["id"] for ped,moves in NEW["subsections"]["C2.3"]["moves_by_pedagogy"].items() for m in moves if "R1C2" in m["exact_delivery"] or "R1C2" in m["completion_evidence"]]
print("C2.3 fields still naming R1C2:",left or "none")
# builder against the new example, all moves both stages
n=0
for sid,cell in NEW["subsections"].items():
    for ped,moves in cell["moves_by_pedagogy"].items():
        for m in moves:
            for st in ("prompt","complete"): v.build(m["id"],st); n+=1
print("visual models built against the proposed contract:",n)
# the loader's own validation, on the copy
refs_ok=all(set(m["required_content_refs"])<=set(cell["content_reference_legend"]) for cell in NEW["subsections"].values() for t in cell["moves_by_pedagogy"].values() for m in t)
print("loader invariants (60 moves, ids, refs):",len([m for cell in NEW['subsections'].values() for t in cell['moves_by_pedagogy'].values() for m in t])==60 and refs_ok)
# hash change
def h(d): return hashlib.sha256(json.dumps(d,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()
print("contract sha256 old:",h(C)[:16],"-> new:",h(NEW)[:16])
# independence from other examples
old=C["fixed_cases"]["C2.2"]["receiver_corruption"]
print("vs C2.2 example: cell",old["changed_position"],"->R2C3 | failed",old["failed_groups"],"vs",["R2","C3"],"| shared failed groups:",set(old["failed_groups"])&{"R2","C3"} or "none")
print("C2.4 flipped cells:",sorted({p for cs in C["fixed_cases"]["C2.4"]["two_bit_cases"] for p in cs["flipped_positions"]}),"| R2C3 among them:", "R2C3" in {p for cs in C["fixed_cases"]["C2.4"]["two_bit_cases"] for p in cs["flipped_positions"]})
# uniqueness of the proposed single-flip syndrome and alternatives considered
alts={}
for lab in ("R1C1","R1C3","R2C1","R2C2","R2C3","R2C4","R3C3"):
    rr,cc=int(lab[1])-1,int(lab[3])-1; rc=pg.flip(FULL,[(rr,cc)]); k=pg.check(rc)
    fg=[f"R{i+1}" for i in k["failed_rows"]]+[f"C{j+1}" for j in k["failed_cols"]]
    alts[lab]=(FULL[rr][cc],rc[rr][cc],fg,bool(set(fg)&{"R1","C2"}),lab in {p for cs in C["fixed_cases"]["C2.4"]["two_bit_cases"] for p in cs["flipped_positions"]})
for lab,(a,b,fg,shares,inc24) in alts.items(): print(f"  option {lab}: {a}->{b} failed {fg} | shares a failed group with C2.2 example: {shares} | used in C2.4 cases: {inc24}")
