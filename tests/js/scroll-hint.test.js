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
