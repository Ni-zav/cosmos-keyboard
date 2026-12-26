# Roadmap and inventory

Snapshot: 2026-12-13. Current phase: V0 (hand measurement and geometry validation), procurement partially started.

| Gate | Deliverable | Status |
|---|---|---|
| 0 | Requirements and historical research | Initial research complete |
| 1 | A4 photo calibration, validated local measurements, Cosmos hand schema adapter | Tooling implemented (auto A4 corners + MediaPipe/manual landmarks + Cosmos v2 adapter, synthetic tests pass); ruler-verified personal profile pending |
| 2 | Native Cosmos checkout, baseline configuration, 1:1 layouts and reach comparison | **Complete for V0:** upstream Cosmos (`21f233377fa5451fd398c2a5a473329dc6f49e08`) verified locally; dual-hand landmarks exported (`hands-20261214.json` in `.local/`); tuned `4×6+4` (`56` keys) `mx-klavgen` + `RP2040-Zero` design visually verified in Cosmos `/beta` with `0` collisions and exported to `.local/prints/` |
| 3 | Switch/plate fit coupon, inexpensive one-half mockup, electrical BOM | **Step 1 physically tested on P1S (PASS):** MX switch→`casetest`, upright Klavgen holder→`casetest` (Supports OFF), and **real Kailh MX socket→Klavgen holder** all fit cleanly *(socket slightly loose laterally dry, locked by MX switch pins + solder)*; `RP2040-Zero` (`V1083`) slightly tilted on drooped speed-mode nub (easily trimmed); next: finalize PLA+ vs PETG print plan and print one full half |
| 4 | One-half diode matrix and QMK test, then second half and split transport | Pending |
| 5 | Full assembly, case and daily-use validation | Pending |
| 6 | Optional trackball/scroll roller, polished enclosure or PCB | Pending |

## Visual project gates

```mermaid
flowchart TD
    G0["0 — Initial research complete"] --> G1["1 — Measurement in progress"]
    G1 --> G2["2 — Native Cosmos and layout comparison"]
    G2 --> G3["3 — Fit coupons and BOM"]
    G3 --> G4["4 — Matrix and split tests"]
    G4 --> G5["5 — Full assembly"]
    G5 --> G6["6 — Optional features"]
    G3 -->|Fit fails| G2
    G4 -->|Electrical test fails| G3
```

Only initial research is complete; arrows express dependencies, not completed milestones.
## Hardware

| Item | State | Quantity / action |
|---|---|---|
| Diodes | Purchased | DO-35 axial glass-body diodes (`1N4148`-style, black cathode band) on tape strips; verify exact count (`>= 64`) and polarity/part marking |
| Three-pin item | Purchased (2 pairs) | 2× white 3-pin wire-to-board connector pairs (likely JST-XH 2.50 mm: 2× shrouded headers, 2× mating housings, loose crimp terminals) — sufficient for both ends of a 3-wire split link; verify actual pitch, rating, crimping, and case cutout before finalizing pinout |
| RP2040-Zero | Purchased & USB-tested (2/2 PASS) | Both blue `RP2040-Zero` USB-C boards (`BOOT`/`RESET`, unsoldered loose pin headers) mounted `/Volumes/RPI-RP2` (`UF2 Bootloader v3.0`) over direct USB-C to C; ready for QMK firmware |
| MX switches | On hand (reuse; 6 variants observed) | Standard Cherry MX footprint (`14×14 mm`, dustproof/box cross stems across 6 observed variants); **P1S fit coupon tested (`14.00 mm` = best fit)**; confirm which variant(s) have `>= 64` pcs and 3-pin vs 5-pin underside |
| Keycaps | On hand (reuse, unverified) | Existing clear-colored keycaps (from Royal Kludge / Monsgeek); verify profile, sizes, and whether `4×` `1.5u` thumb caps are present |
| Soldering tools & consumables | Iron + tips on hand; solder wire not purchased | Taffware 220V 60W temperature-adjustable iron + spare 900M tip set arrived; still need solder wire (*timah*, `0.6–0.8 mm` rosin-core) and flux |
| Wiring, USB and split cable | USB-C cable verified; hookup wire not purchased | Direct USB-C to C data cable verified with both `RP2040-Zero` boards; still need 24–28 AWG matrix hookup wire (`~5 m`) and 3-conductor split cable wire (`26–28 AWG`, `30–50 cm`) |
| Trackball, optical sensor, scroll roller | Not purchased | Design option; resolve sensor and controller interfaces |
| Case, fasteners, sockets | Kailh sockets purchased (on hand, fit-verified); case/fasteners not purchased | Real Kailh MX hot-swap sockets arrived and verified in printed Klavgen holder (slight lateral play dry, stabilized once MX switch pins + solder are seated); case halves & holders ready to print on P1S |
| SUNLU PETG filament | Purchased (on hand) | `1.75 mm` PETG spool for final single-spool P1S build (no AMS); dry before printing and use PETG-tuned support settings (`Top Z = 0.26–0.28 mm`, `Interface spacing = 0.6–0.8 mm`) |
| Friend's Bambu Lab printer | Confirmed P1S (no AMS) | Bambu Lab P1S (`256 × 256 × 256 mm`, `0.4 mm` nozzle, textured PEI); Step 1 fit test printed and verified |

