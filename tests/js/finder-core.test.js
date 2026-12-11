const test = require('node:test');
const assert = require('node:assert');
const FC = require('../../docs/finder-core.js');

const COLS = ['p', 'gc', 'date', 'ph', 'rd', 'team', 'opp', 'home', 'won', 'tp', 'op', 'st', 'sec',
  'pts', 'fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta', 'oreb', 'dreb', 'reb', 'ast', 'stl', 'tov',
  'blk', 'pf', 'pir', 'pm'];

function row(o) {
  return Object.assign({
    season: 2020, p: 'P1', gc: 1, date: '2020-01-01', ph: 'RS', rd: 1, team: 'AAA', opp: 'BBB',
    home: 1, won: 1, tp: 80, op: 70, st: 1, sec: 1200, pts: 0, fg2m: 0, fg2a: 0, fg3m: 0, fg3a: 0,
    ftm: 0, fta: 0, oreb: 0, dreb: 0, reb: 0, ast: 0, stl: 0, tov: 0, blk: 0, pf: 0, pir: 0, pm: 0,
  }, o);
}
function search(o) {
  return Object.assign({
    from: 2020, to: 2020, phases: [], team: '', opp: '', ha: '', res: '', role: '', dd: false,
    td: false, player: '', conds: [], view: 'games', sort: null,
  }, o);
}
function cond(stat, op, val) { return { stat, op, val }; }
function range(a, b) { const r = []; for (let i = a; i <= b; i++) r.push(i); return r; }
const SEASONS = range(2007, 2026);

test('decodeSeason maps column arrays to row objects with season', () => {
  const data = COLS.map(c => [c === 'p' ? 'A' : 0, c === 'p' ? 'B' : 0]);
  data[COLS.indexOf('pts')] = [12, 7];
  const rows = FC.decodeSeason({ season: 2015, cols: COLS, data });
  assert.strictEqual(rows.length, 2);
  assert.strictEqual(rows[0].p, 'A');
  assert.strictEqual(rows[1].p, 'B');
  assert.strictEqual(rows[0].pts, 12);
  assert.strictEqual(rows[1].pts, 7);
  assert.strictEqual(rows[0].season, 2015);
});

test('conditions ge and le', () => {
  const rows = [30, 31, 29].map(pts => row({ pts }));
  const ge = FC.filterRows(rows, search({ conds: [cond('pts', 'ge', 30)] }));
  assert.deepStrictEqual(ge.map(r => r.pts), [30, 31]);
  const rows2 = [5, 6].map(tov => row({ tov }));
  const le = FC.filterRows(rows2, search({ conds: [cond('tov', 'le', 5)] }));
  assert.deepStrictEqual(le.map(r => r.tov), [5]);
});

test('min condition compares in minutes', () => {
  const s = search({ conds: [cond('min', 'ge', 30)] });
  assert.strictEqual(FC.matchRow(row({ sec: 1800 }), s), true);
  assert.strictEqual(FC.matchRow(row({ sec: 1799 }), s), false);
});

test('pm condition allows negatives', () => {
  const s = search({ conds: [cond('pm', 'le', -10)] });
  assert.strictEqual(FC.matchRow(row({ pm: -12 }), s), true);
  assert.strictEqual(FC.matchRow(row({ pm: -9 }), s), false);
});

test('double and triple doubles', () => {
  const dd = search({ dd: true });
  const td = search({ td: true });
  const a = row({ pts: 10, reb: 10 });
  const b = row({ pts: 10, reb: 10, ast: 10 });
  const c = row({ pts: 10, stl: 10 });
  const d = row({ pts: 9, reb: 9, ast: 9, stl: 9, blk: 9 });
  assert.strictEqual(FC.tens(a), 2);
  assert.strictEqual(FC.tens(b), 3);
  assert.strictEqual(FC.matchRow(a, dd), true);
  assert.strictEqual(FC.matchRow(a, td), false);
  assert.strictEqual(FC.matchRow(b, td), true);
  assert.strictEqual(FC.matchRow(b, dd), true);
  assert.strictEqual(FC.matchRow(c, dd), true);
  assert.strictEqual(FC.matchRow(d, dd), false);
  assert.strictEqual(FC.tens(d), 0);
});

