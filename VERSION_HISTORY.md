# Version history

## v2.2 — 2026-12-04
- Added Keep/Bloom board selector.
- Integrated corrected shared engine/AI modules from the latest symmetry-corrected package.
- Added all seven AI personalities to human-playtest setup.
- Made human seat unit numbering home-relative.
- Retained v2.1 graphical bidding, planning, movement preview, starting-space overlays, and execution visuals.
- Bloom-specific symmetry regression remains outstanding.

## v2.1
- Starting-space markings and toggle.
- Graphical planning and live movement preview.

- v2.2.1 (2026-12-05): Fixed planning UI refresh loop that reset dropdowns every state poll.


## v2.2.5 — 2026-12-06
- Added the independent Vanguard Tempo agent as an optional graphical-playtest AI personality.
- Integrated the agent against the actual engine interface without inspecting or modifying the seven existing competitive AI implementations.
- Added mixed-seat routing, real-engine integration tests, and a documented test report.
- Keep and Bloom full-game integration smoke tests pass; competitive head-to-head strength remains unmeasured.

- **v2.2.6** — Added Ledger (Claude) and TempoAnchor (Grok) as selectable independent agents alongside Vanguard Tempo (Gemini).


## v2.2.9 — 2026-12-07
- Fixed visual sequencing for eliminated shooting and grenade targets: affected units remain visible through their individual dice/result display and disappear after that result.
- No engine rules or AI decision logic changed.