## Design alternatives

A: Historical 3 rows x 6 columns + 3 thumb keys per half (42 total), minimal handwired budget baseline. Historical budget Rp250k–450k, not a current quote.
B: 4 rows x 6 columns plus thumb cluster per half.
C: 5 rows x 6 columns plus thumb cluster per half.
B/C explore curved wells and thumb trackball/physical scroll roller. Layout, handedness of pointing controls, key count, switch sockets, matrix and GPIO are not frozen.

## V0 procurement and design decision (2026-12-13)

- Working budget target: 64 keys (32 per half), not a frozen layout. Budget 72 sockets and holders including eight spares.
- Preferred V1 architecture, pending fit/electrical tests: Cosmos `mx-klavgen` separately printed hot-swap holders with ordinary compatible Kailh MX PCB-style sockets, handwired rows/columns and one axial diode per switch. The holder replaces mechanical PCB support; wires replace traces. The controller boards still contain PCBs. No dedicated switch PCB or flex PCB required.
- Compare integrated `mx-hotswap` and direct-solder `mx-better` only as fallbacks. Check actual upstream part names at the pinned revision: https://ryanis.cool/cosmos/parts
- Procurement constraint: domestic Indonesian stock for standard electronics (no direct overseas orders/customs handling); fabricate custom holders/cases and any future custom PCBs in Indonesia. Domestic listings do not establish Indonesian manufacture of the electronics themselves. Imported Amoeba/flex kits and offshore PCB fabrication are excluded from the current plan.
- Local single-layer FR4 modular PCB is a fallback only if holders fail or assembly requirements justify it; obtain a domestic fabrication quote and physical sample first. Do not assume local sales imply local fabrication. True flexible PCB availability is unverified.

### Choose a switch-mounting approach

```mermaid
flowchart TD
    A{"Need replaceable switches?"}
    A -->|No| B["Direct solder: mx-better candidate"]
    A -->|Yes| C{"Domestic stock of compatible sockets?"}
    C -->|Yes| D["Separate Klavgen holder coupon"]
    D --> E{"Fit and repeated swaps pass?"}
    E -->|Yes| F["Klavgen PCB-free hot-swap"]
    E -->|No| G["Revise holder or test integrated mx-hotswap"]
    C -->|No| B
    G --> H{"Still unsuitable?"}
    H -->|Yes| I["Direct solder or locally fabricated modular PCB sample"]
    H -->|No| F
    I -.-> J["No direct overseas orders"]
```

See [bench guide](BUILD_GUIDE.md) for mechanical stack-ups, matrix diagrams and printing checklist.
### Controller price references

Source: user-provided Shopee search screenshots observed 2026-12-13. The initial screenshots were logged out, as clarified by the user; their prices are historical guest/promotional observations only and must not be used for the baseline budget. Prices are listing snapshots in IDR, not invoices or confirmed variants. Seller location is dispatch location, not manufacturing origin. No item in this table has been purchased. Shipping and vouchers excluded; no listing URLs supplied.

| Board / listing | Seller dispatch | Unit Rp | Pair Rp | Note |
|---|---|---:|---:|---|
| RP2040-Zero, blue USB-C, Tech logo | Bantul | 19,000 | 38,000 | Guest price; superseded for budgeting; 5.0, 104 sold shown |
| RP2040-Zero, blue USB-C | Sleman | 22,300 | 44,600 | Historical guest price; 5.0, 321 sold shown |
| RP2040-Zero, TEMINS | Semarang | 29,000 | 58,000 | Headers pictured |
| RP2040-Zero, blue with loose headers | Bandung | 30,932 | 61,864 | Backup |
| RP2040-Zero, Pico Zero listing | Bekasi | 43,225 | 86,450 | Backup |
| Raspberry Pi Pico, Fortuna Jogja | Bantul | 20,000 | 40,000 | Larger board, different footprint; Micro-USB pictured |
| Raspberry Pi Pico, CNC Store | Bantul | 43,225 | 86,450 | Larger board |
| Raspberry Pi Pico, green board | Sleman | 45,540 | 91,080 | Larger board |
| Raspberry Pi Pico, pre-soldered headers | Bogor | 23,000 | 46,000 | Larger board |
| Raspberry Pi Pico USB-C variant | Bekasi | 41,325 | 82,650 | Larger board |
| YD-RP2040 16 MB | Surabaya | 41,800 | 83,600 | Larger board; extra flash unnecessary for baseline |

