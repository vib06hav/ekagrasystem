"""Matched, frozen-request Conversation Judge sensitivity benchmark.
Run from application root. No app modifications, Tutor calls, or database writes.
The companion JSON supplies provisional human-reviewable labels; only its
request_body is submitted. Default reasoning omits the reasoning override.
"""
from __future__ import annotations
import argparse, asyncio, copy, csv, hashlib, json, os, random, statistics, time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
import httpx
from dotenv import dotenv_values

URL = 'https://openrouter.ai/api/v1/chat/completions'
LEVELS = ('low', 'default')
DECISIONS = {'ADVANCE','CONTINUE','HOLD'}

def now(): return datetime.now(timezone.utc).isoformat()
def canonical(x): return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'))
def digest(x): return hashlib.sha256(canonical(x).encode()).hexdigest()
def save_json(path,data):
    tmp=path.with_suffix(path.suffix+'.tmp'); tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8'); tmp.replace(path)
def save_csv(path,rows,fields):
    tmp=path.with_suffix(path.suffix+'.tmp')
    with tmp.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore'); w.writeheader(); w.writerows(rows)
    tmp.replace(path)
def load_cases(path):
    raw=path.read_bytes(); data=json.loads(raw.decode('utf-8-sig')); cases=data['cases']; ids=set(); pairs=defaultdict(list)
    if data.get('schema_version')!=1 or not cases: raise ValueError('Unsupported or empty case bank')
    for c in cases:
        if c['case_id'] in ids or c['expected_decision'] not in {'ADVANCE','CONTINUE'}: raise ValueError('Duplicate case or invalid oracle')
        ids.add(c['case_id']); pairs[c['pair_id']].append(c)
        body=c['request_body']; schema=body['response_format']['json_schema']
        if schema['name']!='ConversationJudgeOutput' or not schema['strict'] or set(schema['schema']['properties'])!={'decision','guidance'}: raise ValueError('Unexpected judge schema')
        if set(schema['schema']['properties']['decision']['enum'])!=DECISIONS: raise ValueError('Unexpected decision enum')
        if body.get('temperature')!=0.0 or 'reasoning' in body or 'reasoning_effort' in body: raise ValueError('Unexpected frozen configuration')
        if not body['messages'] or not all(isinstance(x['content'],str) for x in body['messages']): raise ValueError('Missing prompt')
    for pid,p in pairs.items():
        if len(p)!=2 or {c['expected_decision'] for c in p}!={'ADVANCE','CONTINUE'} or len({(c['move'],c['review_mode'],c['tier']) for c in p})!=1: raise ValueError(f'Unbalanced pair {pid}')
    return cases,hashlib.sha256(raw).hexdigest(),data['source_hashes']
def schedule(cases,repeats,seed):
    # Shuffle cases; counterbalance which reasoning arm runs first within each
    # repeat. Same case, same repeat = paired comparison. No parallel traffic.
    rng=random.Random(seed); queue=[]
    for rep in range(1,repeats+1):
        shuffled=list(cases); rng.shuffle(shuffled)
        for k,c in enumerate(shuffled):
            levels=LEVELS if (k+rep)%2 else tuple(reversed(LEVELS))
            queue.extend((c,rep,l) for l in levels)
    return queue
def request_for(case,level):
    body=copy.deepcopy(case['request_body'])
    if level=='low': body['reasoning']={'effort':'low'}
    return body
def validate_output(value):
    if not isinstance(value,dict) or set(value)!={'decision','guidance'} or value['decision'] not in DECISIONS or not isinstance(value['guidance'],str) or not 1<=len(value['guidance'])<=4000: raise ValueError('Invalid ConversationJudgeOutput')
    return value

def pct(n,d): return round(n/d,6) if d else None
def quantile(vals,q):
    if not vals:return None
    s=sorted(vals); p=(len(s)-1)*q; a=int(p); b=min(a+1,len(s)-1); return round(s[a]+(s[b]-s[a])*(p-a),3)
