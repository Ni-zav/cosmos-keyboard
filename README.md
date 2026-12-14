# Cosmos keyboard — personalized ergonomic split

A local-first, open engineering project for a hand-fitted, handwired split keyboard built with the upstream [Cosmos Keyboard Generator](https://github.com/rianadon/Cosmos-Keyboards).

**Status (2026-12-13): V0 — measurement and geometry; no assembled prototype.** Diodes and three-pin connectors are reported purchased; existing MX switches/keycaps are candidates for reuse. RP2040-Zero controllers and hot-swap sockets are not purchased. See [roadmap and price references](docs/ROADMAP.md).

Preferred build candidate: a 64-key wired split with separate Cosmos Klavgen printed holders, standard compatible Kailh MX hot-swap sockets and two RP2040-Zero controllers. No dedicated switch PCBs; geometry, GPIO and holder fit remain unvalidated. Source electronics from domestic stock and fabricate custom parts locally to avoid direct import/customs handling.

## Build at a glance

```mermaid
flowchart TD
    PC["Computer"] <-->|USB| L["Left RP2040-Zero (example host)"]
    L <-->|Provisional split link| R["Right RP2040-Zero"]
    L --- LM["Left diode matrix"]
    R --- RM["Right diode matrix"]
    LM --- LS["Left printed shell and switches"]
    RM --- RS["Right printed shell and switches"]
    LS -.-> H["Optional Kailh sockets and printed Klavgen holders"]
    RS -.-> H
```

*Conceptual 64-key target; actual layout, host side, transport, GPIO and geometry are not frozen.*

| Build option | Upfront core estimate | Switch replacement |
|---|---:|---|
| Direct solder | Rp298–308k | Desolder |
| Klavgen hot-swap | Rp391.6–401.6k | Remove switch with power off |

Both estimates assume one Rp200k spool, domestic sourcing, sufficient reused components and free local printer access. Exclusions and price provenance are in the roadmap.
## Start here

- [Visual fabrication and bench guide](docs/BUILD_GUIDE.md) — parts, printing, wiring, diagnostics and printable checklists
- [Hand photo calibration and local workflow](docs/HAND_SCAN.md)
- [Architecture and agent integration](docs/ARCHITECTURE.md)
- [Roadmap and hardware inventory](docs/ROADMAP.md)
- [Provisional electrical plan and BOM](docs/ELECTRICAL_BOM.md)
- [Local slicing with Bambu Studio](docs/SLICING_BAMBU_STUDIO.md)
- [Agent instructions](AGENTS.md)

Historical research: [original split-keyboard research commit](https://github.com/Ni-zav/research/commit/7195b7171027b8ddc71e954013e70c40a341abcf). Its 42-key budget baseline is an alternative to the newer 4/5-row by 6-column Cosmos designs, not a frozen specification.

## Privacy and scope

This is a public repository. Keep all actual hand photos, scans, measurements, biometric geometry and personalized exports outside version control, preferably in a separate private directory. Use synthetic test inputs only. No personal measurements have been obtained yet.

This is an independent companion project, not an official Cosmos fork. Upstream Cosmos remains under its own license; do not bypass paid features. No upstream source is vendored here. No claim of a completed MCP integration or a working personalized keyboard is made.
