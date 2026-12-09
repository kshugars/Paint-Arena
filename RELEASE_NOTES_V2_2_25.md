# Paint Arena v2.2.25 — six-board orientation and inspection markers

## Board orientation
- Whirl obstacles now rotate 60 degrees clockwise from the previously approved left/right-mirrored position.
- Tree, Funnel, and Spark obstacles and starting-space display overlays now rotate 60 degrees counterclockwise.
- Keep and Bloom retain their current orientations. Bloom retains its approved horizontal obstacle reflection.
- All transforms are presentation-only. Board setup JSON, gameplay coordinates, legal movement, scoring locations, and collision rules are not mutated.
- Perimeter wall edge indices rotate with the corresponding obstacle transform.

## Verification markings
- All six setup previews and the live board now show barrel markers with consistent numbered labels.
- Scoring spaces receive colored badges labeled with their board cell IDs, making locations easy to cross-check.
- Setup preview seat cards follow the displayed starting-space orientation.

## Validation
- `python -m compileall -q .`
- `python -m unittest discover -v` — 12 tests passed.
- Inline browser JavaScript passed `node --check`.
- All six `/api/board-preview` endpoints returned 115 cells with the expected barrel/scoring counts and transform-map lengths.
