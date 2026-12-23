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
  assert.deepEqual(C.parseParams(''), { tab: 'players', season: null, sort: null });
  assert.deepEqual(C.parseParams('?tab=league&season=2012&sort=quality'), { tab: 'league', season: 2012, sort: 'quality' });
  assert.deepEqual(C.parseParams('tab=teams&season=career'), { tab: 'teams', season: 'career', sort: null });
  assert.deepEqual(C.parseParams('?tab=x&season=20x&sort=nope'), { tab: 'players', season: null, sort: null });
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
