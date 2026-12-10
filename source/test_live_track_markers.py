from pathlib import Path

UI = Path(__file__).with_name("paint_arena_web_ui_v1.py")
SOURCE = UI.read_text(encoding="utf-8")


def test_live_track_markers_use_shared_board_coordinates():
    assert "energy:{y:66,x0:120,step:56,max:32}" in SOURCE
    assert "kill:{y:136,x0:120,step:56,max:32}" in SOURCE
    assert "respawn:{y:206,x0:120,step:56,max:32}" in SOURCE
    assert "ability:{y:276,x0:120,step:56,max:5}" in SOURCE


def test_all_four_player_track_fields_are_rendered():
    for field in ("energy", "kill_track", "respawn_track", "ability_track"):
        assert field in SOURCE
    assert "track-player-marker" in SOURCE
    assert "font-size=\"21\"" in SOURCE


def test_start_spaces_keep_outlines_without_extra_s_badges():
    assert "startLookup" in SOURCE
    assert "stroke-dasharray=\"5 4\"" in SOURCE
    assert ">S</text>" not in SOURCE


def test_orange_and_yellow_team_colors_are_brown_and_tan():
    assert "yellow:'#d2b48c'" in SOURCE
    assert "orange:'#8b5a2b'" in SOURCE
