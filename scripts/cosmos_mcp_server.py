"""Local stdio MCP server wrapping the typed Cosmos hand-model and keyboard config CLI.

Security & privacy boundaries:
- Transport: stdio JSON-RPC 2.0 only (no network listener).
- No arbitrary shell execution; only explicit typed actions are exposed.
- All file reads and writes are strictly confined to the ignored .local/ directory.
- Overwrites require explicit overwrite=true.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from cosmos_adapter import (
    compute_cosmos_staggers_mm,
    export_cosmos_hands_file,
    private_output,
    validate_cosmos_hands,
)
from cosmos_cli import (
    _safe_private_read,
    _validate_keyboard_config,
    create_baseline_config,
    evaluate_reach,
    export_1to1_svg,
    patch_hand_profile,
    patch_keyboard_config,
)

SERVER_INFO = {
    "name": "cosmos-keyboard-local",
    "version": "0.1.0",
}
PROTOCOL_VERSION = "2024-11-05"

TOOLS = [
    {
        "name": "get_hand_model",
        "description": "Inspect a private hand-profile-v1 JSON or Cosmos hands.json inside .local/.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path inside .local/ to hand profile or hands.json"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "validate_profile",
        "description": "Validate a hand-profile-v1 or Cosmos hands.json v2 file inside .local/.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path inside .local/"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "patch_hand_model",
        "description": "Apply validated updates (handedness, pose, thickness_mm, landmarks_patch) to a hand-profile-v1 inside .local/.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "patch": {"type": "object"},
            },
            "required": ["path", "patch"],
        },
    },
    {
        "name": "export_cosmos_hands",
        "description": "Convert a private hand-profile-v1 JSON into an upstream-compatible Cosmos hands.json (v2) inside .local/.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "profile_path": {"type": "string"},
                "output_path": {"type": "string"},
                "second_profile_path": {"type": "string"},
                "mirror_other_hand": {"type": "boolean", "default": True},
                "overwrite": {"type": "boolean", "default": False},
            },
            "required": ["profile_path", "output_path"],
        },
    },
    {
        "name": "init_config",
        "description": "Create a validated baseline Cosmos keyboard config inside .local/, optionally seeded from hands.json.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "output_path": {"type": "string"},
                "preset": {"type": "string", "enum": ["3x6+3", "4x6+4", "5x6+4"], "default": "4x6+4"},
                "hands_path": {"type": "string"},
                "overwrite": {"type": "boolean", "default": False},
            },
            "required": ["output_path"],
        },
    },
    {
        "name": "get_config",
        "description": "Read and validate a keyboard config JSON inside .local/.",
        "inputSchema": {
            "type": "object",
            "properties": {"config_path": {"type": "string"}},
            "required": ["config_path"],
        },
    },
    {
        "name": "patch_config",
        "description": "Apply typed, range-validated patches to a keyboard config JSON inside .local/.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "config_path": {"type": "string"},
                "patch": {"type": "object"},
            },
            "required": ["config_path", "patch"],
        },
    },
    {
        "name": "evaluate_reach",
        "description": "Evaluate geometric key reach and column staggers for a keyboard config against a Cosmos hands.json.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "config_path": {"type": "string"},
                "hands_path": {"type": "string"},
                "side": {"type": "string", "enum": ["left", "right"], "default": "right"},
            },
            "required": ["config_path", "hands_path"],
        },
    },
    {
        "name": "render_preview",
        "description": "Export a 1:1 millimetre-scale printable SVG layout with a 100mm ruler check inside .local/.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "config_path": {"type": "string"},
                "output_svg_path": {"type": "string"},
                "overwrite": {"type": "boolean", "default": False},
            },
            "required": ["config_path", "output_svg_path"],
        },
    },
]


def dispatch_tool(name, arguments):
    args = arguments or {}
    if name == "get_hand_model":
        p = _safe_private_read(args["path"])
        data = json.loads(p.read_text())
        if data.get("schema") == "hand-profile-v1":
            return {
                "schema": data["schema"],
                "handedness": data.get("handedness"),
                "pose": data.get("pose"),
                "metrics": data.get("metrics"),
                "thickness_mm": data.get("thickness_mm"),
                "validation": data.get("validation"),
            }
        validate_cosmos_hands(data)
        return {
            "schema": f"cosmos-hands-v{data['version']}",
            "time": data["time"],
            "right_staggers_mm": compute_cosmos_staggers_mm(data["right"], version=data["version"]),
            "left_staggers_mm": compute_cosmos_staggers_mm(data["left"], version=data["version"]),
        }

    if name == "validate_profile":
        p = _safe_private_read(args["path"])
        data = json.loads(p.read_text())
        if data.get("schema") == "hand-profile-v1":
            if len(data.get("landmarks", [])) != 21:
                raise ValueError("hand-profile-v1 must contain 21 landmarks")
            return {"valid": True, "schema": "hand-profile-v1", "handedness": data.get("handedness")}
        validate_cosmos_hands(data)
        return {"valid": True, "schema": f"cosmos-hands-v{data['version']}"}

    if name == "patch_hand_model":
        p = _safe_private_read(args["path"])
        data = json.loads(p.read_text())
        updated = patch_hand_profile(data, args["patch"])
        p.write_text(json.dumps(updated, indent=2) + "\n")
        return {"status": "updated", "metrics": updated["metrics"]}

    if name == "export_cosmos_hands":
        p = _safe_private_read(args["profile_path"])
        p2 = _safe_private_read(args["second_profile_path"]) if args.get("second_profile_path") else None
        hands = export_cosmos_hands_file(
            p,
            args["output_path"],
            mirror_other_hand=bool(args.get("mirror_other_hand", True)),
            second_profile_path=p2,
            overwrite=bool(args.get("overwrite", False)),
        )
        return {
            "status": "exported",
            "version": hands["version"],
            "right_staggers_mm": compute_cosmos_staggers_mm(hands["right"], version=hands["version"]),
        }

    if name == "init_config":
        out = private_output(args["output_path"])
        if out.exists() and not args.get("overwrite", False):
            raise FileExistsError("Config already exists; pass overwrite=true")
        hands = json.loads(_safe_private_read(args["hands_path"]).read_text()) if args.get("hands_path") else None
        cfg = create_baseline_config(preset=args.get("preset", "4x6+4"), hands_data=hands)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(cfg, indent=2) + "\n")
        return cfg

    if name == "get_config":
        p = _safe_private_read(args["config_path"])
        cfg = json.loads(p.read_text())
        _validate_keyboard_config(cfg)
        return cfg

    if name == "patch_config":
        p = _safe_private_read(args["config_path"])
        cfg = json.loads(p.read_text())
        updated = patch_keyboard_config(cfg, args["patch"])
        p.write_text(json.dumps(updated, indent=2) + "\n")
        return updated

    if name == "evaluate_reach":
        cfg = json.loads(_safe_private_read(args["config_path"]).read_text())
        hands = json.loads(_safe_private_read(args["hands_path"]).read_text())
        return evaluate_reach(cfg, hands, side=args.get("side", "right"))

    if name == "render_preview":
        cfg = json.loads(_safe_private_read(args["config_path"]).read_text())
        out = export_1to1_svg(cfg, args["output_svg_path"], overwrite=bool(args.get("overwrite", False)))
        return {"status": "exported", "svg": str(out)}

    raise ValueError(f"Unknown tool: {name}")


def handle_request(msg):
    """Handle one JSON-RPC 2.0 MCP message and return a response dict (or None for notifications)."""
    method = msg.get("method")
    req_id = msg.get("id")
    params = msg.get("params") or {}

    if method == "notifications/initialized":
        return None
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        tool_name = params.get("name")
        arguments = params.get("arguments") or {}
        try:
            result = dispatch_tool(tool_name, arguments)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(result, indent=2)}],
                    "isError": False,
                },
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps({"error": str(exc)})}],
                    "isError": True,
                },
            }
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def serve_stdio():
    """Run newline-delimited JSON-RPC 2.0 MCP server on stdin/stdout."""
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as exc:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
            continue
        resp = handle_request(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    serve_stdio()
