process.env.TZ = 'America/Los_Angeles';    // dates must not slip to the day before
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const S = require('../../docs/series-core.js');

const read = f => JSON.parse(fs.readFileSync(path.join(__dirname, '../../docs/data', f), 'utf8'));
const NAMES = { AAA: 'Alpha', BBB: 'Beta', CCC: 'Gamma', DDD: 'Delta' };
const nameOf = c => NAMES[c] || c;
const seed = (team, n) => (team ? { team, seed: n === undefined ? null : n } : null);
const game = (n, home, hs, away, as, date, gamecode) => ({
  game_num: n, status: 'completed', date, home, away, home_score: hs, away_score: as, winner: hs > as ? home : away, gamecode,
});

function series(id, round, a, b, o) {
  return Object.assign({
    id, round, label: id, format: round === 'qf' ? 'best_of_5' : 'single_game', high_seed: a, low_seed: b, status: 'not_started',
    wins: { high: 0, low: 0 }, winner: null, games: [], rs_h2h: [],
  }, o);
}

const DONE = series('qf1', 'qf', seed('AAA', 1), seed('BBB', 8), {
  status: 'completed', winner: 'AAA', wins: { high: 3, low: 1 },
  games: [game(1, 'AAA', 80, 'BBB', 70, '', 1), game(2, 'AAA', 71, 'BBB', 72, '', 2), game(3, 'BBB', 60, 'AAA', 65, '', 3), game(4, 'BBB', 80, 'AAA', 88, 'May 7, 2027', 4),
    { game_num: 5, status: 'unnecessary', home: null, away: null }],
});
const LIVE = series('qf2', 'qf', seed('CCC', 2), seed('DDD', 7), {
  status: 'in_progress', wins: { high: 0, low: 1 }, series_win_prob: { high: 40, low: 60 },
  games: [game(1, 'CCC', 60, 'DDD', 61, 'Apr 27, 2027', 5), { game_num: 2, status: 'upcoming', home: 'CCC', away: 'DDD' }],
});
const NEXT = series('qf3', 'qf', seed('AAA', 3), seed('CCC', 6), { series_win_prob: { high: 99.97, low: 0.03 }, games: [{ game_num: 1, status: 'upcoming' }] });
const WAIT = series('sf1', 'sf', seed('AAA'), null, { status: 'awaiting_teams', series_win_prob: { high: 50, low: 0 }, games: [{ game_num: 1, status: 'upcoming' }] });
const FINAL = series('final', 'final', seed('AAA'), seed('BBB'), {
  status: 'completed', winner: 'BBB', wins: { high: 0, low: 1 }, games: [game(1, 'BBB', 100, 'AAA', 88, '2013-05-12', 9)],
});

test('parseState', () => {
  assert.deepEqual(S.parseState(''), { season: null, id: null });
  assert.deepEqual(S.parseState('?season=2012&id=qf2'), { season: 2012, id: 'qf2' });
  assert.deepEqual(S.parseState('?id=third'), { season: null, id: 'third' });
  for (const id of ['qf5', 'QF1', '', '<img src=x>', 'constructor', '__proto__']) assert.equal(S.parseState('?id=' + encodeURIComponent(id)).id, '', id);
  for (const s of ['', '12', '2012-13', '<script>', '20120']) assert.ok(Number.isNaN(S.parseState('?season=' + encodeURIComponent(s)).season), s);
});

test('url round-trips and escapes', () => {
  assert.equal(S.url(null, null), 'series.html');
  assert.equal(S.url(2012, null), 'series.html?season=2012');
  assert.equal(S.url(2012, 'qf2'), 'series.html?season=2012&id=qf2');
  assert.equal(S.url('"><img>', 'a&b'), 'series.html?season=%22%3E%3Cimg%3E&id=a%26b');
});

test('dates are read from their parts, also west of Greenwich', () => {
  assert.equal(new Date('2026-04-28').getDate(), 27);      // the trap
  assert.equal(S.dateTxt('2026-04-28'), 'Apr 28');
  assert.equal(S.dateTxt('2013-04-05', { year: true }), 'Apr 5, 2013');
  assert.equal(S.dateTxt('May 05, 2026', { weekday: true }), 'Tue, May 5');
  assert.deepEqual(S.parseDate('Apr 28, 2026'), S.parseDate('2026-04-28'));
  for (const bad of ['', null, undefined, 'TBD', '2026-13-01', '2026-00-10', 'Foo 12, 2026', '2026-04-28T00:00']) assert.equal(S.dateTxt(bad), '', String(bad));
});

test('finalScore: games won, or points from the first team', () => {
  assert.deepEqual(S.finalScore(DONE), [3, 1]);
  assert.deepEqual(S.finalScore(FINAL), [88, 100]);
  for (const e of [LIVE, NEXT, WAIT]) assert.equal(S.finalScore(e), null);
});

