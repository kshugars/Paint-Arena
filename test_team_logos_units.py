from pathlib import Path

ROOT = Path(__file__).parent
UI = (ROOT / "paint_arena_web_ui_v1.py").read_text(encoding="utf-8")


def test_track_markers_use_team_logo_images():
    assert "/assets/team_logos/${logoKey}.png" in UI
    assert "const offset=(i-(owners.length-1)/2)*8" in UI
    for team in ("red", "tan", "brown", "green", "white", "blue"):
        assert (ROOT / "game_assets" / "team_logos" / f"{team}.png").is_file()


def test_unit_chits_are_rendered_from_supplied_square_chit_assets():
    assert "/assets/unit_chits/${teamKey}_${u.number}.png" in UI
    assert "unitSize=scale*1.42" in UI
    for team in ("red", "tan", "brown", "green", "white", "blue"):
        for n in range(1, 6):
            assert (ROOT / "game_assets" / "unit_chits" / f"{team}_{n}.png").is_file()


def test_grenade_target_uses_uploaded_zz_target_2_art():
    assert 'href="/assets/grenade_target.png"' in UI
    assert (ROOT / "game_assets" / "grenade_target.png").is_file()


def test_asset_route_serves_only_game_asset_folders():
    assert "elif path.startswith('/assets/')" in UI
    assert "team_logos/" in UI and "unit_chits/" in UI
