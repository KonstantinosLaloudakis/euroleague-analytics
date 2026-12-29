const test = require('node:test');
const assert = require('node:assert/strict');
const C = require('../../docs/shotquality-core.js');

test('fmtSigned uses a real minus and drops the sign on zero', () => {
  assert.equal(C.fmtSigned(0.0612, 2), '+0.06');
  assert.equal(C.fmtSigned(-0.0612, 2), '−0.06');
  assert.equal(C.fmtSigned(-0.001, 2), '0.00');
  assert.equal(C.fmtSigned(null, 2), '—');
  assert.equal(C.fmtSigned(undefined, 1), '—');
});

test('fmtFixed', () => {
  assert.equal(C.fmtFixed(1.0456, 2), '1.05');
  assert.equal(C.fmtFixed(null, 2), '—');
});

test('sortRows is stable, nulls last in both directions', () => {
  const rows = [{ n: 'a', v: 1 }, { n: 'b', v: null }, { n: 'c', v: 1 }, { n: 'd', v: 3 }];
  assert.deepEqual(C.sortRows(rows, 'v', 'desc').map(r => r.n), ['d', 'a', 'c', 'b']);
  assert.deepEqual(C.sortRows(rows, 'v', 'asc').map(r => r.n), ['a', 'c', 'd', 'b']);
});

test('parseParams defaults and validation', () => {
  assert.deepEqual(C.parseParams(''), { tab: 'players', season: null, sort: null, from: null });
  assert.deepEqual(C.parseParams('?tab=league&season=2012&sort=quality'), { tab: 'league', season: 2012, sort: 'quality', from: null });
  assert.deepEqual(C.parseParams('tab=teams&season=career'), { tab: 'teams', season: 'career', sort: null, from: null });
  assert.deepEqual(C.parseParams('?tab=x&season=20x&sort=nope'), { tab: 'players', season: null, sort: null, from: null });
});

test('playerRows keeps qualifiers only and sorts', () => {
  const file = { players: [
    { code: 'a', q: false, making: 0.5, fga: 10 },
    { code: 'b', q: true, making: 0.1, fga: 300 },
    { code: 'c', q: true, making: 0.2, fga: 200 },
  ] };
  assert.deepEqual(C.playerRows(file, 'making').map(r => r.code), ['c', 'b']);
  assert.deepEqual(C.playerRows(file, 'fga').map(r => r.code), ['b', 'c']);
  assert.deepEqual(C.playerRows(file, 'bogus').map(r => r.code), ['c', 'b']);
  assert.deepEqual(C.playerRows(null, 'making'), []);
});

test('careerFile marks every career row as a qualifier', () => {
  const rows = C.playerRows(C.careerFile({ career: [{ code: 'a', making: 0.1 }, { code: 'b', making: 0.3 }] }), 'making');
  assert.deepEqual(rows.map(r => r.code), ['b', 'a']);
});

test('teamRows skips a missing side and orders defence best (lowest) first', () => {
  const file = { teams: [
    { code: 'AAA', off: { making: 0.1 }, def: { making: 0.05 } },
    { code: 'BBB', off: null, def: { making: -0.04 } },
    { code: 'CCC', off: { making: 0.3 }, def: null },
  ] };
  assert.deepEqual(C.teamRows(file, 'off').map(r => r.code), ['CCC', 'AAA']);
  assert.deepEqual(C.teamRows(file, 'def').map(r => r.code), ['BBB', 'AAA']);
  assert.deepEqual(C.teamRows({}, 'off'), []);
});

test('trendSeries maps seasons and skips nulls', () => {
  const idx = { league: [{ season: 2007, three_share: 0.35 }, { season: 2008, three_share: null }, { season: 2009, three_share: 0.36 }] };
  assert.deepEqual(C.trendSeries(idx, 'three_share'), [{ s: 2007, v: 0.35 }, { s: 2009, v: 0.36 }]);
});

