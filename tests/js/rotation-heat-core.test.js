const test = require('node:test');
const assert = require('node:assert');
const { rows, hiddenCount, seasonsFor, cellText, quarterOf } = require('../../docs/rotation-heat-core.js');

const p = (code, gp, mpg) => ({ code, name: 'N ' + code, gp, gs: 1, mpg, heat: new Array(40).fill(50) });
const SUM = { season: 2025, teams: { OLY: { games: 40, players: [p('A', 38, 28), p('B', 2, 20), p('C', 10, 12), p('D', 1, 3)] } } };

test('rows drops players under 3 games, keeping order', () => {
  assert.deepStrictEqual(rows(SUM, 'OLY').map(r => r.code), ['A', 'C']);
});
test('rows with all keeps everyone', () => {
  assert.deepStrictEqual(rows(SUM, 'OLY', { all: true }).map(r => r.code), ['A', 'B', 'C', 'D']);
});
test('rows is empty for an absent team or summary', () => {
  assert.deepStrictEqual(rows(SUM, 'PAN'), []);
  assert.deepStrictEqual(rows(null, 'OLY'), []);
});
test('hiddenCount counts players under 3 games', () => {
  assert.strictEqual(hiddenCount(SUM, 'OLY'), 2);
  assert.strictEqual(hiddenCount(SUM, 'PAN'), 0);
});
test('cellText reads minute and share', () => {
  assert.strictEqual(cellText('S. Vezenkov', 23, 72), 'S. Vezenkov · minute 23 · on court in 72% of games');
});
test('quarterOf maps 1-based minutes', () => {
  assert.deepStrictEqual([1, 10, 11, 20, 21, 30, 31, 40].map(quarterOf), [1, 1, 2, 2, 3, 3, 4, 4]);
});
test('when nobody has 3 games, rows shows everyone and there is nothing to toggle', () => {
  const early = { teams: { OLY: { games: 1, players: [p('A', 2, 20), p('B', 1, 5)] } } };
  assert.deepStrictEqual(rows(early, 'OLY').map(r => r.code), ['A', 'B']);
  assert.strictEqual(hiddenCount(early, 'OLY'), 0);
});
test('seasonsFor lists a team newest first, [] when absent', () => {
  const idx = { OLY: [2007, 2025, 2010], DUB: [2025, 2026] };
  assert.deepStrictEqual(seasonsFor(idx, 'OLY'), [2025, 2010, 2007].sort((a, b) => b - a));
  assert.deepStrictEqual(seasonsFor(idx, 'XXX'), []);
  assert.deepStrictEqual(seasonsFor(null, 'OLY'), []);
});
