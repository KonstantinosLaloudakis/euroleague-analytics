/* LocalPlayersCore on a small made-up index, so nothing here changes with the games being played. */
const test = require('node:test');
const assert = require('node:assert/strict');
const L = require('../../docs/local-players-core.js');

const club = (s, t, b, k, of, f) => ({ s, t, b, n: b, p: b, k, of, f: f || 'rs' });

function make(more) {
  return Object.assign({
    seasons: [2007, 2008, 2009], open: 2009, steady: ['OLY', 'MAD'],
    trend: [{ s: 2007, b: 0.316, n: 0.39, p: 0.27, st: 0.314 }, { s: 2008, b: 0.351, n: 0.407, p: 0.33, st: 0.393 },
      { s: 2009, b: 0.169, n: 0.215, p: 0.15, st: 0.146 }],
    clubs: [club(2007, 'MAD', 0.3, 2, 2), club(2007, 'OLY', 0.5, 1, 2, 'title'), club(2008, 'MAD', 0.4, 2, 2, 'title'), club(2008, 'ZAL', 0.63, 1, 2),
      club(2009, 'OLY', 0.2, 1, 2, 'playing'), club(2009, 'ZAL', 0.1, 2, 2, 'playing')],
    origins: {
      2007: [['USA', 0.24], ['ESP', 0.2], ['GRE', 0.1]],
      2009: [['USA', 0.4], ['FRA', 0.1], ['A', 0.09], ['B', 0.08], ['C', 0.07], ['D', 0.06], ['E', 0.05], ['F', 0.04], ['G', 0.03], ['H', 0.02], ['ESP', 0.01], ['I', 0.01]],
    },
    countries: { USA: 'USA', ESP: 'Spain', FRA: 'France', GRE: 'Greece' },
    unknown: [],
  }, more);
}
/* OLY and MAD in all three seasons. */
const EVERY = [2007, 2008, 2009].flatMap(s => [club(s, 'OLY', 0.5, 1, 2), club(s, 'MAD', 0.3, 2, 2)]);

test('parseQuery takes a season and a club of the history, else the latest season and its most local club', () => {
  const index = make();
  assert.deepEqual(L.parseQuery('?season=2008&team=MAD', index), { season: 2008, team: 'MAD' });
  assert.deepEqual(L.parseQuery('?season=2008&team=OLY', index), { season: 2008, team: 'OLY' });   // did not play it: kept
  assert.deepEqual(L.parseQuery('?season=2008', index), { season: 2008, team: 'ZAL' });
  for (const q of ['', '?season=1999&team=XXX', '?season=abc', '?season=2009.0&team=']) assert.deepEqual(L.parseQuery(q, index), { season: 2009, team: 'OLY' }, q);
  assert.deepEqual(L.parseQuery('?season=2007&team=zal', index), { season: 2007, team: 'ZAL' });
});

test('url', () => {
  assert.equal(L.url(2010, 'ZAL'), 'local-players.html?season=2010&team=ZAL');
});

test('clubRows: the season\u2019s clubs in place order', () => {
  const index = make({ clubs: [club(2007, 'BBB', 0.2, 2, 3), club(2007, 'CCC', 0.2, 2, 3), club(2007, 'AAA', 0.5, 1, 3), club(2008, 'DDD', 0.9, 1, 1)] });
  assert.deepEqual(L.clubRows(index, 2007).map(r => r.t), ['AAA', 'BBB', 'CCC']);
});

test('clubLine: every season, null where the club did not play', () => {
  assert.deepEqual(L.clubLine(make(), 'OLY').map(p => [p.s, p.b, p.league]), [[2007, 0.5, 0.316], [2008, null, 0.351], [2009, 0.2, 0.169]]);
});

test('originRows: ten countries, the others together, and the first season\u2019s share', () => {
  const out = L.originRows(make(), 2009);
  assert.equal(out.first, 2007);
  assert.equal(out.rows.length, 10);
  assert.deepEqual(out.rows[0], { c: 'USA', name: 'USA', share: 0.4, first: 0.24 });
  assert.equal(out.rows[1].first, 0);                              // France: none in 2007
  assert.equal(out.other.n, 2);
  assert.ok(Math.abs(out.other.share - 0.02) < 1e-9);
  assert.ok(Math.abs(out.other.first - 0.3) < 1e-9);               // Spain and Greece then
  assert.equal(L.originRows(make(), 2007).other, null);
});

test('mostLocal: finished seasons only, best first', () => {
  assert.deepEqual(L.mostLocal(make(), 3).map(r => r.s + r.t), ['2008ZAL', '2007OLY', '2008MAD']);
  assert.deepEqual(L.mostLocal(make({ open: null }), 10).length, 6);
});

