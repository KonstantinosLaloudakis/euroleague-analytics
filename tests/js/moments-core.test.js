const test = require('node:test');
const assert = require('node:assert/strict');
const C = require('../../docs/moments-core.js');

const SEASONS = [2007, 2008, 2012, 2026];
const DEF = { tab: 'shots', season: 'all', phase: 'ALL', sort: 'clutch' };

test('parseState defaults', () => {
  assert.deepEqual(C.parseState('', SEASONS), DEF);
  assert.deepEqual(C.parseState('?', SEASONS), DEF);
});

test('parseState valid values', () => {
  assert.deepEqual(C.parseState('?tab=leaders&season=2012&phase=FF&sort=all', SEASONS),
    { tab: 'leaders', season: 2012, phase: 'FF', sort: 'all' });
  assert.equal(C.parseState('tab=leaders', SEASONS).tab, 'leaders');
});

test('parseState unknown values fall back', () => {
  assert.deepEqual(C.parseState('?tab=x&season=1999&phase=XX&sort=nope', SEASONS), DEF);
  assert.equal(C.parseState('?season=abc', SEASONS).season, 'all');
  assert.equal(C.parseState('?season=2012abc', SEASONS).season, 'all');
});

test('stateQuery round trip', () => {
  const q = 'tab=leaders&season=2012&phase=PO&sort=all';
  assert.equal(C.stateQuery(C.parseState(q, SEASONS)), q);
  const d = 'tab=shots&season=all&phase=ALL&sort=clutch';
  assert.equal(C.stateQuery(C.parseState(d, SEASONS)), d);
});

test('clockLabel', () => {
  assert.equal(C.clockLabel(4, '00:08'), 'Q4 0:08');
  assert.equal(C.clockLabel(5, '00:02'), 'OT1 0:02');
  assert.equal(C.clockLabel(6, '03:10'), 'OT2 3:10');
  assert.equal(C.clockLabel(1, '10:00'), 'Q1 10:00');
  assert.equal(C.clockLabel(4, '00:20', true), '\u2248Q4 0:20');
  assert.equal(C.clockLabel(4, '00:20', false), 'Q4 0:20');
});

test('swingLabel', () => {
  assert.equal(C.swingLabel(70.6), '+71%');
  assert.equal(C.swingLabel(0.3), '+1%');
  assert.equal(C.swingLabel(0), '+1%');
  assert.equal(C.swingLabel(100), '+100%');
});

test('wpaLabel', () => {
  assert.equal(C.wpaLabel(38.91), '+38.9');
  assert.equal(C.wpaLabel(-0.04), '0.0');
  assert.equal(C.wpaLabel(-1.26), '-1.3');
});

test('shotLabel', () => {
  assert.equal(C.shotLabel({ shot: '3PT', ft: 0 }), '3PT');
  assert.equal(C.shotLabel({ shot: 'Dunk', ft: 0 }), 'Dunk');
  assert.equal(C.shotLabel({ shot: 'FT', ft: 2 }), 'Free throws ×2');
  assert.equal(C.shotLabel({ shot: 'FT', ft: 1 }), 'Free throw');
});

test('phaseLabel', () => {
  assert.equal(C.phaseLabel('ALL'), 'All phases');
  assert.equal(C.phaseLabel('RS'), 'Regular season');
  assert.equal(C.phaseLabel('PI'), 'Play-in');
  assert.equal(C.phaseLabel('PO'), 'Playoffs');
  assert.equal(C.phaseLabel('FF'), 'Final Four');
});
