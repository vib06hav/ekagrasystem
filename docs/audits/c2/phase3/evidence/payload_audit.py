import json,re
from solo_harness.runtime import c2_answer_isolation as iso
from solo_harness.runtime.controlled_executor import contract, instance
from solo_harness.runtime.controlled_unified_prompts import tutor_prompt
from solo_harness.runtime import controlled_c2_visuals as c2v
V3="EKAGRAAI_CONTROLLED_C2_V3"
raw={m["id"]:m for cell in contract("C2",V3)["subsections"].values() for t in cell["moves_by_pedagogy"].values() for m in t}
def ctx(mid,replied=False):
    m={**{k:x for k,x in raw[mid].items() if k!="exact_delivery"},"contract_id":V3}
    d=[{"id":"1","role":"TUTOR","content":"q","instructional_trace":{"pilot_move_id":mid,"pilot_response_mode":"MOVE"}},{"id":"2","role":"LEARNER","content":"a","instructional_trace":None}] if replied else []
    p=tutor_prompt(None,{},d,None,instance(mid.split("-")[0],"P2",V3),m,int(mid[-2:])-1)
    return p,json.loads(p.split("[ACTIVE_MOVE_CONTEXT]")[1].split("[OUTPUT_SCHEMA]")[0])
def leaves(n,acc):
    if isinstance(n,dict):
        for x in n.values(): leaves(x,acc)
    elif isinstance(n,list):
        for x in n: leaves(x,acc)
    else: acc.append(str(n))
    return acc
def at(full,path):
    vals=[full]
    for part in path.split("."):
        nxt=[]
        for n in vals:
            if part=="*": nxt+= n if isinstance(n,list) else list(n.values()) if isinstance(n,dict) else []
            elif isinstance(n,dict) and part in n: nxt.append(n[part])
        vals=nxt
    return vals
out={}
for mid in sorted(i for i in raw if "-P2-" in i):
    p,c=ctx(mid); _,full=ctx(mid,True)
    q=c["active_move"]["guided_question"]
    rest=json.dumps({**c,"active_move":{k:v for k,v in c["active_move"].items() if k!="guided_question"}},ensure_ascii=False)
    issues=[]
    for path in iso.withheld_paths(mid):
        for v in at(full["verified_facts_for_active_move_only"],path):
            for leaf in leaves(v,[]):
                if len(leaf)>=3 and leaf not in q and leaf in rest: issues.append(f"answer leaf {leaf!r} from {path} present")
    # coordinates not in question
    for coord in set(re.findall(r"R\dC\d",rest)):
        if coord not in q: issues.append(f"coordinate {coord} present (not in question)")
    # authored answer text (completion_evidence / source) not present
    ce=raw[mid]["completion_evidence"]
    if ce in rest: issues.append("authored completion_evidence present")
    # visual
    vis=c2v.build(mid,"prompt",V3) if hasattr(c2v,"build") else None
    vj=json.dumps(vis,ensure_ascii=False) if vis else ""
    for flag in ("is-located","is-changed","is-corrected","\"notes\": [\"","located","corrected"):
        pass
    out[mid]={"issues":issues,"visual_json_len":len(vj),"objectives":c["active_move"]["required_concepts"],"facts":c["verified_facts_for_active_move_only"],"question":q,"vis":vis}
for mid,o in out.items(): print(mid,"ISSUES:",o["issues"] or "none")
json.dump(out,open("/tmp/payload_audit.json","w"),default=str,ensure_ascii=False,indent=1)
