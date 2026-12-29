const test = require('node:test');
const assert = require('node:assert/strict');
const C = require('../../docs/coaches-core.js');

const IDX = [
  { c: 'AAA', n: 'Ana Alpha', t: ['OLY'], f: 2010, l: 2026, gp: 100, w: 60, l_: 40, m: 2.5, pw: 3, pl: 2, ff: 1, fi: 1, ti: 0, a: true },
  { c: 'BBB', n: 'Bo Beta', t: ['PAN', 'BAR'], f: 2007, l: 2015, gp: 60, w: 45, l_: 15, m: 6, pw: 0, pl: 0, ff: 0, fi: 0, ti: 0, a: false },
  { c: 'CCC', n: 'Cy Gamma', t: ['MIL'], f: 2025, l: 2026, gp: 9, w: 3, l_: 6, m: -4, pw: 0, pl: 0, ff: 0, fi: 0, ti: 0, a: true },
];

test('listRows keeps last season and losses apart', () => {
  const [a] = C.listRows(IDX);
  assert.equal(a.last, 2026);
  assert.equal(a.l, 40);
  assert.equal(a.pct, 0.6);
});

test('filterRows: minimum games and current coaches', () => {
  const rows = C.listRows(IDX);
  assert.deepEqual(C.filterRows(rows, 50, false).map(r => r.code), ['AAA', 'BBB']);
  assert.deepEqual(C.filterRows(rows, 0, true).map(r => r.code), ['AAA', 'CCC']);
});

test('sortRows: by column, ties by wins then name, input untouched', () => {
  const rows = C.listRows(IDX);
  assert.deepEqual(C.sortRows(rows, 'pct', 'desc').map(r => r.code), ['BBB', 'AAA', 'CCC']);
  assert.deepEqual(C.sortRows(rows, 'titles', 'asc').map(r => r.code), ['AAA', 'BBB', 'CCC']);
  assert.deepEqual(C.sortRows(rows, 'name', 'desc').map(r => r.code), ['CCC', 'BBB', 'AAA']);
  assert.equal(rows[0].code, 'AAA');
});

test('signed: real minus, and no sign on a rounded zero', () => {
  assert.equal(C.signed(3.87), '+3.9');
  assert.equal(C.signed(-4.1), '−4.1');
  assert.equal(C.signed(-0.04), '0.0');
  assert.equal(C.signed(0.123, 2), '+0.12');
  assert.equal(C.signed(null), '–');
});

test('small formats', () => {
  assert.deepEqual([1, 2, 3, 4, 11, 12, 13, 21, 112].map(C.ordinal), ['1st', '2nd', '3rd', '4th', '11th', '12th', '13th', '21st', '112th']);
  assert.equal(C.span(2009, 2009), '2009-10');
  assert.equal(C.span(2007, 2026), '2007-08 to 2026-27');
  assert.equal(C.pctTxt(C.pct(0, 0)), '–');
  assert.equal(C.country('Russian Federation'), 'Russia');
  assert.equal(C.country(null), null);
});

test('cleanCode accepts league codes only', () => {
  assert.equal(C.cleanCode(' wbc '), 'WBC');
  assert.equal(C.cleanCode('001869'), '001869');
  for (const bad of ['', null, '../x', 'OBRADOVIC|Z', '<b>']) assert.equal(C.cleanCode(bad), null);
});

test('age counts whole years; only active coaches show it', () => {
  const day = new Date(2026, 11, 22);
  assert.equal(C.age('1960-12-22', day), 66);
  assert.equal(C.age('1960-12-23', day), 65);
  assert.equal(C.age(null, day), null);
  assert.equal(C.age('1900-01-01', day), null);
  assert.equal(C.bornTxt({ born: '1960-03-09', active: true }, day), 'age 66');
  assert.equal(C.bornTxt({ born: '1943-10-29', active: false }, day), 'born 1943');
  assert.equal(C.bornTxt({ born: null, active: true }, day), null);
});

const S = o => ({ team: 'OLY', season: 2020, gp: 20, finish: 'rs', took_over: false, left: false, ...o });

test('finish in words', () => {
  const fin = o => C.finishTxt(S(o), { season: 2026, playing: ['PAN'] });
  assert.equal(fin({ finish: 'title' }), 'Champion');
  assert.equal(fin({ finish: 'final' }), 'Lost the final');
  assert.equal(fin({ season: 2019 }), 'Season cancelled');
  assert.equal(fin({ team: 'PAN' }), 'Regular season');     // an earlier season is over for everyone
});

test('in progress only while the team still has games to play', () => {
  const fin = o => C.finishTxt(S({ season: 2026, ...o }), { season: 2026, playing: ['PAN'] });
  assert.equal(fin({ team: 'PAN' }), 'In progress');
  assert.equal(fin({ team: 'PAN', finish: 'po' }), 'Playoffs, in progress');
  assert.equal(fin({ team: 'PAN', left: true }), 'Regular season');
  assert.equal(fin({}), 'Regular season');                  // knocked out, though the season is still the latest one
  assert.equal(fin({ finish: 'pi' }), 'Play-in');
  assert.equal(C.finishTxt(S({ season: 2026, finish: 'title' }), { season: 2026, playing: [] }), 'Champion');
});

test('season note says how many games of the team have no known coach', () => {
  assert.equal(C.seasonNote(S({ no_coach: 19 }), 2026), '19 games of the team have no known coach');
  assert.equal(C.seasonNote(S({ no_coach: 1, took_over: true }), 2026), 'Took over during the season; 1 game of the team has no known coach');
});

