"""C4 passive visual verification using real pinned source and template; no DB or LLM."""
import copy
import json
import re
from pathlib import Path
from html.parser import HTMLParser
import pytest
from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape
from solo_harness.runtime import controlled_c4_isolated_pilot as pilot
from solo_harness.runtime import controlled_c4_prompt_context as context
from solo_harness.studies import controlled_c4 as source

ROOT=Path(__file__).resolve().parents[1]
IDS=[f'C4.{s}-{p}-M{i:02d}' for s in range(1,4) for p in ('P1','P2','P3') for i in range(1,6)]
PHASES=[(mid,phase) for mid in IDS for phase in ('prompt','complete')]
ENV=Environment(loader=FileSystemLoader(ROOT/'src/solo_harness/templates'),undefined=StrictUndefined,autoescape=select_autoescape())
TEMPLATE=ENV.get_template('partials/session/controlled_c4_isolated_visual.html')

def move(mid): return {k:v for k,v in context.canonical_move(mid).items() if k!='exact_delivery'}
def instance(mid): return source.c4_instance(*mid.split('-')[:2])
def descriptor(mid,phase): return pilot.visual_descriptor(move(mid),instance(mid),phase)

class Rendered(HTMLParser):
    def __init__(self):
        super().__init__(); self.visible=[]; self.cells=[]; self.capture=None; self.labels=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs); self.labels.extend(a[k] for k in ('aria-label','title') if a.get(k))
        if 'c1v-cell' in a.get('class','').split() or 'c31-cell' in a.get('class','').split(): self.capture=(tag,[])
    def handle_data(self,data):
        if data.strip(): self.visible.append(data.strip())
        if self.capture: self.capture[1].append(data)
    def handle_endtag(self,tag):
        if self.capture and self.capture[0]==tag:
            self.cells.append(''.join(self.capture[1]).strip()); self.capture=None

@pytest.mark.parametrize('mid,phase',PHASES)
def test_actual_descriptor_and_html(mid,phase):
    d=descriptor(mid,phase); item=pilot.overlay()[mid]
    if not item['visual_delivery'][phase]:
        assert d is None and phase not in context.execution_overlay()['visual_cases'][mid]
        return
    assert d['move_id']==mid and d['stage']==phase and d['c4_isolated_pilot']
    html=TEMPLATE.render(visual=d); p=Rendered(); p.feed(html)
    ref=d['learner_visible_visual_context']; text=' '.join(p.visible+p.labels)
    assert ref==item['learner_visible_visual_context'][phase]
    assert not re.search(r'\b(?:C4\.\d|R\d+C\d+|pilot_visual|HINT_1|HINT_2)\b', text+' '+ref)
    expected=[]
    for panel in d['cases']:
        assert panel['title'] in text and panel['title'] in ref
        if panel['kind']=='frame':
            expected.extend(c['v'] for c in panel['cells'])
            for cell in panel['cells']:
                assert str(cell['pos']) in ref
                if 'pending' in cell['flags']: assert cell['v']=='?'
        elif panel['kind']=='grid': expected.extend(c['v'] for row in panel['rows'] for c in row)
        elif panel['kind']=='table':
            for header in panel['headers']: assert header in ref and header in text
            for row in panel['rows']:
                for cell in row: assert cell['text'] in ref and cell['text'] in text
        for line in panel.get('lines',[]): assert line in ref and line in text
        if panel['caption']: assert panel['caption'] in ref and panel['caption'] in text
    assert expected==p.cells
    assert 'class="pg-' not in html and '<script' not in html

