# Paint Arena v2.2.53 Release Notes

## Runtime fix
- Guarded the execution-card heading update because that heading is intentionally absent in the current UI. This prevents the `Cannot set properties of null (setting 'textContent')` browser render error.

## Setup screen
- Reduced overall arena spacing.
- Moved team panels closer together.
- Tightened board/player/team-combination selectors and their arrow spacing.

## Game screen
- Removed the instructional paragraph above the bidding board.
- Tightened the main board panel and secondary board panel framing.
- Kept the planning board's width unchanged while adding only vertical clearance for the card slots.

## Standings and execution order
- Standings now use one vertical column.
- Team banners fill the top of each team panel and preserve the complete banner without cropping.
- Removed written team color names.
- After bidding, teams are ordered by their bidding-slot execution order.
- During execution, an arrow points to the team whose action is currently resolving.

No changes to game rules, AI, scoring, or board setup data.