test('phase set', () => {
  const rows = ['RS', 'TS', 'PI', 'PO', 'FF'].map(ph => row({ ph }));
  const got = FC.filterRows(rows, search({ phases: ['PI', 'PO', 'FF'] })).map(r => r.ph);
  assert.deepStrictEqual(got, ['PI', 'PO', 'FF']);
  assert.strictEqual(FC.filterRows(rows, search({ phases: ['PO', 'FF'] })).length, 2);
  assert.strictEqual(FC.filterRows(rows, search({ phases: [] })).length, 5);
});

test('team, opp, home/away, result, role, player filters', () => {
  const rows = [
    row({ p: 'A', team: 'OLY', opp: 'PAN', home: 1, won: 1, st: 1 }),
    row({ p: 'B', team: 'BAR', opp: 'OLY', home: 0, won: 0, st: 0 }),
  ];
  const f = o => FC.filterRows(rows, search(o)).map(r => r.p);
  assert.deepStrictEqual(f({ team: 'OLY' }), ['A']);
  assert.deepStrictEqual(f({ opp: 'OLY' }), ['B']);
  assert.deepStrictEqual(f({ ha: 'away' }), ['B']);
  assert.deepStrictEqual(f({ ha: 'home' }), ['A']);
  assert.deepStrictEqual(f({ res: 'L' }), ['B']);
  assert.deepStrictEqual(f({ res: 'W' }), ['A']);
  assert.deepStrictEqual(f({ role: 'bench' }), ['B']);
  assert.deepStrictEqual(f({ role: 'starter' }), ['A']);
  assert.deepStrictEqual(f({ player: 'B' }), ['B']);
});

test('season range', () => {
  assert.deepStrictEqual(FC.seasonsInRange({ from: 2010, to: 2012 }, SEASONS), [2010, 2011, 2012]);
  const rows = [row({ season: 2009 }), row({ season: 2011 })];
  assert.strictEqual(FC.filterRows(rows, search({ from: 2010, to: 2012 })).length, 1);
});

test('empty result', () => {
  const rows = [row({ pts: 10 })];
  const s = search({ conds: [cond('pts', 'ge', 50)] });
  assert.deepStrictEqual(FC.filterRows(rows, s), []);
  assert.deepStrictEqual(FC.groupByPlayer([], s), []);
});

test('test_sort_ties_are_deterministic', () => {
  const rows = [
    row({ p: 'B', gc: 2, date: '2020-02-01', pts: 30 }),
    row({ p: 'A', gc: 2, date: '2020-02-01', pts: 30 }),
    row({ p: 'A', gc: 1, date: '2020-02-01', pts: 30 }),
    row({ p: 'A', gc: 9, date: '2020-03-01', pts: 30 }),
    row({ p: 'C', gc: 5, date: '2019-03-01', pts: 30 }),
  ];
  const key = r => r.p + r.gc;
  const base = FC.sortRows(rows, { key: 'pts', dir: 'desc' }).map(key);
  assert.deepStrictEqual(base, ['A9', 'A1', 'A2', 'B2', 'C5']);
  const shuf1 = [rows[3], rows[0], rows[4], rows[2], rows[1]];
  const shuf2 = rows.slice().reverse();
  assert.deepStrictEqual(FC.sortRows(shuf1, { key: 'pts', dir: 'desc' }).map(key), base);
  assert.deepStrictEqual(FC.sortRows(shuf2, { key: 'pts', dir: 'asc' }).map(key), base);
  assert.strictEqual(rows[0].p, 'B');
});

test('defaultSort', () => {
  assert.deepStrictEqual(FC.defaultSort(search({ conds: [cond('ast', 'ge', 10)] })), { key: 'ast', dir: 'desc' });
  assert.deepStrictEqual(FC.defaultSort(search({ conds: [cond('tov', 'le', 1)] })), { key: 'tov', dir: 'asc' });
  assert.deepStrictEqual(FC.defaultSort(search()), { key: 'date', dir: 'desc' });
});

