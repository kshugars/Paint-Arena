from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent
APP = (ROOT / "paint_arena_web_ui_v1.py").read_text(encoding="utf-8")


def test_all_thirteen_manual_pages_are_served_and_viewable():
    manual = ROOT / "game_assets" / "manual"
    pages = sorted(manual.glob("BookPage*.webp"), key=lambda p: int(p.stem[8:]))
    assert [p.name for p in pages] == [f"BookPage{i}.webp" for i in range(1, 14)]
    for page in pages:
        with Image.open(page) as im:
            assert im.size == (2475, 3075)
            assert im.format == "WEBP"
    assert "allowed={f'BookPage{i}.webp' for i in range(1,14)}" in APP
    assert "Array.from({length:13},(_,i)=>'BookPage'+(i+1))" in APP


def test_execution_highlight_tracks_action_in_progress():
    assert "self.current_action_player=None" in APP
    assert "B.current_action_player=player.name" in APP
    assert "execution_current=self.current_action_player or next(" in APP
    assert "p.name===s.execution_current?'active-turn'" in APP


def test_shot_particles_start_together_then_spread_away_from_shot_line():
    assert "function particlePath(ax,ay,bx,by,index,seed)" in APP
    assert 'values="${ax};${pp.mx};${pp.ex}"' in APP
    assert 'values="${ay};${pp.my};${pp.ey}"' in APP
    assert "Math.hypot(dx,dy)" in APP


def test_move_animation_runs_before_engine_position_commit_for_all_seats():
    assert "movement_animation_preplayed=True" in APP
    assert "publish_visual({'kind':'move','player':player.name,'unit':unit.number,'path':full_path},2.0)" in APP
    assert 'to=\"${moveDx} ${moveDy}\" dur=\"2s\" fill=\"freeze\"' in APP
    assert "if vis and not grenade_event:" in APP


def test_grenade_animation_order_is_throw_flight_trails_markers_then_target_resolution():
    order = [
        "'stage':'throw'", "'stage':'flight'", "'stage':'land'",
        "'stage':'trails'", "'stage':'mark_targets'", "'stage':'target'",
        "'stage':'die'", "'stage':'result'",
    ]
    grenade_section = APP[APP.index("# First show the throw direction"):APP.index("    finally:\n     pass", APP.index("# First show the throw direction"))]
    positions = [grenade_section.index(token) for token in order]
    assert positions == sorted(positions)
    assert "'show_targets':False" in APP
    assert "['land','trails','mark_targets','target','die','result']" in APP
    assert "'show_targets':True" in APP
    assert "target_unit.position=None" in APP
    assert "'resolved_targets':resolved_targets+[target_key]" in APP


def test_round_summary_sorts_by_round_points_and_banners_are_smaller():
    assert "(b.round_points||0)-(a.round_points||0)" in APP
    assert ".summary-team-head img{width:100%!important;height:26px!important" in APP


def test_setup_selectors_are_larger_and_instructions_button_is_bottom_right():
    assert ".setup-board-nav strong{font-size:22px!important}" in APP
    assert ".combo-stepper strong img{width:40px!important;height:40px!important}" in APP
    assert ".setup-footer .instructions-btn{grid-column:3;grid-row:1;justify-self:end" in APP
    assert 'class="instructions-btn"' in APP


def test_engine_and_ai_gameplay_modules_are_byte_identical_to_v2_2_55():
    import hashlib
    expected = {
        "paint_arena_engine_v19.py": "0c0436f05495ae6431711c11f351f574a4d55bf5e279c9359d6748a44003b90b",
        "paint_arena_competitive_v25.py": "bd43c4e2cfa22f727d1bdaee511231b5b7e1c4c395716efa6c9b7f88e59f3747",
        "paint_arena_competitive_v26.py": "5460296e96f107eaa54e7893d9770dd74a297b21decc256611b502b35050411d",
        "paint_arena_competitive_v27.py": "8a2a2d5abd3173aecc4ed77d3e38daf021be69d836a61e05a7da17fd0bd5ac69",
        "paint_arena_competitive_v28.py": "f345fc435e70b92ae4b5396867fc1daffd2d19aa7166c6c2a66b1df5082eb45c",
    }
    for name, digest in expected.items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest
