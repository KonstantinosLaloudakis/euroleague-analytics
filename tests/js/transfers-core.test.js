/* TransfersCore on small made-up rows: nothing here depends on the data files. */
const test = require('node:test');
const assert = require('node:assert/strict');
const T = require('../../docs/transfers-core.js');

const NAMES = { DUB: 'Dubai Basketball', MAD: 'Real Madrid', TEL: 'Maccabi Tel Aviv', OLY: 'Olympiacos' };
const inn = (k, more) => ({ c: 'x', n: 'X, Y', gp: 20, mpg: 10, k, f: null, fn: null, via: null, w: null, ...more });
const out = (k, more) => ({ c: 'x', n: 'X, Y', gp: 20, k, t: null, tn: null, ts: null, via: null, w: null, ...more });

test('a bad address falls back to the latest season, all clubs, Moves', () => {
  const none = { season: null, team: null, view: 'moves' };
  for (const q of ['', '?season=abc&team=zz9&view=nope', '?season=1999', '?season=20255&team=ABCD', '?season=2007', '?season=&team=&view=']) {
    assert.deepEqual(T.parse(q), none, q);
  }
  assert.deepEqual(T.parse('?season=2012&team=oly&view=results'), { season: 2012, team: 'OLY', view: 'results' });
});

test('url and parse round-trip', () => {
  for (const state of [{ season: null, team: null, view: 'moves' }, { season: 2008, team: 'PAN', view: 'moves' },
    { season: 2025, team: null, view: 'results' }, { season: null, team: 'OLY', view: 'moves' }]) {
    const href = T.url(state);
    assert.match(href, /^transfers\.html(\?|$)/);
    assert.deepEqual(T.parse(href.slice('transfers.html'.length)), state, href);
  }
  assert.equal(T.url({}), 'transfers.html');
  assert.equal(T.url({ season: 2025, team: 'PAN' }), 'transfers.html?season=2025&team=PAN');
});

test('where a player came from, for every k', () => {
  assert.equal(T.fromText(inn('el', { f: 'MAD' }), NAMES), 'from Real Madrid');
  assert.equal(T.fromText(inn('out', { fn: 'Reyer Venezia' }), NAMES), 'from Reyer Venezia');
  assert.equal(T.fromText(inn('own'), NAMES), 'from the club’s own ranks');
  assert.equal(T.fromText(inn('unknown'), NAMES), 'not known');
  assert.equal(T.fromText(inn('el', { f: 'TEL', via: [null, 'Avellino'] }), NAMES), 'from Maccabi Tel Aviv, via Avellino');
  assert.equal(T.fromText(inn('out', { fn: 'Spartak (youth or second team)' }), NAMES), 'from Spartak (youth or second team)');
  assert.equal(T.fromText(inn('out', { f: 'ZZZ' }), NAMES), 'from ZZZ');   // a code without a name
});

test('where a player went, for every k', () => {
  assert.equal(T.toText(out('out', { tn: 'Dubai' }), NAMES), 'to Dubai');
  assert.equal(T.toText(out('el', { t: 'DUB' }), NAMES), 'to Dubai Basketball');
  assert.equal(T.toText(out('retired'), NAMES), 'retired');
  const youth = out('out', { tn: 'Dubai Basketball (youth or second team)' });
  assert.equal(T.toText(youth, NAMES, 'DUB'), 'to the club\u2019s own youth or second team');
  assert.equal(T.toText(youth, NAMES, 'MAD'), 'to Dubai Basketball (youth or second team)');
  assert.equal(T.toText(youth, NAMES), 'to Dubai Basketball (youth or second team)');
  assert.deepEqual([T.noArrivals(true), T.noArrivals(false)], ['No new player has played yet.', 'No arrivals.']);
  assert.equal(T.toText(out('unknown'), NAMES), 'not known');
  assert.equal(T.toText(out('out', { tn: 'Bilbao', ts: 2021 }), NAMES), '2021-22: Bilbao');
  assert.equal(T.toText(out('out', { tn: 'Buducnost', via: [null, 'Avellino'] }), NAMES), 'to Buducnost, via Avellino');
  assert.equal(T.toText(out('el', { t: 'MAD', via: ['TEL', 'Maccabi'] }), NAMES), 'to Real Madrid, via Maccabi Tel Aviv');
});

test('every w has its text', () => {
  assert.equal(T.whenText('during'), 'during the season');
  assert.equal(T.whenText('unclear'), '');
  assert.equal(T.whenText(null), '');
});

test('differences show +, − or ±', () => {
  assert.equal(T.diffText(3.25), '+3.3');
  assert.equal(T.diffText(-11.1), '−11.1');
  assert.equal(T.diffText(0), '±0.0');
  assert.equal(T.diffText(-0.0), '±0.0');
});

