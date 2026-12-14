# Calibrated A4 hand photo workflow

An existing hand photo on A4 can seed a personalized model without new hardware. Standard A4 is 210 x 297 mm. A planar projective transform maps four paper corners to a metric rectangle; scaling an image by width alone is unreliable if it was taken at an angle.

## Measurement workflow

```mermaid
flowchart TD
    A["A4 sheet and independent ruler"] --> B["Separate overhead photos"]
    B --> C{"Four corners visible and sharp?"}
    C -->|No| B
    C -->|Yes| D["Select corners clockwise from top-left"]
    D --> E["Perspective rectify to A4 dimensions"]
    E --> F{"Independent ruler check within 2 mm?"}
    F -->|No| B
    F -->|Yes| G["Measure projected 2D distances"]
    G --> H["Repeat poses and measure thickness separately"]
    H --> I["Private profile for future Cosmos adapter"]
```

All personal inputs and outputs stay local; the workflow is not a completed hand scan.

### A4 corner order (schematic, not a scale template)

```mermaid
flowchart TB
    subgraph PAPER["A4 portrait — 210 x 297 mm"]
      direction TB
      subgraph TOP["Top edge"]
        direction LR
        TL["1 — Top left"] --- TR["2 — Top right"]
      end
      MID["Hand and ruler in frame"]
      subgraph BOT["Bottom edge"]
        direction LR
        BL["4 — Bottom left"] --- BR["3 — Bottom right"]
      end
      TOP --- MID --- BOT
    end
```

Use physical paper, not this diagram, as calibration reference.
## Capture
1. Lay the A4 sheet flat on a contrasting surface. Keep all four corners visible and the hand inside the sheet. Photograph each hand separately, relaxed and spread naturally, from directly overhead. Avoid wide-angle distortion, shadows and motion blur. Include a ruler or independent known-length reference in the paper plane.
2. Record which hand and paper orientation. A flatbed scan is acceptable only if comfortable, with no pressure and full paper dimensions preserved. Do not crop away the calibration reference.
3. Capture additional relaxed, curled and thumb-opposition poses later, and a side view or direct caliper/ruler measurements for thickness. A single top photo cannot measure finger joint depth, palm thickness or individual comfortable range of motion.
4. Keep originals outside the public repo or in ignored .local/. Never use a generative image model to fill missing anatomy or invent measurements.

## Local tooling (implemented in V0)
Install Python 3 and dependencies in an isolated environment:
~~~sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
mkdir -p .local/hand
python scripts/calibrate_a4.py --image .local/hand/hand.jpg --orientation auto --output .local/hand/hand-flat.png
~~~
- `scripts/calibrate_a4.py`: supports automatic A4 corner detection (`--auto`), interactive drag-to-adjust corner review (default), and full manual selection (`--manual`). Produces a rectified PNG, adjacent calibration JSON (`a4-calibration-v2`), and diagnostic corner overlay (`*_corners.png`), all strictly confined to `.local/`. For a cropped photo with no four corners, recapture rather than guessing.
- Optional point measurements: repeat with `--measure` and click pairs of visible points on the rectified image; distance is printed in mm and stored in private JSON. Measurements are projected 2D distances, not anatomical bone lengths. Check multiple known ruler distances after calibration. Target `<=2 mm` disagreement; repeat with another capture. A4 dimensions alone cannot validate errors caused by hand elevation, lens distortion or warped paper.
- `scripts/hand_landmarks.py`: runs local MediaPipe Hand Landmarker (`mp.tasks.vision.HandLandmarker`) on rectified overhead hand photos, or guided manual 21-point placement (`--manual`) plus interactive drag correction (`--interactive`). Stores 21 landmarks in `hand-profile-v1` with projected `x_mm`/`y_mm`, `z_mm: null`, per-landmark source provenance, annotated PNG overlay, and offline articulated HTML viewer.
- `scripts/hand_outline.py`: extracts fingertip peaks, inter-finger web valleys, wrist center, and palm silhouette width from a rectified A4 pen/pencil hand tracing, explicitly tagging fingertips/wrist as `outline_measured` and internal phalanx joints along traced axes as `outline_estimated`.
- `scripts/cosmos_adapter.py`: converts `hand-profile-v1` to upstream-compatible Cosmos `hands.json` (version 2, mm bone lengths, Three.js column-major `V`/`Vinv` matrices, left/right mirroring).

## Remaining validation
- Verify A4 scale and hand measurements against an independent physical ruler (`<=2 mm` target) and print a 1:1 flat layout check before purchasing hardware.
- Capture multi-pose / side-view thickness measurements when moving beyond single-pose 2D projections.
- Add articulated hand collision volumes only after physical fit validation. Maintain separate models for each hand when asymmetry is measured.
