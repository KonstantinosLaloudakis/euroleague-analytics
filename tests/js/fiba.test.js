/* FIBA's seasons (before 2000-01) in careers, records, Game Highs, Compare and the Game Finder. */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const K = require('../../docs/constants.js');
const FC = require('../../docs/finder-core.js');
const FS = require('../../docs/finder-streaks.js');
const FT = require('../../docs/finder-tables.js');
const { DOCS, json, open } = require('./page-harness.js');

const BOTH = 'Includes FIBA’s seasons, 1991-92 to 1999-2000. Includes the SuproLeague, 2000-01.';
const ONE = 'Includes FIBA’s seasons, 1991-92 to 1999-2000.';
const MARK = '<abbr class="supro-mark" title="Statistics by FIBA">FIBA</abbr>';
const text = html => html.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ');
const BROKEN = /NaN|>null<|null-null|\bnull\b|undefined/;

test('isFiba, lacksPir, totalsNote for none, one and both', () => {
  assert.equal(K.isFiba(1999), true);
  assert.equal(K.isFiba('1991'), true);
  assert.equal(K.isFiba(2000), false);
  assert.equal(K.isFiba(undefined), false);
  assert.equal(K.isFiba(null), false);
  assert.equal(K.lacksPir(1999, 5), true);
  assert.equal(K.lacksPir(2000, 1001), true);
  assert.equal(K.lacksPir(2000, 5), false);
  const fiba = { season_code: 'E1995' }, supro = { season_code: 'E2000', comp: 'S' }, league = { season: '2001-02' };
  assert.equal(K.hasFibaSeason([{ season: '1999-00' }]), true);
  assert.equal(K.hasFibaSeason([{ season: 1999 }]), true);
  assert.equal(K.hasFibaSeason([league, supro]), false);
  assert.equal(K.hasFibaSeason(undefined), false);
  assert.equal(K.totalsNote([league]), '');
  assert.equal(K.totalsNote([league, fiba]), ONE);
  assert.equal(K.totalsNote([supro]), 'Includes the SuproLeague, 2000-01.');
  assert.equal(K.totalsNote([supro, fiba]), BOTH);
  assert.equal(K.gameTotalsNote([{ season: 2000, gc: 1001 }, { season: 1995, gc: 3 }]), BOTH);
  assert.equal(K.gameTotalsNote([{ season: 2000, gc: 5 }]), '');
  assert.equal(K.FIBA_MARK, MARK);
});

test('FIRST_FIBA_SEASON, the label 1999-00 and the credit', () => {
  const py = fs.readFileSync(path.join(DOCS, '../season_config.py'), 'utf8');
  assert.equal(K.FIRST_FIBA_SEASON, Number(/^FIRST_FIBA_SEASON = (\d+)/m.exec(py)[1]));
  const edition = Number(/^FIRST_EDITION = (\d+)/m.exec(fs.readFileSync(path.join(DOCS, '../fiba_seasons.py'), 'utf8'))[1]);
  assert.equal(K.seasonLabel(1999), '1999-00');
  assert.equal(K.fibaCredit(1995), '<p class="supro-note">1991-92 to 1999-2000: statistics by '
    + `<a href="https://www.fiba.basketball/en/history/112-fiba-mens-european-club-competitions-tier-1/${edition + 4}"`
    + ' target="_blank" rel="noopener">FIBA</a></p>');
});

// Bodiroga (both), Arlauckas and Galis (FIBA alone)
const ARLAUCKAS = 'F105071', GALIS = 'F107845';
const playerPage = code => open({ page: 'player.html', body: 'player-content', busy: false }, '?code=' + code);
const stackOf = p => p.el('player-content').appended.find(e => e.className === 'gc-stack').innerHTML;

test('a career row has the FIBA mark, its total the note, and a missing figure is a dash', async () => {
  const p = await playerPage('APN');
  assert.deepEqual(p.errors, []);
  const rows = /<table class="stat-table">.*?<\/table>/s.exec(p.body)[0].split('<tr');
  const old = rows.find(r => r.includes('>1997-98 ' + MARK));
  assert.ok(old);
  assert.match(old, /<td class="val-green"><span[^>]*>—<\/span><\/td>/);
  assert.ok(!rows.find(r => r.includes('2001-02')).includes('FIBA'));
  assert.ok(p.body.includes(BOTH));
  assert.ok(!BROKEN.test(p.body));
});

