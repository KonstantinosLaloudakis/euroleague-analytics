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

/* The geometry below measures with the core's own estimate, so a too narrow one would pass it. */
test('the width estimate is not below the glyphs in Inter 12px', () => {
  assert.ok(G.textWidth('78.5%') >= 35, String(G.textWidth('78.5%')));
  assert.ok(G.textWidth('86.2') >= 24.5, String(G.textWidth('86.2')));
});

/* The pixel geometry of a chart drawn at the size asked for: the season points, the lines between them and the labels. */
function geometry(d, c, size) {
  const spec = G.chartSpec(d, c, size), L = spec.layout, m = L.margin;
  const w = size.width - m.l - m.r, h = size.height - m.t - m.b, [x0, x1] = L.xaxis.range, [y0, y1] = L.yaxis.range;
  const px = i => (i - x0) / (x1 - x0) * w, py = v => (y1 - v) / (y1 - y0) * h;
  const points = d.rows.map((r, i) => ({ x: px(i), y: py(r[c.field]) }));
  const labels = L.annotations.filter(a => !a.text.startsWith('Line')).map(a => {
    const cx = px(a.x) + (a.showarrow ? a.ax : a.xshift || 0), cy = py(a.y) + (a.showarrow ? a.ay : -(a.yshift || 0));
    const half = G.textWidth(a.text) / 2;   // the core's own box: a narrower one disagrees on what is nearest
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

/* The first, the low or marked and the last completed season, as "season value". */
function wantedOf(d, c) {
  const done = d.rows.filter(r => r.s !== d.current), values = done.map(r => r[c.field]);
  const mid = c.field === 'sh3' ? done.findIndex(r => r.s === d.line_moved) : values.indexOf(Math.min(...values));
  return [...new Set([0, mid, done.length - 1])].map(i => done[i].s + ' ' + values[i].toFixed(1) + c.unit).sort();
}
const shown = (d, c, size) => geometry(d, c, size).labels.map(l => d.rows[l.a.x].s + ' ' + l.a.text).sort();

/* Which of them find a place moves with the season being played (it is in the y range), so the real file only says this. */
test('the labels of the real file are wanted ones, each with its own value', () => {
  for (const c of G.PARTS.flatMap(p => p.charts)) {
    for (const size of sizes(c)) {
      const wanted = wantedOf(real, c), got = shown(real, c, size);
      assert.ok(got.every(t => wanted.includes(t)) && new Set(got).size === got.length, c.field + ' ' + size.width + ': ' + got);
    }
  }
});

/* The seasons from 2000-01 as they stood in December 2026: the completed ones, then the one being played. */
const FIXED = {
  sh3: [[30.05616, 31.04876, 31.5775, 32.81602, 34.28752, 35.01179, 34.32436, 35.32765, 35.38226, 36.64226, 32.64987, 32.67055, 34.25634, 34.84437, 35.76187, 36.84154, 36.65711, 37.06137, 37.32621, 40.10865, 39.60643, 39.65405, 41.21069, 40.36834, 41.26074, 41.29251], 41.932],
  pts: [[81.325, 80.73801, 78.64815, 78.57442, 77.5463, 74.92824, 76.4213, 77.11, 76.37, 75.51, 74.34, 75.01, 75.23, 75.65, 78.05, 77.14, 79.16, 80.67, 80.67, 80.55, 79.41, 77.36, 80.83, 81.57, 84.06, 86.16], 87.12],
  pace: [[75.24963, 74.67954, 71.73622, 70.63432, 71.55452, 71.0288, 71.26119, 71.46, 70.65, 70.34, 70.71, 71.06, 70.2, 70.07, 71.73, 71.36, 71.66, 70.59, 71.15, 71.48, 70.6, 69.64, 70.69, 71.44, 72.43, 73.78], 75.36],
  fg2: [[53.16217, 52.08361, 51.76064, 53.02813, 51.75149, 50.46735, 51.59325, 52.41916, 51.81417, 52.8562, 50.89386, 50.5292, 51.08738, 51.55582, 51.15576, 51.391, 51.84258, 52.81993, 53.81875, 52.92792, 53.69597, 53.44066, 54.72206, 54.63052, 55.65963, 55.55284], 55.11469],
  ft: [[72.4495, 72.20998, 72.25067, 73.0828, 72.95167, 70.94008, 72.67368, 73.21201, 74.47527, 73.95309, 74.20821, 75.13093, 73.74776, 73.55941, 73.90494, 74.43529, 75.68429, 76.42633, 76.60934, 77.33438, 79.45084, 77.42229, 78.36508, 77.81664, 77.94182, 78.49455], 77.30298],
  tovp: [[19.45068, 18.89893, 17.87144, 18.12395, 18.54849, 19.42375, 19.80905, 19.04769, 19.62495, 20.15063, 19.6462, 18.451, 18.74985, 17.99084, 17.28139, 18.43824, 17.80966, 16.54852, 17.04603, 17.9601, 18.7069, 17.65694, 17.41771, 17.17877, 16.912, 16.75202], 17.01018],
  ftr: [[40.84448, 40.36492, 38.44731, 39.47813, 38.07004, 36.81413, 38.01368, 33.9125, 34.72477, 36.34414, 33.24433, 31.39981, 30.27835, 27.99829, 29.78074, 30.1718, 28.59167, 30.15852, 29.11268, 28.67751, 27.54181, 26.01445, 29.97507, 27.71738, 29.88348, 30.8026], 30.048],
  astp: [[38.32048, 42.76204, 44.11961, 47.07375, 47.29325, 47.86287, 48.31685, 47.04097, 46.67477, 52.63811, 51.08356, 52.10056, 54.02226, 57.78174, 60.33549, 62.1756, 61.08771, 61.25368, 59.95725, 60.32785, 62.24496, 58.54545, 59.56514, 59.77273, 61.64742, 61.91708], 62.35234],
  n30: [[2.225, 2.18266, 2.08102, 2.31395, 2.08565, 1.94213, 1.90741, 1.68981, 1.38095, 1.6369, 1.4256, 1.25893, 1.24569, 1.32543, 1.13362, 0.99138, 1.175, 0.86667, 0.85208, 0.91071, 0.97222, 1.01619, 0.88562, 0.95752, 0.85294, 0.71447], 0.36316],
};
const fixed = field => {
  const [done, now] = FIXED[field];
  return { current: 2000 + done.length, line_moved: 2010, rows: done.concat(now).map((v, i) => ({ s: 2000 + i, [field]: v })) };
};

/* The fixed rows as they are, and with other shapes at the end of the line: each chart's value of the season being played
   moved, that season finished and a new one begun, and no season being played. */
function cases(field) {
  const base = fixed(field), now = FIXED[field][1], done = base.rows.slice(0, -1);
  const playing = v => ({ ...base, rows: [...done, { s: base.current, [field]: v }] });
  const rolled = v => ({ ...base, current: base.current + 1, rows: [...base.rows, { s: base.current + 1, [field]: v }] });
  const factors = [0.92, 0.95, 0.9855, 1.0304, 1.05, 1.08];
  return [['as it is', base], ['summer', { ...base, current: null, rows: done }], ['finished, the next equal', rolled(now)],
    ...factors.map(f => ['now x' + f, playing(now * f)]), ...factors.map(f => ['finished, the next x' + f, rolled(now * f)])];
}

test('every label belongs to its own point, clear of the line', () => {
  for (const c of G.PARTS.flatMap(p => p.charts)) {
    for (const [name, d] of cases(c.field)) {
      for (const size of sizes(c)) {
        const { points, labels, w, h, right } = geometry(d, c, size), where = [c.field, size.width, name].join(', ');
        for (const { a, box } of labels) {
          const at = where + ', ' + a.text;
          assert.equal(a.y, d.rows[a.x][c.field], at);
          const own = away(box, points[a.x]);
          points.forEach((p, i) => { if (i !== a.x) assert.ok(away(box, p) > own + 1, at + ': ' + d.rows[i].s + ' is as near'); });
          points.slice(1).forEach((p, i) => assert.ok(!crosses(box, points[i], p), at + ': the line runs through it'));
          assert.ok(box.l >= -12 && box.r <= w + right && box.b <= h && box.t >= -24, at + ': outside');
          if (own > 12) assert.ok(a.showarrow && own <= 48, at + ': ' + own + ' px away needs a short leader');
        }
        labels.forEach((l, i) => labels.slice(i + 1).forEach(o => assert.ok(l.box.r <= o.box.l || o.box.r <= l.box.l || l.box.b <= o.box.t || o.box.b <= l.box.t, where + ': two labels overlap')));
      }
    }
  }
});

/* On a phone two ends have no place of their own (the seasons beside them are as near); the sentence above gives them. */
const NO_PLACE = { 'ft 292': '2000 72.4%', 'astp 292': '2025 61.9%' };
test('which seasons are labelled, wide and on a phone', () => {
  for (const c of G.PARTS.flatMap(p => p.charts)) {
    for (const size of sizes(c)) {
      const where = c.field + ' ' + size.width;
      assert.deepEqual(shown(fixed(c.field), c, size), wantedOf(fixed(c.field), c).filter(t => t !== NO_PLACE[where]), where);
    }
  }
});

test('room left of the first season is kept only where it places one more label', () => {
  const start = field => G.chartSpec(fixed(field), chart(field), { small: true, width: 292, height: 240 }).layout.xaxis.range[0];
  assert.equal(start('n30'), -4);    // 2.2 needs it
  assert.equal(start('ft'), -0.7);   // 72.4% has no place either way
  assert.equal(start('astp'), -0.7);
});

test('the labelled points have a larger dot', () => {
  const { spec, labels } = geometry(fixed('pts'), chart('pts'), { width: 1119, height: 280 });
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
  const small = G.chartSpec(fixed('n30'), chart('n30'), { small: true }).layout, wide = G.chartSpec(fixed('pts'), chart('pts')).layout;
  assert.ok(small.xaxis.tickvals.length <= 4);
  assert.ok(wide.xaxis.tickvals.length <= 7 && wide.xaxis.tickvals[0] === '2000-01');
  assert.equal(small.yaxis.range[0], 0);
  for (const c of G.PARTS.flatMap(p => p.charts)) {
    const [lo, hi] = G.chartSpec(fixed(c.field), c).layout.yaxis.range, values = fixed(c.field).rows.map(r => r[c.field]);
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

test('the pictures: a card a finding, with the page\'s words and charts, never FIBA\'s', () => {
  const found = G.cards(real);
  assert.deepEqual(Object.keys(found), ['threes', 'scoring', 'pace', 'shooting', 'line', 'assists', 'stars']);
  for (const { key, charts } of G.PARTS) {
    const card = found[key], part = real.parts[key];
    assert.deepEqual([card.page, card.title, card.text, card.note, card.fiba],
      ['How the Game Changed', part.title, part.text, [LEAD, part.card || part.note].filter(Boolean).join(' '), false], key);
    assert.deepEqual(card.plots.map(p => p.label), charts.map(c => c.label), key);
    /* stacked charts are drawn alike, with their ends labelled */
    const labels = charts.length > 1 ? 'ends' : undefined;
    card.plots.forEach((plot, i) => assert.deepEqual(plot.spec(540, 300),
      G.chartSpec(real, charts[i], { small: true, width: 540, height: 300, labels }), key));
  }
});

test('a finding that is missing has no picture', () => {
  const found = G.cards({ ...real, parts: { ...real.parts, pace: null, stars: undefined } });
  assert.deepEqual(Object.keys(found), ['threes', 'scoring', 'shooting', 'line', 'assists']);
});

/* Free throws made, %: the last value has near neighbours, so a label there is not nearer to its own point than to any. */
const FT = [72.4, 72.2, 72.2, 73.1, 72.9, 70.9, 72.7, 73.2, 74.5, 74.0, 74.2, 75.1, 73.8, 73.6, 73.9, 74.4, 75.7, 76.4, 76.6,
  77.3, 79.4, 77.4, 78.3, 77.8, 78.0, 78.5, 77.1];
const stacked = { current: 2026, rows: FT.map((ft, i) => ({ s: 2000 + i, ft })) };
const drawn = spec => [spec.layout.margin, spec.layout.xaxis.range, spec.layout.yaxis.range.map(v => +v.toFixed(3)),
  spec.layout.annotations.map(a => [a.x, a.text, Math.round(a.showarrow ? a.ax : a.xshift), Math.round(a.showarrow ? a.ay : -a.yshift), a.showarrow]),
  named(spec, 'completed').marker.size.join('')];
const ftSpec = (width, height, labels) => G.chartSpec(stacked, { field: 'ft', label: 'x', unit: '%' }, { small: true, width, height, labels });
const MARGIN = { t: 24, r: 48, b: 34, l: 40 }, Y = [69.195, 81.105];

test('without the option a chart is as it was', () => {
  assert.deepEqual(drawn(ftSpec(296, 240)), [MARGIN, [-0.7, 26.5], Y,
    [[25, '78.5%', 0, -13, false], [5, '70.9%', 0, 13, false]], '44444844444444444444444448']);
  assert.deepEqual(drawn(ftSpec(540, 121)), [MARGIN, [-4, 26.5], Y,
    [[0, '72.4%', -12, -13, false], [25, '78.5%', 0, -13, false]], '84444444444444444444444448']);
  assert.deepEqual(drawn(ftSpec(540, 300)), [MARGIN, [-0.7, 26.5], Y,
    [[0, '72.4%', 12, -13, false], [25, '78.5%', 0, -13, false], [5, '70.9%', 0, 13, false]], '84444844444444444444444448']);
});

test('a stacked chart labels its ends, or nothing, with the same room on the left', () => {
  for (const [width, height] of [[296, 240], [540, 121], [540, 300]]) {
    const ends = ftSpec(width, height, 'ends'), none = ftSpec(width, height, 'none');
    assert.deepEqual(ends.layout.xaxis.range, [-0.7, 26.5]);
    assert.deepEqual(ends.layout.annotations.map(a => a.text), ['72.4%', '78.5%'], width + ' ' + height);
    assert.deepEqual(none.layout.xaxis.range, [-0.7, 26.5]);
    assert.deepEqual(none.layout.annotations, []);
    assert.ok(named(none, 'completed').marker.size.every(v => v === 4));
  }
});

test('the charts of one picture have their seasons at the same places, and their ends labelled or none', () => {
  const plots = G.cards(real).shooting.plots;
  const last = real.rows.filter(r => r.s !== real.current).length - 1;
  const seen = new Set();
  for (let height = 40; height <= 300; height++) {
    const specs = plots.map(p => p.spec(540, height));
    assert.equal(new Set(specs.map(s => JSON.stringify([s.layout.xaxis.range, s.layout.margin, s.layout.xaxis.categoryarray]))).size, 1);
    const labelled = specs.map(s => s.layout.annotations.map(a => a.x).join());
    assert.equal(new Set(labelled).size, 1, height + ': ' + labelled.join(' '));
    assert.ok(['0,' + last, ''].includes(labelled[0]), height + ': ' + labelled[0]);
    seen.add(labelled[0]);
  }
  assert.equal(seen.size, 2);   // where there is no room for all six, none
});

const LEAD = 'Regular season and Top 16; in 2000-01 without the clubs of the SuproLeague.';

test('every picture says which games it counts, in two lines with its note', () => {
  const found = Object.values(G.cards(real));
  assert.equal(found.length, 7);
  for (const c of found) assert.ok(c.note.startsWith(LEAD) && c.note.length <= 185, c.note.length + ' ' + c.note);
});

test('without the season of the SuproLeague in the data the pictures do not name it', () => {
  const found = G.cards({ ...real, rows: real.rows.filter(r => r.s !== 2000) });
  assert.ok(found.pace.note === 'Regular season and Top 16.', found.pace.note);
  assert.ok(!found.threes.note.includes('SuproLeague'));
});
