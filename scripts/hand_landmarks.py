"""Local MediaPipe Hand Landmarker detection, metric measurements, interactive
landmark correction, and articulated hand visualization on rectified A4 images.
"""
import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = ROOT / ".local" / "models" / "hand_landmarker.task"

LANDMARK_NAMES = [
    "WRIST",
    "THUMB_CMC", "THUMB_MCP", "THUMB_IP", "THUMB_TIP",
    "INDEX_MCP", "INDEX_PIP", "INDEX_DIP", "INDEX_TIP",
    "MIDDLE_MCP", "MIDDLE_PIP", "MIDDLE_DIP", "MIDDLE_TIP",
    "RING_MCP", "RING_PIP", "RING_DIP", "RING_TIP",
    "PINKY_MCP", "PINKY_PIP", "PINKY_DIP", "PINKY_TIP",
]

# Exact finger chain topology matching upstream Cosmos (src/lib/hand.ts)
FINGER_CONNECTIONS = {
    "thumb": [(0, 1), (1, 2), (2, 3), (3, 4)],
    "indexFinger": [(0, 5), (5, 6), (6, 7), (7, 8)],
    "middleFinger": [(0, 9), (9, 10), (10, 11), (11, 12)],
    "ringFinger": [(0, 13), (13, 14), (14, 15), (15, 16)],
    "pinky": [(0, 17), (17, 18), (18, 19), (19, 20)],
}

FINGER_COLORS_BGR = {
    "thumb": (60, 180, 255),
    "indexFinger": (80, 220, 100),
    "middleFinger": (255, 190, 60),
    "ringFinger": (230, 110, 230),
    "pinky": (110, 110, 255),
}


def private_output(path):
    path = Path(path).expanduser().resolve()
    if not path.is_relative_to(ROOT / ".local"):
        raise ValueError("Write outputs only inside the ignored .local directory")
    return path


def validate_calibration_for_image(calibration_json_path, image):
    """Validate calibration JSON schema, positive finite scale, and rectified image shape."""
    cal = json.loads(Path(calibration_json_path).read_text())
    if not isinstance(cal, dict) or cal.get("schema") not in ("a4-calibration-v1", "a4-calibration-v2"):
        raise ValueError(f"Invalid calibration schema: {cal.get('schema') if isinstance(cal, dict) else type(cal)}")
    scale = cal.get("nominal_px_per_mm")
    if not isinstance(scale, (int, float)) or isinstance(scale, bool) or not math.isfinite(scale) or scale <= 0:
        raise ValueError("Calibration nominal_px_per_mm must be a positive finite number")
    paper = cal.get("paper_mm")
    if not isinstance(paper, list) or len(paper) != 2 or any(
        not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) or v <= 0 for v in paper
    ):
        raise ValueError("Calibration paper_mm must be [width_mm, height_mm] of positive numbers")
    exp_w = round(float(paper[0]) * float(scale)) + 1
    exp_h = round(float(paper[1]) * float(scale)) + 1
    h, w = image.shape[:2]
    if abs(w - exp_w) > 2 or abs(h - exp_h) > 2:
        raise ValueError(f"Rectified image size {w}x{h} does not match calibration {exp_w}x{exp_h}")
    return cal, float(scale)


def _dist2d(a, b):
    return float(math.hypot(b[0] - a[0], b[1] - a[1]))


def _angle_deg(v1, v2):
    n1 = float(np.linalg.norm(v1))
    n2 = float(np.linalg.norm(v2))
    if n1 < 1e-9 or n2 < 1e-9:
        return 0.0
    cos_a = float(np.clip(np.dot(v1, v2) / (n1 * n2), -1.0, 1.0))
    return float(math.degrees(math.acos(cos_a)))


