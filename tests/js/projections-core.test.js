/* Projections: the pure helpers. All data is made up, so nothing here depends on the season being played. */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const P = require('../../docs/projections-core.js');

/* [expected, low, high, last, now, rest, rest low, rest high] for every stat, moved by `by` per stat. */
const s = (exp, now, last, rest) => ({
  impact: [1, -1, 3, 0.5, 2, null, null, null],
  pts: [exp, exp === null ? null : exp - 3, exp === null ? null : exp + 3, last, now, rest, rest === null ? null : rest - 2, rest === null ? null : rest + 2],
});
const player = (c, over) => Object.assign({ c, n: c + ', X', t: 'OLY', age: 25, gp: 12, mpg: 20, ls: 2039, why: {}, s: s(10, 12, 9, 11) }, over);
const NOW = [
  player('A', { s: s(10, 14, 9, 13) }),                          // +4
  player('B', { t: 'PAN', s: s(15, 11, 16, 12) }),               // -4
  player('C', { s: s(8, 9, 7, 9) }),                             // +1
  player('D', { gp: 9, s: s(5, 25, 4, 20) }),                    // too few games
  player('E', { mpg: 9.9, s: s(5, 25, 4, 20) }),                 // too few minutes
  player('F', { s: s(12, 12, 9, 12) }),                          // level
  player('G', { s: s(null, 6, null, null) }),                    // no projection of this stat
];
const data = { now: { season: 2040, over: false, players: NOW, none: [] }, next: null };
/* In the next season's view the file has four values: expected, low, high, last. */
const four = p => Object.assign(p, { s: { impact: p.s.impact.slice(0, 4), pts: p.s.pts.slice(0, 4) } });
const over = {
  now: { season: 2040, over: true, players: NOW, none: [] },
  next: { season: 2041, players: [four(player('A', { ls: 2040, s: s(12, 0, 9, null) })), four(player('B', { t: 'PAN', ls: 2040, s: s(6, 0, 9, null) }))] },
};
const rollover = { now: null, next: over.next };
const state = patch => Object.assign(P.parseQuery('', data), patch);
const codes = list => list.map(r => r.c);

