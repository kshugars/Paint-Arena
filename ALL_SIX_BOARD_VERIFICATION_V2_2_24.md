# Paint Arena — All-Six-Board Verification (v2.2.24)

The deployed app's **Board setup** selector can be used to inspect all six boards in one deployment. Each game uses the corresponding printed artwork background:

| App selection | Artwork background | Current orientation/display rule |
|---|---|---|
| Keep | Board 2 | Keep artwork alignment; approved Revision 4 wall geometry remains the reference |
| Bloom | Board 2 | Approved left/right mirrored obstacle layout; starting spaces match Keep |
| Whirl | Board 2 | Left/right mirrored obstacle layout; starting spaces match Keep |
| Tree | Board 1 | Tree setup orientation retained |
| Funnel | Board 1 | Funnel setup orientation retained |
| Spark | Board 1 | Spark setup orientation retained |

Bloom and Whirl transforms are presentation-only obstacle transforms. They do not change gameplay positions, scoring spaces, starting spaces, or movement rules. Board 1 layouts are not transformed by the Bloom/Whirl obstacle mapping.

## Round 7 scoring rule

For **Keep, Bloom, and Whirl**, round 7 awards:
- Blue scoring spaces: **5 points**
- Green scoring spaces: **4 points**

This is already the Keep-family default in the v2.2.23 engine. v2.2.24 adds regression coverage to ensure all three boards resolve to those exact values. Tree, Funnel, and Spark retain their own board-specific schedules (round 7 blue 4, green 4).

## How to verify after deployment

1. Upload the contents of `01_GITHUB_UPLOAD` to the repository, replacing the existing files.
2. Wait for Render to finish deploying.
3. Open the app and choose each of the six entries in **Board setup**.
4. Check that the printed background matches the selected board family and inspect obstacle/start overlays.
5. Start a Keep, Bloom, or Whirl game and inspect the scoring schedule: round 7 must show **BLUE: 5 VP · GREEN: 4 VP**.

Barrel art is still represented by the current game renderer; dedicated user-supplied barrel artwork has not yet been added.
