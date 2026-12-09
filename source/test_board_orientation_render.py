"""Regression tests for shared starts and board-specific obstacle artwork transforms."""
import json
import unittest
from pathlib import Path
from paint_arena_horizontal_mirror import build_obstacle_coordinate_map

HERE = Path(__file__).resolve().parent

class BoardOrientationRenderTests(unittest.TestCase):
    def setUp(self):
        self.keep = json.loads((HERE / "keep_board_setup_v14.json").read_text())
        self.bloom = json.loads((HERE / "bloom_board_setup_v1.json").read_text())
        self.whirl = json.loads((HERE / "whirl_board_setup_v1.json").read_text())

    def test_all_boards_share_keep_starting_spaces(self):
        self.assertEqual(self.bloom["starting_spaces"], self.keep["starting_spaces"])
        self.assertEqual(self.whirl["starting_spaces"], self.keep["starting_spaces"])

    def test_bloom_obstacles_keep_horizontal_mirror_mapping(self):
        mapping = build_obstacle_coordinate_map("bloom", self.bloom["cells"])
        self.assertEqual(len(mapping), 115)
        self.assertEqual(len(set(map(tuple, mapping.values()))), 115)

    def test_whirl_obstacles_use_horizontal_mirror(self):
        mapping = build_obstacle_coordinate_map("whirl", self.whirl["cells"])
        self.assertEqual(len(mapping), 115)
        self.assertEqual(len(set(map(tuple, mapping.values()))), 115)
        from paint_arena_horizontal_mirror import load_horizontal_mirror_mapping
        expected = build_obstacle_coordinate_map("whirl", self.whirl["cells"])
        self.assertEqual(mapping, expected)
        mirror = load_horizontal_mirror_mapping("whirl")["cell_id_mirror_map"]
        id_to_pos = {c["id"]: [int(c["q"]), int(c["r"])] for c in self.whirl["cells"]}
        for cell_id, pos in id_to_pos.items():
            target = id_to_pos[mirror[cell_id]]
            self.assertEqual(mapping[f"{pos[0]},{pos[1]}"], target)

if __name__ == "__main__":
    unittest.main()
