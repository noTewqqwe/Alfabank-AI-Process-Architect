"""Explainable proposals. No process identifiers or names used in decisions."""
THRESHOLDS = dict(active_min=5, error_rate=0.03, queue_min=30, queue_ratio=3, processing_factor=0.6, waiting_factor=0.9)
TECH = {
    'data_entry': ('rules_api', 'Структурированные поля можно передавать через API без повторного ввода'),
    'rule_check': ('rules_api', 'Фиксированные проверки подходят для детерминированных правил и API'),
    'data_lookup': ('rules_api', 'Поиск в структурированном источнике можно выполнять через интеграцию'),
    'document_analysis': ('ocr_llm_human_review', 'Извлечение сведений из документов сокращает ручной перенос; специалист проверяет результат'),
    'reporting': ('template_automation', 'Сборку повторяемого отчёта можно выполнить по шаблону'),
    'notification': ('template_automation', 'Повторяемое уведомление можно формировать и отправлять по шаблону'),
}


def is_stable_automated(step):
    context = step.get('description', '').lower()
    return ('сервис' in step['role'].lower() or 'автоматизирован' in context or 'стабильный api' in context) and step['processing_min'] < THRESHOLDS['active_min'] and 'error_rate' in step and step['error_rate'] < THRESHOLDS['error_rate']


def analyze_rules(process):
    recommendations, overrides = [], []
    for s in process['steps']:
        t = THRESHOLDS
        stable_service = is_stable_automated(s)
        eligible = s['processing_min'] >= t['active_min'] or s.get('error_rate', 0) >= t['error_rate']
        technology, rationale = 'none', 'Существенного сигнала для автоматизации нет; сохранить текущие параметры'
        if s['automation_policy'] == 'manual_only':
            technology, rationale = 'manual', f"Ответственное решение остаётся у исполнителя «{s['role']}»"
        elif eligible and not stable_service:
            technology, rationale = TECH.get(s['action_type'], ('none', 'Недостаточно оснований для выбора технологии; требуется исследование операции'))
        if stable_service: rationale = 'Операция уже автоматизирована, короткая и с низкой частотой ошибок; сохранить как есть'
        proposal = dict(step_id=s['step_id'], technology=technology, rationale=rationale)
        if technology not in ('manual', 'none'):
            proposal.update(processing_factor=t['processing_factor'], processing_assumption='Гипотеза: интеграция или шаблон сокращает ручную работу на 40%; подтвердить замером пилота')
            if s['automation_policy'] == 'human_review' or technology == 'ocr_llm_human_review':
                proposal['human_control'] = f"{s['role']}: сверяет результат с первоисточником и подтверждает его до следующего этапа"
        queue = s['waiting_min'] >= t['queue_min'] and s['waiting_min'] >= s['processing_min']*t['queue_ratio']
        if queue:
            proposal.update(waiting_factor=t['waiting_factor'], waiting_assumption=f"Организационная гипотеза: {s['role']} использует выделенное окно разбора очереди; ожидание уменьшается на 10%. Проверить пилотом, выполнение и право решения остаются у роли")
        signal = f"Работа {s['processing_min']} мин; ожидание {s['waiting_min']} мин; исполнитель: {s['role']}"
        if 'error_rate' in s: signal += f"; ошибки {s['error_rate']*100:g}%"
        if s.get('description'): signal += '; контекст: ' + s['description']
        if queue: signal += '; очередь превышает пороги 30 мин и 3× активного времени'
        limitation = {'manual_only': 'Выполнение и активное время остаются ручными; возможна только организация очереди',
                      'human_review': 'Автоматизированный результат требует проверки ответственным исполнителем',
                      'allow': 'Проверить доступность API, качество источника и стоимость внедрения'}[s['automation_policy']]
        effect = ('Гипотеза: активное время × 0.6. ' if 'processing_factor' in proposal else 'Активное время без изменений. ')
        effect += 'Ожидание × 0.9 по отдельной организационной гипотезе.' if queue else 'Ожидание без изменений.'
        recommendations.append(dict(step_id=s['step_id'], signal=signal, technology=technology, rationale=rationale,
                                    limitation=limitation, effect_hypothesis=effect, proposal=proposal))
        overrides.append(proposal)
    return recommendations, dict(scenario_id='suggested', process_id=process['process_id'], name='Предложения: требуют подтверждения аналитиком', step_overrides=overrides)
