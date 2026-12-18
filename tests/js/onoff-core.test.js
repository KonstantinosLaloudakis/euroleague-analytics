const test = require('node:test');
const assert = require('node:assert');
const OC = require('../../docs/onoff-core.js');

// players: 0 P (target), 1 M (teammate), 2 O (opponent), 3 X (sits game 2), 4..9 fillers, 10 traded-only
const STATS = ['2PM', '2PA', '3PM', '3PA', 'FTM', 'FTA', 'OREB', 'DREB', 'AST', 'STL', 'BLK', 'TOV'];
const players = [];
for (let i = 0; i < 12; i++) players.push({ code: i === 11 ? null : String(100000 + i), name: 'P' + i });
const T = [0, 1, 4, 5, 6]; // P, M + fillers (team AAA)
const T2 = [3, 1, 4, 5, 6]; // X instead of P
const U = [2, 7, 8, 9, 10]; // opponents (BBB)
const U2 = [11, 7, 8, 9, 10];
function mk() {
  // game 1: AAA(a) vs BBB; game 2: BBB(a) vs AAA(b) with P absent
  // game 3: CCC(a) vs AAA(b) with P on b (side swap)
  return {
    season: 2025, games: 3, stats: STATS, players,
    stints: {
      g:   [1, 1, 1, 2, 3, 3],
      ta:  ['AAA', 'AAA', 'AAA', 'BBB', 'CCC', 'CCC'],
      tb:  ['BBB', 'BBB', 'BBB', 'AAA', 'AAA', 'AAA'],
      a:   [T, T2, T, U, U, U],
      b:   [U, U, U2, T2, T, T2],
      pa:  [10, 4, 6, 20, 3, 5],
      pb:  [8, 2, 3, 22, 7, 9],
      poss:[20, 10, 10, 30, 8, 12],
      sec: [300, 100, 100, 400, 80, 120],
    },
    box: [
      [0, 0, 2, 0, 1, 3, 0, 3, 2, 0, 7, 1, 0, 8, 5, 0, 11, 1, 1, 0, 9],
      [3, 0, 5],
      [0, 4, 3, 0, 5, 4, 0, 6, 1, 0, 7, 1],
      [],
      [1, 4, 9],
      [],
    ],
  };
}

test('playerIndex', () => {
  const d = mk();
  assert.strictEqual(OC.playerIndex(d, '100000'), 0);
  assert.strictEqual(OC.playerIndex(d, 'nope'), -1);
});

test('on/off sums, side swap, off excludes missed game', () => {
  const r = OC.computeSplits(mk(), { p: 0, team: 'AAA', filters: [] });
  // on: stints 0, 2 (a side) and 4 (b side)
  assert.strictEqual(r.on.stints, 3);
  assert.strictEqual(r.on.poss, (20 + 10 + 12 * 0 + 8) / 2);
  assert.strictEqual(r.on.ptsFor, 10 + 6 + 7);
  assert.strictEqual(r.on.ptsAgainst, 8 + 3 + 3);
  assert.strictEqual(r.on.sec, 300 + 100 + 80);
  assert.ok(Math.abs(r.on.ortg - 23 / 19 * 100) < 1e-9);
  assert.ok(Math.abs(r.on.net - (r.on.ortg - r.on.drtg)) < 1e-9);
  // off: stints 1 and 5 (game 2 excluded)
  assert.strictEqual(r.off.stints, 2);
  assert.strictEqual(r.off.poss, (10 + 12) / 2);
  assert.strictEqual(r.off.ptsFor, 4 + 9);
  assert.strictEqual(r.off.ptsAgainst, 2 + 5);
  assert.strictEqual(r.games, 2);
  assert.strictEqual(r.off.box, null);
  assert.ok(r.on.small && r.off.small);
});

