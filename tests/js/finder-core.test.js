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
    from: 2020, to: 2020, comp: '', phases: [], team: '', opp: '', ha: '', res: '', role: '', dd: false,
    td: false, player: '', conds: [], view: 'games', sort: null, who: 'player', mode: 'games', one: false,
    active: false,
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
  view: 'players', sort: { key: 'pts', dir: 'asc' }, who: 'player', mode: 'games', one: false, active: false, comp: '',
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

/* ---------- teams and streaks ---------- */

const decode = q => FC.decodeSearch(q, SEASONS, 2026);

test('links shared before teams and streaks round-trip unchanged', () => {
  const old = [
    'from=2026&to=2026&c=pts%3Age%3A30',
    'from=2007&to=2026&ph=PI%2CPO%2CFF&c=pts%3Age%3A25&view=players',
    'from=2015&to=2026&opp=MAD&c=pts%3Age%3A20&c=reb%3Age%3A10&sort=reb%3Adesc',
    'from=2007&to=2026&ha=away&res=W&role=bench&c=ast%3Age%3A10',
    'from=2010&to=2012&team=OLY&dd=1&p=P123&c=min%3Ale%3A20&c=pm%3Age%3A-5&sort=date%3Aasc',
  ];
  old.forEach(q => assert.strictEqual(FC.encodeSearch(decode(q)), q));
});

test('team streak links round-trip', () => {
  const q = 'who=team&mode=streaks&from=2010&to=2020&res=W&c=mar%3Age%3A10&one=1&active=1';
  const s = decode(q);
  assert.deepStrictEqual([s.who, s.mode, s.one, s.active], ['team', 'streaks', true, true]);
  assert.strictEqual(FC.encodeSearch(s), q);
});

test('unknown who, mode, one and active fall back', () => {
  const s = decode('who=x&mode=y&one=2&active=yes');
  assert.deepStrictEqual([s.who, s.mode, s.one, s.active], ['player', 'games', false, false]);
  const streak = decode('mode=streaks&one=2&active=1');
  assert.deepStrictEqual([streak.one, streak.active], [false, true]);
});

test('one and active are dropped without mode=streaks', () => {
  const s = decode('one=1&active=1&c=pts:ge:10');
  assert.deepStrictEqual([s.one, s.active], [false, false]);
});

test('teams drop what only players have', () => {
  const s = decode('who=team&role=bench&dd=1&td=1&p=P1&c=min:ge:30&c=pm:ge:5&c=op:le:60&c=mar:ge:10');
  assert.deepStrictEqual([s.role, s.dd, s.td, s.player], ['', false, false, '']);
  assert.deepStrictEqual(s.conds, [cond('op', 'le', 60), cond('mar', 'ge', 10)]);
});

test('players drop the team-only stats', () => {
  assert.deepStrictEqual(decode('c=op:le:60&c=mar:ge:10&c=pts:ge:5').conds, [cond('pts', 'ge', 5)]);
});

test('sort keys and views are checked against the subject', () => {
  assert.deepStrictEqual(decode('who=team&sort=mar:desc').sort, { key: 'mar', dir: 'desc' });
  assert.deepStrictEqual(decode('who=team&sort=ot:desc').sort, { key: 'ot', dir: 'desc' });
  assert.strictEqual(decode('who=team&sort=min:desc').sort, null);
  assert.strictEqual(decode('who=team&sort=st:desc').sort, null);
  assert.strictEqual(decode('sort=mar:desc').sort, null);
  assert.strictEqual(decode('sort=ot:desc').sort, null);
  assert.strictEqual(decode('who=team&view=teams').view, 'teams');
  assert.strictEqual(decode('who=team&view=players').view, 'games');
  assert.strictEqual(decode('view=teams').view, 'games');
  assert.strictEqual(FC.encodeSearch(search({ who: 'team', view: 'teams' })), 'who=team&from=2020&to=2020&view=teams');
});

test('hasSearchParams knows the new keys', () => {
  assert.strictEqual(FC.hasSearchParams('who=team'), true);
  assert.strictEqual(FC.hasSearchParams('mode=streaks'), true);
  assert.strictEqual(FC.hasSearchParams('who=team&c=op:le:60'), true);
  ['who=player', 'who=x', 'mode=games', 'one=1', 'active=1', 'view=teams', 'c=op:le:60', 'sort=mar:desc']
    .forEach(q => assert.strictEqual(FC.hasSearchParams(q), false, q));
});

