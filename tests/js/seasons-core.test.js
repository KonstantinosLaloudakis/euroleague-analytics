const test = require('node:test');
const assert = require('node:assert/strict');
const S = require('../../docs/seasons-core.js');
const { json } = require('./page-harness.js');

const season = s => json('season_pages/' + s + '.json');

test('parseQuery: a 4-digit season, nothing, or something wrong', () => {
  assert.equal(S.parseQuery(''), null);
  assert.equal(S.parseQuery('?season='), null);
  assert.equal(S.parseQuery('?season=2012'), 2012);
  for (const bad of ['2012-13', '12', 'abc', '20123', '<script>', ' 2012x']) assert.ok(Number.isNaN(S.parseQuery('?season=' + encodeURIComponent(bad))), bad);
});

test('addresses', () => {
  assert.equal(S.url(), 'seasons.html');
  assert.equal(S.url(2012), 'seasons.html?season=2012');
  assert.equal(S.seriesUrl(2012, 'qf1'), 'series.html?season=2012&id=qf1');
  assert.equal(S.replayUrl(2012, 253), 'replay.html?season=2012&game=253');
});

test('the format in one line', () => {
  const want = {
    2007: '24 teams, 3 groups, Top 16, best-of-three quarterfinals, Final Four',
    2012: '24 teams, 4 groups, Top 16, best-of-five quarterfinals, Final Four',
    2016: '16 teams, one table, best-of-five quarterfinals, Final Four',
    2019: '18 teams, one table',
    2023: '18 teams, one table, play-in, best-of-five quarterfinals, Final Four',
    2025: '20 teams, one table, play-in, best-of-five quarterfinals, Final Four',
  };
  for (const [s, line] of Object.entries(want)) assert.equal(S.formatLine(season(s).format), line, s);
  assert.equal(S.formatLine({ teams: null, groups: 0, top16: false, playin: false, qf: null, final_four: false }), '');
  assert.equal(S.formatLine({ teams: 20, groups: 1, top16: false, playin: true, qf: null, final_four: false }), '20 teams, one table, play-in');
});

test('overtime of the final', () => {
  assert.deepEqual([0, 1, 2].map(S.otText), ['', 'after overtime', 'after 2 overtimes']);
});

test('playoffs: rounds in order, winner marked, series and replay addresses', () => {
  const groups = S.playoffRounds(2023, season(2023).series);
  assert.deepEqual(groups.map(g => g.title), ['Play-in', 'Quarterfinals', 'Semifinals', 'Third place', 'Final']);
  const pi = groups[0].lines[0], qf = groups[1].lines[0], final = groups[4].lines[0];
  assert.equal(pi.series, null);
  assert.equal(pi.replay, 'replay.html?season=2023&game=307');
  assert.deepEqual(pi.sides.map(x => [x.code, x.score, x.won]), [['TEL', 113, true], ['BAS', 85, false]]);
  assert.equal(qf.series, 'series.html?season=2023&id=qf1');
  assert.equal(qf.replay, null);
  assert.equal(qf.note, 'Best of 5');
  assert.equal(final.title, 'Final');
  assert.equal(final.series, 'series.html?season=2023&id=final');
});

test('a series still going on has no winner and says so', () => {
  const line = { id: 'qf1', round: 'qf', label: 'Quarterfinal 1', home: 'OLY', away: 'MAD', score: [2, 1], winner: null, best_of: 5, gamecode: null, replay: false };
  const [g] = S.playoffRounds(2012, [line]);
  assert.deepEqual(g.lines[0].sides.map(x => x.won), [false, false]);
  assert.equal(g.lines[0].note, 'Best of 5, not over');
});

test('standings: a heading only where there is more than one table', () => {
  const titles = s => S.standingsBlocks(season(s).standings).map(b => b.title);
  assert.deepEqual(titles(2016), [null]);
  assert.deepEqual(titles(2007), ['Group A', 'Group B', 'Group C', 'Top 16, group D', 'Top 16, group E', 'Top 16, group F', 'Top 16, group G']);
  assert.deepEqual(S.standingsBlocks({ RS: [], TS: [] }), []);
});

test('finish column: only when it tells teams apart', () => {
  assert.equal(S.showFinish([{ finish: 'playing' }, { finish: 'playing' }]), false);
  assert.equal(S.showFinish([{ finish: 'stopped' }]), false);
  assert.equal(S.showFinish([{ finish: 'playing' }, { finish: 'ff' }]), true);
});

test('a penalty: the official record and the one as played', () => {
  assert.equal(S.penaltyNote({ w: 9, l: 23, penalty: 2 }, 'Panathinaikos'),
    'The league later took two wins off Panathinaikos for breaching its financial rules: officially 9–23. The record as played was 11–23.');
});

test('rating bars: from a shared zero, to the side of the sign, in proportion', () => {
  const bars = S.ratingBars([{ rating: 6 }, { rating: 0 }, { rating: -3 }]);
  const zero = 100 * 3 / 9;
  assert.ok(Math.abs(bars.zero - zero) < 1e-9);
  assert.ok(Math.abs(bars.rows[0].left - zero) < 1e-9 && Math.abs(bars.rows[0].width - 100 * 6 / 9) < 1e-9);
  assert.equal(bars.rows[1].width, 0);
  assert.ok(Math.abs(bars.rows[2].left) < 1e-9 && Math.abs(bars.rows[2].width - zero) < 1e-9);
  assert.deepEqual(bars.rows.map(r => r.side), ['up', 'up', 'down']);
  assert.equal(S.ratingBars([{ rating: 0 }]).rows[0].width, 0);
  assert.deepEqual(S.ratingBars([]).rows, []);
});

