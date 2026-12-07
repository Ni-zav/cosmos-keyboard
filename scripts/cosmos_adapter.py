"""Adapter between local hand-profile-v1 JSON and upstream Cosmos hands.json (v2).

Upstream reference:
  Repo: https://github.com/rianadon/Cosmos-Keyboards
  Pinned revision: 21f233377fa5451fd398c2a5a473329dc6f49e08
  Schema sources:
    - src/lib/hand.ts (CONNECTIONS, FINGERS, Joint, Joints, makeBasis, SolvedHand)
    - src/lib/handhelpers.ts (HandData, readHands: divides length by 1000 for version >= 2)
    - src/routes/scan2/lib/PastMeasurements.svelte (importHand / exportHand)
    - src/routes/beta/lib/dialogs/HandFitView.svelte (relativeStaggerFor)
"""
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM_COSMOS_REVISION = "21f233377fa5451fd398c2a5a473329dc6f49e08"

FINGERS = ("thumb", "indexFinger", "middleFinger", "ringFinger", "pinky")
CONNECTIONS = {
    "thumb": ((0, 1), (1, 2), (2, 3), (3, 4)),
    "indexFinger": ((0, 5), (5, 6), (6, 7), (7, 8)),
    "middleFinger": ((0, 9), (9, 10), (10, 11), (11, 12)),
    "ringFinger": ((0, 13), (13, 14), (14, 15), (15, 16)),
    "pinky": ((0, 17), (17, 18), (18, 19), (19, 20)),
}


def private_output(path):
    path = Path(path).expanduser().resolve()
    if not path.is_relative_to(ROOT / ".local"):
        raise ValueError("Write outputs only inside the ignored .local directory")
    return path


def _normalize(v):
    v = np.asarray(v, dtype=np.float64)
    n = float(np.linalg.norm(v))
    if n < 1e-12:
        raise ValueError("Zero-length vector encountered while building hand basis")
    return v / n


def _mat4_from_basis(x, y, z):
    """Build 4x4 homogeneous rotation matrix with columns (x, y, z, [0,0,0,1])."""
    m = np.eye(4, dtype=np.float64)
    m[:3, 0] = x
    m[:3, 1] = y
    m[:3, 2] = z
    return m


def _to_three_matrix4(mat4):
    """Serialize 4x4 numpy matrix into Three.js Matrix4 JSON ({elements: [...]} column-major)."""
    # Three.js Matrix4.elements is column-major (Fortran order)
    return {"elements": [round(float(v), 8) for v in mat4.T.ravel()]}


def _from_three_matrix4(obj):
    if not isinstance(obj, dict) or "elements" not in obj:
        raise ValueError("Expected Three.js Matrix4 object with 'elements'")
    elems = obj["elements"]
    if not isinstance(elems, list) or len(elems) != 16:
        raise ValueError("Matrix4 'elements' must have length 16")
    arr = np.asarray(elems, dtype=np.float64)
    if not np.isfinite(arr).all():
        raise ValueError("Matrix4 'elements' must be finite numbers")
    return arr.reshape(4, 4).T


def _make_hand_basis(vectors_3d, reverse):
    """Port of Cosmos makeBasis() + 90-deg XY swap from src/lib/hand.ts."""
    up = _normalize(vectors_3d[9] - vectors_3d[0])
    left = _normalize(vectors_3d[17] - vectors_3d[1])
    if reverse:
        left = -left
    left = _normalize(left - up * float(np.dot(up, left)))
    x = _normalize(np.cross(up, left))
    basis_raw = _mat4_from_basis(x, up, left)
    swap = _mat4_from_basis(
        np.array([0.0, -1.0, 0.0]),
        np.array([1.0, 0.0, 0.0]),
        np.array([0.0, 0.0, 1.0]),
    )
    return swap @ np.linalg.inv(basis_raw)


def _joint_frame(direction_3d, z_hint):
    """Build orthonormal (Vinv, V) joint frame with local +X along direction_3d."""
    x = _normalize(direction_3d)
    z = np.asarray(z_hint, dtype=np.float64)
    z = z - x * float(np.dot(z, x))
    if float(np.linalg.norm(z)) < 1e-6:
        fallback = np.array([0.0, 1.0, 0.0]) if abs(x[1]) < 0.9 else np.array([1.0, 0.0, 0.0])
        z = fallback - x * float(np.dot(fallback, x))
    z = _normalize(z)
    y = _normalize(np.cross(z, x))
    vinv = _mat4_from_basis(x, y, z)
    v = np.linalg.inv(vinv)
    return v, vinv


