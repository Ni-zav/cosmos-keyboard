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
4. **Measured P1S fit coupon result (`0.4 mm` nozzle, `0.20 mm` layers, `0.0 mm` XY hole compensation):**
   - `14.00 mm` (middle slot, 3 pips): **best snap-in fit** across tested MX switch variants.
   - `14.10–14.20 mm` (4–5 pips): loose / wobble.
   - `13.80–13.90 mm` (1–2 pips): very tight / hard to unplug.
   - **Takeaway:** keep `XY hole compensation = 0.0 mm` for standard `14.00 mm` Cosmos MX cutouts on this P1S.
5. **DFM profile for separate Klavgen holders (`0.4 mm` nozzle on P1S, Supports OFF):**
   - Orient upright on the flat back wall (`124 mm²` bed contact vs `80 mm²` flat; cuts overhangs in half and leaves the Kailh socket pocket clean).
   - Process base: `0.16mm Optimal @BBL X1C`
   - **Wall generator:** `Arachne` (solid thin snap-clips without micro-gaps)
   - **Wall loops:** `3` (makes thin U-arms 100% solid perimeter)
   - **Elephant-foot compensation:** `0.15 mm` (keeps bottom rail/socket clearances crisp)
   - **Outer wall speed:** `100 mm/s`, **Supports:** `OFF`, **Brim:** `None` (clean textured PEI bed)
   - Observed P1S sliced batch (`28×` upright holders for one 4×6+4 half): **`2h 14m 27s`**, **`18.33 g`** (`6.15 m` PLA), `0.0 s` bridging, `return_code: 0`.
6. **Observed P1S sliced totals for a full `4×6 + 4` (`56`-key) `mx-klavgen` + `RP2040-Zero` Cosmos export** (`0.4 mm` nozzle, Generic PLA High Speed `@BBL X1C`, cases with `Tree Slim 30°` on build plate only, plates & upright holders with Supports OFF):

| Print job | Profile | Est. time | Filament (g / m) |
|---|---|---:|---:|
| Step 1 test (`casetest` + `2×` upright Klavgen + `1×` RP2040-Zero mount + `2×` Kailh dummies) | `0.16 mm` Arachne, Supports OFF | `33m 27s` | `9.75 g` (`3.27 m`) |
| One-half curved case + RP2040-Zero mount | `0.20 mm`, Tree Slim `30°` | `5h 54m 14s` | `117.01 g` (`39.23 m`) |
| One-half bottom base plate | `0.20 mm`, Supports OFF | `57m 08s` | `45.94 g` (`15.40 m`) |
| `28×` upright Klavgen holders (one half) | `0.16 mm` Arachne, Supports OFF | `2h 14m 27s` | `18.33 g` (`6.15 m`) |
| **Full split keyboard (`2×` halves + `64×` holders incl. spares + Step 1 test)** | — | **`~19h`** | **`~378 g` (`~127 m`)** |

   This fits well under **40% of a single 1 kg PLA+ spool**, leaving >600 g for prototypes or spare parts.
7. For curved Cosmos half-cases, print flat upright (bottom rim on bed) with **Tree (`auto`) → `Tree Slim`**, **`On build plate only` ON**, and **threshold angle `25°–30°`**; turn **Supports OFF** for bottom plates, the v2 plate-down fit coupon, and upright Klavgen holders.

## 5. PLA/PLA+ vs. PETG Configuration Reference (Bambu Lab P1S, `0.4 mm` nozzle)

Grounded in bundled Bambu Studio P1S/X1C profiles (`Generic PLA High Speed @BBL X1C`, `Bambu PETG Basic @BBL X1C`, `Bambu PETG HF @BBL P1S 0.4 nozzle`) and official Bambu Lab Wiki printing/support guidelines.

