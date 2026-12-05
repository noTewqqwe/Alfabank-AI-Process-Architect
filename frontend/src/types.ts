export type Technology = 'manual'|'rules_api'|'rpa'|'classic_ml'|'ocr_llm_human_review'|'llm_assistant'|'template_automation'|'none';
export interface Step {step_id:string;name:string;role:string;action_type:string;processing_min:number;waiting_min:number;error_rate?:number;automation_policy:'allow'|'human_review'|'manual_only';next_steps:string[];description?:string;technology?:Technology;rationale?:string}
export interface Process {process_id:string;name:string;description?:string;monthly_volume:number;hourly_cost_rub:number;steps:Step[]}
export interface Override {step_id:string;technology:Technology;rationale:string;processing_min?:number;processing_factor?:number;waiting_min?:number;waiting_factor?:number;processing_assumption?:string;waiting_assumption?:string;human_control?:string}
export interface Scenario {scenario_id:string;process_id:string;name:string;note?:string;comparison_context?:{monthly_volume?:number;hourly_cost_rub?:number};step_overrides:Override[]}
export interface KPI {active_minutes:number;waiting_minutes:number;cycle_minutes:number;monthly_labor_hours:number;monthly_labor_cost_rub:number}
export interface Recommendation {step_id:string;signal:string;technology:Technology;rationale:string;limitation:string;effect_hypothesis:string;proposal:Override;source?:'ollama';evidence_fields?:string[];estimate_notes?:Partial<Record<'processing'|'waiting',string>>}
export interface AIResult {source:'ollama'|'rules';model:string;cached:boolean;message:string;recommendation:Recommendation;failure_reason?:string}
export interface Analysis {process:Process;kpi:KPI;recommendations:Recommendation[];suggested_scenario:Scenario}
export interface Comparison {comparison_context:{monthly_volume:number;hourly_cost_rub:number};as_is:{steps:Step[];kpi:KPI};to_be:{steps:Step[];kpi:KPI};delta:{active_saved_per_case_min:number;cycle_saved_per_case_min:number;monthly_labor_hours_saved:number;gross_labor_saving_rub_per_month:number;active_reduction_percent:number|null;cycle_reduction_percent:number|null}}
export interface FieldError {path:string;message:string}
