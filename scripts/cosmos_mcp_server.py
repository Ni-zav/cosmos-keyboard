"""Local stdio MCP server wrapping the typed Cosmos hand-model and keyboard config CLI.

Security & privacy boundaries:
- Transport: stdio JSON-RPC 2.0 only (no network listener).
- No arbitrary shell execution; only explicit typed actions are exposed.
- All file reads and writes are strictly confined to the ignored .local/ directory.
- Overwrites require explicit boolean overwrite=true (truthy strings rejected).
- Personal measurements and derived hand dimensions are omitted from responses by
  default unless include_measurements=true is explicitly requested.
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
    "version": "0.2.0",
}
PROTOCOL_VERSION = "2024-11-05"

TOOLS = [
    {
        "name": "get_hand_model",
        "description": "Inspect a private hand-profile-v1 JSON or Cosmos hands.json inside .local/. Measurements are omitted unless include_measurements=true.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path inside .local/ to hand profile or hands.json"},
                "include_measurements": {"type": "boolean", "default": False},
            },
            "required": ["path"],
            "additionalProperties": False,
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
            "additionalProperties": False,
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
                "include_measurements": {"type": "boolean", "default": False},
            },
            "required": ["path", "patch"],
            "additionalProperties": False,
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
                "include_measurements": {"type": "boolean", "default": False},
            },
            "required": ["profile_path", "output_path"],
            "additionalProperties": False,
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
            "additionalProperties": False,
        },
    },
    {
        "name": "get_config",
        "description": "Read and validate a keyboard config JSON inside .local/.",
        "inputSchema": {
            "type": "object",
            "properties": {"config_path": {"type": "string"}},
            "required": ["config_path"],
            "additionalProperties": False,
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
            "additionalProperties": False,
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
                "include_measurements": {"type": "boolean", "default": False},
            },
            "required": ["config_path", "hands_path"],
            "additionalProperties": False,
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
            "additionalProperties": False,
        },
    },
]

TOOL_BY_NAME = {t["name"]: t for t in TOOLS}


def _validate_tool_arguments(tool_name, arguments):
    if tool_name not in TOOL_BY_NAME:
        raise ValueError(f"Unknown tool: {tool_name}")
    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be a JSON object")
    schema = TOOL_BY_NAME[tool_name]["inputSchema"]
    props = schema["properties"]
    required = schema.get("required", [])

    for req in required:
        if req not in arguments:
            raise ValueError(f"Missing required argument: {req}")

    if schema.get("additionalProperties") is False:
        unknown = set(arguments.keys()) - set(props.keys())
        if unknown:
            raise ValueError(f"Unknown argument(s): {sorted(unknown)}")

    for k, v in arguments.items():
        spec = props[k]
        t = spec["type"]
        if t == "string":
            if not isinstance(v, str) or not v.strip():
                raise ValueError(f"Argument '{k}' must be a non-empty string")
            if "enum" in spec and v not in spec["enum"]:
                raise ValueError(f"Argument '{k}' must be one of {spec['enum']}")
        elif t == "boolean":
            if not isinstance(v, bool):
                raise ValueError(f"Argument '{k}' must be a JSON boolean (true/false)")
        elif t == "object":
            if not isinstance(v, dict):
                raise ValueError(f"Argument '{k}' must be a JSON object")


def dispatch_tool(name, arguments):
    args = {} if arguments is None else arguments
    _validate_tool_arguments(name, args)

    if name == "get_hand_model":
        p = _safe_private_read(args["path"])
        data = json.loads(p.read_text())
        include = args.get("include_measurements", False)
        if data.get("schema") == "hand-profile-v1":
            out = {
                "path": str(p),
                "schema": data["schema"],
                "handedness": data.get("handedness"),
                "pose": data.get("pose"),
                "contains_estimated_joints": (data.get("metrics") or {}).get("contains_estimated_joints"),
                "validation": data.get("validation"),
            }
            if include:
                out["metrics"] = data.get("metrics")
                out["thickness_mm"] = data.get("thickness_mm")
            return out
        validate_cosmos_hands(data)
        out = {
            "path": str(p),
            "schema": f"cosmos-hands-v{data['version']}",
            "time": data["time"],
        }
        if include:
            out["right_staggers_mm"] = compute_cosmos_staggers_mm(data["right"], version=data["version"])
            out["left_staggers_mm"] = compute_cosmos_staggers_mm(data["left"], version=data["version"])
        return out

    if name == "validate_profile":
        p = _safe_private_read(args["path"])
        data = json.loads(p.read_text())
        if data.get("schema") == "hand-profile-v1":
            if len(data.get("landmarks", [])) != 21:
                raise ValueError("hand-profile-v1 must contain 21 landmarks")
            return {"valid": True, "path": str(p), "schema": "hand-profile-v1", "handedness": data.get("handedness")}
        validate_cosmos_hands(data)
        return {"valid": True, "path": str(p), "schema": f"cosmos-hands-v{data['version']}"}

    if name == "patch_hand_model":
        p = _safe_private_read(args["path"])
        data = json.loads(p.read_text())
        updated = patch_hand_profile(data, args["patch"])
        p.write_text(json.dumps(updated, indent=2) + "\n")
        out = {"status": "updated", "path": str(p)}
        if args.get("include_measurements", False):
            out["metrics"] = updated["metrics"]
        return out

    if name == "export_cosmos_hands":
        p = _safe_private_read(args["profile_path"])
        p2 = _safe_private_read(args["second_profile_path"]) if "second_profile_path" in args else None
        hands = export_cosmos_hands_file(
            p,
            args["output_path"],
            mirror_other_hand=args.get("mirror_other_hand", True),
            second_profile_path=p2,
            overwrite=args.get("overwrite", False),
        )
        out = {
            "status": "exported",
            "path": str(private_output(args["output_path"])),
            "version": hands["version"],
        }
        if args.get("include_measurements", False):
            out["right_staggers_mm"] = compute_cosmos_staggers_mm(hands["right"], version=hands["version"])
        return out

    if name == "init_config":
        out = private_output(args["output_path"])
        if out.exists() and not args.get("overwrite", False):
            raise FileExistsError("Config already exists; pass overwrite=true")
        hands = json.loads(_safe_private_read(args["hands_path"]).read_text()) if "hands_path" in args else None
        cfg = create_baseline_config(preset=args.get("preset", "4x6+4"), hands_data=hands)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(cfg, indent=2) + "\n")
        return {"status": "created", "path": str(out), "preset": cfg["preset"]}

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
        return {"status": "updated", "path": str(p)}

    if name == "evaluate_reach":
        cfg = json.loads(_safe_private_read(args["config_path"]).read_text())
        hands = json.loads(_safe_private_read(args["hands_path"]).read_text())
        rep = evaluate_reach(cfg, hands, side=args.get("side", "right"))
        if not args.get("include_measurements", False):
            return {
                "side": rep["side"],
                "layout": rep["layout"],
                "warning_count": len(rep["warnings"]),
                "all_within_heuristic": all(f["within_heuristic"] for f in rep["fingers"].values()),
                "provenance_note": rep["provenance_note"],
                "disclaimer": rep["disclaimer"],
            }
        return rep

    if name == "render_preview":
        cfg = json.loads(_safe_private_read(args["config_path"]).read_text())
        out = export_1to1_svg(cfg, args["output_svg_path"], overwrite=args.get("overwrite", False))
        return {"status": "exported", "svg": str(out)}

    raise ValueError(f"Unknown tool: {name}")


def handle_request(msg):
    """Handle one JSON-RPC 2.0 MCP message and return a response dict (or None for notifications)."""
    if not isinstance(msg, dict):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request: expected JSON object"}}

    is_notification = "id" not in msg
    req_id = msg.get("id")
    method = msg.get("method")
    if not isinstance(method, str) or not method:
        if is_notification:
            return None
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32600, "message": "Invalid Request: missing method"}}

    params = msg.get("params")
    if params is None:
        params = {}
    elif not isinstance(params, dict):
        if is_notification:
            return None
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": "Invalid params: expected object"}}

    if method.startswith("notifications/") or is_notification:
        # JSON-RPC 2.0: never reply to notifications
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
        arguments = params.get("arguments")
        if not isinstance(tool_name, str) or not tool_name:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": "Invalid params: 'name' must be a string"},
            }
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
        try:
            resp = handle_request(msg)
        except Exception as exc:
            req_id = msg.get("id") if isinstance(msg, dict) else None
            resp = {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32603, "message": str(exc)}}
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    serve_stdio()
