const test = require('node:test');
const assert = require('node:assert');
const { centreTarget, centreChip } = require('../../docs/chip-row.js');

function fake({ scrollLeft = 0, scrollWidth = 1000, clientWidth = 300, chipLeft, chipWidth = 60 }) {
  const row = {
    scrollLeft, scrollWidth, clientWidth,
    getBoundingClientRect: () => ({ left: 0 }),
  };
  const chip = { parentElement: row, getBoundingClientRect: () => ({ left: chipLeft, width: chipWidth }) };
  return { row, chip };
}

test('middle chip is centred', () => {
  const { row, chip } = fake({ chipLeft: 500 });
  assert.strictEqual(centreTarget(row, chip), 500 + 30 - 150);
});
test('first chip clamps to 0', () => {
  const { row, chip } = fake({ chipLeft: 10 });
  assert.strictEqual(centreTarget(row, chip), 0);
});
test('last chip clamps to max scroll', () => {
  const { row, chip } = fake({ chipLeft: 930 });
  assert.strictEqual(centreTarget(row, chip), 700);
});
test('accounts for current scrollLeft', () => {
  const { row, chip } = fake({ scrollLeft: 200, chipLeft: 300 });
  assert.strictEqual(centreTarget(row, chip), 200 + 330 - 150);
});
test('centreChip sets scrollLeft without smooth, uses scrollTo with smooth', () => {
  const a = fake({ chipLeft: 930 });
  centreChip(a.chip);
  assert.strictEqual(a.row.scrollLeft, 700);
  const b = fake({ chipLeft: 930 });
  let got; b.row.scrollTo = o => { got = o; };
  centreChip(b.chip, { smooth: true });
  assert.deepStrictEqual(got, { left: 700, behavior: 'smooth' });
});
