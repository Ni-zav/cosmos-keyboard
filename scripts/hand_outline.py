"""Extract hand silhouette, fingertips, web valleys, and 21 landmarks from a
rectified A4 hand tracing (pen/pencil outline on white paper).

Fingertips, inter-finger webs, palm width, and wrist center are extracted
directly from the rectified tracing contour. Internal phalanx joints (MCP, PIP,
DIP) are estimated geometrically along each traced finger axis and explicitly
labeled `outline_estimated` so they are never confused with direct 3D/X-ray
measurements.
"""
import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from hand_landmarks import (
    FINGER_CONNECTIONS,
    LANDMARK_NAMES,
    compute_hand_metrics,
    correct_landmarks_interactive,
    draw_landmarks_overlay,
    generate_articulated_hand_html,
    private_output,
    validate_calibration_for_image,
)


def extract_hand_silhouette(image_bgr, border_pad_px=25):
    """Segment the traced hand outline on a rectified white A4 image and fill its interior."""
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY) if image_bgr.ndim == 3 else image_bgr.copy()
    h, w = gray.shape
    pad = min(border_pad_px, h // 10, w // 10)
    inner = gray[pad:h - pad, pad:w - pad]
    ih, iw = inner.shape

    blur = cv2.GaussianBlur(inner, (5, 5), 0)
    thr = cv2.adaptiveThreshold(
        blur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 31, 10
    )

    # Remove tiny noise speckles
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(thr)
    clean = np.zeros_like(thr)
    for i in range(1, num_labels):
        if stats[i, cv2.CC_STAT_AREA] >= 25:
            clean[labels == i] = 255

    # Detect which border edge the wrist opens onto
    strip = max(10, min(25, ih // 20))
    border_counts = {
        "bottom": int((clean[-strip:, :] > 0).sum()),
        "top": int((clean[:strip, :] > 0).sum()),
        "left": int((clean[:, :strip] > 0).sum()),
        "right": int((clean[:, -strip:] > 0).sum()),
    }
    wrist_side = max(border_counts, key=border_counts.get)
    if border_counts[wrist_side] == 0:
        wrist_side = "bottom"

    # Try progressively larger gap-closing kernels until flood-fill isolates a hand-sized interior
    sil_inner = None
    used_k = None
    for ksize in (11, 19, 27, 35, 45, 55):
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (ksize, ksize))
        thick = cv2.dilate(clean, k)
        if wrist_side == "bottom":
            thick[-1, :] = 255
        elif wrist_side == "top":
            thick[0, :] = 255
        elif wrist_side == "left":
            thick[:, 0] = 255
        else:
            thick[:, -1] = 255

        ff = thick.copy()
        ff_mask = np.zeros((ih + 2, iw + 2), np.uint8)
        for sx, sy in ((0, 0), (iw - 1, 0), (0, ih - 1), (iw - 1, ih - 1)):
            if ff[sy, sx] == 0:
                cv2.floodFill(ff, ff_mask, (sx, sy), 128)
        interior = (ff == 0).astype(np.uint8) * 255
        area_frac = float((interior > 0).mean())
        if area_frac >= 0.04:
            # Dilate interior by ksize (radius ksize//2) to recover the original drawn centerline
            sil_inner = cv2.dilate(interior, k)
            used_k = ksize
            break

    if sil_inner is None:
        raise ValueError("Could not close traced hand outline into a filled silhouette")

    # Keep only largest connected component
    cnts, _ = cv2.findContours(sil_inner, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not cnts:
        raise ValueError("No hand silhouette contour found")
    largest = max(cnts, key=cv2.contourArea)
    full_mask = np.zeros((h, w), dtype=np.uint8)
    shifted = largest + np.array([[[pad, pad]]], dtype=np.int32)
    cv2.drawContours(full_mask, [shifted], -1, 255, thickness=cv2.FILLED)
    return full_mask, wrist_side, used_k


def _contour_slice_min(cnt, idx_a, idx_b, dist_arr):
    """Find the minimum-distance contour point along the shorter arc between idx_a and idx_b."""
    n = len(cnt)
    fwd = (idx_b - idx_a) % n
    bwd = (idx_a - idx_b) % n
    if fwd <= bwd:
        indices = [(idx_a + k) % n for k in range(1, fwd)]
    else:
        indices = [(idx_b + k) % n for k in range(1, bwd)]
    if not indices:
        return cnt[idx_a].astype(np.float64)
    best_i = min(indices, key=lambda idx: dist_arr[idx])
    return cnt[best_i].astype(np.float64)


def extract_outline_landmarks(image_bgr, scale_px_per_mm, handedness_override=None):
    """Extract 21 landmarks (px) and outline features from a rectified A4 hand tracing."""
    mask, wrist_side, used_k = extract_hand_silhouette(image_bgr)
    dist_map = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
    _, max_r, _, palm_c = cv2.minMaxLoc(dist_map)
    palm_center = np.array([float(palm_c[0]), float(palm_c[1])], dtype=np.float64)

    cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    cnt = max(cnts, key=cv2.contourArea).reshape(-1, 2)
    n = len(cnt)

    # Radial distance from palm center along contour
    d = np.hypot(cnt[:, 0] - palm_center[0], cnt[:, 1] - palm_center[1])
    win = max(11, (n // 160) | 1)
    d_smooth = np.convolve(np.pad(d, win // 2, mode="wrap"), np.ones(win) / win, mode="valid")

    # Find local maxima (candidate fingertips) excluding the wrist boundary
    nb_half = max(20, n // 120)
    peaks = []
    for i in range(n):
        if d_smooth[i] <= 1.25 * max_r:
            continue
        if wrist_side == "bottom" and cnt[i, 1] > palm_center[1] + max_r * 0.45:
            continue
        if wrist_side == "top" and cnt[i, 1] < palm_center[1] - max_r * 0.45:
            continue
        # Check neighborhood maximum
        is_max = True
        for o in range(-nb_half, nb_half + 1):
            if o != 0 and d_smooth[(i + o) % n] > d_smooth[i]:
                is_max = False
                break
        if is_max:
            peaks.append((i, float(cnt[i, 0]), float(cnt[i, 1]), float(d_smooth[i])))

    # Deduplicate close peaks and keep top 5
    min_sep = max(25.0, max_r * 0.45)
    dedup = []
    for p in sorted(peaks, key=lambda x: x[3], reverse=True):
        if all(math.hypot(p[1] - q[1], p[2] - q[2]) > min_sep for q in dedup):
            dedup.append(p)
        if len(dedup) == 5:
            break

    if len(dedup) != 5:
        raise ValueError(f"Expected 5 fingertip peaks from hand tracing, found {len(dedup)}")

    # Sort fingertips left-to-right (assuming fingers point upward; wrist at bottom)
    dedup.sort(key=lambda p: p[1])

    # Identify which outer finger is the thumb (larger gap to neighbor / shorter / lower)
    left_dist = dedup[0][3]
    right_dist = dedup[4][3]
    left_y_drop = dedup[0][2] - dedup[2][2]
    right_y_drop = dedup[4][2] - dedup[2][2]
    thumb_is_left = (left_y_drop > right_y_drop) or (left_dist < right_dist)

    if thumb_is_left:
        ordered_peaks = dedup  # [thumb, index, middle, ring, pinky]
        inferred_handedness = "Right"  # Palm down, thumb on left -> Right hand
    else:
        ordered_peaks = list(reversed(dedup))  # [thumb, index, middle, ring, pinky]
        inferred_handedness = "Left"

    handedness = handedness_override or inferred_handedness
    tips = [np.array([p[1], p[2]], dtype=np.float64) for p in ordered_peaks]
    peak_indices = [p[0] for p in ordered_peaks]

    # Extract 4 inter-finger web valleys directly from the contour between adjacent fingertips
    valleys = [
        _contour_slice_min(cnt, peak_indices[i], peak_indices[i + 1], d_smooth)
        for i in range(4)
    ]

    # Wrist center: midpoint of silhouette at wrist edge (proximal to palm center)
    ys, xs = np.where(mask > 0)
    wrist_measured = True
    if wrist_side == "bottom":
        wrist_y = float(np.percentile(ys, 98.5))
        wrist_xs = xs[ys >= wrist_y - 4]
        wrist_center = np.array([float(np.mean(wrist_xs)), wrist_y], dtype=np.float64)
    elif wrist_side == "top":
        wrist_y = float(np.percentile(ys, 1.5))
        wrist_xs = xs[ys <= wrist_y + 4]
        wrist_center = np.array([float(np.mean(wrist_xs)), wrist_y], dtype=np.float64)
    else:
        wrist_center = palm_center + np.array([0.0, max_r * 1.15])
        wrist_measured = False

    # Estimate MCP knuckles proximal to the web valleys (~14 mm straight toward wrist
    # along the palm axis, NOT pulled inward along splayed finger directions!)
    web_to_mcp_px = 14.0 * scale_px_per_mm
    # Web indices: v0 = thumb-index, v1 = index-middle, v2 = middle-ring, v3 = ring-pinky
    v0, v1, v2, v3 = valleys

    palm_axis = palm_center - 0.5 * (v1 + v2)
    palm_norm = float(np.linalg.norm(palm_axis))
    palm_down = (palm_axis / palm_norm) if palm_norm > 1e-6 else np.array([0.0, 1.0])

    # Measure actual 4-finger palm silhouette edges at knuckle line to preserve true palm width
    knuckle_y = int(round(np.mean([v1[1], v2[1], v3[1]]) + web_to_mcp_px))
    knuckle_y = max(0, min(mask.shape[0] - 1, knuckle_y))
    row_xs = np.where(mask[knuckle_y, :] > 0)[0]
    if thumb_is_left:
        palm_xs = row_xs[row_xs >= v0[0]]
    else:
        palm_xs = row_xs[row_xs <= v0[0]]

    mid_base = 0.5 * (v1 + v2)
    ring_base = 0.5 * (v2 + v3)
    if len(palm_xs) > 10:
        if thumb_is_left:
            idx_x = 0.5 * (float(palm_xs.min()) + v1[0])
            pinky_x = 0.5 * (v3[0] + float(palm_xs.max()))
        else:
            idx_x = 0.5 * (v1[0] + float(palm_xs.max()))
            pinky_x = 0.5 * (float(palm_xs.min()) + v3[0])
        idx_base = np.array([idx_x, v1[1]], dtype=np.float64)
        pinky_base = np.array([pinky_x, v3[1]], dtype=np.float64)
    else:
        idx_base = v1 + (v1 - mid_base)
        pinky_base = v3 + (v3 - ring_base)

    index_mcp = idx_base + palm_down * web_to_mcp_px
    middle_mcp = mid_base + palm_down * web_to_mcp_px
    ring_mcp = ring_base + palm_down * web_to_mcp_px
    pinky_mcp = pinky_base + palm_down * web_to_mcp_px

    # Thumb joints: CMC sits ~35% from wrist toward thumb-index web; MCP near thumb-index web level
    thumb_cmc = wrist_center + 0.35 * (v0 - wrist_center) + 0.15 * (tips[0] - v0)
    thumb_axis = tips[0] - thumb_cmc
    thumb_mcp = thumb_cmc + 0.38 * thumb_axis
    thumb_ip = thumb_cmc + 0.72 * thumb_axis

    def _finger_chain(mcp, tip):
        # Standard human phalanx ratios along traced MCP->TIP axis: proximal 0.48, middle 0.30, distal 0.22
        pip = mcp + 0.48 * (tip - mcp)
        dip = mcp + 0.78 * (tip - mcp)
        return [mcp, pip, dip, tip]

    landmarks = [None] * 21
    landmarks[0] = wrist_center
    landmarks[1:5] = [thumb_cmc, thumb_mcp, thumb_ip, tips[0]]
    landmarks[5:9] = _finger_chain(index_mcp, tips[1])
    landmarks[9:13] = _finger_chain(middle_mcp, tips[2])
    landmarks[13:17] = _finger_chain(ring_mcp, tips[3])
    landmarks[17:21] = _finger_chain(pinky_mcp, tips[4])

    measured_indices = {4, 8, 12, 16, 20}  # Fingertips directly extracted from traced contour
    if wrist_measured:
        measured_indices.add(0)
    return {
        "landmarks_px": [[float(p[0]), float(p[1])] for p in landmarks],
        "measured_indices": sorted(measured_indices),
        "handedness": handedness,
        "wrist_side": wrist_side,
        "gap_close_px": used_k,
        "palm_center_mm": [round(float(palm_center[0]) / scale_px_per_mm, 2),
                           round(float(palm_center[1]) / scale_px_per_mm, 2)],
        "palm_inscribed_radius_mm": round(float(max_r) / scale_px_per_mm, 2),
        "web_valleys_mm": [[round(float(v[0]) / scale_px_per_mm, 2),
                            round(float(v[1]) / scale_px_per_mm, 2)] for v in valleys],
        "silhouette_area_mm2": round(float((mask > 0).sum()) / (scale_px_per_mm ** 2), 1),
    }


def build_profile_from_outline(
    rectified_image_path,
    calibration_json_path,
    output_profile_path,
    pose="flat_spread_tracing",
    handedness_override=None,
    mirror_other_hand=True,
    interactive=False,
    overwrite=False,
):
    output = private_output(output_profile_path)
    overlay_path = private_output(output.with_name(f"{output.stem}_landmarks.png"))
    html_path = private_output(output.with_name(f"{output.stem}_articulated.html"))
    if (output.exists() or overlay_path.exists() or html_path.exists()) and not overwrite:
        raise FileExistsError("Profile or sidecar artifact already exists; pass --overwrite")

    image = cv2.imread(str(Path(rectified_image_path).expanduser()))
    if image is None:
        raise ValueError(f"Could not load rectified image: {rectified_image_path}")
    _, scale = validate_calibration_for_image(calibration_json_path, image)

    ext = extract_outline_landmarks(image, scale, handedness_override=handedness_override)
    landmarks_px = ext["landmarks_px"]
    modified_indices = []
    if interactive:
        landmarks_px, modified_indices = correct_landmarks_interactive(image, landmarks_px)

    landmarks_mm = [[px / scale, py / scale] for px, py in landmarks_px]

    measured_set = set(ext["measured_indices"])
    modified_set = set(modified_indices)
    landmarks_records = []
    sources_list = []
    for i, (px, py) in enumerate(landmarks_px):
        if i in modified_set:
            src = "manual_corrected"
        elif i in measured_set:
            src = "outline_measured"
        else:
            src = "outline_estimated"
        sources_list.append(src)
        landmarks_records.append({
            "index": i,
            "name": LANDMARK_NAMES[i],
            "x_mm": round(px / scale, 3),
            "y_mm": round(py / scale, 3),
            "z_mm": None,
            "x_px": round(px, 2),
            "y_px": round(py, 2),
            "source": src,
        })

    metrics = compute_hand_metrics(landmarks_mm, landmark_sources=sources_list)
    overlay = draw_landmarks_overlay(image, landmarks_px, metrics)
    # Also mark the 4 web valleys as cyan diamonds on the overlay
    for vx_mm, vy_mm in ext["web_valleys_mm"]:
        vp = (round(vx_mm * scale), round(vy_mm * scale))
        cv2.drawMarker(overlay, vp, (255, 255, 0), cv2.MARKER_DIAMOND, 14, 2, cv2.LINE_AA)
    overlay_path.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(overlay_path), overlay):
        raise OSError(f"Could not save landmark overlay PNG: {overlay_path}")

    profile = {
        "schema": "hand-profile-v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "handedness": ext["handedness"],
        "mirror_symmetry_assumed": bool(mirror_other_hand),
        "pose": pose,
        "units": "mm",
        "origin": "a4_top_left_mm",
        "source": {
            "rectified_image": Path(rectified_image_path).name,
            "calibration_json": Path(calibration_json_path).name,
            "nominal_px_per_mm": scale,
            "detector": "a4_hand_outline_contour",
            "wrist_side": ext["wrist_side"],
            "gap_close_px": ext["gap_close_px"],
            "manually_corrected_indices": modified_indices,
        },
        "outline_features": {
            "palm_center_mm": ext["palm_center_mm"],
            "palm_inscribed_radius_mm": ext["palm_inscribed_radius_mm"],
            "web_valleys_mm": ext["web_valleys_mm"],
            "silhouette_area_mm2": ext["silhouette_area_mm2"],
        },
        "landmarks": landmarks_records,
        "metrics": metrics,
        "thickness_mm": None,
        "artifacts": {
            "overlay_image": overlay_path.name,
            "articulated_viewer": html_path.name,
        },
        "validation": (
            "derived from A4 hand tracing; fingertips/webs/wrist extracted from outline, "
            "internal joints estimated along traced finger axes — verify with ruler or --interactive"
        ),
    }

    generate_articulated_hand_html(profile, html_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(profile, indent=2) + "\n")
    return profile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True)
    parser.add_argument("--calibration", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--handedness", choices=["Left", "Right"], default=None)
    parser.add_argument("--interactive", action="store_true")
    parser.add_argument("--no-mirror", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    try:
        profile = build_profile_from_outline(
            rectified_image_path=args.image,
            calibration_json_path=args.calibration,
            output_profile_path=args.output,
            handedness_override=args.handedness,
            mirror_other_hand=not args.no_mirror,
            interactive=args.interactive,
            overwrite=args.overwrite,
        )
    except (ValueError, FileExistsError) as exc:
        parser.error(str(exc))
    m = profile["metrics"]
    print(
        f"Extracted hand profile from A4 tracing ({profile['handedness']}): "
        f"length={m['hand_length_mm']} mm, palm={m['palm_width_mm']}x{m['palm_length_mm']} mm"
    )


if __name__ == "__main__":
    main()
