import json, re, collections
from solo_harness.runtime.controlled_executor import contract
from solo_harness.runtime import controlled_c2_visuals as v
from solo_harness.runtime.c2_fact_check import check_text, NUMBER_WORDS
C=contract("C2"); MOVES=[m for cell in C["subsections"].values() for t in cell["moves_by_pedagogy"].values() for m in t]
WORD={n:w for w,n in NUMBER_WORDS.items() if w not in("no","zero","ten","eleven","twelve")}
def mut_ones(t):
    m=re.search(r"\b(\d+|one|two|three|four|five|six|seven|eight|nine)\s+(1s|ones?)\b",t,re.I)
    if not m: return None
    tok=m.group(1); n=int(tok) if tok.isdigit() else NUMBER_WORDS[tok.lower()]; new=n+1
    rep=str(new) if tok.isdigit() else WORD.get(new,str(new))
    return t[:m.start(1)]+rep+t[m.end(1):]
def mut_cell(t):
    m=re.search(r"(R\dC\d)(\s*(?:\([^)]*\)\s*)?(?:,?\s*(?:both|each))?\s*(?:flips?|flipped|changes?|changed)\b)",t)
    return None if not m else t[:m.start(1)]+"R3C3"+t[m.end(1):]
def mut_groups(t):
    m=re.search(r"\b(Rows?|rows?)\s+(\d)",t)
    # only mutate inside a clause that contains a fail verb
    for clause in re.finditer(r"[^;.]+",t):
        c=clause.group(0)
        if re.search(r"\b(fails?|FAIL)\b",c):
            g=re.search(r"\b([Rr]ows?)\s+(\d)",c)
            if g: return t[:clause.start()+g.start(2)]+"3"+t[clause.start()+g.end(2):]
    return None
MUT={"ones":mut_ones,"cell":mut_cell,"groups":mut_groups}
texts=[]
for m in MOVES:
    texts.append((m["id"].split("-")[0],m["id"],"authored",m["exact_delivery"]))
    for st in ("prompt","complete"):
        for n in v.build(m["id"],st)["notes"]: texts.append((m["id"].split("-")[0],m["id"],"visual-note",n))
fp=[(i,k,r.violations) for s,i,k,t in texts for r in [check_text(s,t)] if r.flagged]
cov=collections.Counter(); tot=collections.Counter()
for s,i,k,t in texts:
    tot[k]+=1; cov[k]+= check_text(s,t).covered
print("texts:",dict(tot),"| false positives on authored/visual text:",len(fp)); [print("  FP",x) for x in fp[:6]]
print("coverage (>=1 checkable claim):",{k:f"{cov[k]}/{tot[k]} ({100*cov[k]//tot[k]}%)" for k in tot})
moves_cov=len({i for s,i,k,t in texts if check_text(s,t).covered})
print("moves with >=1 checkable claim in authored text or visual note:",moves_cov,"/ 60")
for name,fn in MUT.items():
    n=hit=0; miss=[]; attr=attr_hit=0
    for s,i,k,t in texts:
        m=fn(t)
        if m is None or m==t: continue
        n+=1
        orig_has=any(c[0]==name for c in check_text(s,t).checked)       # was the ORIGINAL claim parseable/attributable?
        flagged=check_text(s,m).flagged
        if orig_has: attr+=1; attr_hit+=flagged
        if flagged: hit+=1
        else: miss.append((i,orig_has))
    print(f"mutation '{name}': mutated {n}, detected {hit} ({100*hit//max(n,1)}%) | of those whose original claim was attributable: {attr_hit}/{attr}", "| missed (id, attributable?):",miss[:4])
