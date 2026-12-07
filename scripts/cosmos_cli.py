"""Typed CLI for inspecting and manipulating hand models and Cosmos keyboard configs.

All private files (hand profiles, hands.json, personalized configs, previews) are
restricted to the ignored .local/ directory.
"""
import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from cosmos_adapter import (
    UPSTREAM_COSMOS_REVISION,
    compute_cosmos_staggers_mm,
    export_cosmos_hands_file,
    private_output,
    validate_cosmos_hands,
)
from hand_landmarks import compute_hand_metrics

LAYOUT_PRESETS = {
    "3x6+3": {"rows": 3, "cols": 6, "thumb_keys": 3, "label": "Alternative A (42-key budget baseline)"},
    "4x6+4": {"rows": 4, "cols": 6, "thumb_keys": 4, "label": "Alternative B (4x6 + thumb cluster)"},
    "5x6+4": {"rows": 5, "cols": 6, "thumb_keys": 4, "label": "Alternative C (5x6 + thumb cluster)"},
}

VALID_SWITCHES = {"mx", "choc", "alps"}
VALID_KEYCAPS = {"dsa", "xda", "cherry", "oem", "mt3", "sa", "choc"}
VALID_MCUS = {"rp2040-zero", "promicro", "nice-nano", "xiao", "kb2040", "pico"}
VALID_POINTING = {"none", "trackball", "scroll_roller", "trackball_and_roller"}


def _safe_private_read(path):
    p = Path(path).expanduser().resolve()
    if not p.is_relative_to(ROOT / ".local"):
        raise ValueError("Private data paths must stay inside the ignored .local/ directory")
    if not p.exists():
        raise FileNotFoundError(f"File not found: {p}")
    return p


def _validate_keyboard_config(cfg):
    if not isinstance(cfg, dict) or cfg.get("schema") != "cosmos-kbd-config-v1":
        raise ValueError("Expected cosmos-kbd-config-v1 configuration object")
    layout = cfg.get("layout", {})
    rows = layout.get("rows")
    cols = layout.get("cols")
    thumb_keys = layout.get("thumb_keys")
    if not (isinstance(rows, int) and 2 <= rows <= 6):
        raise ValueError("layout.rows must be an integer in [2, 6]")
    if not (isinstance(cols, int) and 4 <= cols <= 8):
        raise ValueError("layout.cols must be an integer in [4, 8]")
    if not (isinstance(thumb_keys, int) and 1 <= thumb_keys <= 6):
        raise ValueError("layout.thumb_keys must be an integer in [1, 6]")

    ergo = cfg.get("ergonomics", {})
    pitch_x = ergo.get("key_pitch_x_mm")
    pitch_y = ergo.get("key_pitch_y_mm")
    if not (isinstance(pitch_x, (int, float)) and 16.0 <= pitch_x <= 22.0):
        raise ValueError("ergonomics.key_pitch_x_mm must be in [16.0, 22.0]")
    if not (isinstance(pitch_y, (int, float)) and 16.0 <= pitch_y <= 22.0):
        raise ValueError("ergonomics.key_pitch_y_mm must be in [16.0, 22.0]")

    tenting = ergo.get("tenting_deg")
    if not (isinstance(tenting, (int, float)) and 0.0 <= tenting <= 60.0):
        raise ValueError("ergonomics.tenting_deg must be in [0.0, 60.0]")

    curv_x = ergo.get("curvature_x_deg")
    curv_y = ergo.get("curvature_y_deg")
    if not (isinstance(curv_x, (int, float)) and 0.0 <= curv_x <= 25.0):
        raise ValueError("ergonomics.curvature_x_deg must be in [0.0, 25.0]")
    if not (isinstance(curv_y, (int, float)) and 0.0 <= curv_y <= 35.0):
        raise ValueError("ergonomics.curvature_y_deg must be in [0.0, 35.0]")

    staggers = ergo.get("column_stagger_mm")
    if not isinstance(staggers, list) or len(staggers) != cols:
        raise ValueError(f"ergonomics.column_stagger_mm must be a list of {cols} numbers")
    if any(not isinstance(v, (int, float)) or abs(v) > 45.0 for v in staggers):
        raise ValueError("Each column stagger must be in [-45.0, 45.0] mm")

    splay = ergo.get("column_splay_deg")
    if not isinstance(splay, list) or len(splay) != cols:
        raise ValueError(f"ergonomics.column_splay_deg must be a list of {cols} numbers")
    if any(not isinstance(v, (int, float)) or abs(v) > 20.0 for v in splay):
        raise ValueError("Each column splay must be in [-20.0, 20.0] deg")

    hw = cfg.get("hardware", {})
    if hw.get("switch_type") not in VALID_SWITCHES:
        raise ValueError(f"hardware.switch_type must be one of {sorted(VALID_SWITCHES)}")
    if hw.get("keycap_profile") not in VALID_KEYCAPS:
        raise ValueError(f"hardware.keycap_profile must be one of {sorted(VALID_KEYCAPS)}")
    if hw.get("microcontroller") not in VALID_MCUS:
        raise ValueError(f"hardware.microcontroller must be one of {sorted(VALID_MCUS)}")
    if hw.get("pointing_device") not in VALID_POINTING:
        raise ValueError(f"hardware.pointing_device must be one of {sorted(VALID_POINTING)}")
    return True