def _build_joints_for_side(landmarks_2d_mm, is_right):
    """Build Cosmos Joints dictionary for one hand from 21 projected 2D landmarks in mm."""
    pts = np.asarray(landmarks_2d_mm, dtype=np.float64)
    if pts.shape != (21, 2) or not np.isfinite(pts).all():
        raise ValueError("21 finite 2D landmarks in mm required")

    # Map image (x, y) -> right-handed 3D (x, -y, 0) matching MediaPipe/Three.js convention
    vectors = np.column_stack([pts[:, 0], -pts[:, 1], np.zeros(21, dtype=np.float64)])
    basis = _make_hand_basis(vectors, reverse=is_right)

    joints_out = {}
    for finger, edges in CONNECTIONS.items():
        limbs = []
        lengths_mm = []
        for a, b in edges:
            diff = vectors[b] - vectors[a]
            length = float(np.linalg.norm(diff))
            if length <= 0.5:
                raise ValueError(f"Degenerate bone length ({length:.3f} mm) in {finger} segment {a}->{b}")
            rotated = (basis[:3, :3] @ diff)
            limbs.append(rotated)
            lengths_mm.append(length)

        finger_joints = []
        cumulative_v = np.eye(4, dtype=np.float64)
        for idx in range(4):
            local_vec = cumulative_v[:3, :3] @ limbs[idx]
            if idx == 0:
                degree = 0
                z_hint = np.array([0.0, 0.0, -1.0])
            elif idx == 1:
                degree = 1 if finger == "thumb" else 2
                z_hint = np.array([0.0, 0.0, 1.0])
            elif idx == 2:
                degree = 2 if finger == "thumb" else 1
                z_hint = np.array([0.0, 0.0, 1.0])
            else:
                degree = 1
                z_hint = np.array([0.0, 0.0, 1.0])

            v_mat, vinv_mat = _joint_frame(local_vec, z_hint)
            joint_dict = {
                "length": round(lengths_mm[idx], 3),  # version 2 stores mm; readHands() divides by 1000
                "degree": degree,
                "V": _to_three_matrix4(v_mat),
                "Vinv": _to_three_matrix4(vinv_mat),
            }
            if idx == 0:
                pos = _normalize(local_vec)
                joint_dict["position"] = {
                    "x": round(float(pos[0]), 8),
                    "y": round(float(pos[1]), 8),
                    "z": round(float(pos[2]), 8),
                }
            finger_joints.append(joint_dict)
            cumulative_v = v_mat @ cumulative_v

        joints_out[finger] = finger_joints
    return joints_out


def profile_to_cosmos_hands(profile, mirror_other_hand=True, second_profile=None):
    """Convert a hand-profile-v1 dict (or left+right pair) to Cosmos hands.json (v2)."""
    if profile.get("schema") != "hand-profile-v1":
        raise ValueError(f"Unsupported profile schema: {profile.get('schema')}")
    landmarks = profile.get("landmarks", [])
    if len(landmarks) != 21:
        raise ValueError(f"Expected 21 landmarks, got {len(landmarks)}")

    pts = [[float(lm["x_mm"]), float(lm["y_mm"])] for lm in landmarks]
    handedness = str(profile.get("handedness", ""))
    if handedness not in ("Left", "Right"):
        raise ValueError(f"Profile handedness must be 'Left' or 'Right', got {handedness!r}")

    if second_profile is not None:
        if second_profile.get("schema") != "hand-profile-v1":
            raise ValueError(f"Unsupported second profile schema: {second_profile.get('schema')}")
        lm2 = second_profile.get("landmarks", [])
        if len(lm2) != 21:
            raise ValueError(f"Expected 21 landmarks in second profile, got {len(lm2)}")
        handedness2 = str(second_profile.get("handedness", ""))
        if handedness2 not in ("Left", "Right") or handedness2 == handedness:
            raise ValueError(
                f"Second profile must represent the opposite hand (got {handedness!r} and {handedness2!r})"
            )
        pts2 = [[float(lm["x_mm"]), float(lm["y_mm"])] for lm in lm2]
        if handedness == "Left":
            left_joints = _build_joints_for_side(pts, is_right=False)
            right_joints = _build_joints_for_side(pts2, is_right=True)
        else:
            right_joints = _build_joints_for_side(pts, is_right=True)
            left_joints = _build_joints_for_side(pts2, is_right=False)
    elif mirror_other_hand:
        # Mirror x coordinate about the wrist for the opposite hand so left/right
        # world IK targets (+X vs -X in Cosmos Viewer3D) both solve cleanly.
        wx = pts[0][0]
        mirrored_pts = [[2.0 * wx - x, y] for x, y in pts]
        if handedness == "Left":
            left_joints = _build_joints_for_side(pts, is_right=False)
            right_joints = _build_joints_for_side(mirrored_pts, is_right=True)
        else:
            right_joints = _build_joints_for_side(pts, is_right=True)
            left_joints = _build_joints_for_side(mirrored_pts, is_right=False)
    else:
        raise ValueError("Both left and right hand profiles are required unless mirror_other_hand=True")

    hands = {
        "version": 2,
        "time": datetime.now(timezone.utc).isoformat(),
        "left": left_joints,
        "right": right_joints,
    }
    validate_cosmos_hands(hands)
    return hands


