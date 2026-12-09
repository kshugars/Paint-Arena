# Paint Arena v2.2.23 — Whirl obstacle mirror correction

- Bloom remains unchanged; its horizontally mirrored obstacle placement is retained.
- Whirl obstacles (walls and barrels) now use a left/right horizontal mirror instead of the previous 60-degree clockwise rotation.
- Whirl starting spaces, units, scoring spaces, and gameplay coordinates remain in the common Keep orientation.
- Perimeter wall edge indices are reflected with the Whirl obstacle transform.
- Keep and all Board 1 layouts are unchanged.
- This is a presentation-only change; gameplay setup JSON and rules are not modified.
