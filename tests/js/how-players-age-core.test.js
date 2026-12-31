const test = require('node:test');
const assert = require('node:assert/strict');
const { json } = require('./page-harness.js');
const A = require('../../docs/how-players-age-core.js');
const GameChanged = require('../../docs/how-the-game-changed-core.js');

const data = () => json('aging.json');

test('ages in words', () => {
  assert.equal(A.ageText(16, 1), '16 years 1 day');
  assert.equal(A.ageText(16, 0), '16 years');
  assert.equal(A.ageText(16, 151), '16 years 151 days');
});

test('the address: unknown values open the first list, other parameters stay', () => {
  assert.deepEqual(A.parseQuery('?list=zzz&end=x'), { list: 'play', end: 'young' });
  assert.deepEqual(A.parseQuery('?list=pts20&end=old'), { list: 'pts20', end: 'old' });
  assert.deepEqual(A.parseQuery(''), { list: 'play', end: 'young' });
  assert.equal(A.query('?x=1', { list: 'pts20', end: 'old' }), '?x=1&list=pts20&end=old');
  assert.equal(A.query('?list=pts20&x=1&end=old', { list: 'play', end: 'young' }), '?x=1');
  assert.equal(A.query('', { list: 'play', end: 'young' }), '');
});

test('the six lists', () => {
  assert.deepEqual(A.LISTS.map(l => l.label), ['To play', '10 points', '20 points', '30 points', '10 rebounds', '10 assists']);
  assert.deepEqual(A.LISTS.map(l => l.key), Object.keys(data().lists));
});

test('the tiles compare finished seasons, with and without a season being played', () => {
  const d = data();
  const tiles = A.headTiles(d);
  assert.deepEqual(tiles.map(t => t.label), ['Average age', 'Minutes of players up to 24', 'Minutes of players 30 and over', 'Players of 35 or more']);
  const done = d.rows.filter(r => r.s !== d.current);
  const last = done[done.length - 1];
  assert.equal(tiles[0].from, done[0].avg.toFixed(1));
  assert.equal(tiles[1].to, last.u24.toFixed(1) + '%');
  assert.equal(tiles[3].to, String(last.n35));
  assert.equal(tiles[0].fromSeason, '1991-92');
  const summer = { ...d, current: null, rows: done };
  assert.deepEqual(A.headTiles(summer), tiles);
  assert.deepEqual(A.headTiles({ ...d, rows: [] }), []);
});

test('a curve: 17 ages, the band around the line, a line at age 27', () => {
  const d = data();
  const spec = A.curveSpec(d, 'min');
  const [high, low, line] = spec.data;
  assert.equal(line.x.length, 17);
  assert.deepEqual([line.x[0], line.x[16]], [20, 36]);
  assert.equal(low.fill, 'tonexty');
  line.y.forEach((v, i) => {
    assert.equal(v, d.curves.min.v[i]);
    assert.ok(high.y[i] >= v && low.y[i] <= v);
  });
  const [bottom, top] = spec.layout.yaxis.range;
  assert.ok(bottom < Math.min(...low.y) && top > Math.max(...high.y));
  assert.equal(spec.layout.shapes[0].y0, 0);
  assert.equal(spec.layout.annotations[0].text, 'age 27');
});

test('a curve in words: the hover and the text of the picture', () => {
  const d = data();
  d.curves.min.v[0] = -6.54; d.curves.min.v[15] = -7.79;
  d.curves.min.v[11] = -2.48; d.curves.min.e[11] = 0.8;
  d.curves.pts.v[11] = -9.76; d.curves.pts.e[11] = 3.51;
  d.curves.impact.v[11] = 0.02; d.curves.impact.e[11] = 0.41;
  const hover = key => A.curveSpec(d, key).data[2].customdata[11];
  assert.equal(hover('min'), '2.5 minutes less than at 27 (luck: ±0.8)');
  assert.equal(hover('pts'), '10% less than at 27 (luck: ±4)');
  assert.equal(hover('impact'), 'the same as at 27 (luck: ±0.4)');
  assert.equal(A.curveSpec(d, 'min').data[2].customdata[7], 'the age the others are set against');
  const text = A.curveSpec(d, 'min').text;
  for (const part of ['Age 20: 6.5 minutes less', 'Age 31: 2.5 minutes less', 'Age 35: 7.8 minutes less']) assert.ok(text.includes(part), text);
});

test('the changes from 27 to 33: text and bar', () => {
  const d = data();
  d.skills = [{ k: 'blk', v: -31.06, e: 13.03 }, { k: 'ast', v: 3.4, e: 7.2 }, { k: 'fg3a', v: -0.2, e: 6 }];
  const rows = A.changeRows(d, 'skills');
  assert.deepEqual(rows.map(r => [r.label, r.text]), [['Blocks', '−31% ±13'], ['Assists', '+3% ±7'], ['Threes tried', '0% ±6']]);
  assert.equal(rows[0].share, 1);
  assert.ok(rows[1].gain && !rows[0].gain);
  const eras = A.changeRows(data(), 'eras');
  assert.equal(eras.length, 3);
  assert.equal(eras[0].label, '1991-92 to 2003-04');
});

