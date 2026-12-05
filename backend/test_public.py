"""Public acceptance P01-P16 plus previously unseen input and boundary cases."""
from copy import deepcopy
import json
import pytest
from fastapi.testclient import TestClient
from .main import app, read
from .calculator import compare, calculate
from .validation import Invalid, validate_process

client = TestClient(app)
P = read('processes/P001.json')
S = read('scenario_P001_to_be.json')
EXPECTED = read('tests/expected_public_metrics.json')


def near(actual, expected):
    for k, v in expected.items(): assert actual[k] == pytest.approx(v, abs=.01), k


def blank(p=P):
    return dict(scenario_id='test', process_id=p['process_id'], name='Тест', step_overrides=[])


def test_p01_p03_original_and_official_scenario():
    original = deepcopy(P)
    validate_process(P)
    assert len(P['steps']) == 6 and sum(len(s['next_steps']) for s in P['steps']) == 5
    c = compare(P, S)
    near(c['as_is']['kpi'], EXPECTED['P001_as_is'])
    near(c['to_be']['kpi'], EXPECTED['P001_to_be'])
    near(c['delta'], EXPECTED['P001_delta'])
    for before, after in zip(c['as_is']['steps'], c['to_be']['steps']):
        for key in ('step_id','name','role','action_type','automation_policy','next_steps'): assert before[key] == after[key]
    assert original == P


@pytest.mark.parametrize('context,multiplier', [({'monthly_volume':2000},2),({'hourly_cost_rub':1500},1.25)])
def test_p04_p05_context(context,multiplier):
    scenario = deepcopy(S)
    scenario['comparison_context'] = context
    before, after = compare(P,S), compare(P,scenario)
    for state in ('as_is','to_be'):
        assert after[state]['kpi']['monthly_labor_cost_rub'] == pytest.approx(before[state]['kpi']['monthly_labor_cost_rub']*multiplier)
        assert after[state]['kpi']['active_minutes'] == before[state]['kpi']['active_minutes']
        if 'monthly_volume' in context: assert after[state]['kpi']['monthly_labor_hours'] == pytest.approx(before[state]['kpi']['monthly_labor_hours']*2)


@pytest.mark.parametrize('mutation', ['negative','link','order','duplicate'])
def test_p06_p07_bad_process(mutation):
    p = deepcopy(P)
    if mutation == 'negative': p['steps'][0]['processing_min'] = -1
    if mutation == 'link': p['steps'][0]['next_steps'] = ['missing']
    if mutation == 'order': p['steps'][0]['next_steps'] = ['s3']
    if mutation == 'duplicate': p['steps'][1]['step_id'] = 's1'
    response = client.post('/api/processes/analyze', json=p)
    assert response.status_code == 422
    assert response.json()['errors'][0]['path'] and response.json()['errors'][0]['message']


@pytest.mark.parametrize('id', ['P002','P003'])
def test_p08_p09_examples(id):
    p = read(f'processes/{id}.json')
    r = client.post('/api/processes/analyze',json=p)
    assert r.status_code == 200
    a = r.json()
    near(a['kpi'],EXPECTED[id+'_as_is'])
    assert client.post('/api/scenarios/compare',json={'process':p,'scenario':a['suggested_scenario']}).status_code == 200
    if id == 'P003':
        assert all(r['technology'] in ('manual','none') for r in a['recommendations'])
        assert compare(p,a['suggested_scenario'])['delta']['gross_labor_saving_rub_per_month'] == 0


