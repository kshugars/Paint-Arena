# Paint Arena v2.2.31 — Live Track Markers

## Change
Added live player-position markers to the four printed tracks in the live game board.

- Energy: 33 spaces, values 0–32.
- Kill: 33 spaces, values 0–32.
- Respawn: 33 spaces, values 0–32.
- Ability: 6 spaces, values 0–5.

The same shared coordinate map is used for Board 1 and Board 2 because the track layout is identical on both board artworks. Each player's marker uses the player's team color and a team initial. Marker positions refresh whenever the live board is rendered.

## Scope
This is a visual overlay only. It does not change track values, scoring, energy rules, kill/respawn/ability mechanics, board geometry, or selection-screen previews.
