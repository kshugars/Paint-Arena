import json
import unittest
from pathlib import Path
from paint_arena_horizontal_mirror import (
    load_horizontal_mirror_mapping,
    build_horizontal_mirror_coordinate_map,
)

HERE = Path(__file__).resolve().parent

class HorizontalMirrorTests(unittest.TestCase):
    def test_counts_and_involution(self):
        for board, barrels, walls in (("bloom", 7, 12), ("whirl", 12, 9)):
            data = load_horizontal_mirror_mapping(board)
            self.assertEqual(len(data["barrels"]), barrels)
            self.assertEqual(len(data["walls"]), walls)
            mapping = data["cell_id_mirror_map"]
            self.assertEqual(len(set(mapping.values())), len(mapping))
            for cell, mirror in mapping.items():
                self.assertEqual(mapping[mirror], cell)

    def test_wall_segments_preserved(self):
        for board, expected in (("bloom", 36), ("whirl", 27)):
            data = load_horizontal_mirror_mapping(board)
            self.assertEqual(sum(len(w["edge_ids"]) for w in data["walls"]), expected)

    def test_coordinate_map_is_horizontal_reflection(self):
        for board in ("bloom", "whirl"):
            setup = json.loads((HERE / f"{board}_board_setup_v1.json").read_text())
            mapping = load_horizontal_mirror_mapping(board)
            coords = build_horizontal_mirror_coordinate_map(setup["cells"], mapping)
            self.assertEqual(len(coords), 115)
            # The displayed Board 2 affine calibration's mirror axis is x=881.5.
            def artwork_xy(q, r):
                return (881.547 - 125.556*q - 125.576*r,
                        1146.887 + 72.502*q - 72.448*r)
            for cell in setup["cells"]:
                q, r = int(cell["q"]), int(cell["r"])
                mq, mr = coords[f"{q},{r}"]
                x, y = artwork_xy(q, r)
                mx, my = artwork_xy(mq, mr)
                self.assertAlmostEqual(mx, 2*881.5-x, delta=0.5)
                self.assertAlmostEqual(my, y, delta=0.5)
                # Applying the mirror twice returns the original coordinate.
                self.assertEqual(coords[f"{mq},{mr}"], [q, r])

if __name__ == "__main__":
    unittest.main()