test('round, format, seed and lead wording', () => {
  assert.equal(S.roundTitle(DONE), 'Quarterfinal');
  assert.equal(S.roundTitle({ round: 'third' }), 'Third-place game');
  assert.equal(S.formatTxt({ format: 'best_of_3' }), 'Best-of-3 · 1-1-1 home pattern');
  assert.equal(S.formatTxt(DONE), 'Best-of-5 · 2-2-1 home pattern');
  assert.equal(S.seedTxt(DONE, 'low'), 'Seed #8');
  const old = series('qf1', 'qf', seed('AAA'), seed('BBB'));
  assert.equal(S.seedTxt(old, 'high'), 'Home court');
  assert.equal(S.seedTxt(old, 'low'), '');
  assert.equal(S.seedTxt(FINAL, 'high'), '');
  assert.equal(S.seedTxt(WAIT, 'low'), '');
  assert.equal(S.leadTxt(LIVE, nameOf), 'Delta lead 1-0');
  assert.equal(S.leadTxt(Object.assign({}, LIVE, { wins: { high: 1, low: 1 } }), nameOf), 'Tied 1-1');
});

test('recapsOf takes the games of this series only', () => {
  const recaps = [{ gamecode: 1, home: 'AAA' }, { gamecode: 99, home: 'AAA', away: 'BBB' }, { gamecode: 4 }, {}];
  assert.deepEqual(S.recapsOf(DONE, recaps).map(r => r.gamecode), [1, 4]);
  assert.deepEqual(S.recapsOf(DONE, undefined), []);
  assert.deepEqual(S.recapsOf(NEXT, recaps), []);
});

test('meetings wording knows the Top 16 years', () => {
  assert.match(S.meetingsTitle(2015), /Top 16/);
  assert.equal(S.meetingsTitle(2016), 'Regular-season meetings');
  assert.match(S.meetingsNone(2007), /or the Top 16\.$/);
  assert.match(S.meetingsNone(2025), /regular season\.$/);
  assert.equal(S.meetingStage({ phase: 'TS', round: 15 }), 'Top 16');
  assert.equal(S.meetingStage({ round: 7 }), 'Round 7');
});

test('cardOf: finished series', () => {
  const c = S.cardOf(DONE);
  assert.deepEqual(c.teams.map(t => [t.code, t.value, t.won, t.lost]), [['AAA', 3, true, false], ['BBB', 1, false, true]]);
  assert.equal(c.line, '80-70, 71-72, 65-60, 88-80');
  const f = S.cardOf(FINAL);
  assert.deepEqual(f.teams.map(t => t.value), [88, 100]);
  assert.equal(f.line, '');
  assert.equal(f.date, '2013-05-12');
});

test('cardOf: live season states', () => {
  const live = S.cardOf(LIVE);
  assert.deepEqual(live.teams.map(t => [t.value, t.chance, t.won, t.lost]), [[0, null, false, false], [1, null, false, false]]);
  assert.equal(live.line, '60-61');
  const next = S.cardOf(NEXT);
  assert.deepEqual(next.teams.map(t => [t.value, t.chance]), [[null, 99.97], [null, 0.03]]);
  const wait = S.cardOf(WAIT);
  assert.deepEqual(wait.teams.map(t => [t.code, t.value, t.chance]), [['AAA', null, null], [null, null, null]]);
  const noChance = S.cardOf(series('qf4', 'qf', seed('AAA'), seed('BBB')));
  assert.deepEqual(noChance.teams.map(t => t.chance), [null, null]);
});

test('groups: final first, empty groups left out', () => {
  const g = S.groups({ qf1: DONE, qf2: LIVE, sf1: WAIT, final: FINAL });
  assert.deepEqual(g.map(x => [x.title, x.cards.map(c => c.id)]), [['Final', ['final']], ['Semifinals', ['sf1']], ['Quarterfinals', ['qf1', 'qf2']]]);
  assert.deepEqual(S.groups(read('series/2012.json').series).map(x => x.title), ['Final', 'Semifinals', 'Third place', 'Quarterfinals']);
});

test('champion', () => {
  assert.deepEqual(S.champion({ final: FINAL }, nameOf), { winner: 'BBB', loser: 'AAA', text: 'Beta beat Alpha 100-88 in the final' });
  assert.equal(S.champion({ final: WAIT }, nameOf), null);
  assert.equal(S.champion({}, nameOf), null);
});

const ROWS = [{ season: 2020, champion: 'AAA', dash: true }, { season: 2019, played: false }, { season: 2018, champion: 'BBB', dash: false }];