def create_baseline_config(preset="4x6+4", hands_data=None):
    if preset not in LAYOUT_PRESETS:
        raise ValueError(f"Unknown preset '{preset}'; choose from {sorted(LAYOUT_PRESETS)}")
    p = LAYOUT_PRESETS[preset]
    cols = p["cols"]

    # Default staggers (outer_pinky, pinky, ring, middle, index, inner_index)
    staggers = [-12.0, -10.0, -2.5, 0.0, -5.0, -7.0][:cols]
    stagger_source = "preset_default"

    if hands_data is not None:
        validate_cosmos_hands(hands_data)
        s = compute_cosmos_staggers_mm(hands_data["right"], version=hands_data.get("version", 2))
        # Shift so middle finger is 0.0 reference
        mid_y = s["middleFinger"]["y_mm"]
        idx_y = round(s["indexFinger"]["y_mm"] - mid_y, 2)
        ring_y = round(s["ringFinger"]["y_mm"] - mid_y, 2)
        pinky_y = round(s["pinky"]["y_mm"] - mid_y, 2)
        if cols == 6:
            staggers = [round(pinky_y - 2.0, 2), pinky_y, ring_y, 0.0, idx_y, round(idx_y - 2.0, 2)]
        else:
            staggers = [pinky_y, ring_y, 0.0, idx_y][:cols]
            while len(staggers) < cols:
                staggers.append(round(idx_y - 2.0, 2))
        stagger_source = "cosmos_hands_v2"

    cfg = {
        "schema": "cosmos-kbd-config-v1",
        "upstream_cosmos_revision": UPSTREAM_COSMOS_REVISION,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "preset": preset,
        "layout": {
            "rows": p["rows"],
            "cols": cols,
            "thumb_keys": p["thumb_keys"],
            "split": True,
        },
        "ergonomics": {
            "key_pitch_x_mm": 19.05,
            "key_pitch_y_mm": 19.05,
            "column_stagger_mm": staggers,
            "column_stagger_source": stagger_source,
            "column_splay_deg": [0.0] * cols,
            "curvature_x_deg": 5.0,
            "curvature_y_deg": 15.0,
            "tenting_deg": 15.0,
            "thumb_arc_radius_mm": 65.0,
            "thumb_offset_mm": [28.0, -48.0],
        },
        "hardware": {
            "switch_type": "mx",
            "keycap_profile": "xda",
            "microcontroller": "rp2040-zero",
            "pointing_device": "none",
            "status": "provisional; verify fit coupon and GPIO before purchasing",
        },
    }
    _validate_keyboard_config(cfg)
    return cfg


def patch_keyboard_config(cfg, patch):
    """Apply a typed patch dict (nested or dotted keys) and validate."""
    updated = json.loads(json.dumps(cfg))
    for key, value in patch.items():
        if isinstance(value, dict) and key in updated and isinstance(updated[key], dict):
            for subk, subv in value.items():
                if subk not in updated[key]:
                    raise ValueError(f"Unknown config field: {key}.{subk}")
                updated[key][subk] = subv
        elif "." in key:
            parts = key.split(".")
            cur = updated
            for part in parts[:-1]:
                if part not in cur or not isinstance(cur[part], dict):
                    raise ValueError(f"Unknown config path: {key}")
                cur = cur[part]
            if parts[-1] not in cur:
                raise ValueError(f"Unknown config field: {key}")
            cur[parts[-1]] = value
        else:
            raise ValueError(f"Unsupported top-level patch key: {key}")
    updated["updated_at"] = datetime.now(timezone.utc).isoformat()
    _validate_keyboard_config(updated)
    return updated


