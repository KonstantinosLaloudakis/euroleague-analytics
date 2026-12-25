const test = require('node:test');
const assert = require('node:assert/strict');
const C = require('../../docs/scouting-core.js');

const pl = (c, n, t, asd, used, more = {}) => Object.assign({
  c, n, t, age: 30, s: 2040, gp: 10, mpg: 25, pts: 10, v: { asd, used, f3: 0.5, efg: 0.55, ftr: 0.2 }, p: { tov: 0.83, oreb: 0.05, dreb: 1 },
  l: { s: 2040, v: { f3: 0.61, reb36: 4.7, ast36: 2.7, asd, used, pts36: 15.3, mpg: 25.7, p3: 0.372 } },
}, more);
const club = () => ({ fg3_rate: [40.7, 13, 20], efg: [57.1, 1, 20], tov_rate: [17.1, 9, 20], oreb_rate: [33, 7, 20], dreb_rate: [68.9, 20, 20], fta_rate: [33.9, 6, 20] });
const row = (k, a, b, lo, hi, n = 439) => ({ k, a, b, lo, hi, n, inside: 0.8 });
const move = (when, group, kind, n) => ({ when, group, kind, n, less: n, min: [-6.6, -17.8, -1], pts: [-4.1, -7.7, -1.8] });
const INDEX = {
  season: 2040, over: false,
  players: [
    pl('1', 'LOYD, JORDAN', 'IST', 0.68, 0.18),
    pl('2', 'WARD, TYSON', 'OLY', 0.67, 0.18),
    pl('3', 'JOSEPH, CORY', 'OLY', 0.6, 0.19),
    pl('4', 'ABLE, ANN', 'OLY', 0.1, 0.3),
    pl('5', 'ONLY, MAN', 'MAD', 0.9, 0.1),
    pl('6', 'NONE, ZED', 'MAD', null, null, { mpg: 12, l: null }),
  ],
  clubs: { IST: club(), OLY: club(), MAD: club() },
  sd: { asd: 0.2, used: 0.05, f3: 0.2 },
  lasting: [row('f3', 0.036, 0.932, -0.092, 0.101), row('reb36', 0.575, 0.87, -1.291, 1.296), row('ast36', 0.483, 0.827, -1.063, 1.054),
    row('asd', 0.117, 0.801, -0.141, 0.119), row('used', 0.064, 0.663, -0.043, 0.048), row('pts36', 5.503, 0.61, -3.257, 3.625),
    row('mpg', 13.467, 0.364, -5.475, 5.351), row('p3', 0.302, 0.19, -0.06, 0.067, 236)],
  after: ['during', 'between'].flatMap(w => ['low', 'high'].flatMap(g => [move(w, g, 'moved', w === 'during' ? 17 : 463), move(w, g, 'stayed', 850)])),
};

test('parse: unknown players, his own club and unknown clubs are dropped', () => {
  assert.deepEqual(C.parse('?player=1&team=OLY', INDEX), { player: '1', team: 'OLY' });
  assert.deepEqual(C.parse('?player=1&team=oly', INDEX), { player: '1', team: 'OLY' });
  assert.deepEqual(C.parse('?player=99&team=OLY', INDEX), { player: null, team: 'OLY' });
  assert.deepEqual(C.parse('?player=1&team=IST', INDEX), { player: '1', team: null });
  assert.deepEqual(C.parse('?player=1&team=XXX', INDEX), { player: '1', team: null });
  assert.deepEqual(C.parse('?player=1&team=constructor', INDEX), { player: '1', team: null });
  assert.deepEqual(C.parse('', INDEX), { player: null, team: null });
});

test('url: only what is chosen', () => {
  assert.equal(C.url({ player: '009754', team: 'OLY' }), '?player=009754&team=OLY');
  assert.equal(C.url({ player: '009754', team: null }), '?player=009754');
  assert.equal(C.url({ player: null, team: 'OLY' }), '?team=OLY');
  assert.equal(C.url({ player: null, team: null }), '');
});

test('clubsFor: every club but his own', () => {
  assert.deepEqual(C.clubsFor(INDEX, '1').sort(), ['MAD', 'OLY']);
  assert.deepEqual(C.clubsFor(INDEX, null).sort(), ['IST', 'MAD', 'OLY']);
});

