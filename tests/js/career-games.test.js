const test = require('node:test');
const assert = require('node:assert');
const CG = require('../../docs/career-games.js');

const COLS = ['gc', 'date', 'ph', 'rd', 'team', 'opp', 'home', 'won', 'tp', 'op', 'st', 'min',
  'pts', 'fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta', 'oreb', 'dreb', 'reb', 'ast', 'stl', 'tov',
  'blk', 'pf', 'pir', 'pm'];

function row(o) {
  const d = Object.assign({
    gc: 1, date: '2020-01-01', ph: 'RS', rd: 1, team: 'AAA', opp: 'BBB', home: 1, won: 1, tp: 80, op: 70,
    st: 1, min: 20, pts: 0, fg2m: 0, fg2a: 0, fg3m: 0, fg3a: 0, ftm: 0, fta: 0, oreb: 0, dreb: 0,
    reb: 0, ast: 0, stl: 0, tov: 0, blk: 0, pf: 0, pir: 0, pm: 0,
  }, o);
  return COLS.map(c => d[c]);
}
function file(seasons) {
  return { code: 'X', cols: COLS, seasons };
}

test('decode maps cols to objects', () => {
  const f = file({ '2001': [row({ gc: 5, pts: 12 })], '2002': [row({ gc: 6 })] });
  const all = CG.decode(f);
  assert.strictEqual(all.length, 2);
  assert.strictEqual(all[0].gc, 5);
  assert.strictEqual(all[0].pts, 12);
  assert.strictEqual(all[0].season, 2001);
  const one = CG.decode(f, 2002);
  assert.strictEqual(one.length, 1);
  assert.strictEqual(one[0].season, 2002);
});

test('phaseBucket maps RS TS PI PO FF', () => {
  assert.strictEqual(CG.phaseBucket('RS'), 'rs');
  assert.strictEqual(CG.phaseBucket('TS'), 'rs');
  assert.strictEqual(CG.phaseBucket('PI'), 'po');
  assert.strictEqual(CG.phaseBucket('PO'), 'po');
  assert.strictEqual(CG.phaseBucket('FF'), 'ff');
  assert.strictEqual(CG.phaseBucket('XX'), null);
});

test('averages computes per-game means', () => {
  const games = CG.decode(file({ '2001': [
    row({ pts: 10, reb: 4, fg2m: 2, fg2a: 4, ftm: 1, fta: 2 }),
    row({ gc: 2, pts: 20, reb: 6, fg2m: 4, fg2a: 4, ftm: 1, fta: 2 }),
  ] }));
  const a = CG.averages(games);
  assert.strictEqual(a.gp, 2);
  assert.strictEqual(a.pts, 15);
  assert.strictEqual(a.reb, 5);
  assert.strictEqual(a.fg2_pct, 75);
  assert.strictEqual(a.ft_pct, 50);
});

test('splits handles zero attempts', () => {
  const games = CG.decode(file({ '2001': [row({ pts: 5 })] }));
  const loc = CG.splits(games)[0];
  assert.strictEqual(loc.group, 'Location');
  const home = loc.rows.find(r => r.label === 'Home');
  assert.strictEqual(home.fg3_pct, null);
  assert.strictEqual(home.gp, 1);
});

test('careerHighs prefers most recent on tie', () => {
  const games = CG.decode(file({ '2001': [
    row({ gc: 1, date: '2020-01-01', pts: 30 }),
    row({ gc: 2, date: '2020-03-01', pts: 30 }),
    row({ gc: 3, date: '2020-02-01', pts: 10 }),
  ] }));
  const h = CG.careerHighs(games);
  assert.strictEqual(h.pts.value, 30);
  assert.strictEqual(h.pts.game.gc, 2);
});

test('counters counts double-doubles with stl and blk', () => {
  const games = CG.decode(file({ '2001': [
    row({ gc: 1, pts: 20, reb: 10 }),
    row({ gc: 2, stl: 10, blk: 10 }),
    row({ gc: 3, pts: 25, reb: 9 }),
  ] }));
  const c = CG.counters(games);
  assert.strictEqual(c.pts20, 2);
  assert.strictEqual(c.doubleDoubles, 2);
});

test('splits month order runs Sep to Jun', () => {
  const games = CG.decode(file({ '2001': [
    row({ gc: 1, date: '2002-01-10' }),
    row({ gc: 2, date: '2001-10-10' }),
    row({ gc: 3, date: '2001-12-10' }),
  ] }));
  const m = CG.splits(games).find(g => g.group === 'Month');
  assert.deepStrictEqual(m.rows.map(r => r.label), ['Oct', 'Dec', 'Jan']);
});

test('splits omits empty phase buckets', () => {
  const games = CG.decode(file({ '2001': [row({ ph: 'RS' }), row({ gc: 2, ph: 'TS' })] }));
  const p = CG.splits(games).find(g => g.group === 'Phase');
  assert.deepStrictEqual(p.rows.map(r => r.label), ['Regular season']);
  assert.deepStrictEqual(CG.splits(games).map(g => g.group),
    ['Location', 'Result', 'Role', 'Phase', 'Month', 'Opponent']);
});
