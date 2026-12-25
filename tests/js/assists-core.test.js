// Rows and sentences of "Where assists land" (network.html), from one season file.
const test = require('node:test');
const assert = require('node:assert/strict');
const A = require('../../docs/assists-core.js');

// pair = [passer, scorer, rim, corner, above, mid, no shot row, threes]
const FILE = {
  season: 2025, min: 60,
  league: { assisted: [50, 10, 25, 15, 4], baskets: [90, 12, 60, 40, 4], worth: [1.554, 1.23, 1.063, 0.911], exp: 1.227, unassisted: 1.111 },
  names: { a: 'ALPHA, ANN', b: 'BRAVO, BOB', c: 'CHARLIE, CAT', d: 'DELTA, DAN' },
  teams: {
    AAA: { players: { a: 4, b: 5, c: 2 }, pairs: [['a', 'b', 6, 1, 0, 0, 1, 1], ['b', 'a', 0, 0, 3, 2, 0, 3], ['a', 'c', 0, 0, 0, 2, 0, 0]],
      zones: [6, 1, 3, 4, 1], exp: 1.2 },
    BBB: { players: { a: 6, d: 8 }, pairs: [['a', 'd', 9, 0, 0, 1, 0, 0], ['d', 'a', 1, 0, 0, 0, 0, 0]], zones: [10, 0, 0, 1, 0], exp: 1.4 },
  },
  players: { a: { t: ['AAA', 'BBB'], zones: [15, 1, 0, 3, 1], exp: 1.3 }, d: { t: ['BBB'], zones: [1, 0, 0, 0, 0], exp: 1.5 } },
};

test('the season and club of an address; unknown ones fall back', () => {
  const index = { season: 2026, seasons: [2025, 2026] };
  assert.deepEqual(A.parseQuery('?season=2025&team=OLY', index), { season: 2025, team: 'OLY' });
  assert.deepEqual(A.parseQuery('', index), { season: 2026, team: null });
  for (const bad of ['?season=1999', '?season=all', '?season=']) assert.equal(A.parseQuery(bad, index).season, 2026, bad);
  assert.equal(A.url(2025, 'OLY'), 'network.html?season=2025&team=OLY');
  assert.equal(A.url(null, 'OLY'), 'network.html?team=OLY');
  assert.equal(A.url(2025, null), 'network.html?season=2025');
});

test('shares come from the baskets with a spot, counts from all', () => {
  assert.equal(A.total([6, 1, 0, 0, 1]), 8);
  assert.deepEqual(A.shares([6, 1, 0, 1, 2]), [0.75, 0.125, 0, 0.125]);
  assert.deepEqual(A.shares([0, 0, 0, 0, 3]), [null, null, null, null]);
  assert.equal(A.breakdown([6, 1, 0, 2, 1]), '6 rim, 1 corner 3, 2 mid-range, 1 spot unknown');
  assert.equal(A.breakdown([0, 0, 5, 0, 0]), '5 other 3');
});

test("a club's players and pairs: a two-club passer has this club's assists only", () => {
  const club = A.clubData(FILE, 'AAA');
  const a = club.players.find(p => p.id === 'a');
  assert.deepEqual({ name: a.name, given: a.ast_given, received: a.ast_received, gp: a.gp, per: a.ast_per_game, targets: a.unique_targets },
    { name: 'ALPHA, ANN', given: 10, received: 5, gp: 4, per: 2.5, targets: 2 });
  assert.deepEqual(a.zones, [6, 1, 0, 2, 1]);
  assert.equal(club.players[0].id, 'a');
  assert.deepEqual(club.edges[0], { from: 'a', to: 'b', count: 8, fg2: 7, fg3: 1, zones: [6, 1, 0, 0, 1] });
  assert.equal(A.clubData(FILE, 'BBB').players.find(p => p.id === 'a').ast_given, 10);
});

test("a player's expected points: his own line, marked when it covers two clubs, nothing when not listed", () => {
  assert.deepEqual(A.ownExp(FILE, 'a'), { exp: 1.3, clubs: 2 });
  assert.deepEqual(A.ownExp(FILE, 'd'), { exp: 1.5, clubs: 1 });
  assert.equal(A.ownExp(FILE, 'b'), null);
});

