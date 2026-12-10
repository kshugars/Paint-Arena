# Paint Arena v2.2.33 — Team Logos, Unit Chits, and Grenade Token

- Track position markers now use the six supplied team logos instead of colored letter dots.
- Logos are kept mostly within each track cell; when players share a value, their logos overlap tightly rather than spreading into neighboring spaces.
- Logo assignment follows the supplied sheet: Red, Tan, Brown across the top; Green, White, Blue across the bottom. Existing team names Yellow and Orange map to Tan and Brown respectively.
- Live units now use the matching numbered SquareChit image for each team (units 1–5). Source art is the supplied 375×375 PNG, which includes the 1/8-inch bleed around the 1-inch chit.
- The supplied `zzTarget2.png` is used for grenade targeting and while a grenade is in flight.
- Added a restricted `/assets/` route for the team logo, unit chit, and grenade PNGs.
- No game rules, scoring, movement, range, or collision behavior changed.