test('tickSeasons keeps the newest season and drops a tick closer than a step to it', () => {
  assert.deepEqual(C.tickSeasons(2007, 2026, 2), [2007, 2009, 2011, 2013, 2015, 2017, 2019, 2021, 2023, 2026]);
  assert.deepEqual(C.tickSeasons(2007, 2026, 6), [2007, 2013, 2019, 2026]);
  assert.deepEqual(C.tickSeasons(2007, 2025, 6), [2007, 2013, 2019, 2025]);
  assert.deepEqual(C.tickSeasons(2020, 2020, 2), [2020]);
});

test('defaultSort is points above expected for the career list, shot-making for seasons', () => {
  assert.equal(C.defaultSort('career'), 'pae');
  assert.equal(C.defaultSort(2025), 'making');
});

test('games tab is in the tab list and URL', () => {
  assert.deepEqual(C.TABS, ['players', 'teams', 'games', 'luck', 'league']);
  assert.equal(C.parseParams('?tab=luck').tab, 'luck');
  assert.equal(C.parseParams('?tab=games&season=all').tab, 'games');
  assert.equal(C.parseParams('?tab=games&season=all').season, 'all');
});

test('standingsRows sorts by W - xW descending, ranks and handles an empty file', () => {
  const file = { standings: [
    { team: 'A', gp: 3, w: 2, xw: 1.5, diff: 0.5, margin: 1, xmargin: 0 },
    { team: 'B', gp: 3, w: 3, xw: 1.0, diff: 2.0, margin: 5, xmargin: -2 },
    { team: 'C', gp: 3, w: 0, xw: 1.0, diff: -1.0, margin: -5, xmargin: 2 },
  ] };
  assert.deepEqual(C.standingsRows(file).map(r => r.team), ['B', 'A', 'C']);
  assert.deepEqual(C.standingsRows(file, 'xw').map(r => r.team), ['A', 'B', 'C']);
  assert.deepEqual(C.standingsRows(null), []);
  assert.deepEqual(C.standingsRows({ standings: [] }), []);
});

test('stealRows filters by phase: regular = RS+TS, playoffs = PI+PO+FF', () => {
  const list = ['RS', 'TS', 'PI', 'PO', 'FF'].map(p => ({ phase: p }));
  assert.equal(C.stealRows(list, 'all').length, 5);
  assert.deepEqual(C.stealRows(list, 'regular').map(r => r.phase), ['RS', 'TS']);
  assert.deepEqual(C.stealRows(list, 'playoffs').map(r => r.phase), ['PI', 'PO', 'FF']);
  assert.deepEqual(C.stealRows(null, 'all'), []);
});

test('phaseLabel', () => {
  assert.equal(C.phaseLabel({ phase: 'RS', round: 5 }), 'Round 5');
  assert.equal(C.phaseLabel({ phase: 'TS', round: 2 }), 'Top 16, round 2');
  assert.equal(C.phaseLabel({ phase: 'FF', round: 1 }), 'Final Four');
});

test('luckRows ranks by margin and adjusted margin, luckiest first', () => {
  const rows = C.luckRows({ threes: [
    { team: 'A', luck: -2, margin: 5, adj: 6 }, { team: 'B', luck: 4, margin: 7, adj: 5 }] });
  assert.deepEqual(rows.map(r => [r.team, r.rank, r.adjRank]), [['B', 1, 2], ['A', 2, 1]]);
  assert.deepEqual(C.luckRows({}), []);
  assert.deepEqual(C.luckRows(null), []);
});

test('luckReason names the bigger part', () => {
  assert.equal(C.luckReason({ own: 0.4, opp: 5, p3: 36.6, opp_p3: 30.7 }), 'opponents made 30.7% of their threes');
  assert.equal(C.luckReason({ own: -3, opp: 1, p3: 31, opp_p3: 35 }), 'they made 31.0% of their threes');
  assert.equal(C.luckReason({ own: 0, opp: 1, p3: 31, opp_p3: null }), '');
});