def validate_cosmos_hands(data):
    """Validate that a dict matches upstream Cosmos hands.json v2 schema."""
    if not isinstance(data, dict):
        raise ValueError("hands.json root must be an object")
    version = data.get("version")
    if version not in (1, 2):
        raise ValueError(f"Unsupported Cosmos hands.json version: {version}")
    if not isinstance(data.get("time"), str) or not data["time"]:
        raise ValueError("Missing ISO timestamp 'time'")

    for side in ("left", "right"):
        joints = data.get(side)
        if not isinstance(joints, dict):
            raise ValueError(f"Missing '{side}' joints object")
        for finger in FINGERS:
            chain = joints.get(finger)
            if not isinstance(chain, list) or len(chain) != 4:
                raise ValueError(f"{side}.{finger} must have exactly 4 joints")
            for idx, j in enumerate(chain):
                length = j.get("length")
                if not isinstance(length, (int, float)) or not math.isfinite(length) or length <= 0:
                    raise ValueError(f"{side}.{finger}[{idx}].length must be a positive finite number")
                degree = j.get("degree")
                if degree not in (0, 1, 2):
                    raise ValueError(f"{side}.{finger}[{idx}].degree must be 0, 1, or 2")
                v = _from_three_matrix4(j.get("V"))
                vinv = _from_three_matrix4(j.get("Vinv"))
                prod = v @ vinv
                if not np.allclose(prod, np.eye(4), atol=1e-4):
                    raise ValueError(f"{side}.{finger}[{idx}] V and Vinv are not inverses")
                if idx == 0 and degree == 0:
                    pos = j.get("position")
                    if not isinstance(pos, dict) or not all(k in pos for k in ("x", "y", "z")):
                        raise ValueError(f"{side}.{finger}[0] missing 'position' vector")
    return True


def compute_cosmos_staggers_mm(joints, version=2):
    """Port of HandFitView.svelte relativeStaggerFor() & staggers() in mm."""
    scale = 1.0 if version >= 2 else 1000.0
    angles = (5.0, 4.0, 9.0)

    def rel(finger):
        x, y, a = 0.0, 0.0, 0.0
        for i, ang in enumerate(angles):
            a += ang
            length_mm = float(joints[finger][i + 1]["length"]) * scale
            x += length_mm * math.cos(math.radians(a))
            y -= length_mm * math.sin(math.radians(a))
        return x, y

    ix, iy = rel("indexFinger")
    out = {}
    for finger in ("indexFinger", "middleFinger", "ringFinger", "pinky"):
        fx, fy = rel(finger)
        out[finger] = {
            "x_mm": 0.0,
            "y_mm": round(fx - ix, 2),
            "z_mm": round(fy - iy, 2),
        }
    return out


def export_cosmos_hands_file(profile_path, output_path, mirror_other_hand=True, second_profile_path=None, overwrite=False):
    out = private_output(output_path)
    if out.exists() and not overwrite:
        raise FileExistsError("Output already exists; pass --overwrite")
    profile = json.loads(Path(profile_path).read_text())
    second = json.loads(Path(second_profile_path).read_text()) if second_profile_path else None
    hands = profile_to_cosmos_hands(profile, mirror_other_hand=mirror_other_hand, second_profile=second)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(hands, indent=2) + "\n")
    return hands
