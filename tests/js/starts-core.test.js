/* StartsCore on a small made-up index, so nothing here changes with the games being played. */
const test = require('node:test');
const assert = require('node:assert/strict');
const S = require('../../docs/starts-core.js');

/* wins of the first `n` games and `rw` of the next `rest` */
const res = (w, n, rw, rest) => 'W'.repeat(w) + 'L'.repeat(n - w) + 'W'.repeat(rw) + 'L'.repeat(rest - rw);
const team = (s, t, r, f) => ({ s, t, r, f: f || 'rs' });

function make(teams, more) {
  return Object.assign({ first: 3, last: 26, min_left: 8, min_similar: 5, stopped: 2019, seasons: [2016, 2017, 2018, 2019], teams, now: null, curve: [] }, more);
}

test('similar: the same number of games, wins within one, with 8 games left', () => {
  const data = make([
    team(2016, 'AAA', res(2, 4, 4, 8)),
    team(2016, 'BBB', res(3, 4, 4, 8)),
    team(2016, 'CCC', res(1, 4, 4, 8)),
    team(2016, 'DDD', res(4, 4, 4, 8)),    // two wins off
    team(2016, 'EEE', res(0, 4, 4, 8)),    // two wins off
    team(2016, 'FFF', res(2, 4, 4, 7)),    // only 7 games left
  ]);
  assert.deepEqual(S.similar(data, 4, 2).map(r => r.t), ['AAA', 'BBB', 'CCC']);
  assert.deepEqual(S.similar(data, 4, 2)[1], { s: 2016, t: 'BBB', w: 3, l: 1, rw: 4, rl: 4, f: 'rs' });
});

test('similar: closest wins first, then the newer season, then the code', () => {
  const data = make([
    team(2017, 'AAA', res(3, 4, 4, 8)), team(2016, 'BBB', res(2, 4, 4, 8)), team(2018, 'ZZZ', res(2, 4, 4, 8)),
    team(2018, 'CCC', res(2, 4, 4, 8)), team(2018, 'DDD', res(1, 4, 4, 8)),
  ]);
  assert.deepEqual(S.similar(data, 4, 2).map(r => r.s + r.t), ['2018CCC', '2018ZZZ', '2016BBB', '2018DDD', '2017AAA']);
});

test('seasons too short for a start: no team of theirs has 8 games left after it', () => {
  const data = make([
    team(2017, 'AAA', res(0, 4, 4, 9)),    // 13 games
    team(2016, 'BBB', res(0, 4, 4, 8)),    // 12 games
    team(2016, 'CCC', res(0, 4, 4, 7)),    // the season's longest counts
    team(2018, 'DDD', res(0, 4, 4, 7)),    // 11 games
  ]);
  assert.deepEqual(S.shortSeasons(data, 3), []);
  assert.deepEqual(S.shortSeasons(data, 4), [2018]);
  assert.deepEqual(S.shortSeasons(data, 5), [2016, 2018]);
  assert.deepEqual(S.shortSeasons(data, 6), [2016, 2017, 2018]);
});

test('summary: mean of the later win percentages, and the 10th and 90th percentile, linear', () => {
  const data = make([0, 2, 4, 6, 8].map((rw, i) => team(2016, 'T' + i, res(2, 4, rw, 8))));
  const out = S.summary(S.similar(data, 4, 2), data);
  assert.equal(out.n, 5);
  assert.equal(out.pct, 0.5);
  assert.ok(Math.abs(out.lo - 0.1) < 1e-9 && Math.abs(out.hi - 0.9) < 1e-9, out.lo + ' ' + out.hi);
});

test('summary: how far they got; the play-in is not the playoffs, the stopped season is in n but not in m', () => {
  const data = make(['rs', 'pi', 'po', 'ff', 'final', 'title'].map((f, i) => team(2016, 'T' + i, res(2, 4, 4, 8), f))
    .concat(team(2019, 'STP', res(2, 4, 4, 8), 'stopped')));
  const out = S.summary(S.similar(data, 4, 2), data);
  assert.equal(out.n, 7);
  assert.deepEqual(out.playoffs, [4, 6]);
  assert.deepEqual(out.ff, [3, 6]);
  assert.deepEqual(out.titles, [1, 6]);
});

test('summary: under 5 similar teams there is no percentage and no range', () => {
  const data = make([0, 1, 2, 3].map(i => team(2016, 'T' + i, res(2, 4, 4, 8), 'po')));
  const out = S.summary(S.similar(data, 4, 2), data);
  assert.deepEqual(out, { n: 4, pct: null, lo: null, hi: null, playoffs: [4, 4], ff: [0, 4], titles: [0, 4] });
  assert.deepEqual(S.summary([], data), { n: 0, pct: null, lo: null, hi: null, playoffs: [0, 0], ff: [0, 0], titles: [0, 0] });
});

