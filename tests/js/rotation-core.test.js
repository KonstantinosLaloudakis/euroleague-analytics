const test = require('node:test');
const assert = require('node:assert');
const { clock, ticks, groups, fmtMin, fmtPm, runText } = require('../../docs/rotation-core.js');

test('clock: time remaining in the period', () => {
  assert.deepStrictEqual(clock(0, 2400), { period: 1, label: 'Q1 10:00' });
  assert.deepStrictEqual(clock(600, 2400), { period: 2, label: 'Q2 10:00' });
  assert.deepStrictEqual(clock(2399, 2400), { period: 4, label: 'Q4 0:01' });
  assert.deepStrictEqual(clock(435, 2400), { period: 1, label: 'Q1 2:45' });
});

test('clock: overtime periods are 5 minutes', () => {
  assert.deepStrictEqual(clock(2400, 2700), { period: 5, label: 'OT1 5:00' });
  assert.deepStrictEqual(clock(2518, 2700), { period: 5, label: 'OT1 3:02' });
  assert.deepStrictEqual(clock(2700, 3000), { period: 6, label: 'OT2 5:00' });
});

test('ticks: period starts, with OT when len > 2400', () => {
  assert.deepStrictEqual(ticks(2400).map(t => t.sec), [0, 600, 1200, 1800]);
  assert.deepStrictEqual(ticks(2400).map(t => t.label), ['Q1', 'Q2', 'Q3', 'Q4']);
  assert.deepStrictEqual(ticks(3000).map(t => t.sec), [0, 600, 1200, 1800, 2400, 2700]);
  assert.deepStrictEqual(ticks(3000).slice(4).map(t => t.label), ['OT1', 'OT2']);
});

test('groups: team a then b, file order kept', () => {
  const f = { ta: 'OLY', tb: 'PAN', players: [
    { name: 'A', t: 'a' }, { name: 'B', t: 'a' }, { name: 'C', t: 'b' }] };
  const g = groups(f);
  assert.deepStrictEqual(g.map(x => [x.team, x.code, x.players.map(p => p.name)]),
    [['a', 'OLY', ['A', 'B']], ['b', 'PAN', ['C']]]);
});

test('groups: empty team still listed safely', () => {
  assert.deepStrictEqual(groups({ ta: 'X', tb: 'Y', players: [] }).map(g => g.players.length), [0, 0]);
});

test('fmtMin and fmtPm', () => {
  assert.strictEqual(fmtMin(2052), '34:12');
  assert.strictEqual(fmtMin(65), '1:05');
  assert.strictEqual(fmtMin(0), '0:00');
  assert.strictEqual(fmtPm(5), '+5');
  assert.strictEqual(fmtPm(0), '0');
  assert.strictEqual(fmtPm(-3), '\u22123');
});

test('runText: start - end with +/-', () => {
  assert.strictEqual(runText([0, 1035, 4], 2400), 'Q1 10:00 \u2013 Q2 2:45 \u00b7 +4');
  assert.strictEqual(runText([2400, 2700, -2], 2700), 'OT1 5:00 \u2013 OT1 0:00 \u00b7 \u22122');
});

test('runText: a run ending on a period boundary reads 0:00 of the period just played', () => {
  assert.strictEqual(runText([1200, 1800, 0], 2400), 'Q3 10:00 \u2013 Q3 0:00 \u00b7 0');
  assert.strictEqual(runText([1800, 2400, 1], 2400), 'Q4 10:00 \u2013 Q4 0:00 \u00b7 +1');
});

const { labels, lineups } = require('../../docs/rotation-core.js');

test('labels: the surname, with an initial for two of a team who share one', () => {
  assert.deepEqual(labels([
    { t: 'a', name: 'JONES, CARLIK' }, { t: 'a', name: 'JONES, TYRIQUE' }, { t: 'b', name: 'JONES, KAI' },
    { t: 'b', name: "O'NEAL, JERMAINE" }, { t: 'b', name: 'CARTER, JOSH' }, { t: 'b', name: 'CARTER, JUSTIN' },
    { t: 'a', name: 'NONAME' },
  ]), ['C. Jones', 'T. Jones', 'Jones', "O'Neal", 'Jo. Carter', 'Ju. Carter', 'NONAME']);
});

test('lineups: the file\u2019s entries with names in alphabetical order, home first', () => {
  const players = ['E, X', 'D, X', 'C, X', 'B, X', 'A, X'].map(name => ({ t: 'a', name }));
  const file = { ta: 'AAA', tb: 'BBB', players, lu: { a: [{ p: [0, 1, 2, 3, 4], s: 125, n: -3 }], b: [] } };
  assert.deepEqual(lineups(file), [{ team: 'a', code: 'AAA', names: ['A', 'B', 'C', 'D', 'E'], sec: 125, n: -3 }]);
  assert.equal(lineups({ ta: 'AAA', tb: 'BBB', players }), null);   // a file from before lineups
});