test('a player of the 1990s alone: PIR tile with a dash, no PIR chart, no Replay link', async () => {
  for (const code of [ARLAUCKAS, GALIS]) {
    const p = await playerPage(code);
    assert.deepEqual(p.errors, [], code);
    assert.ok(!p.body.includes('id="trend-card"'), code);
    const stack = stackOf(p), log = p.el('gc-log-card').innerHTML, splits = p.el('gc-splits-card').innerHTML;
    for (const label of ['PIR', 'BLK']) {
      assert.match(stack, new RegExp(`<div class="lbl">${label}</div><div class="val">—</div>`), code);
    }
    assert.ok(stack.includes(ONE) && splits.includes(ONE), code);
    assert.ok(log.includes(MARK), code);
    assert.ok(!(p.body + stack + log + splits).includes('replay.html'), code);
    assert.ok(!BROKEN.test(p.body + stack + log + splits), code);
  }
});

test('the PIR chart of a player of the 1990s, the SuproLeague and later says one thing about 2000-01', async () => {
  const sub = async code => /<div class="card-sub">(Performance Index Rating per game[^<]*)</.exec((await playerPage(code)).body)[1];
  assert.equal(await sub('APN'), 'Performance Index Rating per game · PIR since the 2000-01 EuroLeague');
});

test('a game without its shots prints a dash, not null-null', async () => {
  const file = json(`players/${ARLAUCKAS}.json`);
  const at = c => file.cols.indexOf(c);
  const rows = file.seasons['1997'];
  rows.forEach(r => ['fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta', 'reb'].forEach(c => { r[at(c)] = null; }));
  const p = await open({ page: 'player.html', body: 'player-content', busy: false }, '?code=' + ARLAUCKAS,
    { [`players/${ARLAUCKAS}.json`]: file });
  assert.ok(!BROKEN.test(p.el('gc-log-card').innerHTML + p.el('gc-splits-card').innerHTML));
});

test('the message for an unknown player names the first season', async () => {
  const p = await playerPage('NOBODY');
  assert.ok(p.body.includes('since 1991-92'));
});

test('compare marks the seasons, notes the totals and keeps a row without a value as dashes', async () => {
  const p = await open({ page: 'compare.html', body: 'compare-tot', busy: false }, `?a=${ARLAUCKAS}&b=${GALIS}`);
  const tables = p.el('compare-tables').innerHTML;
  assert.ok(tables.includes('1993-94 ' + MARK));
  assert.ok(tables.includes(ONE) && p.body.includes(ONE));
  for (const label of ['PIR', 'BPG']) {
    const row = p.body.split('tot-row-block').find(b => b.includes(`>${label}<`));
    assert.equal(text(row).split('—').length - 1, 2, label);
    assert.ok(!row.includes('tot-bar-half'), label);
  }
  assert.ok(!BROKEN.test(p.body + tables));
});

// ── Finder ───────────────────────────────────────────────────────────────────
const row = o => Object.assign({ season: 1995, p: 'P1', gc: 1, date: '1995-11-01', ph: 'RS', rd: 1, team: 'PAN',
  opp: 'TEL', home: 1, won: 1, tp: 80, op: 70, st: null, sec: 1200, pts: 20, fg2m: 0, fg2a: 0, fg3m: 0, fg3a: 0,
  ftm: 0, fta: 0, oreb: 0, dreb: 0, reb: 0, ast: 0, stl: 0, tov: 0, blk: null, pf: 0, pir: null, pm: null }, o);
const seasons = [1995, 1996, 2000, 2001];
const search = o => Object.assign(FC.defaultSearch(seasons, 2001), { from: 1995, to: 2001, conds: [] }, o);
const H = { esc: String, seasonLabel: K.seasonLabel, teamText: c => c };
const LINE = 'Games before 2000-01 have no PIR, plus-minus, starters or blocks, so this search leaves them out.';