const CLOCK_FILE = { situations: ['buzzer', 'steal', 'late', 'other'], zones: ['rim', 'mid', 'three'], seasons: {
  2024: { rows: { buzzer: { rim: [100, 40, 50], mid: [0, 0, 0], three: [0, 0, 0] }, steal: { rim: [100, 70, 60], mid: [0, 0, 0], three: [0, 0, 0] },
    late: { rim: [50, 50, 10], mid: [0, 0, 0], three: [0, 0, 0] }, other: { rim: [200, 120, 100], mid: [0, 0, 0], three: [0, 0, 0] } } },
  2025: { rows: { buzzer: { rim: [0, 0, 0], mid: [0, 0, 0], three: [200, 40, 60] }, steal: { rim: [100, 60, 60], mid: [0, 0, 0], three: [0, 0, 0] },
    late: { rim: [0, 0, 0], mid: [0, 0, 0], three: [0, 0, 0] }, other: { rim: [0, 0, 0], mid: [0, 0, 0], three: [0, 0, 0] } } } } };

test('clockRows sums seasons and zones, biggest boost first, everything else last', () => {
  const rows = C.clockRows(CLOCK_FILE, 'all', 'all');
  assert.deepEqual(rows.map(r => [r.key, r.n, r.diff]), [['steal', 200, 5], ['buzzer', 300, -10], ['late', 50, null], ['other', 200, 10]]);
  assert.equal(rows[0].fg, 65);
  assert.equal(rows[0].exp, 60);
  assert.equal(rows[1].lead, 'At the buzzer');
  assert.equal(rows.reduce((a, r) => a + r.share, 0).toFixed(6), '100.000000');
});

test('clockRows by season and zone, and with nothing to show', () => {
  assert.deepEqual(C.clockRows(CLOCK_FILE, '2025', 'three').map(r => [r.key, r.n, r.diff]).filter(r => r[1]), [['buzzer', 200, -10]]);
  assert.deepEqual(C.clockRows(CLOCK_FILE, '1999', 'all').map(r => r.n), [0, 0, 0, 0]);
  assert.deepEqual(C.clockRows(null, 'all', 'all'), []);
});

// ── Beyond chance ───────────────────────────────────────────────────────────
// var 25 over 100 shots: the luck range is ±0.098 points a shot, ±9.8 points in total.
const shooter = (above, beyond) => Object.assign({ fga: 100, pts: 100 + above, xpts: 100, var: 25 }, beyond ? { beyond: true } : {});
const listOf = (inside, outside, marked) => [
  ...Array(inside).fill(shooter(1)), ...Array(outside - marked).fill(shooter(-12)), ...Array(marked).fill(shooter(30, true))];
const say = (inside, outside, marked, career) => C.chanceSentence(listOf(inside, outside, marked), 1.96, career);

test('luckRange per shot, none for a row without var', () => {
  assert.equal(C.luckRange(shooter(0), 1.96).toFixed(3), '0.098');
  assert.equal(C.luckRange({ fga: 100 }, 1.96), null);
  assert.equal(C.luckRange(shooter(0), undefined), null);
});

test('chanceSentence: many outside, one, several and none marked', () => {
  assert.equal(say(127, 26, 1), '26 of 153 players are outside their luck range. About 8 would be by luck alone, so only the clearest case, 1 player, is marked Beyond chance.');
  assert.equal(say(97, 69, 51, true), 'Over whole careers, 69 of 166 players are outside their luck range. About 8 would be by luck alone, so only the 51 clearest cases are marked Beyond chance.');
  assert.equal(say(82, 16, 0), '16 of 98 players are outside their luck range. About 5 would be by luck alone, so no one is marked Beyond chance.');
});

