# Provisional Electrical Plan & BOM (Gate 3 Draft)

> **Status: PROVISIONAL.** Geometry, switch count, matrix wiring, and firmware are **not frozen** until Gate 1 (ruler check), Gate 2 (1:1 paper layout check), and Gate 3 (printed fit coupon + component identification) pass. Do **not** finalize the three-pin connector pinout before physically identifying the component.

## 1. Baseline Target: 56-Key Split (28 Keys per Half, `4×6 + 4` Thumb)

- **Key layout:** `4×6` main keywell (`24` keys) + `4`-key curved thumb cluster = **28 keys per half** (`56` total).
- **Matrix topology:** `5 rows × 6 columns` per half (`30` slots for `28` switches, `11 GPIO` per controller — rows `0–3` = finger rows, row `4` = thumb cluster).
- **Diode direction:** `COL2ROW` (standard QMK/VIAL handwire convention: diode cathode band toward row wire, or `ROW2COL` if preferred — verify once diodes are inspected and lock in firmware before soldering).

## 2. RP2040-Zero GPIO Budget & Wired Split Interconnect (Provisional)

The `RP2040-Zero` exposes `15` GPIOs along its two long side edges (`GP0–GP8` and `GP14–GP15, GP26–GP29`) plus `5` rear-edge pins (`GP9–GP13`). Per Cosmos's `WaveShare RP2040-Zero` holder clearance note, **avoid soldering to the rear 5-pin row (`GP9–GP13`)** — all `12` required signals fit comfortably on the two long sides:

| Function | Pins per half | Example RP2040-Zero pins (long sides only) | Notes |
|---|---:|---|---|
| Split serial data (half-duplex PIO UART) | 1 | `GP0` | Single-wire QMK `SERIAL_USART_DRIVER = vendor` |
| Matrix rows (5) | 5 | `GP1, GP2, GP3, GP4, GP5` | Rows 0–3 (fingers) + Row 4 (thumbs) |
| Matrix cols (6) | 6 | `GP6, GP7, GP8, GP14, GP15, GP26` | Columns 0–5 |
| **Total used (pure keyboard)** | **12** | — | **3 long-side GPIOs free (`GP27–GP29`); rear row `GP9–GP13` untouched** |
| *Optional Gate 6 trackball (SPI + CS)* | *4* | *`GP27–GP29` + rear pin if needed* | *Deferred until pure keyboard works* |

### Provisional host USB-C & 3-wire split topology

```mermaid
flowchart LR
    HOST["Mac / Host PC"] -- "USB-C to C data cable" --> L_USB["Left Half (Master)\nRP2040-Zero USB-C"]
    L_USB --> L_MAT["Left 5×6 Matrix\n(28 MX + 1N4148)"]
    L_USB -- "3-wire split cable (2× 3-pin JST-XH, provisional)\nPin 1: 5V (VBUS) | Pin 2: GND | Pin 3: GP0 (DATA)" --> R_MCU["Right Half (Slave)\nRP2040-Zero (NO USB plugged in!)"]
    R_MCU --> R_MAT["Right 5×6 Matrix\n(28 MX + 1N4148)"]
```

- **Host link:** Single USB-C to C data cable plugs into the **Master half** (usually Left) through the rear USB-C cutout in the Cosmos case.
- **Inter-half link:** 3-wire cable passes through the rear connector bay right next to the `RP2040-Zero` mount (`5V`, `GND`, `GP0` half-duplex serial). **Never plug a second USB cable into the Slave half while the 3-wire split cable is connected.**
- **3-pin pinout remains provisional** until pitch (`2.50 mm` JST-XH), crimping, and rear bay mounting are physically verified.

## 3. Already-Purchased Hardware — Physical Verification Checklist

Inspect these two items **before** ordering anything else or assigning a schematic pinout:

1. **Diodes (purchased — visually identified)**
   - Observed: DO-35 axial glass-body switching diodes (`1N4148`-style) on paper tape strips with a black cathode band.
   - [ ] Confirm exact part marking on the glass body (`1N4148` or equivalent) and count stock (need at least `64`, recommend `75+` with spares).
   - [ ] Verify cathode band orientation and forward drop (`~0.6–0.7 V`) with a multimeter in diode mode.
2. **Three-pin connector kit (purchased — 2× pairs confirmed, pinout still provisional)**
   - Observed: **2×** white 3-pin wire-to-board connector pairs (likely **JST-XH, 2.50 mm pitch**): 2× shrouded 3-pin headers, 2× mating 3-pin housings, and loose crimp terminals. Having 2 pairs covers both halves of a removable 3-wire split interconnect.
   - [ ] Measure pin pitch (`2.50 mm` JST-XH vs `2.54 mm` DuPont/KF2510) and confirm wire gauge (`24–28 AWG`).
   - [ ] Verify crimping method on the loose metal terminals (crimp tool or careful pliers + minimal solder on wire barrel) and check Cosmos case mounting/cutout (Cosmos defaults to TRRS/USB cutouts, so verify whether the JST-XH header mounts inside a slot or needs a small case cutout edit).
   - [ ] **Do not assign the 3-wire split pinout (`VCC`, `GND`, `DATA`) until pitch and physical mounting are confirmed.**

