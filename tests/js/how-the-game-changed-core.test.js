const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const G = require('../../docs/how-the-game-changed-core.js');
const { seasonLabel, PLOTLY_THEME } = require('../../docs/constants.js');

const real = JSON.parse(fs.readFileSync(path.join(__dirname, '../../docs/data/league_history.json'), 'utf8'));
const row = (s, v) => ({ s, gp: 100, pts: v, pace: v, ortg: v, fg2: v, fg3: v, ft: v, sh3: v, ftr: v, reb: v, ast: v, astp: v, tov: v, tovp: v, stl: v, blk: v, pf: v, n30: v });
const data = current => ({ current, line_moved: 2010, rows: [row(2008, 35), row(2009, 36.649), row(2010, 32.6), row(2011, 33), row(2012, 38.25), row(2013, 99)].slice(0, current ? 6 : 5) });
const chart = field => G.PARTS.flatMap(p => p.charts).find(c => c.field === field);
const named = (spec, name) => spec.data.find(t => t.name === name);

test('seven parts with their charts, in order', () => {
  assert.deepEqual(G.PARTS.map(p => [p.key, p.charts.map(c => c.field)]), [['threes', ['sh3']], ['scoring', ['pts']], ['pace', ['pace']],
    ['shooting', ['fg2', 'ft', 'tovp']], ['line', ['ftr']], ['assists', ['astp']], ['stars', ['n30']]]);
  for (const c of G.PARTS.flatMap(p => p.charts)) assert.ok(c.label && typeof c.unit === 'string', c.field);
});

test('completed seasons are one line, the season being played an open marker on a dotted join', () => {
  const spec = G.chartSpec(data(2013), chart('sh3'));
  const line = named(spec, 'completed'), now = named(spec, 'current'), join = named(spec, 'join');
  assert.deepEqual(line.x, [2008, 2009, 2010, 2011, 2012].map(seasonLabel));
  assert.ok(line.mode.includes('lines'));
  assert.deepEqual([now.x, now.y], [['2013-14'], [99]]);
  assert.equal(now.marker.symbol, 'circle-open');
  assert.ok(!now.mode.includes('lines'));
  assert.deepEqual(now.text, ['so far']);
  assert.deepEqual(join.x, ['2012-13', '2013-14']);
  assert.equal(join.line.dash, 'dot');
  assert.equal(join.hoverinfo, 'skip');
  const lines = spec.data.filter(t => t.mode.includes('lines'));
  assert.equal(new Set(lines.map(t => t.line.color)).size, 1);
  assert.equal(spec.layout.showlegend, false);
});

test('no season being played: no "so far" and no second marker', () => {
  const spec = G.chartSpec(data(null), chart('sh3'));
  assert.equal(spec.data.length, 1);
  assert.ok(!JSON.stringify(spec).includes('so far'));
});

test('the hover shows the season and one decimal', () => {
  const spec = G.chartSpec(data(2013), chart('sh3'));
  const line = named(spec, 'completed'), now = named(spec, 'current');
  assert.deepEqual(line.customdata, ['35.0%', '36.6%', '32.6%', '33.0%', '38.3%']);
  assert.match(line.hovertemplate, /%\{x\}.*%\{customdata\}/);
  assert.match(now.hovertemplate, /%\{x\} so far.*%\{customdata\}/);
});

test('the first, last and lowest season are labelled, others not', () => {
  const rows = Array.from({ length: 27 }, (_, i) => row(2000 + i, i === 12 ? 1 : 10 + i));
  const notes = G.chartSpec({ current: 2026, line_moved: 2010, rows }, chart('pts')).layout.annotations;
  assert.deepEqual(notes.map(a => [a.x, a.text]).sort((a, b) => a[0] - b[0]), [[0, '10.0'], [12, '1.0'], [25, '35.0']]);
});

