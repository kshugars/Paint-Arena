from pathlib import Path

ROOT = Path(__file__).resolve().parent
APP = ROOT / 'paint_arena_web_ui_v1.py'


def test_standings_are_execution_order_and_no_arrow():
    s = APP.read_text(encoding='utf-8')
    assert '<h2>Execution order</h2>' in s
    assert 'turn-arrow' not in s[s.index('function renderPlayers'):s.index('async function answer')]
    assert "execution_order=list(getattr(g,'execution_order',[])) if g.phase in ('PLANNING','EXECUTION') else []" in s


def test_bidding_instruction_text_removed():
    s = APP.read_text(encoding='utf-8')
    assert 'Bidding · click one of the 13 printed values' not in s


def test_shots_and_moves_animation_changes():
    s = APP.read_text(encoding='utf-8')
    assert 'dur="2s" fill="freeze"' in s
    assert 'Math.max(12,scale*.12)' in s
    assert 'grid-template-columns:repeat(2,minmax(0,1fr))' in s


def test_grenade_sequence_includes_flight_and_multi_targeting():
    s = APP.read_text(encoding='utf-8')
    assert "'stage':'flight'" in s
    assert "'stage':'trails','targets':blast_targets" in s
    assert "'stage':'mark_targets','targets':blast_targets" in s
    assert "['trails','mark_targets','target','die','result']" in s


def test_manual_viewer_and_routes_present():
    s = APP.read_text(encoding='utf-8')
    assert 'function openInstructions()' in s
    assert "path.startswith('/manual/')" in s
    assert 'onclick="openInstructions()"' in s
    manual = ROOT / 'game_assets' / 'manual'
    assert {p.name for p in manual.glob('*.webp')} == {f'BookPage{i}.webp' for i in range(1,14)}


def test_summary_sorted_by_points_and_banner_smaller():
    s = APP.read_text(encoding='utf-8')
    assert '[...p.data.standings].sort((a,b)=>(b.round_points||0)-(a.round_points||0))' in s
    assert 'height:24px!important' in s or 'height:26px!important' in s
