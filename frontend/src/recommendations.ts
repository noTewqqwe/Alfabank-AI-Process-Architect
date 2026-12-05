import type {Override, Recommendation, Scenario, Step} from './types';

export type RecommendationSource = 'rules' | 'llm';
export type AIRecommendations = Partial<Record<string, Recommendation>>;
export type RecommendationSources = Partial<Record<string, RecommendationSource>>;

export function chooseRecommendation(
  stepId: string,
  rules: Recommendation[],
  ai: AIRecommendations,
  sources: RecommendationSources,
): Recommendation | undefined {
  return sources[stepId] === 'llm' ? ai[stepId] : rules.find(item => item.step_id === stepId);
}

export function collectRecommendations(rules: Recommendation[], ai: AIRecommendations, sources: RecommendationSources) {
  const recommendations: Recommendation[] = [];
  const missingStepIds: string[] = [];
  for (const rule of rules) {
    const selected = chooseRecommendation(rule.step_id, rules, ai, sources);
    if (selected) recommendations.push(selected);
    else missingStepIds.push(rule.step_id);
  }
  return {recommendations, missingStepIds};
}

export function applyRecommendation(scenario: Scenario, proposal: Override): Scenario {
  return {...scenario, step_overrides: [
    ...scenario.step_overrides.filter(item => item.step_id !== proposal.step_id), {...proposal},
  ]};
}

export function previewStepTimes(step: Pick<Step, 'processing_min' | 'waiting_min'>, proposal: Override) {
  return {
    processing_min: proposal.processing_min ?? step.processing_min * (proposal.processing_factor ?? 1),
    waiting_min: proposal.waiting_min ?? step.waiting_min * (proposal.waiting_factor ?? 1),
  };
}