test('the periods in minutes: one decimal, and their own scale', () => {
  const d = data();
  d.eras = [[-7.59, 2.75], [1.04, 2.19], [0.02, 1.42]].map(([v, e], i) => (
    { from: 1991 + 12 * i, to: 2002 + 12 * i, v: -20, e: 5, min: { v, e } }));
  const rows = A.changeRows(d, 'eraMin');
  assert.deepEqual(rows.map(r => r.text), ['−7.6 ±2.8', '+1.0 ±2.2', '0.0 ±1.4']);
  assert.deepEqual(rows.map(r => r.gain), [false, true, true]);
  assert.equal(rows[0].share, 1);
  assert.equal(rows[0].label, '1991-92 to 2002-03');
});

test('list rows', () => {
  const d = data();
  const rows = A.listRows(d, 'pts20', 'young');
  assert.equal(rows.length, d.lists.pts20.young.length);
  const r = d.lists.pts20.young[0];
  assert.deepEqual(rows[0], { rank: 1, code: r.c, name: r.n, age: A.ageText(r.y, r.d), value: r.v, team: r.t, opp: r.o,
    season: r.s, comp: r.comp || null, date: '29 Mar 2001', current: false });
  assert.equal(A.listRows(d, 'play', 'young')[0].value, null);
  d.current = 2026;
  d.lists.play.young[0].s = 2026;
  assert.equal(A.listRows(d, 'play', 'young')[0].current, true);
  d.lists.play = { young: [], old: [] };
  assert.deepEqual(A.listRows(d, 'play', 'old'), []);
});

/* ── The pictures ── */

const words = (card, part) => assert.deepEqual([card.page, card.title, card.text, card.note],
  ['How Players Age', part.title, part.text, part.card || part.note]);
const labels = card => card.plots.map(p => p.label);

test('the charts of the page: two trends, two shares, three curves', () => {
  const d = data(), charts = A.chartsOf(d);
  assert.deepEqual(Object.keys(charts), ['older', 'shares', 'peak']);
  assert.deepEqual(charts.older.map(c => c.id), ['avg', 'ten']);
  assert.deepEqual(charts.shares.map(c => c.id), ['u24', 'o30']);
  assert.deepEqual(charts.peak.map(c => [c.id, c.curve]), [['min', true], ['pts', true], ['impact', true]]);
});

test('a narrow box has every second tick of a trend chart, a wide one all of them', () => {
  const d = data(), c = A.chartsOf(d).older[0];
  const ticks = width => A.trendSpec(d, c, { small: false, width, height: 240 }).layout.xaxis.tickvals.length;
  const all = GameChanged.chartSpec({ rows: c.rows, current: d.current }, { field: c.id, label: c.label, unit: c.unit },
    { width: 296, height: 240 }).layout.xaxis.tickvals.length;
  assert.equal(ticks(296), Math.ceil(all / 2));
  assert.equal(ticks(1102), all);
});

test('the pictures: a card a finding, in the page\'s words', () => {
  const d = data(), found = A.cards(d);
  assert.deepEqual(Object.keys(found), ['older', 'shares', 'peak', 'skills', 'eras']);
  for (const [key, card] of Object.entries(found)) {
    words(card, d.parts[key]);
    assert.equal(card.fiba, true, key);
  }
  assert.ok(Object.values(A.cards({ ...d, first: 2000 })).every(c => !c.fiba));
});

test('the pictures of the trends and the curves are the page\'s charts', () => {
  const d = data(), found = A.cards(d), charts = A.chartsOf(d);
  for (const key of ['older', 'shares']) {
    assert.deepEqual(labels(found[key]), charts[key].map(c => c.label));
    found[key].plots.forEach((plot, i) => assert.deepEqual(plot.spec(540, 300),
      A.trendSpec(d, charts[key][i], { small: true, width: 540, height: 300 })));
  }
  assert.deepEqual(labels(found.peak), charts.peak.map(c => c.label + ', against age 27'));
  found.peak.plots.forEach((plot, i) => {
    const page = A.curveSpec(d, charts.peak[i].id, { small: true }), drawn = plot.spec(540, 200);
    assert.equal(drawn.layout.xaxis.title, undefined);
    delete page.layout.xaxis.title;
    assert.deepEqual(drawn, page);
  });
});

test('the pictures of the changes: one group of skills, two of periods', () => {
  const d = data(), found = A.cards(d);
  assert.deepEqual(found.skills.groups, [{ label: 'Change per minute from 27 to 33, against the league of each season',
    rows: A.changeRows(d, 'skills') }]);
  assert.deepEqual(found.eras.groups, [{ label: 'Change in minutes a game', rows: A.changeRows(d, 'eraMin') },
    { label: 'Change in points per minute', rows: A.changeRows(d, 'eras') }]);
});

test('a finding that is missing or has nothing to draw has no picture', () => {
  const d = data();
  d.parts.eras = null;
  d.eras = [];
  d.skills = [];
  assert.deepEqual(Object.keys(A.cards(d)), ['older', 'shares', 'peak']);
});
