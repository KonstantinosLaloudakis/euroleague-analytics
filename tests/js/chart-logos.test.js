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
  // 300px axis, 50px each end: data fills 200px, so 10 units -> 15 per 300px... unit = 10/200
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
