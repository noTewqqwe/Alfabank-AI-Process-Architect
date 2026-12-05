import json
from pathlib import Path
from .main import analyze, read
from .calculator import compare

if __name__ == '__main__':
    out = Path('docs/examples'); out.mkdir(parents=True,exist_ok=True)
    process = read('processes/P001.json')
    values = {'analysis':analyze(process), 'comparison':compare(process,read('scenario_P001_to_be.json')),
              'validation-error':{'errors':[{'path':'steps[2].next_steps[0]','message':'Этап s9 не найден'}]}}
    for name,value in values.items(): (out/f'{name}.json').write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