test('order in a club: signings by minutes, then own ranks, then not known; departures by games', () => {
  const lists = T.clubLists({
    c: 'OLY',
    in: [inn('unknown', { c: 'u', mpg: 30 }), inn('own', { c: 'w', mpg: 25 }), inn('out', { c: 'a', mpg: 5 }), inn('el', { c: 'b', mpg: 15 })],
    there: [inn('out', { c: 't', f: 'OLY' }), inn('unknown', { c: 'v', mpg: 33 })],
    out: [out('el', { c: 'few', gp: 2 }), out('el', { c: 'many', gp: 30 })],
  });
  assert.deepEqual(lists.ins.map(r => r.c), ['b', 'a', 'w', 'u']);
  assert.deepEqual(lists.unsure.map(r => r.c), ['v']);   // a new club and no source either way: not an arrival
  assert.deepEqual(lists.outs.map(r => r.c), ['many', 'few']);
  assert.deepEqual(lists.already.map(r => r.c), ['t']);
  assert.deepEqual(T.clubLists({ c: 'OLY', out: [] }), { ins: [], outs: [], already: [], unsure: [] });   // a club that left
});

test('rows under 5 games are folded, unless the whole season is too young', () => {
  const rows = [{ gp: 12 }, { gp: 4 }, { gp: 5 }, { gp: 0 }];
  assert.deepEqual(T.fold(rows), { shown: [{ gp: 12 }, { gp: 5 }], more: [{ gp: 4 }, { gp: 0 }] });
  assert.deepEqual(T.fold(rows, true), { shown: rows, more: [] });
  assert.equal(T.tooYoung([{ in: [{ gp: 4 }], there: [{ gp: 3 }] }]), true);
  assert.equal(T.tooYoung([{ in: [{ gp: 4 }] }, { in: [{ gp: 5 }] }]), false);
});

test('the season asked for, else the latest; the nearest season a club played', () => {
  const index = { season: 2026, seasons: [2026, 2025, 2015] };
  assert.equal(T.pickSeason(null, index), 2026);
  assert.equal(T.pickSeason(2050, index), 2026);
  assert.equal(T.pickSeason(2015, index), 2015);
  assert.equal(T.nearest([2007, 2012, 2014, 2016], 2015, [2012, 2014, 2015, 2016]), 2016);   // a tie goes to the later one
  assert.equal(T.nearest([2007, 2012], 2025, [2012, 2025]), 2012);
  assert.equal(T.nearest([2007], 2025, [2012, 2025]), null);
});

const group = (mean, low, high, miss, n = 100) => ({ n, mean, low, high, miss });

test('the results sentences follow the numbers: a gap within chance', () => {
  const text = T.findings({ move: group(-0.2, -0.51, 0.11, 2.95), stay: group(0.23, 0.06, 0.39, 2.4), back: group(0.23, -0.42, 0.88, 2.76) }).join(' ');
  assert.match(text, /changed EuroLeague clubs did about as well as projected on average/i);
  assert.match(text, /−0\.2 PIR/);
  assert.match(text, /within what chance/);
  assert.match(text, /harder to predict/);
  assert.match(text, /3\.0 PIR.*2\.4/);
  assert.match(text, /stayed did a little better than projected/);
  assert.match(text, /don’t know why/);
  assert.doesNotMatch(text, /good|bad|flop|steal|bust/i);
});

test('a gap is called small only while it is', () => {
  const say = (mean, low, high) => T.findings({ move: group(mean, low, high, 2.95), stay: group(0.0, -0.1, 0.1, 2.4), back: group(0, -1, 1, 2) })[0];
  assert.match(say(-0.2, -0.51, 0.11), /is small and within what chance/);
  assert.match(say(-0.8, -1.7, 0.1), /\(−0\.8 PIR\) is within what chance/);
  assert.doesNotMatch(say(-0.8, -1.7, 0.1), /small/);
  assert.match(say(-1.2, -1.5, -0.9), /did worse than projected/);
  assert.doesNotMatch(say(-1.2, -1.5, -0.9), /a little|small/);
});

test('the results sentences follow the numbers: a gap beyond chance, and no harder to predict', () => {
  const text = T.findings({ move: group(-0.4, -0.7, -0.1, 2.0), stay: group(0.0, -0.1, 0.1, 2.4), back: group(null, null, null, null, 0) }).join(' ');
  assert.match(text, /changed EuroLeague clubs did a little worse than projected/i);
  assert.match(text, /more than chance/);
  assert.doesNotMatch(text, /about as well|harder to predict/);
  assert.match(text, /don’t know why/);
  const up = T.findings({ move: group(0.4, 0.1, 0.7, 2.95), stay: group(0.2, 0.1, 0.3, 2.4), back: group(0.1, -1, 1, 2) }).join(' ');
  assert.match(up, /changed EuroLeague clubs did a little better than projected/i);
  assert.deepEqual(T.findings({ move: group(null, null, null, null, 0) }), []);
});