test('leader tabs: a list that is empty has no tab', () => {
  const l = season(2012).leaders;
  assert.deepEqual(S.leaderTabs(l).map(t => t[0]), ['pts', 'reb', 'ast', 'stl', 'blk', 'pir', 'impact']);
  assert.ok(!S.leaderTabs(Object.assign({}, l, { impact: [] })).some(t => t[0] === 'impact'));
  assert.equal(S.leaderValue('pts', 18), '18.0');
  assert.equal(S.leaderValue('impact', 4.5), '+4.5');
});

test('who qualifies, with the number', () => {
  assert.equal(S.qualification(13, 'done'), 'Players with at least 13 games (half of the most any club played).');
  assert.equal(S.qualification(1, 'playing'), 'Players with at least 1 game (half of the most any club has played so far).');
});

test('trends: the change in words; a number that is missing is left out', () => {
  const t = { pace: { v: 70.2, prev: 71.01, diff: -0.8 }, pts: { v: 75, prev: 75, diff: 0 }, fg3_rate: { v: 34.5, prev: 32.8, diff: 1.7 } };
  assert.deepEqual(S.trendTiles(t, 2012).map(x => [x.value, x.change]), [
    ['70.2', 'down 0.8 from 2011-12'], ['75.0', 'the same as in 2011-12'], ['34.5%', 'up 1.7 points from 2011-12']]);
  const gaps = { pace: { v: null, prev: null, diff: null }, pts: { v: 75, prev: null, diff: null }, fg3_rate: { v: null, prev: 30, diff: null } };
  assert.deepEqual(S.trendTiles(gaps, 2007).map(x => [x.key, x.change]), [['pts', '']]);
});

/* this season's pace and points come from pace.json, which is newer than the season's file */
const league = () => json('current/pace.json').league;
const oneDecimal = v => Number(v.toFixed(1));
const gaps = () => ({ v: null, prev: null, diff: null });
const empty = () => ({ pace: gaps(), pts: gaps(), fg3_rate: { v: 34.5, prev: 32.8, diff: 1.7 } });

test('liveTrend: on the same pace.json it gives what Python wrote for every completed season', () => {
  // where pace.json has the season and the one before: earlier points a game come from the box scores
  const covered = new Set(league().map(r => r.season));
  const rows = json('season_pages/index.json').seasons.filter(r => r.status !== 'playing' && covered.has(r.season - 1));
  assert.ok(rows.length > 0);
  for (const r of rows) {
    const t = season(r.season).trend;
    assert.deepEqual(S.liveTrend(Object.assign({}, t, { pace: gaps(), pts: gaps() }), r.season, league()), t, String(r.season));
  }
});

test('liveTrend: the latest season takes the numbers of pace.json, however old its own are', () => {
  const s = json('season_pages/index.json').season, t = season(s).trend, rows = league();
  const got = S.liveTrend(t, s, rows);
  for (const [key, field] of [['pace', 'pace'], ['pts', 'pts_per_game']]) {
    const [v, prev] = [s, s - 1].map(y => rows.find(r => r.season === y)[field]);
    assert.deepEqual(got[key], { v, prev, diff: oneDecimal(oneDecimal(v) - oneDecimal(prev)) }, key);
  }
  assert.deepEqual(got.fg3_rate, t.fg3_rate);
});

test('liveTrend: the difference is between the numbers as shown, rounded as seasons.trend does', () => {
  // the expected values are those of seasons.trend
  for (const [v, prev, diff] of [[70.25, 70.15, 0.1], [72.05, 71.95, 0], [80, 80.04, 0], [0.15, 0.25, -0.2], [73.78, 75.37, -1.6]]) {
    const got = S.liveTrend(empty(), 1, [{ season: 1, pace: v, pts_per_game: v }, { season: 0, pace: prev, pts_per_game: prev }]);
    assert.ok(Object.is(got.pace.diff, diff), v + ' ' + prev + ' ' + got.pace.diff);
    assert.deepEqual(got.pts, got.pace);
  }
});

test('liveTrend: without a usable number the given values stay; a season before is not needed', () => {
  const t = { pace: { v: 70, prev: 69, diff: 1 }, pts: { v: 80, prev: 79, diff: 1 }, fg3_rate: { v: 34.5, prev: 32.8, diff: 1.7 } };
  for (const bad of [null, undefined, {}, 'x', [], [null], [{ season: 2011, pace: 71, pts_per_game: 81 }],
    [{ season: 2012, pace: null, pts_per_game: 'x' }, { season: 2011, pace: 71, pts_per_game: 81 }]]) {
    assert.deepEqual(S.liveTrend(t, 2012, bad), t, JSON.stringify(bad));
  }
  assert.deepEqual(S.liveTrend(t, 2012, [{ season: 2012, pace: 71, pts_per_game: null }]),
    { pace: { v: 71, prev: null, diff: null }, pts: t.pts, fg3_rate: t.fg3_rate });
});

test('liveTrend: nothing given to it is changed', () => {
  const t = empty(), rows = league(), before = JSON.stringify([t, rows]);
  const got = S.liveTrend(t, json('season_pages/index.json').season, rows);
  assert.notStrictEqual(got, t);
  assert.ok(got.pace.v != null);
  assert.equal(JSON.stringify([t, rows]), before);
});
