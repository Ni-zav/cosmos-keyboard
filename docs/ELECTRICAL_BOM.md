# Provisional Electrical Plan & BOM (Gate 3 Draft)

> **Status: PROVISIONAL.** Geometry, switch count, matrix wiring, and firmware are **not frozen** until Gate 1 (ruler check), Gate 2 (1:1 paper layout check), and Gate 3 (printed fit coupon + component identification) pass. Do **not** finalize the three-pin connector pinout before physically identifying the component.

## 1. Baseline Target: 64-Key Split (32 Keys per Half)

- **Key layout:** 4×6 main keywell + 2 inner-bottom keys + 6-key Manuform thumb cluster = **32 keys per half** (`64` total).
- **Matrix topology:** `6 rows × 6 columns` per half (`36` slots for `32` switches, `12 GPIO` per controller).
- **Diode direction:** `COL2ROW` (standard QMK/VIAL handwire convention: diode cathode band toward row wire, or `ROW2COL` if preferred — verify once diodes are inspected and lock in firmware before soldering).

## 2. RP2040-Zero GPIO Budget (Provisional)

The Waveshare RP2040-Zero exposes `20` castellation edge pins (`GP0–GP15`, `GP26–GP29`) plus `3` underside pads.

| Function | Pins per half | Example RP2040-Zero pins | Notes |
|---|---:|---|---|
| Matrix rows (6) | 6 | `GP2–GP7` | Direct to row wires |
| Matrix cols (6) | 6 | `GP8–GP13` | Direct to column wires |
| Split serial (half-duplex or full-duplex PIO UART) | 1–2 | `GP0` (or `GP0`, `GP1`) | Half-duplex needs 1 signal wire + GND + VCC (3 wires total) |
| **Total used (pure keyboard)** | **13–14** | — | **6–7 edge GPIOs free** |
| *Optional Gate 6 trackball (SPI + CS + IRQ)* | *4–5* | *`GP14–GP15`, `GP26–GP29`* | *Deferred until pure keyboard works* |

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

3. **MX switches (on hand — reuse, pending count & fit check)**
   - Observed: Existing stash of clear and brown MX-style switches.
   - [ ] Confirm count (`>= 64` working switches, ideally `70+` with spares).
   - [ ] Test snap-fit in the printed MX fit coupon (`scripts/generate_fit_coupon.py`, `13.8–14.2 mm`) and note 3-pin vs 5-pin housing.
4. **Keycaps (on hand — reuse, pending profile & 1.5u thumb check)**
   - Observed: Existing clear-colored keycaps from Royal Kludge / Monsgeek boards.
   - [ ] Confirm profile (e.g., OEM/Cherry vs uniform XDA/DSA — sculpted keywells feel best with uniform or carefully row-matched caps).
   - [ ] Check if **4× `1.5u`** caps are available for the 2 primary vertical thumb keys per half (if only `1.25u` or `1u` caps are available, we can adjust the Cosmos thumb key size before final case export).

## 4. Provisional Shopping List (What Still Needs to Be Bought)

### Electronics & Core Parts
| Item | Provisional qty | Notes |
|---|---:|---|
| RP2040-Zero MCU boards | 2 | Wired split (one per half); verify USB-C socket orientation in case design |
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
| M3 heat-set inserts / screws + rubber feet | 1 set | Confirm fastener sizes after Cosmos case export |
| Soldering & crimp supplies (if not owned) | — | Solder (`60/40` or lead-free), flux, heat-shrink tubing (for split cable strain relief), flush cutters, multimeter |

## 5. Electrical Safety Rules

- **Disconnect USB power** before connecting or disconnecting any unvalidated split link.
- **Never plug two USB power sources** into both halves simultaneously on a simple shared-`VCC` split link.
- **Never repurpose a USB-C connector** with a custom non-USB pinout for the split interconnect.
- Test **one half alone** (all 32 switches + QMK/VIAL keycodes) before wiring the second half and split transport.