### Why PETG supports behave differently from PLA
- **PETG is sticky and self-welding:** Using PLA's tight `0.20 mm` support Z-gap with same-material PETG fuses supports onto the curved underside of a Cosmos shell. Same-material PETG needs a wider **`0.25–0.28 mm` Top Z distance** and wider **`0.5–1.0 mm` Top interface spacing** so supports peel off without tearing the shell.
- **Lower cooling & higher moisture sensitivity:** PETG runs at `20–40%` part fan (vs `100%` for PLA) so layers stay hotter/stickier; wet PETG strings heavily and ruins tiny Klavgen clips. **Dry PETG first** (especially in humid climates).
- **Recommended material split for the real Cosmos build:**
  - **Curved case halves + bottom plates + RP2040-Zero holders:** **PLA+** (stiffer, crispest overhangs, easiest support removal, zero stringing) *or* **PETG** (higher heat/impact resistance, requires tuned supports below).
  - **Separate Klavgen hot-swap holders (`56–64×`):** **PETG** is strongly preferred over PLA for the final build — Klavgen's own docs warn that PLA softens near a soldering iron and creeps under switch-pin stress, whereas PETG flexes without snapping and tolerates soldering heat better. *(They print upright with **Supports OFF**, so PETG support stickiness doesn't affect them!)*

### Side-by-side P1S parameter table

| Setting (Bambu Studio) | PLA / PLA+ (same-material) | PETG (same-material, no AMS) | PETG Model + PLA Interface *(AMS only — Bambu Wiki)* |
|---|---|---|---|
| **Nozzle temp** | `220 °C` | `245–255 °C` (`230–245 °C` initial) | PETG: `245–255 °C` · PLA interface: `230 °C` |
| **Textured PEI bed temp** | `55 °C` | `70 °C` | `60 °C` (compromise for PLA interface) |
| **Max volumetric speed** | `18 mm³/s` | `15 mm³/s` (Basic) / `21 mm³/s` (HF) | Match each filament |
| **Part cooling fan** | `100%` (min/max/overhang) | `20–40%` normal · `50–100%` overhang | Per-filament default |
| **P1S door & top glass** | **Door open / top lid cracked** (prevents PLA heat creep) | **Closed** (stable warmth, low draft) | **Door open / top lid off** (protects PLA interface from heat creep clogs!) |
| **Filament drying** | Helpful if brittle | **Required** (hygroscopic; prevents stringing/blobs) | Dry **both** (moisture boils at PETG temps) |
| **Support type / style** | `Tree (auto)` → `Tree Slim` | `Tree (auto)` → `Tree Slim` | `Tree (auto)` → `Tree Slim` or `Normal (Snug)` |
| **On build plate only** | `ON` | `ON` | `ON` |
| **Threshold angle** | `30°` | `25°–30°` | `30°` |
| **Top Z distance** | **`0.20 mm`** | **`0.25–0.28 mm`** *(prevents fusion!)* | **`0.0 mm`** *(PLA & PETG don't bond!)* |
| **Top interface spacing** | `0.5 mm` | **`0.5–1.0 mm`** *(never `0 mm`!)* | **`0.0 mm`** *(solid smooth release sheet)* |
| **Top interface layers** | `2` | `2` | `2–3` (enable *"Avoid interface filament for base"*) |
| **Outer wall speed (precision parts)** | `100 mm/s` | `60–80 mm/s` *(slower = cleaner clips, less stringing)* | `80–100 mm/s` |
| **Wall generator / loops** | `Arachne` · `3` walls | `Arachne` · `3` walls | `Arachne` · `3` walls |
| **Elephant-foot comp** | `0.15 mm` | `0.15–0.20 mm` | `0.15 mm` |
| **XY hole / contour comp** | `0.0 mm` (verified on P1S) | Start `0.0 mm`; if Klavgen socket pocket feels loose/tight, test `±0.05 mm` | Start `0.0 mm` |

*(If using an AMS with PLA as a support interface for a PETG case, verify calibrated flushing volumes so PLA doesn't contaminate PETG structural layers and weaken layer adhesion.)*
