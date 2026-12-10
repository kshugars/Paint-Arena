"""Canonical geometry tests: setup JSON is shared by gameplay and rendering."""
import json
import re
import unittest
from pathlib import Path

import paint_arena_sim_v16 as sim

HERE = Path(__file__).resolve().parent
FILES = {
    "keep": "keep_board_setup_v14.json",
    "bloom": "bloom_board_setup_v1.json",
    "whirl": "whirl_board_setup_v1.json",
    "tree": "tree_board_setup_v1.json",
    "funnel": "funnel_board_setup_v1.json",
    "spark": "spark_board_setup_v1.json",
}


def read_layout(board):
    return json.loads((HERE / FILES[board]).read_text(encoding="utf-8"))


def coord_sets(data):
    by_id = {c["id"]: (int(c["q"]), int(c["r"])) for c in data["cells"]}
    return {
        "starts": {team: {by_id[cid] for cid in ids}
                   for team, ids in data["starting_spaces"].items()},
        "scoring": {color: {by_id[cid] for cid in ids}
                    for color, ids in data["scoring_spaces"].items()},
        "barrels": {by_id[cid] for cid in data["barrels"]},
        "walls": {sim.edge_key(by_id[a], by_id[b])
                  for wall in data["walls"] for a, b in wall["edge_ids"]},
    }


class CanonicalBoardGeometryTests(unittest.TestCase):
    def test_all_six_json_layouts_load_as_valid_engine_geometry(self):
        for board, filename in FILES.items():
            layout = sim.load_keep_layout_json(str(HERE / filename))
            self.assertEqual(len(layout.cells), 115, board)
            self.assertEqual(layout.validate(), [], board)
            self.assertTrue(layout.walls, board)
            self.assertTrue(layout.barrels, board)
            self.assertEqual(sum(map(len, layout.starting_spaces.values())), 30, board)

    def test_board1_starts_are_rotated_in_the_gameplay_data(self):
        keep = read_layout("keep")
        keep_coords = coord_sets(keep)["starts"]
        expected = {
            team: {(q + r, -q) for q, r in positions}
            for team, positions in keep_coords.items()
        }
        for board in ("tree", "funnel", "spark"):
            self.assertEqual(coord_sets(read_layout(board))["starts"], expected, board)

    def test_board2_starts_remain_keep_aligned(self):
        expected = coord_sets(read_layout("keep"))["starts"]
        for board in ("bloom", "whirl"):
            self.assertEqual(coord_sets(read_layout(board))["starts"], expected, board)

    def test_board1_approved_scoring_positions_are_rotated_and_blue_green_swapped(self):
        original = {
            "red": {"H016", "H010", "H017", "H024", "H023", "H015", "H009"},
            "green": {"H048", "H041", "H049", "H055", "H054", "H047", "H040"},
            "blue": {"H029", "H021", "H030", "H038", "H037", "H028", "H020"},
        }
        for board in ("tree", "funnel", "spark"):
            data = read_layout(board)
            by_id = {c["id"]: (int(c["q"]), int(c["r"])) for c in data["cells"]}
            by_pos = {pos: cid for cid, pos in by_id.items()}
            rotated = {color: {by_pos[(by_id[cid][0] + by_id[cid][1], -by_id[cid][0])] for cid in ids} for color, ids in original.items()}
            self.assertEqual(set(data["scoring_spaces"]["red"]), rotated["red"], board + "/red")
            self.assertEqual(set(data["scoring_spaces"]["blue"]), rotated["green"], board + "/blue")
            self.assertEqual(set(data["scoring_spaces"]["green"]), rotated["blue"], board + "/green")
            self.assertEqual(set(data["scoring_spaces"]["red"]),
                             {"H022", "H015", "H021", "H014", "H008", "H013", "H007"}, board)

    def test_all_feature_ids_resolve_to_real_cells(self):
        for board in FILES:
            data = read_layout(board)
            ids = {c["id"] for c in data["cells"]}
            self.assertTrue(set(data["barrels"]) <= ids, board)
            for team, spaces in data["starting_spaces"].items():
                self.assertTrue(set(spaces) <= ids, f"{board}/{team}")
            for color, spaces in data["scoring_spaces"].items():
                self.assertTrue(set(spaces) <= ids, f"{board}/{color}")
            scoring_by_id = {cid: color for color, spaces in data["scoring_spaces"].items() for cid in spaces}
            for cell in data["cells"]:
                self.assertEqual(cell.get("scoring_color"), scoring_by_id.get(cell["id"]), board + "/" + cell["id"])
            for wall in data["walls"]:
                for a, b in wall["edge_ids"]:
                    self.assertIn(a, ids, board)
                    self.assertIn(b, ids, board)

    def test_engine_uses_same_wall_and_barrel_coordinates_as_setup(self):
        for board, filename in FILES.items():
            data = read_layout(board)
            layout = sim.load_keep_layout_json(str(HERE / filename))
            engine_board = layout.to_hex_board()
            expected = coord_sets(data)
            self.assertEqual(engine_board.walls, expected["walls"], board)
            self.assertEqual(engine_board.barrels, expected["barrels"], board)
            for a, b in engine_board.walls:
                self.assertTrue(engine_board.has_wall_between(a, b), board)
                self.assertFalse(engine_board.can_step(a, b, set()), board)
                self.assertTrue(engine_board.shot_blocked_by_wall_or_unit([a, b], set()), board)
            for barrel in engine_board.barrels:
                adjacent = [n for n in sim.HEX_DIRECTIONS
                            if (barrel[0]-n[0], barrel[1]-n[1]) in engine_board.cells]
                if adjacent:
                    a = (barrel[0]-adjacent[0][0], barrel[1]-adjacent[0][1])
                    self.assertFalse(engine_board.can_step(a, barrel, set()), board)

    def test_renderer_has_no_runtime_display_only_geometry_transforms(self):
        ui = (HERE / "paint_arena_web_ui_v1.py").read_text(encoding="utf-8")
        self.assertNotIn("obstacle_coordinate_map", ui)
        self.assertNotIn("starting_coordinate_map", ui)
        self.assertNotIn("build_obstacle_coordinate_map", ui)
        self.assertNotIn("build_starting_coordinate_map", ui)
        self.assertIn("canonical_gameplay_coordinates", ui)

if __name__ == "__main__":
    unittest.main()
