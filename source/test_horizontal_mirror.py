import unittest
from paint_arena_horizontal_mirror import load_horizontal_mirror_mapping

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

if __name__ == "__main__":
    unittest.main()
