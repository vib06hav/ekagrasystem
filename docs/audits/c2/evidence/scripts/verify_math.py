import json, itertools, re
C2=json.load(open("/Users/arghjain/Desktop/ILGC MAIN PROJECT/Code/ekagra-c1-console/src/solo_harness/studies/controlled_c2_contracts.json"))
BANK=json.load(open("/Users/arghjain/Desktop/ILGC MAIN PROJECT/Code/ekagra-c1-console/studies/networks_error_detection_parity_f1/v0.5/11_FIXED_ASSESSMENTS/C2.json"))
bad=[]; ok=0
def chk(cond,msg):
    global ok
    if cond: ok+=1
    else: bad.append(msg)
def flip(g,cells):
    g=[list(r) for r in g]
    for rc in cells:
        r,c=int(rc[1])-1,int(rc[3])-1; g[r][c]="1" if g[r][c]=="0" else "0"
    return ["".join(r) for r in g]
def rows(g): return {f"R{i+1}":("PASS" if r.count("1")%2==0 else "FAIL") for i,r in enumerate(g)}
def cols(g): return {f"C{j+1}":("PASS" if "".join(r[j] for r in g).count("1")%2==0 else "FAIL") for j in range(len(g[0]))}
def failed(g): return [k for k,v in {**rows(g),**cols(g)}.items() if v=="FAIL"]
def valid(g): return not failed(g)
# ---------- teaching C2.1
f=C2["fixed_cases"]["C2.1"]; v=f["initial_valid_complete_transmitted_frame"]
chk(v.count("1")==f["initial_ones_count"]==4 and v==f["payload"]+f["appended_parity_bit"],"C2.1 baseline")
for c in f["cases"]:
    r=list(v)
    for p in c["flipped_positions"]: r[p-1]="1" if r[p-1]=="0" else "0"
    r="".join(r)
    chk(r==c["received_frame"],f"C2.1 {c['name']} frame {r}!={c['received_frame']}")
    chk(r.count("1")==c["ones_count"] and (("PASS" if r.count("1")%2==0 else "FAIL")==c["result"]),f"C2.1 {c['name']} result")
# ---------- teaching C2.2
f=C2["fixed_cases"]["C2.2"]; data=f["data_grid"]
rp=[("0" if r.count("1")%2==0 else "1") for r in data]; chk(rp==f["row_parity_bits"],"C2.2 row parity")
cp=[("0" if "".join(r[j] for r in data).count("1")%2==0 else "1") for j in range(3)]; chk(cp==f["column_parity_bits"],"C2.2 col parity")
corner="0" if (rp.count("1")%2==0) else "1"; chk(corner==f["corner_parity_bit"],"C2.2 corner (via row bits)")
corner2="0" if cp.count("1")%2==0 else "1"; chk(corner==corner2,"C2.2 corner via row bits == via column bits (dual role holds)")
full=[data[0]+rp[0],data[1]+rp[1],"".join(cp)+corner]; chk(full==f["complete_transmitted_grid"] and valid(full),"C2.2 complete grid valid")
for k,v_ in f["complete_rows"].items(): chk(v_["ones"]==v_["bits"].count("1"),f"C2.2 rows {k}")
for k,v_ in f["complete_columns"].items(): chk(v_["ones"]==v_["bits"].count("1"),f"C2.2 cols {k}")
rc=f["receiver_corruption"]; g=flip(full,[rc["changed_position"]]); chk(g==rc["received_grid"] and failed(g)==["R1","C2"],"C2.2 corruption")
# ---------- teaching C2.3 / C2.4
f3=C2["fixed_cases"]["C2.3"]; g=flip(f3["initial_grid"],[f3["receiver_corruption"]["changed_position"]])
chk(g==f3["receiver_corruption"]["received_grid"] and failed(g)==["R1","C2"] and flip(g,[f3["localized_position"]])==f3["corrected_grid"]==f3["initial_grid"],"C2.3 localisation+correction")
f4=C2["fixed_cases"]["C2.4"]
for c in f4["two_bit_cases"]:
    g=flip(f4["initial_grid"],c["flipped_positions"]); fl=failed(g)
    chk([x for x in fl if x[0]=="R"]==c["failed_rows"] and [x for x in fl if x[0]=="C"]==c["failed_columns"],f"C2.4 {c['name']} failed groups {fl}")
