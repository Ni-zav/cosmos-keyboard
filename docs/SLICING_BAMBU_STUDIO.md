# Local slicing with Bambu Studio (macOS)

Verified locally on Apple Silicon with **Bambu Studio `02.09.02.65`** (`/Applications/BambuStudio.app/Contents/MacOS/BambuStudio`).

Keep all personalized STLs, `.3mf` project files, `.gcode`, and slicing logs in ignored `.local/prints/`.

## 1. Quick mesh inspection (`--info`)

Check bounding box, manifold integrity, facet count, and volume before slicing:

```sh
BAMBU="/Applications/BambuStudio.app/Contents/MacOS/BambuStudio"
"$BAMBU" --info .local/prints/mx-fit-coupon.stl
```

Example observed output on the synthetic MX switch fit coupon (`scripts/generate_fit_coupon.py`):
- Bounding box: `96.0 × 24.0 × 5.8 mm`
- Manifold: `yes` (`356` facets)
- Volume: `3630.02 mm³` (`~3.63 cm³`)

## 2. Headless CLI slicing & `.3mf` export

Bambu Studio bundles system machine, process, and filament JSON profiles under:

```text
/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/
├── machine/   # e.g. "Bambu Lab P1S 0.4 nozzle.json"
├── process/   # e.g. "0.20mm Standard @BBL X1C.json" (P1S uses @BBL X1C, not @BBL P1P)
└── filament/  # e.g. "Generic PLA High Speed @BBL X1C.json"
```

To slice or build a multi-plate `.3mf` headlessly for a **Bambu Lab P1S (`256 × 256 mm`, `0.4 mm` nozzle)** without triggering the `200×200 mm` fallback bed / out-of-bounds warning:

1. **Resolve the JSON `inherits` chain once** into `.local/prints/profiles/` (Bambu Studio's bundled profiles are delta JSONs; raw child files omit `printable_area`, `bed_exclude_area`, and `filament_density`):

```sh
.venv/bin/python - << 'EOF'
import json
from pathlib import Path

root = Path("/Applications/BambuStudio.app/Contents/Resources/profiles/BBL")
out = Path(".local/prints/profiles")
out.mkdir(parents=True, exist_ok=True)

def resolve(subdir: str, name: str) -> dict:
    d = json.loads((root / subdir / f"{name}.json").read_text())
    if d.get("inherits"):
        parent = resolve(subdir, d["inherits"])
        parent.update(d)
        d = parent
    return d

for subdir, name, dst in [
    ("machine", "Bambu Lab P1S 0.4 nozzle", "p1s-machine.json"),
    ("process", "0.20mm Standard @BBL X1C", "p1s-process.json"),
    ("filament", "Generic PLA High Speed @BBL X1C", "p1s-pla.json"),
]:
    (out / dst).write_text(json.dumps(resolve(subdir, name), indent=2))
EOF
```

2. **Run Bambu Studio CLI using the resolved profiles** (and always `cd "$OUTDIR"` with a filename-only `--export-3mf`):

```sh
BAMBU="/Applications/BambuStudio.app/Contents/MacOS/BambuStudio"
RES="$(pwd)/.local/prints/profiles"
OUTDIR="$(pwd)/.local/prints/out"
STL="$(pwd)/.local/prints/mx-fit-coupon.stl"

mkdir -p "$OUTDIR"
(cd "$OUTDIR" && "$BAMBU" \
  --load-settings "$RES/p1s-machine.json;$RES/p1s-process.json" \
  --load-filaments "$RES/p1s-pla.json" \
  --arrange 1 \
  --allow-rotations \
  --avoid-extrusion-cali-region \
  --ensure-on-bed \
  --slice 0 \
  --outputdir "$OUTDIR" \
  --export-3mf mx-fit-coupon-p1s.3mf \
  "$STL")
```

Observed smoke-test results (`mx-fit-coupon.stl`, A1 0.4 mm nozzle, 0.20 mm Standard, Generic PLA):
- Exit status: `return_code: 0` (`result.json`)
- Layers: `29` (`0.20 mm` layer height)
- Estimated print time: `32m 36s`
- Filament length: `1383.11 mm` (`~1.38 m`, `~3.33 cm³` / `~4.1 g` PLA at `1.24 g/cm³`)

## 3. CLI quirks observed in `02.09.02.65`

- **`--export-3mf` path handling**: pass a **filename only** (e.g. `part.3mf`), not a full path, and `cd` into `--outputdir` before running. Passing a full path causes Bambu Studio to concatenate `--outputdir` + path, and running outside `--outputdir` fails when opening the temporary `*.3mf.tmp` file.
- **JSON `inherits` resolution (important for bed size & filament weight)**: Bambu Studio's bundled JSON profiles are delta files that inherit `printable_area` (`256×256 mm` for P1S), `bed_exclude_area` (`18×28 mm`), and `filament_density` from parent files via `"inherits"`. Loading a raw child JSON directly in CLI mode falls back to a `200×200 mm` arrange bed (causing out-of-bounds warnings when opened on a `256×256 mm` P1S in the GUI) and reports `0.00 g` filament weight. Merge the `inherits` chain into resolved JSON files before passing them to `--load-settings` / `--load-filaments`.
- **P1S profile pairing**: `Bambu Lab P1S 0.4 nozzle.json` requires the `@BBL X1C` process and filament profiles (passing `@BBL P1P` fails with `process not compatible with printer`).
- **Printer/material matching**: tune filament temperatures/retraction for the actual PLA+ spool before printing final parts.

## 4. GUI workflow for fit coupons and half-case prototypes

1. Open `.local/prints/mx-fit-coupon.stl` (or the exported `.3mf`) in Bambu Studio.
2. Select the actual target printer, `0.4 mm` nozzle, `0.20 mm Standard` (or `0.16 mm` for tighter MX retention clips), and PLA / PLA+ filament profile.
3. Keep `XY hole compensation` at `0.0 mm` for the first fit coupon so the `13.8 / 13.9 / 14.0 / 14.1 / 14.2 mm` slots accurately reveal real printer tolerance.
4. For curved Cosmos half-cases, inspect overhangs and enable tree supports (`auto`, `on build plate only`) where needed, then record actual print time and filament grams before committing to a full pair.
