const test = require('node:test');
const assert = require('node:assert/strict');
const A = require('../../docs/awards-core.js');

const row = (s, a, c, n, t) => ({ s, a, c, n: n || c, t: t || 'AAA' });
const INDEX = {
  first: 2004, numbers_from: 2007, not_awarded: [2019],
  rows: [   // newest first, then award order, as built
    row(2020, 'mvp', 'P1', 'ONE, A'), row(2020, 'first', 'P1', 'ONE, A'), row(2020, 'first', 'P2', 'TWO, B'), row(2020, 'second', 'P3', 'THREE, C'),
    row(2020, 'coach', 'C1', 'Some Coach'),
    row(2018, 'mvp', 'P2', 'TWO, B'),
    row(2004, 'mvp', null, 'Old Player'), row(2004, 'first', null, 'Old Player'),
  ],
  titles: { P2: [[2018, 'AAA'], [2020, 'AAA']], P9: [[2018, 'AAA']] },
  names: { P2: 'TWO, B', P9: 'NINE, I' },
};
const DETAILS = {
  2020: { lists: { pir: { n: 1, top: [] } }, win: { mvp: [{ gp: 30, pir: [20, 1] }], first: [{ gp: 30, pir: [20, 1] }, { gp: 29, pir: [18, 2] }], second: [{ gp: 28, pir: [15, 5] }] } },
};

test('parseAward: the address, anything unknown is the MVP tab', () => {
  for (const q of ['', '?award=xyz', '?award=', '?x=1']) assert.equal(A.parseAward(q), 'mvp', q);
  assert.equal(A.parseAward('?award=most'), 'most');
  for (const q of ['?award=all', '?award=first', '?award=second']) assert.equal(A.parseAward(q), 'all', q);
  for (const [key] of A.AWARDS) if (key !== 'first' && key !== 'second') assert.equal(A.parseAward('?award=' + key), key);
});

test('the awards, in their order, and their addresses', () => {
  assert.deepEqual(A.AWARDS.map(a => a[0]), ['mvp', 'f4mvp', 'first', 'second', 'defender', 'rising', 'scorer', 'coach']);
  assert.equal(A.url('scorer'), 'awards.html?award=scorer');
  assert.equal(A.url('second'), 'awards.html?award=all');
  assert.equal(A.url('most'), 'awards.html?award=most');
});

test('rows: newest first, winners paired with their numbers, 2019-20 not awarded', () => {
  const rows = A.rows(INDEX, DETAILS, 'mvp');
  assert.deepEqual(rows.map(r => r.season), [2020, 2019, 2018, 2004]);
  assert.equal(rows[1].notAwarded, true);
  assert.deepEqual(rows[0].winners, [{ row: INDEX.rows[0], x: { gp: 30, pir: [20, 1] } }]);
  assert.equal(rows[0].lists, DETAILS[2020].lists);
  assert.equal(rows[2].winners[0].x, null);     // a season missing from details
  assert.equal(rows[2].lists, null);
});

test('rows: All-EuroLeague takes both teams, each with its own numbers; a season without the award has no row', () => {
  const rows = A.rows(INDEX, DETAILS, 'all');
  assert.deepEqual(rows.map(r => r.season), [2020, 2019, 2004]);
  assert.deepEqual(rows[0].winners.map(w => [w.row.a, w.row.c, w.x.pir[0]]), [['first', 'P1', 20], ['first', 'P2', 18], ['second', 'P3', 15]]);
});

const mvp = (season, pir, impact) => ({ season, winners: [{ row: {}, x: { gp: 20, ...(pir ? { pir } : {}), ...(impact ? { impact } : {}) } }] });

test('headline: counts only the MVPs that have numbers', () => {
  const rows = [mvp(2020, [20, 1], [3, 11]), mvp(2019), { season: 2018, notAwarded: true }, mvp(2009, [18, 4], [4, 10]), mvp(2008, [17, 1], [5, 1]),
    { season: 2004, winners: [{ row: {}, x: null }] }];
  assert.equal(A.headline(rows), '2 of 3 MVPs since 2008-09 also led the league in PIR, and 2 of 3 were in the top ten by impact.');
});

test('headline: one MVP, no impact place, nothing to count', () => {
  assert.equal(A.headline([mvp(2007, [20, 1], [3, 2])]), '1 of 1 MVP since 2007-08 also led the league in PIR, and 1 of 1 was in the top ten by impact.');
  assert.equal(A.headline([mvp(2007, [20, 2], [3, null]), mvp(2008, [20, 1])]), '1 of 2 MVPs since 2007-08 also led the league in PIR.');
  assert.equal(A.headline([mvp(2008, [20, 1], [3, 2]), mvp(2007, [20, 2], [3, null])]),
    '1 of 2 MVPs since 2007-08 also led the league in PIR, and 1 of the 1 with an impact place was in the top ten by impact.');
  assert.equal(A.headline([{ season: 2004, winners: [{ row: {}, x: null }] }]), '');
  assert.equal(A.headline([]), '');
});

