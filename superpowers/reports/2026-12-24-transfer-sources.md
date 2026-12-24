# Where to get transfers to and from clubs outside the EuroLeague

Checked 2026-12-24, for a future transfers feature (the owner wants moves from and to outside clubs, not only between
EuroLeague clubs). Nothing is built yet. Moves between EuroLeague clubs already follow from `data_cache/player_games_{S}.csv`.

## Recommendation

Use two sources together and let our box scores decide who really arrived and left:

1. **League bios** for the previous club, every season: `https://api-live.euroleague.net/v2/people/{code}/bio`, field `bio`.
   Same API and player codes we already use, so no name matching.
2. **Wikipedia, "List of 20XX–YY EuroLeague transactions"**, 2016-17 to 2026-27, for the next club, dates and contract years.
   Text is CC BY-SA: credit and link it. Fetch all lists in one batched API request; separate ones got HTTP 429.

Show "not known" when neither source has the move. Never guess from a gap.

## Measured

| Question | League bios (random 180 players, 45 per debut era) | Wikipedia lists (2016-17 to 2026-27) |
|---|---|---|
| Arrival is covered | 129 of 166 (78%); 40 of 45 for 2026-27 debuts | 610 of 738 (83%) |
| Departure is covered | 38 of 118 (32%) | 389 of 729 (53%); 71 of 98 for 2026-27 |

- **Bios, arrival** = the text has a line dated to the player's first EuroLeague season here (2007-08 left out), with an
  earlier line before it. **Departure** = a line dated after his last season, or a retirement.
- **Wikipedia, arrival** = 5+ games, no game the season before, club in both seasons, name found anywhere under player
  movements or retirements. **Departure** = the reverse. The club in the row was not compared.
- Text matches, not verified moves. Some misses are not transfers at all (youth players promoted by their own club), so the
  true arrival coverage is probably higher. Before 2016-17 departures rest on bios alone and will be thin.

## Traps

- Bios are hand-written prose in at least two styles: "Moved to Spain for the 2015-16 season, signed by FC Barcelona." and
  "Moved to China, signed with Shanxi Loongs for the 2025-26 season." Also "In January'22 signed by ...".
- Bios have typos ("2081-19", "201314") and go stale after a player leaves ("He's still playing there").
- Club names need an alias list; sponsors change them.
- Wikipedia tables use `rowspan` for dates, and "To a EuroLeague team" / "Leaving a EuroLeague team" are separate tables.

## Other sources

- **EuroCup**, same API (`/v2/competitions/U/seasons/U{S}/people`): answers, and could fill in moves to and from EuroCup
  clubs. Coverage not measured.
- **Wikidata**: has a EuroLeague ID property (P3536, about 8,700 players) and club history (P54). Coverage not measured: the
  query service returned 429.
- **Eurohoops** yearly transfer index: news articles, one page per club. Useful for checking single moves by hand.
- **Proballers**: `robots.txt` shuts out AI crawlers. **RealGM**: blocked our request (403). Not used.
- **Eurobasket.com**: has transfer pages; its terms were not checked.