test('filters: with teammate, without opponent, applied to off too', () => {
  const d = mk();
  const withX = OC.computeSplits(d, { p: 0, team: 'AAA', filters: [{ q: 3, mode: 'with', side: 'team' }] });
  assert.strictEqual(withX.on.stints, 0);
  assert.strictEqual(withX.off.stints, 2);
  const withM = OC.computeSplits(d, { p: 0, team: 'AAA', filters: [{ q: 1, mode: 'with', side: 'team' }] });
  assert.strictEqual(withM.on.stints, 3);
  const woOpp = OC.computeSplits(d, { p: 0, team: 'AAA', filters: [{ q: 11, mode: 'without', side: 'opp' }] });
  assert.strictEqual(woOpp.on.stints, 2);
  assert.strictEqual(woOpp.off.stints, 2);
  const woMate = OC.computeSplits(d, { p: 0, team: 'AAA', filters: [{ q: 3, mode: 'without', side: 'team' }] });
  assert.strictEqual(woMate.on.stints, 3);
  assert.strictEqual(woMate.off.stints, 0);
});

test('empty split gives zeros, null ratings, small', () => {
  const r = OC.computeSplits(mk(), { p: 0, team: 'AAA', filters: [{ q: 3, mode: 'with', side: 'team' }] });
  assert.strictEqual(r.on.poss, 0);
  assert.strictEqual(r.on.ortg, null);
  assert.strictEqual(r.on.drtg, null);
  assert.strictEqual(r.on.net, null);
  assert.strictEqual(r.on.small, true);
  assert.strictEqual(r.on.box.per100.PTS, 0);
});

test('100+ poss is not small', () => {
  const d = mk();
  d.stints.poss[0] = 400;
  const r = OC.computeSplits(d, { p: 0, team: 'AAA', filters: [] });
  assert.strictEqual(r.on.small, false);
});

test('box per100 and shooting from triples, other players ignored', () => {
  const r = OC.computeSplits(mk(), { p: 0, team: 'AAA', filters: [] });
  const poss = r.on.poss; // 19
  assert.deepStrictEqual(r.on.box.shooting, { '2P': [2, 3], '3P': [0, 2], 'FT': [3, 4] });
  const b = r.on.box.per100;
  assert.ok(Math.abs(b.PTS - 7 / poss * 100) < 1e-9);
  assert.ok(Math.abs(b.REB - 3 / poss * 100) < 1e-9);
  assert.ok(Math.abs(b.AST - 5 / poss * 100) < 1e-9);
  assert.ok(Math.abs(b.TOV - 1 / poss * 100) < 1e-9);
  assert.strictEqual(b.STL, 0);
});

test('duplicate player index in a stint is not double counted', () => {
  const d = mk();
  d.stints.a[0] = [0, 0, 1, 4, 5];
  const r = OC.computeSplits(d, { p: 0, team: 'AAA', filters: [] });
  assert.strictEqual(r.on.stints, 3);
  assert.strictEqual(r.on.ptsFor, 23);
});

test('teamsFor traded player, larger first', () => {
  const d = mk();
  d.stints.a[3] = [0, 7, 8, 9, 10]; // P also on BBB in game 2 (a side)
  d.stints.b[3] = [4, 5, 6, 1, 3];
  const t = OC.teamsFor(d, 0);
  assert.deepStrictEqual(t.map(x => x.team), ['AAA', 'BBB']);
  assert.strictEqual(t[0].poss, 19);
  assert.strictEqual(t[1].poss, 15);
  const r = OC.computeSplits(d, { p: 0, team: 'BBB', filters: [] });
  assert.strictEqual(r.on.stints, 1);
  assert.strictEqual(r.games, 1);
  assert.strictEqual(r.off.stints, 0);
});

test('candidates', () => {
  const c = OC.candidates(mk(), 0, 'AAA');
  assert.deepStrictEqual(c.teammates, [1, 4, 5, 6]);
  assert.deepStrictEqual(c.opponents, [2, 7, 8, 9, 10, 11]);
});

test('parseState and stateQuery', () => {
  const s = OC.parseState('?code=003469&season=2026&f=011987:with,bad,011987:without,003469:with,1:with,2:without,3:with');
  assert.strictEqual(s.code, '003469');
  assert.strictEqual(s.season, 2026);
  assert.strictEqual(s.team, null);
  assert.deepStrictEqual(s.filters, [
    { code: '011987', mode: 'with' }, { code: '1', mode: 'with' }, { code: '2', mode: 'without' },
  ]);
  const q = OC.stateQuery(s);
  assert.strictEqual(q, 'code=003469&season=2026&f=011987:with,1:with,2:without');
  assert.deepStrictEqual(OC.parseState(q), s);
  const t = OC.parseState('code=1&team=PAN');
  assert.strictEqual(t.team, 'PAN');
  assert.deepStrictEqual(OC.parseState(OC.stateQuery(t)), t);
  assert.deepStrictEqual(OC.parseState(''), { code: null, season: null, team: null, filters: [], garbage: false });
});