test('a PIR, starter or block condition never matches a FIBA row, and the line says so', () => {
  const asks = [{ conds: [{ stat: 'pir', op: 'le', val: 99 }] }, { conds: [{ stat: 'pm', op: 'le', val: 99 }] },
    { conds: [{ stat: 'blk', op: 'le', val: 99 }] }, { role: 'bench' }, { role: 'starter' }];
  for (const o of asks) {
    assert.equal(FC.matchRow(row(), search(o)), false, JSON.stringify(o));
    assert.ok(FT.leftOutNote(search(o), H).includes(LINE), JSON.stringify(o));
  }
  const pir = asks[0];
  assert.ok(FT.leftOutNote(search(pir), H).includes('SuproLeague games have no PIR'));
  assert.ok(!FT.leftOutNote(search(asks[2]), H).includes('SuproLeague'));     // blocks: FIBA's line alone
  assert.equal(FT.leftOutNote(search({ ...pir, from: 2001 }), H), '');
  assert.ok(!FT.leftOutNote(search({ ...pir, comp: 'S' }), H).includes(LINE));
  assert.ok(FT.leftOutNote(search({ ...pir, comp: 'E' }), H).includes(LINE));
  assert.equal(FT.leftOutNote(search({ conds: [{ stat: 'pts', op: 'ge', val: 30 }] }), H), '');
});

test('a PIR or block streak leaves FIBA games out instead of ending at one', () => {
  const games = [row({ season: 2000, gc: 5, date: '2000-10-01', pir: 30, blk: 3 }), row({ date: '2001-01-01' }),
    row({ season: 2001, gc: 1, date: '2001-10-01', pir: 30, blk: 3 })];
  for (const stat of ['pir', 'blk']) {
    const s = search({ mode: 'streaks', conds: [{ stat, op: 'ge', val: 2 }] });
    assert.equal(FS.findStreaks(games, s, 2001)[0].len, 2, stat);
  }
});

test('a game without the searched figure neither extends nor ends a streak', () => {
  const three = (who, middle, ask) => FS.findStreaks([row(who), row({ ...who, gc: 2, date: '1995-11-08', ...middle }),
    row({ ...who, gc: 3, date: '1995-11-15' })], search({ mode: 'streaks', who: who.p === 'PAN' ? 'team' : 'player',
    ...ask }), 2001);
  const player = { reb: 12, ast: 11 };
  for (const [middle, ask] of [
    [{ reb: null }, { conds: [{ stat: 'reb', op: 'ge', val: 10 }] }],
    [{ sec: null }, { conds: [{ stat: 'min', op: 'ge', val: 15 }] }],
    [{ reb: null }, { conds: [{ stat: 'pts', op: 'ge', val: 20 }, { stat: 'reb', op: 'ge', val: 10 }] }],
    [{ reb: null, ast: 5 }, { dd: true }],
    [{ reb: null, ast: null }, { td: true }],
  ]) {
    const found = three(player, middle, ask);
    assert.equal(found.length && found[0].len, 2, JSON.stringify([middle, ask]));
  }
  assert.equal(three({ p: 'PAN', reb: 40 }, { reb: null }, { conds: [{ stat: 'reb', op: 'ge', val: 30 }] })[0].len, 2);
  // a figure the game has can still rule it out, and end the streak
  for (const [middle, ask] of [
    [{ reb: null, pts: 2 }, { conds: [{ stat: 'pts', op: 'ge', val: 20 }, { stat: 'reb', op: 'ge', val: 10 }] }],
    [{ reb: null, pts: 2, ast: 1 }, { dd: true }],
  ]) {
    assert.equal(three(player, middle, ask).length, 0, JSON.stringify([middle, ask]));
  }
});

test('a game of the other result ends a streak, with or without the searched figure', () => {
  for (const [res, won] of [['W', 1], ['L', 0]]) {
    for (const who of [{ p: 'P1', won }, { p: 'PAN', won, reb: 30 }]) {
      const team = who.p === 'PAN';
      const conds = [{ stat: 'reb', op: 'ge', val: team ? 25 : 0 }];
      const games = [{}, {}, { won: 1 - won, reb: null }, {}].map((o, i) =>
        row({ ...who, gc: i + 1, date: `1995-11-0${i + 1}`, ...o }));
      const found = FS.findStreaks(games, search({ mode: 'streaks', who: team ? 'team' : 'player', res, conds }), 2001);
      assert.deepEqual(found.map(r => [r.from, r.to]), [['1995-11-01', '1995-11-02']], `${res} ${who.p}`);
    }
  }
});