#### Updated logged-in prices (2026-12-13)

| Board | Seller dispatch | Unit Rp | Pair Rp | Note |
|---|---|---:|---:|---|
| RP2040-Zero, Fortuna Jogja | Bantul | 44,000 | 88,000 | Baseline budget; 5.0, 210 sold shown |
| RP2040-Zero development board | Surabaya | 40,000 | 80,000 | Alternative; new listing, shop rating 4.9 |
| Raspberry Pi Pico RP2040 2MB Type-C | Not visible | 39,000 | 78,000 | Different form factor; not baseline |
| Raspberry Pi Pico | East Jakarta | 101,920 | 203,840 | Not baseline |

Use Rp88,000 for the controller pair, not the old Rp38,000 guest-price estimate. Prices still require checkout/variant and shipping verification. No purchase reported.

Confirm selected variant, USB-C data support, board pinout, BOOT/RESET, physical dimensions, flash, and included headers before ordering. Use two matching boards; optional third spare only if budget permits (Rp132,000 for three at Rp44,000 each). Confirm QMK firmware build and GPIO budget before freezing wiring.

### Incremental hot-swap budget (IDR)

| Item | Quantity | Price basis | Budget Rp | State |
|---|---:|---|---:|---|
| RP2040-Zero | 2 | Logged-in Bantul listing | 88,000 | Not purchased |
| Kailh MX hot-swap sockets | 72 | Rp1,300 each indicative domestic listing, stock unconfirmed | 93,600 | Not purchased |
| Separate Klavgen holders, PETG candidate | 72 | Local printing estimate, not sliced/quoted | 30,000–90,000 | Not printed |
| Additional matrix wire | As needed | Estimate | 10,000–20,000 | Stock unconfirmed |
| Existing diodes, switches and keycaps | Verify counts | Reuse if compatible | 0 incremental if sufficient | Available; verify |
| Subtotal | | | 221,600–291,600 | Planning only |

Excludes case/plate, controller mounts, tools, split cable/connectors, USB cable, fasteners, shipping and any shortfall of reused parts. Socket reference: https://www.mechanicalkeyboards.co.id/products/detail/kailh-hot-swap-mechanical-keyboard-pcb-socket-black (previously reported out of stock; not a live quote). Additional domestic Indonesian marketplace reference ranges observed 2026-12-16 (indicative listings, shipping excluded, stock/variant unverified): Kailh MX hot-swap sockets (`CPG151101S11`) `Rp1,000–1,500/pc` (`Rp72,000–108,000` for `72`); Amoeba single-key PCBs `~Rp2,800/pc` (`~Rp201,600` for `72`); local FR4 custom PCB fabrication `~Rp700–1,000/cm²` (plain single-layer) to `Rp1,000–1,500/cm²` (with solder mask/silkscreen), subject to vendor minimum area/order rules. No committed spend is inferred from listing prices. Keep observed prices, estimates and actual purchases separate.

### Local 3D printing and filament (2026-12-13)

