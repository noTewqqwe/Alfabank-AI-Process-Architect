import type {Override, Recommendation, Scenario} from './types';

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