# ---------- brute force over the 3x4 grid (12 cells)
cells=[f"R{r}C{c}" for r in (1,2,3) for c in (1,2,3,4)]; base=f4["initial_grid"]
pairs=list(itertools.combinations(cells,2))
undetected=[p for p in pairs if valid(flip(base,p))]; chk(not undetected,"BRUTE: every pair of distinct cells is detected by full 2D parity")
single_miss=all((flip(base,p) and "".join(flip(base,p)).count("1")%2==0) for p in pairs); chk(single_miss,"BRUTE: single overall parity misses every pair")
singles_unique=len({tuple(failed(flip(base,[c]))) for c in cells})==12; chk(singles_unique,"BRUTE: all 12 single flips (incl. check cells) give unique syndromes")
syn={}
for p in pairs: syn.setdefault(tuple(failed(flip(base,p))),[]).append(p)
amb=sum(1 for v_ in syn.values() if len(v_)>1); chk(amb>0,"BRUTE: some 2-flip syndromes are ambiguous (not uniquely correctable)")
pairs_in_ambiguous=sum(len(v_) for v_ in syn.values() if len(v_)>1)
three=[t for t in itertools.combinations(cells,3) if len(failed(flip(base,t)))==2 and sum(1 for x in failed(flip(base,t)) if x[0]=="R")==1]
chk(len(three)>0,"BRUTE: exists a 3-flip pattern giving exactly one failed row + one failed column (so 'one row+one column' does not prove one error)")
# also shape of the three positional cases covers all pairs
def rel(p):
    (r1,c1),(r2,c2)=[(int(x[1]),int(x[3])) for x in p]; return "same_row" if r1==r2 else "same_col" if c1==c2 else "diff"