const sample = [team(2016, 'AAA', res(10, 18, 4, 16)), team(2017, 'BBB', res(12, 30, 2, 8))];

test('nowRows: each team at its own number of games, cut to the last one, by record then wins then code', () => {
  const now = { season: 2040, teams: [
    { t: 'LOW', r: res(6, 18, 0, 0) },
    { t: 'TWO', r: res(1, 2, 0, 0) },       // under 3 games
    { t: 'NIN', r: res(10, 19, 0, 0) },     // .526
    { t: 'EIG', r: res(10, 18, 0, 0) },     // .556
    { t: 'BBB', r: res(2, 4, 0, 0) },       // .500
    { t: 'AAA', r: res(2, 4, 0, 0) },
    { t: 'MOR', r: res(9, 18, 0, 0) },      // .500, more wins
    { t: 'OVR', r: res(26, 26, 0, 4) },     // past the last start
  ] };
  const rows = S.nowRows(make(sample, { now }));
  assert.deepEqual(rows.map(r => r.t), ['OVR', 'EIG', 'NIN', 'MOR', 'AAA', 'BBB', 'LOW']);
  assert.deepEqual(rows.map(r => r.games), [26, 18, 19, 18, 4, 4, 18]);
  assert.deepEqual([rows[0].w, rows[0].l], [26, 0]);
  assert.equal(rows[1].n, 1);   // AAA of 2016: 10 wins after 18
  assert.deepEqual(rows[1].playoffs, [0, 1]);
});

test('no open season: no rows, and the start is 6 wins in 10 games', () => {
  const data = make(sample);
  assert.deepEqual(S.nowRows(data), []);
  assert.deepEqual(S.defaultStart(data), { games: 10, wins: 6 });
  assert.deepEqual(S.defaultStart(make(sample, { now: { season: 2040, teams: [{ t: 'TWO', r: 'WL' }] } })), { games: 10, wins: 6 });
});

test('the default start is that of the middle team', () => {
  const now = { season: 2040, teams: [{ t: 'ONE', r: res(9, 10, 0, 0) }, { t: 'TWO', r: res(5, 9, 0, 0) }, { t: 'SIX', r: res(1, 10, 0, 0) }] };
  assert.deepEqual(S.defaultStart(make(sample, { now })), { games: 9, wins: 5 });
});

test('the address: valid numbers are kept, anything else gives the default start', () => {
  const data = make(sample);
  const usual = { games: 10, wins: 6 };
  assert.deepEqual(S.parseQuery('?games=3&wins=0', data), { games: 3, wins: 0 });
  assert.deepEqual(S.parseQuery('?games=26&wins=26', data), { games: 26, wins: 26 });
  for (const q of ['', '?games=99&wins=40', '?games=abc', '?games=2&wins=1', '?games=27&wins=1', '?games=5&wins=6', '?games=5&wins=-1',
    '?games=5.5&wins=2', '?games=5', '?wins=2', '?games=&wins=', '?games=1e1&wins=2']) assert.deepEqual(S.parseQuery(q, data), usual, q);
  assert.equal(S.url(19, 10), 'starts.html?games=19&wins=10');
});

const point = (n, rec, net) => ({ n, rec: [rec, 0, 1], net: [net, 0, 1] });

test('the curve in words: the shares after 5, 10 and 20 games, and where each passes half', () => {
  const data = make([], { curve: [point(5, 0.294, 0.358), point(9, 0.481, 0.547), point(10, 0.503, 0.594), point(20, 0.686, 0.699)] });
  assert.equal(S.curveText(data), 'About 29% of a team’s edge over .500 lasts after 5 games, 50% after 10 and 69% after 20; '
    + 'for its net rating edge the shares are 36%, 59% and 70%. The record passes half after 10 games, net rating after 9.');
});

test('the curve in words when a share never passes half', () => {
  const data = make([], { curve: [point(5, 0.2, 0.3), point(10, 0.3, 0.55), point(20, 0.5, 0.6)] });
  assert.match(S.curveText(data), /The record does not pass half within 20 games; net rating does after 10\.$/);
  const none = make([], { curve: [point(5, 0.2, 0.3), point(10, 0.3, 0.4), point(20, 0.4, 0.45)] });
  assert.match(S.curveText(none), /Neither passes half within 20 games\.$/);
  assert.equal(S.curveText(make([])), '');
});
