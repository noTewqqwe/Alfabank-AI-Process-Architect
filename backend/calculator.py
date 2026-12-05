from copy import deepcopy
from .validation import validate_process, validate_scenario


def calculate(steps, context):
    active = sum(s['processing_min'] for s in steps)
    waiting = sum(s['waiting_min'] for s in steps)
    hours = context['monthly_volume'] * active / 60
    return dict(active_minutes=active, waiting_minutes=waiting, cycle_minutes=active+waiting,
                monthly_labor_hours=hours, monthly_labor_cost_rub=hours*context['hourly_cost_rub'])


def compare(process, scenario):
    validate_process(process)
    validate_scenario(process, scenario)
    context = {k: scenario.get('comparison_context', {}).get(k, process[k])
               for k in ('monthly_volume', 'hourly_cost_rub')}
    after = deepcopy(process['steps'])
    overrides = {o['step_id']: o for o in scenario['step_overrides']}
    for step in after:
        override = overrides.get(step['step_id'], {})
        for metric in ('processing', 'waiting'):
            step[metric+'_min'] = override.get(metric+'_min', step[metric+'_min'] * override.get(metric+'_factor', 1))
        step['technology'] = override.get('technology', 'none')
        step['rationale'] = override.get('rationale', 'Изменения не приняты; исходные параметры сохранены')
    a, b = calculate(process['steps'], context), calculate(after, context)
    percent = lambda k: (a[k]-b[k])/a[k]*100 if a[k] else None
    delta = dict(active_saved_per_case_min=a['active_minutes']-b['active_minutes'],
                 cycle_saved_per_case_min=a['cycle_minutes']-b['cycle_minutes'],
                 monthly_labor_hours_saved=a['monthly_labor_hours']-b['monthly_labor_hours'],
                 gross_labor_saving_rub_per_month=a['monthly_labor_cost_rub']-b['monthly_labor_cost_rub'],
                 active_reduction_percent=percent('active_minutes'), cycle_reduction_percent=percent('cycle_minutes'))
    return dict(comparison_context=context, as_is=dict(steps=deepcopy(process['steps']), kpi=a),
                to_be=dict(steps=after, kpi=b), delta=delta)
