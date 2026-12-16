import struct
import tempfile
import unittest
from pathlib import Path

from scripts.generate_fit_coupon import (
    DEFAULT_SIZES_MM,
    build_mx_fit_coupon_triangles,
    write_binary_stl,
)


class FitCouponTests(unittest.TestCase):
    def test_generates_valid_binary_stl(self) -> None:
        tris, meta = build_mx_fit_coupon_triangles()
        self.assertEqual(meta["cutout_sizes_mm"], list(DEFAULT_SIZES_MM))
        self.assertGreater(len(tris), 100)
        xs = [v[0] for tri in tris for v in tri]
        ys = [v[1] for tri in tris for v in tri]
        zs = [v[2] for tri in tris for v in tri]
        self.assertAlmostEqual(min(xs) + max(xs), 0.0, places=5)
        self.assertAlmostEqual(min(ys) + max(ys), 0.0, places=5)
        self.assertAlmostEqual(min(zs), 0.0, places=5)
        # Verify zero unsupported midair overhangs: downward-facing faces only occur
        # on the build bed (z=0) or resting directly on the solid plate/skirt rim.
        plate_h = meta["plate_thickness_mm"]
        skirt_top = plate_h + meta["skirt_height_mm"]
        for a, b, c in tris:
            ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
            vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
            nz = ux * vy - uy * vx
            z_avg = (a[2] + b[2] + c[2]) / 3.0
            if nz < -1e-6:
                on_bed = z_avg < 1e-4
                on_plate_rim = abs(z_avg - plate_h) < 1e-4
                on_skirt_rim = abs(z_avg - skirt_top) < 1e-4
                self.assertTrue(on_bed or on_plate_rim or on_skirt_rim, f"Unsupported overhang at z={z_avg}")

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "coupon.stl"
            count = write_binary_stl(out, tris)
            self.assertEqual(count, len(tris))
            raw = out.read_bytes()
            # Binary STL = 80-byte header + 4-byte uint32 count + 50 bytes per triangle
            self.assertEqual(len(raw), 84 + 50 * len(tris))
            stored_count = struct.unpack("<I", raw[80:84])[0]
            self.assertEqual(stored_count, len(tris))

    def test_rejects_out_of_range_cutout(self) -> None:
        with self.assertRaises(ValueError):
            build_mx_fit_coupon_triangles(cutout_sizes_mm=[12.0, 14.0])
        with self.assertRaises(ValueError):
            build_mx_fit_coupon_triangles(cutout_sizes_mm=[])


if __name__ == "__main__":
    unittest.main()
