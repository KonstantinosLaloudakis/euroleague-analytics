const test = require('node:test');
const assert = require('node:assert');
const HeatShade = require('../../docs/heat-shade.js');

test('style endpoints and boundary', () => {
  assert.deepStrictEqual(HeatShade.style(0), { background: 'rgba(168,85,247,0.000)', color: 'var(--text-primary)' });
  assert.deepStrictEqual(HeatShade.style(1), { background: 'rgba(168,85,247,0.600)', color: '#fff' });
  assert.deepStrictEqual(HeatShade.style(0.5), { background: 'rgba(168,85,247,0.300)', color: 'var(--text-primary)' });
  assert.strictEqual(HeatShade.style(0.51).color, '#fff');
});

test('style clamps', () => {
  assert.deepStrictEqual(HeatShade.style(-1), HeatShade.style(0));
  assert.deepStrictEqual(HeatShade.style(2), HeatShade.style(1));
});

test('scale', () => {
  assert.strictEqual(HeatShade.scale(35, 35, 75), 0);
  assert.strictEqual(HeatShade.scale(75, 35, 75), 1);
  assert.strictEqual(HeatShade.scale(55, 35, 75), 0.5);
  assert.strictEqual(HeatShade.scale(10, 35, 75), 0);
  assert.strictEqual(HeatShade.scale(90, 35, 75), 1);
  assert.strictEqual(HeatShade.scale(null, 35, 75), 0);
  assert.strictEqual(HeatShade.scale(undefined, 35, 75), 0);
  assert.strictEqual(HeatShade.scale(NaN, 35, 75), 0);
});
