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
    result = dict(technology='rules_api', rationale='Поля заявки структурированы; можно использовать интеграцию.',
                limitation='Доступность интеграции требуется проверить.',
                optimization_action='Проверить передачу полей без повторного ввода на пилоте.',
                human_control='', evidence_fields=['description', 'action_type'],
                processing_min=None, waiting_min=None, processing_assumption='', waiting_assumption='')
    result.update(changes)
    return result


def test_advice_without_time_estimate_is_cached_and_preserves_times(monkeypatch):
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


def test_numeric_estimates_are_applied_from_original_snapshot(monkeypatch):
    monkeypatch.setattr(local_llm, '_chat', lambda *args: answer(
        processing_min=4, processing_assumption='Интеграция сокращает повторный ввод; проверить пилотом.',
        waiting_min=6, waiting_assumption='Выделенное окно разбора очереди; самостоятельная организационная гипотеза.'))
    original = deepcopy(P)
    result = local_llm.refine(P, 's1')
    assert result['source'] == 'ollama'
    proposal = result['recommendation']['proposal']
    scenario = dict(scenario_id='ai', process_id=P['process_id'], name='Тест', step_overrides=[proposal])
    comparison = compare(P, scenario)
    assert comparison['to_be']['steps'][0]['processing_min'] == 4
    assert comparison['to_be']['steps'][0]['waiting_min'] == 6
    assert comparison['delta']['active_saved_per_case_min'] == 4
    assert comparison['delta']['monthly_labor_hours_saved'] == pytest.approx(1000*4/60)
    assert comparison == compare(P, scenario)
    assert P == original


def test_processing_estimate_does_not_reduce_waiting_implicitly(monkeypatch):
    monkeypatch.setattr(local_llm, '_chat', lambda *args: answer(processing_min=5, processing_assumption='Автозаполнение с проверкой оператором.'))
    proposal = local_llm.refine(P, 's1')['recommendation']['proposal']
    assert proposal['processing_min'] == 5
    assert 'waiting_min' not in proposal and 'waiting_assumption' not in proposal


def test_unchanged_estimate_does_not_add_a_fictitious_time_override(monkeypatch):
    monkeypatch.setattr(local_llm, '_chat', lambda *args: answer(processing_min=4,
        processing_assumption='Автозаполнение с проверкой оператором.', waiting_min=12,
        waiting_assumption='Проверить пилотом.'))
    proposal = local_llm.refine(P, 's1')['recommendation']['proposal']
    assert proposal['processing_min'] == 4
    assert 'waiting_min' not in proposal and 'waiting_assumption' not in proposal


@pytest.mark.parametrize('changes', [
    {'processing_min': -1, 'processing_assumption': 'Гипотеза'},
    {'processing_min': float('nan'), 'processing_assumption': 'Гипотеза'},
    {'waiting_min': float('inf'), 'waiting_assumption': 'Гипотеза'},
    {'technology': 'none', 'processing_min': 1, 'processing_assumption': 'Гипотеза'},
])
def test_invalid_time_estimate_rejects_the_whole_model_variant(monkeypatch, changes):
    monkeypatch.setattr(local_llm, '_chat', lambda *args: answer(**changes))
    assert local_llm.refine(P, 's1')['source'] == 'rules'
    assert not local_llm._cache


def test_manual_stage_can_only_receive_independent_waiting_estimate(monkeypatch):
    monkeypatch.setattr(local_llm, '_chat', lambda *args: answer(technology='manual',
        waiting_min=40, waiting_assumption='Выделить окно для разбора очереди, решение по-прежнему принимает эксперт.'))
    result = local_llm.refine(P, 's4')
    assert result['source'] == 'ollama'
    assert 'processing_min' not in result['recommendation']['proposal']
    monkeypatch.setattr(local_llm, '_chat', lambda *args: answer(technology='manual',
        processing_min=1, processing_assumption='Сократить ручное действие.'))
    local_llm._cache.clear()
    assert local_llm.refine(P, 's4')['source'] == 'rules'