def compute_hand_metrics(landmarks_mm, landmark_sources=None):
    """Compute projected 2D metric hand measurements (mm) from 21 (x_mm, y_mm) landmarks."""
    pts = np.asarray(landmarks_mm, dtype=np.float64)
    if pts.shape != (21, 2) or not np.isfinite(pts).all():
        raise ValueError("Exactly 21 finite 2D landmarks in mm required")

    segment_lengths_mm = {}
    finger_lengths_mm = {}
    wrist_to_tip_mm = {}
    for finger, edges in FINGER_CONNECTIONS.items():
        segs = [round(_dist2d(pts[a], pts[b]), 2) for a, b in edges]
        segment_lengths_mm[finger] = segs
        # Phalangeal length (MCP->TIP for fingers; CMC->TIP for thumb)
        finger_lengths_mm[finger] = round(sum(segs[1:]), 2)
        wrist_to_tip_mm[finger] = round(_dist2d(pts[0], pts[edges[-1][1]]), 2)

    palm_width_mm = round(_dist2d(pts[5], pts[17]), 2)
    palm_length_mm = round(_dist2d(pts[0], pts[9]), 2)
    hand_length_mm = round(_dist2d(pts[0], pts[12]), 2)
    thumb_span_mm = round(_dist2d(pts[4], pts[20]), 2)

    # Inter-finger splay angles using proximal phalanx vectors (MCP -> PIP)
    prox = {
        "thumb": pts[3] - pts[2],
        "indexFinger": pts[6] - pts[5],
        "middleFinger": pts[10] - pts[9],
        "ringFinger": pts[14] - pts[13],
        "pinky": pts[18] - pts[17],
    }
    splay_angles_deg = {
        "thumb_index": round(_angle_deg(prox["thumb"], prox["indexFinger"]), 2),
        "index_middle": round(_angle_deg(prox["indexFinger"], prox["middleFinger"]), 2),
        "middle_ring": round(_angle_deg(prox["middleFinger"], prox["ringFinger"]), 2),
        "ring_pinky": round(_angle_deg(prox["ringFinger"], prox["pinky"]), 2),
    }

    provenance_counts = {}
    contains_estimated = False
    if landmark_sources is not None:
        for src in landmark_sources:
            provenance_counts[src] = provenance_counts.get(src, 0) + 1
            if "estimated" in str(src):
                contains_estimated = True

    return {
        "measurement_type": "projected_2d_mm_with_estimated_joints" if contains_estimated else "projected_2d_mm",
        "contains_estimated_joints": contains_estimated,
        "landmark_source_counts": provenance_counts,
        "units": "mm",
        "palm_width_mm": palm_width_mm,
        "palm_length_mm": palm_length_mm,
        "hand_length_mm": hand_length_mm,
        "thumb_to_pinky_span_mm": thumb_span_mm,
        "segment_lengths_mm": segment_lengths_mm,
        "finger_lengths_mm": finger_lengths_mm,
        "wrist_to_tip_mm": wrist_to_tip_mm,
        "splay_angles_deg": splay_angles_deg,
    }


def _rotate_image(image, rot_k):
    if rot_k == 0:
        return image
    if rot_k == 1:
        return cv2.rotate(image, cv2.ROTATE_90_CLOCKWISE)
    if rot_k == 2:
        return cv2.rotate(image, cv2.ROTATE_180)
    return cv2.rotate(image, cv2.ROTATE_90_COUNTERCLOCKWISE)


def _unrotate_points(pts_norm, orig_w, orig_h, rot_k):
    """Map normalized (x, y) coordinates from rotated image back to original pixel coords."""
    out = []
    for nx, ny in pts_norm:
        if rot_k == 0:
            x, y = nx * orig_w, ny * orig_h
        elif rot_k == 1:  # rotated 90 CW: rot_w = orig_h, rot_h = orig_w
            x = ny * orig_w
            y = (1.0 - nx) * orig_h
        elif rot_k == 2:  # rotated 180
            x = (1.0 - nx) * orig_w
            y = (1.0 - ny) * orig_h
        else:  # rotated 90 CCW
            x = (1.0 - ny) * orig_w
            y = nx * orig_h
        out.append([float(x), float(y)])
    return out


