# Visual fabrication and bench guide

[Back to README](../README.md) · [Prices and inventory](ROADMAP.md) · [Hand calibration](HAND_SCAN.md) · [Software architecture](ARCHITECTURE.md)

> **V0 / planning only.** No physical prototype, validated GPIO map, sliced print job, or final geometry yet. All drawings here are conceptual and not dimensioned manufacturing drawings. The 64-key target is provisional.

## 1. Parts map


```mermaid
flowchart TD
    A["64-key split target"] --> B["Buy domestically"]
    A --> C["Reuse if compatible"]
    A --> D["Fabricate locally"]
    B --> B1["2 RP2040-Zero"]
    B --> B2["72 Kailh MX sockets if hot-swap"]
    B --> B3["Wire, cable, fasteners, filament"]
    C --> C1["64 axial 1N4148 diodes"]
    C --> C2["64 MX switches and keycaps"]
    C --> C3["Reported JST-XH pairs: verify"]
    D --> D1["Left and right shell"]
    D --> D2["Bottom covers and mounts"]
    D --> D3["72 Klavgen holders if hot-swap"]
    D --> D4["Fit and tolerance coupons"]
```

| Option | What replaces switch PCB traces? | What holds socket? |
|---|---|---|
| Direct handwired | Insulated matrix wires | No socket |
| Klavgen | Insulated matrix wires | Separate printed holder |
| Integrated hot-swap | Insulated matrix wires | Integrated printed geometry |
| Local modular PCB fallback | Copper traces plus wires between modules | FR4 and solder pads |

No overseas orders or imported specialist PCB kits in the current plan. Domestic stock does not prove domestic manufacture of electronic parts.

## 2. Mechanical stack-up


```mermaid
flowchart TD
    subgraph A["Direct solder"]
        A1["Keycap"] --- A2["MX switch"]
        A2 --- A3["Printed plate or shell"]
        A2 --- A4["Switch pins"]
        A4 --- A5["Soldered wire and diode"]
    end
    subgraph B["Klavgen hot-swap"]
        B1["Keycap"] --- B2["Removable MX switch"]
        B2 --- B3["Printed shell / plate"]
        B2 --- B4["Kailh MX socket contacts"]
        B4 --- B5["Printed Klavgen support"]
        B4 --- B6["Soldered wire and diode"]
    end
```

The same compatible Kailh socket is normally soldered to a PCB in commercial designs. Klavgen supplies mechanical retention without that PCB. The diode does not require a socket. Test exact switch/socket dimensions; never assume a fit based on brand alone.

## 3. Print manifest

| Printable | Target quantity | Material candidate | Readiness |
|---|---:|---|---|
| Switch fit / socket coupon | 2–4 | PLA+ | Generate and slice |
| Separate holders | 5–10 trial; 72 total if hot-swap | PLA+, PETG fallback | Validate fit |
| Curved cluster / one-half mockup | As needed | PLA+ | Geometry pending |
| Left / right shell | 1 each | PLA+ | After mockup |
| Bottom covers | 2 | PLA+ | After shell fit |
| Controller mounts | 2 | PLA+ | Verify board dimensions |
| Split connector mounts | 2 if separate | PLA+ | Identify connector first |
| Tenting and pointing housing | Optional | Material TBD | Future |

These are intended print parts, not an inventory of existing CAD files. No STLs or personalized geometry have been generated in this documentation change. Keep personal exports out of public Git.


```mermaid
flowchart TD
    A["Confirm printer and filament"] --> B["Generate small fit coupon"]
    B --> C["Slice locally and print"]
    C --> D{"Switch and socket fit?"}
    D -->|No| E["Adjust tolerance or material"]
    E --> B
    D -->|Yes| F["Print small curved cluster"]
    F --> G{"Clearance and retention pass?"}
    G -->|No| E
    G -->|Yes| H["One-half mockup"]
    H --> I{"Reach and mechanical fit pass?"}
    I -->|No| J["Revise layout"]
    J --> H
    I -->|Yes| K["Slice final shells, covers, mounts and holders"]
    K --> L["Check grams, time, supports and bed fit"]
    L --> M["Print final parts"]
```

### Printer and cost reference

| Item | Working assumption |
|---|---|
| Printer | Friend's enclosed Bambu Lab, possibly P1S; access/model unconfirmed |
| P1S build volume if confirmed | 256 × 256 × 256 mm |
| Filament | Kingroon PLA+ 1.75 mm, Rp200k / 1 kg, not purchased |
| Trial slicer setup | Compatible printer profile, 0.4 mm nozzle, ~0.20 mm layer height; untested |
| Material budget | 150 m estimated ≈433 g; with 20% allowance ≈520 g |
| Material value with allowance | ~Rp104k; upfront whole spool Rp200k |

Use Bambu Studio or OrcaSlicer. Check supports, orientation, layer adhesion, screw boss strength, nozzle profile and ventilation; PETG is a candidate if PLA+ holders fail. The 150 m estimate must be replaced by actual sliced totals. Never double-count outsourced holder printing and material from the same spool.

### Print job log (copy locally)

| Part/revision | Material | Quantity | Slicer g/m | Time | Actual result |
|---|---|---:|---|---|---|
| Coupon | | | | | |
| Holders | | | | | |
| Mockup | | | | | |
| Final shell(s) | | | | | |
| Covers/mounts | | | | | |

## 4. Matrix wiring

### One key, COL2ROW example


```mermaid
flowchart LR
    C["Column GPIO / bus"] --- S["Normally open MX switch"]
    S --- A["Diode anode"]
    A --> K["Diode cathode — black band"]
    K --- R["Row GPIO / bus"]
```

