from pathlib import Path

ROOT = Path(__file__).parent
UI = (ROOT / "paint_arena_web_ui_v1.py").read_text(encoding="utf-8")

def test_setup_uses_switches_and_has_no_removed_controls():
    assert 'type="checkbox" id="enabled${i}"' in UI
    assert 'type="checkbox" id="control${i}"' in UI
    assert 'type="checkbox" id="difficulty${i}"' in UI
    assert 'id="autoexec"' not in UI
    assert 'id="fastermovement"' not in UI
    assert '<h2>New game setup</h2>' not in UI
    assert 'Variant</label>' not in UI

def test_setup_selectors_are_inside_arena_and_combination_is_logo_based():
    arena = UI.index('id="setuparena"')
    controls = UI.index('class="setup-combination-controls"')
    arena_end = UI.index('</div>\n<div class="row setup-footer"', arena)
    assert arena < controls < arena_end
    assert "selectedcombination').innerHTML" in UI
    assert "team_logos/" in UI

def test_plan_lock_in_is_injected_after_all_slots_are_filled():
    assert "const filled=window.planAssignments.slice(0,window.planCount).every" in UI
    assert 'class="primary plan-lock-in"' in UI
    assert 'class="primary plan-submit"' not in UI

def test_score_summary_has_category_and_track_breakdown():
    assert "before_sources={p.name:dict(p.score_by_source)" in UI
    for key in ["red_scoring_space", "green_scoring_space", "blue_scoring_space",
                "special_energy", "special_kill", "special_respawn", "special_ability"]:
        assert key in UI
    assert "summaryTeamRow(x,false)" in UI
    assert "summaryTeamRow(x,true" in UI

def test_app_uses_light_theme_and_white_wall_outlines():
    assert "--bg:#f4f5f7" in UI
    assert "wall-outline" in UI
    assert 'stroke="#fff" stroke-width="16"' in UI


def test_team_banners_are_used_in_setup_standings_and_summaries():
    assert 'team_banners/${logo}.webp' in UI
    assert "team_banners/','unit_chits/" in UI
    assert 'class="team-banner"' in UI
    for color in ["blue", "red", "white", "brown", "tan", "green"]:
        assert (ROOT / "game_assets" / "team_banners" / f"{color}.webp").is_file()

def test_seed_randomizes_on_setup_and_new_game():
    assert "Math.floor(Math.random()*900000000)+100000000" in UI
    assert "$('seed').value=String(Math.floor(Math.random()*900000000)+100000000)" in UI

def test_startup_combinations_remain_available():
    assert "bloom:{2:" in UI and "funnel:{3:" in UI and "whirl:{2:" in UI
