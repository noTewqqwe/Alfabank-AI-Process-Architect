"""Original Draft 2020-12 schemas followed by semantic validation."""
import json
import math
from pathlib import Path
from jsonschema import Draft202012Validator

DATA = Path(__file__).resolve().parents[1] / 'data'


class Invalid(ValueError):
    def __init__(self, errors):
        self.errors = errors


def fail(path, message):
    return {'path': path, 'message': message}


def field_path(parts):
    result = ''
    for part in parts:
        result += f'[{part}]' if isinstance(part, int) else ('.' if result else '') + part
    return result or '$'


def schema_check(value, filename):
    schema = json.loads((DATA / filename).read_text(encoding='utf-8'))
    errors = []
    def finite(item, path=()):
        if isinstance(item, float) and not math.isfinite(item):
            errors.append(fail(field_path(path), 'Требуется конечное число'))
        elif isinstance(item, dict):
            for k, v in item.items(): finite(v, (*path, k))
        elif isinstance(item, list):
            for k, v in enumerate(item): finite(v, (*path, k))
    finite(value)
    for e in Draft202012Validator(schema).iter_errors(value):
        messages = {
            'required': 'Отсутствует обязательное поле: ' + str(e.validator_value),
            'type': 'Неверный тип, требуется: ' + str(e.validator_value),
            'minimum': 'Значение должно быть не меньше ' + str(e.validator_value),
            'minLength': 'Введите непустую строку',
            'enum': 'Допустимые значения: ' + str(e.validator_value),
            'additionalProperties': 'Обнаружены лишние поля: структура и политики неизменны',
            'not': 'Нельзя одновременно задавать прямое время и множитель',
            'minItems': 'Недостаточно элементов', 'maxItems': 'Слишком много элементов',
            'maximum': 'Превышено допустимое значение', 'uniqueItems': 'Элементы должны быть уникальны',
        }
        errors.append(fail(field_path(e.absolute_path), messages.get(e.validator, 'Нарушена схема документа')))
    if errors: raise Invalid(errors)


def validate_process(process):
    schema_check(process, 'process.schema.json')
    errors, seen = [], set()
    ids = {s['step_id'] for s in process['steps']}
    for i, s in enumerate(process['steps']):
        path = f'steps[{i}]'
        if s['step_id'] in seen: errors.append(fail(path + '.step_id', 'Идентификатор этапа повторяется'))
        seen.add(s['step_id'])
        for j, target in enumerate(s['next_steps']):
            if target not in ids: errors.append(fail(f'{path}.next_steps[{j}]', f'Этап {target} не найден'))
        expected = [process['steps'][i+1]['step_id']] if i+1 < len(process['steps']) else []
        if s['next_steps'] != expected:
            errors.append(fail(path + '.next_steps', f'Линейная цепочка требует {expected}'))
    if errors: raise Invalid(errors)


def validate_scenario(process, scenario):
    schema_check(scenario, 'to_be.schema.json')
    errors, seen = [], set()
    steps = {s['step_id']: s for s in process['steps']}
    if scenario['process_id'] != process['process_id']:
        errors.append(fail('process_id', 'Сценарий относится к другому процессу'))
    for i, o in enumerate(scenario['step_overrides']):
        path = f'step_overrides[{i}]'
        if o['step_id'] in seen: errors.append(fail(path + '.step_id', 'Этап повторяется в сценарии'))
        seen.add(o['step_id'])
        s = steps.get(o['step_id'])
        if not s:
            errors.append(fail(path + '.step_id', 'Такого этапа нет в исходном процессе'))
            continue
        for key in ('rationale', 'processing_assumption', 'waiting_assumption', 'human_control'):
            if key in o and not o[key].strip(): errors.append(fail(path + '.' + key, 'Введите содержательное обоснование'))
        if s['automation_policy'] == 'manual_only':
            if o['technology'] not in ('manual', 'none'):
                errors.append(fail(path + '.technology', 'Ручной этап допускает только manual или none'))
            proposed = o.get('processing_min', s['processing_min'] * o.get('processing_factor', 1))
            if proposed != s['processing_min']:
                errors.append(fail(path + '.processing_min', 'Активное время ручного этапа в MVP должно остаться исходным'))
        if s['automation_policy'] == 'human_review' and o['technology'] not in ('manual', 'none'):
            control = o.get('human_control', '').strip()
            if len(control) < 12 or control.lower() in ('контроль человека', 'human review'):
                errors.append(fail(path + '.human_control', 'Укажите конкретного исполнителя или способ проверки результата'))
    if errors: raise Invalid(errors)
