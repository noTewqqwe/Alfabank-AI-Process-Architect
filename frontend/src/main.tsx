import React, {useEffect, useRef, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {Upload, Layers, RotateCcw, Check, X, FileJson, Download, Timer, Clock3, CircleAlert, Sparkles, LoaderCircle} from 'lucide-react';
import {api, ApiError} from './api';
import type {Analysis, Comparison, FieldError, Override, Scenario, Step, Technology} from './types';
import {applyRecommendation, chooseRecommendation, collectRecommendations, previewStepTimes} from './recommendations';
import type {AIRecommendations, RecommendationSources} from './recommendations';
import './style.css';

const fmt=(n:number|null, digits=2)=>n===null?'не определено':new Intl.NumberFormat('ru-RU',{maximumFractionDigits:digits}).format(n);
const technologies:Record<Technology,string>={manual:'Ручная операция',rules_api:'Правила и API',rpa:'RPA',classic_ml:'Классическое ML',ocr_llm_human_review:'OCR / LLM с проверкой',llm_assistant:'LLM-помощник',template_automation:'Автоматизация по шаблону',none:'Оставить как есть'};
const policies={allow:'Можно автоматизировать',human_review:'Нужен контроль человека',manual_only:'Только вручную'};
const empty=(id:string):Scenario=>({scenario_id:'draft',process_id:id,name:'Сценарий аналитика',step_overrides:[]});

function timeChanged(before: Step, after: Step) {
  return before.processing_min !== after.processing_min || before.waiting_min !== after.waiting_min;
}

function ComparedTime({before, after, label}: {before: number; after: number; label: string}) {
  const difference = after - before;
  const direction = difference < 0 ? 'reduced' : difference > 0 ? 'increased' : '';
  return <span className={'compared-time ' + direction}>
    <span className="compared-time-label">{label}</span>
    <strong>{fmt(after)}</strong>
    <small>{difference === 0 ? 'без изменений' : `${difference > 0 ? '+' : '−'}${fmt(Math.abs(difference), 6)} мин`}</small>
  </span>;
}

function App(){
 const [examples,setExamples]=useState<{process_id:string;name:string}[]>([]),[analysis,setAnalysis]=useState<Analysis|null>(null),[scenario,setScenario]=useState<Scenario|null>(null),[comparison,setComparison]=useState<Comparison|null>(null),[errors,setErrors]=useState<FieldError[]>([]),[busy,setBusy]=useState(false),[selected,setSelected]=useState<string|null>(null),[view,setView]=useState<'analysis'|'compare'>('analysis'),[dirty,setDirty]=useState(false);
 const processFile=useRef<HTMLInputElement>(null),scenarioFile=useRef<HTMLInputElement>(null);
 const [aiBusy,setAiBusy]=useState(false);
 const [aiNotices,setAiNotices]=useState<Partial<Record<string,string>>>({});
 const [aiRecommendations,setAiRecommendations]=useState<AIRecommendations>({});
 const [recommendationSources,setRecommendationSources]=useState<RecommendationSources>({});
 const [aiBusyStep,setAiBusyStep]=useState<string|null>(null);
 const activeProcess=useRef<Analysis['process']|null>(null);
 useEffect(()=>{api.examples().then(setExamples).catch(showError)},[]);
 function showError(e:unknown){setErrors(e instanceof ApiError?e.errors:[{path:'Файл',message:e instanceof SyntaxError?'Некорректный JSON. Исправьте синтаксис и выберите файл снова.':String(e)}]);}
 async function load(value:unknown){setBusy(true);setErrors([]);try{const a=await api.analyze(value);activeProcess.current=a.process;setAnalysis(a);setScenario(empty(a.process.process_id));setComparison(null);setSelected(a.process.steps[0].step_id);setView('analysis');setDirty(false);setAiNotices({});setAiRecommendations({});setRecommendationSources({});}catch(e){showError(e)}finally{setBusy(false)}}
 async function refineSelected(){
   if(!analysis||!selected||busy)return;
   const snapshot=analysis.process,stepId=selected;
   setBusy(true);setAiBusy(true);setAiBusyStep(stepId);setErrors([]);
   setAiNotices(current=>({...current,[stepId]:undefined}));
   try{
     const result=await api.refine(snapshot,stepId);
     if(activeProcess.current!==snapshot)return;
     if(result.source==='ollama'){
       setAiRecommendations(current=>({...current,[stepId]:result.recommendation}));
     }else{
       const message=result.failure_reason==='human_control'?
         'LLM не описала обязательную проверку человеком. Вариант не применён — можно повторить запрос или выбрать «По правилам».':
         result.failure_reason==='time_assumption'?
         'LLM не смогла обосновать изменение времени. Вариант не применён — можно повторить запрос или выбрать «По правилам».':
         result.message.includes('не вызывается')?
         'Этап уже работает стабильно. Отдельный вариант LLM не нужен — можно использовать рекомендацию по правилам.':
         result.message.includes('занята')?'LLM сейчас занята. Попробуйте ещё раз немного позже.':
         result.message.includes('120 секунд')?'Не удалось дождаться ответа. Повторите запрос или выберите вариант по правилам.':
         result.message.includes('не запущена')||result.message.includes('не найдена')?
         'Локальная LLM недоступна. Запустите AI-сервис и повторите запрос.':
         'Не удалось получить подходящую рекомендацию. Повторите запрос или выберите вариант по правилам.';
       setAiNotices(current=>({...current,[stepId]:message}));
     }
   }catch(e){setAiNotices(current=>({...current,[stepId]:'Не удалось получить ответ. Проверьте подключение к приложению и повторите запрос.'}));}
   finally{setBusy(false);setAiBusy(false);setAiBusyStep(null)}
 }
 async function loadExample(id:string){setBusy(true);try{await load(await api.example(id))}catch(e){showError(e);setBusy(false)}}
 function update(next:Scenario){setScenario(next);setDirty(true);}
 async function compare(next=scenario){if(!analysis||!next)return;setBusy(true);setErrors([]);try{const c=await api.compare(analysis.process,next);setScenario(next);setComparison(c);setDirty(false);setView('compare')}catch(e){setDirty(true);showError(e)}finally{setBusy(false)}}
 async function importFile(file:File|undefined,kind:'process'|'scenario'){if(!file||busy)return;try{const value=JSON.parse(await file.text());if(kind==='process')await load(value);else await compare(value)}catch(e){showError(e)}}
 function patch(id:string,changes:Partial<Override>){if(!scenario)return;const current=scenario.step_overrides.find(o=>o.step_id===id)??{step_id:id,technology:'none' as Technology,rationale:'Пользовательская гипотеза'};update({...scenario,step_overrides:[...scenario.step_overrides.filter(o=>o.step_id!==id),{...current,...changes}]})}
 function timeMode(id:string,metric:'processing'|'waiting',mode:string){if(!scenario||!analysis)return;const o={...(scenario.step_overrides.find(o=>o.step_id===id)??{step_id:id,technology:'none' as Technology,rationale:'Пользовательская гипотеза'})};delete o[`${metric}_min`];delete o[`${metric}_factor`];delete o[`${metric}_assumption`];if(mode!=='unchanged'){o[`${metric}_${mode as 'min'|'factor'}`]=mode==='factor'?1:analysis.process.steps.find(s=>s.step_id===id)![`${metric}_min`];o[`${metric}_assumption`]=''}update({...scenario,step_overrides:[...scenario.step_overrides.filter(x=>x.step_id!==id),o]})}
 function reset(){if(!analysis)return;setScenario(empty(analysis.process.process_id));setComparison(null);setDirty(false);setErrors([]);}
 const p=analysis?.process,step=p?.steps.find(s=>s.step_id===selected),ruleRec=analysis?.recommendations.find(r=>r.step_id===selected),override=scenario?.step_overrides.find(o=>o.step_id===selected);
 const recommendationSource=selected?(recommendationSources[selected]??'rules'):'rules';
 const rec=selected&&analysis?chooseRecommendation(selected,analysis.recommendations,aiRecommendations,recommendationSources):undefined;
 const selectedRecommendations=collectRecommendations(analysis?.recommendations??[],aiRecommendations,recommendationSources);
 const context=scenario?.comparison_context;
 return <div className="app">
  <header className="app-header">
    <a className="brand" href="#"><Layers size={23} strokeWidth={1.7}/> Process Architect</a>
    <span className="local-label">Локальная обработка данных</span>
  </header>
  <main className="content" aria-busy={busy}>
    <div className="page-title"><h1>Анализ процесса</h1><p>Изучите этапы, настройте изменения и сравните результат.</p></div>
    <input aria-label="JSON процесса" ref={processFile} type="file" accept=".json,application/json" hidden onChange={e=>{importFile(e.target.files?.[0],'process');e.target.value=''}}/>
    <input aria-label="JSON сценария" ref={scenarioFile} type="file" accept=".json,application/json" hidden onChange={e=>{importFile(e.target.files?.[0],'scenario');e.target.value=''}}/>
    {errors.length>0&&<section className="errors" role="alert"><div><strong>Проверьте данные</strong><button className="icon-button" aria-label="Закрыть ошибку" onClick={()=>setErrors([])}><X size={18}/></button></div>{errors.map((e,i)=><p key={i}><code>{e.path}</code> — {e.message}</p>)}<p>Исправьте указанные поля и повторите загрузку или пересчёт.</p></section>}
    <section className="import-panel" aria-label="Загрузка процесса" onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();if(!busy)importFile(e.dataTransfer.files[0],'process')}}>
      <div className="import-row"><div><h2>{p?'Загрузить другой процесс':'Загрузить процесс'}</h2><p>Выберите JSON-файл или перетащите его в этот блок.</p></div><button className="button primary" disabled={busy} onClick={()=>processFile.current?.click()}><Upload size={17}/> Выбрать файл</button></div>
      <div className="examples"><span>Примеры:</span>{examples.map(e=><button disabled={busy} className={'example-button'+(p?.process_id===e.process_id?' active':'')} key={e.process_id} onClick={()=>loadExample(e.process_id)}>{e.name}<small>{e.process_id}</small></button>)}</div>
    </section>
    <div className="loading" role="status" aria-live="polite">{busy&&!aiBusy?'Проверяем данные и рассчитываем показатели…':''}</div>
    {!analysis?<section className="empty-state"><h2>Начните с файла или примера</h2><p>Здесь появятся цепочка этапов, время работы и ожидания,<br className="desktop-break"/> рекомендации и сравнение исходного процесса с вашим сценарием.</p></section>:p&&scenario&&<>
      <section className="process-heading"><div><p className="metadata">{p.process_id}</p><h2>{p.name}</h2>{p.description&&<p className="process-description">{p.description}</p>}</div><span className="validation-status"><Check size={16}/> Проверено · {p.steps.length} этапов · {p.steps.length-1} связей</span></section>
      <section className="metrics" aria-label="Исходные показатели As-Is">{([
        ['Активная работа',analysis.kpi.active_minutes,'мин / экземпляр'],['Ожидание',analysis.kpi.waiting_minutes,'мин / экземпляр'],['Полный цикл',analysis.kpi.cycle_minutes,'мин / экземпляр'],['Трудозатраты',analysis.kpi.monthly_labor_hours,'часов / месяц'],
      ] as const).map(([label,value,unit])=><div className="metric" key={label}><span>{label}</span><strong>{fmt(value)}</strong><small>{unit}</small></div>)}</section>
      <div className="original-context"><span>Исходный объём <b>{fmt(p.monthly_volume)} экз./мес.</b></span><span>Ставка <b>{fmt(p.hourly_cost_rub)} ₽/ч</b></span><span>Стоимость труда <b>{fmt(analysis.kpi.monthly_labor_cost_rub)} ₽/мес.</b></span></div>
      <section className="workspace">
        <div className="tabs" role="tablist" aria-label="Представление процесса"><button id="analysis-tab" role="tab" aria-selected={view==='analysis'} aria-controls="analysis-panel" onClick={()=>setView('analysis')}>Этапы и рекомендации</button><button id="compare-tab" role="tab" aria-selected={view==='compare'} aria-controls="compare-panel" onClick={()=>setView('compare')}>Сравнение {comparison&&dirty&&<span className="tab-note">есть изменения</span>}</button></div>
        {view==='analysis'?<div id="analysis-panel" role="tabpanel" aria-labelledby="analysis-tab" className="process-layout">
          <nav className="steps-panel" aria-label="Последовательность этапов"><div className="steps-heading"><h3>Этапы процесса</h3><span>Работа / ожидание, мин</span></div><ol className="steps">{p.steps.map((s,i)=><li key={s.step_id}><button className={'step-button'+(selected===s.step_id?' selected':'')} aria-current={selected===s.step_id?'step':undefined} onClick={()=>setSelected(s.step_id)}><span className="step-index">{i+1}</span><span className="step-body"><strong>{s.name}</strong><span className="step-role">{s.role}</span><span className="step-times"><span>{fmt(s.processing_min)} / {fmt(s.waiting_min)} мин</span>{scenario.step_overrides.some(o=>o.step_id===s.step_id)&&<span className="edited-mark">В сценарии</span>}</span><span className="step-policy">{policies[s.automation_policy]}</span></span></button></li>)}</ol></nav>
          {step&&ruleRec&&<div className="step-detail">
            <div className="detail-title"><p className="metadata">Этап {p.steps.indexOf(step)+1}</p><h3>{step.name}</h3></div>
            <section className="observation" aria-label="Исходные данные этапа">
              <div className="observation-heading"><h4>Что видно из данных</h4><span>Исходные данные · As-Is</span></div>
              <dl className="observation-metrics">
                <div><dt><Timer size={16}/> Активная работа</dt><dd>{fmt(step.processing_min)}<span>мин / экземпляр</span></dd></div>
                <div><dt><Clock3 size={16}/> Ожидание</dt><dd>{fmt(step.waiting_min)}<span>мин / экземпляр</span></dd></div>
                <div><dt><CircleAlert size={16}/> Частота ошибок</dt><dd className={step.error_rate===undefined?'not-provided':''}>{step.error_rate===undefined?'Не указана':`${fmt(step.error_rate*100)} %`}<span>{step.error_rate===undefined?'нет данных в файле':'диагностический показатель'}</span></dd></div>
              </dl>
              <dl className="observation-context"><div><dt>Исполнитель</dt><dd>{step.role}</dd></div><div className="automation-row"><dt>Автоматизация</dt><dd>{policies[step.automation_policy]}</dd></div>{step.description&&<div><dt>Контекст</dt><dd>{step.description}</dd></div>}</dl>
              <details className="analysis-signal"><summary>Полный сигнал анализа</summary><p>{ruleRec.signal}</p></details>
            </section>
            <section className="recommendation" aria-label="Выбор рекомендации">
              <div className="recommendation-options"><h4>Вариант рекомендации</h4><div className="source-switch" role="group" aria-label="Источник рекомендации">
                <button aria-pressed={recommendationSource==='rules'} onClick={()=>setRecommendationSources(current=>({...current,[step.step_id]:'rules'}))}><Layers size={15}/> По правилам</button>
                <button aria-pressed={recommendationSource==='llm'} onClick={()=>setRecommendationSources(current=>({...current,[step.step_id]:'llm'}))}><Sparkles size={15}/> LLM</button>
              </div></div>
              {rec?<div className="recommendation-result">
                <div className="recommendation-heading"><h3>{technologies[rec.technology]}</h3><button className="button primary" disabled={busy} onClick={()=>update(applyRecommendation(scenario,rec.proposal))}>Применить вариант</button></div>
                <p>{rec.rationale}</p><dl className="reasoning"><div><dt>Ограничение</dt><dd>{rec.limitation}</dd></div><div><dt>Гипотеза эффекта</dt><dd>{rec.effect_hypothesis}</dd></div></dl>
                <section className="recommendation-estimates" aria-label="Предварительная оценка времени">
                  <div className="estimates-heading"><h4>Оценка времени</h4><span>Предварительная гипотеза</span></div>
                  <p>Минуты на экземпляр. После применения значения и допущения можно изменить в редакторе ниже.</p>
                  <div className="estimates-grid">{(['processing','waiting'] as const).map(metric=>{
                    const key=`${metric}_min` as const;
                    const after=previewStepTimes(step,rec.proposal)[key];
                    const assumption=rec.proposal[`${metric}_assumption`];
                    return <div className="estimate-item" key={metric}>
                      <span className="estimate-baseline">As-Is: {fmt(step[key])} мин</span>
                      <ComparedTime before={step[key]} after={after} label={metric==='processing'?'Работа To-Be':'Ожидание To-Be'}/>
                      <p className={'estimate-assumption'+(rec.estimate_notes?.[metric]?' estimate-preserved':'')}>{rec.estimate_notes?.[metric]||assumption||'Отдельное изменение не предложено — сохраняется исходное время.'}</p>
                    </div>;
                  })}</div>
                </section>
                {recommendationSource==='llm'&&<div className="llm-result-actions"><span>Предложение готово к проверке</span><button className="text-button" disabled={busy} onClick={refineSelected}>Запросить снова</button></div>}
              </div>:<div className="llm-empty"><span className="llm-symbol"><Sparkles size={23} strokeWidth={1.6}/></span><h3>Ещё один взгляд на этап</h3><p>LLM учтёт описание и ограничения этапа<br className="desktop-break"/> и предложит альтернативный вариант.</p><button className="button secondary" disabled={busy} onClick={refineSelected}><Sparkles size={16}/> Получить рекомендацию</button></div>}
              {recommendationSource==='llm'&&aiBusyStep===step.step_id&&<p className="llm-progress" role="status"><LoaderCircle size={16} className="loading-spinner"/> Готовим рекомендацию. Это может занять до двух минут.</p>}
              {recommendationSource==='llm'&&aiNotices[step.step_id]&&<p className="llm-feedback" role="status"><CircleAlert size={16}/><span>{aiNotices[step.step_id]}</span></p>}
              <p className="recommendation-hint">Переключение меняет только просмотр. Выбранный вариант попадёт в сценарий после применения.</p>
            </section>
            <fieldset className="editor" disabled={busy}><legend>Ваши допущения To-Be</legend><p className="editor-caption">{override?'Изменения добавлены в сценарий. Пересчитайте, чтобы оценить эффект.':'Параметры пока не менялись. Примените рекомендацию или задайте изменения вручную.'}</p>
              <div className="editor-grid"><label>Технология<select value={override?.technology??'none'} onChange={e=>patch(step.step_id,{technology:e.target.value as Technology})}>{Object.entries(technologies).filter(([k])=>step.automation_policy!=='manual_only'||['manual','none'].includes(k)).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label><label>Обоснование выбора<textarea value={override?.rationale??''} placeholder="Почему это решение подходит этапу" onChange={e=>patch(step.step_id,{rationale:e.target.value})}/></label></div>
              <div className="time-editors">{(['processing','waiting'] as const).map(metric=>{const mode=override?.[`${metric}_min`]!==undefined?'min':override?.[`${metric}_factor`]!==undefined?'factor':'unchanged';const title=metric==='processing'?'Активная работа':'Ожидание';const manual=metric==='processing'&&step.automation_policy==='manual_only';return <section className="time-editor" key={metric}><h4>{title}</h4><p className="field-note">As-Is: {fmt(step[`${metric}_min`])} мин / экземпляр</p><label>Способ изменения<select disabled={manual} value={mode} onChange={e=>timeMode(step.step_id,metric,e.target.value)}><option value="unchanged">Без изменений</option><option value="min">Прямое значение, мин</option><option value="factor">Множитель к As-Is</option></select></label>{manual&&<p className="field-note">Активное время ручного этапа сохраняется.</p>}{mode!=='unchanged'&&<><label>{mode==='min'?'Новое время, мин / экземпляр':'Множитель к исходному времени'}<input type="number" min="0" step="any" aria-label={`${title}: ${mode==='min'?'минуты':'множитель'}`} value={override?.[`${metric}_${mode}`]??''} onChange={e=>patch(step.step_id,{[`${metric}_${mode}`]:e.target.value===''?undefined:Number(e.target.value)})}/></label><label>{metric==='processing'?'Допущение об активной работе':'Отдельное допущение об ожидании'}<textarea value={override?.[`${metric}_assumption`]??''} placeholder="За счёт чего изменится время?" onChange={e=>patch(step.step_id,{[`${metric}_assumption`]:e.target.value})}/></label></>}</section>})}</div>
              {(step.automation_policy==='human_review'||override?.technology==='ocr_llm_human_review')&&<label className="human-control">Кто и как проверяет результат<textarea value={override?.human_control??''} placeholder="Укажите роль, сверку с источником и подтверждение" onChange={e=>patch(step.step_id,{human_control:e.target.value})}/></label>}
              {override&&<button className="text-button" onClick={()=>update({...scenario,step_overrides:scenario.step_overrides.filter(o=>o.step_id!==step.step_id)})}>Убрать изменения этапа</button>}
            </fieldset>
          </div>}
        </div>:<div id="compare-panel" role="tabpanel" aria-labelledby="compare-tab" className="comparison">
          <div className="comparison-heading"><div><h3>As-Is и To-Be</h3><p>Те же этапы и ответственные, новые параметры.</p></div><div className="scenario-files"><button className="button secondary" disabled={busy} onClick={()=>scenarioFile.current?.click()}><Upload size={16}/> Загрузить сценарий</button>{p.process_id==='P001'&&<button className="text-button" disabled={busy} onClick={async()=>{setBusy(true);try{await compare(await api.sampleScenario())}catch(e){showError(e)}finally{setBusy(false)}}}><FileJson size={16}/> Пример P001</button>}</div></div>
          {comparison?<>
            <p className={'result-status'+(dirty?' stale':'')} role="status">{dirty?'Предыдущий успешный расчёт. Параметры изменены или отклонены — нажмите «Пересчитать».':'Расчёт соответствует текущему сценарию.'}</p>
            <div className="comparison-legend" aria-label="Обозначения изменений"><span className="legend-reduced">Значение снизилось</span><span className="legend-increased">Значение выросло</span><span className="legend-solution">Решение в сценарии</span></div>
            <div className="table-scroll"><table className="step-comparison"><caption>Время этапов, минуты на экземпляр. Разница у значений To-Be рассчитана относительно As-Is.</caption><thead><tr><th scope="col">Этап</th><th scope="col">As-Is<small>работа / ожидание</small></th><th scope="col">To-Be<small>изменения к As-Is</small></th><th scope="col">Решение To-Be</th></tr></thead><tbody>{comparison.as_is.steps.map((s,i)=>{
              const after=comparison.to_be.steps[i];
              const changed=timeChanged(s,after);
              const assigned=after.technology!==undefined&&after.technology!=='none';
              return <tr key={s.step_id} className={changed?'changed-step':''}>
                <td><button className="table-link" onClick={()=>{setSelected(s.step_id);setView('analysis')}}>{i+1}. {s.name}</button><small>{s.role}</small><span className={'step-change-label'+(changed?' has-changes':'')}>{changed?'Изменено время':assigned?'Решение в сценарии':'Без изменений'}</span></td>
                <td className="number as-is-time">{fmt(s.processing_min)} / {fmt(s.waiting_min)}</td>
                <td><div className="compared-times"><ComparedTime before={s.processing_min} after={after.processing_min} label="Работа"/><ComparedTime before={s.waiting_min} after={after.waiting_min} label="Ожидание"/></div></td>
                <td className={assigned?'solution-assigned':''}>{assigned&&<span className="solution-label">Выбрано в сценарии</span>}{technologies[after.technology??'none']}<small>{after.rationale}</small></td>
              </tr>;
            })}</tbody></table></div>
            <div className="comparison-kpi-heading"><h3>Показатели при единых условиях</h3><p>{fmt(comparison.comparison_context.monthly_volume)} экз./мес. · {fmt(comparison.comparison_context.hourly_cost_rub)} ₽/ч</p></div>
            <div className="table-scroll"><table className="results-table"><thead><tr><th scope="col">Показатель</th><th scope="col">Было</th><th scope="col">Стало</th><th scope="col">Разница<small>было − стало</small></th></tr></thead><tbody>{([
              ['active_minutes','Активная работа, мин/экз.'],['waiting_minutes','Ожидание, мин/экз.'],['cycle_minutes','Полный цикл, мин/экз.'],['monthly_labor_hours','Трудозатраты, ч/мес.'],['monthly_labor_cost_rub','Стоимость труда, ₽/мес.'],
            ] as const).map(([k,label])=>{const delta=comparison.as_is.kpi[k]-comparison.to_be.kpi[k];const direction=delta>0?'reduced':delta<0?'increased':'';return <tr key={k} className={delta!==0?'changed-kpi':''}><th scope="row">{label}</th><td className="number">{fmt(comparison.as_is.kpi[k])}</td><td className={'number changed-value '+direction}>{fmt(comparison.to_be.kpi[k])}</td><td className={'number '+(delta<0?'negative':delta>0?'positive':'')}>{fmt(delta)}</td></tr>})}</tbody></table></div>
            <div className="effect-summary"><div className="saving"><h4>Условная валовая экономия трудозатрат, ₽/мес.</h4><strong className={comparison.delta.gross_labor_saving_rub_per_month<0?'negative':''}>{fmt(comparison.delta.gross_labor_saving_rub_per_month)}</strong></div><dl className="reductions">{([
              ['Сокращение активного времени',comparison.delta.active_reduction_percent],['Сокращение цикла',comparison.delta.cycle_reduction_percent],
            ] as const).map(([label,value])=><div key={label}><dt>{label}</dt><dd className={value!==null&&value<0?'negative':''}>{fmt(value)}{value!==null?' %':''}</dd></div>)}</dl></div>
            <p className="calculation-note">Эффект — гипотеза. Внедрение, лицензии и сопровождение не учтены. Ожидание входит только в цикл; частота ошибок используется для анализа.</p>
          </>:<div className="comparison-empty"><h3>Сценарий готов к расчёту</h3><p>Примите рекомендации, задайте параметры этапов или загрузите сценарий JSON.<br/>Затем нажмите «Пересчитать».</p><button className="button secondary" disabled={busy||selectedRecommendations.missingStepIds.length>0} onClick={()=>update({...analysis.suggested_scenario,step_overrides:selectedRecommendations.recommendations.map(r=>r.proposal),comparison_context:scenario.comparison_context})}>Применить выбранные рекомендации</button>{selectedRecommendations.missingStepIds.length>0&&<p className="field-note">Для {selectedRecommendations.missingStepIds.length} этапов ещё нет выбранного варианта LLM. Получите его или переключитесь на «По правилам».</p>}</div>}
        </div>}
        <fieldset className="comparison-context" disabled={busy}><legend>Единые условия сравнения</legend><div className="context-description"><p>Объём и ставка применяются к обеим версиям.</p>{((context?.monthly_volume??p.monthly_volume)!==p.monthly_volume||(context?.hourly_cost_rub??p.hourly_cost_rub)!==p.hourly_cost_rub)&&<strong>Используются сценарные условия</strong>}</div><label>Объём, экз./мес.<input type="number" min="1" step="1" value={context?.monthly_volume??p.monthly_volume} onChange={e=>update({...scenario,comparison_context:{...context,monthly_volume:Number(e.target.value)}})}/></label><label>Ставка, ₽/час<input type="number" min="0" step="any" value={context?.hourly_cost_rub??p.hourly_cost_rub} onChange={e=>update({...scenario,comparison_context:{...context,hourly_cost_rub:Number(e.target.value)}})}/></label><button className="text-button" onClick={()=>update({...scenario,comparison_context:undefined})}>Вернуть исходные</button></fieldset>
        <div className="action-bar"><span className="scenario-status">Этапов в сценарии: {scenario.step_overrides.length} из {p.steps.length}{dirty?' · есть изменения':''}</span><div className="actions"><button className="button quiet" disabled={busy} onClick={reset}><RotateCcw size={16}/> Сбросить</button><button className="button secondary" disabled={busy} onClick={()=>{const blob=new Blob([JSON.stringify(scenario,null,2)],{type:'application/json'});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download='scenario_'+p.process_id+'.json';a.click();URL.revokeObjectURL(url)}}><Download size={16}/> Экспорт JSON</button><button className="button primary" disabled={busy} onClick={()=>compare()}>Пересчитать</button></div></div>
      </section>
    </>}
    <footer><span>Данные хранятся в памяти вкладки до перезагрузки.</span><span>Рекомендации — гипотезы. Решения принимает аналитик.</span></footer>
  </main>
 </div>;
}
createRoot(document.getElementById('root')!).render(<App/>);
