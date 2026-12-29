const test = require('node:test');
const assert = require('node:assert');
const CL = require('../../docs/chart-logos.js');

test('dataSize converts pixels to data units', () => {
  assert.strictEqual(CL.dataSize(24, [0, 10], 240), 1);
  assert.strictEqual(CL.dataSize(24, [99, 75], 240), 2.4);
  assert.strictEqual(CL.dataSize(24, [0, 10], 0), 0);
});

test('logoPx is 18 on narrow charts, else 24', () => {
  assert.strictEqual(CL.logoPx(390), 18);
  assert.strictEqual(CL.logoPx(500), 24);
});

test('images builds one centered image per point', () => {
  const out = CL.images(['OLY'], [5], [80], 24,
    { range: [0, 10], _length: 240 }, { range: [99, 75], _length: 240 });
  assert.deepStrictEqual(out, [{
    source: 'logos/64/OLY.png', xref: 'x', yref: 'y', x: 5, y: 80,
    sizex: 1, sizey: 2.4, xanchor: 'center', yanchor: 'middle',
    sizing: 'contain', layer: 'above',
  }]);
});

test('paddedRange leaves the requested pixels at each end', () => {
  // 300px axis with 50px padding at each end leaves 200px for 10 data units (0.05 per px).
  assert.deepStrictEqual(CL.paddedRange(0, 10, 300, 50, 50), [-2.5, 12.5]);
  assert.deepStrictEqual(CL.paddedRange(0, 10, 300, 0, 100), [0, 15]);
  assert.deepStrictEqual(CL.paddedRange(5, 5, 300, 50, 50), [5 - 50 * (1 / 200), 5 + 50 * (1 / 200)]);
  assert.deepStrictEqual(CL.paddedRange(0, 10, 80, 50, 50), [0, 10]);
});

test('plan pads both axes and reverses the y range when asked', () => {
  const o = { width: 1000, height: 400, margin: { t: 10, b: 50, l: 55, r: 10 },
    xs: [0, 10], ys: [70, 90], capH: 28, reversedY: false };
  const p = CL.plan(o);
  assert.strictEqual(p.px, 24);
  assert.strictEqual(p.markerSize, 28);
  assert.strictEqual(p.shift, 18);
  assert.ok(p.xrange[0] < 0 && p.xrange[1] > 10);
  assert.ok(p.yrange[0] < 70 && p.yrange[1] > 90);
  const r = CL.plan(Object.assign({}, o, { reversedY: true }));
  assert.deepStrictEqual(r.yrange, [p.yrange[1], p.yrange[0]]);
  assert.strictEqual(CL.plan(Object.assign({}, o, { width: 390 })).px, 18);
});

function fakeGd(width) {
  return {
    offsetWidth: width, offsetHeight: 400,
    _fullLayout: { xaxis: { range: [0, 10], _length: 200 }, yaxis: { range: [90, 70], _length: 200 } },
    data: [{ x: [1, 2], y: [80, 85] }],
    _clOpts: null,
  };
}
const flush = () => new Promise(r => setTimeout(r, 0));
function stubPlotly(calls) {
  global.Plotly = {
    restyle: () => Promise.resolve(),
    relayout: (gd, upd) => { calls.push(upd); return Promise.resolve(); },
  };
}
const build = () => ({ markerSize: 28, annotations: [], xrange: [0, 10], yrange: [90, 70] });

test('apply replaces images instead of appending, and re-runs once when a resize arrives while busy', async () => {
  const calls = [];
  stubPlotly(calls);
  global.ResizeObserver = undefined;
  const gd = fakeGd(1000);
  CL.apply(gd, { codes: ['OLY', 'PAN'], build });
  CL.apply(gd, { codes: ['OLY', 'PAN'], build });  // arrives while the first run is in flight
  await flush(); await flush(); await flush();
  assert.strictEqual(calls.length, 2);             // first run + exactly one pending re-run
  for (const c of calls) assert.strictEqual(c.images.length, 2);
});

test('a synchronous throw inside run clears the busy lock', async () => {
  const calls = [];
  stubPlotly(calls);
  global.ResizeObserver = undefined;
  const gd = fakeGd(1000);
  CL.apply(gd, { codes: ['OLY', 'PAN'], build: () => { throw new Error('boom'); } });
  assert.ok(!gd._clBusy);
  CL.apply(gd, { codes: ['OLY', 'PAN'], build });
  await flush(); await flush();
  assert.strictEqual(calls.length, 1);
});

test('images: a club without a logo asks for none', () => {
  global.TeamLogos = { has: c => c !== 'UKS' };
  const axis = { range: [0, 1], _length: 100 };
  const got = require('../../docs/chart-logos.js').images(['UKS', 'VIR'], [0, 1], [0, 1], 24, axis, axis);
  delete global.TeamLogos;
  assert.deepEqual(got.map(i => i.source), ['logos/64/VIR.png']);
});
