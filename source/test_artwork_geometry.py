import unittest
from paint_arena_artwork_geometry import load_artwork_wall_geometry


class ArtworkGeometryTests(unittest.TestCase):
    def test_keep_revision4_counts_and_approval(self):
        result = load_artwork_wall_geometry("keep")
        self.assertEqual(result["approval_status"], "user_approved")
        self.assertEqual(len(result["walls"]), 12)
        self.assertEqual(sum(len(w["segments"]) for w in result["walls"]), 36)
        self.assertEqual(len(result["barrels_preserved"]), 9)

    def test_scaled_coordinates(self):
        base = load_artwork_wall_geometry("keep", 5400, 5400)
        half = load_artwork_wall_geometry("keep", 2700, 2700)
        p = base["walls"][0]["segments"][0]["start"]
        q = half["walls"][0]["segments"][0]["start"]
        self.assertAlmostEqual(q[0], p[0] / 2, places=3)
        self.assertAlmostEqual(q[1], p[1] / 2, places=3)

    def test_other_boards_are_not_fabricated(self):
        with self.assertRaises(KeyError):
            load_artwork_wall_geometry("bloom")


if __name__ == "__main__":
    unittest.main()
