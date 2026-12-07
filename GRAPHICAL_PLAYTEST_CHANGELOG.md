# Graphical Playtest Changelog

## v2.2.1 — 2026-12-05
- Fixed planning-screen flashing and unusable dropdowns: the 250 ms state poll previously rebuilt the planning prompt and its controls on every response, resetting active selections. Prompt UI now rebuilds only when the prompt actually changes.
- Prevented overlapping state polls and reduced polling frequency to 750 ms.
- Preserved all gameplay rules, engine modules, board layouts, bidding, and planning behavior.
- Bloom symmetry regression passed: 2,160 movement-path comparisons plus unit numbering, respawn, AI-order, and geometry checks, with zero mismatches.

## v2.2 — 2026-12-04
- Added a setup selector for Keep and Bloom.
- Integrated the corrected shared AI/engine modules and all seven AI personalities.
- Human-controlled unit numbering now uses a home-relative frame, matching the corrected engine's mirrored-seat handling.
- Retained the v2.1 graphical bidding, planning, movement preview, starting-space overlay, action visuals, and event log.

## v2.1 and earlier
See `VERSION_HISTORY.md` and the archived v1.x changelog files for earlier graphical UI additions.