test('chanceSentence: small lists', () => {
  assert.equal(say(20, 0, 0), 'All 20 players are within their luck range, so no one is marked Beyond chance.');
  assert.equal(say(0, 1, 0), 'The only player listed is outside their luck range. Luck alone would put about 1 player in 20 there, so no one is marked Beyond chance.');
  assert.equal(say(1, 0, 0), 'The only player listed is within their luck range, so no one is marked Beyond chance.');
  assert.equal(say(4, 1, 1), '1 of 5 players is outside their luck range. Luck alone would put about 1 player in 20 there. This one is clear enough to be marked Beyond chance.');
  assert.equal(say(30, 3, 3), '3 of 33 players are outside their luck range. About 2 would be by luck alone. All 3 are clear enough to be marked Beyond chance.');
});

test('chanceSentence: luck alone would put more outside than there are, as many, or fewer', () => {
  // 100 players: about 5 would be outside by luck alone
  assert.equal(say(96, 4, 0), '4 of 100 players are outside their luck range. Luck alone would put about 5 there, so no one is marked Beyond chance.');
  assert.equal(say(95, 5, 0), '5 of 100 players are outside their luck range. About 5 would be by luck alone, so no one is marked Beyond chance.');
  assert.equal(say(94, 6, 0), '6 of 100 players are outside their luck range. About 5 would be by luck alone, so no one is marked Beyond chance.');
  assert.equal(say(96, 4, 1, true), 'Over whole careers, 4 of 100 players are outside their luck range. Luck alone would put about 5 there, so only the clearest case, 1 player, is marked Beyond chance.');
});

test('chanceSentence is empty for no players or a file without var', () => {
  assert.equal(C.chanceSentence([], 1.96), '');
  assert.equal(C.chanceSentence([{ fga: 100, pts: 120, xpts: 100 }], 1.96), '');
});

test('fadeSentence says how much of a hot season was kept', () => {
  const kept = (now, next) => C.fadeSentence({ n: 96, now, next });
  const says = share => 'After a season above their range, players kept ' + share + ' of that shot-making in the next one.';
  [[0.1, 'about half'], [-0.01, 'none'], [0.01, 'almost none'], [0.05, 'about a quarter'], [0.066, 'about a third'],
    [0.13, 'about two thirds'], [0.15, 'about three quarters'], [0.19, 'almost all'], [0.25, 'all']]
    .forEach(([next, share]) => assert.equal(kept(0.2, next), says(share)));
  assert.equal(C.fadeSentence({ n: 0, now: null, next: null }), '');
  assert.equal(C.fadeSentence(undefined), '');
});

test('careerShotLine says beyond chance only for players marked', () => {
  const s = { making: -0.064, pae: -204.3, rank: 160, quality: 1.052 };
  assert.equal(C.careerShotLine(s), 'Shot-making −0.06 pts/shot · −204 points above expected (#160 since 2007-08) · shot quality 1.05 xPTS/shot');
  assert.equal(C.careerShotLine(Object.assign({ beyond: true }, s)), 'Shot-making −0.06 pts/shot · −204 points above expected (#160 since 2007-08) · beyond chance · shot quality 1.05 xPTS/shot');
  assert.equal(C.careerShotLine({ making: 0.01, pae: 2, rank: null, quality: 1 }), 'Shot-making +0.01 pts/shot · +2 points above expected · shot quality 1.00 xPTS/shot');
});

// ── Leaders by shot zone ────────────────────────────────────────────────────
// The league made 400 of 1,000 from the corner: A 30 of 50, B 10 of 30, C 9 of 10 (under the minimum of 25), D none.
const ZONE_FILE = { season: 2025, min: { close: 60, long: 30, corner: 25, other: 60 },
  league: { close: [100, 60], long: [100, 40], corner: [1000, 400], other: [1000, 350] },
  players: [{ code: 'A', name: 'ONE, AL', teams: ['OLY'], corner: [50, 30] }, { code: 'B', name: 'TWO, BO', teams: ['PAN'], corner: [30, 10] },
    { code: 'C', name: 'SIX, CY', teams: ['BAR'], corner: [10, 9] }, { code: 'D', name: 'TEN, DI', teams: ['BAR'], close: [80, 40] }],
  beyond: { close: [], long: [], corner: ['A'], other: [] } };

