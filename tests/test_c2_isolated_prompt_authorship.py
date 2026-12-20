"""Offline Phase 3 tests: real schemas and authored artifacts, no LLM or DB calls."""
import json
from types import SimpleNamespace
import pytest
from solo_harness.runtime import controlled_c2_isolated_pilot as c2
from solo_harness.runtime import controlled_c1_isolated_pilot as c1
from solo_harness.runtime.v051_conversation import V051TutorOutput, ConversationJudgeOutput
from solo_harness.runtime.controlled_c2_prompt_context import canonical_move
from solo_harness.studies.controlled_c2 import contract

IDS = [f'C2.{s}-{p}-M{i:02d}' for s in range(1,5) for p in ('P1','P2','P3') for i in range(1,6)]
GUIDED = [x for x in IDS if '-P2-' in x]
ORDINARY = [x for x in IDS if '-P2-' not in x]


def move(mid):
    sub,p,n = mid.split('-')
    index = int(n[1:])-1
    return {k:v for k,v in canonical_move(mid).items() if k != "exact_delivery"}, index


def tutor(mid, dialogue=(), **kw):
    m,i = move(mid)
    return c2.tutor_prompt(None, {'sentinel':'UNSCOPED_CONTEXT'}, list(dialogue),
                           kw.pop('guidance', None), {'hidden':'RAW_INSTANCE'}, m,i, **kw)


def judge(mid, dialogue=(), **kw):
    m,i = move(mid)
    return c2.judge_prompt(None, {}, list(dialogue), {'hidden':'RAW_INSTANCE'},m,i,i==4,[],**kw)


def payload(text, role):
    body,schema = text.split(f'[ISOLATED_C2_{role}_CONTEXT]\n',1)[1].split('\n[OUTPUT_SCHEMA]\n',1)
    assert json.loads(schema) == (V051TutorOutput if role=='TUTOR' else ConversationJudgeOutput).model_json_schema()
    assert 'RAW_INSTANCE' not in text and 'UNSCOPED_CONTEXT' not in text
    return json.loads(body)


def dialogue(mid):
    return [
        {'id':'q','role':'TUTOR','content':c2.overlay()[mid]['guided_question'],
         'instructional_trace':{'pilot_move_id':mid,'c2_guided_stage':'QUESTION','ready_for_judge':False,
          'pilot_visual':{'c2_isolated_pilot':True,'move_id':mid,'stage':'prompt',
                          'learner_visible_visual_context':'Prompt-only visible labels', 'hidden':'HIDDEN_VISUAL'}}},
        {'id':'l','role':'LEARNER','content':'bottom one, maybe'}]


@pytest.mark.parametrize('mid',GUIDED)
def test_question_reference_alignment(mid):
    text=tutor(mid)
    p=payload(text,'TUTOR'); item=c2.overlay()[mid]
    assert p['active_move']['guided_question']==item['guided_question']
    assert p['verified_facts']=={'question_premises':c2.selected_facts(move(mid)[0], first_guided_turn=True)['question_premises']}
    assert p['active_move']['tutor_goal']==item['tutor_goal']
    assert p['active_move']['stage_word_caps']==item['stage_word_caps']
    assert 'learner_answer_sufficiency' not in text
    assert c2.P2_TUTOR_RULES in text and c2.P2_TUTOR_DECISION_CHECK in text
    assert c2.P2_ADAPTIVE_TUTOR_RULES not in text
    assert 'ready_for_judge=false' in text


