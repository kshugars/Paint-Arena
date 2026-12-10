import ast
from pathlib import Path

ROOT = Path(__file__).parent
UI = (ROOT / 'paint_arena_web_ui_v1.py').read_text(encoding='utf-8')


def test_step_execute_has_no_invalid_self_references():
    tree = ast.parse(UI)
    funcs = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == 'step_execute']
    assert len(funcs) == 1
    names = {n.id for n in ast.walk(funcs[0]) if isinstance(n, ast.Name)}
    assert 'this' in names
    assert 'self' not in names
    assert 'this.occupied()' in UI


def test_respawn_is_selected_by_clicking_highlighted_board_space():
    assert "const respawnPrompt=s.prompt&&s.prompt.kind==='respawn'?s.prompt.data:null" in UI
    assert "respawnCells.has(key)" in UI
    assert 'chooseRespawnAt(${q},${r})' in UI
    assert 'function chooseRespawnAt(q,r)' in UI
    assert '.artwork-board .hex.respawn-valid{fill:#00e5ffb8!important' in UI


def test_all_legal_destinations_have_high_contrast_on_scoring_artwork():
    assert '.artwork-board .hex.valid{fill:#fff0a6a8!important;stroke:#ffffff!important' in UI


def test_plan_display_is_retained_during_execution():
    assert "'plan_display':getattr(self,'plan_display',None)" in UI
    assert "B.plan_display={'player':player.name" in UI
    assert "showPlan=planning||(s.phase==='EXECUTION'&&!!s.plan_display)" in UI
    assert "s.phase==='EXECUTION')?s.plan_display:null" in UI


def test_planning_board_is_smaller_lower_and_cards_fit_tile_scale():
    assert '#planboardview{width:76%;margin:0 auto;overflow:visible}' in UI
    assert '#planboardpanel{margin-top:190px' in UI
    assert '.plan-slot.card-slot{width:12.3%;height:48%' in UI
    assert 'cardHeight=1199*.48' in UI