test('Real Madrid 1992-93: no run of wins with 25 rebounds goes through the loss in Zadar', () => {
  const rows = FC.decodeTeamSeason(json('finder/teams/1992.json'));
  const loss = rows.find(r => r.team === 'MAD' && r.opp === 'ZAD' && r.date.startsWith('1993-02-23'));
  assert.deepEqual([loss.won, loss.reb], [0, null]);
  const s = search({ mode: 'streaks', who: 'team', res: 'W', from: 1992, to: 1992, conds: [{ stat: 'reb', op: 'ge', val: 25 }] });
  const runs = FS.findStreaks(rows, s, 2001).filter(r => r.p === 'MAD');
  assert.ok(runs.length);
  for (const run of runs) assert.ok(!(run.from < loss.date && loss.date < run.to), `${run.from} to ${run.to}`);
});

test('the streak rules say that a game without the figure is skipped, where one of the seasons searched lacks it', () => {
  const SKIP = 'A game without a searched figure is skipped unless it fails the search anyway.';
  const rows = [row({ reb: null }), row({ season: 2001, date: '2001-11-01' })];
  const rules = o => FT.streakRules(search({ mode: 'streaks', ...o }), rows);
  const reb = { conds: [{ stat: 'reb', op: 'ge', val: 1 }] };
  assert.ok(rules(reb).endsWith(SKIP));
  assert.ok(rules({ dd: true }).endsWith(SKIP));
  for (const o of [{ ...reb, from: 2000 }, { conds: [{ stat: 'pts', op: 'ge', val: 1 }] }, { res: 'W' },
    { conds: [{ stat: 'pir', op: 'ge', val: 1 }], from: 1995, to: 1995 }]) {       // the last: the left-out line's
    assert.ok(!rules(o).includes(SKIP), JSON.stringify(o));
  }
});

test('a FIBA game without minutes counts in a streak', () => {
  const games = [row({}), row({ gc: 2, date: '1995-11-08', sec: null }), row({ gc: 3, date: '1995-11-15' })];
  assert.equal(FS.findStreaks(games, search({ mode: 'streaks', res: 'W' }), 2001)[0].len, 3);
});

test('team searches name the clubs without team figures, and say that rebounds add up the players', () => {
  const incomplete = { 1996: ['BAR'], 1991: ['ARI', 'DHE'] };
  const team = o => search({ who: 'team', ...o });
  const note = FT.incompleteNote(team({ from: 1996 }), incomplete, H);
  assert.ok(note.includes('BAR (1996-97)') && !note.includes('ARI'), note);
  assert.ok(FT.incompleteNote(team({ from: 1991 }), incomplete, H).includes('ARI (1991-92), DHE (1991-92) and BAR (1996-97)'));
  for (const s of [search({ from: 1991 }), team({ from: 2000 }), team({ from: 1991, comp: 'S' })]) {
    assert.equal(FT.incompleteNote(s, incomplete, H), '');
  }
  // a club named in the search: only its seasons; the opponent is never the club a row is about
  const bar = FT.incompleteNote(team({ from: 1991, team: 'BAR' }), incomplete, H);
  assert.ok(bar.includes('BAR (1996-97)') && !bar.includes('ARI') && !bar.includes('DHE'), bar);
  assert.equal(FT.incompleteNote(team({ from: 1991, team: 'PAN' }), incomplete, H), '');
  const others = FT.incompleteNote(team({ from: 1991, opp: 'ARI' }), incomplete, H);
  assert.ok(others.includes('DHE (1991-92) and BAR (1996-97)') && !others.includes('ARI'), others);
  const reb = { conds: [{ stat: 'reb', op: 'le', val: 25 }] };
  assert.ok(FT.teamGapNote(team({ ...reb, comp: 'E' }), H).includes('before 2000-01 add up'));
  assert.ok(FT.teamGapNote(team(reb), H).includes('of the SuproLeague and of games before 2000-01 add up'));
  assert.equal(FT.teamGapNote(team({ ...reb, from: 2001 }), H), '');
});