def patch_hand_profile(profile, patch):
    """Update validated fields on a hand-profile-v1 dict and recompute metrics."""
    updated = json.loads(json.dumps(profile))
    if "handedness" in patch:
        if patch["handedness"] not in ("Left", "Right"):
            raise ValueError("handedness must be 'Left' or 'Right'")
        updated["handedness"] = patch["handedness"]
    if "pose" in patch:
        updated["pose"] = str(patch["pose"])
    if "thickness_mm" in patch:
        val = patch["thickness_mm"]
        if val is not None and (not isinstance(val, (int, float)) or not (5.0 <= val <= 60.0)):
            raise ValueError("thickness_mm must be null or in [5.0, 60.0] mm")
        updated["thickness_mm"] = val
    if "landmarks_patch" in patch:
        for item in patch["landmarks_patch"]:
            idx = int(item["index"])
            if not (0 <= idx < 21):
                raise ValueError(f"Landmark index out of range: {idx}")
            lm = updated["landmarks"][idx]
            lm["x_mm"] = round(float(item["x_mm"]), 3)
            lm["y_mm"] = round(float(item["y_mm"]), 3)
            lm["source"] = "manual_corrected"
    pts_mm = [[lm["x_mm"], lm["y_mm"]] for lm in updated["landmarks"]]
    updated["metrics"] = compute_hand_metrics(pts_mm)
    return updated


def evaluate_reach(cfg, hands_data, side="right"):
    """Estimate geometric key-reach envelope for each finger column (not ergonomic certification)."""
    _validate_keyboard_config(cfg)
    validate_cosmos_hands(hands_data)
    joints = hands_data[side]
    scale = 1.0 if hands_data.get("version", 2) >= 2 else 1000.0

    rows = cfg["layout"]["rows"]
    cols = cfg["layout"]["cols"]
    pitch_y = cfg["ergonomics"]["key_pitch_y_mm"]
    staggers = cfg["ergonomics"]["column_stagger_mm"]
    curv_y_rad = math.radians(cfg["ergonomics"]["curvature_y_deg"])

    # Effective chord distance along curved column
    home_row = 1 if rows >= 3 else 0
    max_up_rows = rows - 1 - home_row
    max_down_rows = home_row

    # Map primary finger columns (for 6 cols: col1=pinky, col2=ring, col3=middle, col4=index)
    col_map = (
        {"pinky": 1, "ringFinger": 2, "middleFinger": 3, "indexFinger": 4}
        if cols >= 5
        else {"pinky": 0, "ringFinger": 1, "middleFinger": 2, "indexFinger": 3}
    )

    staggers_ideal = compute_cosmos_staggers_mm(joints, version=hands_data.get("version", 2))
    mid_ref = staggers_ideal["middleFinger"]["y_mm"]

    finger_reports = {}
    warnings = []
    for finger, col_idx in col_map.items():
        phalanges_mm = sum(j["length"] * scale for j in joints[finger][1:])
        ideal_stagger = round(staggers_ideal[finger]["y_mm"] - mid_ref, 2)
        actual_stagger = float(staggers[col_idx])
        stagger_diff = round(actual_stagger - ideal_stagger, 2)

        # Approximate required reach delta from home row to top/bottom row along column
        up_reach_mm = round(max_up_rows * pitch_y * math.cos(0.5 * curv_y_rad * max_up_rows), 2)
        down_reach_mm = round(max_down_rows * pitch_y * math.cos(0.5 * curv_y_rad * max_down_rows), 2)
        comfort_limit_mm = round(0.55 * phalanges_mm, 2)
        comfortable = up_reach_mm <= comfort_limit_mm and abs(stagger_diff) <= 6.0
        if not comfortable:
            warnings.append(
                f"{finger} (col {col_idx}): stagger diff={stagger_diff:+.1f} mm, "
                f"up_reach={up_reach_mm:.1f} mm vs heuristic limit {comfort_limit_mm:.1f} mm"
            )
        finger_reports[finger] = {
            "column_index": col_idx,
            "measured_phalanges_mm": round(phalanges_mm, 2),
            "ideal_stagger_mm": ideal_stagger,
            "config_stagger_mm": actual_stagger,
            "stagger_diff_mm": stagger_diff,
            "up_reach_mm": up_reach_mm,
            "down_reach_mm": down_reach_mm,
            "heuristic_comfort_limit_mm": comfort_limit_mm,
            "within_heuristic": comfortable,
        }

    return {
        "side": side,
        "layout": f"{rows}x{cols}+{cfg['layout']['thumb_keys']}",
        "fingers": finger_reports,
        "warnings": warnings,
        "disclaimer": "Geometric reach estimate only; verify with a 1:1 printed layout and 3D mockup.",
    }


