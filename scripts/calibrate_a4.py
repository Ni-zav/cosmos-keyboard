"""Local-only A4 planar calibration with manually selected corners."""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def private_output(path):
    path = Path(path).expanduser().resolve()
    if not path.is_relative_to(ROOT / ".local"):
        raise ValueError("Write outputs only inside the ignored .local directory")
    return path


def rectify(image, corners, width_mm, height_mm, scale):
    src = np.asarray(corners, dtype=np.float32)
    if src.shape != (4, 2) or not np.isfinite(src).all():
        raise ValueError("Four finite corners required")
    if not cv2.isContourConvex(src) or cv2.contourArea(src, oriented=True) <= 100:
        raise ValueError("Select distinct clockwise corners in TL, TR, BR, BL order")
    w, h = round(width_mm * scale) + 1, round(height_mm * scale) + 1
    dst = np.array([[0, 0], [w-1, 0], [w-1, h-1], [0, h-1]], np.float32)
    matrix = cv2.getPerspectiveTransform(src, dst)
    if not np.isfinite(matrix).all() or abs(np.linalg.det(matrix)) < 1e-12:
        raise ValueError("Invalid perspective transform")
    return cv2.warpPerspective(image, matrix, (w, h)), matrix


def select_points(image, title, count=None):
    ratio = min(1.0, 1250 / image.shape[1], 820 / image.shape[0])
    preview = cv2.resize(image, None, fx=ratio, fy=ratio)
    points = []

    def click(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN and (count is None or len(points) < count):
            points.append((x / ratio, y / ratio))

    cv2.namedWindow(title, cv2.WINDOW_AUTOSIZE)
    cv2.setMouseCallback(title, click)
    try:
        while True:
            frame = preview.copy()
            for i, (x, y) in enumerate(points):
                p = (round(x * ratio), round(y * ratio))
                cv2.circle(frame, p, 5, (0, 200, 255), -1)
                cv2.putText(frame, str(i + 1), (p[0]+7, p[1]+7),
                            cv2.FONT_HERSHEY_SIMPLEX, .6, (0, 200, 255), 2)
            cv2.imshow(title, frame)
            key = cv2.waitKey(30) & 255
            if key == 27 or cv2.getWindowProperty(title, cv2.WND_PROP_VISIBLE) < 1:
                raise SystemExit("Cancelled")
            if key in (ord("r"), ord("R")):
                points.clear()
            if key in (10, 13) and ((count is not None and len(points) == count)
                                    or (count is None and len(points) % 2 == 0)):
                return points
    finally:
        cv2.destroyAllWindows()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True)
    parser.add_argument("--orientation", choices=["portrait", "landscape"], default="portrait")
    parser.add_argument("--output", required=True)
    parser.add_argument("--scale", type=int, choices=range(2, 11), default=5)
    parser.add_argument("--measure", action="store_true")
    args = parser.parse_args()
    output = private_output(args.output)
    if output.suffix.lower() != ".png":
        parser.error("Output must be PNG")
    metadata = output.with_suffix(".json")
    if output.exists() or metadata.exists():
        parser.error("Output already exists; choose a new name")
    image = cv2.imread(str(Path(args.image).expanduser()))
    if image is None:
        parser.error("Could not load input image")
    width, height = (210, 297) if args.orientation == "portrait" else (297, 210)
    corners = select_points(image, "A4: TL TR BR BL | Enter confirm, R reset, Esc cancel", 4)
    flat, matrix = rectify(image, corners, width, height, args.scale)
    pairs = []
    if args.measure:
        points = select_points(flat, "Select point pairs | Enter confirm, R reset, Esc cancel")
        for a, b in zip(points[::2], points[1::2]):
            a_mm, b_mm = np.array(a) / args.scale, np.array(b) / args.scale
            distance = float(np.linalg.norm(a_mm - b_mm))
            print(f"Projected distance: {distance:.2f} mm")
            pairs.append({"a_mm": a_mm.tolist(), "b_mm": b_mm.tolist(), "distance_mm": distance})
    output.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(output), flat):
        raise OSError("Could not save rectified PNG")
    metadata.write_text(json.dumps({
        "schema": "a4-calibration-v1", "paper_mm": [width, height],
        "nominal_px_per_mm": args.scale, "corners_px": corners,
        "homography": matrix.tolist(), "projected_distances": pairs,
        "validation": "unverified; compare independent physical ruler lengths"
    }, indent=2) + "\n")
    print("Saved private calibration output; verify scale with a ruler.")


if __name__ == "__main__":
    main()
