#!/usr/bin/env python3
"""Generate a small 3D-printable Cherry MX switch socket tolerance test coupon (STL).

Prints in ~15 minutes and tests 5 square cutout sizes (13.8 to 14.2 mm by default)
with a 1.5 mm top snap-in plate and a 3.5 mm lower skirt for switch clip clearance.
No personal measurements are used or stored.
"""

from __future__ import annotations

import argparse
import math
import struct
from pathlib import Path
from typing import Iterable, List, Sequence, Tuple

Vec3 = Tuple[float, float, float]
Tri = Tuple[Vec3, Vec3, Vec3]

DEFAULT_SIZES_MM: Tuple[float, ...] = (13.8, 13.9, 14.0, 14.1, 14.2)


def _sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _normal(a: Vec3, b: Vec3, c: Vec3) -> Vec3:
    n = _cross(_sub(b, a), _sub(c, a))
    mag = math.sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2])
    if mag < 1e-12:
        return (0.0, 0.0, 0.0)
    return (n[0] / mag, n[1] / mag, n[2] / mag)


def _add_quad(tris: List[Tri], v0: Vec3, v1: Vec3, v2: Vec3, v3: Vec3) -> None:
    """Append two triangles for a CCW quad (v0 -> v1 -> v2 -> v3)."""
    tris.append((v0, v1, v2))
    tris.append((v0, v2, v3))


def _add_rect_ring(
    tris: List[Tri],
    ox0: float,
    oy0: float,
    ox1: float,
    oy1: float,
    ix0: float,
    iy0: float,
    ix1: float,
    iy1: float,
    z0: float,
    z1: float,
    include_outer_x0: bool = True,
    include_outer_x1: bool = True,
) -> None:
    """Build a watertight rectangular frame (outer box minus inner rectangular hole).

    All vertices are shared along exact coordinates so adjacent cells stitched at
    x = ox0 / ox1 form a single manifold solid when inner shared walls are omitted.
    """
    # Top face (z = z1, normal +Z): 4 quads around the hole
    _add_quad(tris, (ox0, oy0, z1), (ox1, oy0, z1), (ix1, iy0, z1), (ix0, iy0, z1))  # south
    _add_quad(tris, (ox1, oy0, z1), (ox1, oy1, z1), (ix1, iy1, z1), (ix1, iy0, z1))  # east
    _add_quad(tris, (ox1, oy1, z1), (ox0, oy1, z1), (ix0, iy1, z1), (ix1, iy1, z1))  # north
    _add_quad(tris, (ox0, oy1, z1), (ox0, oy0, z1), (ix0, iy0, z1), (ix0, iy1, z1))  # west

    # Bottom face (z = z0, normal -Z): reverse winding
    _add_quad(tris, (ox0, oy0, z0), (ix0, iy0, z0), (ix1, iy0, z0), (ox1, oy0, z0))
    _add_quad(tris, (ox1, oy0, z0), (ix1, iy0, z0), (ix1, iy1, z0), (ox1, oy1, z0))
    _add_quad(tris, (ox1, oy1, z0), (ix1, iy1, z0), (ix0, iy1, z0), (ox0, oy1, z0))
    _add_quad(tris, (ox0, oy1, z0), (ix0, iy1, z0), (ix0, iy0, z0), (ox0, oy0, z0))

    # Outer walls (normals pointing outward)
    _add_quad(tris, (ox0, oy0, z0), (ox1, oy0, z0), (ox1, oy0, z1), (ox0, oy0, z1))  # south (-Y)
    _add_quad(tris, (ox1, oy1, z0), (ox0, oy1, z0), (ox0, oy1, z1), (ox1, oy1, z1))  # north (+Y)
    if include_outer_x1:
        _add_quad(tris, (ox1, oy0, z0), (ox1, oy1, z0), (ox1, oy1, z1), (ox1, oy0, z1))  # east (+X)
    if include_outer_x0:
        _add_quad(tris, (ox0, oy1, z0), (ox0, oy0, z0), (ox0, oy0, z1), (ox0, oy1, z1))  # west (-X)

    # Inner hole walls (normals pointing into the hole)
    _add_quad(tris, (ix0, iy0, z0), (ix0, iy0, z1), (ix1, iy0, z1), (ix1, iy0, z0))  # south (+Y)
    _add_quad(tris, (ix1, iy0, z0), (ix1, iy0, z1), (ix1, iy1, z1), (ix1, iy1, z0))  # east (-X)
    _add_quad(tris, (ix1, iy1, z0), (ix1, iy1, z1), (ix0, iy1, z1), (ix0, iy1, z0))  # north (-Y)
    _add_quad(tris, (ix0, iy1, z0), (ix0, iy1, z1), (ix0, iy0, z1), (ix0, iy0, z0))  # west (+X)