test('season note reads the two flags with the games coached', () => {
  const note = o => C.seasonNote(S(o), 2026);
  assert.equal(note({}), '');
  assert.equal(note({ took_over: true, left: true, gp: 1 }), 'Stand-in, 1 game');
  assert.equal(note({ took_over: true, left: true, gp: 3 }), 'Stand-in, 3 games');
  assert.equal(note({ took_over: true, left: true, gp: 10 }), 'Took over during the season, not in charge at the end');
  assert.equal(note({ took_over: true }), 'Took over during the season');
  assert.equal(note({ took_over: true, before: 2 }), 'Took over during the season');
  assert.equal(note({ took_over: true, before: 1 }), 'In charge from the second game');
  assert.equal(note({ took_over: true, before: 1, left: true }), 'In charge from the second game, not in charge at the end');
  assert.equal(note({ took_over: true, gp: 1 }), 'Came in for the last game');
  assert.equal(note({ took_over: true, gp: 2, season: 2026 }), 'Came in for the latest games');
  assert.equal(note({ left: true }), 'Not in charge at the end');
  assert.equal(note({ left: true, season: 2026 }), 'Not in charge of the latest game');
});

test('splitRows drops stages without games', () => {
  const rows = C.splitRows({ home: [10, 7], away: [10, 4], close: [0, 0], RS: [20, 11], TS: [0, 0], PI: [0, 0], PO: [0, 0], FF: [0, 0] });
  assert.deepEqual(rows.map(r => r.key), ['home', 'away', 'RS']);
  assert.deepEqual([rows[0].w, rows[0].l, rows[0].pct], [7, 3, 0.7]);
});

test('rankTxt names the side with the larger share', () => {
  const pace = C.STYLE.find(m => m.key === 'pace'), def = C.STYLE.find(m => m.key === 'drtg');
  assert.equal(C.rankTxt(pace, 16), 'Slower than 84% of coaches');
  assert.equal(C.rankTxt(pace, 84), 'Faster than 84% of coaches');
  assert.equal(C.rankTxt(pace, 50), 'Faster than 50% of coaches');
  assert.equal(C.rankTxt(pace, 0), 'The slowest of all');
  assert.equal(C.rankTxt(def, 30), 'Allowed less than 70% of coaches');
  assert.equal(C.rankTxt(def, null), '');
});

test('styleRows: bars from the centre, colour on the two ratings only', () => {
  const m = (v, lg, z, pct) => ({ v, lg, z, pct });
  const rows = C.styleRows({ gp: 40, metrics: {
    pace: m(70, 72.44, -1.25, 10), ortg: m(112, 110, 0.5, 70), drtg: m(108, 110, -0.5, 30), fg3_rate: m(0.3764, 0.38, 9, 99), bench: m(null, 0.4, null, null),
  } });
  const by = Object.fromEntries(rows.map(r => [r.key, r]));
  assert.deepEqual(rows.map(r => r.key), ['pace', 'ortg', 'drtg', 'fg3_rate']);
  assert.deepEqual([by.pace.left, by.pace.width, by.pace.tone, by.pace.lg], [25, 25, 'plain', '72.4']);
  assert.deepEqual([by.ortg.left, by.ortg.tone], [50, 'good']);
  assert.equal(by.drtg.tone, 'good');       // fewer points allowed
  assert.deepEqual([by.fg3_rate.left, by.fg3_rate.width, by.fg3_rate.v], [50, 50, '37.6%']);
  assert.deepEqual(C.styleRows(null), []);
});

test('bounce sentence follows the data', () => {
  const b = o => ({ n: 40, pre: -4, post: -1.4, expected: -0.9, diff: -0.5, se: 0.8, ...o });
  assert.equal(C.bounceVerdict(b()), 'none');
  assert.match(C.bounceSentence(b()), /^No measurable difference\. Teams do play better/);
  assert.match(C.bounceSentence(b({ post: -5 })), /^No measurable difference between/);
  assert.match(C.bounceSentence(b({ diff: 2, se: 0.8 })), /2\.0 points a game better/);
  assert.match(C.bounceSentence(b({ diff: -2, se: 0.8 })), /2\.0 points a game worse/);
  for (const o of [{}, { post: -5 }, { diff: 2 }, { diff: -2 }]) {
    assert.match(C.bounceSentence(b(o)), /similar teams that didn’t change coach at that point/);
  }
  assert.equal(C.bounceVerdict(b({ diff: 5, se: null })), 'none');
  assert.equal(C.bounceVerdict({ n: 0, diff: null }), 'nodata');
});

test('changes sorted by gain; the extremes stay on their side of zero', () => {
  const ch = [3, -2, 1, -5, null, 0].map((g, i) => ({ season: 2010 + i, post: g == null ? 1 : g, expected: g == null ? null : 0 }));
  const rows = C.changeRows(ch);
  assert.deepEqual(rows.map(r => r.gain), [3, 1, 0, -2, -5, null]);
  const e = C.extremes(rows, 5);
  assert.deepEqual(e.up.map(r => r.gain), [3, 1]);
  assert.deepEqual(e.down.map(r => r.gain), [-5, -2]);
  assert.deepEqual(C.extremes(rows, 1).down.map(r => r.gain), [-5]);
});