test('zoneRows: the listed only, against the league, with what chance needs', () => {
  const rows = C.zoneRows(ZONE_FILE, 'corner', 'made');
  assert.deepEqual(rows.map(r => r.code), ['A', 'B']);
  assert.deepEqual([rows[0].name, rows[0].teams, rows[0].fga, rows[0].made, rows[0].pts], ['ONE, AL', ['OLY'], 50, 30, 30]);
  assert.equal(rows[0].fg, 60);
  assert.equal(rows[0].diff.toFixed(6), '20.000000');
  assert.equal(rows[0].xpts, 20);
  assert.equal(rows[0].var, 12);
  assert.equal(rows[0].beyond, true);
  assert.equal(rows[1].beyond, false);
  assert.equal((100 * C.luckRange(rows[0], 1.96)).toFixed(1), '13.6');
});

test('zoneRows sorts by the chosen column, ties in the file\'s order', () => {
  const file = Object.assign({}, ZONE_FILE, { players: [{ code: 'x', corner: [100, 30] }, { code: 'y', corner: [50, 30] }, { code: 'z', corner: [200, 40] }] });
  assert.deepEqual(C.zoneRows(file, 'corner', 'made').map(r => r.code), ['z', 'x', 'y']);
  assert.deepEqual(C.zoneRows(file, 'corner', 'fg').map(r => r.code), ['y', 'x', 'z']);
  assert.deepEqual(C.zoneRows(file, 'corner', 'diff').map(r => r.code), ['y', 'x', 'z']);
});

test('zoneRows of a file without the zone, or no file, is empty', () => {
  assert.deepEqual(C.zoneRows({ min: { corner: 25 }, league: {}, players: ZONE_FILE.players, beyond: {} }, 'corner', 'made'), []);
  assert.deepEqual(C.zoneRows(null, 'corner', 'made'), []);
  assert.deepEqual(C.zoneCareerRows(null, 'corner', 'diff'), []);
  assert.deepEqual(C.zoneCareerRows({ lists: {} }, 'corner', 'diff'), []);
});

test('zoneCareerRows uses the stored expected makes', () => {
  const rows = C.zoneCareerRows({ lists: { other: [{ code: 'A', name: 'ONE, AL', first: 2012, last: 2025, fga: 300, made: 100, exp: 130, var: 73 }] } }, 'other', 'diff');
  assert.deepEqual([rows[0].first, rows[0].last, rows[0].pts, rows[0].xpts, rows[0].var, rows[0].beyond], [2012, 2025, 100, 130, 73, false]);
  assert.equal(rows[0].fg.toFixed(1), '33.3');
  assert.equal(rows[0].diff.toFixed(1), '-10.0');
});

test('zoneSort: made in a season, diff in careers, a valid choice wins', () => {
  assert.equal(C.zoneSort(null, false), 'made');
  assert.equal(C.zoneSort(null, true), 'diff');
  assert.equal(C.zoneSort('making', true), 'diff');
  assert.equal(C.zoneSort('fg', false), 'fg');
  assert.equal(C.zoneSort('made', true), 'made');
});

test('parseParams from', () => {
  assert.equal(C.parseParams('?from=corner').from, 'corner');
  assert.equal(C.parseParams('?from=xyz').from, null);
  assert.equal(C.parseParams('?from=corner&sort=making').sort, null);
  assert.equal(C.parseParams('?from=corner&sort=fg').sort, 'fg');
  assert.equal(C.parseParams('?sort=fg').sort, null);
});

test('zoneFade', () => {
  assert.equal(C.zoneFade({ now: 0.112, next: 0.04, n: 49 }),
    'Of a season\'s five most accurate, those listed again the next season went from 11.2 points above the league to 4.0 on average.');
  assert.equal(C.zoneFade({ now: null, next: null, n: 0 }), '');
  assert.equal(C.zoneFade(undefined), '');
});