@pytest.mark.parametrize('mid',GUIDED)
@pytest.mark.parametrize('stage,count',[('QUESTION',0),('HINT_1',1),('HINT_2',2)])
def test_reply_context(mid,stage,count):
    text=tutor(mid,dialogue(mid),p2_stage=stage,p2_hint_count=count,has_learner_reply=True)
    p=payload(text,'TUTOR'); a=p['active_move']; item=c2.overlay()[mid]
    assert (c2.P2_ADAPTIVE_TUTOR_RULES if count<2 else c2.P2_TUTOR_RULES) in text
    assert 'learner_answer_sufficiency' not in text
    assert a['tutor_goal']==item['tutor_goal']
    assert a['stage_word_caps']==item['stage_word_caps']
    assert a['hint_count_already_delivered']==count
    assert bool(a.get('final_explanation_required'))==(count==2)
    assert p['verified_facts']==c2.selected_facts(move(mid)[0])
    assert p['current_move_dialogue'][-1]['content']=='bottom one, maybe'
    assert p['learner_visible_visual_context'][0]['phase']=='prompt'
    assert 'HIDDEN_VISUAL' not in text and 'authored_hint_if_needed' not in text and 'permitted_hint' not in text


@pytest.mark.parametrize('mid',GUIDED)
def test_final_repair(mid):
    text=tutor(mid,dialogue(mid),p2_stage='FINAL',p2_hint_count=2,has_learner_reply=True,
               guidance={'last_action':'CONTINUE','next_allowed_instruction':'Repair the omitted relationship.'})
    p=payload(text,'TUTOR')
    assert p['active_move']['final_explanation_required'] is True
    assert p['judge_repair_guidance']=='Repair the omitted relationship.'
    assert 'must not reopen learner-answer assessment' in text
    assert 'learner_visible_visual_context' not in p


@pytest.mark.parametrize('mid',IDS)
def test_judge_move(mid):
    d=dialogue(mid) if mid in GUIDED else []
    text=judge(mid,d); p=payload(text,'JUDGE'); req=p['requirements']
    assert req['required_teaching']==c2.overlay()[mid]['tutor_goal']
    assert req['completion_evidence']==c2.overlay()[mid]['judge_requirements']['completion_evidence']
    assert (c2.P2_JUDGE_SEQUENCE_CHECK in text)==(mid in GUIDED)
    assert 'learner_answer_sufficiency' not in text and 'sequence_requirement' not in req
    assert 'approved_hints' not in text


@pytest.mark.parametrize('mid',ORDINARY)
def test_ordinary_tutor(mid):
    text=tutor(mid); p=payload(text,'TUTOR')
    assert p['active_move']['word_cap']==c2.overlay()[mid]['normal_delivery_word_cap']
    assert c2.P2_TUTOR_RULES not in text and 'learner_answer_sufficiency' not in text
    assert 'learner_visible_visual_context' not in p


@pytest.mark.parametrize('mid',IDS)
def test_doubts(mid):
    d=dialogue(mid) if mid in GUIDED else []
    pending={'id':'d','content':'What does that label mean?'}
    t=tutor(mid,d,response_mode='DOUBT',pending_doubt=pending,p2_stage='HINT_1',p2_hint_count=1,has_learner_reply=True)
    j=judge(mid,d,review_mode='DOUBT_REVIEW',pending_doubt=pending)
    tp=payload(t,'TUTOR'); jp=payload(j,'JUDGE')
    assert tp['pending_doubt']==jp['pending_doubt']==pending
    assert not {'word_cap','stage_word_caps','guided_question','learner_answer_sufficiency'} & tp['active_move'].keys()
    assert c2.P2_TUTOR_RULES not in t and c2.P2_JUDGE_SEQUENCE_CHECK not in j
    assert 'learner_answer_sufficiency' not in jp['requirements']


def test_reference_policy_and_chronology():
    mid=GUIDED[1]; prior=GUIDED[0]; later=GUIDED[2]
    history=dialogue(prior)+dialogue(mid)+[{'id':'f','role':'TUTOR','content':'Complete',
        'instructional_trace':{'pilot_move_id':mid,'c2_guided_stage':'FINAL','ready_for_judge':True,
        'pilot_visual':{'c2_isolated_pilot':True,'move_id':mid,'stage':'complete','learner_visible_visual_context':'Complete values'}}}]+dialogue(later)
    assert [r['phase'] for r in c2.learner_visible_visual_context(history,mid)]==['prompt','complete']
    assert c2.current_move_dialogue(history,mid)==c1.current_move_dialogue(history,mid)
    assert c2.learner_visible_visual_context(dialogue(prior),mid)==[]
    assert c2.learner_visible_visual_context(dialogue(prior),mid,for_doubt=True)[0]['move_id']==prior
    fake=dialogue(mid); fake[0]['instructional_trace']['pilot_visual'].pop('learner_visible_visual_context')
    assert c2.learner_visible_visual_context(fake,mid)==[]
    assert 'later completed visual' in c2.JUDGE_VISUAL_REFERENCE_RULE


