/* "Opponents' shots with him on court" on the On/Off page: its model and sentences (made-up numbers). */
const test = require('node:test');
const assert = require('node:assert/strict');
const Core = require('../../docs/shots-allowed-core.js');

const player = over => Object.assign({ on: 11557, off: 8360, pts: [-3.9, 1.9, 1], q: [-0.8, 0.4, 1], rim: [-3.3, 1.1, 1] }, over);
const file = (players, over) => Object.assign({
  season: 2040, listed: 376, min: 2000, check: {}, players,
  marked: {
    pts: [['T', 'TALL, TOM', -1]],
    q: [['A', 'AAA, <AL>', 1], ['T', 'TALL, TOM', -1]],
    rim: [],
  },
}, over);
const model = over => Core.model(file({ T: player(over) }), 'T');
const words = m => m.lines.map(l => l.before + l.strong + l.after);
const OUTSIDE = 'A difference outside its luck range is not always marked "Beyond chance": among 376 players about 1 in 20 land outside by luck '
  + 'alone, so only the clearest cases are.';

test('Tavares: three lines in words, three ranges, three chips, no excuse', () => {
  const m = model({});
  assert.equal(m.listed, true);
  assert.equal(m.sub, 'With him on court against without him. Career, all seasons since 2007-08. Garbage time is always left out.');
  assert.deepEqual(words(m), [
    'Opponents score 3.9 points fewer per 50 shots',
    'Their shots are worth 0.8 expected points less per 50 shots, from where they are taken',
    '3.3 fewer of every 100 shots are at the rim']);
  assert.deepEqual(m.lines.map(l => l.strong), ['3.9 points fewer', '0.8 expected points less', '3.3 fewer']);
  assert.deepEqual(m.lines.map(l => l.luck), ['1.9', '0.4', '1.1'].map(x => `luck alone: about \u00B1${x}`));
  assert.deepEqual(m.lines.map(l => [l.beyond, l.say]), [[true, null], [true, null], [true, null]]);
  assert.equal(m.outside, null);
  assert.equal(m.based, 'Based on 11,557 opponent shots with him on court and 8,360 without.');
  assert.equal(m.note, 'Each opposing shooter is compared with himself, in the same season, with this player on court and without him. '
    + 'Free throws, turnovers and rebounds are not counted. A player cannot be fully told apart from the teammates he defends with. '
    + 'This is what happened, not a forecast.');
});

test('more instead of fewer for a positive difference', () => {
  assert.deepEqual(words(model({ pts: [2, 1.9], q: [0.5, 0.4], rim: [1, 1.1] })), [
    'Opponents score 2.0 points more per 50 shots',
    'Their shots are worth 0.5 expected points more per 50 shots, from where they are taken',
    '1.0 more of every 100 shots are at the rim']);
});

test('0.0 has words of its own that name the other side, never a sign and no sentence of its own', () => {
  for (const zero of [0, -0, 0.04]) {
    const m = model({ pts: [zero, 1.9], q: [zero, 0.4], rim: [zero, 0] });
    assert.deepEqual(words(m), [
      'Opponents score as many points per 50 shots as without him',
      'Their shots are worth the same as without him, from where they are taken',
      'As many of every 100 shots are at the rim as without him']);
    assert.deepEqual(m.lines.map(l => l.strong), ['as many points', 'the same', 'As many']);
    assert.deepEqual(m.lines.map(l => l.luck), ['1.9', '0.4', '0.0'].map(x => `luck alone: about \u00B1${x}`));
    assert.deepEqual(m.lines.map(l => [l.beyond, l.say]), Array(3).fill([false, null]));
    assert.equal(m.outside, null);
  }
  for (const text of words(model({ pts: [-2, 1], q: [1, 1], rim: [0, 1] }))) assert.doesNotMatch(text, /[+\u2212]|-\d/);
});

test('a 0.0 line never calls for the sentence outside the range, whatever its range and mark', () => {
  const chips = { pts: [-3.9, 1.9, 1], q: [-0.8, 0.4, 1] };
  for (const rim of [[0, 1.1], [0, 0], [0, 0, 1], [0.04, 0, 1]]) {
    const m = model(Object.assign({ rim }, chips));
    assert.deepEqual([m.lines[2].beyond, m.lines[2].say], [false, null]);
    assert.equal(m.outside, null);
  }
  // another line outside its range without a mark still calls for it
  assert.equal(model({ pts: [-3.9, 1.9], rim: [0, 0] }).outside, OUTSIDE);
});

test('inside the range as printed: this could be luck; outside without a mark: the sentence once', () => {
  const inside = model({ pts: [-1.9, 1.9], q: [0.4, 0.4], rim: [-1, 1.1] });
  assert.deepEqual(inside.lines.map(l => [l.beyond, l.say]), Array(3).fill([false, 'This could be luck.']));
  assert.equal(inside.outside, null);
  const one = model({ pts: [-2.7, 3], q: [-1.7, 0.8, 1], rim: [-2.8, 2.2] });
  assert.deepEqual(one.lines.map(l => [l.beyond, l.say]), [[false, 'This could be luck.'], [true, null], [false, null]]);
  assert.equal(one.outside, OUTSIDE);
  const all = model({ pts: [-3.9, 1.9], q: [-0.8, 0.4], rim: [-3.3, 1.1] });
  assert.equal(all.outside, OUTSIDE);
  assert.deepEqual(all.lines.map(l => l.say), [null, null, null]);
});

test('not listed: one line with the minimum and no numbers', () => {
  const m = Core.model(file({}), 'T');
  assert.deepEqual(m, { listed: false, line: 'No number for this player: it takes 2,000 opponent shots with him on court and 2,000 without, '
    + 'counting only seasons at a club with 150 of each.' });
  assert.equal(Core.model(file({}), 'toString').listed, false);
});

test('lists by measure and side, empty ones left out, no numbers', () => {
  const lists = Core.markedLists(file({}));
  assert.deepEqual(lists, [
    { head: 'Opponents scored less', players: [{ code: 'T', name: 'TALL, TOM' }] },
    { head: 'Shots worth less', players: [{ code: 'T', name: 'TALL, TOM' }] },
    { head: 'Shots worth more', players: [{ code: 'A', name: 'AAA, <AL>' }] }]);
  const all = [['A', 'A, A', -1], ['B', 'B, B', 1]];
  assert.deepEqual(Core.markedLists(file({}, { marked: { pts: all, q: all, rim: all } })).map(l => l.head),
    ['Opponents scored less', 'Opponents scored more', 'Shots worth less', 'Shots worth more', 'Fewer shots at the rim', 'More shots at the rim']);
  assert.equal(Core.markedLists(file({}, { marked: { pts: [], q: [], rim: [] } })), null);
});

test('a missing or other-shaped file gives null', () => {
  const teammates = { season: 2040, listed: 311, min: 2000, players: {}, marked: [] };
  for (const bad of [null, {}, { players: {} }, teammates, file({}, { min: '2000' }), file({}, { marked: { pts: [], q: [] } })]) {
    assert.equal(Core.model(bad, 'T'), null);
    assert.equal(Core.markedLists(bad), null);
  }
  for (const entry of [null, {}, player({ q: undefined }), player({ rim: ['1', 2] }), player({ on: undefined })]) {
    assert.equal(Core.model(file({ T: entry }), 'T'), null);
  }
});
