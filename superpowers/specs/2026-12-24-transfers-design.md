# Transfers: design

Status: approved by the owner on 2026-12-24. Chosen by the owner: the topic, moves from and to clubs outside the EuroLeague, and
option B (the record, plus how each signing turned out). Everything marked *(call)* was decided by the builder and can be
changed.

## Why

A reference site should answer "who did this club sign, and where did they come from?". No page does. We also already project
every returning player, so we can say what no list of transfers says: how the signing turned out.

**Goals:** each club's arrivals and departures every season since 2008-09, outside clubs included; each signing's projection
beside what the player did; one honest answer to "what happens to players who move?".
**Not goals:** fees, contracts, salaries, rumours, agents, coaches' moves, grades or a ranking of clubs.
**It fails if** it shows a move that never happened, hides that a club is unknown, or reads as a verdict on a club or player.

## What was measured (2026-12-24)

| Source | Gives | Coverage |
|---|---|---|
| Our box scores | who played for which club, moves between EuroLeague clubs | all seasons since 2007-08 |
| League roster feed (`/v2/competitions/E/seasons/E{S}/people`) | previous club (`lastTeam`), registrations | previous club: about 100% since 2016-17, almost none before |
| The same for the EuroCup (`U{S}`) | the club a player was registered with the season before or after | every season |
| Player bios (`/v2/people/{code}/bio`) | dated list of clubs, in near-fixed sentences | with EuroCup, 90 of 110 older arrivals |
| Wikipedia, "List of 20XX-YY EuroLeague transactions" | next club, date | 2016-17 on |

- **Next club known** (bio, EuroCup or a surname match on Wikipedia, so slightly generous): 49 of 65 departures before
  2016-17 and 52 of 65 since.
- **The sources can be wrong.** Against the bios the roster feed named the same previous club in roughly 33 of 40 cases. The
  rest were parsing slips, loans, or real errors (Hayes-Davis 2019, Bako 2022).
- **Many "newcomers" never moved.** Of 2,093 first-timers and returners with 5+ games, 741 were at a club that had not been
  in the EuroLeague the season before, and 354 had been in the EuroCup with that same club.
- **Some never left.** 45 players were registered with the same club the next season but did not play.
- **After a move** (PIR against projection, regulars, 2012-13 to 2025-26): movers -0.28 (603 seasons), stayers +0.19 (1,211),
  back after a season or more away +0.17 (215). Typical miss 3.0, 2.4 and 2.8.

## What counts as a move

- **Arrival:** played for the club this season, and was neither in its games nor on its EuroLeague or EuroCup roster the
  season before. **Departure:** the first season he is no longer on the club's roster, if he had played for it. A
  player who was registered for a year without playing leaves the season after that.
- **Already there:** when the club itself is new to the EuroLeague, a player is an arrival only if a source names a different
  previous club. Otherwise he goes under "already at the club", or "not known" when no source says either way. The same for a
  player from the club's own youth or second team: "from the club's own ranks".
- A club that dropped out has no season to show, so a last block, "Clubs that left the EuroLeague", says where its players
  went.
- **During the season:** a player with two EuroLeague clubs in one season leaves the first and joins the second in that same
  season, both marked "during the season" (box scores). Other signings are marked so only when a source dates them. With no
  date and a first game after the club had already played eight, the timing is unknown *(call)*: listed without a mark, and
  left out of the results tab, since he may have been signed late or just injured.