test('a label stands past the points it spans, so the line does not cross it', () => {
  const rows = [70, 69, 68, 80, 79, 90, 78, 85].map((v, i) => row(2000 + i, v));
  const notes = G.chartSpec({ current: null, line_moved: 2010, rows }, chart('pts')).layout.annotations;
  const first = notes.find(a => a.x === 0), last = notes.find(a => a.x === 7);
  assert.deepEqual([first.yanchor, first.y], ['top', 68]);    // below the dip that follows
  assert.deepEqual([last.yanchor, last.y], ['bottom', 90]);   // above the peak before it
});

test('the line move is marked on the share of threes only', () => {
  const spec = G.chartSpec(data(2013), chart('sh3'));
  assert.equal(spec.layout.shapes.length, 1);
  const [shape] = spec.layout.shapes, [note] = spec.layout.annotations;
  assert.equal(shape.line.dash, 'dot');
  assert.deepEqual([shape.x0, shape.x1], [1.5, 1.5]);   // between 2009-10 and 2010-11
  assert.equal(note.text, 'Line moves to 6.75 m');
  assert.equal(note.x, 1.5);
  assert.ok(!(G.chartSpec(data(2013), chart('pts')).layout.shapes || []).length);
  assert.ok(!G.chartSpec(data(2013), chart('pts')).layout.annotations.some(a => a.text.startsWith('Line')));
});

test('axes: every few seasons, a fixed y range around the data, counts from zero', () => {
  const small = G.chartSpec(real, chart('n30'), { small: true }).layout, wide = G.chartSpec(real, chart('pts')).layout;
  assert.ok(small.xaxis.tickvals.length <= 4);
  assert.ok(wide.xaxis.tickvals.length <= 7 && wide.xaxis.tickvals[0] === '2000-01');
  assert.equal(small.yaxis.range[0], 0);
  for (const c of G.PARTS.flatMap(p => p.charts)) {
    const [lo, hi] = G.chartSpec(real, c).layout.yaxis.range, values = real.rows.map(r => r[c.field]);
    assert.ok(lo < Math.min(...values) && hi > Math.max(...values), c.field);
    assert.ok(hi - lo >= 0.149 * Math.max(...values), c.field);
  }
});

test('the theme is copied, not changed', () => {
  const before = JSON.stringify(PLOTLY_THEME);
  G.chartSpec(real, chart('sh3'));
  assert.equal(JSON.stringify(PLOTLY_THEME), before);
});

test('head tiles: first against last completed season', () => {
  const tiles = G.headTiles(data(2013));
  assert.equal(tiles.length, 4);
  assert.deepEqual(tiles[1], { label: 'Threes, % of shots', from: '35.0%', to: '38.3%', fromSeason: '2008-09', toSeason: '2012-13' });
  assert.ok(!JSON.stringify(tiles).includes('99.0'));
  assert.deepEqual(G.headTiles(real).map(t => t.label), ['Points a team a game', 'Threes, % of shots', 'Baskets with an assist',
    'Players with 30+ minutes, per team a game']);
});

test('table rows: newest first, the season being played marked', () => {
  assert.deepEqual(G.COLUMNS.map(c => c.field), ['gp', 'pts', 'pace', 'ortg', 'fg2', 'fg3', 'ft', 'sh3', 'ftr', 'reb', 'ast', 'astp', 'tov', 'stl', 'blk', 'pf', 'n30']);
  const rows = G.tableRows(data(2013));
  assert.deepEqual(rows.map(r => r.season), [2013, 2012, 2011, 2010, 2009, 2008]);
  assert.deepEqual(rows.map(r => r.soFar), [true, false, false, false, false, false]);
  assert.deepEqual(rows[0].cells.slice(0, 2), ['100', '99.0']);
  assert.ok(G.tableRows(data(null)).every(r => !r.soFar));
});

test('table rows of the real file: 18 columns with the season, nothing missing', () => {
  const rows = G.tableRows(real);
  assert.equal(rows.length, real.rows.length);
  for (const r of rows) {
    assert.equal(r.cells.length + 1, 18);
    assert.ok(r.cells.every(c => /^\d+(\.\d)?$/.test(c)), r.cells.join());
  }
});
