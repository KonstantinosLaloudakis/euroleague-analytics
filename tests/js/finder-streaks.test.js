const test = require('node:test');
const assert = require('node:assert');
const FS = require('../../docs/finder-streaks.js');

let nextGc = 0;
// One game of player or team `p`, the n-th day of season 2020 unless given; a win with 25 points.
function row(n, o) {
  return Object.assign({
    season: 2020, rd: 5, p: 'P1', gc: ++nextGc, date: '2020-01-' + String(n).padStart(2, '0'), ph: 'RS',
    team: 'AAA', opp: 'BBB', home: 1, won: 1, st: 1, sec: 1200, pts: 25, reb: 0, ast: 0, stl: 0, blk: 0,
  }, o);
}
function search(o) {
  return Object.assign({
    from: 2007, to: 2026, phases: [], team: '', opp: '', ha: '', res: '', role: '', dd: false, td: false,
    player: '', conds: [], view: 'games', sort: null, who: 'player', mode: 'streaks', one: false, active: false,
  }, o);
}
const PTS20 = [{ stat: 'pts', op: 'ge', val: 20 }];
const pts = o => search(Object.assign({ conds: PTS20 }, o));
const wins = o => search(Object.assign({ who: 'team', res: 'W' }, o));
const lens = runs => runs.map(r => r.len);
const find = (rows, s, latest = 2020) => FS.findStreaks(rows, s, latest);
// The league plays on: a later round of the latest season, by someone else.
const playedOn = () => row(20, { p: 'ZZZ', team: 'ZZZ', opp: 'YYY', pts: 0, won: 0 });

test('a streak needs a condition, milestone or result', () => {
  assert.strictEqual(FS.hasKeep(pts()), true);
  assert.strictEqual(FS.hasKeep(search({ dd: true })), true);
  assert.strictEqual(FS.hasKeep(search({ td: true })), true);
  assert.strictEqual(FS.hasKeep(search({ res: 'L' })), true);
  const choosers = search({ from: 2010, to: 2012, phases: ['PO'], team: 'OLY', opp: 'PAN', ha: 'home',
    role: 'bench', player: 'P1', one: true, active: true });
  assert.strictEqual(FS.hasKeep(choosers), false);
  assert.deepStrictEqual(find([row(1), row(2)], search()), []);
});

test('a game that does not fit cuts the run', () => {
  const rows = [row(1), row(2), row(3, { pts: 5 }), row(4), row(5), row(6)];
  assert.deepStrictEqual(lens(find(rows, pts())), [3, 2]);
  const lost = [row(1), row(2, { won: 0 }), row(3)];
  assert.deepStrictEqual(find(lost, wins()), []);
});

test('choosers only pick the games that count', () => {
  const rows = [row(1), row(2, { home: 0, won: 0, pts: 0 }), row(3)];
  assert.deepStrictEqual(lens(find(rows, wins({ ha: 'home' }))), [2]);
  assert.deepStrictEqual(lens(find(rows, pts({ ha: 'home' }))), [2]);
  const phases = [row(1), row(2, { ph: 'PO', pts: 0 }), row(3)];
  assert.deepStrictEqual(lens(find(phases, pts({ phases: ['RS'] }))), [2]);
});

test('a missed game does not end a streak', () => {
  const rows = [row(1), row(3), row(2, { p: 'P2' })];
  assert.deepStrictEqual(find(rows, pts()).map(r => [r.p, r.len]), [['P1', 2]]);
});

test('a player row without minutes is not a game', () => {
  const rows = [row(1), row(2, { pts: 0, sec: 0 }), row(3, { pts: 0, sec: null }), row(4)];
  assert.deepStrictEqual(lens(find(rows, pts())), [2]);
  assert.strictEqual(find(rows, pts())[0].active, true);
});

test('a run crosses a season border unless within one season', () => {
  const rows = [row(1, { season: 2019, date: '2019-05-01' }), row(2, { season: 2019, date: '2019-05-02' }), row(3), row(4)];
  assert.deepStrictEqual(lens(find(rows, pts())), [4]);
  assert.deepStrictEqual(find(rows, pts({ one: true })).map(r => [r.len, r.from]),
    [[2, '2020-01-03'], [2, '2019-05-01']]);
});

test('runs of one are left out; longest first, then the later, then the code', () => {
  const rows = [
    row(1), row(2), row(3, { pts: 0 }), row(4), row(5, { pts: 0 }), row(6), row(7),
    row(8, { p: 'P3' }), row(9, { p: 'P3' }), row(10, { p: 'P3' }),
    row(6, { p: 'P2' }), row(7, { p: 'P2' }),
  ];
  assert.deepStrictEqual(find(rows, pts()).map(r => [r.p, r.len, r.to]), [
    ['P3', 3, '2020-01-10'], ['P1', 2, '2020-01-07'], ['P2', 2, '2020-01-07'], ['P1', 2, '2020-01-02'],
  ]);
});