test('champions: newest first, a season without one is absent', () => {
  assert.deepEqual(L.champions(make()).map(r => r.s + r.t), ['2008MAD', '2007OLY']);
  const index = make({ seasons: [2018, 2019], open: null, clubs: [club(2018, 'CSK', 0.1, 1, 1, 'title'), club(2019, 'CSK', 0.1, 1, 1, 'stopped')] });
  assert.deepEqual(L.champions(index).map(r => r.s), [2018]);
});

const words = index => L.trendText(index).join(' ');

test('trendText: first, highest and latest, computed', () => {
  const text = words(make());
  assert.match(text, /In 2007-08, players born in their club\u2019s country played 31\.6% of the minutes\./);
  assert.match(text, /The highest share was 35\.1%, in 2008-09\./);
  assert.match(text, /In 2009-10 so far it is 16\.9%\./);
  assert.match(text, /By nationality it was 39\.0% in 2007-08 and is 21\.5% in 2009-10 so far\./);
  assert.match(text, /2 clubs that missed one season at most.*31\.4% in 2007-08.*14\.6% in 2009-10 so far/);
  assert.match(text, /born in the USA played 24% of the minutes in 2007-08 and 40% in 2009-10 so far\./);
  assert.doesNotMatch(text, /fell|rose|dropp/);
});

test('steadyText: clubs that all played every season are named so', () => {
  assert.equal(L.steadyText(make()), '2 clubs that missed one season at most');
  const every = make({ clubs: EVERY });
  assert.equal(L.steadyText(every), '2 clubs that played every season');
  assert.match(words(every), /so here are the 2 clubs that played every season: their share/);
});

test('home: the club\u2019s country, Monaco or France for Monaco', () => {
  assert.deepEqual(L.home('OLY'), { born: 'the club\u2019s country', holding: 'its nationality' });
  assert.deepEqual(L.home('MCO'), { born: 'Monaco or France', holding: 'one of those nationalities' });
});

test('trendText: a finished latest season is not \u201cso far\u201d', () => {
  const text = words(make({ open: null }));
  assert.match(text, /In 2009-10 it was 16\.9%\./);
  assert.doesNotMatch(text, /so far/);
});

test('trendText: true for a rising share, and for a first season that is the highest', () => {
  const rising = make({ trend: [{ s: 2007, b: 0.1, n: 0.2, st: 0.1 }, { s: 2008, b: 0.2, n: 0.3, st: 0.2 }, { s: 2009, b: 0.5, n: 0.6, st: 0.5 }] });
  assert.match(words(rising), /The highest share of any season is the latest: 50\.0% in 2009-10 so far\./);
  assert.doesNotMatch(words(rising), /fell|rose|The highest share was/);
  const falling = make({ trend: [{ s: 2007, b: 0.5, n: 0.6, st: 0.5 }, { s: 2008, b: 0.2, n: 0.3, st: 0.2 }, { s: 2009, b: 0.1, n: 0.2, st: 0.1 }] });
  assert.match(words(falling), /That is the highest share of any season\./);
});

test('percentages: whole, under 1% for a small share, 0% only for none', () => {
  assert.deepEqual([0.526, 0.004, 0, 1].map(L.percent), ['53%', 'under 1%', '0%', '100%']);
});

test('placeText', () => {
  assert.equal(L.placeText({ b: 0.526, k: 1, of: 20 }), '53% of minutes, 1st of 20');
  assert.equal(L.placeText({ b: 0, k: 20, of: 20 }), '0% of minutes, 20th of 20');
});

test('trendText: three short paragraphs: birth and nationality, the steady clubs, the US-born', () => {
  const out = L.trendText(make());
  assert.equal(out.length, 3);
  assert.match(out[0], /^In 2007-08.*By nationality.*so far\.$/);
  assert.match(out[1], /^Clubs come and go/);
  assert.match(out[2], /^Players born in the USA/);
});

test('trendText: no steady-clubs sentence below two steady clubs', () => {
  for (const steady of [[], ['OLY']]) {
    const out = L.trendText(make({ steady }));
    assert.equal(out.length, 2);
    assert.doesNotMatch(out.join(' '), /Clubs come and go/);
  }
});

test('trendText: one season is one paragraph', () => {
  const one = make({ seasons: [2007], trend: [{ s: 2007, b: 0.3, n: 0.4, st: 0.3 }], open: null });
  assert.equal(L.trendText(one).length, 1);
});
