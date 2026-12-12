# Paint Arena v2.2.68

Upload the contents of this ZIP to the root of the GitHub repository used by the Render service.

Render start command:

```bash
python paint_arena_web_ui_v1.py
```

This release caches exact repeated bid-time greedy valuations for identical card multisets. The cache is scoped by game, player, round, and profile and cleared at game start. It does not change the greedy assignment algorithm or bidding decisions. All previous v2.2.67 and earlier optimizations remain included. See `RELEASE_NOTES_V2_2_68.md`.
