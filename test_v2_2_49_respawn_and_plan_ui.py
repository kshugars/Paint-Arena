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
    assert '.artwork-board .hex.respawn-valid{fill:#00e5ff72!important' in UI


def test_all_legal_destinations_have_high_contrast_on_scoring_artwork():
    assert '.artwork-board .hex.valid{fill:#fff0a65c!important;stroke:#ffffff!important' in UI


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


def test_shot_target_icon_only_appears_after_selection():
    assert "const targetKeys=new Set();" in UI
    assert "if(vis&&vis.target_key)targetKeys.add(String(vis.target_key));" in UI
    assert "let targetSize=unitSize*.47;" in UI
    assert 'if(shotIndex>=0)out+=`<circle class="shot-candidate-ring"' in UI


def test_grenade_marker_is_half_size():
    assert "const grenadeSize=scale*.45" in UI
    assert "gs=scale*.45" in UI


def test_board_specific_wall_and_turn_track_colors():
    assert "bloom:'#f28c28',funnel:'#f28c28'" in UI
    assert "spark:'#8b5cf6',whirl:'#8b5cf6'" in UI
    assert "tree:'#18a6a6',keep:'#18a6a6'" in UI
    assert 'stroke="${boardAccent}"' in UI


def test_startup_board_player_and_team_combinations_match_table():
    assert "bloom:{2:[['blue','green'],['orange','white'],['red','yellow']]" in UI
    assert "spark:{3:[['red','orange','green'],['white','blue','yellow']]}" in UI
    assert "keep:{2:[['blue','green'],['orange','white'],['red','yellow'],['red','green'],['blue','yellow']]" in UI
    assert "funnel:{3:" in UI and "funnel:{3:[['red','orange','green'],['white','blue','yellow']],5:" in UI
    assert "whirl:{2:[['red','orange'],['blue','yellow'],['orange','green'],['yellow','white'],['green','red'],['white','blue']]" in UI
    assert "tree:{2:[['white','green'],['red','yellow'],['blue','orange']]}" in UI
    assert "function rotateBoard(direction)" in UI
    assert "function changePlayerCount(direction)" in UI
    assert "function changeCombination(direction)" in UI


def test_all_six_startup_boards_have_recommended_player_combinations():
    assert "bloom:{2:" in UI and ",3:" in UI and ",4:" in UI and ",5:" in UI and ",6:" in UI
    assert "spark:{3:" in UI
    assert "keep:{2:" in UI and ",3:" in UI and ",4:" in UI
    assert "funnel:{3:" in UI and ",5:" in UI and ",6:" in UI
    assert "whirl:{2:" in UI and ",3:" in UI
    assert "tree:{2:" in UI
    assert "const allColors=['blue','red','white','orange','yellow','green']" in UI
    assert 'src="/assets/team_banners/${logo}.webp"' in UI
