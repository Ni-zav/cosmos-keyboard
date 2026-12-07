import shutil
import sys
import unittest
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from calibrate_a4 import calibrate_image, detect_a4_corners, order_corners, private_output, rectify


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

    def test_order_corners_shuffled(self):
        pts = [(230, 317), (20, 20), (20, 317), (230, 20)]
        ordered = order_corners(pts)
        np.testing.assert_allclose(ordered, [[20, 20], [230, 20], [230, 317], [20, 317]])

    def test_detect_a4_corners_synthetic_perspective(self):
        # Synthetic dark desk with a perspective-warped white A4 sheet (landscape)
        img = np.full((600, 800, 3), (45, 55, 70), dtype=np.uint8)
        gt = np.array([[150, 130], [630, 105], [700, 460], [110, 495]], dtype=np.int32)
        cv2.fillConvexPoly(img, gt, (235, 235, 235))
        corners, info = detect_a4_corners(img)
        self.assertEqual(info["suggested_orientation"], "landscape")
        self.assertFalse(info["touches_border"])
        np.testing.assert_allclose(corners, gt, atol=6.0)

    def test_sidecar_symlink_escape_and_overwrite_rejected(self):
        tmp = ROOT / ".local" / "_test_cal_reg"
        if tmp.exists():
            shutil.rmtree(tmp)
        tmp.mkdir(parents=True, exist_ok=True)
        try:
            img_path = tmp / "in.png"
            img = np.full((300, 400, 3), 240, dtype=np.uint8)
            cv2.imwrite(str(img_path), img)

            # Existing sidecar overlay must block overwrite=False
            out_png = tmp / "out.png"
            sidecar = tmp / "out_corners.png"
            sidecar.write_bytes(b"existing")
            with self.assertRaises(FileExistsError):
                calibrate_image(
                    img_path, out_png, orientation="auto", scale=2,
                    corners_override=[(20, 20), (180, 20), (180, 260), (20, 260)],
                    overwrite=False,
                )

            # Sidecar symlink pointing outside .local/ must be rejected
            sidecar.unlink()
            sidecar.symlink_to(ROOT / "README.md")
            with self.assertRaises(ValueError):
                calibrate_image(
                    img_path, out_png, orientation="auto", scale=2,
                    corners_override=[(20, 20), (180, 20), (180, 260), (20, 260)],
                    overwrite=True,
                )
            sidecar.unlink()

            # Auto orientation follows confirmed portrait corners even on landscape image
            payload = calibrate_image(
                img_path, out_png, orientation="auto", scale=2,
                corners_override=[(20, 20), (180, 20), (180, 260), (20, 260)],
                overwrite=True,
            )
            self.assertEqual(payload["orientation"], "portrait")
            self.assertEqual(payload["paper_mm"], [210.0, 297.0])
        finally:
            if tmp.exists():
                shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main()
