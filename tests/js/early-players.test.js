/* The seasons without play-by-play on Careers, Compare, Records and the Game Finder: no replay, no plus-minus, unknown starters. */
const test = require('node:test');
const assert = require('node:assert/strict');
const FC = require('../../docs/finder-core.js');
const FT = require('../../docs/finder-tables.js');
const PN = require('../../docs/names.js');
const CareerGames = require('../../docs/career-games.js');
const { open } = require('./page-harness.js');

const row = o => Object.assign({
  season: 2004, p: 'P1', gc: 1, date: '2004-11-04', ph: 'RS', rd: 1, team: 'FOR', opp: 'TEL', home: 1, won: 1, tp: 80, op: 70,
  st: null, sec: 1200, pts: 12, reb: 3, ast: 2, stl: 0, blk: 0, tov: 1, fg3m: 1, pir: 9, pm: null,
}, o);
const search = o => Object.assign(FC.decodeSearch('', [2000, 2004, 2007, 2020], 2020), { from: 2000, to: 2020 }, o);
const cond = (stat, op, val) => ({ stat, op, val });
const constants = require('node:fs').readFileSync(require('node:path').join(__dirname, '../../docs/constants.js'), 'utf8');
const UNKNOWN_STARTER = require('node:vm').runInNewContext(constants.match(/^const UNKNOWN_STARTER = (.*);/m)[1]);
const h = {
  unknownStarter: UNKNOWN_STARTER,
  esc: PN.escape, playerLink: c => c, playerName: c => c, playerText: c => c, teamLogo: () => '', teamText: c => c,
  teamLink: (c, s, html) => html, seasonLabel: y => y + '-' + String(y + 1).slice(-2),
  hasReplay: s => s >= 2007, firstPbp: 2007,
};

test('a condition on a missing value never matches', () => {
  for (const c of [cond('pm', 'ge', -100), cond('pm', 'le', 5), cond('pm', 'le', -5), cond('pm', 'ge', 0)]) {
    assert.equal(FC.matchRow(row(), search({ conds: [c] })), false, c.op + c.val);
  }
  assert.equal(FC.matchRow(row({ sec: null }), search({ conds: [cond('min', 'le', 10)] })), false);
  assert.equal(FC.matchRow(row({ pm: -7 }), search({ conds: [cond('pm', 'le', -5)] })), true);
});

test('an unknown starter is neither a starter nor off the bench', () => {
  for (const role of ['starter', 'bench']) assert.equal(FC.matchRow(row(), search({ role })), false, role);
  assert.equal(FC.matchRow(row({ st: 0 }), search({ role: 'bench' })), true);
  assert.equal(FC.matchRow(row({ st: 1 }), search({ role: 'starter' })), true);
});

test('rows without a value sort last in both directions', () => {
  const rows = [row({ gc: 1, pm: null }), row({ gc: 2, pm: -3 }), row({ gc: 3, pm: 8 }), row({ gc: 4, pm: null })];
  const order = dir => FC.sortRows(rows, { key: 'pm', dir }).map(r => r.pm);
  assert.deepEqual(order('asc'), [-3, 8, null, null]);
  assert.deepEqual(order('desc'), [8, -3, null, null]);
});

test('the best of a group ignores missing values', () => {
  for (const op of ['ge', 'le']) {
    const groups = FC.groupBySubject([row({ pm: null }), row({ pm: -4 }), row({ pm: null })], search({ conds: [cond('pm', op, 0)] }));
    assert.equal(groups[0].best, -4, op);
    assert.equal(groups[0].games, 3);
  }
  assert.equal(FC.groupBySubject([row()], search({ conds: [cond('pm', 'ge', 0)] }))[0].best, null);
  const minutes = FT.groupsTable(FC.groupBySubject([row({ sec: null })], search({ conds: [cond('min', 'ge', 1)] })), search({ conds: [cond('min', 'ge', 1)] }), 10, h);
  assert.ok(minutes.includes('\u2014') && !minutes.includes('0:00'));
});

test('a date links to Replay from 2007-08 only', () => {
  const table = rows => FT.gamesTable(rows, search(), { key: 'date', dir: 'desc' }, 10, h);
  assert.ok(table([row({ season: 2007 })]).includes('href="replay.html?season=2007&game=1"'));
  const old = table([row({ season: 2006 })]);
  assert.ok(!old.includes('replay.html') && old.includes('4 Nov 2004'));
});

