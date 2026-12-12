const test = require('node:test');
const assert = require('node:assert');
const UpdatedStamp = require('../../docs/updated-stamp.js');

test('format with round', () => {
  assert.strictEqual(UpdatedStamp.format({ updated: '2026-12-11T16:14:07Z', round: 16 }),
    'Round 16 · Updated 11 Dec 2026, 16:14 UTC');
});

test('format without round', () => {
  assert.strictEqual(UpdatedStamp.format({ updated: '2026-12-11T16:14:07Z', round: 0 }), 'Updated 11 Dec 2026, 16:14 UTC');
  assert.strictEqual(UpdatedStamp.format({ updated: '2026-12-11T16:14:07Z' }), 'Updated 11 Dec 2026, 16:14 UTC');
});

test('format invalid', () => {
  assert.strictEqual(UpdatedStamp.format({}), '');
  assert.strictEqual(UpdatedStamp.format(null), '');
  assert.strictEqual(UpdatedStamp.format({ updated: 'garbage' }), '');
});

test('near midnight stays on UTC day', () => {
  assert.strictEqual(UpdatedStamp.format({ updated: '2026-12-10T23:30:00Z', round: 16 }),
    'Round 16 · Updated 10 Dec 2026, 23:30 UTC');
});
