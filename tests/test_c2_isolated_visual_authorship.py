"""C2 source and visual checks: use the actual pinned source, no contract monkeypatch."""
import copy
import json
import re
from pathlib import Path

import pytest
from html.parser import HTMLParser
from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from solo_harness.runtime import controlled_c2_isolated_pilot as pilot
from solo_harness.runtime import controlled_c2_prompt_context as context
from solo_harness.studies import controlled_c2 as source
from solo_harness.runtime import controlled_executor as executor

ROOT = Path(__file__).resolve().parents[1]
IDS = [f'C2.{s}-{p}-M{i:02d}' for s in range(1,5) for p in ('P1','P2','P3') for i in range(1,6)]
PHASES = [(m,'complete') for m in IDS] + [(m,'prompt') for m in IDS if '-P2-' in m]
SHORTHAND = re.compile(r'\b[RC]\d+(?:C\d+)?\b|\bC2\.\d\b|\b(?:rowpar|colpar|pending_parts|pilot_visual)\b')


def move(mid):
    return {k:v for k,v in context.canonical_move(mid).items() if k != 'exact_delivery'}


def instance(mid):
    sub = mid.split('-')[0]
    return source.c2_instance(sub, mid.split('-')[1])


def descriptor(mid, phase):
    return pilot.visual_descriptor(move(mid),instance(mid),phase)


def render(d):
    env = Environment(loader=FileSystemLoader(ROOT/'src/solo_harness/templates'), undefined=StrictUndefined, autoescape=select_autoescape())
    return env.get_template('partials/session/controlled_c2_isolated_visual.html').render(visual=d)


class RenderedCases(HTMLParser):
    def __init__(self):
        super().__init__(); self.visible=[]; self.cases=[]; self.capture=None
    def handle_starttag(self,tag,attrs):
        a=dict(attrs); self.visible.extend(a[k] for k in ('aria-label','title') if a.get(k))
        classes=a.get('class','').split()
        if tag=='section' and 'c1v-panel' in classes:
            self.cases.append({'grid':[],'columns':[],'rows':[],'frame':[]})
        key=('grid' if 'c31-cell' in classes else 'frame' if 'c1v-cell' in classes else
             'columns' if a.get('role')=='columnheader' else 'rows' if a.get('role')=='rowheader' else None)
        if key: self.capture=(tag,key,[])
    def handle_data(self,data):
        self.visible.append(data)
        if self.capture: self.capture[2].append(data)
    def handle_endtag(self,tag):
        if self.capture and tag==self.capture[0]:
            _,key,parts=self.capture; self.cases[-1][key].append(''.join(parts).strip()); self.capture=None


@pytest.mark.parametrize('mid,phase',PHASES)
def test_all_rendered_phases(mid,phase):
    d=descriptor(mid,phase); text=d['learner_visible_visual_context']
    assert d['stage']==phase and d['move_id']==mid and d['c2_isolated_pilot']
    assert text == pilot.overlay()[mid]['learner_visible_visual_context'][phase]
    assert 'c2_grid' not in d
    parser=RenderedCases(); parser.feed(render(d))
    assert not SHORTHAND.search(' '.join(parser.visible)+' '+text)
    assert len(parser.cases)==len(d['cases'])
    for node,p in zip(parser.cases,d['cases']):
        assert p['title'] in text
        if p['kind']=='grid':
            assert node['grid']==[c['v'] for row in p['rows'] for c in row if c['role']!='slot']
            assert node['columns']==p['column_labels']
            assert node['rows']==p['row_labels']
            for row in p['rows']:
                for c in row:
                    if 'pending' in c['flags']: assert c['v']=='?'
            for ch in p['row_checks']+p['column_checks']:
                if ch and ch['state']=='pending': assert ch['ones'] is None
        if p['kind']=='frame':
            assert node['frame']==[c['v'] for c in p['cells']]
            for c in p['cells']:
                if 'pending' in c['flags']: assert c['v']=='?'
    assert 'class="pg-' not in render(d)


def grid(mid, phase='prompt'):
    return descriptor(mid,phase)['cases'][0]


def vals(g): return [''.join(c['v'] for c in row) for row in g['rows']]


def test_frame_identification():
    p=grid('C2.1-P2-M01'); assert ''.join(c['v'] for c in p['cells'])=='101101'
    assert p['cells'][5]['pos']==6 and p['cells'][5]['role']=='row_parity' and p['result'] is None


@pytest.mark.parametrize('mid,expected',[('C2.2-P2-M02',['101?','010?']),('C2.2-P2-M03',['1010','0101','???']),('C2.2-P2-M04',['1010','0101','111?'])])
def test_construction_hidden_values(mid,expected):
    p=grid(mid); assert vals(p)==expected
    for i,row in enumerate(p['rows']):
        if '?' in expected[i] and p['row_checks'] and p['row_checks'][i]: assert p['row_checks'][i]['state']=='pending'
    for j in range(len(p['rows'][0])):
        if any(row[j]['v']=='?' for row in p['rows']) and p['column_checks'] and p['column_checks'][j]: assert p['column_checks'][j]['state']=='pending'


