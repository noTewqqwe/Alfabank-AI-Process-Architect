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
| GET | /api/llm/status | → `{ready, model, message}` для локального Ollama |
| POST | /api/processes/analyze-ai | `{process, step_id}` → `{source, model, cached, message, recommendation}` |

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

## Необязательная локальная LLM

`source: "ollama"` означает настоящий проверенный ответ локальной модели.
`source: "rules"` означает резервный ответ правил: модель недоступна, занята,
не уложилась в 120 секунд или её ответ отклонён. Это успешный HTTP 200 с пояснением,
а не замаскированный ответ AI. Некорректный процесс/step_id по-прежнему даёт 422.

Модель анализирует один этап за запрос. Рекомендация содержит исходный фактический
`signal`, `source: "ollama"` и `evidence_fields` — имена доступных исходных полей,
на которые ссылается модель. Сервер проверяет схему, технологию и контроль человека.
Это не доказывает фактическую корректность свободного текста: его проверяет аналитик.
Для human_review в формате ответа обязательно развёрнутое описание контроля;
одного названия должности недостаточно. Пример для модели подбирается по политике
и типу этапа, а не идентификатору процесса. classic_ml доступно только при явном
упоминании размеченной истории/обучающей выборки в описании процесса или этапа.
Модель может предложить `processing_min` и `waiting_min` как прямые неотрицательные
значения, каждое с отдельным `processing_assumption` / `waiting_assumption`.
Во внутреннем ответе модели null означает отсутствие оценки; в итоговом proposal
соответствующие поля отсутствуют, исходное время сохраняется. Оценка, совпавшая
с исходным временем, также не добавляет override. Множители LLM не принимает,
но пользователь по-прежнему может выбрать множитель в редакторе сценария.
У ручных этапов LLM не может изменить активное время; ожидание требует независимой гипотезы.
Предложение отклоняется целиком, если нарушена схема или контроль, изменено ручное
активное время, получено отрицательное/нечисловое/неконечное значение либо технология
противоречит изменению. Если само решение корректно, но отдельная оценка времени
не обоснована, она не включается в итоговый proposal: для этого показателя остаётся
As-Is. Рекомендация содержит `estimate_notes: {processing?: string, waiting?: string}`
с пояснением для интерфейса. Независимая обоснованная оценка другого показателя
сохраняется. Это нормализация черновика LLM до создания сценария, а не исправление
введённого пользователем сценария: последний по-прежнему проверяется и отклоняется целиком.
Технология none не должна менять времена. Уточнение не заменяет принятый сценарий
до нажатия «Применить вариант». Модель не рассчитывает KPI и денежный эффект.

Генерация вызывается только явной кнопкой; повторный пересчёт KPI не вызывает LLM.
При некорректном ответе выполняется не более одной корректирующей попытки с конкретным
пояснением от валидатора. Обе попытки используют общий бюджет 120 секунд.
Если исправление не удалось, ответ остаётся source=rules; необязательное поле
failure_reason сообщает категорию ошибки, например human_control или time_assumption.
Некорректный вариант не кэшируется и не попадает в сценарий.
В памяти API кэшируется до 64 успешных ответов на 10 минут. Одновременно выполняется
одна генерация. HTTP-клиент обращается только к 127.0.0.1:11434 и не использует прокси.