test('pickerOptions', () => {
  const o = S.pickerOptions(ROWS, { season: 2018, champion: 'BBB' }, nameOf);
  assert.deepEqual(o.map(x => x.text), ['2020-21 · Alpha', '2019-20 · no playoffs', '2018-19 · Beta']);
  assert.deepEqual(o.map(x => x.disabled), [false, true, false]);
  assert.deepEqual(o.map(x => x.selected), [false, false, true]);
  const live = S.pickerOptions(ROWS, { season: 2021, champion: null }, nameOf);
  assert.equal(live[0].text, '2021-22 · in progress');
  assert.equal(live[0].selected, true);
  const stale = S.pickerOptions([{ season: 2021, champion: null, dash: false }], { season: 2021, champion: 'CCC' }, nameOf);
  assert.equal(stale[0].text, '2021-22 · Gamma');
});

test('sourceOf', () => {
  const src = (season, rows) => S.sourceOf({ season, id: null }, rows === undefined ? ROWS : rows);
  assert.equal(src(null), 'default');
  assert.equal(src(NaN), 'unknown');
  assert.equal(src(2020), 'archive');
  assert.equal(src(2019), 'none');
  assert.equal(src(2018), 'file');
  assert.equal(src(2021), 'default');      // may be under way before the index knows it
  assert.equal(src(1999), 'unknown');
  assert.equal(src(2018, null), 'default');
  assert.equal(src(2021, [{ season: 2021, champion: null, dash: false }].concat(ROWS)), 'default');
  assert.match(S.noPlayoffsTxt(2019), /2019-20: the season was stopped in March 2020/);
});

test('hasSeries', () => {
  assert.equal(S.hasSeries({}), false);
  assert.equal(S.hasSeries(null), false);
  assert.equal(S.hasSeries({ sf1: series('sf1', 'sf', null, null) }), false);
  assert.equal(S.hasSeries({ sf1: WAIT }), true);
});

test('mergeSeason matches by round and teams, not by id', () => {
  const file = {
    qf3: series('qf3', 'qf', seed('AAA'), seed('BBB'), { games: [game(1, 'AAA', 80, 'BBB', 70, '2027-04-27', 1), game(4, 'BBB', 80, 'AAA', 88, '2027-05-07', 4)], players: { AAA: [{ code: 'x' }], BBB: [] }, rs_h2h: [{ round: 1, gamecode: 50 }] }),
    qf1: series('qf1', 'qf', seed('CCC'), seed('DDD'), { players: { CCC: [], DDD: [] } }),
    // the same two teams again, in the Final Four
    sf1: series('sf1', 'sf', seed('BBB'), seed('AAA'), { games: [game(1, 'BBB', 1, 'AAA', 2, '2027-05-21', 80)], players: { AAA: [{ code: 'sf' }], BBB: [] } }),
    third: series('third', 'third', seed('CCC'), seed('DDD')),
  };
  const dash = { qf1: DONE, qf2: LIVE, qf3: NEXT, sf1: WAIT };
  const m = S.mergeSeason(dash, file);
  assert.deepEqual(m.qf1.games.map(g => g.date), ['2027-04-27', '', '', 'May 7, 2027', undefined]);
  assert.equal(m.qf1.players.AAA[0].code, 'x');
  assert.equal(m.qf1.high_seed.seed, 1);
  assert.equal(m.qf1.rs_h2h[0].gamecode, 50);
  assert.ok(m.qf2.players.CCC);
  assert.equal(m.qf3, NEXT);
  assert.equal(m.sf1, WAIT);
  assert.equal(m.third, file.third);
  assert.equal(DONE.games[0].date, '');      // input untouched
  assert.deepEqual(S.mergeSeason(dash, null), dash);
  assert.deepEqual(S.mergeSeason(undefined, null), {});
});

test('real data: the archived dashboard gets every date and player from the season file', () => {
  const m = S.mergeSeason(read('archive/2025/dashboard.json').series, read('series/2025.json').series);
  assert.equal(Object.keys(m).length, 7);
  for (const e of Object.values(m)) {
    assert.ok(S.playedGames(e).every(g => S.dateTxt(g.date)), e.id);
    assert.deepEqual(Object.keys(e.players).sort(), S.teamsOf(e).sort());
    assert.ok(e.rs_h2h.every(x => x.gamecode && x.date));
  }
  assert.equal(m.qf2.high_seed.seed, 2);
});

test('defines no browser globals but SeriesCore', () => {
  const vm = require('node:vm');
  const K = require('../../docs/constants.js');     // series.html loads it first
  const sandbox = { window: {}, URLSearchParams, SUPRO: K.SUPRO, seasonId: K.seasonId, competitionName: K.competitionName };
  const given = Object.keys(sandbox);
  vm.runInNewContext(fs.readFileSync(require.resolve('../../docs/series-core.js'), 'utf8'), sandbox);
  assert.deepEqual(Object.keys(sandbox), given);
  assert.deepEqual(Object.keys(sandbox.window), ['SeriesCore']);
});