test('groupByPlayer best is highest for ge and lowest for le', () => {
  const rows = [
    row({ p: 'A', date: '2020-01-05', pts: 30 }),
    row({ p: 'A', date: '2020-01-01', pts: 35 }),
    row({ p: 'A', date: '2020-01-09', pts: 31 }),
    row({ p: 'B', date: '2020-02-01', pts: 40 }),
  ];
  const ge = FC.groupByPlayer(rows, search({ conds: [cond('pts', 'ge', 30)] }));
  assert.deepStrictEqual(ge, [
    { p: 'A', games: 3, first: '2020-01-01', last: '2020-01-09', best: 35 },
    { p: 'B', games: 1, first: '2020-02-01', last: '2020-02-01', best: 40 },
  ]);
  const le = FC.groupByPlayer(rows, search({ conds: [cond('pts', 'le', 40)] }));
  assert.strictEqual(le[0].p, 'A');
  assert.strictEqual(le[0].best, 30);
  assert.strictEqual(le[1].best, 40);
  const none = FC.groupByPlayer(rows, search());
  assert.strictEqual(none[0].best, 35);
});

const FULL = {
  from: 2012, to: 2018, phases: ['PO', 'FF'], team: 'OLY', opp: 'PAN', ha: 'away', res: 'W',
  role: 'starter', dd: true, td: true, player: 'P123',
  conds: [cond('pts', 'ge', 30), cond('tov', 'le', 2), cond('pm', 'le', -10.5)],
  view: 'players', sort: { key: 'pts', dir: 'asc' },
};

test('URL round trip', () => {
  const q = FC.encodeSearch(FULL);
  assert.ok(!q.startsWith('?'));
  assert.deepStrictEqual(FC.decodeSearch(q, SEASONS, 2026), FULL);
});

test('encodeSearch omits defaults', () => {
  const q = FC.encodeSearch(search({ conds: [cond('pts', 'ge', 30)] }));
  assert.ok(q.includes('c=pts%3Age%3A30') || q.includes('c=pts:ge:30'));
  assert.ok(!/view=|dd=|td=|ha=|res=|role=|team=|opp=|ph=|sort=|(^|&)p=/.test(q));
});

test('decode ignores junk', () => {
  const s = FC.decodeSearch('c=xyz:ge:3&c=pts:gt:3&c=pts:ge:abc&ph=RS,ZZ&ha=sideways&view=nope&dd=2&sort=zzz:desc&bogus=1',
    SEASONS, 2026);
  assert.deepStrictEqual(s.conds, []);
  assert.deepStrictEqual(s.phases, ['RS']);
  assert.strictEqual(s.ha, '');
  assert.strictEqual(s.view, 'games');
  assert.strictEqual(s.dd, false);
  assert.strictEqual(s.sort, null);
  assert.strictEqual(s.from, 2007);
  assert.strictEqual(s.to, 2026);
});

test('decode keeps first 6 conditions', () => {
  const q = [1, 2, 3, 4, 5, 6, 7, 8].map(v => 'c=pts:ge:' + v).join('&');
  const s = FC.decodeSearch(q, SEASONS, 2026);
  assert.deepStrictEqual(s.conds.map(c => c.val), [1, 2, 3, 4, 5, 6]);
});

test('test_decode_clamps_and_swaps_range', () => {
  const a = FC.decodeSearch('from=1990&to=2099', SEASONS, 2026);
  assert.strictEqual(a.from, 2007);
  assert.strictEqual(a.to, 2026);
  const b = FC.decodeSearch('from=2020&to=2010', SEASONS, 2026);
  assert.strictEqual(b.from, 2010);
  assert.strictEqual(b.to, 2020);
});

test('defaultSearch', () => {
  const s = FC.defaultSearch(SEASONS, 2026);
  assert.strictEqual(s.from, 2026);
  assert.strictEqual(s.to, 2026);
  assert.deepStrictEqual(s.conds, [cond('pts', 'ge', 30)]);
  assert.strictEqual(s.view, 'games');
});

