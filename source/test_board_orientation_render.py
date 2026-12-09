"""Regression tests for shared starts and board-specific artwork transforms."""
import json
import unittest
from pathlib import Path
from paint_arena_horizontal_mirror import (
    build_obstacle_coordinate_map, build_starting_coordinate_map,
    load_horizontal_mirror_mapping, rotate_axial,
)

HERE = Path(__file__).resolve().parent

class BoardOrientationRenderTests(unittest.TestCase):
    def setUp(self):
        self.layouts = {}
        for board in ("keep", "bloom", "whirl", "tree", "funnel", "spark"):
            suffix = "v14" if board == "keep" else "v1"
            self.layouts[board] = json.loads((HERE / f"{board}_board_setup_{suffix}.json").read_text())

    def test_all_six_boards_share_keep_starting_spaces(self):
        def by_coordinate(layout):
            by_id = {c["id"]: (int(c["q"]), int(c["r"])) for c in layout["cells"]}
            return {team: {by_id[cell_id] for cell_id in ids}
                    for team, ids in layout["starting_spaces"].items()}
        expected = by_coordinate(self.layouts["keep"])
        for board, layout in self.layouts.items():
            self.assertEqual(by_coordinate(layout), expected, board)

    def test_bloom_keeps_approved_horizontal_mirror(self):
        mapping = build_obstacle_coordinate_map("bloom", self.layouts["bloom"]["cells"])
        mirror = load_horizontal_mirror_mapping("bloom")["cell_id_mirror_map"]
        id_to_pos = {c["id"]: [int(c["q"]), int(c["r"])] for c in self.layouts["bloom"]["cells"]}
        for cell_id, pos in id_to_pos.items():
            self.assertEqual(mapping[f"{pos[0]},{pos[1]}"], id_to_pos[mirror[cell_id]])

    def test_whirl_is_current_mirror_then_clockwise_rotation(self):
        cells = self.layouts["whirl"]["cells"]
        mapping = build_obstacle_coordinate_map("whirl", cells)
        mirror = load_horizontal_mirror_mapping("whirl")["cell_id_mirror_map"]
        id_to_pos = {c["id"]: (int(c["q"]), int(c["r"])) for c in cells}
        for cell_id, pos in id_to_pos.items():
            mirrored = id_to_pos[mirror[cell_id]]
            expected = rotate_axial(*mirrored, "cw")
            self.assertEqual(mapping[f"{pos[0]},{pos[1]}"], list(expected))

    def test_tree_funnel_spark_rotate_obstacles_and_starts_ccw(self):
        for board in ("tree", "funnel", "spark"):
            cells = self.layouts[board]["cells"]
            expected = {f"{c['q']},{c['r']}": list(rotate_axial(int(c['q']), int(c['r']), "ccw")) for c in cells}
            self.assertEqual(build_obstacle_coordinate_map(board, cells), expected)
            self.assertEqual(build_starting_coordinate_map(board, cells), expected)

    def test_transforms_are_bijective_for_all_boards(self):
        for board, layout in self.layouts.items():
            coords = {f"{c['q']},{c['r']}" for c in layout["cells"]}
            for mapping in (build_obstacle_coordinate_map(board, layout["cells"]),
                            build_starting_coordinate_map(board, layout["cells"])):
                if mapping:
                    self.assertEqual(set(mapping), coords)
                    self.assertEqual({tuple(v) for v in mapping.values()}, {tuple(map(int, k.split(','))) for k in coords})

if __name__ == "__main__":
    unittest.main()