test('a Final Four game is neither home nor away', () => {
  [1, 0].forEach(home => {
    const ff = row({ ph: 'FF', home });
    assert.strictEqual(FC.isNeutral(ff), true);
    assert.strictEqual(FC.matchRow(ff, search({ ha: 'home' })), false);
    assert.strictEqual(FC.matchRow(ff, search({ ha: 'away' })), false);
    assert.strictEqual(FC.matchRow(ff, search()), true);
  });
  assert.strictEqual(FC.isNeutral(row({ ph: 'PO' })), false);
  assert.strictEqual(FC.matchRow(row({ home: 1 }), search({ ha: 'home' })), true);
  assert.strictEqual(FC.matchRow(row({ home: 0 }), search({ ha: 'away' })), true);
});

const TEAM_COLS = ['gc', 'date', 'ph', 'rd', 'team', 'opp', 'home', 'won', 'tp', 'op', 'ot', 'fg2m', 'fg2a',
  'fg3m', 'fg3a', 'ftm', 'fta', 'oreb', 'dreb', 'reb', 'ast', 'stl', 'tov', 'blk', 'pf', 'pir'];

test('decodeTeamSeason maps columns and adds subject, points and margin', () => {
  const values = { gc: 7, date: '2015-01-02', ph: 'RS', rd: 3, team: 'OLY', opp: 'PAN', home: 1, won: 0, tp: 70, op: 81, ot: 2 };
  const data = TEAM_COLS.map((c, j) => [c in values ? values[c] : j]);
  const [r] = FC.decodeTeamSeason({ season: 2015, cols: TEAM_COLS, data });
  assert.deepStrictEqual(Object.keys(r).sort(), TEAM_COLS.concat('season', 'p', 'pts', 'mar').sort());
  TEAM_COLS.forEach((c, j) => assert.strictEqual(r[c], data[j][0], c));
  assert.deepStrictEqual([r.season, r.p, r.pts, r.mar, r.ot], [2015, 'OLY', 70, -11, 2]);
});

test('team stats in order, readable from a team row', () => {
  assert.deepStrictEqual(Object.keys(FC.TEAM_STATS), ['pts', 'op', 'mar', 'reb', 'oreb', 'dreb', 'ast', 'stl',
    'blk', 'tov', 'pf', 'pir', 'fg3m', 'fg3a', 'fg2m', 'fg2a', 'ftm', 'fta']);
  assert.strictEqual(FC.TEAM_STATS.op.label, 'Opp PTS');
  assert.strictEqual(FC.TEAM_STATS.mar.label, 'Margin');
  assert.strictEqual(FC.statsFor('team'), FC.TEAM_STATS);
  assert.strictEqual(FC.statsFor('player'), FC.STATS);
  const r = row({ team: 'OLY', tp: 90, op: 60, pts: 90, mar: 30 });
  assert.strictEqual(FC.matchRow(r, search({ who: 'team', conds: [cond('op', 'le', 60), cond('mar', 'ge', 30)] })), true);
  assert.strictEqual(FC.matchRow(r, search({ who: 'team', conds: [cond('mar', 'ge', 31)] })), false);
});

test('groupBySubject groups team rows, and keeps its old name', () => {
  const rows = [row({ p: 'OLY', mar: 5 }), row({ p: 'OLY', mar: 20 }), row({ p: 'PAN', mar: 9 })];
  const got = FC.groupBySubject(rows, search({ who: 'team', conds: [cond('mar', 'ge', 1)] }));
  assert.deepStrictEqual(got.map(g => [g.p, g.games, g.best]), [['OLY', 2, 20], ['PAN', 1, 9]]);
  assert.strictEqual(FC.groupByPlayer, FC.groupBySubject);
});

test('defaults of the four combinations', () => {
  const d = (who, mode) => FC.defaultSearch(SEASONS, 2026, who, mode);
  assert.deepStrictEqual(d('player', 'games'), FC.defaultSearch(SEASONS, 2026));
  assert.deepStrictEqual(d('team', 'games'),
    search({ who: 'team', from: 2026, to: 2026, conds: [cond('pts', 'ge', 110)] }));
  assert.deepStrictEqual(d('team', 'streaks'),
    search({ who: 'team', mode: 'streaks', from: 2007, to: 2026, res: 'W' }));
  assert.deepStrictEqual(d('player', 'streaks'),
    search({ mode: 'streaks', from: 2007, to: 2026, conds: [cond('pts', 'ge', 20)] }));
});