def aggregate(rows):
    ok=[r for r in rows if r['status']=='success']; bad=[r for r in ok if r['expected_decision']=='CONTINUE']; good=[r for r in ok if r['expected_decision']=='ADVANCE']; hits=sum(r['decision']=='CONTINUE' for r in bad); false_a=sum(r['decision']=='ADVANCE' for r in bad); true_a=sum(r['decision']=='ADVANCE' for r in good); false_c=sum(r['decision']=='CONTINUE' for r in good); costs=[r['cost_usd'] for r in rows if isinstance(r.get('cost_usd'),(int,float))]
    return {'attempted':len(rows),'success':len(ok),'errors':len(rows)-len(ok),'expected_continue':len(bad),'expected_advance':len(good),'correct_continue':hits,'false_approval':false_a,'correct_advance':true_a,'false_continuation':false_c,'unexpected_hold':sum(r['decision']=='HOLD' for r in ok),'exact_accuracy':pct(hits+true_a,len(ok)),'exact_accuracy_all_attempts':pct(hits+true_a,len(rows)),'defect_sensitivity_continue':pct(hits,len(bad)),'defect_nonapproval_rate':pct(len(bad)-false_a,len(bad)),'valid_specificity_advance':pct(true_a,len(good)),'median_ms':quantile([r['elapsed_ms'] for r in ok],.5),'p95_ms':quantile([r['elapsed_ms'] for r in ok],.95),'reported_cost_usd':round(sum(costs),9),'cost_records':len(costs)}

def summaries(output,rows,cases,repeats):
    # Errors are not silently excluded: coverage and all-attempt accuracy are
    # reported, alongside conditional semantic metrics on valid responses.
    idx={(r['case_id'],r['repeat'],r['level']):r for r in rows}
    results=[]
    for tier in ('primary','all','interpretive'):
        subset=[r for r in rows if tier=='all' or r['tier']==tier]
        for level in LEVELS:
            selected=[r for r in subset if r['level']==level]
            results.append({'tier':tier,'group':'overall','value':'all','level':level,**aggregate(selected)})
            for key in ('section','pedagogy','review_mode','category'):
                for v in sorted({r[key] for r in selected}): results.append({'tier':tier,'group':key,'value':v,'level':level,**aggregate([r for r in selected if r[key]==v])})
    fields=['tier','group','value','level']+list(aggregate([]))
    save_csv(output/'summary.csv',results,fields)
    paired=[]
    for c in cases:
        for rep in range(1,repeats+1):
            a,b=(idx.get((c['case_id'],rep,l)) for l in LEVELS)
            if not a or not b:continue
            both=a['status']==b['status']=='success'
            paired.append({'case_id':c['case_id'],'pair_id':c['pair_id'],'tier':c['tier'],'section':c['section'],'category':c['category'],'expected':c['expected_decision'],'repeat':rep,'low_status':a['status'],'default_status':b['status'],'low_decision':a.get('decision'),'default_decision':b.get('decision'),'low_correct':a.get('decision')==c['expected_decision'] if both else None,'default_correct':b.get('decision')==c['expected_decision'] if both else None,'same_decision':a.get('decision')==b.get('decision') if both else None,'low_ms':a['elapsed_ms'],'default_ms':b['elapsed_ms'],'provider_match':a.get('provider')==b.get('provider') if both else None})
    pf=['case_id','pair_id','tier','section','category','expected','repeat','low_status','default_status','low_decision','default_decision','low_correct','default_correct','same_decision','low_ms','default_ms','provider_match']
    save_csv(output/'paired_comparison.csv',paired,pf)
    contrast=[]
    for pid in sorted({c['pair_id'] for c in cases}):
        cs=[c for c in cases if c['pair_id']==pid]; defect=next(c for c in cs if c['expected_decision']=='CONTINUE'); valid=next(c for c in cs if c['expected_decision']=='ADVANCE')
        for rep in range(1,repeats+1):
            for level in LEVELS:
                a,b=[idx.get((c['case_id'],rep,level)) for c in (defect,valid)]
                if not a or not b: continue
                both=a['status']==b['status']=='success'
                contrast.append({'pair_id':pid,'tier':defect['tier'],'category':defect['category'],'repeat':rep,'level':level,'defect_decision':a.get('decision'),'valid_decision':b.get('decision'),'both_correct':both and a.get('decision')=='CONTINUE' and b.get('decision')=='ADVANCE','both_success':both})
    save_csv(output/'contrast_pairs.csv',contrast,['pair_id','tier','category','repeat','level','defect_decision','valid_decision','both_correct','both_success'])
    review=[]
    for r in rows:
        review.append({**r,'decision_matches':r.get('decision')==r['expected_decision'] if r['status']=='success' else False,'guidance_quality':'','reviewer_notes':''})
    save_csv(output/'guidance_review.csv',review,['case_id','pair_id','repeat','level','tier','section','move','pedagogy','review_mode','category','expected_decision','decision','decision_matches','criterion','guidance','status','guidance_quality','reviewer_notes'])
    comp={}
    for tier in ('primary','all','interpretive'):
        p=[r for r in paired if (tier=='all' or r['tier']==tier) and r['low_status']==r['default_status']=='success']; d={'complete_successful_pairs':len(p),'both_correct':sum(r['low_correct'] and r['default_correct'] for r in p),'low_only_correct':sum(r['low_correct'] and not r['default_correct'] for r in p),'default_only_correct':sum(r['default_correct'] and not r['low_correct'] for r in p),'both_wrong':sum(not r['default_correct'] and not r['low_correct'] for r in p),'same_decision':sum(r['same_decision'] for r in p),'provider_mismatches':sum(not r['provider_match'] for r in p)}; comp[tier]=d
    save_json(output/'aggregate.json',{'planned_calls':len(cases)*repeats*2,'recorded_calls':len(rows),'metrics':[r for r in results if r['group']=='overall'],'paired':comp,'contrast_pairs':{l:{'both_correct':sum(r['both_correct'] for r in contrast if r['level']==l and r['tier']=='primary'),'complete':sum(r['both_success'] for r in contrast if r['level']==l and r['tier']=='primary')} for l in LEVELS}})