@pytest.mark.parametrize('override', [
 {'step_id':'s4','technology':'rules_api','rationale':'Автоматизация'},
 {'step_id':'s4','technology':'manual','rationale':'Ручная работа','processing_min':1,'processing_assumption':'Сократить'},
 {'step_id':'s2','technology':'rules_api','rationale':'Интеграция'},
 {'step_id':'s2','technology':'rules_api','rationale':'Интеграция','human_control':'да'},
 {'step_id':'s2','technology':'none','rationale':'Тест','processing_min':3,'processing_factor':.5,'processing_assumption':'Тест'},
 {'step_id':'s2','technology':'none','rationale':'Тест','waiting_min':3},
 {'step_id':'s2','technology':'none','rationale':'Тест','processing_min':3,'processing_assumption':'   '},
 {'step_id':'unknown','technology':'none','rationale':'Тест'},
])
def test_p10_p11_p13_p14_p15_rejections(override):
    s = blank(); s['step_overrides'] = [override]
    response = client.post('/api/scenarios/compare',json={'process':P,'scenario':s})
    assert response.status_code == 422


def test_p12_repeat_factor():
    s = blank(); s['step_overrides'] = [dict(step_id='s2',technology='manual',rationale='Проверка',processing_factor=.5,processing_assumption='Гипотеза ручной подготовки')]
    assert compare(P,s) == compare(P,s)
    assert compare(P,s)['to_be']['steps'][1]['processing_min'] == 9
    assert P['steps'][1]['processing_min'] == 18


def test_p13_identity_duplicates():
    for s in [dict(S,process_id='foreign'),dict(S,step_overrides=[S['step_overrides'][0]]*2)]:
        with pytest.raises(Invalid): compare(P,s)


def test_p14_p15_suggestions_valid_and_separate():
    for id in ('P001','P002','P003'):
        p = read(f'processes/{id}.json'); a = client.post('/api/processes/analyze',json=p).json()
        compare(p,a['suggested_scenario'])
        for r in a['recommendations']:
            o = r['proposal']; step = next(s for s in p['steps'] if s['step_id']==o['step_id'])
            if 'waiting_factor' in o: assert o['waiting_assumption'] and step['waiting_min']>=30
            if step['automation_policy']=='human_review' and o['technology'] not in ('manual','none'): assert len(o['human_control'])>12


def test_p16_reset_and_unseen():
    p=deepcopy(P);p['process_id']='NEW-907';p['name']='Незнакомый процесс'
    for i,step in enumerate(p['steps']):
        step['step_id']=f'z{i}';step['next_steps']=[f'z{i+1}'] if i<5 else []
        step['processing_min']+=2;step.pop('error_rate',None)
    a=client.post('/api/processes/analyze',json=p)
    assert a.status_code==200
    assert a.json()['kpi']['active_minutes']==80
    s=blank(p);s['step_overrides']=[dict(step_id='z0',technology='manual',rationale='Пилот',processing_factor=.5,processing_assumption='Гипотеза')]
    assert compare(p,s)['to_be']['steps'][0]['processing_min']==5
    c=compare(p,blank(p));assert c['as_is']['kpi']==c['to_be']['kpi']
    assert p['steps'][0]['processing_min']==10


def test_zero_base_negative_saving_error_rate_and_independent_times():
    p=deepcopy(P)
    for step in p['steps']:step['processing_min']=step['waiting_min']=0
    c=compare(p,blank(p));assert c['delta']['active_reduction_percent'] is None and c['delta']['cycle_reduction_percent'] is None
    s=blank();s['step_overrides']=[dict(step_id='s1',technology='manual',rationale='Замедление',processing_factor=2,processing_assumption='Нагрузка выше')]
    c=compare(P,s);assert c['delta']['gross_labor_saving_rub_per_month']<0
    assert c['as_is']['kpi']['waiting_minutes']==c['to_be']['kpi']['waiting_minutes']
    p=deepcopy(P)
    for step in p['steps']:step['error_rate']=1
    assert calculate(p['steps'],p)==calculate(P['steps'],P)


def test_api_routes_and_malformed_json():
    assert len(client.get('/api/examples').json())==3
    assert client.get('/api/examples/P001').json()==P
    assert client.get('/api/examples/no').status_code==404
    assert client.post('/api/processes/validate',json=P).json()=={'valid':True}
    assert client.post('/api/processes/analyze',content='{',headers={'Content-Type':'application/json'}).status_code==422
    assert client.post('/api/scenarios/compare',json={}).status_code==422