test('numbers: value and place, per award', () => {
  assert.equal(A.numbers('mvp', { gp: 15, pir: [15.7, 13], impact: [5.66, 2] }), '15.7 PIR · 13th');
  assert.equal(A.numbers('mvp', { gp: 4, pir: [15.7, null] }), '15.7 PIR · too few games to rank');
  assert.equal(A.numbers('first', { gp: 15, pir: [20, 1] }), '20.0 PIR · 1st');
  assert.equal(A.numbers('impact', { gp: 15, impact: [5.66, 2] }), 'Impact +5.66 · 2nd');
  assert.equal(A.numbers('impact', { gp: 15, impact: [-0.5, null] }), 'Impact −0.50 · too few games to rank');
  assert.equal(A.numbers('defender', { gp: 15, def: [4.85, 1] }), 'Defensive impact +4.85 · 1st');
  assert.equal(A.numbers('rising', { gp: 13, young: [16.3, null] }), '16.3 PIR · too few games to rank');
  assert.equal(A.numbers('scorer', { gp: 30, pts: [19.4, 1] }), '19.4 points · 1st');
  assert.equal(A.numbers('f4mvp', { gp: 2, f4: [15.5, 10], pts: 15 }), '15.0 points, 15.5 PIR · 10th');
  assert.equal(A.numbers('coach', { w: 31, l: 12, finish: 'title', rating: 7.73, place: 1, of: 20 }), '31–12 · Champions · rating +7.7, 1st of 20');
  assert.equal(A.numbers('coach', { w: 3, l: 2, finish: 'po', rating: null, place: null, of: 20 }), '3–2 · Playoffs');
});

test('lines: what stands beside a winner, the second line apart', () => {
  assert.deepEqual(A.lines('mvp', { gp: 15, pir: [15.7, 13], impact: [5.66, 2] }), ['15.7 PIR · 13th', 'Impact +5.66 · 2nd']);
  assert.deepEqual(A.lines('defender', { gp: 15, def: [4.85, 1] }), ['Defensive impact +4.85 · 1st', '']);
  assert.deepEqual(A.lines('coach', { w: 31, l: 12, finish: 'title', rating: 7.73, place: 1, of: 20 }), ['31–12 · Champions', 'rating +7.7, 1st of 20']);
  assert.deepEqual(A.lines('coach', { w: 3, l: 2, finish: 'po', rating: null, place: null, of: 20 }), ['3–2 · Playoffs', '']);
  assert.deepEqual(A.lines('coach', null), ['', '']);
  assert.deepEqual(A.lines('mvp', null), ['', '']);
});

test('numbers: nothing for a missing number', () => {
  for (const key of ['mvp', 'first', 'impact', 'defender', 'rising', 'scorer', 'f4mvp', 'coach']) {
    for (const x of [null, undefined, {}, { gp: 0 }]) assert.equal(A.numbers(key, x), '', key);
  }
});

test('most honours: awards and titles by player, coaches apart', () => {
  const list = A.mostHonours(INDEX);
  assert.deepEqual(list.map(p => [p.code, p.name, p.total, p.titles]), [
    ['P2', 'TWO, B', 4, 2],        // 1 MVP, 1 First Team, 2 titles
    ['P1', 'ONE, A', 2, 0],
    [null, 'Old Player', 2, 0],    // 1 MVP: as many as P1, and after it by surname
    ['P9', 'NINE, I', 1, 1],       // a champion without an award
    ['P3', 'THREE, C', 1, 0],
  ]);
  assert.deepEqual(list[0].counts, { mvp: 1, f4mvp: 0, first: 1, second: 0, defender: 0, rising: 0, scorer: 0 });
});

test('most honours: a name without a code sorts by surname, like the others', () => {
  const index = { rows: [row(2020, 'mvp', null, 'Aaron Zulu'), row(2019, 'mvp', 'B', 'BAKER, C')], titles: {}, names: {} };
  assert.deepEqual(A.mostHonours(index).map(p => p.name), ['BAKER, C', 'Aaron Zulu']);
});

test('most honours: on an equal total the MVPs decide first', () => {
  const index = { rows: [row(2020, 'first', 'A', 'AAA, A'), row(2019, 'mvp', 'Z', 'ZZZ, Z')], titles: {}, names: {} };
  assert.deepEqual(A.mostHonours(index).map(p => p.code), ['Z', 'A']);
});

test('a finish of the season without a Final Four has that season’s words', () => {
  const x = finish => ({ w: 3, l: 2, finish, rating: null, place: null, of: 24 });
  assert.equal(A.numbers('coach', x('ff'), 2000), '3–2 · Semifinals');
  assert.deepEqual(A.lines('coach', x('ts'), 2000), ['3–2 · Round of 16', '']);
  assert.deepEqual(A.lines('coach', x('ff'), 2004), ['3–2 · Final Four', '']);
});