def test_human_review_keeps_control_with_processing_estimate(monkeypatch):
    monkeypatch.setattr(local_llm, '_chat', lambda *args: answer(technology='ocr_llm_human_review',
        processing_min=10, processing_assumption='Извлечение ускоряет перенос; время включает сверку специалистом.',
        human_control='Специалист сверяет извлечённые поля с документом и подтверждает результат.'))
    result = local_llm.refine(P, 's2')
    assert result['source'] == 'ollama'
    assert result['recommendation']['proposal']['processing_min'] == 10
    assert result['recommendation']['proposal']['human_control']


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


def test_short_control_is_corrected_once_with_shared_time_budget(monkeypatch):
    from types import SimpleNamespace
    clock = {'now': 0}
    calls = []
    monkeypatch.setattr(local_llm, 'time', SimpleNamespace(monotonic=lambda: clock['now']))
    def chat(model, process, step, schema, correction, timeout_seconds):
        calls.append((correction, timeout_seconds))
        clock['now'] += 35
        return answer(human_control='Специалист' if len(calls) == 1 else
                      'Специалист сверяет извлечённые поля с оригиналами документов и подтверждает результат.')
    monkeypatch.setattr(local_llm, '_chat', chat)
    result = local_llm.refine(P, 's2')
    assert result['source'] == 'ollama'
    assert len(calls) == 2
    assert calls[0] == (None, 120)
    assert 'human_control' in calls[1][0]
    assert calls[1][1] == 85
    assert len(result['recommendation']['proposal']['human_control']) > 24


def test_repeated_bad_control_stops_after_two_attempts_without_caching(monkeypatch):
    calls = []
    def chat(*args): calls.append(args); return answer(human_control='Специалист')
    monkeypatch.setattr(local_llm, '_chat', chat)
    result = local_llm.refine(P, 's2')
    assert len(calls) == 2
    assert result['source'] == 'rules'
    assert result['failure_reason'] == 'human_control'
    assert not local_llm._cache


def test_long_role_name_alone_does_not_replace_a_review_procedure(monkeypatch):
    process = deepcopy(P)
    process['steps'][1]['role'] = 'Специалист центра документационного контроля'
    monkeypatch.setattr(local_llm, '_chat', lambda *args: answer(human_control=process['steps'][1]['role']))
    result = local_llm.refine(process, 's2')
    assert result['source'] == 'rules' and result['failure_reason'] == 'human_control'


def test_repair_does_not_get_a_new_deadline(monkeypatch):
    from types import SimpleNamespace
    clock = {'now': 0}
    calls = []
    monkeypatch.setattr(local_llm, 'time', SimpleNamespace(monotonic=lambda: clock['now']))
    def chat(*args):
        calls.append(args)
        clock['now'] = 121
        return answer(human_control='Специалист')
    monkeypatch.setattr(local_llm, '_chat', chat)
    result = local_llm.refine(P, 's2')
    assert len(calls) == 1
    assert result['source'] == 'rules' and '120 секунд' in result['message']


def test_classic_ml_needs_explicit_training_data_context():
    assert 'classic_ml' not in local_llm.response_schema(P['steps'][1], P)['properties']['technology']['enum']
    process = deepcopy(P)
    process['description'] = 'Есть размеченная история проверок и набор данных для обучения.'
    assert 'classic_ml' in local_llm.response_schema(process['steps'][1], process)['properties']['technology']['enum']


def test_document_work_duration_does_not_explain_a_shorter_queue(monkeypatch):
    monkeypatch.setattr(local_llm, '_chat', lambda *args: answer(waiting_min=20,
        waiting_assumption='Проверка полноты и содержания документов занимает 20 минут.',
        human_control='Специалист сверяет документы с оригиналами и подтверждает результат.'))
    result = local_llm.refine(P, 's2')
    assert result['source'] == 'ollama'
    assert 'waiting_min' not in result['recommendation']['proposal']
    assert result['recommendation']['estimate_notes']['waiting']