def _add_box(
    tris: List[Tri],
    x0: float,
    y0: float,
    z0: float,
    x1: float,
    y1: float,
    z1: float,
) -> None:
    """Append a watertight axis-aligned box."""
    # Top (+Z) and bottom (-Z)
    _add_quad(tris, (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1))
    _add_quad(tris, (x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0))
    # South (-Y) and north (+Y)
    _add_quad(tris, (x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1))
    _add_quad(tris, (x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1))
    # West (-X) and east (+X)
    _add_quad(tris, (x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1))
    _add_quad(tris, (x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1))


def build_mx_fit_coupon_triangles(
    cutout_sizes_mm: Sequence[float] = DEFAULT_SIZES_MM,
    pitch_mm: float = 19.2,
    plate_depth_mm: float = 24.0,
    plate_thickness_mm: float = 1.5,
    skirt_height_mm: float = 3.5,
    skirt_wall_mm: float = 2.0,
) -> Tuple[List[Tri], dict]:
    """Build triangles for a support-free MX switch snap-fit tolerance coupon.

    Printed upside-down (switch plate flat on the build bed at z = 0 .. plate_thickness_mm,
    perimeter skirt growing upward at z = plate_thickness_mm .. plate_thickness_mm + skirt_height_mm,
    and 1..N tactile index pips on top of the front skirt rim) so there are ZERO overhangs
    and ZERO supports needed. Flip the printed part over to snap MX switches in from the flat face.
    """
    sizes = [float(s) for s in cutout_sizes_mm]
    if not sizes:
        raise ValueError("cutout_sizes_mm must not be empty")
    for s in sizes:
        if not (13.0 <= s <= 15.0):
            raise ValueError(f"Cutout size {s} mm out of safe MX range [13.0, 15.0]")
        if s >= pitch_mm - 2.0:
            raise ValueError(f"Cutout size {s} mm too close to pitch {pitch_mm} mm")
        if s >= plate_depth_mm - 2.0:
            raise ValueError(f"Cutout size {s} mm too close to plate depth {plate_depth_mm} mm")

    if plate_thickness_mm <= 0.5 or skirt_height_mm < 0.0:
        raise ValueError("Invalid plate thickness or skirt height")

    tris: List[Tri] = []
    n = len(sizes)
    total_w = n * pitch_mm
    z_plate_top = plate_thickness_mm
    z_skirt_top = plate_thickness_mm + skirt_height_mm

    # 1. Switch plate flat on build bed (z = 0 .. plate_thickness_mm): zero overhangs!
    for idx, size in enumerate(sizes):
        ox0 = idx * pitch_mm
        ox1 = (idx + 1) * pitch_mm
        cx = 0.5 * (ox0 + ox1)
        cy = 0.5 * plate_depth_mm
        half = 0.5 * size
        _add_rect_ring(
            tris,
            ox0=ox0,
            oy0=0.0,
            ox1=ox1,
            oy1=plate_depth_mm,
            ix0=cx - half,
            iy0=cy - half,
            ix1=cx + half,
            iy1=cy + half,
            z0=0.0,
            z1=z_plate_top,
            include_outer_x0=(idx == 0),
            include_outer_x1=(idx == n - 1),
        )

    # 2. Hollow perimeter skirt growing upward (z = plate_thickness_mm .. z_skirt_top)
    if skirt_height_mm > 0.0:
        _add_rect_ring(
            tris,
            ox0=0.0,
            oy0=0.0,
            ox1=total_w,
            oy1=plate_depth_mm,
            ix0=skirt_wall_mm,
            iy0=skirt_wall_mm,
            ix1=total_w - skirt_wall_mm,
            iy1=plate_depth_mm - skirt_wall_mm,
            z0=z_plate_top,
            z1=z_skirt_top,
            include_outer_x0=True,
            include_outer_x1=True,
        )

    # 3. Raised tactile index pips on top of the front skirt rim (1 pip = smallest .. N pips = largest)
    pip_base_z = z_skirt_top
    for idx in range(n):
        cx = (idx + 0.5) * pitch_mm
        pip_count = idx + 1
        pip_w = 1.2
        pip_gap = 1.0
        span = pip_count * pip_w + (pip_count - 1) * pip_gap
        start_x = cx - 0.5 * span
        for p in range(pip_count):
            px0 = start_x + p * (pip_w + pip_gap)
            _add_box(tris, px0, 0.3, pip_base_z, px0 + pip_w, min(skirt_wall_mm - 0.3, 1.7), pip_base_z + 0.8)

    # 4. Center mesh around (0, 0) in XY (keeping z_min = 0) so slicers rotate/arrange cleanly
    cx_off = 0.5 * total_w
    cy_off = 0.5 * plate_depth_mm
    tris = [
        (
            (a[0] - cx_off, a[1] - cy_off, a[2]),
            (b[0] - cx_off, b[1] - cy_off, b[2]),
            (c[0] - cx_off, c[1] - cy_off, c[2]),
        )
        for a, b, c in tris
    ]

    meta = {
        "cutout_sizes_mm": sizes,
        "pitch_mm": pitch_mm,
        "dimensions_mm": {
            "width": round(total_w, 3),
            "depth": round(plate_depth_mm, 3),
            "height": round(z_skirt_top + 0.8, 3),
        },
        "plate_thickness_mm": plate_thickness_mm,
        "skirt_height_mm": skirt_height_mm,
        "triangle_count": len(tris),
    }
    return tris, meta