test('league tables count a passer over all his clubs; ties have a fixed order', () => {
  assert.deepEqual(A.combos(FILE).map(c => [c.passer_id, c.scorer_id, c.team, c.count, c.fg2, c.fg3, c.per_game]), [
    ['a', 'd', 'BBB', 10, 10, 0, 1], ['a', 'b', 'AAA', 8, 7, 1, 0.8], ['b', 'a', 'AAA', 5, 2, 3, 1], ['a', 'c', 'AAA', 2, 2, 0, 0.2], ['d', 'a', 'BBB', 1, 1, 0, 0.13]]
    .sort((x, y) => y[3] - x[3]));
  const makers = A.playmakers(FILE);
  assert.deepEqual(makers.map(m => [m.player_id, m.team, m.ast, m.per_game, m.unique_targets, m.top_target, m.top_target_id]),
    [['a', 'BBB', 20, 2, 3, 'DELTA, DAN', 'd'], ['b', 'AAA', 5, 1, 1, 'ALPHA, ANN', 'a']]);   // under 5 assists: left out
  const tie = { names: FILE.names, players: {}, teams: { AAA: { players: { a: 1, b: 1, c: 1, d: 1 }, pairs: [['b', 'c', 5, 0, 0, 0, 0, 0], ['a', 'd', 5, 0, 0, 0, 0, 0], ['a', 'c', 5, 0, 0, 0, 0, 0]] } } };
  assert.deepEqual(A.combos(tie).map(c => c.passer_id + c.scorer_id), ['ac', 'ad', 'bc']);
  assert.equal(A.playmakers(tie)[0].top_target_id, 'c');
});

test('card rows: listed players, every club, and the league', () => {
  const players = A.playerRows(FILE);
  assert.deepEqual(players.map(r => [r.id, r.teams, r.ast, r.exp]), [['d', ['BBB'], 1, 1.5], ['a', ['AAA', 'BBB'], 20, 1.3]]);
  assert.equal(players[1].rim, 15 / 19);
  assert.deepEqual(A.teamRows(FILE).map(r => [r.id, r.ast, r.exp, r.mid]), [['BBB', 11, 1.4, 1 / 11], ['AAA', 15, 1.2, 4 / 14]]);
  const league = A.leagueRow(FILE);
  assert.deepEqual([league.ast, league.exp, league.rim], [104, 1.227, 0.5]);
});

test('sorting: either way, a missing value last, ties by assists then id', () => {
  const rows = [{ id: 'x', exp: 1.1, ast: 5 }, { id: 'y', exp: null, ast: 90 }, { id: 'z', exp: 1.3, ast: 5 }, { id: 'w', exp: 1.1, ast: 9 }];
  assert.deepEqual(A.sortRows(rows, 'exp', false).map(r => r.id), ['z', 'w', 'x', 'y']);
  assert.deepEqual(A.sortRows(rows, 'exp', true).map(r => r.id), ['w', 'x', 'z', 'y']);
  assert.equal(rows[0].id, 'x', 'the rows passed in are left alone');
});

test('the sentence, the worth line and the notes', () => {
  assert.equal(A.sentence(FILE, '2025-26', false), 'In 2025-26 an assisted basket came from a spot worth 1.23 points on average; a basket without an assist, 1.11.');
  assert.equal(A.sentence(FILE, '2026-27', true), 'In 2026-27 so far, an assisted basket came from a spot worth 1.23 points on average; a basket without an assist, 1.11.');
  const bare = { league: Object.assign({}, FILE.league, { unassisted: null }) };
  assert.equal(A.sentence(bare, '2025-26', false), 'In 2025-26 an assisted basket came from a spot worth 1.23 points on average.');
  assert.equal(A.sentence({ league: { exp: null } }, '2025-26', false), '');
  assert.equal(A.worthText(FILE), 'Expected points of an assisted basket, by spot: rim 1.55 · corner 3 1.23 · other 3 1.06 · mid-range 0.91');
  assert.equal(A.worthText({ league: { worth: [null, null, null, null] } }), '');
  assert.equal(A.listedText(FILE, false), 'Listed: players with 60 or more assists.');
  assert.equal(A.listedText({ min: 30 }, true), 'Listed: players with 30 or more assists so far. The bar rises to 60 as the season goes on.');
  assert.equal(A.listedText({ min: 60 }, true), 'Listed: players with 60 or more assists.');
});