test('games of one date go by game code, whatever the input order', () => {
  const rows = [row(1, { gc: 12 }), row(1, { gc: 10 }), row(1, { gc: 11, pts: 0 }), row(2, { gc: 13 })];
  const runs = find(rows.slice().reverse(), pts());
  assert.deepStrictEqual(runs.map(r => r.games.map(g => g.gc)), [[12, 13]]);
  assert.deepStrictEqual(find(rows, pts()), runs);
});

test('a run lists its clubs in order and ends with the last one', () => {
  const rows = [row(3, { team: 'CCC' }), row(1), row(2), row(4, { team: 'CCC' })];
  const [run] = find(rows, pts());
  assert.deepStrictEqual([run.p, run.teams, run.team, run.from, run.to, run.len],
    ['P1', ['AAA', 'CCC'], 'CCC', '2020-01-01', '2020-01-04', 4]);
  assert.deepStrictEqual(run.games, [rows[1], rows[2], rows[0], rows[3]]);
});

test('active: the run reaches the last counting game', () => {
  assert.strictEqual(find([row(1), row(2)], pts())[0].active, true);
  assert.strictEqual(find([row(1), row(2), row(3, { pts: 0 })], pts())[0].active, false);
});

test('a retired player and a club that missed the latest season are not active', () => {
  const old = [row(1, { season: 2019 }), row(2, { season: 2019 }), playedOn()];
  assert.strictEqual(find(old, pts())[0].active, false);
  assert.strictEqual(find(old, wins())[0].active, false);
  assert.strictEqual(find(old, pts(), 2019)[0].active, true);
});

test('not active when the chosen seasons stop before the latest one', () => {
  const rows = [row(1, { season: 2019 }), row(2, { season: 2019 }), row(3)];
  const [run] = find(rows, pts({ to: 2019 }));
  assert.deepStrictEqual([run.len, run.active], [2, false]);
});

test('a playoff run stays active while the club plays in the latest season', () => {
  const rows = [row(1, { season: 2019, ph: 'PO' }), row(2, { season: 2019, ph: 'PO' }), row(3, { won: 0 })];
  assert.strictEqual(find(rows, wins({ phases: ['PO'] }))[0].active, true);
  assert.strictEqual(find(rows, wins({ phases: ['PO'], one: true }))[0].active, false);
});

test('with a team chosen, a run at a former club is not active', () => {
  const rows = [row(1), row(2), row(3, { team: 'CCC', pts: 0 })];
  assert.strictEqual(find(rows, pts({ team: 'AAA' }))[0].active, false);
  assert.strictEqual(find(rows.slice(0, 2), pts({ team: 'AAA' }))[0].active, true);
});

test('active only keeps the active runs', () => {
  const rows = [row(1), row(2), row(3), row(4, { pts: 0 }), row(5), row(6), row(5, { p: 'P2' }), row(6, { p: 'P2', pts: 0 })];
  assert.deepStrictEqual(find(rows, pts({ active: true })).map(r => [r.p, r.len, r.active]), [['P1', 2, true]]);
});

test('describe says what was searched', () => {
  assert.strictEqual(FS.describe(pts()), 'Longest runs of games with PTS \u2265 20');
  assert.strictEqual(FS.describe(wins()), 'Longest winning runs');
  assert.strictEqual(FS.describe(wins({ res: 'L' })), 'Longest losing runs');
  assert.strictEqual(FS.describe(wins({ ha: 'away', phases: ['PO'] })), 'Longest winning runs, away games, Playoffs');
  assert.strictEqual(FS.describe(wins({ conds: [{ stat: 'mar', op: 'ge', val: 10 }, { stat: 'op', op: 'le', val: 70 }] })),
    'Longest winning runs with Margin \u2265 10 and Opp PTS \u2264 70');
  assert.strictEqual(FS.describe(search({ dd: true })), 'Longest runs of games with a double-double');
  assert.strictEqual(FS.describe(pts({ dd: true, td: true, one: true, active: true })),
    'Longest runs of games with PTS \u2265 20 and a triple-double, within one season, active only');
});

test('describe names the choosers, and the seasons only when narrowed', () => {
  const names = { season: y => 'S' + y, team: c => 'T:' + c, player: c => 'P:' + c, first: 2007, last: 2026 };
  assert.strictEqual(FS.describe(pts({ player: 'X', team: 'OLY', opp: 'PAN', ha: 'home', role: 'starter' }), names),
    'Longest runs of games with PTS \u2265 20, P:X, for T:OLY, vs T:PAN, home games, as a starter');
  assert.strictEqual(FS.describe(wins({ team: 'OLY', from: 2010, to: 2012 }), names),
    'Longest winning runs, T:OLY, S2010 to S2012');
  assert.strictEqual(FS.describe(pts({ role: 'bench', from: 2012, to: 2012 }), names),
    'Longest runs of games with PTS \u2265 20, off the bench, S2012');
});

