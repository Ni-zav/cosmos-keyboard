# Local Cosmos + agent architecture

Upstream: https://github.com/rianadon/Cosmos-Keyboards
Docs: https://ryanis.cool/cosmos/docs/
Research history: https://github.com/Ni-zav/research/commit/7195b7171027b8ddc71e954013e70c40a341abcf

Use this repo as a companion, not a copy of upstream. Start with native setup on Apple Silicon.
~~~sh
mkdir -p vendor
git clone https://github.com/rianadon/Cosmos-Keyboards.git vendor/Cosmos-Keyboards
cd vendor/Cosmos-Keyboards
# Read the current README/Makefile and install the stated prerequisites.
# Upstream documented workflow: make quickstart; make dev
git rev-parse HEAD
~~~
Verify the actual local URL and scan route against that revision. Do not assume a proprietary feature is locally available. If upstream edits become necessary, create a separate compliant fork and preserve its license and notices.

## Data flow
A4 photos -> perspective calibration -> landmarks and manual review -> measured 2D profile -> multi-pose skeletal fitting -> native Cosmos adapter -> parametric key layout -> local UI previews -> physical prototype.

Keep scans, calibrated images, native hand objects and personal configs in .local/ (or outside checkout). Only generic source, docs and synthetic test fixtures belong in Git.

### Local pipeline and privacy boundary

```mermaid
flowchart TD
    subgraph PRIV["Private local workspace — ignored by Git"]
      A["A4 hand photos"] --> B["Calibration script"]
      B --> C["Rectified image and measurements"]
      C --> D["Landmark and fitting pipeline"]
      D --> E["Native Cosmos adapter"]
      E --> F["Local upstream Cosmos UI and CAD"]
      F --> G["Personal STL / 3MF and slicer"]
      G --> H["Physical fit prototype"]
      H -->|Refine| F
    end
    subgraph PUBLIC["Public Git repository"]
      P["Generic scripts and docs"] --> T["Synthetic fixtures and tests"]
    end
    P -.-> B
    T -.-> E
```

Solid arrows show data or workflow inside the private/public boundaries; dotted arrows show generic code or synthetic validation, not publication of personal data.

### Local agent interface

```mermaid
flowchart TD
    U["Local user / agent"] --> M["Local stdio MCP"]
    M --> V["Input validation and path allowlist"]
    V --> C["Typed CLI"]
    C --> A["Upstream config adapter"]
    A --> W["Native UI / geometry workers"]
    W --> O["Private preview and CAD exports"]
    V -->|Invalid input| X["Reject request"]
```

No unrestricted shell execution, no remote binding, and explicit approval before overwrites or external access.

## Implemented local tooling (V0)
- Tested upstream Cosmos revision: `21f233377fa5451fd398c2a5a473329dc6f49e08` (`vendor/Cosmos-Keyboards`, ignored by Git; AGPL-3.0 upstream). Verified locally on Apple Silicon with `npm install && make ci-setup build keycaps-simple2 parts-simple && npx vite dev` (`/beta` and `/scan2` HTTP 200).
- `scripts/calibrate_a4.py`: automatic A4 corner detection + interactive manual corner correction + perspective rectification + diagnostic corner overlay.
- `scripts/hand_landmarks.py`: local MediaPipe Hand Landmarker (`mp.tasks.vision.HandLandmarker`), guided manual 21-landmark placement (for hand tracings), interactive landmark drag correction, projected 2D metric measurements (`hand-profile-v1`), annotated PNG overlay, and offline articulated hand HTML viewer.
- `scripts/cosmos_adapter.py`: converts `hand-profile-v1` to upstream-compatible Cosmos `hands.json` (version 2, lengths in mm, Three.js column-major `V`/`Vinv` matrices, left/right mirroring, and `HandFitView` stagger calculation).
- `scripts/cosmos_cli.py`: typed, range-validated CLI for hand-profile inspection/patching, Cosmos `hands.json` export/validation, keyboard config init/get/patch, reach evaluation, and 1:1 printable SVG export (all private I/O confined to `.local/`).
- `scripts/cosmos_mcp_server.py`: local stdio JSON-RPC 2.0 MCP server exposing explicit typed actions (`get_hand_model`, `validate_profile`, `patch_hand_model`, `export_cosmos_hands`, `init_config`, `get_config`, `patch_config`, `evaluate_reach`, `render_preview`) with strict `.local/` path confinement and no arbitrary shell execution.

## Proposed next stages
1. Capture or place ruler-verified personal hand landmarks, export `.local/hand/hands.json`, and verify import in local Cosmos `/scan2` + `/beta`.
2. Add Playwright/browser bridge if direct Cosmos OpenCascade STL/STEP export automation is needed beyond config & 1:1 SVG previews.
3. Optimize key pitch, column stagger/splay, curvature, thumb clusters, tenting and pointing-device placement with constraints. Compare comfortable reach from observed poses; use physical 1:1 and 3D mockups as final checks. Record scoring assumptions and keep configurations reproducible.
4. QMK handwired firmware and electronics come after geometry and matrix/GPIO validation. Check pointing sensor, encoder/roller and split communication requirements together.

## Acceptance & current test coverage
- Checked-in Python synthetic tests (`tests/test_calibrate_a4.py`, `tests/test_hand_pipeline.py`) cover A4 calibration, auto-corner detection, sidecar symlink/overwrite confinement, outline extraction, provenance tracking, Cosmos v2 schema serialization, typed CLI/SVG bounds, and MCP stdio validation/redaction.
- Local upstream verification (not run in CI): route smoke checks (`/beta`, `/scan2` HTTP 200) and `scripts/cosmos_check.mjs` (full `setBottomZ` + `newFullGeometry` + `checkConfig` + `keycap/part/socket` intersections). End-to-end automated browser hand-import and CAD export tests remain pending.
- Personal inputs and outputs never appear in Git, CI logs or artifacts. No claims of measured ergonomics without independent ruler checks and physical trials.
