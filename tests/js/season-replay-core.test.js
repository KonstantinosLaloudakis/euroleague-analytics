/* The numbers behind the season replay card (season-replay-core.js). */
const test = require('node:test');
const assert = require('node:assert/strict');
const R = require('../../docs/season-replay-core.js');

/* A club: results and the offence and defence after each game. */
const club = (t, w, o, d) => ({ t, w, o, d });
const flat = (t, n, o, d) => club(t, 'W'.repeat(n), Array(n).fill(o), Array(n).fill(d));

test('games: the most games of any team', () => {
  assert.equal(R.games({ teams: [flat('AAA', 3, 1, 1), flat('BBB', 7, 1, 1)] }), 7);
  assert.equal(R.games({ teams: [] }), 0);
});

test('at: the position and record after n games', () => {
  const t = club('AAA', 'WLW', [100, 105, 110], [90, 95, 99]);
  assert.deepEqual(R.at(t, 2), { n: 2, o: 105, d: 95, w: 1, l: 1, over: false });
  assert.deepEqual(R.at(t, 3), { n: 3, o: 110, d: 99, w: 2, l: 1, over: false });
});

test('at: a team with 10 of 24 games is over at 11 and keeps its position', () => {
  const t = flat('AAA', 10, 111, 109);
  assert.equal(R.at(t, 10).over, false);
  assert.deepEqual(R.at(t, 11), { n: 10, o: 111, d: 109, w: 10, l: 0, over: true });
  assert.deepEqual(R.at(t, 24), R.at(t, 11));
});

test('at: no position without a rating', () => {
  const t = club('AAA', 'WL', [null, 105], [null, 95]);
  assert.equal(R.at(t, 1), null);
  assert.equal(R.at(t, 2).o, 105);
  assert.equal(R.at(club('BBB', '', [], []), 1), null);
});

test('ranges: fit every position from game 5 on, with a point of room', () => {
  const t = club('AAA', 'WWWWWWW', [60, 70, 80, 90, 100, 112, 104], [200, 1, 1, 1, 95, 99, 90]);
  assert.equal(R.EARLY, 5);
  assert.deepEqual(R.ranges({ teams: [t] }), { o: [99, 113], d: [89, 100] });
});

test('ranges: a 3-game season uses all its games', () => {
  const t = club('AAA', 'WWW', [60, 70, null], [90, 100, null]);
  const u = club('BBB', 'WWW', [80, 75, 85], [110, 95, 105]);
  assert.deepEqual(R.ranges({ teams: [t, u] }), { o: [59, 86], d: [89, 111] });
});

test('trail: the club\u2019s positions from game 5 on, none before it', () => {
  const t = club('AAA', 'WWWWWWW', [60, 70, 80, 90, 100, 112, 104], [90, 90, 90, 90, 95, 99, 90]);
  const data = { teams: [t] };
  assert.equal(R.start(data), 5);
  assert.deepEqual(R.trail(data, t, 4), []);
  assert.deepEqual(R.trail(data, t, 6).map(p => p.o), [100, 112]);
  const out = flat('BBB', 6, 1, 1);
  assert.deepEqual(R.trail({ teams: [t, out] }, out, 7).map(p => p.n), [5, 6]);
});

test('trail: from game 1 in a season with fewer than 5 games', () => {
  const t = club('AAA', 'WWW', [60, null, 80], [90, null, 90]);
  assert.equal(R.start({ teams: [t] }), 1);
  assert.deepEqual(R.trail({ teams: [t] }, t, 3).map(p => p.o), [60, 80]);
});

test('place: better offence to the right, better (lower) defence on top, outside points at the edge', () => {
  const r = { o: [100, 120], d: [90, 110] };
  assert.deepEqual(R.place({ o: 115, d: 95 }, r), { x: 0.75, y: 0.25 });
  assert.equal(R.place({ o: 100, d: 90 }, r).y, 0);
  assert.deepEqual(R.place({ o: 130, d: 80 }, r), { x: 1, y: 0 });
  assert.deepEqual(R.place({ o: 50, d: 150 }, r), { x: 0, y: 1 });
});

test('follow: the champion, else the best final net rating, ties by code', () => {
  const data = { teams: [flat('ZZZ', 2, 120.3, 110.1), flat('BBB', 2, 110.3, 100.1), flat('CCC', 2, 100, 100)] };
  assert.equal(R.follow(data, 'CCC'), 'CCC');
  assert.equal(R.follow(data, 'XXX'), 'BBB');   // ZZZ and BBB are both +10.2
  assert.equal(R.follow(data, null), 'BBB');
  assert.equal(R.follow({ teams: [club('AAA', 'W', [null], [null]), flat('BBB', 1, 90, 100)] }, null), 'BBB');
});

test('sentence: record and ratings after the game shown', () => {
  const t = club('OLY', 'WWWLWWLWWWLW', Array(12).fill(118.2), Array(12).fill(110.06));
  assert.equal(R.sentence('Olympiacos', t, 12), 'Olympiacos after 12 games: 9–3, offence 118.2, defence 110.1');
  assert.equal(R.sentence('Olympiacos', t, 1), 'Olympiacos after 1 game: 1–0, offence 118.2, defence 110.1');
  assert.equal(R.sentence('Olympiacos', t, 30), R.sentence('Olympiacos', t, 12));
  assert.equal(R.sentence('Olympiacos', club('OLY', 'W', [null], [null]), 1), '');
});
