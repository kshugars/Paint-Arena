"""Regression checks for the v2.2.24 six-board verification package."""
from __future__ import annotations
import json
from pathlib import Path

import paint_arena_engine_v19 as engine
from paint_arena_horizontal_mirror import (build_obstacle_coordinate_map, build_starting_coordinate_map, rotate_axial)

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


def test_all_board_obstacle_transforms_are_bijective():
    for board in BOARD_FILES:
        data = json.loads((HERE / BOARD_FILES[board]).read_text(encoding="utf-8"))
        mapping = build_obstacle_coordinate_map(board, data["cells"])
        if board == "keep":
            assert mapping == {}
        else:
            assert len(mapping) == 115
            assert len({tuple(v) for v in mapping.values()}) == 115


def test_all_six_starting_spaces_match_keep_in_gameplay_coordinates():
    def by_coordinate(data):
        by_id = {c["id"]: (int(c["q"]), int(c["r"])) for c in data["cells"]}
        return {team: {by_id[cell_id] for cell_id in ids}
                for team, ids in data["starting_spaces"].items()}
    keep = json.loads((HERE / BOARD_FILES["keep"]).read_text(encoding="utf-8"))
    expected = by_coordinate(keep)
    for board in BOARD_FILES:
        data = json.loads((HERE / BOARD_FILES[board]).read_text(encoding="utf-8"))
        assert by_coordinate(data) == expected, board


def test_board_specific_display_rotations():
    for board in ("tree", "funnel", "spark"):
        data = json.loads((HERE / BOARD_FILES[board]).read_text(encoding="utf-8"))
        expected = {f"{c['q']},{c['r']}": list(rotate_axial(int(c['q']), int(c['r']), "ccw"))
                    for c in data["cells"]}
        assert build_obstacle_coordinate_map(board, data["cells"]) == expected
        assert build_starting_coordinate_map(board, data["cells"]) == expected
    data = json.loads((HERE / BOARD_FILES["whirl"]).read_text(encoding="utf-8"))
    assert len(build_obstacle_coordinate_map("whirl", data["cells"])) == 115


def test_round_seven_scoring_for_keep_bloom_whirl_is_blue_five_green_four():
    expected = {"green": 4, "blue": 5}
    for board in ("keep", "bloom", "whirl"):
        data = json.loads((HERE / BOARD_FILES[board]).read_text(encoding="utf-8"))
        # These three layouts inherit the engine's common Keep-family schedule.
        resolved = data.get("round_scoring") or engine.ROUND_SCORING
        assert resolved[7] == expected, board
        # Also guard against a board JSON override that would bypass the default.
        if "round_scoring" in data:
            assert {k: v for k, v in data["round_scoring"].get("7", {}).items() if v} == expected


def test_board_one_round_seven_schedule_is_not_changed():
    for board in ("tree", "funnel", "spark"):
        data = json.loads((HERE / BOARD_FILES[board]).read_text(encoding="utf-8"))
        assert data["round_scoring"]["7"]["blue"] == 4, board
        assert data["round_scoring"]["7"]["green"] == 4, board