test('filter: opponent present (side opp, mode with)', () => {
  const r = OC.computeSplits(mk(), { p: 0, team: 'AAA', filters: [{ q: 2, mode: 'with', side: 'opp' }] });
  // O is on U (stints 0, 1, 4, 5); P on in 0 and 4, off in 1 and 5
  assert.strictEqual(r.on.stints, 2);
  assert.strictEqual(r.off.stints, 2);
  assert.strictEqual(r.on.ptsFor, 10 + 7);
});

test('filter: same player as teammate and as opponent in one season', () => {
  const d = mk();
  d.stints.b[4] = [0, 2, 4, 5, 6]; // game 3: O plays WITH P
  d.stints.a[4] = [7, 8, 9, 10, 4];
  const f = (side, mode) => OC.computeSplits(d, { p: 0, team: 'AAA', filters: [{ q: 2, mode, side }] });
  assert.strictEqual(f('team', 'with').on.stints, 1); // stint 4 only
  assert.strictEqual(f('opp', 'with').on.stints, 1); // stint 0 only
  assert.strictEqual(f('team', 'with').off.stints, 0);
  assert.strictEqual(f('opp', 'with').off.stints, 2);
  assert.strictEqual(f('team', 'without').on.stints, 2); // stints 0 and 2 (stint 4 has O as a teammate)
  assert.strictEqual(f('opp', 'without').on.stints, 2);
});

test('filter: player without a career code works as a filter', () => {
  const d = mk();
  assert.strictEqual(players[11].code, null);
  const withIt = OC.computeSplits(d, { p: 0, team: 'AAA', filters: [{ q: 11, mode: 'with', side: 'opp' }] });
  assert.strictEqual(withIt.on.stints, 1); // stint 2
  assert.strictEqual(withIt.off.stints, 0);
  const teamSide = OC.computeSplits(d, { p: 0, team: 'AAA', filters: [{ q: 11, mode: 'with', side: 'team' }] });
  assert.strictEqual(teamSide.on.stints, 0);
});

test('coverage caps each game at official minutes', () => {
  // P on court: game 1 stints 0, 2 (400 s = 6.67 min), game 3 stint 4 (80 s)
  const cols = ['gc', 'team', 'min'];
  const rows = [[1, 'AAA', 5], [2, 'AAA', 10], [3, 'AAA', 3]]; // game 1: lineup 6.67 > official 5
  const c = OC.coverage(mk(), 0, 'AAA', rows, cols);
  assert.strictEqual(c.official, 18);
  assert.ok(Math.abs(c.covered - (5 + 0 + 80 / 60)) < 1e-9);
  assert.ok(c.covered <= c.official);
});

test('split with total possessions below zero gives null ratings, no NaN', () => {
  const d = mk();
  d.stints.poss[0] = -4; d.stints.poss[2] = 0; d.stints.poss[4] = 2; // P on-court stints sum to -2
  const r = OC.computeSplits(d, { p: 0, team: 'AAA', filters: [] });
  assert.ok(r.on.poss <= 0);
  assert.strictEqual(r.on.ortg, null);
  assert.strictEqual(r.on.drtg, null);
  assert.strictEqual(r.on.net, null);
  assert.ok(Object.values(r.on.box.per100).every(v => Number.isFinite(v)));
});

// ── garbage-time switch ─────────────────────────────────────────────────────
function withGt(gt) { const d = mk(); d.stints.gt = gt; return d; }