test('nearest: distance on both axes, each divided by its spread; ties by name; one player gives one name', () => {
  assert.deepEqual(C.nearest(INDEX, '1', 'OLY').map(p => p.c), ['2', '3']);
  assert.deepEqual(C.nearest(INDEX, '1', 'MAD').map(p => p.c), ['5']);   // the man without values is not on the map
  assert.deepEqual(C.nearest(INDEX, '6', 'OLY'), []);
  const tied = Object.assign({}, INDEX, { players: [INDEX.players[0], pl('b', 'BEE, B', 'OLY', 0.68, 0.19), pl('a', 'AYE, A', 'OLY', 0.68, 0.17)] });
  assert.deepEqual(C.nearest(tied, '1', 'OLY').map(p => p.c), ['a', 'b']);
});

test('nearest: the share of threes counts too', () => {
  const who = (c, asd, f3) => pl(c, c, c === 'him' ? 'IST' : 'OLY', asd, 0.18, { v: { asd, used: 0.18, f3, efg: 0.5, ftr: 0.2 } });
  const index = Object.assign({}, INDEX, { players: [who('him', 0.68, 0.61), who('big', 0.68, 0.02), who('guard', 0.55, 0.6), who('blank', 0.68, null)] });
  assert.deepEqual(C.nearest(index, 'him', 'OLY').map(p => p.c), ['guard', 'big']);
});

test('bare: all eight numbers from b, the three-point % only with enough tries', () => {
  const b = { f3: 0.5, reb36: 2.4, ast36: 0, asd: 0.55, used: 0.2, pts36: 14.9, mpg: 15.7, p3: 0.41 };
  const at = x => Object.assign({}, INDEX, { players: [pl('n', 'N, N', 'IST', 0.5, 0.2, { l: null, b: x })] });
  assert.deepEqual(C.bare(at(b), 'n').map(r => [r.key, r.now]), Object.entries(b));
  assert.deepEqual(C.bare(at(Object.assign({}, b, { p3: null })), 'n').map(r => r.key), Object.keys(b).slice(0, 7));
});

test('noThrees: true when his three-point percentage is left out for too few tries', () => {
  assert.equal(C.noThrees(INDEX, '1'), false);
  const at = more => Object.assign({}, INDEX, { players: [pl('n', 'N, N', 'IST', 0.5, 0.2, more)] });
  assert.equal(C.noThrees(at({ l: { s: 2040, v: { p3: null } } }), 'n'), true);
  assert.equal(C.noThrees(at({ l: null, b: { p3: null } }), 'n'), true);
  assert.equal(C.noThrees(at({ l: null, b: { p3: 0 } }), 'n'), false);
});

test('landmarks: most points a game among this season\u2019s numbers, ties by name', () => {
  const players = [pl('a', 'A', 'IST', 0.5, 0.2, { pts: 12 }), pl('b', 'B', 'IST', 0.5, 0.2, { pts: 20 }), pl('old', 'O', 'IST', 0.5, 0.2, { pts: 30, s: 2039 }),
    pl('d', 'D', 'IST', 0.5, 0.2, { pts: 12 }), pl('off', 'F', 'IST', null, null, { pts: 40 })];
  const index = Object.assign({}, INDEX, { players });
  /* too few with this season's numbers to name anybody */
  assert.deepEqual(C.landmarks(index), []);
  const more = n => Object.assign({}, INDEX, { players: players.concat(Array.from({ length: n }, (_, i) => pl('x' + i, 'X' + i, 'IST', 0.5, 0.2, { pts: 5 }))) });
  assert.deepEqual(C.landmarks(more(8)), []);   // 11
  assert.deepEqual(C.landmarks(more(9)).map(p => p.c).slice(0, 4), ['b', 'a', 'd', 'x0']);   // 12
  assert.equal(C.landmarks(more(20)).length, 12);
});

test('roomy: keeps, in order, the points whose names stay plainly by their dots', () => {
  const area = { width: 260, height: 300 };
  const pts = [{ x: 50, y: 50, text: 'One' }, { x: 180, y: 200, text: 'Two' }, { x: 52, y: 52, text: 'Crowded' }, { x: 56, y: 48, text: 'Alsocrowded' }, { x: 100, y: 250, text: 'Three' }];
  const kept = C.roomy(pts, area);
  assert.ok(kept.length >= 3 && kept.length < pts.length);
  assert.deepEqual(kept.slice(0, 2).map(p => p.text), ['One', 'Two']);
  assert.ok(C.placeLabels(kept, area).every(p => !p.far));
});