def write_binary_stl(path: Path, triangles: Iterable[Tri], header_text: str = "MX fit coupon") -> int:
    """Write a standard binary STL file and return triangle count."""
    tri_list = list(triangles)
    path.parent.mkdir(parents=True, exist_ok=True)
    header = header_text.encode("ascii", errors="ignore")[:80].ljust(80, b"\x00")
    with path.open("wb") as fh:
        fh.write(header)
        fh.write(struct.pack("<I", len(tri_list)))
        for a, b, c in tri_list:
            n = _normal(a, b, c)
            fh.write(
                struct.pack(
                    "<12fH",
                    n[0], n[1], n[2],
                    a[0], a[1], a[2],
                    b[0], b[1], b[2],
                    c[0], c[1], c[2],
                    0,
                )
            )
    return len(tri_list)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate a 3D-printable Cherry MX switch fit test coupon (STL).")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(".local/prints/mx-fit-coupon.stl"),
        help="Output STL path (default: .local/prints/mx-fit-coupon.stl)",
    )
    parser.add_argument(
        "--sizes",
        type=float,
        nargs="+",
        default=list(DEFAULT_SIZES_MM),
        help="Square cutout sizes in mm (default: 13.8 13.9 14.0 14.1 14.2)",
    )
    parser.add_argument("--plate-thickness", type=float, default=1.5, help="Top plate thickness in mm (default: 1.5)")
    parser.add_argument("--skirt-height", type=float, default=3.5, help="Under-plate skirt height in mm (default: 3.5)")
    args = parser.parse_args(argv)

    tris, meta = build_mx_fit_coupon_triangles(
        cutout_sizes_mm=args.sizes,
        plate_thickness_mm=args.plate_thickness,
        skirt_height_mm=args.skirt_height,
    )
    count = write_binary_stl(args.output, tris, header_text="Cosmos MX Switch Fit Coupon (mm)")
    print(f"Wrote {args.output} ({count} triangles)")
    print(
        f"Size: {meta['dimensions_mm']['width']} x {meta['dimensions_mm']['depth']} x {meta['dimensions_mm']['height']} mm"
    )
    print(f"Cutouts (1..{len(args.sizes)} front pips): {', '.join(f'{s:.2f} mm' for s in meta['cutout_sizes_mm'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