test('an unknown starter shows a dash with a title', () => {
  const table = st => FT.gamesTable([row({ st })], search(), { key: 'date', dir: 'desc' }, 10, h);
  assert.ok(table(null).includes('<span title="Starters unknown">\u2013</span>'));
  assert.ok(!table(0).includes('Starters unknown'));
  const page = require('node:fs').readFileSync(require('node:path').join(__dirname, '../../docs/finder.js'), 'utf8');
  assert.match(page, /unknownStarter: UNKNOWN_STARTER,/);
});

test('a plus-minus search that starts earlier says what it covers', () => {
  const note = o => FT.pmNote(search(o), h);
  const text = 'Plus-minus covers games since 2007-08.';
  assert.ok(note({ conds: [cond('pm', 'ge', 10)] }).includes(text));
  assert.ok(note({ sort: { key: 'pm', dir: 'desc' } }).includes(text));
  assert.equal(note({ conds: [cond('pm', 'ge', 10)], from: 2007 }), '');
  assert.equal(note({ conds: [cond('pts', 'ge', 10)] }), '');
});

test('splits count an unknown starter neither as starter nor as bench', () => {
  const games = [1, 0, null, null].map(st => ({ st, home: 1, won: 1, ph: 'RS', date: '2004-11-04', opp: 'TEL', pts: 1 }));
  const role = CareerGames.splits(games).find(g => g.group === 'Role').rows;
  assert.deepEqual(role.map(r => r.gp), [1, 1]);
});

test('a club without a logo shows its code and asks for no image', () => {
  const { createTeamLogos } = require('../../docs/team-logos.js');
  const logos = createTeamLogos({ names: { UKS: 'Ulker' }, colorOf: () => '#000000', onColorOf: () => '#ffffff' });
  const html = logos.html('UKS', { size: 18 });
  assert.match(html, /class="team-logo-wrap no-logo" title="Ulker"/);
  assert.doesNotMatch(html, /<img/);
  assert.match(logos.html('FOR'), /<img[^>]+logos\/64\/FOR\.png/);
});

/* ---------- Careers ---------- */

const COLS = ['gc', 'date', 'ph', 'rd', 'team', 'opp', 'home', 'won', 'tp', 'op', 'st', 'min', 'pts', 'fg2m', 'fg2a', 'fg3m', 'fg3a',
  'ftm', 'fta', 'oreb', 'dreb', 'reb', 'ast', 'stl', 'tov', 'blk', 'pf', 'pir', 'pm'];
const game = o => COLS.map(c => Object.assign({
  gc: 5, date: '2004-11-04', ph: 'RS', rd: 1, team: 'FOR', opp: 'TEL', home: 1, won: 1, tp: 80, op: 70, st: null, min: 20, pts: 12,
  fg2m: 3, fg2a: 4, fg3m: 1, fg3a: 2, ftm: 3, fta: 4, oreb: 1, dreb: 2, reb: 3, ast: 2, stl: 1, tov: 1, blk: 1, pf: 1, pir: 9, pm: null,
}, o)[c]);
const season = (y, o) => Object.assign({
  season: y + '-' + String(y + 1).slice(-2), season_code: 'E' + y, team_code: 'FOR', team_name: 'Fortitudo Bologna', gp: 1,
  ppg: 12, rpg: 3, oreb: 1, dreb: 2, apg: 2, spg: 1, bpg: 1, tpg: 1, fg2_pct: 75, fg3_pct: 50, ft_pct: 75, pir: 9,
}, o);
const career = seasons => ({ name: 'DOE, JOHN', image: null, position: '', nationality: '', seasons, career: Object.assign({}, seasons[0]) });
const PLAYER = { page: 'player.html', body: 'player-content', busy: false };
const careers = (seasons, games, extra) => open(PLAYER, '?code=ZZZ', Object.assign({
  'careers/ZZZ.json': career(seasons),
  'players/ZZZ.json': { code: 'ZZZ', cols: COLS, seasons: games },
}, extra));
const inner = (p, id) => (p.el(id) ? p.el(id).innerHTML : '');

test('Careers: an old game has its date as text in the log and in the highs', async () => {
  const p = await careers([season(2004, { source: 'box' })], { 2004: [game()] });
  const log = inner(p, 'gc-log-card'), stack = p.el('player-content').appended.map(e => e.innerHTML).join('');
  assert.match(log, /<td>4 Nov 2004<\/td>/);
  assert.match(log, /<span title="Starters unknown">\u2013<\/span>/);
  assert.match(stack, /<div class="gc-high">\s*<div class="lbl">PTS<\/div>/);
  assert.doesNotMatch(log + stack, /replay/);
  assert.deepEqual(p.errors, []);
});

