import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from calibrate_a4 import rectify, private_output


class CalibrationTests(unittest.TestCase):
    def test_known_rectangle(self):
        image = np.zeros((400, 300, 3), np.uint8)
        flat, matrix = rectify(image, [(20, 20), (230, 20), (230, 317), (20, 317)], 210, 297, 2)
        self.assertEqual(flat.shape, (595, 421, 3))
        p = matrix @ np.array([120, 120, 1])
        np.testing.assert_allclose(p[:2] / p[2], [200, 200], atol=1e-6)

    def test_degenerate_rejected(self):
        with self.assertRaises(ValueError):
            rectify(np.zeros((20, 20, 3), np.uint8), [(0, 0)] * 4, 210, 297, 2)

    def test_public_output_rejected(self):
        with self.assertRaises(ValueError):
            private_output(Path(__file__).resolve().parents[1] / "public.png")


if __name__ == "__main__":
    unittest.main()
