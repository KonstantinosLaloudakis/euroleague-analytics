const test = require('node:test');
const assert = require('node:assert');
const SH = require('../../docs/scroll-hint.js');

test('no overflow: no fades', () => assert.deepEqual(SH.edges(0, 300, 300), {left: false, right: false}));
test('at start: right only', () => assert.deepEqual(SH.edges(0, 300, 900), {left: false, right: true}));
test('middle: both', () => assert.deepEqual(SH.edges(200, 300, 900), {left: true, right: true}));
test('at end: left only', () => assert.deepEqual(SH.edges(600, 300, 900), {left: true, right: false}));
test('sub-pixel end counts as end', () => assert.deepEqual(SH.edges(599.4, 300, 900), {left: true, right: false}));
test('1px overflow is ignored', () => assert.deepEqual(SH.edges(0, 300, 301), {left: false, right: false}));
test('sticky offsets accumulate', () => assert.deepEqual(SH.stickyLefts([34, 150, 60], 2), [0, 34]));
test('sticky n beyond widths clamps', () => assert.deepEqual(SH.stickyLefts([34], 3), [0]));
test('sticky n of 0', () => assert.deepEqual(SH.stickyLefts([34, 150], 0), []));

test('pinPlan: plain row pins first n', () => assert.deepEqual(SH.pinPlan([1, 1, 1, 1], 2), [
  {pin: true, col: 0, last: false}, {pin: true, col: 1, last: true},
  {pin: false, col: 2, last: false}, {pin: false, col: 3, last: false}]));
test('pinPlan: full-width row is not pinned', () => assert.deepEqual(SH.pinPlan([12], 2), [{pin: false, col: 0, last: false}]));
test('pinPlan: colspan 2 first cell is pinned and last', () => assert.deepEqual(SH.pinPlan([2, 1, 1], 2), [
  {pin: true, col: 0, last: true}, {pin: false, col: 2, last: false}, {pin: false, col: 3, last: false}]));
test('pinPlan: straddling cell is not pinned', () => assert.deepEqual(SH.pinPlan([1, 2, 1], 2), [
  {pin: true, col: 0, last: false}, {pin: false, col: 1, last: false}, {pin: false, col: 3, last: false}]));