The switch can be directly soldered or connected through two Kailh socket terminals. Cathode faces the row for COL2ROW; match actual physical orientation to QMK. This is a connectivity diagram, not the switch pin geometry.

### Example 2 x 2 matrix


```mermaid
flowchart TD
    C0["Column 0"] --- S00["Switch 00"]
    C0 --- S10["Switch 10"]
    C1["Column 1"] --- S01["Switch 01"]
    C1 --- S11["Switch 11"]
    S00 --> D00["D00 A to K"]
    S01 --> D01["D01 A to K"]
    S10 --> D10["D10 A to K"]
    S11 --> D11["D11 A to K"]
    D00 --> R0["Row 0"]
    D01 --> R0
    D10 --> R1["Row 1"]
    D11 --> R1
```

Each key has its own diode; row buses join cathodes and column buses join the other switch contacts in this example. No direct row-to-column connection bypassing a switch/diode. A provisional 5 x 7 matrix provides 35 positions per half using 12 matrix GPIO; empty positions and actual matrix map must be defined after the layout. Reserve GPIO for split transport and optional devices.

### Split connection boundaries


```mermaid
flowchart LR
    PC["Host computer"] <-->|USB| L["Host half RP2040-Zero"]
    L <-->|Signal and common ground; transport TBD| R["Other half RP2040-Zero"]
    L -.->|Power design TBD| R
    L --- ML["Local diode matrix"]
    R --- MR["Local diode matrix"]
```

No pinout implied. Identify connector type/rating, 3.3 V logic and power architecture first. Disconnect USB power before connecting or disconnecting an unvalidated powered split link. Do not join two USB power sources in a simple shared-power design or repurpose USB-C for custom signals.

## 5. Assembly and verification


```mermaid
flowchart TD
    A["Power disconnected"] --> B["Inspect switch and holder fit"]
    B --> C["Solder diode and wires to pins or socket terminals"]
    C --> D["Inspect joints, diode bands, insulation and strain relief"]
    D --> E{"Continuity and shorts check passes?"}
    E -->|No| F["Repair and recheck"]
    F --> D
    E -->|Yes| G["Flash and test small QMK matrix"]
    G --> H{"Every test key works?"}
    H -->|No| F
    H -->|Yes| I["One-half matrix"]
    I --> J["Second half and split tests"]
    J --> K["Final assembly and daily-use tests"]
```

### Troubleshooting (power off before rework)

| Symptom | Check first |
|---|---|
| One dead key | Switch seating, socket contact, diode direction, continuity |
| Entire row/column dead | Bus continuity, GPIO assignment, firmware configuration |
| Multiple unexpected keys | Bridges, shorts, bypassed/reversed diodes, matrix map |
| Other half not detected | Confirm split protocol, connector identity, common ground, power and firmware |
| Socket moves during swap | Retention geometry, holder strength, strain relief; stop using until repaired |

Reference: [QMK hand-wiring](https://docs.qmk.fm/hand_wire) · [QMK matrix fundamentals](https://docs.qmk.fm/how_a_matrix_works) · [Cosmos parts](https://ryanis.cool/cosmos/parts).

## 6. Printable bench checklist

Print this section from the rendered Markdown or use a local Markdown renderer with Mermaid support; check print preview before relying on a paper copy. These unchecked boxes are a template, not completion status.

**Before purchasing**
- [ ] Count available switches, keycaps and diodes.
- [ ] Check two matching RP2040-Zero listings and exact USB-C variants.
- [ ] Choose direct solder or obtain 5–10 compatible Kailh sockets for trial.
- [ ] Confirm friend's printer model, permission, fees and filament compatibility.
- [ ] Verify connector type, pitch and electrical rating.

**Before printing full case**
- [ ] Calibrate hand data privately; confirm 1:1 layout and reach.
- [ ] Test plate, socket and holder fit; test repeated swaps with power off.
- [ ] Check curved key clearance and controller/connector mounts.
- [ ] Slice all parts; record material, time and cost; check bed fit.

**Before applying power**
- [ ] Confirm matrix map, GPIO budget, diode direction and actual split wiring.
- [ ] Check continuity, inspect for unintended shorts, insulate and strain-relieve.
- [ ] Verify power arrangement and avoid simultaneous USB supplies where inappropriate.

**Before final assembly**
- [ ] Flash and test all keys on one half, then both halves.
- [ ] Verify split communications, USB and key mapping.
- [ ] Check case closure, cable clearance, switch retention and sustained use.
- [ ] Record actual purchases and test evidence; keep personal CAD private.

## 7. Budget choice at a glance

| | Direct solder | Klavgen |
|---|---:|---:|
| Controllers | Rp38,000 | Rp38,000 |
| Sockets | Rp0 | Rp93,600 |
| Wire | Rp10–20k | Rp10–20k |
| Full filament spool | Rp200,000 | Rp200,000 |
| Core cash subtotal | Rp248–258k | Rp341.6–351.6k |

Provisional only: no printer fee, tools, cables, fasteners, shipping or shortages of reused parts included. Separate holder material is not charged twice if it comes from the spool. See [roadmap](ROADMAP.md) for the detailed supplier snapshots and assumptions.

## Diagram maintenance

Use GitHub-native fenced Mermaid with simple flowcharts and quoted labels. Keep every diagram next to its explanation; no external diagram rendering service or private input uploads needed. [GitHub diagram documentation](https://docs.github.com/en/get-started/writing-on-github/working-with-advanced-formatting/creating-diagrams). Verify preview after editing. ASCII STL can be viewed by GitHub for non-personal models, but the public repo must never hold personalized CAD.
