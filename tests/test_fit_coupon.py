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
