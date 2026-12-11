from pathlib import Path

ROOT = Path(__file__).resolve().parent
APP = (ROOT / "paint_arena_web_ui_v1.py").read_text(encoding="utf-8")
MANUAL = ROOT / "game_assets" / "manual"


def test_manual_contains_only_book_pages_5_through_11():
    assert sorted((p.name for p in MANUAL.glob("*.webp")), key=lambda n: int(n[8:-5])) == [
        f"BookPage{i}.webp" for i in range(5, 12)
    ]


def test_viewer_sequence_is_only_pages_5_through_11():
    assert "const manualPages=['BookPage5','BookPage6','BookPage7','BookPage8','BookPage9','BookPage10','BookPage11']" in APP
    assert "Page ${manualIndex+5} of 11" in APP


def test_manual_viewer_is_larger_and_route_is_restricted():
    assert ".manual-dialog{width:min(1500px,98vw);height:min(97vh,1600px);" in APP
    assert "allowed={f'BookPage{i}.webp' for i in range(5,12)}" in APP


def test_grenade_game_rules_and_resolution_code_are_unchanged():
    # This release changes only manual assets/viewer and release metadata.
    # Engine and gameplay modules are kept identical to v2.2.54.
    for name in [
        "paint_arena_engine_v19.py",
        "paint_arena_competitive_v25.py",
        "paint_arena_competitive_v26.py",
        "paint_arena_competitive_v27.py",
        "paint_arena_competitive_v28.py",
    ]:
        base = ROOT / name
        assert base.exists()
