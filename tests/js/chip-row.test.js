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

test('centreChipOnPhone stops re-centring after the user touches the row', () => {
  const listeners = {};
  const imgL = [];
  const img = { complete: false, addEventListener: (e, f) => imgL.push(f), removeEventListener: () => {} };
  const { row, chip } = fake({ chipLeft: 930 });
  chip.classList = { contains: () => true };
  row.querySelectorAll = () => [img];
  row.addEventListener = (e, f) => { listeners[e] = f; };
  row.removeEventListener = (e) => { delete listeners[e]; };
  row.scrollTo = o => { row.scrollLeft = o.left; };
  global.window = { matchMedia: () => ({ matches: true }) };
  try {
    const { centreChipOnPhone } = require('../../docs/chip-row.js');
    centreChipOnPhone(chip);
    assert.strictEqual(row.scrollLeft, 700);
    row.scrollLeft = 100;                // image loads while still auto: re-centres
    imgL[0]();
    assert.strictEqual(row.scrollLeft, 700);
    row.scrollLeft = 100;                // user swipes; later image load must not fight
    listeners.touchstart();
    imgL[0]();
    assert.strictEqual(row.scrollLeft, 100);
  } finally { delete global.window; }
});