def export_1to1_svg(cfg, output_svg_path, overwrite=False):
    """Export a 1:1 millimetre-scale printable SVG of one split half with a 100mm ruler bar."""
    _validate_keyboard_config(cfg)
    out = private_output(output_svg_path)
    if out.exists() and not overwrite:
        raise FileExistsError("SVG output already exists; pass --overwrite")

    rows = cfg["layout"]["rows"]
    cols = cfg["layout"]["cols"]
    thumb_n = cfg["layout"]["thumb_keys"]
    px = cfg["ergonomics"]["key_pitch_x_mm"]
    py = cfg["ergonomics"]["key_pitch_y_mm"]
    staggers = cfg["ergonomics"]["column_stagger_mm"]
    splay = cfg["ergonomics"]["column_splay_deg"]
    key_w, key_h = 18.0, 18.0

    # A4 landscape canvas in mm (297 x 210 mm)
    w_mm, h_mm = 297.0, 210.0
    ox, oy = 40.0, 120.0

    rects = []
    for c in range(cols):
        cx = ox + c * px
        stagger = staggers[c]
        angle = splay[c]
        for r in range(rows):
            cy = oy - stagger - r * py
            rects.append(
                f'<g transform="translate({cx:.2f},{cy:.2f}) rotate({angle:.2f})">'
                f'<rect x="{-key_w/2:.2f}" y="{-key_h/2:.2f}" width="{key_w:.2f}" height="{key_h:.2f}" '
                f'rx="1.5" fill="none" stroke="#111" stroke-width="0.4"/>'
                f'<circle cx="0" cy="0" r="0.8" fill="#666"/>'
                f'<text x="0" y="1.5" font-size="3.2" text-anchor="middle" fill="#444">R{r}C{c}</text>'
                f"</g>"
            )

    # Thumb cluster arc
    tx0 = ox + (cols - 2) * px + cfg["ergonomics"]["thumb_offset_mm"][0]
    ty0 = oy - cfg["ergonomics"]["thumb_offset_mm"][1]
    for t in range(thumb_n):
        ang = 12.0 * t
        tx = tx0 + t * (px * 1.05) * math.cos(math.radians(ang))
        ty = ty0 + t * (px * 1.05) * math.sin(math.radians(ang))
        rects.append(
            f'<g transform="translate({tx:.2f},{ty:.2f}) rotate({ang:.2f})">'
            f'<rect x="{-key_w/2:.2f}" y="{-key_h/2:.2f}" width="{key_w:.2f}" height="{key_h:.2f}" '
            f'rx="1.5" fill="none" stroke="#0055cc" stroke-width="0.45"/>'
            f'<text x="0" y="1.5" font-size="3.2" text-anchor="middle" fill="#0055cc">T{t}</text>'
            f"</g>"
        )

    svg = f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="{w_mm}mm" height="{h_mm}mm" viewBox="0 0 {w_mm} {h_mm}">
  <rect x="0" y="0" width="{w_mm}" height="{h_mm}" fill="#ffffff"/>
  <text x="15" y="14" font-family="sans-serif" font-size="5" fill="#111">Cosmos Split Half 1:1 Layout ({rows}x{cols}+{thumb_n}) — Print at 100% scale, no fit-to-page</text>
  <!-- 100 mm calibration bar -->
  <line x1="15" y1="22" x2="115" y2="22" stroke="#cc0000" stroke-width="0.6"/>
  <line x1="15" y1="19" x2="15" y2="25" stroke="#cc0000" stroke-width="0.6"/>
  <line x1="115" y1="19" x2="115" y2="25" stroke="#cc0000" stroke-width="0.6"/>
  <text x="65" y="28" font-family="sans-serif" font-size="3.8" text-anchor="middle" fill="#cc0000">100.0 mm reference check</text>
  {"".join(rects)}