test('test_default_seasons_when_current_missing', () => {
  const seasons = range(2007, 2025);
  const s = FC.defaultSearch(seasons, 2026);
  assert.strictEqual(s.from, 2025);
  assert.strictEqual(s.to, 2025);
  const f = FC.fallbackSearch(s, seasons);
  assert.strictEqual(f.from, 2024);
  assert.strictEqual(f.to, 2024);
  assert.deepStrictEqual(f.conds, s.conds);
  assert.strictEqual(FC.fallbackSearch(search({ from: 2007, to: 2007 }), seasons), null);
});

test('hasSearchParams only counts recognized keys', () => {
  assert.strictEqual(FC.hasSearchParams(''), false);
  assert.strictEqual(FC.hasSearchParams('?'), false);
  assert.strictEqual(FC.hasSearchParams('fbclid=x&utm_source=y'), false);
  assert.strictEqual(FC.hasSearchParams('c=pts:ge:40'), true);
  assert.strictEqual(FC.hasSearchParams('fbclid=x&from=2010'), true);
});

test('decodeSeason rows carry every column plus season', () => {
  const data = COLS.map((c, j) => [j, j + 100]);
  const rows = FC.decodeSeason({ season: 2015, cols: COLS, data });
  rows.forEach((r, i) => {
    assert.deepStrictEqual(Object.keys(r).sort(), COLS.concat('season').sort());
    COLS.forEach((c, j) => assert.strictEqual(r[c], j + 100 * i));
    assert.strictEqual(r.season, 2015);
  });
});

test('decodeSeason leaves a column the file lacks undefined', () => {
  const cols = COLS.filter(c => c !== 'pm');
  const rows = FC.decodeSeason({ season: 2015, cols, data: cols.map(() => [1]) });
  assert.strictEqual(rows.length, 1);
  assert.ok('pm' in rows[0]);
  assert.strictEqual(rows[0].pm, undefined);
});

test('formatDate matches the career game log style', () => {
  assert.strictEqual(FC.formatDate('2026-11-17'), '17 Nov 2026');
  assert.strictEqual(FC.formatDate('2020-01-05'), '5 Jan 2020');
  assert.strictEqual(FC.formatDate('2020-12-31T10:00:00'), '31 Dec 2020');
  assert.strictEqual(FC.formatDate('garbage'), 'garbage');
  assert.strictEqual(FC.formatDate(null), '');
});

test('hasSearchParams ignores recognized keys with invalid values', () => {
  assert.strictEqual(FC.hasSearchParams('view=nope'), false);
  assert.strictEqual(FC.hasSearchParams('view=players'), true);
  assert.strictEqual(FC.hasSearchParams('from=abc'), false);
  assert.strictEqual(FC.hasSearchParams('c=bogus:ge:3'), false);
  assert.strictEqual(FC.hasSearchParams('ha=sideways&res=X'), false);
  assert.strictEqual(FC.hasSearchParams('ph=ZZ'), false);
  assert.strictEqual(FC.hasSearchParams('sort=pts:up'), false);
  assert.strictEqual(FC.hasSearchParams('view=nope&c=pts:ge:40'), true);
  assert.strictEqual(FC.hasSearchParams('ha=home'), true);
  assert.strictEqual(FC.hasSearchParams('ph=FF'), true);
});

test('summarizeSearch lists conditions, filters and seasons', () => {
  const names = { season: y => y + '-' + String(y + 1).slice(2), team: c => 'T:' + c, player: c => 'P:' + c };
  const s = search({ from: 2015, to: 2020, conds: [{ stat: 'pts', op: 'ge', val: 30 }, { stat: 'reb', op: 'le', val: 5 }],
    td: true, opp: 'MAD', role: 'bench', phases: ['PO', 'FF'], player: 'X1' });
  assert.strictEqual(FC.summarizeSearch(s, names),
    'P:X1 \u00B7 PTS \u2265 30 \u00B7 REB \u2264 5 \u00B7 Triple-double \u00B7 vs T:MAD \u00B7 Bench \u00B7 Playoffs, Final Four \u00B7 2015-16 to 2020-21');
});

test('summarizeSearch with only a single season', () => {
  assert.strictEqual(FC.summarizeSearch(search({ from: 2020, to: 2020 })), '2020');
});
