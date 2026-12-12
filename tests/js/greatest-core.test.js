const test = require('node:test');
const assert = require('node:assert/strict');
const C = require('../../docs/greatest-core.js');

test('fmtSigned signs, minus character, zero and null', () => {
  assert.equal(C.fmtSigned(2.4, 2), '+2.40');
  assert.equal(C.fmtSigned(-1.1, 2), '−1.10');
  assert.equal(C.fmtSigned(0, 2), '0.00');
  assert.equal(C.fmtSigned(-0.001, 2), '0.00');
  assert.equal(C.fmtSigned(23.14, 1), '+23.1');
  assert.equal(C.fmtSigned(null, 2), '—');
  assert.equal(C.fmtSigned(undefined, 2), '—');
});

test('sortRows orders, puts nulls last and is stable', () => {
  const rows = [{ k: 1, n: 'a' }, { k: null, n: 'b' }, { k: 3, n: 'c' }, { k: 1, n: 'd' }, { n: 'e' }];
  assert.deepEqual(C.sortRows(rows, 'k', 'desc').map(r => r.n), ['c', 'a', 'd', 'b', 'e']);
  assert.deepEqual(C.sortRows(rows, 'k', 'asc').map(r => r.n), ['a', 'd', 'c', 'b', 'e']);
  assert.equal(rows[0].n, 'a');
  assert.deepEqual(C.sortRows([{ n: 'b' }, { n: 'a' }], 'n', 'asc').map(r => r.n), ['a', 'b']);
});

const FILE = { rows: [
  { code: 'A', name: 'A', team: 'X', teams: ['X'], rapm: 1, orapm: 1, drapm: 0, poss: 900, wins: 1, rapm3: 2, orapm3: 1, drapm3: 1, poss3: 2000, wins3: 3, q: true, q3: false },
  { code: 'B', name: 'B', team: 'Y', teams: ['Y'], rapm: 3, orapm: 2, drapm: 1, poss: 800, wins: 2, rapm3: 1, orapm3: 0, drapm3: 1, poss3: 1600, wins3: 1, q: false, q3: true },
  { code: 'C', name: 'C', team: 'Z', teams: ['Z'], rapm: 2, orapm: 1, drapm: 1, poss: 700, wins: 2, rapm3: 5, orapm3: 3, drapm3: 2, poss3: 1700, wins3: 4, q: true, q3: true },
] };

test('seasonView filters per view, maps fields, sorts by rapm desc', () => {
  const s = C.seasonView(FILE, 'single');
  assert.deepEqual(s.map(r => r.code), ['C', 'A']);
  assert.deepEqual(s[0], { code: 'C', name: 'C', team: 'Z', teams: ['Z'], rapm: 2, orapm: 1, drapm: 1, poss: 700, wins: 2 });
  const t = C.seasonView(FILE, '3');
  assert.deepEqual(t.map(r => r.code), ['C', 'B']);
  assert.deepEqual(t[0], { code: 'C', name: 'C', team: 'Z', teams: ['Z'], rapm: 5, orapm: 3, drapm: 2, poss: 1700, wins: 4 });
  assert.deepEqual(C.seasonView(null, 'single'), []);
});

test('bestList picks seasons_best or peaks', () => {
  const idx = { seasons_best: [1], peaks: [2] };
  assert.deepEqual(C.bestList(idx, 'single'), [1]);
  assert.deepEqual(C.bestList(idx, '3'), [2]);
  assert.deepEqual(C.bestList({}, '3'), []);
});

test('parseParams defaults, valid and invalid', () => {
  const d = { tab: 'career', view: 'single', season: null };
  assert.deepEqual(C.parseParams(''), d);
  assert.deepEqual(C.parseParams('?tab=x&view=y&season=abc'), d);
  assert.deepEqual(C.parseParams('?tab=season&view=3&season=2022'), { tab: 'season', view: '3', season: 2022 });
  assert.equal(C.parseParams('tab=best').tab, 'best');
  assert.equal(C.parseParams('?season=2022x').season, null);
});

test('impactBars', () => {
  assert.equal(C.impactBars([], 'single'), null);
  assert.equal(C.impactBars(null, 'single'), null);
  assert.equal(C.impactBars([{ s: 2020, rapm: null, q: true }], 'single'), null);
  const r = C.impactBars([{ s: 2020, rapm: 2, q: true }, { s: 2021, rapm: -1, q: false }, { s: 2022, rapm: null }], 'single');
  assert.deepEqual(r.bars, [{ s: 2020, v: 2, low: false }, { s: 2021, v: -1, low: true }]);
  assert.equal(r.min, -1);
  assert.equal(r.max, 2);
  // a one-season series with q: false is faded
  assert.deepEqual(C.impactBars([{ s: 2019, rapm: 1.5, q: false }], 'single').bars, [{ s: 2019, v: 1.5, low: true }]);
  // 3-season view reads rapm3 and never fades
  const t = C.impactBars([{ s: 2022, rapm: 1, rapm3: 4, q: false }, { s: 2023, rapm: 2, rapm3: null, q: true }], '3');
  assert.deepEqual(t.bars, [{ s: 2022, v: 4, low: false }]);
});
