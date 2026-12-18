const test = require('node:test');
const assert = require('node:assert');
const { RACE_PALETTE, RACE_OTHER, raceSeries } = require('../../docs/race-colours.js');

function ladder(round, names) {
  return names.map((p, i) => ({ round, player: p, team: 'T' + p, score: 100 - i, rank: i + 1 }));
}

test('current ladder first, in rank order; dropped-out players after, most recent first', () => {
  const rows = [
    ...ladder(5, ['A', 'B', 'C']),
    ...ladder(6, ['B', 'A', 'D']),
    ...ladder(7, ['D', 'B', 'E']),
  ];
  assert.deepStrictEqual(raceSeries(rows).map(s => s.player), ['D', 'B', 'E', 'A', 'C']);
});

test('a stale high score does not outrank the current ladder', () => {
  const rows = [
    { round: 5, player: 'OLD', team: 'X', score: 99, rank: 1 },
    { round: 6, player: 'NEW', team: 'Y', score: 70, rank: 1 },
  ];
  assert.deepStrictEqual(raceSeries(rows).map(s => s.player), ['NEW', 'OLD']);
});

test('first 8 get the palette in fixed order, the rest share the muted grey', () => {
  const names = 'ABCDEFGHIJK'.split('');
  const s = raceSeries(ladder(10, names));
  assert.deepStrictEqual(s.slice(0, 8).map(x => x.colour), RACE_PALETTE);
  assert.ok(s.slice(8).every(x => x.colour === RACE_OTHER && x.other));
  assert.ok(s.slice(0, 8).every(x => !x.other));
  assert.strictEqual(new Set(s.slice(0, 8).map(x => x.colour)).size, 8);
});

test('teammates get different colours', () => {
  const rows = ladder(8, ['A', 'B', 'C']).map(r => ({ ...r, team: 'OLY' }));
  const colours = raceSeries(rows).map(s => s.colour);
  assert.strictEqual(new Set(colours).size, 3);
});

test('colour belongs to the player: showing only the top 5 keeps the same colours', () => {
  const s = raceSeries(ladder(9, 'ABCDEFGHIJ'.split('')));
  const top5 = s.slice(0, 5);
  top5.forEach((x, i) => assert.strictEqual(x.colour, RACE_PALETTE[i]));
});

test('rounds come out sorted with matching scores, team from the latest round', () => {
  const rows = [
    { round: 7, player: 'A', team: 'NEW', score: 80, rank: 2 },
    { round: 5, player: 'A', team: 'OLD', score: 70, rank: 4 },
  ];
  const [a] = raceSeries(rows);
  assert.deepStrictEqual(a.rounds, [5, 7]);
  assert.deepStrictEqual(a.scores, [70, 80]);
  assert.strictEqual(a.team, 'NEW');
});
