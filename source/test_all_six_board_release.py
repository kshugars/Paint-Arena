"""Six-board release checks for canonical gameplay/artwork geometry."""
import json
from pathlib import Path
import paint_arena_engine_v19 as engine
import paint_arena_sim_v16 as sim

HERE = Path(__file__).resolve().parent
BOARD_FILES = {
    "keep": "keep_board_setup_v14.json",
    "bloom": "bloom_board_setup_v1.json",
    "whirl": "whirl_board_setup_v1.json",
    "tree": "tree_board_setup_v1.json",
    "funnel": "funnel_board_setup_v1.json",
    "spark": "spark_board_setup_v1.json",
}


def test_all_six_setups_load_and_artwork_exists():
    assert (HERE / "board_artwork" / "board1.webp").is_file()
    assert (HERE / "board_artwork" / "board2.webp").is_file()
    for board, filename in BOARD_FILES.items():
        data = json.loads((HERE / filename).read_text(encoding="utf-8"))
        assert len(data["cells"]) == 115, board
        assert data.get("board", "").lower() == board, board
        layout = sim.load_keep_layout_json(str(HERE / filename))
        assert layout.validate() == []


def test_canonical_geometry_metadata_present_for_transformed_boards():
    for board in ("bloom", "whirl", "tree", "funnel", "spark"):
        data = json.loads((HERE / BOARD_FILES[board]).read_text(encoding="utf-8"))
        meta = data.get("geometry_integration", {})
        assert meta.get("status") == "canonical_gameplay_coordinates", board
        assert meta.get("transform"), board


def test_round_seven_scoring_for_keep_bloom_whirl_is_blue_five_green_four():
    expected = {"green": 4, "blue": 5}
    for board in ("keep", "bloom", "whirl"):
        data = json.loads((HERE / BOARD_FILES[board]).read_text(encoding="utf-8"))
        resolved = data.get("round_scoring") or engine.ROUND_SCORING
        assert resolved[7] == expected, board
        if "round_scoring" in data:
            assert {k: v for k, v in data["round_scoring"].get("7", {}).items() if v} == expected


def test_board_one_round_seven_schedule_is_not_changed():
    for board in ("tree", "funnel", "spark"):
        data = json.loads((HERE / BOARD_FILES[board]).read_text(encoding="utf-8"))
        assert data["round_scoring"]["7"]["blue"] == 4, board
        assert data["round_scoring"]["7"]["green"] == 4, board
