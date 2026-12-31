const test = require('node:test');
const assert = require('node:assert/strict');
const { json } = require('./page-harness.js');
const C = require('../../docs/fouls-drawn-core.js');

const file = s => json('fouls_drawn/' + s + '.json');
const hifi = () => file(2025).players.find(p => p.n.startsWith('HIFI,'));
const near = (got, want) => assert.ok(Math.abs(got - want) < 0.01, got + ' is not ' + want);
const INDEX = { seasons: [2025, 2024, 2003], all: [2026, 2025, 2024, 2003], open: true };

test('Hifi, 2025-26: per 40 minutes, the luck range and the difference', () => {
  const p = hifi(), r = C.rates(p);
  near(r.per40, 10.05);
  near(C.luck(p), 1.33);
  assert.equal(r.diff, r.per40 - r.exp);
  near(r.ft, p.k[0] / p.m * 40);
  near(r.ft + r.off + r.other, r.per40);
});

test('unknown is null: no expected figure, no kinds, no minutes', () => {
  const r = C.rates({ fd: 4, m: 40, k: null, exp: null });
  assert.deepEqual(r, { per40: 4, exp: null, diff: null, ft: null, off: null, other: null });
  assert.equal(C.rates({ fd: 0, m: 0, k: [0, 0, 0], exp: 3 }).per40, null);
});

test('a career\u2019s kinds are over the minutes that have them', () => {
  const r = C.rates({ fd: 300, m: 4000, km: 2000, k: [100, 10, 90], exp: 4 });
  assert.equal(r.per40, 3);
  assert.equal(r.ft, 2);
});

test('no luck range under five games', () => {
  const p = Object.assign({}, hifi(), { g: 4 });
  assert.equal(C.luck(p), null);
  assert.notEqual(C.luck(Object.assign({}, hifi(), { g: 5 })), null);
});

test('a season lists its listed players, a career file all of its own', () => {
  const s = file(2025);
  assert.equal(C.listRows(s).length, s.players.filter(p => p.l).length);
  const c = json('fouls_drawn/career.json');
  assert.equal(C.listRows(c).length, c.players.length);
});

test('a traded player is one row with both clubs', () => {
  const rows = C.listRows({ players: [{ c: 'T', n: 'DOE, JOHN', t: ['OLY', 'PAN'], g: 20, m: 500, fd: 50, s: [1, 1, 1], k: null, l: true, exp: null }] });
  assert.equal(rows.length, 1);
  assert.deepEqual(rows[0].clubs, ['OLY', 'PAN']);
});

test('unknown figures are last in both directions, ties are by name', () => {
  const rows = [{ name: 'B', diff: null }, { name: 'D', diff: 1 }, { name: 'A', diff: null }, { name: 'C', diff: 1 }, { name: 'E', diff: 2 }];
  assert.equal(C.sortRows(rows, 'diff', false).map(r => r.name).join(''), 'ECDAB');
  assert.equal(C.sortRows(rows, 'diff', true).map(r => r.name).join(''), 'CDEAB');
  assert.equal(rows[0].name, 'B', 'the list given is not changed');
});

test('search by name, without accents and in small letters', () => {
  const rows = [{ name: 'DONČIĆ, LUKA' }, { name: 'HIFI, NADIR' }];
  assert.equal(C.findPlayers(rows, 'doncic')[0].name, 'DONČIĆ, LUKA');
  assert.equal(C.findPlayers(rows, 'nadir hi')[0].name, 'HIFI, NADIR');
  assert.equal(C.findPlayers(rows, '  ').length, 2);
  assert.equal(C.findPlayers(rows, 'zzz').length, 0);
});

test('the address', () => {
  assert.deepEqual(C.parseParams('', INDEX), { season: 2025, sort: 'per40', asc: false, q: '' });
  assert.deepEqual(C.parseParams('?season=career&sort=fd&asc=1&q=Nadir%20Hifi', INDEX), { season: 'career', sort: 'fd', asc: true, q: 'Nadir Hifi' });
  assert.equal(C.parseParams('?season=2026', INDEX).season, 2026, 'a season with nobody listed can be asked for');
  assert.equal(C.parseParams('?season=1998&sort=nonsense', INDEX).season, 2025);
  assert.equal(C.parseParams('?sort=nonsense', INDEX).sort, 'per40');
  assert.equal(C.parseParams('?season=2003&sort=ft', INDEX).sort, 'per40', 'no kinds before play-by-play');
  assert.equal(C.parseParams('?season=2024&sort=ft', INDEX).sort, 'ft');
  assert.equal(C.parseParams('?season=career&sort=off', INDEX).sort, 'off');
  assert.equal(C.parseParams('', { seasons: [], all: [2026] }).season, 2026);
  const state = { season: 2003, sort: 'diff', asc: true, q: 'a&b c' };
  assert.deepEqual(C.parseParams(C.buildQuery(state), INDEX), state);
  assert.equal(C.buildQuery({ season: 2025, sort: 'per40', asc: false, q: '' }), '?season=2025');
});

test('the line for the player page', () => {
  assert.equal(C.careerLine({ fd: 410, m: 2000 }), 'Fouled 8.2 times per 40 minutes, career');
});