- Players who never played a EuroLeague game that season are not listed *(call)*. Under 5 games: folded behind "and 4 more".
- **Next club** = the first club after leaving. When the first known one is from a later season it says so ("2021-22:
  Bilbao"). Retirements are shown as such.

## Which source wins

The previous club is the last one before he arrived, the next club the first one after he left.

1. Our box scores decide every move between EuroLeague clubs, unless a source dates another club in between: then "via" it.
2. Otherwise the club two sources agree on (EuroCup roster, roster feed, bio, Wikipedia).
3. Otherwise a club that a source dates closer to the move than the EuroCup spell; then the EuroCup club; then the roster feed
   for a previous club, Wikipedia then the bio for a next club.
4. A reviewed list of corrections, each with a source, overrides everything. The build prints disagreements since 2016-17 to
   review; the largest names among them are checked by hand before launch *(call)*.

No source: "not known". Never guessed from a gap.

Outside clubs have no code of ours. One reviewed table gives each a plain name and its variants ("BESIKTAS SOMPO JAPAN",
"Besiktas JK Istanbul"), so the same club is always spelled the same way and sources can be compared. A name not in the table
is shown tidied up, and printed for review. NBA and G League teams keep their names.

## How it turned out

- **Per signing:** projected PIR, what he averaged for that club, and the difference, for players with a projection and 10+
  games at 10+ minutes for the club (the rules of the Projections page). Each season is projected only from earlier ones, so
  this starts in 2012-13. Players without a recent regular EuroLeague season show their numbers and no projection.
- Summer signings only; a mid-season arrival shows his numbers for that club and no comparison *(call)*. A season with two
  EuroLeague clubs is in none of the three groups below, so the figures above will shift a little.
- **Surprises:** the ten furthest above and below their projection, finished seasons only.
- **What happens after a move:** movers, stayers and returners against projection, and how far off projections usually are.
  The text says the gap is small and that we don't know why players moved. Nothing is called a good or bad signing.
- **This season:** "so far", from 10 games on, and never in the surprises.

## What the visitor sees

`transfers.html`, in the Teams menu. Two tabs; `?season=`, `?team=` and `?view=results` make each view linkable.

    Transfers        [Moves] [How they turned out]        Season [2025-26 v]  Club [All v]
    Panathinaikos
    IN   T.J. Shorts      from Paris           projected 19.0 PIR   got 7.9    -11.1
         (newcomer)       from Reyer Venezia   8.4 PTS  3.1 REB     no projection
    OUT  (player)         to Dubai  ·  (player) to Alvark Tokyo  ·  (player) not known
    Already at the club: ...

On existing pages: **Clubs** (a team-season gets an "In and out" card), **Careers** (one line of his moves into, within and out of
the EuroLeague), and links from **Projections** and **Seasons**. A page without the data shows nothing extra and works as before.
Phones: two lines a player, no sideways scroll. Wikipedia is credited and linked on the page and in About (CC BY-SA).

## Approaches considered

1. **EuroLeague-to-EuroLeague moves only.** No new source, but the owner wants the outside clubs, and most arrivals are from there.
2. **A hand-kept list, as for awards.** Reliable, but thousands of moves.
3. **Several sources read by a script, combined by fixed rules, with a short reviewed list of corrections (chosen).** Cost: some
   wrong or missing clubs remain, so the page says where its information comes from.

## How it is built

- `fetch_transfers.py` (Phase 1): current-season EuroLeague and EuroCup rosters and the current Wikipedia list once a run; bios
  only for players who arrived or left, refetched now and then. Past seasons are fetched once and committed. Only the facts are
  stored (player, club, season, date, link), not the bios' text. A failed or refused request keeps the old file and exits 0.
- `transfer_clubs.py` (outside clubs and variants), `transfers.py` (rules and corrections), `build_transfers.py` (Phase 2, after
  `build_projections.py`), `docs/data/transfers/{S}.json`, `index.json` and `results.json`, plus what Careers needs.
- Files change only when their bytes do. A finished season without its data stops the build with nothing written; trouble with the
  current season warns and keeps the old files.
- Projections come from `projections.py` itself, so the two pages can never disagree.
- About, `CLAUDE.md` (files, rollover steps) and `feature-ideas.md` are updated.

## Tests

Rules: arrival, departure, new club, own ranks, registered but not playing, two clubs in one season, two-of-three vote, corrections.
Parsers: real sentences and table rows, including shared dates and typos. Names: every variant maps to one club, and an outside
club never hides a EuroLeague one. Data: every EuroLeague-to-EuroLeague move appears as one departure and one arrival. Page: unit tests, then phone and desktop checks.

**Check before launch, by the builder:** 60 random moves (30 in, 30 out, all periods) against a club announcement or news report
that is not one of our sources. More than three wrong clubs: find the cause, fix it, and check 60 new ones. Moves with no
independent report are counted separately, and the result is written in About.

## Left to the builder

JSON layout, card styling (reuse `club-ui.css`), exact wording, how often bios are refetched, the order of clubs on the page.
