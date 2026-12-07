# Agent instructions

Read README.md and docs/ROADMAP.md, docs/HAND_SCAN.md, docs/ARCHITECTURE.md before changes.
- Work on V0 first. Do not mark hardware or tests complete without evidence.
- All real images, landmarks, hand dimensions, meshes, personalized CAD and logs must stay in ignored .local/ or a private external directory. Never include them in issues, PRs, fixtures, screenshots, telemetry or git history. Do not upload scans to cloud AI services by default. Check staged changes before every commit.
- Use synthetic fixtures in tests. No invented personal measurements or simulated results labeled as measured.
- Upstream Cosmos is a separate checkout in ignored vendor/. Pin and record the tested upstream revision; inspect its README, build instructions, license and real hand model/config schemas. Preserve attribution and AGPL obligations if distributing modified upstream code; do not bypass Pro restrictions.
- Keep a repeatable CLI before MCP. Bind any eventual bridge to loopback only, validate inputs, restrict file paths and expose explicit actions rather than arbitrary shell execution.
- Geometry and firmware are provisional until printed fit and electrical tests. Never finalize the three-pin pinout before identifying the component.
- Prefer small, independently testable changes and native Apple Silicon execution; limit expensive concurrent CAD jobs.