def detect_hand_landmarks(image_bgr, model_path=DEFAULT_MODEL, min_confidence=0.3):
    """Run local MediaPipe HandLandmarker on a BGR image (trying 0/90/180/270 deg if needed)."""
    import mediapipe as mp
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision

    model_path = Path(model_path)
    if not model_path.exists():
        raise FileNotFoundError(
            f"MediaPipe model not found at {model_path}. Download hand_landmarker.task into .local/models/."
        )

    orig_h, orig_w = image_bgr.shape[:2]
    options = vision.HandLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=str(model_path)),
        num_hands=1,
        min_hand_detection_confidence=min_confidence,
        min_hand_presence_confidence=min_confidence,
        min_tracking_confidence=min_confidence,
    )

    best = None
    with vision.HandLandmarker.create_from_options(options) as detector:
        for rot_k in (0, 1, 3, 2):
            rotated = _rotate_image(image_bgr, rot_k)
            rgb = cv2.cvtColor(rotated, cv2.COLOR_BGR2RGB)
            mp_img = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            res = detector.detect(mp_img)
            if not res.hand_landmarks:
                continue
            hand_lms = res.hand_landmarks[0]
            handedness_cat = res.handedness[0][0]
            score = float(handedness_cat.score)
            if best is None or score > best["score"]:
                pts_norm = [(lm.x, lm.y) for lm in hand_lms]
                pts_px = _unrotate_points(pts_norm, orig_w, orig_h, rot_k)
                best = {
                    "landmarks_px": pts_px,
                    "handedness": str(handedness_cat.category_name),
                    "score": round(score, 4),
                    "rotation_deg": rot_k * 90,
                }
            if score >= 0.85:
                break

    if best is None:
        raise ValueError("MediaPipe did not detect a hand in the rectified image")
    return best


