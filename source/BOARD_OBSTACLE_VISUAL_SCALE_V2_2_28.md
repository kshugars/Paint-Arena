# Obstacle visual adjustment — v2.2.28

Applied consistently to all six boards in setup previews and live board rendering:

- Wall segments (including perimeter walls) are shifted upward by 2 rendered pixels.
- Wall stroke thickness is multiplied by 4 (5px to 20px in the live board; 3px to 12px in setup previews).
- Barrel centers are shifted upward by 2 rendered pixels.
- Barrel radius is multiplied by 2; outline thickness and barrel number sizing are scaled to remain legible.

These are display-only adjustments. Canonical cell IDs, wall-edge topology, barrel locations, movement, collision, line-of-sight, and scoring are unchanged.