- User-reported offer: Kingroon PLA+ 1 kg at Rp200,000; not yet purchased, listing URL/stock/shipping not verified. Assumed 1.75 mm filament; manufacturer lists density 1.20 g/cm³: https://kingroon.com/products/kingroon-pla-pluspla?variant=48323945103578
- Preliminary usage estimate from user: 150 m, not a measured or sliced result. Mass = pi × (1.75/2)^2 × 150,000 mm × 1.20 / 1,000 = approximately 433 g. At Rp200/g, consumed material is approximately Rp86,600. A 20% provisional allowance (180 m total) gives approximately 520 g / Rp104,000. A full 1 kg net spool theoretically contains ~346 m at nominal diameter/density; actual spool specs and slicer estimates may differ.
- Cash outlay is Rp200,000 for a whole spool, not Rp86,600 or Rp104,000. Unused material remains available. Verify whether the user's 150 m covers both halves, plates, bottom covers, mounts, holders, supports and prototype prints; do not assume it is complete until slicing.
- Friend reportedly owns a Bambu Lab enclosed printer costing ~Rp10 million; P1S is a plausible identification, not confirmed (Indonesian price reference: https://yolori.com/merek/bambu-lab?tab=katalog). P1S has a 256 × 256 × 256 mm build volume and supports PLA/PETG (https://bambulab-us.myshopify.com/products/p1s). No printer purchase is planned. Confirm model, nozzle, build plate, access/permission and any electricity, machine time or service charge before printing.
- PLA+ is a candidate for case halves, bottom plates, mounts and prototype coupons. Separate Klavgen holders must pass repeated insertion/removal, soldering-heat and retention tests; PETG is a fallback if PLA+ is unsuitable. Neither filament type guarantees fit, and soldering can melt either. Avoid heat exposure (e.g. parked car); consider creep at loaded screw bosses/holders.
- Print sequence: switch/socket tolerance coupons → 5–10 Klavgen holders and small curved cluster → one-half ergonomic mockup → final left/right shells, bottom covers, mounts and remaining holders after validation. Check nozzle/filament profile and dimensional fit on the actual printer. Start with manufacturer profile / generic PLA profile tuned to the exact filament, 0.4 mm nozzle and ~0.20 mm layers as trial settings, not tested settings. Use proper orientation/supports; inspect wall thickness and screw interfaces. Slice all parts in Bambu Studio/OrcaSlicer and record grams, meters, support/waste, machine time and actual cost separately. Follow printer guidance for PLA chamber ventilation. Keep personalized STLs/3MF and hand geometry in ignored .local/ or private storage; never commit them.
- Domestic procurement constraint remains; friend printing is local fabrication. The prior Rp30,000–90,000 holder outsourcing allowance is an alternative, not an additional charge if holders are successfully printed using the same spool.

#### Filament and cash flow

```mermaid
flowchart TD
    A["Buy 1 kg spool: Rp200k cash"] --> B["Base estimate: 150 m / 433 g / Rp86.6k consumed"]
    B --> C["20% allowance: total 180 m / 520 g"]
    C --> D["Estimated consumed value Rp104k"]
    A --> E["After allowance: about 480 g remaining"]
```

*Nominal 1.75 mm diameter and 1.20 g/cm³; not a slicer result.*
#### Combined provisional cash budget (friend-print scenario)

| Item | Cash budget Rp |
|---|---:|
| Two RP2040-Zero boards | 88,000 |
| 72 Kailh MX sockets | 93,600 |
| Matrix wiring | 10,000–20,000 |
| Kingroon PLA+ 1 kg spool | 200,000 |
| Subtotal | 391,600–401,600 |

Assumes free access to friend's printer, 150 m base estimate (plus allowance) covers the intended PLA+ parts including holders, and adequate reused components. No separate outsourced holder charge in this scenario. Consumed material accounting instead of whole-spool cash gives ~Rp295,600–305,600 including 20% print allowance. Excludes printer fee/electricity, extra PETG if necessary, hardware/fasteners, tools, cables, shipping and additional prints beyond allowance. Neither total is a confirmed full build quotation or actual spend.

### Switch wiring options: direct solder vs. hot-swap

The Kailh MX hot-swap socket is optional: its purpose is to make the switch removable without desoldering, not to hold or replace the diode. Both options use the same existing axial 1N4148 diodes (one per key for the planned diode matrix), and neither requires a dedicated switch PCB. The RP2040-Zero controller boards still contain PCBs.

| Feature | Direct handwired (`mx-better` candidate) | PCB-free hot-swap (`mx-klavgen` preferred candidate; `mx-hotswap` alternative) |
|---|---|---|
| Switch electrical connection | Wires and diode soldered to switch pins | Wires and diode soldered to socket terminals |
| Kailh MX sockets | Not required | 64 + 8 spares (72 budgeted) |
| Printed socket holders | Not required; switch plate retention still required | Separate Klavgen holders or compatible integrated geometry |
| 1N4148 axial diodes | One per switch | One per switch |
| Dedicated switch PCB | None | None |
| Switch replacement | Desolder and resolder | Unplug power, pull and replace switch |
| Main trade-off | Cheapest and fewer components; harder to service | Added cost and mechanical fit/retention requirements; easier switch experimentation |

Illustrative single-key electrical path for COL2ROW orientation (not a frozen pin assignment):

```text
Direct:  COLUMN -- [MX switch] -- [1N4148 A -> K] -- ROW
Hot-swap: COLUMN -- [MX switch via Kailh socket] -- [1N4148 A -> K] -- ROW
```

A = anode; K = cathode (banded end). In this example the cathode faces the row; reverse all diodes consistently if using ROW2COL instead. Match the physical wiring to QMK `diode_direction`. Do not connect both switch terminals together through the socket. Solder the diode to one switch pin (direct) or one socket terminal (hot-swap), then connect its other end to the appropriate matrix bus. The other switch pin/socket terminal connects to the other bus. Insulate exposed joints as needed, provide strain relief, and inspect for shorts before powering. Verify actual switch/holder geometry and upstream part names before printing.

### Electrical path comparison

```mermaid
flowchart TD
    subgraph D["Direct solder"]
      DC["Column bus"] --- DS["MX switch pins"]
      DS --- DA["1N4148 anode A"]
      DA --> DK["Cathode K — band"]
      DK --- DR["Row bus"]
    end
    subgraph H["Hot-swap"]
      HC["Column bus"] --- HS["Socket terminal 1"]
      HS --- SW["Removable MX switch"]
      SW --- HT["Socket terminal 2"]
      HT --- HA["1N4148 anode A"]
      HA --> HK["Cathode K — band"]
      HK --- HR["Row bus"]
    end
```

Conceptual COL2ROW connectivity, not a physical footprint or actual pinout. Reference: [QMK hand-wiring guide](https://docs.qmk.fm/hand_wire) and [configuration options](https://docs.qmk.fm/config_options).
#### Budget comparison (friend-print scenario, IDR)

| Cost | Direct handwired | Klavgen hot-swap |
|---|---:|---:|
| Two RP2040-Zero boards | 88,000 | 88,000 |
| Kailh sockets (72 at Rp1,300) | 0 | 93,600 |
| Wiring allowance | 10,000–20,000 | 10,000–20,000 |
| Kingroon PLA+ full spool | 200,000 | 200,000 |
| Provisional cash subtotal | 298,000–308,000 | 391,600–401,600 |

Direct solder saves Rp93,600 in socket purchases, plus unquantified holder material/print time. Both scenarios assume one spool is sufficient, free local printer access and sufficient reused switches, keycaps and diodes. Same full-spool cash cost does not imply equal filament consumption; slice each variant separately. Excludes tools, fasteners, cables, printer charges, shipping and any missing reused parts. Socket price is indicative, not a verified in-stock quote.

Decision: retain both options in the guide; prefer Klavgen for switch experimentation and maintenance if the fit coupon passes and domestic socket stock is available. Direct solder is the low-cost fallback, or may be used for a small initial matrix proof with existing components. No option is physically validated yet.

### Hot-swap prototype gate

1. Obtain 5–10 matching standard Kailh MX sockets locally; print a small separate-holder coupon for the intended switch/socket geometry before full production.
2. Validate switch retention, socket support, removal/reinstallation, printed tolerances, diode and wire clearance, and curved neighboring key clearance.
3. Solder wires/diodes to socket terminals without overheating plastic; strain-relieve wiring. Inspect continuity and absence of shorts. Test repeated swaps with power disconnected and check that socket does not lift or twist.
4. Validate a small diode matrix on RP2040-Zero, then a one-half matrix and split link. Example 5 x 7 matrix per half requires 12 matrix GPIO plus transport and optional features; actual matrix/pin assignment remains provisional.
5. Only after passing, print/order the remaining holders and sockets and update inventory from receipts. Do not mark prototype tested or procurement complete without evidence.

## Gate criteria

- Calibrate A4 using visible corners; compare independent ruler distances and repeat photos. Aim for <=2 mm discrepancy on check lengths; reject inaccurate or occluded samples.
- Run upstream UI and scanner locally, then validate real native hand-data schema and import/export round trip. Compare baseline layouts in millimetres.
- Print flat 1:1 layout (disable printer scaling; verify a reference line) and use a small printed curved/plate prototype for actual 3D fit. Reach estimates are not ergonomic certification.
- Confirm component drawings, switch plate retention, sensor envelope, GPIO, matrix diode orientation and power design before purchases/assembly.
- Test each switch and split link. Disconnect USB power before connecting/disconnecting an unvalidated powered split link. Do not connect two USB power sources in a simple shared-power design. Do not repurpose USB-C connectors with custom non-USB pinouts.
- Trackball and scroll hardware only after a basic keyboard works, unless needed earlier for clearance planning.