@pytest.mark.parametrize('stage,count,pending,ready,expected',[
    ('QUESTION',0,False,False,'QUESTION'),('QUESTION',0,True,False,'HINT_1'),
    ('QUESTION',0,True,True,'FINAL'),('HINT_1',1,True,False,'HINT_2'),
    ('HINT_1',1,True,True,'FINAL'),('HINT_2',2,True,True,'FINAL'),('FINAL',2,False,True,'FINAL')])
def test_structural_stage(stage,count,pending,ready,expected):
    assert c2.guided_delivery_stage(stage,count,pending,ready)==expected
    assert c1.guided_delivery_stage(stage,count,pending,ready)==expected


@pytest.mark.parametrize('stage,count,pending,ready',[('QUESTION',0,False,True),('HINT_2',2,True,False),('FINAL',1,False,False)])
def test_inconsistent_readiness(stage,count,pending,ready):
    with pytest.raises(c2.C2GuidedFinalInconsistent):
        c2.guided_delivery_stage(stage,count,pending,ready)


def test_science_and_model_boundary():
    m=payload(tutor('C2.3-P2-M02',dialogue('C2.3-P2-M02'),has_learner_reply=True),'TUTOR')
    assert m['verified_facts']['received']['received_grid']==['1010','0111','1111']
    assert m['verified_facts']['checks']['failed_groups']==['R2','C3']
    assert 'location' not in m['verified_facts']
    assert c2.P2_TUTOR_RULES==c1.P2_TUTOR_RULES
    assert c2.P2_ADAPTIVE_TUTOR_RULES==c1.P2_ADAPTIVE_TUTOR_RULES
    assert c2.P2_TUTOR_DECISION_CHECK==c1.P2_TUTOR_DECISION_CHECK.replace('guided C1 MOVE','guided C2 MOVE')
    old = 'Check every detailed completion requirement and scientific claim against the active verified facts.'
    new = ('Check cumulative learner-visible delivery against every remaining completion requirement and scientific claim, '
           'including after a repair, not just the last repair request; do not require repetition of material already explained sufficiently.')
    assert c2.JUDGE_RULES == c1.JUDGE_RULES.replace('C1', 'C2').replace(old, new)
    assert c2.JUDGE_P2_RULES==c1.JUDGE_P2_RULES
    assert c2.P2_JUDGE_SEQUENCE_CHECK==c1.P2_JUDGE_SEQUENCE_CHECK
    assert c2.TUTOR_VISUAL_REFERENCE_RULE==c1.TUTOR_VISUAL_REFERENCE_RULE
    assert c2.JUDGE_VISUAL_REFERENCE_RULE==c1.JUDGE_VISUAL_REFERENCE_RULE
    from solo_harness.runtime.controlled_executor import implementation
    assert implementation("C2") is c2
    with pytest.raises(ValueError):
        implementation("C5")


def test_word_caps_and_rewrite():
    for mid in IDS:
        m,_=move(mid); item=c2.overlay()[mid]
        if mid in GUIDED:
            for stage in c2.STAGES:
                cap=item['stage_word_caps']['final_explanation' if stage=='FINAL' else stage.lower()]
                assert c2.learner_message_word_cap(m,stage)==cap
        else:
            assert c2.learner_message_word_cap(m,None)==item['normal_delivery_word_cap']
    assert 'Keep ready_for_judge exactly false' in c2.word_limit_rewrite_instruction(40,25,{'ready_for_judge':False,'learner_message':'x'},'HINT_1')
    assert 'Keep ready_for_judge exactly true' in c2.word_limit_rewrite_instruction(90,60,{'ready_for_judge':True,'learner_message':'x'},'FINAL')