3. **RP2040-Zero MCU boards (purchased — 2/2 USB bootloader verified)**
   - Observed: Two matching blue `RP2040-Zero` boards (`USB-C`, `BOOT` + `RESET` buttons, `GP0–GP15` and `GP26–GP29` exposed, **unsoldered loose yellow pin headers**).
   - **Build tip:** Leave the yellow pin headers **unsoldered** and solder matrix/interconnect wires directly to the board pads/holes to keep the internal case height low.
   - [x] Verified both boards individually over direct USB-C to C: `/Volumes/RPI-RP2` mounted cleanly (`UF2 Bootloader v3.0`, `Board-ID: RPI-RP2`).
4. **MX switches (on hand — 6 MX-footprint variants visually verified; `14.00 mm` P1S coupon fit confirmed)**
   - Observed: 6 standard Cherry MX footprint (`14×14 mm`) switch variants (box/dustproof cross stems).
   - [x] Tested snap-fit in the printed P1S MX fit coupon: middle **`14.00 mm`** cutout is a clean snap fit (`14.1–14.2 mm` wobble, `13.8–13.9 mm` too tight).
   - [ ] Confirm which variant(s) have `>= 64` working switches (ideally `70+` with spares) and check underside for 3-pin vs 5-pin legs.
5. **Keycaps (on hand — reuse, pending profile & 1.5u thumb check)**
   - Observed: Existing clear-colored keycaps from Royal Kludge / Monsgeek boards.
   - [ ] Confirm profile (e.g., OEM/Cherry vs uniform XDA/DSA — sculpted keywells feel best with uniform or carefully row-matched caps).
   - [ ] Check if **4× `1.5u`** caps are available for the 2 primary vertical thumb keys per half (if only `1.25u` or `1u` caps are available, we can adjust the Cosmos thumb key size before final case export).

## 4. Provisional Shopping List (What Still Needs to Be Bought)

### Electronics & Core Parts
| Item | Provisional qty | Notes |
|---|---:|---|
| *Kailh MX hot-swap sockets (optional)* | *5–10 trial, then 64–72* | *Only if sticking with `mx-klavgen` hot-swap; Rp0 if using direct handwired (`mx-better`)* |
| *Keycaps (1.5u, optional)* | *4* | *Only needed if your existing Royal Kludge / Monsgeek set lacks 4× `1.5u` caps and you keep `1.5u` thumb keys* |

### Wires & Cables (Wired Split Build)
| Item | Provisional qty | Notes |
|---|---:|---|
| Internal matrix hookup wire (`24–28 AWG`) | ~5 m | Solid-core `24 AWG` (holds shape for handwired rows/cols) or flexible silicone stranded `26–28 AWG` for MCU jumpers |
| Split interconnect cable wire (3-conductor) | ~0.5 m | Flexible `26–28 AWG` 3-wire cable (or `3×` silicone stranded wires + braided sleeve/heat-shrink) to crimp into the two 3-pin housings |
| USB-C data cable | 1 | **Data-capable** (not charge-only) from master half to host PC |

### Case Hardware & Assembly Consumables
| Item | Provisional qty | Notes |
|---|---:|---|
| Solder wire (*timah*) + flux | 1 roll | **Not yet purchased** (soldering iron is on hand); recommend `0.6–0.8 mm` rosin-core `63/37` or `60/40` solder wire |
| M3 screws + M3 brass heat-set inserts | 20–25 each | Measured from Cosmos bottom plate STL: **8 holes per half (`16` total)**, `3.4 mm` shaft / `5.3 mm` countersink head recess (`M3 × 6 mm` or `M3 × 8 mm` + `M3 × 4–5 mm` heat-set inserts) |
| Stick-on silicone/rubber feet (bumpons) | 8–10 pcs | `6–10 mm` adhesive feet for flat bottom base plates |
| Other bench supplies (if not owned) | — | Heat-shrink tubing (for split cable strain relief), flush cutters, tweezers, brass tip cleaner, multimeter |

## 5. Electrical Safety Rules

- **Disconnect USB power** before connecting or disconnecting any unvalidated split link.
- **Never plug two USB power sources** into both halves simultaneously on a simple shared-`VCC` split link.
- **Never repurpose a USB-C connector** with a custom non-USB pinout for the split interconnect.
- Test **one half alone** (all 32 switches + QMK/VIAL keycodes) before wiring the second half and split transport.