test('computeSplits excludes gt stints by default', () => {
  // stint 2 (P on, game 1) and stint 5 (P off, game 3) are garbage
  const d = withGt([0, 0, 1, 0, 0, 1]);
  const r = OC.computeSplits(d, { p: 0, team: 'AAA', filters: [] });
  assert.strictEqual(r.on.stints, 2);
  assert.strictEqual(r.on.poss, (20 + 8) / 2);
  assert.strictEqual(r.on.sec, 300 + 80);
  assert.strictEqual(r.on.ptsFor, 10 + 7);
  assert.strictEqual(r.on.ptsAgainst, 8 + 3);
  assert.strictEqual(r.off.stints, 1);
  assert.strictEqual(r.off.poss, 10 / 2);
  assert.strictEqual(r.games, 2);
  // box events of the garbage stint 2 (P: 2PM 4, 2PA 5 ...) are dropped
  const full = OC.computeSplits(mk(), { p: 0, team: 'AAA', filters: [] });
  assert.ok(r.on.box.shooting.FT[1] === full.on.box.shooting.FT[1] - 4);
  // coverage counts gt stints too (data-quality measure vs box-score minutes)
  const cols = ['gc', 'team', 'min'];
  const rows = [[1, 'AAA', 20], [3, 'AAA', 20]];
  assert.deepStrictEqual(OC.coverage(d, 0, 'AAA', rows, cols), OC.coverage(mk(), 0, 'AAA', rows, cols));
  assert.ok(Math.abs(OC.coverage(d, 0, 'AAA', rows, cols).covered - (300 + 100 + 80) / 60) < 1e-9);
});

test('a game whose only stints for the player are garbage is not counted', () => {
  const d = withGt([0, 0, 0, 0, 1, 1]); // game 3 fully garbage
  const r = OC.computeSplits(d, { p: 0, team: 'AAA', filters: [] });
  assert.strictEqual(r.games, 1);
  assert.strictEqual(r.off.stints, 1);
});

test('computeSplits with garbage: true equals the unfiltered sums', () => {
  const plain = OC.computeSplits(mk(), { p: 0, team: 'AAA', filters: [] });
  const inc = OC.computeSplits(withGt([0, 1, 1, 0, 0, 1]), { p: 0, team: 'AAA', filters: [], garbage: true });
  assert.deepStrictEqual(inc, plain);
  const cols = ['gc', 'team', 'min'];
  const rows = [[1, 'AAA', 5], [2, 'AAA', 10], [3, 'AAA', 3]];
  assert.deepStrictEqual(OC.coverage(withGt([0, 1, 1, 0, 0, 1]), 0, 'AAA', rows, cols), OC.coverage(mk(), 0, 'AAA', rows, cols));
});

test('missing gt column counts as 0', () => {
  const a = OC.computeSplits(mk(), { p: 0, team: 'AAA', filters: [] });
  const b = OC.computeSplits(mk(), { p: 0, team: 'AAA', filters: [], garbage: true });
  assert.deepStrictEqual(a, b);
});

test('all-garbage player gives null ratings, no NaN', () => {
  const d = withGt([1, 1, 1, 1, 1, 1]);
  const r = OC.computeSplits(d, { p: 0, team: 'AAA', filters: [] });
  assert.strictEqual(r.games, 0);
  [r.on, r.off].forEach(s => {
    assert.strictEqual(s.stints, 0);
    assert.strictEqual(s.ortg, null);
    assert.strictEqual(s.drtg, null);
    assert.strictEqual(s.net, null);
  });
  assert.ok(Object.values(r.on.box.per100).every(v => Number.isFinite(v)));
});

test('stateQuery/parseState round-trip gt=1; default omits it', () => {
  const s = OC.parseState('?code=1&season=2025&gt=1');
  assert.strictEqual(s.garbage, true);
  const q = OC.stateQuery(s);
  assert.ok(/(^|&)gt=1(&|$)/.test(q));
  assert.deepStrictEqual(OC.parseState(q), s);
  const d = OC.parseState('?code=1&season=2025');
  assert.strictEqual(d.garbage, false);
  assert.ok(!/gt=/.test(OC.stateQuery(d)));
  assert.strictEqual(OC.parseState('?code=1&gt=0').garbage, false);
});

test('onlyGarbage: true only when every stint for the team is garbage time', () => {
  const d = mk();
  d.stints.gt = d.stints.g.map(() => 0);
  assert.strictEqual(OC.onlyGarbage(d, 0, 'AAA'), false);
  d.stints.gt = d.stints.g.map((g, i) => (d.stints.ta[i] === 'AAA' || d.stints.tb[i] === 'AAA' ? 1 : 0));
  assert.strictEqual(OC.onlyGarbage(d, 0, 'AAA'), true);
  assert.strictEqual(OC.onlyGarbage(d, 0, 'ZZZ'), false);
});