</svg>
"""
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(svg)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_info = sub.add_parser("profile-info", help="Inspect a hand-profile-v1 JSON")
    p_info.add_argument("--profile", required=True)

    p_patch = sub.add_parser("profile-patch", help="Patch a hand-profile-v1 JSON and recompute metrics")
    p_patch.add_argument("--profile", required=True)
    p_patch.add_argument("--patch-json", required=True)

    p_exp = sub.add_parser("export-cosmos-hands", help="Convert hand-profile-v1 to Cosmos hands.json (v2)")
    p_exp.add_argument("--profile", required=True)
    p_exp.add_argument("--second-profile", default=None)
    p_exp.add_argument("--output", required=True)
    p_exp.add_argument("--no-mirror", action="store_true")
    p_exp.add_argument("--overwrite", action="store_true")

    p_val = sub.add_parser("validate-hands", help="Validate a Cosmos hands.json file")
    p_val.add_argument("--hands", required=True)

    p_cinit = sub.add_parser("config-init", help="Create a baseline keyboard config inside .local/")
    p_cinit.add_argument("--preset", choices=sorted(LAYOUT_PRESETS), default="4x6+4")
    p_cinit.add_argument("--hands", default=None, help="Optional hands.json to seed column staggers")
    p_cinit.add_argument("--output", required=True)
    p_cinit.add_argument("--overwrite", action="store_true")

    p_cget = sub.add_parser("config-get", help="Read and validate a keyboard config")
    p_cget.add_argument("--config", required=True)

    p_cpatch = sub.add_parser("config-patch", help="Patch a keyboard config with typed validation")
    p_cpatch.add_argument("--config", required=True)
    p_cpatch.add_argument("--patch-json", required=True)

    p_reach = sub.add_parser("evaluate-reach", help="Evaluate geometric reach of a config against hands.json")
    p_reach.add_argument("--config", required=True)
    p_reach.add_argument("--hands", required=True)
    p_reach.add_argument("--side", choices=["left", "right"], default="right")

    p_svg = sub.add_parser("export-preview", help="Export a 1:1 printable SVG layout inside .local/")
    p_svg.add_argument("--config", required=True)
    p_svg.add_argument("--output", required=True)
    p_svg.add_argument("--overwrite", action="store_true")

    args = parser.parse_args()
    try:
        if args.command == "profile-info":
            p = _safe_private_read(args.profile)
            data = json.loads(p.read_text())
            print(json.dumps({
                "schema": data.get("schema"),
                "handedness": data.get("handedness"),
                "pose": data.get("pose"),
                "metrics": data.get("metrics"),
                "thickness_mm": data.get("thickness_mm"),
                "validation": data.get("validation"),
            }, indent=2))

        elif args.command == "profile-patch":
            p = _safe_private_read(args.profile)
            data = json.loads(p.read_text())
            updated = patch_hand_profile(data, json.loads(args.patch_json))
            p.write_text(json.dumps(updated, indent=2) + "\n")
            print(json.dumps({"status": "updated", "metrics": updated["metrics"]}, indent=2))

        elif args.command == "export-cosmos-hands":
            p = _safe_private_read(args.profile)
            p2 = _safe_private_read(args.second_profile) if args.second_profile else None
            hands = export_cosmos_hands_file(
                p, args.output, mirror_other_hand=not args.no_mirror,
                second_profile_path=p2, overwrite=args.overwrite,
            )
            staggers = compute_cosmos_staggers_mm(hands["right"], version=hands["version"])
            print(json.dumps({"status": "exported", "version": hands["version"], "right_staggers_mm": staggers}, indent=2))

        elif args.command == "validate-hands":
            p = _safe_private_read(args.hands)
            hands = json.loads(p.read_text())
            validate_cosmos_hands(hands)
            print(json.dumps({
                "valid": True,
                "version": hands["version"],
                "right_staggers_mm": compute_cosmos_staggers_mm(hands["right"], version=hands["version"]),
            }, indent=2))

        elif args.command == "config-init":
            out = private_output(args.output)
            if out.exists() and not args.overwrite:
                raise FileExistsError("Config already exists; pass --overwrite")
            hands = json.loads(_safe_private_read(args.hands).read_text()) if args.hands else None
            cfg = create_baseline_config(preset=args.preset, hands_data=hands)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(cfg, indent=2) + "\n")
            print(json.dumps(cfg, indent=2))

        elif args.command == "config-get":
            p = _safe_private_read(args.config)
            cfg = json.loads(p.read_text())
            _validate_keyboard_config(cfg)
            print(json.dumps(cfg, indent=2))

        elif args.command == "config-patch":
            p = _safe_private_read(args.config)
            cfg = json.loads(p.read_text())
            updated = patch_keyboard_config(cfg, json.loads(args.patch_json))
            p.write_text(json.dumps(updated, indent=2) + "\n")
            print(json.dumps(updated, indent=2))

        elif args.command == "evaluate-reach":
            cfg = json.loads(_safe_private_read(args.config).read_text())
            hands = json.loads(_safe_private_read(args.hands).read_text())
            print(json.dumps(evaluate_reach(cfg, hands, side=args.side), indent=2))

        elif args.command == "export-preview":
            cfg = json.loads(_safe_private_read(args.config).read_text())
            out = export_1to1_svg(cfg, args.output, overwrite=args.overwrite)
            print(json.dumps({"status": "exported", "svg": str(out)}, indent=2))

    except (ValueError, FileNotFoundError, FileExistsError, json.JSONDecodeError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
