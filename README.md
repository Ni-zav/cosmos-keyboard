# Cosmos keyboard — personalized ergonomic split

A local-first, open engineering project for a hand-fitted, handwired split keyboard built with the upstream [Cosmos Keyboard Generator](https://github.com/rianadon/Cosmos-Keyboards).

**Status (2026-12-13): V0 — measurement and geometry; no assembled prototype.** Diodes and three-pin connectors are reported purchased; existing MX switches/keycaps are candidates for reuse. RP2040-Zero controllers and hot-swap sockets are not purchased. See [roadmap and price references](docs/ROADMAP.md).

Preferred build candidate: a 64-key wired split with separate Cosmos Klavgen printed holders, standard compatible Kailh MX hot-swap sockets and two RP2040-Zero controllers. No dedicated switch PCBs; geometry, GPIO and holder fit remain unvalidated. Source electronics from domestic stock and fabricate custom parts locally to avoid direct import/customs handling.

## Start here

- [Hand photo calibration and local workflow](docs/HAND_SCAN.md)
- [Architecture and agent integration](docs/ARCHITECTURE.md)
- [Roadmap and hardware inventory](docs/ROADMAP.md)
- [Agent instructions](AGENTS.md)

Historical research: [original split-keyboard research commit](https://github.com/Ni-zav/research/commit/7195b7171027b8ddc71e954013e70c40a341abcf). Its 42-key budget baseline is an alternative to the newer 4/5-row by 6-column Cosmos designs, not a frozen specification.

## Privacy and scope

This is a public repository. Keep all actual hand photos, scans, measurements, biometric geometry and personalized exports outside version control, preferably in a separate private directory. Use synthetic test inputs only. No personal measurements have been obtained yet.

This is an independent companion project, not an official Cosmos fork. Upstream Cosmos remains under its own license; do not bypass paid features. No upstream source is vendored here. No claim of a completed MCP integration or a working personalized keyboard is made.