test('counts with thousands separators', () => {
  assert.equal(C.count(1432), '1,432');
  assert.equal(C.count(463), '463');
  assert.equal(C.count(0), '0');
});

test('beside: six rows, worst club place first, his value or his place', () => {
  const rows = C.beside(INDEX, '1', 'OLY');
  assert.equal(rows.length, 6);
  assert.deepEqual(rows.map(r => r.key), ['dreb_rate', 'fg3_rate', 'tov_rate', 'oreb_rate', 'fta_rate', 'efg']);
  const by = Object.fromEntries(rows.map(r => [r.key, r]));
  assert.equal(by.fg3_rate.own, 0.5);
  assert.equal(by.fg3_rate.club, 40.7);
  assert.equal(by.fg3_rate.rank, 13);
  assert.equal(by.fg3_rate.teams, 20);
  assert.equal(by.efg.own, 0.55);
  assert.equal(by.fta_rate.own, 0.2);
  assert.equal(by.tov_rate.place, 'more than 8 in 10 listed players');
  assert.equal(by.oreb_rate.place, 'fewer than 1 in 10 listed players');
  assert.equal(by.dreb_rate.place, 'more than 9 in 10 listed players');   // never "10 in 10"
  assert.equal(by.tov_rate.own, undefined);
  const bare = Object.assign({}, INDEX, { players: [pl('1', 'A, B', 'IST', 0.5, 0.2, { v: { asd: 0.5, used: 0.2, f3: 0, efg: null, ftr: null }, p: { tov: null, oreb: 0, dreb: 0.5 } })] });
  const b = Object.fromEntries(C.beside(bare, '1', 'OLY').map(r => [r.key, r]));
  assert.equal(b.fg3_rate.own, 0);
  assert.equal(b.efg.own, null);
  assert.equal(b.tov_rate.place, null);
});

test('lasting: the fixed order, the range around the expected value, shares cut to 0-100%', () => {
  const rows = C.lasting(INDEX, '1');
  assert.deepEqual(rows.map(r => r.key), ['f3', 'reb36', 'ast36', 'asd', 'used', 'pts36', 'mpg', 'p3']);
  const f3 = rows[0];
  assert.equal(f3.now, 0.61);
  assert.ok(Math.abs(f3.lo - (0.036 + 0.932 * 0.61 - 0.092)) < 1e-9);
  assert.ok(Math.abs(f3.hi - (0.036 + 0.932 * 0.61 + 0.101)) < 1e-9);
  assert.equal(f3.n, 439);
  assert.equal(rows[7].n, 236);
  const edge = pl('e', 'E, E', 'IST', 1, 0.2);
  edge.l = { s: 2039, v: { f3: 1, reb36: 0, ast36: 0, asd: 0, used: 0, pts36: 0, mpg: 0, p3: null } };
  const cut = C.lasting(Object.assign({}, INDEX, { players: [edge] }), 'e');
  assert.equal(cut.find(r => r.key === 'f3').hi, 1);
  assert.equal(cut.find(r => r.key === 'reb36').lo, 0);
  assert.equal(cut.find(r => r.key === 'reb36').now, 0);   // 0 stays 0
  assert.equal(cut.find(r => r.key === 'p3'), undefined);
  assert.equal(C.lasting(INDEX, '6'), null);
});

test('lasting: a scaled row is wider for a higher number, as in scouting.py', () => {
  const fit = Object.assign(row('ast36', 0.483, 0.827, -0.623, 0.647), { scaled: true });
  const at = (x, f = fit) => C.lasting(Object.assign({}, INDEX, { lasting: [f], players: [pl('s', 'S, S', 'IST', 0.5, 0.2, { l: { s: 2040, v: { ast36: x } } })] }), 's')[0];
  const near = (a, b) => assert.ok(Math.abs(a - b) < 5e-5, a + ' is not ' + b);
  near(at(2.7).lo, 1.6892);
  near(at(2.7).hi, 3.7822);
  near(at(2.7, row('ast36', 0.483, 0.827, -0.623, 0.647)).lo, 2.0929);
  near(at(2.7, row('ast36', 0.483, 0.827, -0.623, 0.647)).hi, 3.3629);
  near(at(0, Object.assign(row('ast36', -0.2, 1, -1, 1), { scaled: true })).hi, 0.1162);
  assert.equal(at(0, Object.assign(row('ast36', -0.2, 1, -1, 1), { scaled: true })).lo, 0);
});