@pytest.mark.parametrize('mid',['C4.1-P2-M02','C4.1-P2-M03','C4.1-P2-M04','C4.2-P2-M02','C4.2-P2-M03','C4.3-P2-M02','C4.3-P2-M03','C4.3-P2-M05'])
def test_question_result_concealment(mid):
    d=descriptor(mid,'prompt'); txt=d['learner_visible_visual_context']
    assert 'PASS' not in txt and 'FAIL' not in txt and 'Detected' not in txt and 'Undetected' not in txt
    if mid=='C4.1-P2-M02': assert any(c['v']=='?' and c['pos']=='P' for p in d['cases'] if p['kind']=='frame' for c in p['cells'])
    if mid=='C4.1-P2-M03': assert any(c['v']=='?' and c['pos']=='Q' for p in d['cases'] if p['kind']=='frame' for c in p['cells'])

@pytest.mark.parametrize('mid,phase,needle',[('C4.2-P2-M03','prompt','D1, D2, D4'),('C4.2-P2-M04','prompt','odd number'),('C4.3-P2-M01','prompt','Exactly one'),('C4.3-P2-M04','prompt','D1, D2, Q'),('C4.3-P2-M05','prompt','exactly one')])
def test_no_premature_extension(mid,phase,needle):
    assert needle.lower() not in descriptor(mid,phase)['learner_visible_visual_context'].lower()

@pytest.mark.parametrize('mid,needles',[('C4.2-P2-M03',['D1, D2, D4','2 flips · PASS']),('C4.3-P2-M04',['0000000','0000001','D1, D2, Q']),('C4.3-P2-M05',['000111','000101','exactly one of X1 and T'])])
def test_complete_extensions(mid,needles):
    d=descriptor(mid,'complete'); p=Rendered();p.feed(TEMPLATE.render(visual=d)); text=' '.join(p.visible)
    for needle in needles:
        if re.fullmatch(r'[01]+',needle) and mid=='C4.3-P2-M05':
            assert needle in [''.join(c['v'] for c in panel['cells']) for panel in d['cases'] if panel['kind']=='frame']
            assert needle in ''.join(p.cells)
        else: assert needle.lower() in text.lower() and needle.lower() in d['learner_visible_visual_context'].lower()

@pytest.mark.parametrize('mid',[m for m in IDS if '-P2-' in m and pilot.overlay()[m]['visual_delivery']['prompt']])
def test_real_descriptor_through_grounding_reader(mid):
    prompt=descriptor(mid,'prompt'); complete=descriptor(mid,'complete')
    def msg(id,d):return {'id':id,'role':'TUTOR','content':'Teaching','instructional_trace':{'pilot_move_id':mid,'pilot_visual':d}}
    history=[msg('question',prompt),{'id':'learner','role':'LEARNER','content':'What about that bit?'}]
    r=pilot.learner_visible_visual_context(history,mid)
    assert [x['phase'] for x in r]==['prompt'] and r[0]['visible_content']==prompt['learner_visible_visual_context']
    r=pilot.learner_visible_visual_context(history+[msg('final',complete)],mid)
    assert [x['phase'] for x in r]==['prompt','complete'] and r[1]['visible_content']==complete['learner_visible_visual_context']
    from test_c4_isolated_prompt_authorship import tutor,judge,payload
    tp=payload(tutor(mid,history,has_learner_reply=True),'TUTOR')
    jp=payload(judge(mid,history+[msg('final',complete)]),'JUDGE')
    assert tp['learner_visible_visual_context'][0]['visible_content']==prompt['learner_visible_visual_context']
    assert [x['phase'] for x in jp['learner_visible_visual_context']]==['prompt','complete']

def test_source_pin_rejects_incompatible_instance():
    mid='C4.2-P2-M03'; bad=copy.deepcopy(instance(mid));bad['public']['fixed_cases']['initial_complete_sequence']='000000'
    with pytest.raises(source.ControlledC4Error): pilot.visual_descriptor(move(mid),bad,'prompt')

def test_visual_counts_and_source_hashes():
    actual=[(m,p) for m,p in PHASES if descriptor(m,p)]
    assert len(actual)==55 and sum(p=='prompt' for _,p in actual)==13
    assert pilot.overlay() and source.new_c4_state()['execution_overlay_sha256']==context.execution_overlay_hash()