def place_landmarks_manual(image_bgr, title="Click 21 landmarks in order | Backspace undo, R reset, Esc cancel"):
    """Interactive OpenCV GUI to place all 21 landmarks manually (e.g. on an A4 hand tracing)."""
    ratio = min(1.0, 1250 / image_bgr.shape[1], 820 / image_bgr.shape[0])
    preview = cv2.resize(image_bgr, None, fx=ratio, fy=ratio)
    pts = []

    def mouse(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN and len(pts) < 21:
            pts.append([x / ratio, y / ratio])

    cv2.namedWindow(title, cv2.WINDOW_AUTOSIZE)
    cv2.setMouseCallback(title, mouse)
    try:
        while True:
            frame = preview.copy()
            for finger, edges in FINGER_CONNECTIONS.items():
                color = FINGER_COLORS_BGR[finger]
                for a, b in edges:
                    if a < len(pts) and b < len(pts):
                        pa = (round(pts[a][0] * ratio), round(pts[a][1] * ratio))
                        pb = (round(pts[b][0] * ratio), round(pts[b][1] * ratio))
                        cv2.line(frame, pa, pb, color, 2)
            for i, (x, y) in enumerate(pts):
                p = (round(x * ratio), round(y * ratio))
                cv2.circle(frame, p, 5, (0, 220, 255), -1)
                cv2.putText(frame, str(i), (p[0] + 6, p[1] - 4),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
            prompt = (
                f"Next [{len(pts)}/21]: {LANDMARK_NAMES[len(pts)]}"
                if len(pts) < 21
                else "All 21 placed! Press Enter to confirm (Backspace to undo)"
            )
            cv2.rectangle(frame, (10, 10), (min(frame.shape[1] - 10, 620), 42), (20, 20, 20), -1)
            cv2.putText(frame, prompt, (18, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 240, 255), 2)
            cv2.imshow(title, frame)
            key = cv2.waitKey(30) & 255
            if key == 27 or cv2.getWindowProperty(title, cv2.WND_PROP_VISIBLE) < 1:
                raise SystemExit("Cancelled")
            if key in (8, 127) and pts:
                pts.pop()
            if key in (ord("r"), ord("R")):
                pts.clear()
            if key in (10, 13) and len(pts) == 21:
                return pts
    finally:
        cv2.destroyAllWindows()


def correct_landmarks_interactive(image_bgr, landmarks_px, title="Landmarks: drag to adjust | Enter confirm, R reset, Esc cancel"):
    """Interactive OpenCV GUI for correcting the 21 hand landmarks."""
    ratio = min(1.0, 1250 / image_bgr.shape[1], 820 / image_bgr.shape[0])
    preview = cv2.resize(image_bgr, None, fx=ratio, fy=ratio)
    initial = [list(p) for p in landmarks_px]
    pts = [list(p) for p in landmarks_px]
    modified = set()
    state = {"drag_idx": None}

    def nearest_idx(x_orig, y_orig, max_dist_px=20.0):
        dists = [math.hypot((px - x_orig) * ratio, (py - y_orig) * ratio) for px, py in pts]
        idx = int(np.argmin(dists))
        return idx if dists[idx] <= max_dist_px else None

    def mouse(event, x, y, flags, param):
        x_orig, y_orig = x / ratio, y / ratio
        if event == cv2.EVENT_LBUTTONDOWN:
            idx = nearest_idx(x_orig, y_orig)
            if idx is not None:
                state["drag_idx"] = idx
                pts[idx] = [x_orig, y_orig]
                modified.add(idx)
        elif event == cv2.EVENT_MOUSEMOVE and state["drag_idx"] is not None:
            pts[state["drag_idx"]] = [x_orig, y_orig]
            modified.add(state["drag_idx"])
        elif event == cv2.EVENT_LBUTTONUP:
            state["drag_idx"] = None

    cv2.namedWindow(title, cv2.WINDOW_AUTOSIZE)
    cv2.setMouseCallback(title, mouse)
    try:
        while True:
            frame = preview.copy()
            for finger, edges in FINGER_CONNECTIONS.items():
                color = FINGER_COLORS_BGR[finger]
                for a, b in edges:
                    pa = (round(pts[a][0] * ratio), round(pts[a][1] * ratio))
                    pb = (round(pts[b][0] * ratio), round(pts[b][1] * ratio))
                    cv2.line(frame, pa, pb, color, 2)
            for i, (x, y) in enumerate(pts):
                p = (round(x * ratio), round(y * ratio))
                color = (0, 255, 255) if i in modified else (0, 140, 255)
                cv2.circle(frame, p, 5, color, -1)
                cv2.putText(frame, str(i), (p[0] + 6, p[1] - 4),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.45, (20, 20, 20), 2)
                cv2.putText(frame, str(i), (p[0] + 6, p[1] - 4),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
            cv2.imshow(title, frame)
            key = cv2.waitKey(30) & 255
            if key == 27 or cv2.getWindowProperty(title, cv2.WND_PROP_VISIBLE) < 1:
                raise SystemExit("Cancelled")
            if key in (ord("r"), ord("R")):
                pts[:] = [list(p) for p in initial]
                modified.clear()
            if key in (10, 13):
                return pts, sorted(modified)
    finally:
        cv2.destroyAllWindows()


def draw_landmarks_overlay(image_bgr, landmarks_px, metrics):
    """Draw skeleton, landmark indices, and key metric summary onto the rectified A4 image."""
    out = image_bgr.copy()
    for finger, edges in FINGER_CONNECTIONS.items():
        color = FINGER_COLORS_BGR[finger]
        for a, b in edges:
            pa = (round(landmarks_px[a][0]), round(landmarks_px[a][1]))
            pb = (round(landmarks_px[b][0]), round(landmarks_px[b][1]))
            cv2.line(out, pa, pb, color, 3, cv2.LINE_AA)
    for i, (x, y) in enumerate(landmarks_px):
        p = (round(x), round(y))
        cv2.circle(out, p, 5, (0, 0, 0), -1, cv2.LINE_AA)
        cv2.circle(out, p, 3, (0, 240, 255), -1, cv2.LINE_AA)
        cv2.putText(out, str(i), (p[0] + 6, p[1] - 4),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (20, 20, 20), 2, cv2.LINE_AA)
        cv2.putText(out, str(i), (p[0] + 6, p[1] - 4),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1, cv2.LINE_AA)

    lines = [
        f"Hand length: {metrics['hand_length_mm']:.1f} mm | Palm W x L: {metrics['palm_width_mm']:.1f} x {metrics['palm_length_mm']:.1f} mm",
        "Fingers (MCP-TIP): " + "  ".join(
            f"{k[:3]}={v:.1f}" for k, v in metrics["finger_lengths_mm"].items()
        ) + " mm",
        "Projected 2D A4 measurements (verify against physical ruler)",
    ]
    cv2.rectangle(out, (12, 12), (min(out.shape[1] - 12, 920), 102), (20, 20, 20), -1)
    for idx, text in enumerate(lines):
        cv2.putText(out, text, (24, 38 + idx * 26),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (235, 245, 255), 1, cv2.LINE_AA)
    return out


def generate_articulated_hand_html(profile, output_html_path):
    """Write a standalone offline interactive HTML articulated hand visualizer."""
    output_html_path = private_output(output_html_path)
    data_json = json.dumps({
        "handedness": profile["handedness"],
        "metrics": profile["metrics"],
        "landmarks_mm": [[lm["x_mm"], lm["y_mm"]] for lm in profile["landmarks"]],
        "connections": FINGER_CONNECTIONS,
    })
    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Articulated Hand Visualizer (Local)</title>
<style>
  body {{ margin: 0; font-family: -apple-system, BlinkMacSystemFont, sans-serif; background: #0f172a; color: #e2e8f0; display: flex; height: 100vh; }}
  #sidebar {{ width: 320px; padding: 16px; background: #1e293b; overflow-y: auto; border-right: 1px solid #334155; }}
  #main {{ flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; position: relative; }}
  canvas {{ background: #0b1120; border: 1px solid #334155; border-radius: 8px; cursor: grab; }}
  h2 {{ margin: 0 0 8px; font-size: 16px; color: #38bdf8; }}
  .ctrl {{ margin: 10px 0; }}
  label {{ display: flex; justify-content: space-between; font-size: 13px; margin-bottom: 4px; }}
  input[type=range] {{ width: 100%; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12px; margin-top: 12px; }}
  td, th {{ border-bottom: 1px solid #334155; padding: 4px; text-align: left; }}
  .note {{ font-size: 11px; color: #94a3b8; margin-top: 10px; line-height: 1.4; }}
</style>
</head>
<body>
<div id="sidebar">
  <h2>Articulated Hand Model (Local)</h2>
  <div id="summary" style="font-size:13px;color:#cbd5e1;"></div>
  <div class="ctrl"><label>Finger Curl <span id="vCurl">25°</span></label><input id="curl" type="range" min="0" max="85" value="25" /></div>
  <div class="ctrl"><label>Thumb Opposition <span id="vThumb">20°</span></label><input id="thumb" type="range" min="-20" max="75" value="20" /></div>
  <div class="ctrl"><label>View Yaw <span id="vYaw">-25°</span></label><input id="yaw" type="range" min="-180" max="180" value="-25" /></div>
  <div class="ctrl"><label>View Pitch <span id="vPitch">30°</span></label><input id="pitch" type="range" min="-85" max="85" value="30" /></div>
  <table id="metricsTbl"><thead><tr><th>Finger</th><th>Segs (mm)</th><th>Total</th></tr></thead><tbody></tbody></table>
  <p class="note">Segment lengths are projected 2D A4 measurements in mm. Joint curl angles are kinematic previews for ergonomic reach inspection, not measured 3D depth.</p>
</div>
<div id="main"><canvas id="c" width="760" height="620"></canvas></div>
<script>
const DATA = {data_json};
const canvas = document.getElementById('c');
const ctx = canvas.getContext('2d');
const colors = {{ thumb:'#38bdf8', indexFinger:'#4ade80', middleFinger:'#facc15', ringFinger:'#e879f9', pinky:'#fb7185' }};

document.getElementById('summary').textContent =
  `Hand: ${{DATA.handedness}} | Length: ${{DATA.metrics.hand_length_mm}} mm | Palm: ${{DATA.metrics.palm_width_mm}} x ${{DATA.metrics.palm_length_mm}} mm`;

const tbody = document.querySelector('#metricsTbl tbody');
for (const [f, segs] of Object.entries(DATA.metrics.segment_lengths_mm)) {{
  const tr = document.createElement('tr');
  tr.innerHTML = `<td>${{f}}</td><td>${{segs.map(s=>s.toFixed(1)).join(', ')}}</td><td>${{DATA.metrics.finger_lengths_mm[f].toFixed(1)}} mm</td>`;
  tbody.appendChild(tr);
}}

// Build local hand frame from measured 2D landmarks: wrist at origin, +Y along wrist->middle MCP
const pts = DATA.landmarks_mm;
const w0 = pts[0];
const mid = [pts[9][0] - w0[0], pts[9][1] - w0[1]];
const midLen = Math.hypot(mid[0], mid[1]) || 1;
const uy = [mid[0]/midLen, mid[1]/midLen];
const ux = [-uy[1], uy[0]];
function toLocal2D(p) {{
  const dx = p[0] - w0[0], dy = p[1] - w0[1];
  return [dx*ux[0] + dy*ux[1], dx*uy[0] + dy*uy[1]];
}}
const local2D = pts.map(toLocal2D);

function buildArticulated3D(curlDeg, thumbDeg) {{
  const curl = curlDeg * Math.PI / 180;
  const thumbOpp = thumbDeg * Math.PI / 180;
  const chains = {{}};
  for (const [finger, edges] of Object.entries(DATA.connections)) {{
    const segs = DATA.metrics.segment_lengths_mm[finger];
    const mcp2d = local2D[edges[0][1]];
    const dir2d = [local2D[edges[1][1]][0] - mcp2d[0], local2D[edges[1][1]][1] - mcp2d[1]];
    const dn = Math.hypot(dir2d[0], dir2d[1]) || 1;
    const dx = dir2d[0]/dn, dy = dir2d[1]/dn;
    const chain = [[0, 0, 0], [mcp2d[0], mcp2d[1], 0]];
    let pitchAcc = 0;
    for (let i = 1; i < 4; i++) {{
      const L = segs[i];
      if (finger === 'thumb') {{
        pitchAcc += (i === 1 ? thumbOpp * 0.6 : curl * 0.45);
      }} else {{
        pitchAcc += curl * (i === 1 ? 0.85 : i === 2 ? 1.0 : 0.65);
      }}
      const prev = chain[chain.length - 1];
      const horiz = L * Math.cos(pitchAcc);
      const dz = -L * Math.sin(pitchAcc);
      chain.push([prev[0] + dx * horiz, prev[1] + dy * horiz, prev[2] + dz]);
    }}
    chains[finger] = chain;
  }}
  return chains;
}}

function project(p, yawDeg, pitchDeg) {{
  const y = yawDeg * Math.PI / 180, x = pitchDeg * Math.PI / 180;
  const cx = p[0], cy = p[1] - 85, cz = p[2];
  const rx = cx * Math.cos(y) + cz * Math.sin(y);
  const rz1 = -cx * Math.sin(y) + cz * Math.cos(y);
  const ry = cy * Math.cos(x) - rz1 * Math.sin(x);
  const rz = cy * Math.sin(x) + rz1 * Math.cos(x);
  const scale = 2.6 * (500 / (500 - rz));
  return [canvas.width/2 + rx * scale, canvas.height/2 - ry * scale, rz];
}}

function render() {{
  const curl = +document.getElementById('curl').value;
  const thumb = +document.getElementById('thumb').value;
  const yaw = +document.getElementById('yaw').value;
  const pitch = +document.getElementById('pitch').value;
  document.getElementById('vCurl').textContent = curl + '°';
  document.getElementById('vThumb').textContent = thumb + '°';
  document.getElementById('vYaw').textContent = yaw + '°';
  document.getElementById('vPitch').textContent = pitch + '°';

  ctx.clearRect(0, 0, canvas.width, canvas.height);
  // Reference 20mm grid on z=0 plane
  ctx.strokeStyle = '#1e293b'; ctx.lineWidth = 1;
  for (let g = -120; g <= 120; g += 20) {{
    const a = project([g, -20, 0], yaw, pitch), b = project([g, 200, 0], yaw, pitch);
    ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke();
  }}
  for (let g = -20; g <= 200; g += 20) {{
    const a = project([-120, g, 0], yaw, pitch), b = project([120, g, 0], yaw, pitch);
    ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke();
  }}

  const chains = buildArticulated3D(curl, thumb);
  for (const [finger, chain] of Object.entries(chains)) {{
    const proj = chain.map(p => project(p, yaw, pitch));
    ctx.strokeStyle = colors[finger]; ctx.lineWidth = 4;
    ctx.beginPath();
    proj.forEach((p, i) => i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1]));
    ctx.stroke();
    proj.forEach((p, i) => {{
      ctx.fillStyle = i === 4 ? '#ffffff' : colors[finger];
      ctx.beginPath(); ctx.arc(p[0], p[1], i === 0 ? 6 : 4.5, 0, Math.PI * 2); ctx.fill();
    }});
  }}
}}

['curl','thumb','yaw','pitch'].forEach(id => document.getElementById(id).addEventListener('input', render));
render();
</script>
</body>
</html>
"""
    output_html_path.parent.mkdir(parents=True, exist_ok=True)
    output_html_path.write_text(html)
    return output_html_path


def build_hand_profile(
    rectified_image_path,
    calibration_json_path,
    output_profile_path,
    model_path=DEFAULT_MODEL,
    pose="flat_spread",
    handedness_override=None,
    mirror_other_hand=True,
    interactive=False,
    manual=False,
    landmarks_px_override=None,
    overwrite=False,
):
    """Run MediaPipe landmark detection (or manual placement) + metric measurements on a rectified A4 image."""
    output = private_output(output_profile_path)
    overlay_path = private_output(output.with_name(f"{output.stem}_landmarks.png"))
    html_path = private_output(output.with_name(f"{output.stem}_articulated.html"))
    if (output.exists() or overlay_path.exists() or html_path.exists()) and not overwrite:
        raise FileExistsError("Profile or sidecar artifact already exists; pass --overwrite or choose a new name")

    image = cv2.imread(str(Path(rectified_image_path).expanduser()))
    if image is None:
        raise ValueError(f"Could not load rectified image: {rectified_image_path}")
    _, scale = validate_calibration_for_image(calibration_json_path, image)

    if landmarks_px_override is not None:
        landmarks_px = [list(map(float, p)) for p in landmarks_px_override]
        det = {"handedness": handedness_override or "Right", "score": None, "rotation_deg": 0}
        detector_name = "manual_override"
        modified_indices = list(range(21))
    elif manual:
        landmarks_px = place_landmarks_manual(image)
        if interactive:
            landmarks_px, _ = correct_landmarks_interactive(image, landmarks_px)
        det = {"handedness": handedness_override or "Right", "score": None, "rotation_deg": 0}
        detector_name = "manual_click"
        modified_indices = list(range(21))
    else:
        det = detect_hand_landmarks(image, model_path=model_path)
        landmarks_px = det["landmarks_px"]
        detector_name = "mediapipe_hand_landmarker"
        modified_indices = []
        if interactive:
            landmarks_px, modified_indices = correct_landmarks_interactive(image, landmarks_px)

    landmarks_mm = [[px / scale, py / scale] for px, py in landmarks_px]
    handedness = handedness_override or det["handedness"]

    landmarks_records = []
    sources_list = []
    for i, (px, py) in enumerate(landmarks_px):
        src = "manual_corrected" if i in modified_indices else "mediapipe"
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
    overlay_path.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(overlay_path), overlay):
        raise OSError(f"Could not save landmark overlay PNG: {overlay_path}")

    profile = {
        "schema": "hand-profile-v1",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "handedness": handedness,
        "mirror_symmetry_assumed": bool(mirror_other_hand),
        "pose": pose,
        "units": "mm",
        "origin": "a4_top_left_mm",
        "source": {
            "rectified_image": Path(rectified_image_path).name,
            "calibration_json": Path(calibration_json_path).name,
            "nominal_px_per_mm": scale,
            "detector": detector_name,
            "detector_score": det["score"],
            "detector_rotation_deg": det["rotation_deg"],
            "manually_corrected_indices": modified_indices,
        },
        "landmarks": landmarks_records,
        "metrics": metrics,
        "thickness_mm": None,
        "artifacts": {
            "overlay_image": overlay_path.name,
            "articulated_viewer": html_path.name,
        },
        "validation": "unverified; compare independent ruler measurements and check landmark overlay",
    }

    generate_articulated_hand_html(profile, html_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(profile, indent=2) + "\n")
    return profile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True, help="Rectified A4 PNG inside .local/")
    parser.add_argument("--calibration", required=True, help="Calibration JSON produced by calibrate_a4.py")
    parser.add_argument("--output", required=True, help="Output hand profile JSON inside .local/")
    parser.add_argument("--model", default=str(DEFAULT_MODEL), help="Path to hand_landmarker.task")
    parser.add_argument("--pose", default="flat_spread")
    parser.add_argument("--handedness", choices=["Left", "Right"], default=None)
    parser.add_argument("--interactive", action="store_true", help="Open GUI to review/correct landmarks")
    parser.add_argument("--manual", action="store_true", help="Manually click all 21 landmarks (for hand tracings)")
    parser.add_argument("--no-mirror", action="store_true", help="Do not mark left/right symmetry assumption")
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    try:
        profile = build_hand_profile(
            rectified_image_path=args.image,
            calibration_json_path=args.calibration,
            output_profile_path=args.output,
            model_path=args.model,
            pose=args.pose,
            handedness_override=args.handedness,
            mirror_other_hand=not args.no_mirror,
            interactive=args.interactive,
            manual=args.manual,
            overwrite=args.overwrite,
        )
    except (ValueError, FileExistsError, FileNotFoundError) as exc:
        parser.error(str(exc))

    m = profile["metrics"]
    print(
        f"Saved private hand profile ({profile['handedness']}, score={profile['source']['detector_score']}): "
        f"length={m['hand_length_mm']} mm, palm={m['palm_width_mm']}x{m['palm_length_mm']} mm"
    )


if __name__ == "__main__":
    main()
