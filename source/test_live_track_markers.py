from pathlib import Path

UI = Path(__file__).with_name("paint_arena_web_ui_v1.py")
SOURCE = UI.read_text(encoding="utf-8")


def test_live_track_markers_use_shared_board_coordinates():
    assert "const trackMap={" in SOURCE
    assert "energy:{y:70,x0:120,step:55.9,max:32}" in SOURCE
    assert "kill:{y:140,x0:120,step:55.9,max:32}" in SOURCE
    assert "respawn:{y:211,x0:120,step:55.9,max:32}" in SOURCE
    assert "ability:{y:280,x0:120,step:55.9,max:5}" in SOURCE


def test_all_four_player_track_fields_are_rendered():
    for field in ("energy", "kill_track", "respawn_track", "ability_track"):
        assert f"['{field if field == 'energy' else field.replace('_track','')}'" in SOURCE or field in SOURCE
        assert field in SOURCE
    assert "track-player-marker" in SOURCE
    assert "colors[p.color]" in SOURCE


def test_track_markers_are_added_to_live_board_svg():
    assert "svg.innerHTML=out;}" in SOURCE
    assert "s.players.filter(p=>Number.isFinite(Number(p[field])))" in SOURCE
