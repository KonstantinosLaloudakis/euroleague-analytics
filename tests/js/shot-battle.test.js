const test = require('node:test');
const assert = require('node:assert/strict');
const B = require('../../docs/shot-battle.js');

const row = (o) => Object.assign({ home: 'OLY', away: 'PAN', hp: 80, ap: 70, hx: 85, ax: 75 }, o);
const names = { OLY: 'Olympiacos', PAN: 'Panathinaikos' };

test('verdict: even under 2 expected points', () => {
  assert.equal(B.verdict(row({ hx: 80, ax: 78.5 })), 'Even shot battle');
  assert.equal(B.EVEN, 2);
});

test('verdict: leader won', () => {
  assert.equal(B.verdict(row(), c => names[c]), 'Olympiacos won the shot battle by 10.0 expected points');
});

test('verdict: leader lost adds the winner', () => {
  assert.equal(B.verdict(row({ hp: 70, ap: 75 }), c => names[c]),
    'Olympiacos won the shot battle by 10.0 expected points · Panathinaikos won anyway');
  assert.equal(B.verdict(row({ hx: 70, ax: 75.25 })), 'PAN won the shot battle by 5.3 expected points · OLY won anyway');
});

test('cardHtml of null is empty and escapes names', () => {
  assert.equal(B.cardHtml(null), '');
  assert.match(B.cardHtml(row({ home: '<b>' })), /&lt;b&gt;/);
});

test('load resolves null on failure', async () => {
  global.fetch = async () => ({ ok: false, status: 404 });
  assert.equal(await B.load(1999), null);
  global.fetch = async () => ({ ok: true, json: async () => ({ games: [{ gc: 3, home: 'A' }] }) });
  assert.deepEqual(await B.load(2000), { 3: { gc: 3, home: 'A' } });
});

test('signed uses a real minus and drops the sign on zero', () => {
  assert.equal(B.signed(-0.45), '\u22120.45');
  assert.equal(B.signed(0.12), '+0.12');
  assert.equal(B.signed(-0.001), '0.00');
  assert.equal(B.signed(3.14159, 1), '+3.1');
});

test('load retries after a failure but caches a success', async () => {
  let calls = 0;
  global.fetch = async () => { calls++; return { ok: false, status: 500 }; };
  assert.equal(await B.load(2001), null);
  global.fetch = async () => { calls++; return { ok: true, json: async () => ({ games: [{ gc: 9 }] }) }; };
  assert.deepEqual(await B.load(2001), { 9: { gc: 9 } });
  await B.load(2001);
  assert.equal(calls, 2);
});
