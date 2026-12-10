from pathlib import Path
SOURCE = Path(__file__).with_name("paint_arena_web_ui_v1.py").read_text(encoding="utf-8")

def test_shared_track_map_and_player_track_fields():
    for part in ("energy:{y:66,x0:120,step:56,max:32}", "kill:{y:136,x0:120,step:56,max:32}", "respawn:{y:206,x0:120,step:56,max:32}", "ability:{y:276,x0:120,step:56,max:5}"):
        assert part in SOURCE
    for field in ("energy", "kill_track", "respawn_track", "ability_track"):
        assert field in SOURCE

def test_track_markers_are_team_logo_images_with_tight_overlap():
    assert "/assets/team_logos/${logoKey}.png" in SOURCE
    assert "const offset=(i-(owners.length-1)/2)*8" in SOURCE
    assert "track-player-marker" in SOURCE
