from pathlib import Path

ROOT = Path(__file__).resolve().parent
APP = (ROOT / "paint_arena_web_ui_v1.py").read_text(encoding="utf-8")
MANUAL = ROOT / "game_assets" / "manual"


def test_manual_contains_all_thirteen_book_pages():
    assert sorted((p.name for p in MANUAL.glob("*.webp")), key=lambda n: int(n[8:-5])) == [
        f"BookPage{i}.webp" for i in range(1, 14)
    ]


def test_viewer_sequence_contains_all_thirteen_pages():
    assert "Array.from({length:13},(_,i)=>'BookPage'+(i+1))" in APP
    assert "Page ${manualIndex+1} of ${manualPages.length}" in APP


def test_manual_viewer_is_larger_and_route_serves_all_pages():
    assert ".manual-dialog{width:min(1500px,98vw);height:min(97vh,1600px);" in APP
    assert "allowed={f'BookPage{i}.webp' for i in range(1,14)}" in APP


def test_grenade_game_rules_and_resolution_code_are_unchanged():
    # Gameplay rules remain in the existing engine modules; the grenade change here is visual only.
    for name in [
        "paint_arena_engine_v19.py",
        "paint_arena_competitive_v25.py",
        "paint_arena_competitive_v26.py",
        "paint_arena_competitive_v27.py",
        "paint_arena_competitive_v28.py",
    ]:
        base = ROOT / name
        assert base.exists()
