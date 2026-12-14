# Paint Arena v2.2.70 — Setup, artwork, layout, and execution UI

## Setup screen

- Replaced the generated setup-board previews with the six supplied board preview images: Keep, Bloom, Whirl, Tree, Funnel, and Spark.
- Separated team selection into its own panel directly below the board-selection panel.
- Preserved the existing team order: Blue, Red, White, Brown, Tan, Green (left column top-to-bottom, then right column top-to-bottom on desktop).
- Human-controlled teams now show a player-name text field, defaulting to `human`; AI teams show the personality selector.
- Renamed the former Hard difficulty label to Normal and made Normal the default AI difficulty. The internal difficulty key remains compatible with the existing AI implementation.
- Removed the New Game button from the startup screen; it remains available once a game has started.

## Header and panel appearance

- Replaced the header logo with the supplied `Logo.png` artwork.
- Applied the supplied `HeaderBackGround.png` as the header-panel background.
- Set the other panels and team boxes to approximately 30% transparency.

## Bidding and planning boards

- Increased the bidding-board panel's reserved height so the board and the card stack below the last slot fit within the panel.
- Added a centered “Bid order” row with team banners in actual bidding order.
- The team currently bidding is highlighted, including while an AI is making its bid.
- Increased the planning-board panel's vertical room for cards above and below the board and set its width to match the main board panel.

## Execution and scoring display

- Doubled the size of the action symbols shown above units during execution.
- Added a two-line round/phase label above the execution tile and card. The displayed round number starts at 1.
- Centered the unit tile over its action card.
- Increased projectile separation and shortened the shot-projectile animation duration so the balls are distinct and move faster.
- Moved round-end and game-end scoring summaries to the center of the main board.
- Reduced scoring-summary team-banner height and suppressed zero-valued category entries.
- In the execution-order panel, removed team color names and the red/green/blue scoring metrics. The displayed name is the AI personality or the human-entered name; VP is bold.
- Added the first-bidder marker to the left of the displayed player name.
- Removed the redundant movement destination choice list; movement destinations are selected directly on the highlighted board.

## Diagnostics

- Moved AI planning diagnostics below Recent game events.
- Added a Show more / Show less toggle. Diagnostics are collapsed by default.

## Assets and manual

- Installed the supplied board preview images and supplied header/logo/symbol artwork.
- Added the complete manual sequence: cover, pages 1–13, card reference, and back cover (16 images total).
- Converted all manual pages to lossless WebP. Pixel-by-pixel comparisons against the supplied PNGs confirmed that dimensions and colors are unchanged.
- Converted setup previews to 1800 × 1800 high-quality WebP, suitable for the setup-screen display size.
- Converted supplied symbols, team logos, unit chits, and the first-player marker to lossless WebP where the result was smaller. Decorative background images use high-quality WebP compression.
- Removed replaced legacy UI PNG duplicates from the package.

## First-player selection

- The initial first bidder is selected randomly using the game's seeded random generator. The engine's existing round-to-round first-player rotation remains unchanged.

## Validation performed

- Python compilation passed for all application modules.
- Embedded browser JavaScript passed `node --check`.
- Local HTTP smoke test passed for the application page, board-preview route, supplied logo/background assets, converted team/unit assets, and all 16 manual images.
- Started a two-player game through `/api/start` and verified the BIDDING state, randomized first bidder, current bidder, bid order, and display names (human name and AI personality-only label).
- Verified that every referenced new UI, setup-preview, manual, team-logo, and unit-chit asset exists.
- Verified all 16 manual images are pixel-identical to their uploaded PNG originals.
- ZIP integrity and manifest hashes are generated for this release.

Render deployment and final visual appearance in the live hosted browser have not been tested. Upload the package to GitHub and check the deployed setup/game screens before treating the visual layout as final.
