# Paint Arena v2.2.46

## Human planning board alignment

Adjusted all eight planning unit boxes and their corresponding card positions to follow the printed artwork more closely.

Horizontal movement is based on the unit-box width (13.8% of the 2999-pixel board image):
- Top row, first box: 0.1 box-width left.
- Top row, second box: 0.2 box-width left.
- Top row, third box: 0.6 box-width left.
- Top row, fourth box: 0.5 box-width left.
- Bottom row: the same four horizontal offsets.

The bottom row is also moved upward by 38 pixels in the trimmed 2999 × 1199 board artwork (about 0.1 of the unit-box height).

The card selection targets move with their corresponding unit boxes so the unit/card columns remain aligned. No planning rules, card availability, or action assignment behavior changed.
