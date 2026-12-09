import json
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent

class BoardArtworkRegistrationTests(unittest.TestCase):
    def test_all_six_layouts_fit_their_artwork_registration(self):
        files = {
            "keep": ("keep_board_setup_v14.json", False),
            "bloom": ("bloom_board_setup_v1.json", False),
            "whirl": ("whirl_board_setup_v1.json", False),
            "spark": ("spark_board_setup_v1.json", True),
            "funnel": ("funnel_board_setup_v1.json", True),
            "tree": ("tree_board_setup_v1.json", True),
        }
        for board, (filename, board1) in files.items():
            data = json.loads((HERE / filename).read_text(encoding="utf-8"))
            for cell in data["cells"]:
                q, r = cell["q"], cell["r"]
                if board1:
                    x = 881.547 - 125.576*q - 0.0204*r
                    y = 1146.887 - 72.448*q - 144.95*r
                else:
                    x = 881.547 - 125.556*q - 125.576*r
                    y = 1146.887 + 72.502*q - 72.448*r
                expected = cell["source_image_center_px"]
                self.assertLessEqual(abs(x - expected[0]), 1.0, board + "/" + cell["id"] + " x")
                self.assertLessEqual(abs(y - expected[1]), 1.0, board + "/" + cell["id"] + " y")

if __name__ == "__main__":
    unittest.main()