test('isDefault knows the default and its fallback, whatever the view and sort', () => {
  const is = s => FC.isDefault(s, SEASONS, 2026);
  ['player', 'team'].forEach(who => ['games', 'streaks'].forEach(mode => {
    assert.strictEqual(is(FC.defaultSearch(SEASONS, 2026, who, mode)), true, who + ' ' + mode);
  }));
  const d = FC.defaultSearch(SEASONS, 2026);
  assert.strictEqual(is(FC.fallbackSearch(d, SEASONS)), true);
  assert.strictEqual(is(Object.assign({}, d, { view: 'players', sort: { key: 'pts', dir: 'asc' } })), true);
  assert.strictEqual(is(Object.assign({}, d, { team: 'OLY' })), false);
  assert.strictEqual(is(Object.assign({}, d, { from: 2024, to: 2024 })), false);
  assert.strictEqual(is(search({ from: 2026, to: 2026, conds: [cond('pts', 'ge', 31)] })), false);
});

test('a switch on an untouched default opens the other default', () => {
  const d = FC.defaultSearch(SEASONS, 2026);
  const teams = FC.defaultSearch(SEASONS, 2026, 'team', 'games');
  assert.deepStrictEqual(FC.switchSearch(d, 'team', 'games', SEASONS, 2026), teams);
  assert.deepStrictEqual(FC.switchSearch(FC.fallbackSearch(d, SEASONS), 'team', 'games', SEASONS, 2026), teams);
});

test('a switch on a changed search keeps what still applies', () => {
  const s = search({
    from: 2012, to: 2018, phases: ['PO'], team: 'OLY', opp: 'PAN', ha: 'away', res: 'L', role: 'bench', dd: true,
    td: true, player: 'P1', conds: [cond('pts', 'ge', 10), cond('min', 'ge', 20), cond('reb', 'le', 4)],
    view: 'players', sort: { key: 'pts', dir: 'asc' },
  });
  assert.deepStrictEqual(FC.switchSearch(s, 'team', 'games', SEASONS, 2026), search({
    who: 'team', from: 2012, to: 2018, phases: ['PO'], team: 'OLY', opp: 'PAN', ha: 'away', res: 'L',
    conds: [cond('pts', 'ge', 10), cond('reb', 'le', 4)],
  }));
  const streaks = FC.switchSearch(s, 'player', 'streaks', SEASONS, 2026);
  assert.deepStrictEqual(streaks, Object.assign({}, s, { mode: 'streaks', view: 'games', sort: null }));
});

test('leaving teams drops margin, leaving streaks drops one and active', () => {
  const s = search({ who: 'team', mode: 'streaks', one: true, active: true, team: 'OLY',
    conds: [cond('mar', 'ge', 10), cond('op', 'le', 70)] });
  const players = FC.switchSearch(s, 'player', 'streaks', SEASONS, 2026);
  assert.deepStrictEqual([players.conds, players.one, players.active], [[], true, true]);
  const games = FC.switchSearch(s, 'team', 'games', SEASONS, 2026);
  assert.deepStrictEqual([games.mode, games.one, games.active, games.conds.length], ['games', false, false, 2]);
});

test('summarizeSearch names the combination and the streak switches', () => {
  const sum = o => FC.summarizeSearch(search(o));
  assert.strictEqual(sum({ who: 'team', conds: [cond('mar', 'ge', 30)] }), 'Team games \u00B7 Margin \u2265 30 \u00B7 2020');
  assert.strictEqual(sum({ who: 'team', mode: 'streaks', res: 'W', one: true, active: true }),
    'Team streaks \u00B7 Wins \u00B7 2020 \u00B7 Within one season \u00B7 Active only');
  assert.strictEqual(sum({ mode: 'streaks', conds: [cond('pts', 'ge', 20)] }), 'Player streaks \u00B7 PTS \u2265 20 \u00B7 2020');
});

test('an active search leaves out the latest season as its end, so the link does not expire', () => {
  const s = search({ who: 'team', mode: 'streaks', from: 2007, to: 2026, res: 'W', active: true });
  const q = FC.encodeSearch(s, 2026);
  assert.strictEqual(q, 'who=team&mode=streaks&from=2007&res=W&active=1');
  assert.deepStrictEqual(FC.decodeSearch(q, SEASONS, 2026), s);
  // a season later the same link reaches the new latest season
  assert.strictEqual(FC.decodeSearch(q, range(2007, 2027), 2027).to, 2027);
});

test('the end season stays in the link otherwise', () => {
  const s = search({ mode: 'streaks', from: 2007, to: 2026, res: 'W' });
  assert.match(FC.encodeSearch(s, 2026), /&to=2026&/);
  assert.match(FC.encodeSearch(Object.assign({}, s, { active: true, to: 2025 }), 2026), /&to=2025&/);
  // callers that pass no latest season get what they always got
  assert.match(FC.encodeSearch(Object.assign({}, s, { active: true })), /&to=2026&/);
});