test('the core stands alone: the Careers page loads it without the club helpers', () => {
  const src = fs.readFileSync(path.join(__dirname, '../../docs/projections-core.js'), 'utf8');
  assert.doesNotMatch(src, /ClubsCore|ClubUI|clubs-core|require\(/);
});

test('the stats', () => {
  assert.deepEqual(P.STATS.map(x => x.key), ['min', 'pts', 'reb', 'ast', 'pir', 'impact']);
  assert.ok(P.STATS.every(x => x.label && x.short && x.digits === 1));
  assert.deepEqual(P.STATS.filter(x => x.signed).map(x => x.key), ['impact']);
});

test('the views of each state of the season', () => {
  assert.deepEqual(P.views(data), ['now']);
  assert.deepEqual(P.views(over), ['next', 'now']);
  assert.deepEqual(P.views(rollover), ['next']);
  assert.deepEqual(P.views({ now: over.now, next: null }), ['now']);
  assert.deepEqual(P.views({ now: null, next: null }), []);
});

test('defaults, and bad addresses fall back to them without an error', () => {
  const want = { stat: 'pir', team: null, order: 'exp', view: 'now', home: 'now' };
  assert.deepEqual(P.parseQuery('', data), want);
  for (const q of ['?stat=xxx', '?team=XXX', '?order=junk', '?view=next', '?view=junk', '?stat=&team=&order=', '?stat=__proto__']) {
    assert.deepEqual(P.parseQuery(q, data), want, q);
  }
  assert.equal(P.parseQuery('', over).view, 'next');
  assert.equal(P.parseQuery('?view=now', over).view, 'now');
  assert.equal(P.parseQuery('?view=now', rollover).view, 'next');
  assert.equal(P.parseQuery('', { now: null, next: null }).view, 'now');
  assert.deepEqual(P.parseQuery('?stat=PTS&team=pan&order=now', data), { stat: 'pts', team: 'PAN', order: 'now', view: 'now', home: 'now' });
});

test('the address holds only what differs from the default', () => {
  assert.equal(P.query(P.parseQuery('', data)), '');
  assert.equal(P.query(P.parseQuery('?stat=pts&team=OLY&order=now', data)), '?stat=pts&team=OLY&order=now');
  assert.equal(P.query(P.parseQuery('?view=next', over)), '');
  assert.equal(P.query(P.parseQuery('?stat=pir', data)), '');
  assert.equal(P.query(P.parseQuery('?stat=impact', data)), '?stat=impact');
  assert.equal(P.query(P.parseQuery('?view=now&order=diff', over)), '?order=diff&view=now');
});

test('rows: by expected, difference or now; a missing value sorts last', () => {
  const all = state({ stat: 'pts' });
  assert.deepEqual(codes(P.rows(data, all)), ['B', 'F', 'A', 'C', 'D', 'E', 'G']);
  assert.deepEqual(codes(P.rows(data, Object.assign({}, all, { order: 'diff' }))), ['D', 'E', 'A', 'C', 'F', 'B', 'G']);
  assert.deepEqual(codes(P.rows(data, Object.assign({}, all, { order: 'now' }))), ['D', 'E', 'A', 'F', 'B', 'C', 'G']);
  const r = P.rows(data, all).find(x => x.c === 'A');
  assert.deepEqual([r.exp, r.lo, r.hi, r.last, r.now, r.rest, r.restLo, r.restHi, r.diff], [10, 7, 13, 9, 14, 13, 11, 15, 4]);
  const g = P.rows(data, all).find(x => x.c === 'G');
  assert.deepEqual([g.exp, g.lo, g.diff, g.rest], [null, null, null, null]);
});

test('rows: the next season compares with last season, and has no rest of season', () => {
  const list = P.rows(over, Object.assign(P.parseQuery('', over), { stat: 'pts', order: 'diff' }));
  assert.deepEqual(list.map(r => [r.c, r.diff, r.now, r.rest]), [['A', 3, null, null], ['B', -3, null, null]]);
});

test('rows: one club', () => {
  assert.deepEqual(codes(P.rows(data, state({ stat: 'pts', team: 'PAN' }))), ['B']);
});

test('surprises: 10+ games and 10+ minutes, and never a player on the wrong side of zero', () => {
  const got = P.surprises(data, 'pts', 'now');
  assert.deepEqual(codes(got.up), ['A', 'C']);
  assert.deepEqual(codes(got.down), ['B']);
  assert.deepEqual(codes(P.surprises(data, 'pts', 'now', 'PAN').up), []);
  const many = { now: { season: 2040, over: false, none: [], players: Array.from({ length: 12 }, (_, i) => player('P' + i, { s: s(5, 6 + i, 5, 6) })) } };
  const top = P.surprises(many, 'pts', 'now');
  assert.equal(top.up.length, 8);
  assert.equal(top.up[0].c, 'P11');
  assert.deepEqual(top.down, []);
});

test('surprises for the next season: expected rise and decline', () => {
  const got = P.surprises(over, 'pts', 'next');
  assert.deepEqual([codes(got.up), codes(got.down)], [['A'], ['B']]);
});

test('every reason has its words, and only the chosen stat\'s reasons are told', () => {
  const p = why => ({ ls: 2039, why: { pts: why, ast: [['short']] } });
  const say = why => P.whyText(p(why), 'pts', 2040);
  assert.equal(say([['age', 34]]), 'some decline expected at 34');
  assert.equal(say([['young', 21]]), 'still improving at 21');
  assert.equal(say([['above']]), 'last season was above the usual level');
  assert.equal(say([['below']]), 'last season was below the usual level');
  assert.equal(say([['short']]), 'one season to go on');
  assert.equal(say([['back', 1]]), 'back after a year away');
  assert.equal(say([['back', 2]]), 'back after two years away');
  assert.equal(say([['age', 34], ['above']]), 'some decline expected at 34; last season was above the usual level');
  assert.equal(P.whyText(p([['age', 34]]), 'reb', 2040), '');
  assert.equal(P.whyText({ why: {} }, 'pts', 2040), '');
  assert.equal(P.whyText(p([['nonsense']]), 'pts', 2040), '');
});

test('a "last season" further back is named', () => {
  const p = { ls: 2037, why: { pts: [['back', 2], ['above']] } };
  assert.equal(P.whyText(p, 'pts', 2040), 'back after two years away; 2037-38 was above the usual level');
});

test('impact carries a sign, the others do not; the minus sign is the real one', () => {
  assert.equal(P.fmt(1.84, 'impact'), '+1.8');
  assert.equal(P.fmt(-4, 'impact'), '\u22124.0');
  assert.equal(P.fmt(0, 'impact'), '\u00b10.0');
  assert.equal(P.fmt(-0.04, 'impact'), '\u00b10.0');
  assert.equal(P.fmt(12, 'pts'), '12.0');
  assert.equal(P.fmt(-3.2, 'pir'), '\u22123.2');
  assert.equal(P.fmt(-0.01, 'pir'), '0.0');
  assert.equal(P.fmt(null, 'pts'), '\u2013');
  assert.equal(P.fmtDiff(4, 'pts'), '+4.0');
  assert.equal(P.fmtDiff(-4, 'impact'), '\u22124.0');
  assert.equal(P.fmtDiff(0, 'pts'), '\u00b10.0');
  assert.equal(P.fmtDiff(null, 'pts'), '\u2013');
  assert.equal(P.rangeText({ lo: 1.7, hi: 6.9 }, 'pts'), '1.7 to 6.9');
  assert.equal(P.rangeText({ lo: -5.7, hi: 2.2 }, 'impact'), '\u22125.7 to +2.2');
  assert.equal(P.rangeText({ lo: null, hi: null }, 'pts'), '');
});

test('who counts: the thresholds the texts quote', () => {
  assert.deepEqual([P.MIN_GAMES, P.MIN_MINUTES, P.REST_FROM], [10, 10, 5]);
  assert.equal(P.REST_LEFT, 8);
});

test('season labels', () => {
  assert.equal(P.seasonLabel(2026), '2026-27');
  assert.equal(P.seasonLabel(2099), '2099-00');
});

/* ── The Careers page card ── */

test('card while the season is played: expected, now and rest of season for every stat with a projection', () => {
  const m = P.cardModel(data, 'A');
  assert.equal(m.view, 'now');
  assert.equal(m.title, 'Projection 2040-41');
  assert.deepEqual(m.columns, ['Expected', 'Now', 'Rest of season']);
  assert.deepEqual(m.rows.map(r => r.stat), ['pts', 'impact']);
  assert.deepEqual(m.rows[0].cells, [{ value: '10.0', range: '7.0 to 13.0' }, { value: '14.0', range: '' }, { value: '13.0', range: '11.0 to 15.0' }]);
  assert.deepEqual(m.rows[1].cells[2], { value: '\u2013', range: '' });   // impact has no rest of season
});

test('card: no rest column when no stat has one, and nothing without a row', () => {
  const short = { now: { season: 2040, over: false, players: [player('A', { gp: 3, s: s(10, 12, 9, null) })] }, next: null };
  const m = P.cardModel(short, 'A');
  assert.deepEqual(m.columns, ['Expected', 'Now']);
  assert.equal(m.early, true);
  assert.equal(P.cardModel(data, 'ZZ'), null);
  assert.equal(P.cardModel({ now: null, next: null }, 'A'), null);
  assert.equal(P.cardModel(over, 'C'), null);   // no projection for next season, and never this season's once it is over
});

test('card once the season is over, and after the rollover: next season beside last season', () => {
  for (const d of [over, rollover]) {
    const m = P.cardModel(d, 'A');
    assert.equal(m.view, 'next');
    assert.equal(m.title, 'Projection 2041-42');
    assert.deepEqual(m.columns, ['Projection', '2040-41']);
    assert.deepEqual(m.rows[0].cells, [{ value: '12.0', range: '9.0 to 15.0' }, { value: '9.0', range: '' }]);
    assert.equal(m.early, false);
  }
});

test('card with a finished season and nothing after it: what happened, no rest column', () => {
  const m = P.cardModel({ now: { season: 2040, over: true, players: [player('A', { s: s(10, 14, 9, null) })] }, next: null }, 'A');
  assert.deepEqual([m.columns, m.early], [['Expected', 'Actual'], false]);
});

test('card sentence: the impact reasons, else those of PIR when there is no impact projection, and it says which', () => {
  const pir = [10, 7, 13, 9, 12, 11, 9, 13];
  const one = (impact, why) => ({ now: { season: 2040, over: false, players: [player('A', { why, s: { impact, pir } })] }, next: null });
  const rated = [1, -1, 3, 0.5, 2, null, null, null], unrated = [null, null, null, null, null, null, null, null];
  const say = (impact, why) => P.cardModel(one(impact, why), 'A').why;
  assert.equal(say(rated, { impact: [['age', 34]], pir: [['short']] }), 'Why the Impact projection differs from last season: some decline expected at 34.');
  assert.equal(say(rated, { pir: [['short']] }), '');
  assert.equal(say(unrated, { impact: [['age', 34]], pir: [['short']] }), 'Why the PIR projection differs from last season: one season to go on.');
  assert.equal(say(unrated, {}), '');
  const old = { now: { season: 2040, over: false, players: [player('A', { ls: 2037, why: { impact: [['back', 2]] } })] }, next: null };
  assert.equal(P.cardModel(old, 'A').why, 'Why the Impact projection differs from 2037-38: back after two years away.');
});

/* ── Impact while the season is open ── */

test('impact has no difference and no surprises while the season is open', () => {
  assert.equal(P.noDiff(data, 'impact', 'now'), true);
  for (const [d, key, view] of [[data, 'pir', 'now'], [over, 'impact', 'now'], [over, 'impact', 'next'], [rollover, 'impact', 'next']]) {
    assert.equal(P.noDiff(d, key, view), false, key + ' ' + view);
  }
  const list = P.rows(data, state({ stat: 'impact' }));
  assert.ok(list.every(r => r.diff === null && r.exp === 1 && r.now === 2));
  assert.deepEqual(P.surprises(data, 'impact', 'now'), { up: [], down: [] });
  assert.equal(P.rows(over, Object.assign(P.parseQuery('?view=now', over), { stat: 'impact' }))[0].diff, 1);
  assert.equal(P.surprises(over, 'impact', 'now').up.length > 0, true);
  assert.equal(P.rows(over, Object.assign(P.parseQuery('', over), { stat: 'impact' }))[0].diff, 0.5);
});

test('ordering impact by difference falls back to expected while the season is open', () => {
  assert.equal(P.parseQuery('?stat=impact&order=diff', data).order, 'exp');
  assert.equal(P.parseQuery('?stat=impact&order=now', data).order, 'now');
  assert.equal(P.parseQuery('?order=diff', data).order, 'diff');
  assert.equal(P.parseQuery('?stat=impact&order=diff', over).order, 'diff');
  assert.equal(P.parseQuery('?stat=impact&order=diff&view=now', over).order, 'diff');
});

/* ── The two ends of the rest of the season ── */

const season = (...list) => ({ now: { season: 2040, over: false, players: list, none: [] }, next: null });

test('card: early means fewer than REST_FROM games, not "no rest of season"', () => {
  const none = s(10, 12, 9, null);
  assert.equal(P.cardModel(season(player('A', { gp: 4, s: none })), 'A').early, true);
  const late = P.cardModel(season(player('A', { gp: 30, s: none })), 'A');
  assert.deepEqual([late.early, late.open, late.columns], [false, true, ['Expected', 'Now']]);
  assert.equal(P.cardModel(season(player('A', { gp: 5 })), 'A').early, false);
  assert.equal(P.cardModel(over, 'A').open, false);
});

test('the rest of the season over the whole file: not yet, shown, or no longer', () => {
  const none = s(10, 12, 9, null);
  assert.equal(P.restState(season(player('A', { gp: 4, s: none }))), 'early');
  assert.equal(P.restState(season(player('A', { gp: 30, s: none }), player('B', { gp: 3, s: none }))), 'late');
  assert.equal(P.restState(season(player('A', { gp: 30, s: none }), player('B'))), 'shown');
});