def test_unjustified_waiting_change_is_dropped_without_regenerating_valid_processing_estimate(monkeypatch):
    calls = []
    def chat(*args):
        calls.append(args)
        return answer(processing_min=12, processing_assumption='Меньше переноса полей; оставлено время на сверку.',
                      waiting_min=20 if len(calls) == 1 else None,
                      waiting_assumption='Проверка документов занимает 20 минут.' if len(calls) == 1 else '',
                      human_control='Специалист сверяет документы с оригиналами и подтверждает результат.')
    monkeypatch.setattr(local_llm, '_chat', chat)
    result = local_llm.refine(P, 's2')
    assert result['source'] == 'ollama' and len(calls) == 1
    assert result['recommendation']['proposal']['processing_min'] == 12
    assert 'waiting_min' not in result['recommendation']['proposal']
    assert result['recommendation']['estimate_notes']['waiting']


@pytest.mark.parametrize('metric,assumption', [('processing',''),('processing','   '),('waiting',''),('waiting','Проверить на пилоте.')])
def test_unsupported_estimate_is_removed_with_explanation_but_keeps_ai_advice(monkeypatch, metric, assumption):
    monkeypatch.setattr(local_llm, '_chat', lambda *args: answer(**{metric+'_min': 1, metric+'_assumption': assumption}))
    result = local_llm.refine(P, 's1')
    assert result['source'] == 'ollama'
    recommendation = result['recommendation']
    assert metric+'_min' not in recommendation['proposal']
    assert recommendation['estimate_notes'][metric]
    comparison = compare(P, dict(scenario_id='ai',process_id=P['process_id'],name='Тест',step_overrides=[recommendation['proposal']]))
    assert comparison['as_is']['kpi'] == comparison['to_be']['kpi']


def test_s3_regression_keeps_work_estimate_and_restores_original_queue(monkeypatch):
    monkeypatch.setattr(local_llm, '_chat', lambda *args: answer(
        processing_min=10, processing_assumption='Интеграция выполнит сверку полей; 10 минут оставлены специалисту.',
        waiting_min=6, waiting_assumption='Проверить результат на пилотном этапе.'))
    result = local_llm.refine(P, 's3')
    assert result['source'] == 'ollama'
    proposal = result['recommendation']['proposal']
    assert proposal['processing_min'] == 10
    assert 'waiting_min' not in proposal and 'waiting_assumption' not in proposal
    comparison = compare(P,dict(scenario_id='ai',process_id=P['process_id'],name='Тест',step_overrides=[proposal]))
    assert comparison['to_be']['steps'][2]['processing_min'] == 10
    assert comparison['to_be']['steps'][2]['waiting_min'] == 8
    assert comparison['delta']['active_saved_per_case_min'] == 2


def test_missing_human_control_is_still_rejected_even_with_discardable_queue_estimate(monkeypatch):
    monkeypatch.setattr(local_llm, '_chat', lambda *args: answer(human_control='Специалист',waiting_min=1,waiting_assumption='Проверить пилотом.'))
    result = local_llm.refine(P, 's2')
    assert result['source'] == 'rules' and result['failure_reason'] == 'human_control'


def test_user_scenario_without_assumption_still_rejected_as_a_whole():
    scenario = dict(scenario_id='user',process_id=P['process_id'],name='Тест',step_overrides=[
        dict(step_id='s3',technology='rules_api',rationale='Сверка',processing_min=10,processing_assumption='Интеграция'),
        dict(step_id='s1',technology='rules_api',rationale='Ввод',waiting_min=1),
    ])
    from .validation import Invalid
    with pytest.raises(Invalid): compare(P,scenario)