test('a FIBA game is marked, and totals say what they include', () => {
  const h = { ...H, playerLink: String, teamLogo: () => '', teamLink: (c, s, x) => x, hasReplay: () => false,
    unknownStarter: '', firstPbp: 2007 };
  const table = FT.gamesTable([row({ fg3m: null })], search(), { key: 'date', dir: 'desc' }, 10, h);
  assert.ok(table.includes(MARK) && !BROKEN.test(table));
  assert.ok(FT.sourceNote([row()], true).includes(ONE));
  assert.equal(FT.sourceNote([row()], false), '');
  assert.equal(FT.sourceNote([row({ season: 2001 })], true), '');
});

test('the Finder scripts work as browser scripts with a FIBA row', () => {
  const page = {};
  page.window = page;
  vm.createContext(page);
  for (const f of ['constants.js', 'finder-core.js', 'finder-streaks.js', 'finder-tables.js']) {
    vm.runInContext(fs.readFileSync(path.join(DOCS, f), 'utf8'), page, { filename: f });
  }
  const s = search({ conds: [{ stat: 'blk', op: 'ge', val: 0 }] });
  assert.equal(page.FinderCore.matchRow(row(), s), false);
  assert.ok(page.FinderTables.leftOutNote(s, H).includes(LINE));
  assert.ok(page.FinderTables.sourceNote([row()], true).includes(ONE));
  assert.equal(page.FinderStreaks.findStreaks([row(), row({ gc: 2, date: '1995-11-08', sec: null })],
    search({ mode: 'streaks', res: 'W' }), 2001).length, 1);
});

// ── Records ──────────────────────────────────────────────────────────────────
const recordsPage = async () => (await open({ page: 'records.html', body: 'records-content', busy: false }, '')).global;

test('Records: the PIR and blocks lists say since 2000-01; career cards carry the note', async () => {
  const w = await recordsPage();
  const data = { first_season: 1991, suproleague: ['A'], players: { A: ['ONE, A', 3, 130] },
    career: { 0: { scoring: { career: [['A', 500]], avg: [['A', 12]] }, efficiency: { career: [['A', 12, 106]], avg: [['A', 55]] } } },
    season: { scoring: [['A', '1995-96', 'PAN', 'Panathinaikos', 24, 17.8]], efficiency: [['A', '2001-02', 'PAN', 'P', 24, 20.1]] } };
  const cards = tab => w.tabHtml(data, tab, 0).split('<div class="record-card">').slice(1);
  const [points, ppg, season] = cards('scoring');
  assert.ok(points.includes(BOTH) && ppg.includes(BOTH));
  assert.ok(season.includes('1995-96 ' + MARK) || season.includes('1995-96</a> ' + MARK));
  const [pir, twos, best] = cards('efficiency');
  assert.ok(pir.includes('PIR since 2000-01') && !pir.includes('FIBA') && !pir.includes('SuproLeague'));
  assert.ok(twos.includes(BOTH));
  assert.ok(best.includes('PIR since 2000-01'));
  assert.ok(w.tabHtml(data, 'scoring', 0).includes('Seasons since 1991-92'));
});

test('Game Highs: a game of the 1990s is marked, its missing figures are dashes', async () => {
  const w = await recordsPage();
  const high = { rank: 1, season: 1995, season_label: '1995-96', phase: 'RS', round: 1, gamecode: 1, player: 'A',
    player_name: 'ONE, A', team: 'MAD', opp: 'VIR', home: true, won: true, final: '80-70', value: 63,
    line: { points: 63, rebounds: null, assists: null, threes: null, steals: null, blocks: null, pir: null } };
  const data = { games_scanned: 1, seasons: [1991, 2026], current_season: 2026, points: [high], steals: [high],
    blocks: [], pir: [] };
  const html = w.renderHighs(data);
  assert.ok(html.includes('since 1991-92') && html.includes(MARK));
  assert.ok(html.includes('<span>– REB</span>') && html.includes('<span>– STL</span>') && !BROKEN.test(html));
  const card = title => html.split('<div class="record-card">').find(c => c.includes(`>${title}</span>`));
  assert.ok(card('Blocks').includes('Blocks since 2000-01') && card('PIR').includes('PIR since 2000-01'));
  assert.ok(!card('Points').includes('since 2000-01'));
  assert.ok(!w.renderHighs({ ...data, seasons: [2000, 2026], points: [] }).includes('since 2000-01 <'));
});
