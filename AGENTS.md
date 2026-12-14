# Agent instructions

Read README.md and docs/ROADMAP.md, docs/HAND_SCAN.md, docs/ARCHITECTURE.md before changes. Read docs/BUILD_GUIDE.md for fabrication and electrical changes. Keep Markdown guides visual: use simple GitHub-compatible Mermaid flowcharts, tables and checklists; label conceptual diagrams and distinguish planned, measured and tested facts. Do not publish personal CAD, even as diagram assets.
- Work on V0 first. Do not mark hardware or tests complete without evidence.
- All real images, landmarks, hand dimensions, meshes, personalized CAD and logs must stay in ignored .local/ or a private external directory. Never include them in issues, PRs, fixtures, screenshots, telemetry or git history. Do not upload scans to cloud AI services by default. Check staged changes before every commit.
- Use synthetic fixtures in tests. No invented personal measurements or simulated results labeled as measured.
- Upstream Cosmos is a separate checkout in ignored vendor/. Pin and record the tested upstream revision; inspect its README, build instructions, license and real hand model/config schemas. Preserve attribution and AGPL obligations if distributing modified upstream code; do not bypass Pro restrictions.
- Keep a repeatable CLI before MCP. Bind any eventual bridge to loopback only, validate inputs, restrict file paths and expose explicit actions rather than arbitrary shell execution.
- Geometry and firmware are provisional until printed fit and electrical tests. Target architecture is a **wired** split (`2x RP2040-Zero`, wired USB-C host link + 3-wire split interconnect). DO-35 axial diodes (`1N4148`-style) and `2x` 3-pin wire-to-board connector pairs (likely JST-XH 2.50 mm) are on hand; never finalize the three-pin pinout before verifying pitch, crimping/wire gauge, and case mounting.
- Prefer small, independently testable changes and native Apple Silicon execution; limit expensive concurrent CAD jobs.
