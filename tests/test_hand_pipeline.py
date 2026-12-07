import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from cosmos_adapter import (
    compute_cosmos_staggers_mm,
    profile_to_cosmos_hands,
    validate_cosmos_hands,
)
from cosmos_cli import (
    create_baseline_config,
    evaluate_reach,
    export_1to1_svg,
    patch_hand_profile,
    patch_keyboard_config,
)
from cosmos_mcp_server import handle_request
from hand_landmarks import LANDMARK_NAMES, compute_hand_metrics, validate_calibration_for_image
from hand_outline import extract_outline_landmarks


def make_synthetic_landmarks_mm():
    """Purely synthetic 21-landmark hand in mm (not a real person's measurements)."""
    return [
        [100.0, 180.0],  # 0 WRIST
        [75.0, 160.0], [58.0, 138.0], [46.0, 118.0], [36.0, 100.0],       # 1-4 THUMB
        [78.0, 105.0], [74.0, 72.0], [72.0, 48.0], [71.0, 28.0],          # 5-8 INDEX
        [98.0, 98.0], [98.0, 62.0], [98.0, 36.0], [98.0, 14.0],           # 9-12 MIDDLE
        [118.0, 103.0], [120.0, 70.0], [121.0, 46.0], [122.0, 26.0],      # 13-16 RING
        [136.0, 114.0], [140.0, 88.0], [143.0, 68.0], [145.0, 50.0],      # 17-20 PINKY
    ]


def make_synthetic_profile():
    pts = make_synthetic_landmarks_mm()
    return {
        "schema": "hand-profile-v1",
        "handedness": "Right",
        "mirror_symmetry_assumed": True,
        "pose": "flat_spread",
        "units": "mm",
        "origin": "a4_top_left_mm",
        "landmarks": [
            {"index": i, "name": LANDMARK_NAMES[i], "x_mm": p[0], "y_mm": p[1], "z_mm": None, "source": "synthetic"}
            for i, p in enumerate(pts)
        ],
        "metrics": compute_hand_metrics(pts),
        "thickness_mm": None,
        "validation": "synthetic test fixture",
    }


class HandPipelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = ROOT / ".local" / "_test_synthetic"
        if self.tmp_dir.exists():
            shutil.rmtree(self.tmp_dir)
        self.tmp_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        if self.tmp_dir.exists():
            shutil.rmtree(self.tmp_dir)

    def test_metrics_exact_lengths(self):
        pts = make_synthetic_landmarks_mm()
        m = compute_hand_metrics(pts)
        self.assertAlmostEqual(m["hand_length_mm"], 166.01, places=1)
        self.assertAlmostEqual(m["palm_length_mm"], 82.02, places=1)
        self.assertGreater(m["palm_width_mm"], 50.0)
        self.assertEqual(len(m["segment_lengths_mm"]["middleFinger"]), 4)
        self.assertAlmostEqual(m["segment_lengths_mm"]["middleFinger"][1], 36.0, places=2)

    def test_cosmos_adapter_round_trip(self):
        profile = make_synthetic_profile()
        hands = profile_to_cosmos_hands(profile, mirror_other_hand=True)
        self.assertTrue(validate_cosmos_hands(hands))
        self.assertEqual(hands["version"], 2)
        # Middle finger phalanges should match synthetic lengths (36, 26, 22 mm)
        mid = hands["right"]["middleFinger"]
        np.testing.assert_allclose([j["length"] for j in mid[1:]], [36.0, 26.0, 22.0], atol=0.1)
        staggers = compute_cosmos_staggers_mm(hands["right"], version=2)
        self.assertGreater(staggers["middleFinger"]["y_mm"], staggers["pinky"]["y_mm"])

    def test_cli_config_patch_and_reach(self):
        profile = make_synthetic_profile()
        hands = profile_to_cosmos_hands(profile, mirror_other_hand=True)
        cfg = create_baseline_config(preset="4x6+4", hands_data=hands)
        self.assertEqual(cfg["ergonomics"]["column_stagger_source"], "cosmos_hands_v2")
        patched = patch_keyboard_config(cfg, {"ergonomics.tenting_deg": 22.5, "hardware.pointing_device": "trackball"})
        self.assertEqual(patched["ergonomics"]["tenting_deg"], 22.5)
        self.assertEqual(patched["hardware"]["pointing_device"], "trackball")

        # Out-of-range value rejected
        with self.assertRaises(ValueError):
            patch_keyboard_config(cfg, {"ergonomics.tenting_deg": 90.0})

        reach = evaluate_reach(patched, hands, side="right")
        self.assertIn("middleFinger", reach["fingers"])

        svg_path = export_1to1_svg(patched, self.tmp_dir / "layout.svg", overwrite=True)
        self.assertTrue(svg_path.exists())
        self.assertIn("100.0 mm reference check", svg_path.read_text())

    def test_profile_patch_recomputes_metrics(self):
        profile = make_synthetic_profile()
        old_len = profile["metrics"]["hand_length_mm"]
        updated = patch_hand_profile(profile, {"thickness_mm": 24.0, "landmarks_patch": [{"index": 12, "x_mm": 98.0, "y_mm": 4.0}]})
        self.assertEqual(updated["thickness_mm"], 24.0)
        self.assertAlmostEqual(updated["metrics"]["hand_length_mm"] - old_len, 10.0, places=1)

    def test_mcp_server_end_to_end_and_path_confinement(self):
        init_resp = handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(init_resp["result"]["serverInfo"]["name"], "cosmos-keyboard-local")

        list_resp = handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        tool_names = {t["name"] for t in list_resp["result"]["tools"]}
        self.assertIn("export_cosmos_hands", tool_names)
        self.assertIn("patch_config", tool_names)

        # Write synthetic profile inside .local/_test_synthetic
        prof_path = self.tmp_dir / "profile.json"
        hands_path = self.tmp_dir / "hands.json"
        cfg_path = self.tmp_dir / "config.json"
        prof_path.write_text(json.dumps(make_synthetic_profile()))

        r1 = handle_request({
            "jsonrpc": "2.0", "id": 3, "method": "tools/call",
            "params": {"name": "export_cosmos_hands", "arguments": {
                "profile_path": str(prof_path), "output_path": str(hands_path), "overwrite": True,
            }},
        })
        self.assertFalse(r1["result"]["isError"])
        self.assertTrue(hands_path.exists())

        r2 = handle_request({
            "jsonrpc": "2.0", "id": 4, "method": "tools/call",
            "params": {"name": "init_config", "arguments": {
                "output_path": str(cfg_path), "preset": "4x6+4", "hands_path": str(hands_path), "overwrite": True,
            }},
        })
        self.assertFalse(r2["result"]["isError"])

        # Path traversal outside .local/ must fail
        r_bad = handle_request({
            "jsonrpc": "2.0", "id": 5, "method": "tools/call",
            "params": {"name": "get_config", "arguments": {"config_path": str(ROOT / "README.md")}},
        })
        self.assertTrue(r_bad["result"]["isError"])

    def test_hand_outline_extractor_synthetic(self):
        import cv2
        # Create a purely synthetic white A4 canvas (5 px/mm -> 1486x1051) with a black hand outline
        canvas = np.full((1051, 1486, 3), 245, dtype=np.uint8)
        sil = np.zeros((1051, 1486), dtype=np.uint8)
        # Palm ellipse + wrist rectangle touching bottom
        cv2.ellipse(sil, (740, 780), (190, 210), 0, 0, 360, 255, -1)
        cv2.rectangle(sil, (600, 820), (880, 1051), 255, -1)
        # Five synthetic fingers (thumb on left -> Right hand)
        fingers = [
            ((570, 740), (360, 520), 42),   # thumb
            ((600, 620), (540, 200), 34),   # index
            ((710, 590), (720, 130), 35),   # middle
            ((815, 610), (885, 195), 33),   # ring
            ((905, 660), (1035, 340), 28),  # pinky
        ]
        for a, b, rad in fingers:
            cv2.line(sil, a, b, 255, thickness=rad * 2)
            cv2.circle(sil, b, rad, 255, -1)
        # Convert filled synthetic silhouette into a thin drawn outline
        edges = cv2.Canny(sil, 50, 150)
        edges = cv2.dilate(edges, np.ones((5, 5), np.uint8))
        canvas[edges > 0] = (30, 30, 30)

        ext = extract_outline_landmarks(canvas, scale_px_per_mm=5.0)
        self.assertEqual(ext["handedness"], "Right")
        self.assertEqual(len(ext["landmarks_px"]), 21)
        # Check middle fingertip peak is close to (720, 130 - 35) = (720, 95)
        mid_tip = ext["landmarks_px"][12]
        self.assertAlmostEqual(mid_tip[0], 720.0, delta=25.0)
        self.assertAlmostEqual(mid_tip[1], 95.0, delta=25.0)

    def test_adapter_rejects_same_handedness_pair(self):
        p1 = make_synthetic_profile()
        p2 = make_synthetic_profile()
        with self.assertRaises(ValueError):
            profile_to_cosmos_hands(p1, mirror_other_hand=False, second_profile=p2)

    def test_provenance_and_reach_labels(self):
        pts = make_synthetic_landmarks_mm()
        sources = ["outline_measured"] * 6 + ["outline_estimated"] * 15
        m = compute_hand_metrics(pts, landmark_sources=sources)
        self.assertTrue(m["contains_estimated_joints"])
        self.assertEqual(m["measurement_type"], "projected_2d_mm_with_estimated_joints")
        profile = make_synthetic_profile()
        hands = profile_to_cosmos_hands(profile, mirror_other_hand=True)
        cfg = create_baseline_config(preset="4x6+4", hands_data=hands)
        reach = evaluate_reach(cfg, hands, side="right")
        self.assertIn("model_phalanges_mm", reach["fingers"]["middleFinger"])
        self.assertNotIn("measured_phalanges_mm", reach["fingers"]["middleFinger"])

    def test_calibration_validation_rejects_mismatch(self):
        cal_path = self.tmp_dir / "bad_cal.json"
        cal_path.write_text(json.dumps({"schema": "a4-calibration-v2", "nominal_px_per_mm": 5, "paper_mm": [297, 210]}))
        wrong_img = np.zeros((100, 100, 3), dtype=np.uint8)
        with self.assertRaises(ValueError):
            validate_calibration_for_image(cal_path, wrong_img)

    def test_svg_centers_positive_staggers_without_clipping(self):
        cfg = create_baseline_config(preset="4x6+4")
        cfg = patch_keyboard_config(cfg, {"ergonomics.column_stagger_mm": [30.0, 25.0, 20.0, 15.0, 10.0, 5.0]})
        svg_path = export_1to1_svg(cfg, self.tmp_dir / "pos_stagger.svg", overwrite=True)
        text = svg_path.read_text()
        self.assertIn("translate(", text)
        # Ensure no negative y translate coordinates appear
        self.assertNotIn("translate(-", text)
        self.assertNotIn(",-", text.split("100.0 mm reference check")[1])

    def test_mcp_strict_validation_redaction_and_stdio_resilience(self):
        prof_path = self.tmp_dir / "profile.json"
        hands_path = self.tmp_dir / "hands.json"
        prof_path.write_text(json.dumps(make_synthetic_profile()))

        # String "false" for boolean overwrite must be rejected!
        r_bad_bool = handle_request({
            "jsonrpc": "2.0", "id": 10, "method": "tools/call",
            "params": {"name": "export_cosmos_hands", "arguments": {
                "profile_path": str(prof_path), "output_path": str(hands_path), "overwrite": "false",
            }},
        })
        self.assertTrue(r_bad_bool["result"]["isError"])

        # Default get_hand_model omits personal metrics; include_measurements=True returns them
        r_redacted = handle_request({
            "jsonrpc": "2.0", "id": 11, "method": "tools/call",
            "params": {"name": "get_hand_model", "arguments": {"path": str(prof_path)}},
        })
        body_redacted = json.loads(r_redacted["result"]["content"][0]["text"])
        self.assertNotIn("metrics", body_redacted)

        r_full = handle_request({
            "jsonrpc": "2.0", "id": 12, "method": "tools/call",
            "params": {"name": "get_hand_model", "arguments": {"path": str(prof_path), "include_measurements": True}},
        })
        body_full = json.loads(r_full["result"]["content"][0]["text"])
        self.assertIn("metrics", body_full)

        # Real stdio subprocess: survives malformed JSON & non-object JSON, stays silent on notifications
        stdin_payload = "\n".join([
            "{not valid json",
            "[1, 2, 3]",
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            json.dumps({"jsonrpc": "2.0", "method": "ping"}),
            json.dumps({"jsonrpc": "2.0", "id": 99, "method": "ping"}),
        ]) + "\n"
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "cosmos_mcp_server.py")],
            input=stdin_payload, text=True, capture_output=True, check=True, timeout=10,
        )
        lines = [json.loads(line) for line in proc.stdout.strip().splitlines() if line.strip()]
        # Expect 3 responses: parse error (-32700), invalid request (-32600), and ping id=99 (0 replies for the 2 notifications)
        self.assertEqual(len(lines), 3)
        self.assertEqual(lines[0]["error"]["code"], -32700)
        self.assertEqual(lines[1]["error"]["code"], -32600)
        self.assertEqual(lines[2]["id"], 99)


if __name__ == "__main__":
    unittest.main()
