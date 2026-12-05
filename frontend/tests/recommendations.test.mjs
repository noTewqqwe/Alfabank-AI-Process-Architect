import test from 'node:test';
import assert from 'node:assert/strict';
import {applyRecommendation, chooseRecommendation, collectRecommendations, previewStepTimes} from '../src/recommendations.ts';

const rule = {step_id:'verify', technology:'rules_api', proposal:{step_id:'verify',technology:'rules_api',rationale:'Правила',processing_factor:.6,processing_assumption:'Гипотеза интеграции'}};
const ai = {step_id:'verify', technology:'llm_assistant', proposal:{step_id:'verify',technology:'llm_assistant',rationale:'Помощь специалисту'}};

test('switching sources preserves both independently available recommendations', () => {
  const rules = structuredClone([rule]);
  const responses = {verify: structuredClone(ai)};
  const original = structuredClone({rules,responses});
  assert.deepEqual(chooseRecommendation('verify',rules,responses,{}),rule);
  assert.deepEqual(chooseRecommendation('verify',rules,responses,{verify:'llm'}),ai);
  assert.deepEqual(chooseRecommendation('verify',rules,responses,{verify:'rules'}),rule);
  assert.deepEqual({rules,responses},original);
});

test('a missing LLM answer is not silently replaced by rules', () => {
  assert.equal(chooseRecommendation('verify',[rule],{},{verify:'llm'}),undefined);
  assert.deepEqual(collectRecommendations([rule],{},{verify:'llm'}),{recommendations:[],missingStepIds:['verify']});
});

test('apply all respects the individually selected sources and process order', () => {
  const second = {...rule,step_id:'notify',proposal:{step_id:'notify',technology:'none',rationale:'Сохранить'}};
  const result=collectRecommendations([rule,second],{verify:ai},{verify:'llm'});
  assert.deepEqual(result.recommendations,[ai,second]);
  assert.deepEqual(result.missingStepIds,[]);
});

test('applying an alternative replaces the previous override without changing the saved scenario', () => {
  const scenario={scenario_id:'draft',process_id:'new',name:'Проверка',comparison_context:{monthly_volume:100},step_overrides:[{...rule.proposal,processing_min:3}]};
  const original=structuredClone(scenario);
  const next=applyRecommendation(scenario,ai.proposal);
  assert.deepEqual(next.step_overrides,[ai.proposal]);
  assert.deepEqual(scenario,original);
  assert.deepEqual(next.comparison_context,original.comparison_context);
  assert.equal(next.step_overrides[0].processing_min,undefined);
  assert.equal(next.step_overrides[0].processing_factor,undefined);
});

test('switching back and applying rules restores their hypotheses with no duplicate step', () => {
  const scenario={scenario_id:'draft',process_id:'new',name:'Проверка',step_overrides:[ai.proposal]};
  const next=applyRecommendation(scenario,rule.proposal);
  assert.deepEqual(next.step_overrides,[rule.proposal]);
});

test('LLM numeric estimates are previewed and applied without changing original times', () => {
  const step={processing_min:8,waiting_min:12};
  const proposal={...ai.proposal,processing_min:4,processing_assumption:'Передавать поля через API, сохранить проверку.'};
  const scenario={scenario_id:'draft',process_id:'new',name:'Проверка',step_overrides:[]};
  assert.deepEqual(previewStepTimes(step,proposal),{processing_min:4,waiting_min:12});
  assert.deepEqual(applyRecommendation(scenario,proposal).step_overrides,[proposal]);
  assert.deepEqual(step,{processing_min:8,waiting_min:12});
  assert.deepEqual(scenario.step_overrides,[]);
});

test('preview factors always use the source step, independent of previous previews', () => {
  const step={processing_min:18,waiting_min:40};
  const proposal={...rule.proposal,processing_factor:.5};
  assert.deepEqual(previewStepTimes(step,proposal),{processing_min:9,waiting_min:40});
  assert.deepEqual(previewStepTimes(step,proposal),{processing_min:9,waiting_min:40});
});

test('AI advice with a preserved queue remains selectable without exporting UI notes into the scenario', () => {
  const recommendation={...ai,estimate_notes:{waiting:'Ожидание сохранено: отдельного обоснования нет.'},
    proposal:{...ai.proposal,processing_min:10,processing_assumption:'Интеграция для сверки полей.'}};
  const selected=chooseRecommendation('verify',[rule],{verify:recommendation},{verify:'llm'});
  assert.equal(selected.estimate_notes.waiting,recommendation.estimate_notes.waiting);
  assert.deepEqual(previewStepTimes({processing_min:12,waiting_min:8},selected.proposal),{processing_min:10,waiting_min:8});
  const scenario=applyRecommendation({scenario_id:'test',process_id:'new',name:'Тест',step_overrides:[]},selected.proposal);
  assert.equal(scenario.step_overrides[0].estimate_notes,undefined);
  assert.equal(scenario.step_overrides[0].waiting_min,undefined);
});
