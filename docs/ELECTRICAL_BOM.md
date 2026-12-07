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

1. **Diodes (purchased)**
   - [ ] Confirm exact part number (e.g., `1N4148` axial DO-35 vs `1N4148W` SOD-123 SMD).
   - [ ] Count stock: need at least `64` (recommend `75+` with spares).
   - [ ] Note cathode band marking and verify forward drop (`~0.6–0.7 V`) with a multimeter in diode mode.
2. **Unidentified 3-pin component (purchased)**
   - [ ] Identify exact component type (e.g., 3.5 mm TRS jack, JST-XH/PH 3-pin, GX12-3, or 2.54 mm header).
   - [ ] Measure pin pitch and mechanical envelope; confirm mating plug/cable is available.
   - [ ] Check whether it is suitable for a **3-wire split link** (`VCC`, `GND`, `DATA` for half-duplex UART) — **do not assign pinout until verified**.
   - [ ] Confirm safe mating behavior: **never plug/unplug a powered TRS jack** (TRS shorts pins during insertion).

## 4. Provisional Shopping List (Hold Until Gates 1–3 Pass)

| Item | Provisional qty | Notes |
|---|---:|---|
| Cherry MX-compatible switches | 70 | `64` needed + `6` spares; reuse existing switches if available |
| Keycaps (1u) | 60+ | XDA or DSA uniform profile strongly recommended for sculpted keywells |
| Keycaps (1.5u, no stabilizers needed) | 4 | **Important:** the 2 primary vertical thumb keys per half use `1.5u` caps (standard 60% kits often lack 4× `1.5u` caps — check kit contents!) |
| RP2040-Zero MCU boards | 2 | One per half; verify USB-C socket orientation in case design |
| Hookup wire (24–28 AWG) | ~5 m | Solid-core or silicone stranded for handwiring matrix |
| Split interconnect cable | 1 | Match verified connector from Section 3 |
| USB-C data cable | 1 | Data-capable (not charge-only) to connect master half to host |
| M3 heat-set inserts / screws + rubber feet | 1 set | Confirm fastener sizes after Cosmos case export |

## 5. Electrical Safety Rules

- **Disconnect USB power** before connecting or disconnecting any unvalidated split link.
- **Never plug two USB power sources** into both halves simultaneously on a simple shared-`VCC` split link.
- **Never repurpose a USB-C connector** with a custom non-USB pinout for the split interconnect.
- Test **one half alone** (all 32 switches + QMK/VIAL keycodes) before wiring the second half and split transport.
