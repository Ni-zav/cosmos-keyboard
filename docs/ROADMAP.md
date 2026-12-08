# Roadmap and inventory

Snapshot: 2026-12-07. Current phase: V0 (hand measurement and geometry validation), procurement partially started.

| Gate | Deliverable | Status |
|---|---|---|
| 0 | Requirements and historical research | Initial research complete |
| 1 | A4 photo calibration, validated local measurements, Cosmos hand schema adapter | Tooling implemented (auto A4 corners + MediaPipe/manual landmarks + Cosmos v2 adapter, synthetic tests pass); ruler-verified personal profile pending |
| 2 | Native Cosmos checkout, baseline configuration, 1:1 layouts and reach comparison | Upstream Cosmos (`21f233377fa5451fd398c2a5a473329dc6f49e08`) built and verified locally (`/beta`, `/scan2`); typed CLI + stdio MCP + 1:1 SVG export ready; personal layout comparison pending |
| 3 | Switch/plate fit coupon, inexpensive one-half mockup, electrical BOM | Fit coupon STL generator (`scripts/generate_fit_coupon.py`) and provisional BOM (`docs/ELECTRICAL_BOM.md`) ready; physical print and component identification pending |
| 4 | One-half diode matrix and QMK test, then second half and split transport | Pending |
| 5 | Full assembly, case and daily-use validation | Pending |
| 6 | Optional trackball/scroll roller, polished enclosure or PCB | Pending |

## Hardware

| Item | State | Quantity / action |
|---|---|---|
| Diodes | Purchased | DO-35 axial glass-body diodes (`1N4148`-style, black cathode band) on tape strips; verify exact count (`>= 64`) and part marking |
| Three-pin item | Purchased (2 pairs) | 2× white 3-pin wire-to-board connector pairs (likely JST-XH 2.50 mm: 2× shrouded headers, 2× mating housings, loose crimp terminals) — sufficient for both ends of a 3-wire split link; verify pitch, crimping, and case cutout before finalizing pinout |
| RP2040-Zero | Not purchased | Two planned (wired split); verify exposed GPIO and firmware compatibility |
| MX switches | On hand (reuse, unverified) | Existing clear & brown MX-style switches; verify count (`>= 64`), pin style (3-pin/5-pin), and test snap-fit in printed coupon |
| Keycaps | On hand (reuse, unverified) | Existing clear-colored keycaps (from Royal Kludge / Monsgeek); verify profile and whether `4×` `1.5u` thumb caps are present |
| Wiring, USB and split cable | Not purchased | Wired build: need 24–28 AWG matrix hookup wire (`~5 m`), 3-conductor split cable wire (`26–28 AWG`, `30–50 cm`), and 1× USB-C data cable |
| Trackball, optical sensor, scroll roller | Not purchased | Design option; resolve sensor and controller interfaces |
| Case, fasteners, sockets | Not purchased | Validate tolerances and cost first |

## Design alternatives

A: Historical 3 rows x 6 columns + 3 thumb keys per half (42 total), minimal handwired budget baseline. Historical budget Rp250k–450k, not a current quote.
B: 4 rows x 6 columns plus thumb cluster per half.
C: 5 rows x 6 columns plus thumb cluster per half.
B/C explore curved wells and thumb trackball/physical scroll roller. Layout, handedness of pointing controls, key count, switch sockets, matrix and GPIO are not frozen.

## Gate criteria

- Calibrate A4 using visible corners; compare independent ruler distances and repeat photos. Aim for <=2 mm discrepancy on check lengths; reject inaccurate or occluded samples.
- Run upstream UI and scanner locally, then validate real native hand-data schema and import/export round trip. Compare baseline layouts in millimetres.
- Print flat 1:1 layout (disable printer scaling; verify a reference line) and use a small printed curved/plate prototype for actual 3D fit. Reach estimates are not ergonomic certification.
- Confirm component drawings, switch plate retention, sensor envelope, GPIO, matrix diode orientation and power design before purchases/assembly.
- Test each switch and split link. Disconnect USB power before connecting/disconnecting an unvalidated powered split link. Do not connect two USB power sources in a simple shared-power design. Do not repurpose USB-C connectors with custom non-USB pinouts.
- Trackball and scroll hardware only after a basic keyboard works, unless needed earlier for clearance planning.
