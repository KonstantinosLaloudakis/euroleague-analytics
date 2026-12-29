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

/* The pixel geometry of a chart drawn at the size asked for: the season points, the lines between them and the labels. */
function geometry(d, c, size) {
  const spec = G.chartSpec(d, c, size), L = spec.layout, m = L.margin;
  const w = size.width - m.l - m.r, h = size.height - m.t - m.b, [x0, x1] = L.xaxis.range, [y0, y1] = L.yaxis.range;
  const px = i => (i - x0) / (x1 - x0) * w, py = v => (y1 - v) / (y1 - y0) * h;
  const points = d.rows.map((r, i) => ({ x: px(i), y: py(r[c.field]) }));
  const labels = L.annotations.filter(a => !a.text.startsWith('Line')).map(a => {
    const cx = px(a.x) + (a.showarrow ? a.ax : a.xshift || 0), cy = py(a.y) + (a.showarrow ? a.ay : -(a.yshift || 0));
    const half = 3.2 * a.text.length;   // a little narrower than the glyphs: the check must not rest on the core's own estimate
    return { a, box: { l: cx - half, r: cx + half, t: cy - 7, b: cy + 7 } };
  });
  return { spec, points, labels, w, h, right: m.r };
}
const away = (box, p) => Math.hypot(Math.max(box.l - p.x, 0, p.x - box.r), Math.max(box.t - p.y, 0, p.y - box.b));
function crosses(box, a, b) {
  for (let k = 0; k <= 200; k++) {
    const x = a.x + (b.x - a.x) * k / 200, y = a.y + (b.y - a.y) * k / 200;
    if (x > box.l && x < box.r && y > box.t && y < box.b) return true;
  }
  return false;
}
/* As the page draws them: a single chart wide and on a phone, one of three side by side on a wide screen and on a phone. */
const sizes = c => (['fg2', 'ft', 'tovp'].includes(c.field)
  ? [{ small: true, width: 362, height: 220 }, { small: true, width: 292, height: 240 }]
  : [{ small: false, width: 1119, height: 280 }, { small: true, width: 292, height: 240 }]);
const texts = (c, size) => geometry(real, c, size).labels.map(l => real.rows[l.a.x].s + ' ' + l.a.text).sort();

test('every label of the real file belongs to its own point, clear of the line', () => {
  for (const c of G.PARTS.flatMap(p => p.charts)) {
    for (const size of sizes(c)) {
      const { points, labels, w, h, right } = geometry(real, c, size), where = c.field + ' ' + size.width;
      for (const { a, box } of labels) {
        const at = where + ' ' + a.text;
        assert.equal(a.y, real.rows[a.x][c.field], at);
        const own = away(box, points[a.x]);
        points.forEach((p, i) => { if (i !== a.x) assert.ok(away(box, p) > own + 1, at + ': ' + real.rows[i].s + ' is as near'); });
        points.slice(1).forEach((p, i) => assert.ok(!crosses(box, points[i], p), at + ': the line runs through it'));
        assert.ok(box.l >= -12 && box.r <= w + right && box.b <= h && box.t >= -24, at + ': outside');
        if (own > 12) assert.ok(a.showarrow && own <= 48, at + ': ' + own + ' px away needs a short leader');
      }
      labels.forEach((l, i) => labels.slice(i + 1).forEach(o => assert.ok(l.box.r <= o.box.l || o.box.r <= l.box.l || l.box.b <= o.box.t || o.box.b <= l.box.t, where + ': two labels overlap')));
    }
  }
});

/* The one end with no place of its own on a phone: the seasons beside it are as near. The sentence above gives it. */
const NO_PLACE = { 'astp 292': ['2025 61.9%'] };
test('single charts label both ends and the low or marked season, on the phone too', () => {
  for (const c of G.PARTS.filter(p => p.charts.length === 1).flatMap(p => p.charts)) {
    const done = real.rows.filter(r => r.s !== real.current), values = done.map(r => r[c.field]);
    const mid = c.field === 'sh3' ? done.findIndex(r => r.s === real.line_moved) : values.indexOf(Math.min(...values));
    const wanted = [...new Set([0, mid, done.length - 1])].map(i => done[i].s + ' ' + values[i].toFixed(1) + c.unit).sort();
    for (const size of sizes(c)) {
      const where = c.field + ' ' + size.width;
      assert.deepEqual(texts(c, size), wanted.filter(t => !(NO_PLACE[where] || []).includes(t)), where);
    }
  }
});

test('the labelled points have a larger dot', () => {
  const { spec, labels } = geometry(real, chart('pts'), { width: 1119, height: 280 });
  const sizesOf = named(spec, 'completed').marker.size, marked = labels.map(l => l.a.x);
  sizesOf.forEach((s, i) => assert.equal(s > Math.min(...sizesOf), marked.includes(i), String(i)));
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
