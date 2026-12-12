"""Focused checks for v2.2.57 AI-planning diagnostics."""
import time
import paint_arena_web_ui_v1 as app

class Player:
    name = 'PerfTest'
    color = 'blue'


def test_metric_is_recorded_and_bounded():
    original_generation = app.B.generation
    original_metrics = list(app.B.planning_metrics)
    try:
        app.B.generation = 41
        app.B.planning_metrics = []
        elapsed = app.record_ai_planning_metric(41, 3, Player(), 'calibrated_v2.8', time.perf_counter() - 0.02)
        assert elapsed >= 0
        assert len(app.B.planning_metrics) == 1
        metric = app.B.planning_metrics[0]
        assert metric['round'] == 3
        assert metric['player'] == 'PerfTest'
        assert metric['planner'] == 'calibrated_v2.8'
        assert metric['seconds'] >= 0
        # Stale workers must not contaminate a newer game's measurements.
        app.record_ai_planning_metric(40, 3, Player(), 'stale', time.perf_counter())
        assert len(app.B.planning_metrics) == 1
        for i in range(60):
            app.record_ai_planning_metric(41, 4, Player(), 'test', time.perf_counter())
        assert len(app.B.planning_metrics) == 48
    finally:
        app.B.generation = original_generation
        app.B.planning_metrics = original_metrics


def test_snapshot_exposes_diagnostics():
    snapshot = app.B.snapshot()
    assert 'planning_metrics' in snapshot


if __name__ == '__main__':
    test_metric_is_recorded_and_bounded()
    test_snapshot_exposes_diagnostics()
    print('v2.2.57 performance diagnostics checks passed')
