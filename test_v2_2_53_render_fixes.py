from pathlib import Path

ROOT = Path(__file__).resolve().parent
APP = ROOT / "paint_arena_web_ui_v1.py"


def test_removed_execution_card_heading_is_guarded():
    source = APP.read_text(encoding="utf-8")
    assert "if($('executioncardtitle'))$('executioncardtitle').textContent='';" in source


def test_execution_standings_use_bidding_slot_order():
    source = APP.read_text(encoding="utf-8")
    assert "execution_order=list(getattr(g,'execution_order',[])) if g.phase in ('PLANNING','EXECUTION') else []" in source
    assert "'execution_order':[p.name for p in execution_order]" in source
    assert "p.name===s.execution_current?'active-turn':''" in source
    assert "class=\"turn-arrow\"" not in source


def test_bid_board_instruction_paragraph_removed():
    source = APP.read_text(encoding="utf-8")
    assert "Click a numbered space on the bidding boards to place your bid" not in source
