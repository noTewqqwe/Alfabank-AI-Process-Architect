from copy import deepcopy
import httpx
import pytest
from fastapi.testclient import TestClient
from . import local_llm
from .main import app, read
from .calculator import compare

P = read('processes/P001.json')


@pytest.fixture(autouse=True)
def isolated_cache(monkeypatch):
    local_llm._cache.clear()
    monkeypatch.delenv('LOCAL_LLM_MODEL', raising=False)
    yield
    local_llm._cache.clear()


def answer(**changes):
    return dict(technology='rules_api', rationale='Поля заявки структурированы; можно использовать интеграцию.',
                limitation='Доступность интеграции требуется проверить.',
                optimization_action='Проверить передачу полей без повторного ввода на пилоте.',
                human_control='', evidence_fields=['description', 'action_type'], **changes)


def test_valid_advice_is_cached_and_does_not_make_up_time(monkeypatch):
    calls = []
    def chat(*args): calls.append(args); return answer()
    monkeypatch.setattr(local_llm, '_chat', chat)
    original = deepcopy(P)
    result = local_llm.refine(P, 's1')
    assert result['source'] == 'ollama'
    assert local_llm.refine(P, 's1')['cached'] is True
    assert len(calls) == 1
    proposal = result['recommendation']['proposal']
    assert set(proposal) == {'step_id', 'technology', 'rationale'}
    comparison = compare(P, dict(scenario_id='ai', process_id=P['process_id'], name='Тест', step_overrides=[proposal]))
    assert comparison['as_is']['kpi'] == comparison['to_be']['kpi']
    assert P == original


@pytest.mark.parametrize('bad', [None, {}, {'extra': 1}, 'not JSON',
    dict(answer(), processing_factor=0), dict(answer(), technology='unknown'),
    dict(answer(), evidence_fields=['secret']), dict(answer(), rationale='   ')])
def test_malformed_model_answer_falls_back_atomically(monkeypatch, bad):
    monkeypatch.setattr(local_llm, '_chat', lambda *args: bad)
    result = local_llm.refine(P, 's1')
    assert result['source'] == 'rules'
    assert not local_llm._cache


def test_non_russian_text_falls_back(monkeypatch):
    monkeypatch.setattr(local_llm, '_chat', lambda *args: dict(answer(), limitation='Недостаточно данных 用户体验'))
    assert local_llm.refine(P, 's1')['source'] == 'rules'


def test_stable_automated_operation_keeps_none_without_model_call(monkeypatch):
    monkeypatch.setattr(local_llm, '_chat', lambda *args: pytest.fail('Stable operation must keep deterministic advice'))
    result = local_llm.refine(read('processes/P003.json'), 's1')
    assert result['source'] == 'rules'
    assert result['recommendation']['technology'] == 'none'


def test_manual_policy_enforced_independently_of_prompt(monkeypatch):
    monkeypatch.setattr(local_llm, '_chat', lambda *args: answer())
    assert local_llm.refine(P, 's4')['source'] == 'rules'


def test_human_review_requires_specific_control(monkeypatch):
    monkeypatch.setattr(local_llm, '_chat', lambda *args: answer())
    assert local_llm.refine(P, 's2')['source'] == 'rules'
    monkeypatch.setattr(local_llm, '_chat', lambda *args: dict(answer(), human_control='Специалист сверяет извлечённые данные с документом и подтверждает их.'))
    assert local_llm.refine(P, 's2')['source'] == 'ollama'


@pytest.mark.parametrize('error', [httpx.ConnectError('offline'), httpx.ReadTimeout('slow'), ValueError('bad JSON')])
def test_unavailable_and_timeout_keep_rules(monkeypatch, error):
    def chat(*args): raise error
    monkeypatch.setattr(local_llm, '_chat', chat)
    assert local_llm.refine(P, 's1')['source'] == 'rules'


def test_local_only_cloud_models_not_used(monkeypatch):
    monkeypatch.setenv('LOCAL_LLM_MODEL', 'qwen:cloud')
    monkeypatch.setattr(local_llm, '_chat', lambda *args: pytest.fail('Cloud call must not happen'))
    assert local_llm.refine(P, 's1')['source'] == 'rules'


def test_one_generation_at_a_time():
    local_llm._generation_lock.acquire()
    try:
        result = local_llm.refine(P, 's1')
        assert result['source'] == 'rules' and 'занята' in result['message']
    finally: local_llm._generation_lock.release()


def test_ai_route_validates_process_and_step(monkeypatch):
    monkeypatch.setattr(local_llm, '_chat', lambda *args: answer())
    client = TestClient(app)
    assert client.post('/api/processes/analyze-ai', json={'process': P, 'step_id': 's1'}).json()['source'] == 'ollama'
    assert client.post('/api/processes/analyze-ai', json={'process': P, 'step_id': 'missing'}).status_code == 422
    assert client.post('/api/processes/analyze-ai', json={'process': {}, 'step_id': 's1'}).status_code == 422
    assert client.post('/api/processes/analyze-ai', json={'process': P}).status_code == 422
