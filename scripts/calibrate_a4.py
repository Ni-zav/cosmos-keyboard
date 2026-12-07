"""Local-only A4 planar calibration with automatic corner detection and manual correction."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
A4_SHORT_MM = 210.0
A4_LONG_MM = 297.0
A4_ASPECT = A4_LONG_MM / A4_SHORT_MM  # ~1.4142


def private_output(path):
    path = Path(path).expanduser().resolve()
    if not path.is_relative_to(ROOT / ".local"):
        raise ValueError("Write outputs only inside the ignored .local directory")
    return path


def order_corners(points):
    """Order four 2D points clockwise starting from top-left: [TL, TR, BR, BL]."""
    pts = np.asarray(points, dtype=np.float64)
    if pts.shape != (4, 2) or not np.isfinite(pts).all():
        raise ValueError("Four finite 2D points required")
    s = pts.sum(axis=1)
    diff = np.diff(pts, axis=1).ravel()  # y - x
    tl = pts[int(np.argmin(s))]
    br = pts[int(np.argmax(s))]
    tr = pts[int(np.argmin(diff))]
    bl = pts[int(np.argmax(diff))]
    ordered = np.array([tl, tr, br, bl], dtype=np.float64)
    # Verify distinctness and clockwise orientation (positive area in image coords where y points down)
    if len(np.unique(ordered, axis=0)) < 4:
        # Fallback: sort by angle around centroid
        center = pts.mean(axis=0)
        angles = np.arctan2(pts[:, 1] - center[1], pts[:, 0] - center[0])
        ordered = pts[np.argsort(angles)]
        # Rotate so TL (min x+y) is first
        start = int(np.argmin(ordered.sum(axis=1)))
        ordered = np.roll(ordered, -start, axis=0)
    if cv2.contourArea(ordered.astype(np.float32), oriented=True) < 0:
        ordered = ordered[[0, 3, 2, 1]]
    return ordered.tolist()


def _quad_from_contour(contour):
    """Approximate a convex hull as a 4-point quadrilateral."""
    hull = cv2.convexHull(contour)
    peri = cv2.arcLength(hull, True)
    if peri <= 0:
        return None
    for eps_factor in (0.015, 0.02, 0.03, 0.04, 0.05, 0.06, 0.08):
        approx = cv2.approxPolyDP(hull, eps_factor * peri, True)
        if len(approx) == 4:
            return approx.reshape(4, 2).astype(np.float64)
    # Fallback to minimum-area rotated rectangle
    rect = cv2.minAreaRect(hull)
    box = cv2.boxPoints(rect)
    return box.astype(np.float64)


def _score_quad(quad, contour, img_w, img_h):
    ordered = np.asarray(order_corners(quad), dtype=np.float32)
    if not cv2.isContourConvex(ordered):
        return -1.0, {}
    quad_area = float(cv2.contourArea(ordered))
    img_area = float(img_w * img_h)
    area_frac = quad_area / max(img_area, 1.0)
    if area_frac < 0.08 or area_frac > 0.96:
        return -1.0, {}

    cnt_area = float(cv2.contourArea(contour))
    fill_ratio = min(cnt_area, quad_area) / max(cnt_area, quad_area, 1.0)

    # Edge lengths (TL-TR, TR-BR, BR-BL, BL-TL)
    edges = [
        float(np.linalg.norm(ordered[(i + 1) % 4] - ordered[i]))
        for i in range(4)
    ]
    if min(edges) < 20.0:
        return -1.0, {}
    avg_w = 0.5 * (edges[0] + edges[2])
    avg_h = 0.5 * (edges[1] + edges[3])
    aspect = max(avg_w, avg_h) / max(min(avg_w, avg_h), 1e-6)
    if aspect > 2.3:
        return -1.0, {}

    # Check if corners stay inside the image boundary (not cropped)
    margin = 3.0
    touches_border = bool(
        np.any(ordered[:, 0] <= margin)
        or np.any(ordered[:, 0] >= img_w - 1 - margin)
        or np.any(ordered[:, 1] <= margin)
        or np.any(ordered[:, 1] >= img_h - 1 - margin)
    )

    # Aspect ratio closeness to A4 (1.414), allowing perspective distortion
    aspect_err = abs(aspect - A4_ASPECT) / A4_ASPECT
    aspect_score = max(0.0, 1.0 - aspect_err)
    border_bonus = 0.0 if touches_border else 0.35
    score = 0.45 * fill_ratio + 0.20 * aspect_score + border_bonus

    suggested_orientation = "landscape" if avg_w >= avg_h else "portrait"
    return score, {
        "area_fraction": round(area_frac, 4),
        "fill_ratio": round(fill_ratio, 4),
        "apparent_aspect": round(aspect, 4),
        "touches_border": touches_border,
        "suggested_orientation": suggested_orientation,
    }


def detect_a4_corners(image):
    """Automatically detect four A4 paper corners in [TL, TR, BR, BL] pixel order.

    Returns (corners_px, metadata_dict). Raises ValueError if no plausible paper
    quadrilateral is found.
    """
    if image is None or image.size == 0:
        raise ValueError("Empty input image")
    orig_h, orig_w = image.shape[:2]
    scale = min(1.0, 1000.0 / max(orig_h, orig_w))
    small = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1.0 else image
    sh, sw = small.shape[:2]

    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY) if small.ndim == 3 else small
    blur = cv2.GaussianBlur(gray, (5, 5), 0)

    candidates = []
    # Strategy 1 & 2: HSV white-paper segmentation (robust when a hand sits on the paper)
    if small.ndim == 3:
        hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
        for name, s_max, v_min in (
            ("hsv_white_strict", 55, 145),
            ("hsv_white_medium", 65, 135),
            ("hsv_white_loose", 80, 120),
        ):
            mask = ((hsv[:, :, 1] < s_max) & (hsv[:, :, 2] > v_min)).astype(np.uint8) * 255
            candidates.append((name, mask))

    # Strategy 3: Otsu thresholding on grayscale
    _, otsu = cv2.threshold(blur, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    candidates.append(("otsu_gray", otsu))

    # Strategy 4: Canny edges + dilation
    edges = cv2.Canny(blur, 40, 120)
    edges = cv2.dilate(edges, cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5)), iterations=2)
    candidates.append(("canny_edges", edges))

    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (9, 9))
    best = None

    for method, mask in candidates:
        closed = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        closed = cv2.morphologyEx(closed, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5)))
        cnts, _ = cv2.findContours(closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not cnts:
            continue
        for cnt in sorted(cnts, key=cv2.contourArea, reverse=True)[:3]:
            quad = _quad_from_contour(cnt)
            if quad is None:
                continue
            score, meta = _score_quad(quad, cnt, sw, sh)
            if score > 0 and (best is None or score > best[0]):
                best = (score, quad, method, meta)

    if best is None:
        raise ValueError("Could not automatically detect four A4 paper corners; use manual selection")

    score, quad_small, method, meta = best
    corners_full = (np.asarray(order_corners(quad_small), dtype=np.float64) / scale)

    # Sub-pixel corner refinement on full-resolution grayscale image
    full_gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    corners_f32 = corners_full.astype(np.float32).reshape(-1, 1, 2)
    win = max(5, min(21, int(min(orig_w, orig_h) * 0.008)))
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.05)
    try:
        refined = cv2.cornerSubPix(full_gray, corners_f32.copy(), (win, win), (-1, -1), criteria)
        # Only accept refinement if displacement is modest (< 2% of image diagonal)
        max_shift = 0.02 * float(np.hypot(orig_w, orig_h))
        if np.max(np.linalg.norm(refined.reshape(4, 2) - corners_full, axis=1)) < max_shift:
            corners_full = refined.reshape(4, 2).astype(np.float64)
    except cv2.error:
        pass

    corners_ordered = order_corners(corners_full)
    info = {
        "method": method,
        "confidence": round(min(1.0, score), 4),
        **meta,
    }
    return corners_ordered, info


def draw_corners_overlay(image, corners):
    """Return a copy of image with the detected A4 quadrilateral and corner labels drawn."""
    out = image.copy()
    pts = np.asarray(corners, dtype=np.int32)
    cv2.polylines(out, [pts], isClosed=True, color=(0, 220, 0), thickness=max(2, image.shape[1] // 400))
    labels = ["1:TL", "2:TR", "3:BR", "4:BL"]
    radius = max(6, image.shape[1] // 180)
    font_scale = max(0.6, image.shape[1] / 1800.0)
    thickness = max(2, int(font_scale * 2))
    for i, (x, y) in enumerate(corners):
        p = (round(x), round(y))
        cv2.circle(out, p, radius, (0, 180, 255), -1)
        cv2.circle(out, p, radius + 2, (0, 0, 0), 2)
        cv2.putText(out, labels[i], (p[0] + radius + 4, p[1] + radius),
                    cv2.FONT_HERSHEY_SIMPLEX, font_scale, (0, 200, 255), thickness)
    return out


def rectify(image, corners, width_mm, height_mm, scale):
    src = np.asarray(corners, dtype=np.float32)
    if src.shape != (4, 2) or not np.isfinite(src).all():
        raise ValueError("Four finite corners required")
    if not cv2.isContourConvex(src) or cv2.contourArea(src, oriented=True) <= 100:
        raise ValueError("Select distinct clockwise corners in TL, TR, BR, BL order")
    w, h = round(width_mm * scale) + 1, round(height_mm * scale) + 1
    dst = np.array([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]], np.float32)
    matrix = cv2.getPerspectiveTransform(src, dst)
    if not np.isfinite(matrix).all() or abs(np.linalg.det(matrix)) < 1e-12:
        raise ValueError("Invalid perspective transform")
    return cv2.warpPerspective(image, matrix, (w, h)), matrix


def select_points(image, title, count=None, initial_points=None):
    """Interactive point selector / corner corrector.

    When initial_points is provided (e.g. 4 auto-detected corners), clicking near
    a point or dragging moves that corner. Press R to reset to initial_points,
    C to clear and re-click from scratch, Enter to confirm, Esc to cancel.
    """
    ratio = min(1.0, 1250 / image.shape[1], 820 / image.shape[0])
    preview = cv2.resize(image, None, fx=ratio, fy=ratio)
    initial = [tuple(p) for p in initial_points] if initial_points else []
    points = list(initial)
    state = {"drag_idx": None}

    def nearest_idx(x_orig, y_orig, max_dist_px=35.0):
        if not points:
            return None
        dists = [np.hypot((px - x_orig) * ratio, (py - y_orig) * ratio) for px, py in points]
        idx = int(np.argmin(dists))
        return idx if dists[idx] <= max_dist_px else None

    def mouse(event, x, y, flags, param):
        x_orig, y_orig = x / ratio, y / ratio
        if event == cv2.EVENT_LBUTTONDOWN:
            idx = nearest_idx(x_orig, y_orig)
            if idx is not None and (count is not None and len(points) == count):
                state["drag_idx"] = idx
                points[idx] = (x_orig, y_orig)
            elif count is None or len(points) < count:
                points.append((x_orig, y_orig))
            elif idx is not None:
                state["drag_idx"] = idx
                points[idx] = (x_orig, y_orig)
        elif event == cv2.EVENT_MOUSEMOVE and state["drag_idx"] is not None:
            points[state["drag_idx"]] = (x_orig, y_orig)
        elif event == cv2.EVENT_LBUTTONUP:
            state["drag_idx"] = None

    cv2.namedWindow(title, cv2.WINDOW_AUTOSIZE)
    cv2.setMouseCallback(title, mouse)
    try:
        while True:
            frame = preview.copy()
            if count == 4 and len(points) == 4:
                poly = np.array([(round(x * ratio), round(y * ratio)) for x, y in points], np.int32)
                cv2.polylines(frame, [poly], True, (0, 220, 0), 2)
            for i, (x, y) in enumerate(points):
                p = (round(x * ratio), round(y * ratio))
                cv2.circle(frame, p, 6, (0, 200, 255), -1)
                cv2.putText(frame, str(i + 1), (p[0] + 8, p[1] + 8),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 200, 255), 2)
            cv2.imshow(title, frame)
            key = cv2.waitKey(30) & 255
            if key == 27 or cv2.getWindowProperty(title, cv2.WND_PROP_VISIBLE) < 1:
                raise SystemExit("Cancelled")
            if key in (ord("r"), ord("R")):
                points[:] = list(initial)
            if key in (ord("c"), ord("C")):
                points.clear()
            if key in (10, 13) and (
                (count is not None and len(points) == count)
                or (count is None and len(points) % 2 == 0)
            ):
                return order_corners(points) if count == 4 else points
    finally:
        cv2.destroyAllWindows()


def calibrate_image(
    image_path,
    output_path,
    orientation="auto",
    scale=5,
    auto=False,
    manual=False,
    measure=False,
    overwrite=False,
    corners_override=None,
):
    """Run full A4 calibration pipeline and save rectified PNG + JSON + overlay."""
    output = private_output(output_path)
    if output.suffix.lower() != ".png":
        raise ValueError("Output must be PNG")
    metadata = private_output(output.with_suffix(".json"))
    overlay_path = private_output(output.with_name(f"{output.stem}_corners.png"))
    if (output.exists() or metadata.exists() or overlay_path.exists()) and not overwrite:
        raise FileExistsError("Output or sidecar already exists; choose a new name or pass --overwrite")

    image = cv2.imread(str(Path(image_path).expanduser()))
    if image is None:
        raise ValueError(f"Could not load input image: {image_path}")

    detection_info = None
    if corners_override is not None:
        corners = order_corners(corners_override)
        corner_source = "cli_override"
    elif manual:
        corners = select_points(image, "A4: TL TR BR BL | Enter confirm, R reset, Esc cancel", 4)
        corner_source = "manual"
    else:
        try:
            detected, detection_info = detect_a4_corners(image)
        except ValueError:
            if auto:
                raise
            detected = None
        if auto:
            corners = detected
            corner_source = "auto"
        else:
            corners = select_points(
                image,
                "A4 corners: drag to adjust | Enter confirm, R reset, C clear, Esc cancel",
                4,
                initial_points=detected,
            )
            corner_source = "auto+manual_review" if detected is not None else "manual"

    if orientation == "auto":
        # Always compute orientation from the final confirmed corners (never stale pre-edit guesses)
        pts = np.asarray(corners, dtype=np.float64)
        avg_w = 0.5 * (np.linalg.norm(pts[1] - pts[0]) + np.linalg.norm(pts[2] - pts[3]))
        avg_h = 0.5 * (np.linalg.norm(pts[2] - pts[1]) + np.linalg.norm(pts[3] - pts[0]))
        resolved_orientation = "landscape" if avg_w >= avg_h else "portrait"
    else:
        resolved_orientation = orientation

    width, height = (A4_SHORT_MM, A4_LONG_MM) if resolved_orientation == "portrait" else (A4_LONG_MM, A4_SHORT_MM)
    flat, matrix = rectify(image, corners, width, height, scale)

    pairs = []
    if measure:
        points = select_points(flat, "Select point pairs | Enter confirm, R reset, Esc cancel")
        for a, b in zip(points[::2], points[1::2]):
            a_mm, b_mm = np.array(a) / scale, np.array(b) / scale
            distance = float(np.linalg.norm(a_mm - b_mm))
            print(f"Projected distance: {distance:.2f} mm")
            pairs.append({"a_mm": a_mm.tolist(), "b_mm": b_mm.tolist(), "distance_mm": distance})

    output.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(output), flat):
        raise OSError("Could not save rectified PNG")

    overlay = draw_corners_overlay(image, corners)
    if not cv2.imwrite(str(overlay_path), overlay):
        raise OSError("Could not save corner overlay PNG")

    payload = {
        "schema": "a4-calibration-v2",
        "source_image": str(Path(image_path).expanduser().name),
        "orientation": resolved_orientation,
        "paper_mm": [width, height],
        "nominal_px_per_mm": scale,
        "corner_source": corner_source,
        "detection": detection_info,
        "corners_px": corners,
        "homography": matrix.tolist(),
        "projected_distances": pairs,
        "overlay_image": overlay_path.name,
        "validation": "unverified; compare independent physical ruler lengths",
    }
    metadata.write_text(json.dumps(payload, indent=2) + "\n")
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True)
    parser.add_argument("--orientation", choices=["auto", "portrait", "landscape"], default="auto")
    parser.add_argument("--output", required=True)
    parser.add_argument("--scale", type=int, choices=range(2, 11), default=5)
    parser.add_argument("--auto", action="store_true", help="Non-interactive automatic corner detection")
    parser.add_argument("--manual", action="store_true", help="Skip auto-detection and click corners manually")
    parser.add_argument("--measure", action="store_true", help="Measure point pairs after rectification")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing output inside .local/")
    args = parser.parse_args()
    try:
        payload = calibrate_image(
            image_path=args.image,
            output_path=args.output,
            orientation=args.orientation,
            scale=args.scale,
            auto=args.auto,
            manual=args.manual,
            measure=args.measure,
            overwrite=args.overwrite,
        )
    except (ValueError, FileExistsError) as exc:
        parser.error(str(exc))
    print(
        f"Saved private calibration output ({payload['orientation']}, "
        f"{payload['corner_source']}); verify scale with a ruler."
    )


if __name__ == "__main__":
    main()
