# Calibrated A4 hand photo workflow

An existing hand photo on A4 can seed a personalized model without new hardware. Standard A4 is 210 x 297 mm. A planar projective transform maps four paper corners to a metric rectangle; scaling an image by width alone is unreliable if it was taken at an angle.

## Capture
1. Lay the A4 sheet flat on a contrasting surface. Keep all four corners visible and the hand inside the sheet. Photograph each hand separately, relaxed and spread naturally, from directly overhead. Avoid wide-angle distortion, shadows and motion blur. Include a ruler or independent known-length reference in the paper plane.
2. Record which hand and paper orientation. A flatbed scan is acceptable only if comfortable, with no pressure and full paper dimensions preserved. Do not crop away the calibration reference.
3. Capture additional relaxed, curled and thumb-opposition poses later, and a side view or direct caliper/ruler measurements for thickness. A single top photo cannot measure finger joint depth, palm thickness or individual comfortable range of motion.
4. Keep originals outside the public repo or in ignored .local/. Never use a generative image model to fill missing anatomy or invent measurements.

## Local starter
Install Python 3 and dependencies in an isolated environment:
~~~sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
mkdir -p .local/hand
python scripts/calibrate_a4.py --image .local/hand/left.jpg --orientation portrait --output .local/hand/left-flat.png
~~~
Click the physical paper corners in order: top-left, top-right, bottom-right, bottom-left of the oriented sheet. Enter confirms; R resets; Esc cancels. The script produces a rectified PNG and adjacent calibration JSON with nominal scale (default 5 px/mm). It uses manual corner selection, not ML or automatic segmentation. For a cropped photo with no four corners, recapture rather than guessing.

Optional point measurements: repeat with --measure and click pairs of visible points on the rectified image; distance is printed in mm and stored in private JSON. Measurements are projected 2D distances, not anatomical bone lengths. Check multiple known ruler distances after calibration. Target <=2 mm disagreement; repeat with another capture. A4 dimensions alone cannot validate errors caused by hand elevation, lens distortion or warped paper.

## Next implementation
- Local landmark detector (e.g. MediaPipe Hand Landmarker) on rectified images; review landmark overlay and manually correct ambiguous points.
- Store 21 landmarks in a project-owned intermediate format with units, handedness, pose, origin, source and confidence. Preserve projected x/y in mm; no fake z or guessed bone lengths labeled measured. Add palm width, wrist-to-fingertip spans, and direct thickness measurements with provenance.
- Inspect upstream Cosmos scanner schema at a pinned revision. Use its native scanner as the reference and build an explicit adapter; never assume intermediate JSON equals native hands.json. Fit constrained skeletal parameters only when sufficient observations exist. Native scanner may require its own calibration target and multiple poses.
- Add articulated hand mesh/collision volumes only after measurement validation. Use synthetic data in repository tests. Maintain separate models for each hand.
