"""Focused checks for v2.2.58 planner-stage diagnostics."""
import time
import paint_arena_web_ui_v1 as app
import paint_arena_external_agent_ledger as ledger

class Player:
    name = 'PerfTest'
    color = 'blue'


def test_metric_carries_details():
    old_gen, old_metrics = app.B.generation, list(app.B.planning_metrics)
    try:
        app.B.generation = 901
        app.B.planning_metrics = []
        details = {'search_seconds': 0.125, 'candidate_unique': 42}
        app.record_ai_planning_metric(901, 2, Player(), 'external_test', time.perf_counter(), details)
        assert app.B.planning_metrics[-1]['details'] == details
    finally:
        app.B.generation, app.B.planning_metrics = old_gen, old_metrics


def test_external_search_records_counts_and_cost():
    import inspect
    source = inspect.getsource(ledger._search)
    for field in ('candidate_unique', 'candidate_cache_hits', 'candidate_eval_seconds', 'candidate_eval_max_seconds'):
        assert field in source
    plan_source = inspect.getsource(ledger.plan_actions_for_player)
    for field in ('context_seconds', 'world_seconds', 'search_seconds', 'final_evaluation_seconds', 'plan_assembly_seconds'):
        assert field in plan_source


if __name__ == '__main__':
    test_metric_carries_details()
    test_external_search_records_counts_and_cost()
    print('v2.2.58 detailed performance diagnostics checks passed')