test('all player rows are searched in well under a second', () => {
  const rows = [];
  for (let i = 0; i < 120000; i++) {
    rows.push(row(1, { p: 'P' + (i % 2500), gc: i, season: 2007 + Math.floor(i / 6000),
      date: String(2007 + Math.floor(i / 6000)) + '-' + String(i).padStart(6, '0'), pts: (i * 7) % 31 }));
  }
  const t = Date.now();
  find(rows, pts(), 2026);
  assert.ok(Date.now() - t < 1000);
});

test('opponent, role and the season range only choose which games count', () => {
  const miss = { pts: 0 };
  const opp = [row(1), row(2, Object.assign({ opp: 'CCC' }, miss)), row(3)];
  assert.deepStrictEqual(lens(find(opp, pts({ opp: 'BBB' }))), [2]);
  const role = [row(1), row(2, Object.assign({ st: 0 }, miss)), row(3)];
  assert.deepStrictEqual(lens(find(role, pts({ role: 'starter' }))), [2]);
  const years = [row(1, Object.assign({ season: 2018 }, miss)), row(2, { season: 2019 }), row(3), row(4, Object.assign({ season: 2021 }, miss))];
  assert.deepStrictEqual(lens(find(years, pts({ from: 2019, to: 2020 }))), [2]);
});

const before = o => Object.assign({ season: 2019, date: '2019-05-0' + o.n }, o);
const lastYear = o => [row(1, before(Object.assign({ n: 1 }, o))), row(2, before(Object.assign({ n: 2 }, o)))];
const activeOf = (rows, s, p = 'P1') => find(rows, s).filter(r => r.p === p).map(r => r.active);

test('while the latest season has only round 1, the season before is now too', () => {
  const round1 = row(3, { p: 'ZZZ', rd: 1, pts: 0, won: 0 });
  const rows = lastYear().concat(round1);
  assert.deepStrictEqual(activeOf(rows, pts()), [true]);
  assert.deepStrictEqual(activeOf(rows, wins()), [true]);
  const round2 = row(4, { p: 'ZZZ', rd: 2, pts: 0, won: 0 });
  assert.deepStrictEqual(activeOf(rows.concat(round2), pts()), [false]);
  assert.deepStrictEqual(activeOf(rows.concat(round2), wins()), [false]);
});

test('the season before is the previous one in the rows, not an older one', () => {
  const older = [row(1, { season: 2017 }), row(2, { season: 2017 })];
  const rows = older.concat(row(3, { p: 'P2', season: 2018 }), row(4, { p: 'ZZZ', rd: 1, pts: 0 }));
  assert.deepStrictEqual(activeOf(rows, pts()), [false]);
});

test('early in a season, one season still means the latest one', () => {
  const rows = lastYear().concat(row(3, { p: 'ZZZ', rd: 1, pts: 0 }));
  assert.deepStrictEqual(activeOf(rows, pts({ one: true })), [false]);
  assert.deepStrictEqual(activeOf(rows, pts({ to: 2019 })), [false]);
});

test('with an opponent, the run is active only if that opponent still plays', () => {
  const gone = lastYear({ opp: 'ARI' }).concat(row(3, { opp: 'CCC' }), playedOn());
  // the games against ARI are the last ones that count, but ARI is no longer there
  assert.deepStrictEqual(activeOf(gone, pts({ opp: 'ARI' })), [false]);
  assert.deepStrictEqual(activeOf(gone, wins({ opp: 'ARI' })), [false]);
  // it plays on, against anyone
  const there = gone.concat(row(4, { p: 'P9', team: 'ARI', opp: 'CCC', pts: 0, won: 0 }));
  assert.deepStrictEqual(activeOf(there, pts({ opp: 'ARI' })), [true]);
  assert.deepStrictEqual(activeOf(there, wins({ opp: 'ARI' })), [true]);
});

test('an opponent of last season counts while the latest one has only round 1', () => {
  const rows = lastYear({ opp: 'ARI' }).concat(
    row(3, { p: 'P9', season: 2019, team: 'ARI', opp: 'AAA', pts: 0, won: 0 }),
    row(4, { p: 'ZZZ', rd: 1, pts: 0, won: 0 }));
  assert.deepStrictEqual(activeOf(rows, pts({ opp: 'ARI' })), [true]);
});

test('with phases, one of them must have been played this season or the one before', () => {
  const stage = lastYear({ ph: 'TS' }).map(r => Object.assign(r, { season: 2017 }))
    .concat(row(3, { p: 'P2', season: 2019 }), row(4, { won: 0 }), playedOn());
  assert.deepStrictEqual(activeOf(stage, wins({ phases: ['TS'] })), [false]);
  assert.deepStrictEqual(activeOf(stage, pts({ phases: ['TS'] })), [false]);
  // one of the chosen phases is enough
  const playoffs = lastYear({ ph: 'PO' }).concat(row(3, { won: 0 }), playedOn());
  assert.deepStrictEqual(activeOf(playoffs, wins({ phases: ['TS', 'PO'] })), [true]);
});
