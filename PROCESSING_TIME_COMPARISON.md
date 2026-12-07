# Paint Arena AI processing-time comparison

The authoritative measurements are in `corrected_10_agent_tournament/processing_times.csv`. They were captured inside the 240-game corrected four-player tournament using `time.perf_counter()` for every bid and plan decision.

| Agent | Mean bid time | Mean plan time | Median plan | P95 plan |
|---|---:|---:|---:|---:|
| Original seven average | 6.95 ms | 140.27 ms | — | 236.97 ms average |
| Ledger (Claude) | 0.223 ms | 34.68 ms | 29.17 ms | 71.54 ms |
| TempoAnchor (Grok) | 0.041 ms | 0.670 ms | 0.615 ms | 1.100 ms |
| Vanguard Tempo (Gemini) | 0.030 ms | 9.50 ms | 8.44 ms | 18.24 ms |

Compared with the original-seven average planning time, Ledger is about 4.0× faster, TempoAnchor about 209× faster, and Vanguard Tempo about 14.8× faster.

Every personality had 768 planning calls. Bid counts vary because auction rebids differ. These are CPU decision times, not UI delays or complete-game wall-clock times. A faster heuristic is not necessarily a stronger one.
