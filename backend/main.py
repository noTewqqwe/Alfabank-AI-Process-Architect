import json
from pathlib import Path
from typing import Any
from fastapi import FastAPI, Body
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from .validation import DATA, Invalid, validate_process, validate_scenario
from .calculator import calculate, compare
from .rules import analyze_rules
from . import local_llm

app = FastAPI(title='AI Process Architect', version='1.0.0')


@app.exception_handler(Invalid)
async def invalid_handler(request, exc):
    return JSONResponse(status_code=422, content={'errors': exc.errors})


@app.exception_handler(RequestValidationError)
async def request_handler(request, exc):
    return JSONResponse(status_code=422, content={'errors': [{'path': '$', 'message': 'Неверный JSON или отсутствует тело запроса'}]})


def read(name):
    return json.loads((DATA / name).read_text(encoding='utf-8'))


@app.get('/api/examples')
def examples():
    return [{k: p[k] for k in ('process_id', 'name')} for p in (read(f'processes/{id}.json') for id in ('P001', 'P002', 'P003'))]


@app.get('/api/examples/{process_id}')
def example(process_id: str):
    if process_id not in ('P001', 'P002', 'P003'):
        return JSONResponse(status_code=404, content={'errors': [{'path': 'process_id', 'message': 'Пример не найден'}]})
    return read(f'processes/{process_id}.json')


@app.get('/api/example-scenario')
def example_scenario():
    return read('scenario_P001_to_be.json')


@app.post('/api/processes/validate')
def validate(process: Any = Body(...)):
    validate_process(process)
    return {'valid': True}


@app.post('/api/processes/analyze')
def analyze(process: Any = Body(...)):
    validate_process(process)
    recommendations, scenario = analyze_rules(process)
    validate_scenario(process, scenario)
    return dict(process=process, kpi=calculate(process['steps'], process), recommendations=recommendations, suggested_scenario=scenario)


@app.post('/api/scenarios/compare')
def comparison(payload: Any = Body(...)):
    if not isinstance(payload, dict) or set(payload) != {'process', 'scenario'}:
        raise Invalid([{'path': '$', 'message': 'Передайте только process и scenario целиком'}])
    return compare(payload['process'], payload['scenario'])


@app.get('/api/llm/status')
def llm_status():
    return local_llm.status()


@app.post('/api/processes/analyze-ai')
def analyze_ai(payload: Any = Body(...)):
    if not isinstance(payload, dict) or set(payload) != {'process', 'step_id'} or not isinstance(payload['step_id'], str):
        raise Invalid([{'path': '$', 'message': 'Передайте process и строку step_id выбранного этапа'}])
    return local_llm.refine(payload['process'], payload['step_id'])


dist = Path(__file__).resolve().parents[1] / 'frontend' / 'dist'
if dist.exists(): app.mount('/', StaticFiles(directory=dist, html=True), name='frontend')