from collections import Counter; kinds=Counter(rel(p) for p in pairs)
# ---------- assessment bank
for sid,s in BANK["sets"].items():
    for m in s["private"]["mcqs"]:
        o=m["oracle"]; pub=next(q for q in s["public"]["mcqs"] if q["id"]==m["id"])
        corr=next(x for x in pub["options"] if x["id"]==m["correct_option_id"])
        chk(corr["text"]==m["correct_answer"],f"{sid}-{m['id']} key text matches correct option")
        chk(len({x["text"] for x in pub["options"]})==4,f"{sid}-{m['id']} distinct options")
        if m["id"]=="MCQ1":
            fr=o["valid_complete_frame"]; chk(fr.count("1")%2==0 and fr==o["payload"]+("1" if o["payload"].count("1")%2 else "0"),f"{sid} MCQ1 valid frame")
            r=list(fr)
            for p in o["flipped_positions_1_based"]: r[p-1]="1" if r[p-1]=="0" else "0"
            r="".join(r); chk(r==o["received_frame"] and r.count("1")%2==0 and o["result"]=="PASS" and m["correct_option_id"]==next(x["id"] for x in pub["options"] if x["text"].startswith("It passes")),f"{sid} MCQ1 outcome")
        if m["id"]=="MCQ2":
            g=pub["grid"]; chk(g==o["received_grid"],f"{sid} MCQ2 public grid == oracle")
            fl=failed(g); chk(fl==[x for x in o["failed_rows"]]+o["failed_columns"],f"{sid} MCQ2 failed groups {fl}")
            ans=" and ".join(fl); chk(ans==m["correct_answer"],f"{sid} MCQ2 answer text '{ans}' vs '{m['correct_answer']}'")
            chk(valid(flip(g,[o["flipped_position"]])) and flip(g,[o["flipped_position"]])==o["valid_grid"],f"{sid} MCQ2 single flip restores valid grid")
            chk(sum(1 for x in pub["options"] if x["text"]==ans)==1,f"{sid} MCQ2 exactly one option matches")
            # does a different single-cell flip also explain the same failures? (uniqueness)
            alts=[c for c in cells if sorted(failed(flip(o["valid_grid"],[c])))==sorted(fl)]; chk(alts==[o["flipped_position"]],f"{sid} MCQ2 unique cell {alts}")
        if m["id"]=="MCQ3":
            g=flip(o["valid_grid"],o["flipped_positions"]); chk(g==o["received_grid"] and valid(o["valid_grid"]),f"{sid} MCQ3 recompute")
            fl=failed(g); chk([x for x in fl if x[0]=="R"]==o["failed_rows"] and [x for x in fl if x[0]=="C"]==o["failed_columns"],f"{sid} MCQ3 failed {fl}")
    case=s["private"]["subjective_resolved"]["case"]; vg=case["valid_complete_grid"]
    pub_grid=[r.replace(" ","") for r in s["public"]["subjective"]["prompt"].split("\n\n")[1].split("\n")]
    chk(pub_grid==vg and valid(vg),f"{sid} SUB1 public grid == private valid grid & valid")
    for name,c in case["cases"].items():
        g=flip(vg,c["flipped_positions"]); chk(g==c["received_grid"],f"{sid} SUB1 {name} received grid")
        fl=failed(g); chk([x for x in fl if x[0]=="R"]==c["failed_rows"] and [x for x in fl if x[0]=="C"]==c["failed_columns"],f"{sid} SUB1 {name} failed {fl}")
        chk(rel(c["flipped_positions"])=={"same_row":"same_row","same_column":"same_col","different_rows_columns":"diff"}[name],f"{sid} SUB1 {name} relation")
        pr=s["public"]["subjective"]["prompt"]; chk(", ".join(c["flipped_positions"]) in pr,f"{sid} SUB1 {name} listed in prompt")
# overlap with teaching examples
teach_pairs={tuple(c["flipped_positions"]) for c in f4["two_bit_cases"]}
overlaps=[]
for sid,s in BANK["sets"].items():
    o=s["private"]["mcqs"]
    if o[0]["oracle"]["flipped_positions_1_based"]==[2,5] and o[0]["oracle"]["received_frame"]=="111111": overlaps.append(f"{sid} MCQ1 == teaching C2.1 two-flip example (positions 2,5 -> 111111)")
    if tuple(o[2]["oracle"]["flipped_positions"]) in teach_pairs: overlaps.append(f"{sid} MCQ3 flips {o[2]['oracle']['flipped_positions']} == teaching C2.4 case")
    if o[1]["oracle"]["flipped_position"]=="R1C2": overlaps.append(f"{sid} MCQ2 flipped cell {o[1]['oracle']['flipped_position']} == teaching C2.2/C2.3 corruption cell")
    for name,c in s["private"]["subjective_resolved"]["case"]["cases"].items():
        if tuple(c["flipped_positions"]) in teach_pairs: overlaps.append(f"{sid} SUB1 {name} == teaching case {c['flipped_positions']}")
print("CHECKS PASSED:",ok,"| FAILED:",len(bad))
for b in bad: print("  FAIL:",b)
print("pairs:",len(pairs),dict(kinds),"| undetected pairs:",len(undetected),"| distinct 2-flip syndromes:",len(syn),"| ambiguous syndromes:",amb,"| pairs sharing a syndrome:",pairs_in_ambiguous,"of",len(pairs))
print("3-flip patterns showing exactly one failed row + one failed column:",len(three),"e.g.",three[0])
print("OVERLAP WITH TEACHING EXAMPLES:"); [print("  -",o) for o in overlaps]