@pytest.mark.parametrize('mid',['C2.2-P2-M05','C2.3-P2-M02'])
def test_all_check_results_hidden(mid):
    p=grid(mid)
    assert all(c['state']=='pending' and c['ones'] is None for c in p['row_checks']+p['column_checks'])


def test_localization_no_premature_marker():
    p=grid('C2.3-P2-M03'); c=grid('C2.3-P2-M03','complete')
    assert vals(p)==['1010','0111','1111']
    assert [i+1 for i,v in enumerate(p['row_checks']) if v['state']=='fail']==[2]
    assert [i+1 for i,v in enumerate(p['column_checks']) if v['state']=='fail']==[3]
    assert not any(cell['flags'] for row in p['rows'] for cell in row)
    assert c['rows'][1][2]['flags']==['located']


def test_correction_and_condition():
    d=descriptor('C2.3-P2-M04','complete')
    assert any(vals(p)==['1010','0101','1111'] for p in d['cases'] if p['kind']=='grid')
    assert 'assum' in d['learner_visible_visual_context'].lower()


def test_alternative_pair_complete_only():
    p=descriptor('C2.4-P2-M04','prompt'); c=descriptor('C2.4-P2-M04','complete')
    assert len(p['cases'])==1 and len(c['cases'])>=2
    assert 'same failed checks also fit flips at row 1, column 2 and row 2, column 1' in c['learner_visible_visual_context'].lower()
    assert 'same failed checks also fit' not in p['learner_visible_visual_context'].lower()


def test_bad_instance_rejected():
    mid='C2.3-P2-M02'; legacy={'public':{'fixed_cases':{}}}
    with pytest.raises(source.ControlledC2Error): pilot.visual_descriptor(move(mid),legacy,'prompt')


@pytest.mark.parametrize('mid',IDS)
def test_canonical_move_and_index(mid):
    m=move(mid); i=int(mid[-2:])-1
    assert context.validate_move(m,i)==tuple(mid.split('-')[:2])
    for change in ({'completion_evidence':'changed'},{'source_instructional_action':'changed'},{'visual':None if m.get('visual') else {'component':'fake'}}):
        with pytest.raises(context.C2PromptContractError): context.validate_move({**m,**change},i)
    with pytest.raises(context.C2PromptContractError): context.validate_move(m,(i+1)%5)


def test_source_and_authorship_unchanged():
    base=json.loads((ROOT/'reference/PHASE1_CONTENT_BASELINE.json').read_text(encoding="utf-8"))['content_baseline']
    old=json.loads((ROOT/'reference/PHASE2_AUTHORED_SPECIFICATIONS.json').read_text(encoding="utf-8"))
    assert source.contract()==base
    assert executor.contract('C2') == base
    for m in old['moves']:
        mid=m['move_id']; item=pilot.overlay()[mid]
        for k in ('tutor_goal','guided_question','stage_word_caps','normal_delivery_word_cap','required_content_refs','learner_response_policy'):
            assert item.get(k)==m.get(k)
        for k in ('source_instructional_action','completion_evidence','required_teaching','review_goal'):
            if k == 'completion_evidence' and mid in {'C2.1-P3-M01', 'C2.2-P3-M04', 'C2.3-P3-M05'}:
                assert item['judge_requirements'][k] != m['judge_requirements'][k]
            else:
                assert item['judge_requirements'][k] == m['judge_requirements'][k]
        assert context.selected_facts(move(mid))=={k:old['fact_bundles_by_subsection'][mid.split('-')[0]][k] for k in m['verified_fact_keys']}


def test_persisted_reference_only():
    mid='C2.2-P2-M02'; d=descriptor(mid,'prompt')
    msg={'id':'q','role':'TUTOR','content':'question','instructional_trace':{'pilot_move_id':mid,'pilot_visual':d}}
    assert pilot.learner_visible_visual_context([msg],mid)==[{'tutor_message_id':'q','move_id':mid,'phase':'prompt','visible_content':d['learner_visible_visual_context']}]
    assert pilot.learner_visible_visual_context([],mid)==[]


def test_source_ledger_and_instances():
    state=source.new_c2_state()
    assert state['contract_id']==source.contract()['contract_id']
    assert state['contract_sha256']==source.contract_hash()
    assert state['execution_overlay_sha256']==context.execution_overlay_hash()
    for sub in source.contract()['subsections']:
        for ped in ('P1','P2','P3'):
            i=source.c2_instance(sub,ped)
            assert i['public']['fixed_cases']==source.contract()['fixed_cases'][sub]
            assert i['verified'] and i['instruction_only']
            assert i['instance_id'].startswith('INSTRUCTION_ONLY:UNIFIED:')
