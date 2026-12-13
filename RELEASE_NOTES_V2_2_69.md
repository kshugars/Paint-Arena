# Paint Arena v2.2.69 — Gameplay fixes and symbol-based UI

## Gameplay fixes

### AI grenade landing location

The stateful competitive planner evaluated a best grenade landing hex and stored it in its candidate trace, but the final `PlannedAction` objects discarded that detail. The engine therefore fell back to the thrower's current position.

The planner now carries the selected landing hex into `PlannedAction.grenade_token`. The engine's existing grenade range validation remains in force. No grenade damage, range, or scoring rules changed.

### Respawn consumes the assigned action

Human respawn handling previously placed the unit in the web wrapper before calling the engine. Since that removed the unit from `respawn_ready`, the engine no longer recognized the action as a respawn and went on to execute its assigned card.

The selected starting hex is now stored as `PlannedAction.respawn_position`. The engine consumes the respawn in its normal `_spawn_if_ready` path, places the unit at that exact selected hex, logs the respawn, and returns before resolving the assigned card. The action cursor still advances normally.

## Setup and layout

- Removed Keep's three-player team-combination option; Keep now offers the supported two- and four-player presets.
- Increased the bid-board panel's reserved lower space so card stacks are fully inside the panel.
- Increased the planning-board panel's top and bottom space so the unit and card slots are fully visible, including on narrower screens.

## Supplied UI artwork

The assets supplied in `SymbolsForApp.zip` are installed under `game_assets/ui/` (the large background and logo are optimized PNGs).

- Ability gained: matching AbilityAccuracy, AbilityDodge, AbilityFast, AbilitySmart, AbilitySneaky, or AbilityStamina icon above the unit.
- REST and THINK: GainEnergyRest and GainEnergyThink.
- STEP: GainEnergyStep.
- SMART bonus energy: GainEnergySmart overlays the applicable card-energy icon.
- STAMINA energy: TrackEnergy.
- FLAG: GainPointsFlag.
- Respawn: TrackRespawn.
- Successful shot/grenade result: TrackKills.
- Miss result: the supplied NO die (`dice/miss.png`).
- Blocked result: the supplied blocked die (`dice/barrel2.png`).
- Round/game scoring summaries: ScoreRed, ScoreGreen, ScoreBlue, and the four track symbols.
- Team leaderboard: Points, ScoreRed/ScoreGreen/ScoreBlue, and the four track symbols.
- Full-app background: supplied BackGround.png, served as `background.png`.
- Header: supplied Logo.png and only the Start New Game button remain visible.

Action words such as MOVE, GRENADE, HIT, MISS, and BLOCKED are no longer written over units. Movement paths, projectile trails, dice, and grenade animations remain.

## Preserved behavior

- v2.2.68 performance optimizations and the v2.8 AI baseline remain.
- No changes to game rules, grenade resolution, AI weights, beam width, personalities, or bidding strategy.
- Existing board artwork, team assets, card assets, and instructions remain included.

## Validation performed

- Python compilation for all application modules.
- Engine smoke tests, including an added respawn-action-consumption regression.
- Deterministic grenade-token propagation test across all seven Easy AI profiles.
- Executed a selected AI grenade action and confirmed the engine resolved at the planned landing hex.
- Verified that a respawned unit is placed at the chosen hex, is removed from `respawn_ready`, and does not receive the assigned REST energy.
- Node.js syntax check of the embedded browser JavaScript.
- HTTP checks for the new background, logo, ability, score, and track assets (all returned HTTP 200).
- ZIP integrity and file-manifest SHA-256 verification.

Render deployment and browser visual appearance still require your deployment/browser check; these were not tested against the live Render service.