test('after: the four rows of his minutes group, few under 30', () => {
  const rows = C.after(INDEX, '1');
  assert.deepEqual(rows.map(r => [r.when, r.group, r.kind]), [['during', 'high', 'moved'], ['during', 'high', 'stayed'], ['between', 'high', 'moved'], ['between', 'high', 'stayed']]);
  assert.deepEqual(rows.map(r => r.few), [true, false, false, false]);
  assert.equal(C.after(INDEX, '6')[0].group, 'low');
  const at = m => Object.assign({}, INDEX, { players: [pl('m', 'M, M', 'IST', 0.5, 0.2, { mpg: m })] });
  assert.equal(C.after(at(20), 'm')[0].group, 'high');
  assert.equal(C.after(at(19.9), 'm')[0].group, 'low');
});

test('court and season labels', () => {
  assert.deepEqual(C.court(2009), { radius: 625, corner: 625 });
  assert.deepEqual(C.court(2010), { radius: 675, corner: 660 });
  assert.equal(C.seasonLabel(2025), '2025-26');
  assert.equal(C.seasonLabel(2099), '2099-00');
});

test('numbers: a dash for a missing value, 0 as 0', () => {
  assert.equal(C.pct(null), '\u2013');
  assert.equal(C.pct(undefined), '\u2013');
  assert.equal(C.pct(0), '0%');
  assert.equal(C.pct(0.614), '61%');
  assert.equal(C.one(null), '\u2013');
  assert.equal(C.one(0), '0.0');
  assert.equal(C.signed(-4.1), '\u22124.1');
  assert.equal(C.signed(0.6), '+0.6');
  assert.equal(C.signed(0), '0.0');
  assert.equal(C.signed(null), '\u2013');
});

test('placeLabels: no label covers another or a named dot, and all stay inside', () => {
  const pts = [];
  for (let i = 0; i < 14; i++) pts.push({ x: 150 + (i % 4) * 9, y: 200 + (i % 3) * 8, text: 'Surname' + i });
  pts.push({ x: 2, y: 2, text: 'Corner' }, { x: 318, y: 398, text: 'Othercorner' });
  const out = C.placeLabels(pts, { width: 320, height: 400 });
  assert.equal(out.length, pts.length);
  const over = (a, b) => a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1;
  out.forEach((a, i) => {
    assert.ok(a.box.x0 >= 0 && a.box.x1 <= 320 && a.box.y0 >= 0 && a.box.y1 <= 400, JSON.stringify(a));
    out.slice(i + 1).forEach(b => assert.ok(!over(a.box, b.box), a.text + ' over ' + b.text));
    pts.forEach(p => assert.ok(!over(a.box, { x0: p.x - 3, x1: p.x + 3, y0: p.y - 3, y1: p.y + 3 }), a.text + ' over a dot'));
  });
});

const gap = (p, box) => Math.hypot(Math.max(box.x0 - p.x, 0, p.x - box.x1), Math.max(box.y0 - p.y, 0, p.y - box.y1));

/* As on a phone with Tavares and Panathinaikos: two dots on almost the same spot, others close by. */
test('placeLabels: a name not plainly by its own dot has a line to it', () => {
  const pts = [{ x: 182, y: 254, text: 'Tavares', first: true }, { x: 197, y: 232, text: 'Yabusele' }, { x: 202, y: 228, text: 'Mitoglou' },
    { x: 209, y: 215, text: 'Rogkavopoulos' }, { x: 177, y: 205, text: 'Lessort' }, { x: 126, y: 221, text: 'Hayes-Davis' }];
  C.placeLabels(pts, { width: 259, height: 370 }).forEach((s, i) => {
    const own = gap(pts[i], s.box);
    const plain = own <= 10 && pts.every((other, j) => i === j || gap(other, s.box) > own + 2);
    assert.equal(s.far, !plain, s.text);
  });
});
