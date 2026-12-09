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
