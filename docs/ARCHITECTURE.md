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
      C --> D["Proposed landmark and fitting pipeline"]
      D --> E["Proposed native Cosmos adapter"]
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

### Future agent interface (not implemented)

```mermaid
flowchart TD
    U["Local user / agent"] --> M["Proposed stdio MCP"]
    M --> V["Input validation and path allowlist"]
    V --> C["Typed CLI"]
    C --> A["Upstream config adapter"]
    A --> W["Native UI / geometry workers"]
    W --> O["Private preview and CAD exports"]
    V -->|Invalid input| X["Reject request"]
```

No unrestricted shell execution, no remote binding, and explicit approval before overwrites or external access.
## Proposed stages (not implemented yet)
1. Run existing Cosmos UI and scanner. Inspect real hand structure, configuration serialization, Expert Mode, geometry workers and export APIs; pin revision. Demonstrate one sample round trip.
2. Build intermediate measurement schema and adapter; reject incomplete measurements rather than inventing depth. Reuse the native scanner and its solver where possible.
3. Create typed CLI for config inspection/mutation, preview and supported CAD exports. Browser bridge or Playwright can exercise the real UI/worker context if necessary; avoid brittle slider clicking.
4. Wrap validated CLI operations in a local stdio MCP server: get_hand_model, validate_profile, import_hand_model, get_config, patch_config, render_preview, evaluate_reach, check_collisions, export_cad. Tools are proposed, not native Cosmos endpoints. Scope file access to private workspace, validate all input, restrict any HTTP bridge to loopback, and require explicit approval before overwrites or external network access.
5. Optimize key pitch, column stagger/splay, curvature, thumb clusters, tenting and pointing-device placement with constraints. Compare comfortable reach from observed poses; use physical 1:1 and 3D mockups as final checks. Record scoring assumptions and keep configurations reproducible.
6. QMK handwired firmware and electronics come after geometry and matrix/GPIO validation. Check pointing sensor, encoder/roller and split communication requirements together.

## Acceptance
Synthetic tests cover calibration, schema validation, known geometry, serialization and round-trip stability. Local integration tests cover upstream UI and exports. Personal inputs and outputs never appear in CI logs or artifacts. No claims of measured ergonomics without independent checks and physical trials.
