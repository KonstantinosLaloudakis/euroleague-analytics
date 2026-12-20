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

const ATO = { ato: [100, 106], dead: [1000, 1090], live: [800, 920] };

test('atoSummary gives n and points per possession, null when empty', () => {
  const s = C.atoSummary(ATO);
  assert.deepEqual(s.ato, { n: 100, ppp: 1.06 });
  assert.deepEqual(s.dead, { n: 1000, ppp: 1.09 });
  assert.equal(s.live.ppp, 1.15);
  const e = C.atoSummary({ ato: [0, 0], dead: [5, 5], live: [0, 0] });
  assert.deepEqual(e.ato, { n: 0, ppp: null });
  assert.equal(C.atoSummary(undefined).dead.ppp, null);
});

test('atoSentence quotes both rates with two decimals', () => {
  const s = C.atoSentence(C.atoSummary(ATO));
  assert.match(s, /1\.06 points per possession/);
  assert.match(s, /1\.09/);
  assert.equal(typeof C.atoSentence(C.atoSummary(undefined)), 'string');
  assert.doesNotMatch(C.atoSentence(C.atoSummary(undefined)), /null|NaN/);
});

const ICE = {
  all: { iced: [200, 150, 154], not: [1000, 740, 745] },
  late: { iced: [0, 0, 0], not: [100, 70, 74] },
};

test('iceSummary: made and expected as fractions, gap in points, null when empty', () => {
  const s = C.iceSummary(ICE);
  assert.equal(s.all.iced.n, 200);
  assert.ok(Math.abs(s.all.iced.pct - 0.75) < 1e-12);
  assert.ok(Math.abs(s.all.iced.exp - 0.77) < 1e-12);
  assert.ok(Math.abs(s.all.iced.gap - -2) < 1e-9);
  assert.ok(Math.abs(s.late.not.gap - -4) < 1e-9);
  assert.deepEqual(s.late.iced, { n: 0, pct: null, exp: null, gap: null });
  assert.equal(C.iceSummary(undefined).all.not.n, 0);
});

test('iceSentence names made, expected and the gap', () => {
  const s = C.iceSentence(C.iceSummary(ICE));
  assert.match(s, /75\.0%/);
  assert.match(s, /77\.0%/);
  assert.match(s, /\u22122\.0/);
  assert.doesNotMatch(C.iceSentence(C.iceSummary(undefined)), /null|NaN/);
});

test('coachRows: ATO edge shrinks the own dead-ball rate toward the league and the edge toward zero', () => {
  const row = {
    team: 'MAD', coach: 'LASO|P', name: 'Pablo Laso', games: 30, runs: 40, runs_to: 10, trig_sum: 90,
    to_n: [6, 4, 0, 0], to_stop: 7, to_net: 8, no_n: 0, no_stop: 0, no_net: 0,
    ato_n: 50, ato_pts: 60, dead_n: 450, dead_pts: 500,
  };
  const opts = { leagueDeadPpp: 1.0, atoPriorK: 100, deadPrior: 50 };
  const [r] = C.coachRows([row], LEAGUE_ALL, 30, 20, opts);
  const ownDead = (500 + 50 * 1.0) / (450 + 50); // 1.1
  const edge = ((60 - 50 * ownDead) / 50) * (50 / 150);
  assert.ok(Math.abs(r.atoEdge - edge) < 1e-12);
  assert.equal(r.atoPpp, 1.2);
  assert.equal(r.atoN, 50);
});

test('coachRows: no after-timeout plays gives null ATO fields; options optional', () => {
  const row = { team: 'MAD', coach: 'X|Y', name: 'X Y', games: 5, runs: 0, runs_to: 0, trig_sum: 0,
    to_n: [0, 0, 0, 0], to_stop: 0, to_net: 0, no_n: 0, no_stop: 0, no_net: 0, ato_n: 0, ato_pts: 0, dead_n: 10, dead_pts: 10 };
  const [r] = C.coachRows([row], LEAGUE_ALL, 30, 20, { leagueDeadPpp: 1.0, atoPriorK: 100, deadPrior: 50 });
  assert.equal(r.atoPpp, null);
  assert.equal(r.atoEdge, null);
  const [r2] = C.coachRows([row], LEAGUE_ALL, 30);
  assert.equal(r2.atoEdge, null);
});

test('gapTxt rounds before choosing the sign', () => {
  assert.equal(C.gapTxt(-0.04), '0.0');
  assert.equal(C.gapTxt(0.04), '0.0');
  assert.equal(C.gapTxt(-0.4), '\u22120.4');
  assert.equal(C.gapTxt(1.26), '+1.3');
});
