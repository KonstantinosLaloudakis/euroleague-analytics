const test = require('node:test');
const assert = require('node:assert/strict');
const C = require('../../docs/timeouts-core.js');

const LEAGUE = {
  '8-9': { to: [10, 6, 5], no: [40, 20, 20] },
  '10-11': { to: [0, 0, 0], no: [10, 5, 10] },
  '12-13': { to: [4, 2, 4], no: [8, 4, 8] },
  '14+': { to: [1, 1, 2], no: [2, 1, 2] },
};

test('verdict sums per bucket and overall', () => {
  const v = C.verdict(LEAGUE);
  assert.deepEqual(v.buckets.map(b => b.key), ['8-9', '10-11', '12-13', '14+']);
  assert.deepEqual(v.buckets[0].to, { n: 10, stop: 0.6, net: 0.5 });
  assert.deepEqual(v.buckets[0].no, { n: 40, stop: 0.5, net: 0.5 });
  assert.deepEqual(v.all.to, { n: 15, stop: 9 / 15, net: 11 / 15 });
  assert.equal(v.all.no.n, 60);
});

test('a bucket with no timeouts gives null rates', () => {
  const b = C.verdict(LEAGUE).buckets[1];
  assert.equal(b.to.n, 0);
  assert.equal(b.to.stop, null);
  assert.equal(b.to.net, null);
  assert.equal(b.no.stop, 0.5);
});

test('sentence has both percentages with one decimal', () => {
  const s = C.sentence({ to: { n: 5, stop: 0.597, net: 0 }, no: { n: 9, stop: 0.586, net: 0 } });
  assert.match(s, /59\.7%/);
  assert.match(s, /58\.6%/);
});

test('sentence copes with no data', () => {
  assert.equal(typeof C.sentence({ to: { n: 0, stop: null, net: null }, no: { n: 0, stop: null, net: null } }), 'string');
});

const LEAGUE_ALL = {
  '8-9': { to: [0, 0, 0], no: [100, 50, 100] },   // no mean +1.0
  '10-11': { to: [0, 0, 0], no: [50, 20, -50] },  // no mean -1.0
  '12-13': { to: [0, 0, 0], no: [10, 5, 0] },
  '14+': { to: [0, 0, 0], no: [10, 5, 0] },
};

test('coachRows: timeout edge with no own no-timeout data falls back to the league mean', () => {
  const row = {
    team: 'MAD', coach: 'LASO|P', name: 'Pablo Laso', games: 30, runs: 40, runs_to: 10, trig_sum: 90,
    to_n: [6, 4, 0, 0], to_stop: 7, to_net: 8, no_n: 0, no_stop: 0, no_net: 0,
    no_b: [[0, 0, 0], [0, 0, 0], [0, 0, 0], [0, 0, 0]],
  };
  const [r] = C.coachRows([row], LEAGUE_ALL, 30, 20);
  // expected = 6*1 + 4*(-1) = 2; (8-2)/10 = 0.6; shrink 10/40
  assert.equal(r.n, 10);
  assert.ok(Math.abs(r.edge - 0.6 * 10 / 40) < 1e-12);
  assert.equal(r.calledPct, 0.25);
  assert.equal(r.trigger, 9);
  assert.equal(r.stopPct, 0.7);
  assert.deepEqual(r.teams, ['MAD']);
  assert.equal(r.name, 'Pablo Laso');
});

test('coachRows: expected per bucket is the coach\'s own no-timeout mean shrunk toward the league', () => {
  const row = {
    team: 'MAD', coach: 'LASO|P', name: 'Pablo Laso', games: 30, runs: 40, runs_to: 10, trig_sum: 90,
    to_n: [6, 4, 0, 0], to_stop: 7, to_net: 8, no_n: 50, no_stop: 30, no_net: 70,
    no_b: [[20, 12, 60], [30, 18, 10], [0, 0, 0], [0, 0, 0]],
  };
  const [r] = C.coachRows([row], LEAGUE_ALL, 30, 20);
  // 8-9: (60 + 20*1) / (20 + 20) = 2; 10-11: (10 + 20*(-1)) / (30 + 20) = -0.2
  const expected = 6 * 2 + 4 * -0.2;
  assert.ok(Math.abs(r.edge - ((8 - expected) / 10) * (10 / 40)) < 1e-12);
  // a strong team (own no-timeout mean above the league) gets a lower edge than against the league mean
  const [lg] = C.coachRows([Object.assign({}, row, { no_b: undefined })], LEAGUE_ALL, 30, 20);
  assert.ok(r.edge < lg.edge);
});

test('coachRows: trigger null with no timeouts; uses teams list when given', () => {
  const row = { coach: 'X|Y', name: 'X Y', teams: ['A', 'B'], games: 5, runs: 0, runs_to: 0, trig_sum: 0,
    to_n: [0, 0, 0, 0], to_stop: 0, to_net: 0, no_n: 0, no_stop: 0, no_net: 0 };
  const [r] = C.coachRows([row], LEAGUE_ALL, 30);
  assert.equal(r.trigger, null);
  assert.equal(r.calledPct, null);
  assert.equal(r.stopPct, null);
  assert.equal(r.edge, null);
  assert.deepEqual(r.teams, ['A', 'B']);
});

test('coachRows: season rows with coach null read "Coach not recorded"', () => {
  const row = { team: 'OLY', coach: null, name: null, games: 30, runs: 20, runs_to: 5, trig_sum: 45,
    to_n: [5, 0, 0, 0], to_stop: 3, to_net: 2, no_n: 15, no_stop: 8, no_net: 6 };
  const [r] = C.coachRows([row], LEAGUE_ALL, 30);
  assert.equal(r.name, 'Coach not recorded');
  assert.equal(r.key, null);
  assert.deepEqual(r.teams, ['OLY']);
});

test('filterRows keeps rows with enough runs unless showAll', () => {
  const rows = [{ runs: 40 }, { runs: 39 }, { runs: 0 }];
  assert.equal(C.filterRows(rows, 40, false).length, 1);
  assert.equal(C.filterRows(rows, 40, true).length, 3);
});

test('sortRows sorts numbers and names, nulls last, without mutating', () => {
  const rows = [{ name: 'B', edge: 0.1 }, { name: 'A', edge: null }, { name: 'C', edge: 0.5 }];
  assert.deepEqual(C.sortRows(rows, 'edge', 'desc').map(r => r.name), ['C', 'B', 'A']);
  assert.deepEqual(C.sortRows(rows, 'edge', 'asc').map(r => r.name), ['B', 'C', 'A']);
  assert.deepEqual(C.sortRows(rows, 'name', 'asc').map(r => r.name), ['A', 'B', 'C']);
  assert.equal(rows[0].name, 'B');
});
