from pathlib import Path

ROOT = Path(__file__).parent
UI = (ROOT / "paint_arena_web_ui_v1.py").read_text(encoding="utf-8")


def test_board_selector_is_inside_preview_arena_and_seed_below_start_button():
    arena = UI.index('id="setuparena"')
    nav = UI.index('class="setup-board-nav row"')
    arena_end = UI.index('</div>\n<div class="row setup-footer"', arena)
    assert arena < nav < arena_end
    footer = UI[UI.index('<div class="row setup-footer"'):UI.index('</div>\n</section>', UI.index('<div class="row setup-footer"'))]
    assert footer.index('start-game') < footer.index('id="seed"')
    assert "Ready for a new game." not in UI


def test_setup_team_box_order_and_wider_banners():
    seat = UI[UI.index('rows+=`<div class="setup-seat"'):UI.index('root.innerHTML=rows')]
    assert seat.index('class="team-banner"') < seat.index('class="seat-switches"') < seat.index('class="field profile-field"')
    assert ".setup-seat{width:22%!important" in UI
    assert ".setup-seat .team-banner{grid-column:1/-1;width:calc(100% + 14px)" in UI
    assert ".profile-field select{width:100%;min-width:0" in UI


def test_planning_board_panel_has_room_for_card_slots_and_no_execution_greying():
    assert "#planboardpanel{margin-top:8px!important;padding:12px!important;overflow:visible}" in UI
    assert "#planboardview{width:100%!important" in UI
    assert ".plan-slot.inactive,.plan-slot:disabled{opacity:1!important" in UI


def test_main_board_is_square_and_dice_render_below_execution_card():
    assert ".boardwrap{background:#fff!important;min-height:0!important;aspect-ratio:1/1" in UI
    assert 'id="executiondice" class="execution-dice"' in UI
    assert "function renderExecutionDice(s)" in UI
    assert "renderExecutionDice(s);" in UI
    assert "SHOT DICE" not in UI
    assert "class=\"execution-dice\"" in UI
    assert ".execution-dice img{width:100%;max-width:42px;aspect-ratio:1;object-fit:contain;background:#fff;border:1px solid #202632" in UI


def test_popups_dropdowns_and_summary_banners_use_light_full_width_style():
    for fragment in [
        ".plan-picker-dialog{background:#fff!important",
        ".plan-pick{background:#f7f9fb!important;color:#263342!important",
        "select option{background:#fff;color:#263342}",
        ".summary-team-head{display:flex;flex-direction:column",
        ".summary-team-head img{width:100%!important;height:48px!important;object-fit:cover!important",
        ".summary-detail{font-size:11px;color:#566272;margin:0!important",
    ]:
        assert fragment in UI
