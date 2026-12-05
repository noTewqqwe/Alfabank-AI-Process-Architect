# Контракт API v1

Сервер не хранит состояние. JSON, UTF-8. Все ошибки проверки: HTTP 422,
`{"errors":[{"path":"steps[2].next_steps[0]","message":"Этап s9 не найден"}]}`.
Сценарий отклоняется целиком. Времена в минутах на экземпляр; округление только в UI.

| Метод | Путь | Тело / ответ |
|---|---|---|
| GET | /api/examples | → `[{"process_id":"P001","name":"…"}]` |
| GET | /api/examples/{process_id} | → исходный процесс, 404 если отсутствует |
| POST | /api/processes/validate | процесс → `{"valid":true}` |
| POST | /api/processes/analyze | процесс → `process, kpi, recommendations, suggested_scenario` |
| POST | /api/scenarios/compare | `{"process":…, "scenario":…}` → `comparison_context, as_is, to_be, delta` |
| GET | /api/example-scenario | → оригинальный учебный сценарий P001 |

Типы запросов: оригинальные `data/process.schema.json` и `data/to_be.schema.json`.
`as_is` и `to_be`: `{steps: Step[], kpi: KPI}`. To-Be дополнительно содержит
`technology` и `rationale` у каждого этапа. Исходные роли, политики, связи сохраняются.

KPI: `active_minutes`, `waiting_minutes`, `cycle_minutes`, `monthly_labor_hours`,
`monthly_labor_cost_rub`.
Delta: `active_saved_per_case_min`, `cycle_saved_per_case_min`,
`monthly_labor_hours_saved`, `gross_labor_saving_rub_per_month`,
`active_reduction_percent`, `cycle_reduction_percent`. Проценты при нулевой базе: null.

Рекомендация: `step_id, signal, technology, rationale, limitation, effect_hypothesis,
proposal`. Proposal — валидный step_override; принятие требует действия пользователя.

Пример успешного анализа (фрагмент):
```json
{"kpi":{"active_minutes":68,"waiting_minutes":245,"cycle_minutes":313,"monthly_labor_hours":1133.3333333333333,"monthly_labor_cost_rub":1360000},"recommendations":[{"step_id":"s3","signal":"Работа 12 мин; ожидание 8 мин","technology":"rules_api","rationale":"Проверка по фиксированным правилам","limitation":"Проверить качество источника","effect_hypothesis":"Гипотеза: активное время × 0.6; очередь без изменений","proposal":{"step_id":"s3","technology":"rules_api","rationale":"Проверка по фиксированным правилам","processing_factor":0.6,"processing_assumption":"Гипотеза: интеграция сокращает ручную сверку; проверить пилотом"}}]}
```

Пример сравнения P001 с оригинальным сценарием (фрагмент):
```json
{"comparison_context":{"monthly_volume":1000,"hourly_cost_rub":1200},"as_is":{"kpi":{"active_minutes":68,"waiting_minutes":245,"cycle_minutes":313,"monthly_labor_hours":1133.3333333333333,"monthly_labor_cost_rub":1360000}},"to_be":{"kpi":{"active_minutes":42,"waiting_minutes":206,"cycle_minutes":248,"monthly_labor_hours":700,"monthly_labor_cost_rub":840000}},"delta":{"active_saved_per_case_min":26,"cycle_saved_per_case_min":65,"monthly_labor_hours_saved":433.3333333333333,"gross_labor_saving_rub_per_month":520000,"active_reduction_percent":38.23529411764706,"cycle_reduction_percent":20.766773162939298}}
```

Полные ответы сохраняются проверкой `python -m backend.export_examples` в `docs/examples/`.
Интерактивная OpenAPI-документация после запуска: http://127.0.0.1:8000/docs.