test('Careers: a game from 2007-08 still opens in Replay', async () => {
  const p = await careers([season(2007)], { 2007: [game({ date: '2007-11-04', st: 1 })] });
  const stack = p.el('player-content').appended.map(e => e.innerHTML).join('');
  assert.match(inner(p, 'gc-log-card'), /<a href="replay\.html\?season=2007&game=5">4 Nov 2007<\/a>/);
  assert.match(stack, /<a class="gc-high" href="replay\.html\?season=2007&game=5">/);
});

test('Careers: the dagger and its note only mark box rows from 2007-08 on', async () => {
  const old = await careers([season(2004, { source: 'box' })], {});
  assert.doesNotMatch(old.body, /\u2020/);
  const later = await careers([season(2008, { source: 'box' }), season(2004, { source: 'box' })], {});
  assert.match(later.body, />2008-09\u2020</);
  assert.match(later.body, />2004-05</);
  assert.match(later.body, /class="dagger-note"/);
});

test('Careers: percentiles list the seasons from 2007-08', async () => {
  const p = await careers([season(2008), season(2004)], {});
  assert.deepEqual(p.asked.filter(f => f.startsWith('percentiles/')), ['percentiles/2008.json']);
  assert.doesNotMatch(inner(p, 'pct-card'), /E2004/);
  const old = await careers([season(2004)], {});
  assert.deepEqual(old.asked.filter(f => f.startsWith('percentiles/')), []);
  assert.deepEqual(old.asked.filter(f => f.startsWith('twins/')), []);      // no file for such a player: a 404
  assert.equal(p.asked.filter(f => f.startsWith('twins/')).length, 1);
});

test('Careers: the player count line takes its seasons from the index', async () => {
  const index = { season: 2026, players: [{ c: 'A', n: 'A, B', t: 'FOR', f: 2000, l: 2001, s: 2 }, { c: 'C', n: 'C, D', t: 'TEL', f: 2002, l: 2002, s: 1 }] };
  const p = await open(PLAYER, '', { 'current/search_index.json': index });
  assert.equal(p.el('player-count').textContent, '2 players \u00b7 3 seasons \u00b7 2000\u20132002');
});

test('Compare: percentiles offer the seasons from 2007-08', async () => {
  const p = await open({ page: 'compare.html', body: 'compare-heroes', busy: false }, '?a=ZZZ');
  assert.deepEqual(p.global.pctSeasons(career([season(2008), season(2004)])).map(s => s.season_code), ['E2008']);
});

// Navarro played on both sides of 2007-08, Bodiroga only before it.
const compare = q => open({ page: 'compare.html', body: 'compare-heroes', busy: false }, q);
const NONE = /Percentiles start in 2007-08, so there are none for ([^<]*)\./;

test('Compare: a player from before 2007-08 does not take the other\u2019s percentiles away', async () => {
  for (const q of ['?a=ADI&b=APN', '?a=APN&b=ADI']) {
    const html = (await compare(q)).el('compare-pct').innerHTML;
    assert.equal(html.match(NONE)[1], 'Dejan Bodiroga', q);
    assert.match(html, /class="pct-card"><div class="pct-head">/, q);
    assert.match(html, />Juan Carlos Navarro<\/div>/, q);
    assert.equal(html.match(/data-pct-slot=/g).length, 1, q);
  }
});

test('Compare: two players from before 2007-08 get the sentence and no card', async () => {
  const html = (await compare('?a=APN&b=APN')).el('compare-pct').innerHTML;
  assert.equal(html.match(NONE)[1], 'Dejan Bodiroga');
  assert.doesNotMatch(html, /pct-rows|data-pct-slot|data-pct-mode/);
});

test('Compare: beside a player without percentile seasons, the card speaks of one player', async () => {
  const none = { players: {}, groups: {} };
  const seasons = Array.from({ length: 27 }, (_, i) => ['percentiles/' + (2000 + i) + '.json', none]);
  const html = (await open({ page: 'compare.html', body: 'compare-heroes', busy: false }, '?a=ADI&b=APN', Object.fromEntries(seasons))).el('compare-pct').innerHTML;
  assert.match(html, NONE);
  assert.match(html, /not available for this player in the selected season/);
  assert.doesNotMatch(html, /these players/);
});

/* ---------- Records ---------- */

test('Records: a subtitle true of both competitions, and the career tabs name their first season', async () => {
  const p = await open({ page: 'records.html', body: 'records-content', busy: false }, '');
  const html = require('node:fs').readFileSync(require('node:path').join(__dirname, '../../docs/records.html'), 'utf8');
  assert.match(html, /<p class="subtitle">Career, season and single-game records<\/p>/);
  assert.match(p.body, /Seasons since 2000-01/);
});