async def run(args):
    cases,bank_hash,sources=load_cases(args.cases)
    if args.primary_only: cases=[c for c in cases if c['tier']=='primary']
    if args.section: cases=[c for c in cases if c['section'] in args.section]
    if not cases: raise ValueError('No cases selected')
    queue=schedule(cases,args.repeats,args.seed)
    print(f'{len(cases)} cases, {len(cases)//2} contrast pairs, {args.repeats} repeat(s), {len(queue)} requests; labels: {dict(Counter(c["expected_decision"] for c in cases))}',flush=True)
    if args.dry_run:
        for c in cases:
            a=request_for(c,'low'); b=request_for(c,'default'); assert a.pop('reasoning')=={'effort':'low'} and a==b
        print('Dry run passed: matched payloads differ only by reasoning override. No network calls.');return
    output=args.output_dir; output.mkdir(parents=True,exist_ok=True)
    manifest={'schema_version':1,'case_bank_sha256':bank_hash,'source_hashes':sources,'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'repeats':args.repeats,'seed':args.seed,'timeout':args.timeout,'case_ids':[c['case_id'] for c in cases],'schedule':[{'case_id':c['case_id'],'repeat':rep,'level':l,'request_sha256':digest(request_for(c,l))} for c,rep,l in queue]}
    mp=output/'manifest.json'; log=output/'results.jsonl'
    if mp.exists():
        if json.loads(mp.read_text(encoding='utf-8'))!=manifest: raise ValueError('Output directory belongs to different benchmark settings or script; use a new directory')
    else:
        if log.exists(): raise ValueError('Existing log without manifest')
        save_json(mp,manifest)
    rows=[json.loads(s) for s in log.read_text(encoding='utf-8').splitlines() if s.strip()] if log.exists() else []
    allowed={(c['case_id'],rep,l):digest(request_for(c,l)) for c,rep,l in queue}; done=set()
    for r in rows:
        k=(r['case_id'],r['repeat'],r['level'])
        if k in done or k not in allowed or r.get('request_sha256')!=allowed[k] or digest(r['request_body'])!=allowed[k]:raise ValueError('Unexpected or duplicated existing result')
        done.add(k)
    if len(done)==len(queue):
        summaries(output,rows,cases,args.repeats); print('Already complete.');return
    env=dotenv_values('dev.env'); key=os.environ.get('OPENROUTER_API_KEY') or os.environ.get('EKAGRA_DEV_OPENROUTER_API_KEY') or env.get('EKAGRA_DEV_OPENROUTER_API_KEY') or env.get('OPENROUTER_API_KEY')
    if not key: raise ValueError('Set OPENROUTER_API_KEY or configure EKAGRA_DEV_OPENROUTER_API_KEY in dev.env')
    async with httpx.AsyncClient(timeout=httpx.Timeout(args.timeout,connect=15)) as client:
        with log.open('a',encoding='utf-8') as f:
            for c,rep,l in queue:
                k=(c['case_id'],rep,l)
                if k in done:continue
                body=request_for(c,l); row={k:c[k] for k in ('case_id','pair_id','section','move','pedagogy','review_mode','category','tier','expected_decision','criterion','source_call_id','provenance')}; row.update(repeat=rep,level=l,request_body=body,request_sha256=digest(body),started_at=now()); start=time.perf_counter()
                try:
                    response=await client.post(URL,headers={'Authorization':f'Bearer {key}'},json=body); row['http_status']=response.status_code; row['raw_response_text']=response.text; response_body=response.json(); row['response_body']=response_body
                    usage=response_body.get('usage') or {}; row.update(input_tokens=usage.get('prompt_tokens'),output_tokens=usage.get('completion_tokens'),reasoning_tokens=(usage.get('completion_tokens_details') or {}).get('reasoning_tokens'),cost_usd=usage.get('cost'),provider=response_body.get('provider'),returned_model=response_body.get('model'))
                    response.raise_for_status(); choice=response_body['choices'][0]; row.update(finish_reason=choice.get('finish_reason'),native_finish_reason=choice.get('native_finish_reason'))
                    if choice.get('finish_reason') in {'length','content_filter','error'} or choice.get('native_finish_reason')=='MAX_TOKENS':raise ValueError('Incomplete model output')
                    message=choice['message']; value=message.get('parsed'); value=json.loads(message.get('content') or 'null') if value is None else value; value=validate_output(value); row.update(status='success',validated_response=value,**value)
                except Exception as e:
                    # Keep failed calls as outcomes; no silent retry or replacement.
                    row.update(status='error',error=f'{type(e).__name__}: {str(e)[:500]}')
                row.update(elapsed_ms=round((time.perf_counter()-start)*1000),finished_at=now()); f.write(json.dumps(row,ensure_ascii=False)+'\n');f.flush(); rows.append(row);done.add(k)
                print(f'{len(rows)}/{len(queue)} {c["case_id"]} r{rep} {l}: {row.get("decision",row["status"])} ({row["elapsed_ms"]} ms)',flush=True)
    summaries(output,rows,cases,args.repeats)
    print(f'Complete. Results in {output}. Review guidance manually before changing production settings.')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--cases',type=Path,default=Path(__file__).with_name('conversation_judge_cases.json'));p.add_argument('--output-dir',type=Path,required=True);p.add_argument('--repeats',type=int,default=2);p.add_argument('--seed',type=int,default=20261215);p.add_argument('--timeout',type=float,default=120);p.add_argument('--section',nargs='+',choices=['C1','C2','C3','C4']);p.add_argument('--primary-only',action='store_true');p.add_argument('--dry-run',action='store_true');args=p.parse_args()
    if args.repeats<1 or args.timeout<=0:p.error('Positive repeats and timeout required')
    asyncio.run(run(args))
if __name__=='__main__':main()
