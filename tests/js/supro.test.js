/* The SuproLeague of 2000-01 in careers, records, Game Highs, Compare and the Game Finder. */
const test = require('node:test');
const assert = require('node:assert/strict');
const K = require('../../docs/constants.js');
const FC = require('../../docs/finder-core.js');
const FS = require('../../docs/finder-streaks.js');
const FT = require('../../docs/finder-tables.js');
const CG = require('../../docs/career-games.js');
const { createSeasonLinks } = require('../../docs/season-links.js');
const { DOCS, open } = require('./page-harness.js');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

test('isSupro, seasonId and seasonName', () => {
  assert.deepEqual(K.SUPRO, { season: 2000, id: '2000s', comp: 'S', name: 'SuproLeague', after: 1000 });
  assert.equal(K.isSupro(2000, 1001), true);
  assert.equal(K.isSupro('2000', '1001'), true);
  assert.equal(K.isSupro(2000, 1000), false);
  assert.equal(K.isSupro(2001, 1001), false);
  assert.equal(K.seasonId(2000, 'S'), '2000s');
  assert.equal(K.seasonId(2000), 2000);
  assert.equal(K.seasonName(2000, 'S'), '2000-01 SuproLeague');
  assert.equal(K.seasonName(2000), '2000-01');
  assert.equal(K.SUPRO_TOTALS_NOTE, 'Includes the SuproLeague, 2000-01.');
  const a = { season_code: 'E2000' }, b = { season_code: 'E2000', comp: 'S' };
  assert.equal(K.seasonCount([b, a]), 1);
  assert.equal(K.seasonCount([b]), 1);
});

const row = o => Object.assign({ season: 2000, p: 'P1', gc: 1001, date: '2000-11-01', ph: 'RS', rd: 1, team: 'PAN',
  opp: 'TEL', home: 1, won: 1, tp: 80, op: 70, st: null, sec: 1200, pts: 20, fg2m: 0, fg2a: 0, fg3m: 0, fg3a: 0,
  ftm: 0, fta: 0, oreb: 0, dreb: 0, reb: 0, ast: 0, stl: 0, tov: 0, blk: 0, pf: 0, pir: null, pm: null }, o);
const search = o => Object.assign(FC.defaultSearch([2000, 2001], 2001), { from: 2000, to: 2001, conds: [] }, o);

test('a PIR condition never matches a SuproLeague row, with either comparator', () => {
  for (const op of ['ge', 'le']) assert.equal(FC.matchRow(row(), search({ conds: [{ stat: 'pir', op, val: 0 }] })), false);
  assert.equal(FC.matchRow(row(), search({ conds: [{ stat: 'pts', op: 'ge', val: 20 }] })), true);
});

test('the competition filter goes by the game code', () => {
  const league = row({ gc: 5 });
  assert.deepEqual(['', 'E', 'S'].map(comp => [row(), league].map(r => FC.matchRow(r, search({ comp })))),
    [[true, true], [false, true], [true, false]]);
});

test('comp in the address: both by default, E, S, nonsense means both', () => {
  const dec = q => FC.decodeSearch(q, [2000, 2001], 2001);
  assert.equal(dec('from=2000').comp, '');
  assert.equal(dec('from=2000&comp=E').comp, 'E');
  assert.equal(dec('comp=S').comp, 'S');
  assert.equal(dec('comp=X').comp, '');
  assert.equal(new URLSearchParams(FC.encodeSearch(dec('from=2000'))).has('comp'), false);
  assert.match(FC.encodeSearch(dec('comp=S')), /(^|&)comp=S(&|$)/);
  assert.equal(FC.hasSearchParams('comp=S'), true);
  assert.equal(FC.hasSearchParams('comp=X'), false);
  assert.match(FC.summarizeSearch(dec('comp=S'), {}), /SuproLeague only/);
  assert.match(FS.describe(dec('mode=streaks&comp=E&res=W'), {}), /EuroLeague only/);
});

const H = { esc: s => String(s), seasonLabel: K.seasonLabel };
const LEFT_OUT = /SuproLeague games have no PIR, plus-minus or starters, so this search leaves them out\./;

test('the note appears only with a PIR, plus-minus or starter condition and 2000-01 in range', () => {
  const pir = { conds: [{ stat: 'pir', op: 'ge', val: 30 }] };
  for (const o of [pir, { conds: [{ stat: 'pm', op: 'le', val: 0 }] }, { role: 'bench' }, { role: 'starter' }]) {
    assert.match(FT.leftOutNote(search(o), H), LEFT_OUT, JSON.stringify(o));
  }
  assert.equal(FT.leftOutNote(search({ conds: [{ stat: 'pts', op: 'ge', val: 30 }] }), H), '');
  assert.equal(FT.leftOutNote(search({ ...pir, from: 2001 }), H), '');
  assert.equal(FT.leftOutNote(search({ ...pir, comp: 'E' }), H), '');
});

test('a PIR streak leaves SuproLeague games out instead of ending at one', () => {
  const games = [row({ season: 2000, gc: 5, date: '2000-10-01', pir: 30 }), row({ date: '2000-11-01' }),
    row({ season: 2001, gc: 1, date: '2001-10-01', pir: 30 })];
  const s = search({ mode: 'streaks', conds: [{ stat: 'pir', op: 'ge', val: 20 }] });
  assert.equal(FS.findStreaks(games, s, 2001)[0].len, 2);
});

test('a game without minutes counts in a streak', () => {
  const games = [row({ date: '2000-11-01' }), row({ gc: 1002, date: '2000-11-08', sec: null }),
    row({ gc: 1003, date: '2000-11-15', sec: 0 }), row({ gc: 1004, date: '2000-11-22' })];
  assert.equal(FS.findStreaks(games, search({ mode: 'streaks', res: 'W' }), 2001)[0].len, 3);
});

test('minutes and PIR averages leave out the games without them', () => {
  const a = CG.averages([{ min: 30, pir: null, pts: 10 }, { min: null, pir: null, pts: 20 }]);
  assert.deepEqual([a.gp, a.min, a.pir, a.pts], [2, 30, null, 15]);
});

test('season links: 2000 leads to the EuroLeague, 2000 with S to 2000s, null when the index lacks it', () => {
  const plain = createSeasonLinks({ seasons: [{ season: 2000 }] });
  assert.equal(plain.url(2000), 'seasons.html?season=2000');
  assert.equal(plain.url(2000, 'S'), null);
  assert.equal(plain.link(2000, 'x', undefined, 'S'), 'x');
  const both = createSeasonLinks({ seasons: [{ season: 2000 }], suproleague: { season: 2000, comp: 'S' } });
  assert.equal(both.url(2000, 'S'), 'seasons.html?season=2000s');
  assert.equal(both.url(2000), 'seasons.html?season=2000');
  assert.match(both.link(2000, 'x', 'c', 'S'), /^<a class="c" href="seasons.html\?season=2000s">x<\/a>$/);
});

// two players of the SuproLeague alone
const SUPRO_ONLY = 'F125738', SUPRO_ONLY_2 = 'F133866';

// ── pages, on the committed data ─────────────────────────────────────────────
const playerPage = code => open({ page: 'player.html', body: 'player-content', busy: false }, '?code=' + code);
const text = html => html.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ');

test('a career table row and a total show the mark and the note; a missing PIR is a dash', async () => {
  const p = await playerPage('APN');
  assert.deepEqual(p.errors, []);
  const table = /<table class="stat-table">.*?<\/table>/s.exec(p.body)[0];
  const szn = table.split('<tr').find(r => text(r).includes('2000-01 SuproLeague'));
  assert.ok(szn);
  assert.match(szn, /<td class="val-green"><span[^>]*>—<\/span><\/td>/);
  assert.ok(p.body.includes('Includes the SuproLeague, 2000-01.'));
  assert.ok(!/NaN|>null<|undefined/.test(p.body));
});

test('the game cards of a SuproLeague player mark his games and print no null', async () => {
  const p = await playerPage('APN');
  const stack = p.el('player-content').appended.find(e => e.className === 'gc-stack').innerHTML;
  assert.ok(stack.includes('id="highs-card"'));
  const log = p.el('gc-log-card').innerHTML, splits = p.el('gc-splits-card').innerHTML;
  assert.ok(splits.includes('Includes the SuproLeague, 2000-01.'));
  assert.ok(!/>null<|NaN|undefined/.test(log + splits + stack));
});

test('a player of the SuproLeague alone has no PIR chart and a dash for his PIR', async () => {
  const code = SUPRO_ONLY;
  const p = await playerPage(code);
  assert.deepEqual(p.errors, []);
  assert.ok(!p.body.includes('id="trend-card"'));
  assert.ok(!/NaN|>null<|undefined/.test(p.body));
});

test('compare names the competition, notes the total and draws no bar for a missing PIR', async () => {
  const p = await open({ page: 'compare.html', body: 'compare-tot', busy: false }, `?a=APN&b=${SUPRO_ONLY}`);
  const tables = p.el('compare-tables').innerHTML;
  assert.ok(text(tables).includes('2000-01 SuproLeague'));
  assert.ok(tables.includes('Includes the SuproLeague, 2000-01.'));
  const pir = p.body.split('tot-row-block').find(b => b.includes('>PIR<'));
  assert.ok(pir.includes('—') && !pir.includes('tot-bar-half') && !pir.includes('dim'));
  assert.ok(p.body.includes('Includes the SuproLeague, 2000-01.'));
});

test('records mark the players and the season rows, and Game Highs the games', async () => {
  const w = (await open({ page: 'records.html', body: 'records-content', busy: false }, '')).global;
  const data = { suproleague: ['A'], players: { A: ['ONE, A', 2, 50], B: ['TWO, B', 1, 40] },
    career: { 0: { scoring: { career: [['A', 500], ['B', 400]], avg: [] } } },
    season: { scoring: [['A', '2000-01', 'PAN', 'Panathinaikos', 24, 17.8, 'S']] } };
  const ranked = w.computeRankings(data, 0).scoring;
  const career = w.renderCard(ranked.career, 'Career Points', '', 'career', String, data.suproleague);
  assert.equal((career.match(/SuproLeague/g) || []).length, 1);
  const season = w.renderCard(ranked.season, 'Best Season PPG', '', 'season', String, data.suproleague);
  assert.ok(season.includes('2000-01 SuproLeague'));
  const high = { rank: 1, season: 2000, comp: 'S', season_label: '2000-01', phase: 'RS', round: 1, gamecode: 1001,
    player: 'A', player_name: 'ONE, A', team: 'PAN', opp: 'TEL', home: true, won: true, final: '80-70', value: 21,
    line: { points: 1, rebounds: 21, assists: 0, threes: 0, steals: 0, blocks: 0, pir: null } };
  const html = w.renderHighs({ games_scanned: 1, seasons: [2000, 2001], current_season: 2001, rebounds: [high] });
  assert.ok(html.includes('2000-01 SuproLeague'));
  assert.ok(html.includes('<span>– PIR</span>') && !html.includes('null'));
});

// In the browser the scripts share one scope, which `require` hides: they are run as the page runs them.
test('the Finder scripts work as browser scripts: a marked row and the line under a PIR search', () => {
  const page = {};
  page.window = page;
  vm.createContext(page);
  for (const f of ['constants.js', 'finder-core.js', 'finder-streaks.js', 'finder-tables.js']) {
    vm.runInContext(fs.readFileSync(path.join(DOCS, f), 'utf8'), page, { filename: f });
  }
  const FT2 = page.FinderTables;
  const h = { esc: String, seasonLabel: K.seasonLabel, playerLink: String, teamLogo: () => '', teamLink: (c, s, x) => x,
    hasReplay: () => false, unknownStarter: '', firstPbp: 2007 };
  const s = search({ conds: [{ stat: 'pir', op: 'ge', val: 0 }] });
  assert.equal(page.FinderCore.matchRow(row(), search({ comp: 'S' })), true);
  assert.ok(FT2.gamesTable([row()], search(), { key: 'date', dir: 'desc' }, 10, h).includes('class="supro-mark"'));
  assert.match(FT2.leftOutNote(s, h), LEFT_OUT);
  assert.match(FT2.sourceNote([row()], true), /Includes the SuproLeague, 2000-01\./);
  assert.equal(page.FinderStreaks.findStreaks([row(), row({ gc: 1002, date: '2000-11-08', sec: null })],
    search({ mode: 'streaks', res: 'W' }), 2001).length, 1);
});

test('a missing value sorts last in both directions', () => {
  const rows = [{ v: null }, { v: 2 }, {}, { v: 5 }];
  const sorted = asc => rows.slice().sort((a, b) => CG.compareValues(a.v, b.v, asc)).map(r => r.v ?? null);
  assert.deepEqual(sorted(true), [2, 5, null, null]);
  assert.deepEqual(sorted(false), [5, 2, null, null]);
});

test('the season table keeps a missing PIR last when sorted up', async () => {
  const p = await playerPage('APN'), w = p.global;
  const th = { dataset: { col: 'pir' }, addEventListener(t, fn) { th.click = fn; } };
  w.document.querySelectorAll = () => [th];
  const player = await w.CareerData.player('APN');
  w.setupSort(player);
  const seasons = () => [...p.el('table-wrap').innerHTML.matchAll(/class="szn-link">(\d{4})/g)].map(m => m[1]);
  const without = ['1997', '1998', '1999', '2000'];     // FIBA's seasons and the SuproLeague have no PIR
  th.click();
  assert.deepEqual(seasons().slice(-4).sort(), without, 'down');
  th.click();
  assert.deepEqual(seasons().slice(-4).sort(), without, 'up');
});


test('a player of the SuproLeague alone has a PIR tile with a dash', async () => {
  const p = await playerPage(SUPRO_ONLY);
  const stack = p.el('player-content').appended.find(e => e.className === 'gc-stack').innerHTML;
  assert.match(stack, /<div class="lbl">PIR<\/div><div class="val">\u2014<\/div>/);
});

test('compare keeps the PIR row with two dashes when neither player has PIR', async () => {
  const p = await open({ page: 'compare.html', body: 'compare-tot', busy: false }, `?a=${SUPRO_ONLY}&b=${SUPRO_ONLY_2}`);
  const pir = p.body.split('tot-row-block').find(b => b.includes('>PIR<'));
  assert.equal(text(pir).split('\u2014').length - 1, 2);
  assert.ok(!pir.includes('tot-bar-half') && !pir.includes('dim'));
});

test('Records: the PIR lists carry no SuproLeague mark and no note, and show the games that have PIR', async () => {
  const w = (await open({ page: 'records.html', body: 'records-content', busy: false }, '')).global;
  const row = (value, extra = []) => ['A', value, ...extra];
  const lists = career => ({ 100: { efficiency: { career, avg: [row(55)] } } });
  const data = { suproleague: ['A'], first_season: 2000, players: { A: ['ONE, A', 3, 130] },
    career: lists([row(12, [106])]), season: { efficiency: [] } };
  assert.equal(w.computeRankings(data, 100).efficiency.career[0].gp, 106);
  assert.equal(w.computeRankings(data, 100).efficiency.avg[0].gp, 130);
  const html = w.tabHtml(data, 'efficiency', 100);
  const [pir, twos] = html.split('<div class="record-card">').slice(1);
  assert.ok(pir.includes('Career Avg PIR') && !pir.includes('SuproLeague'));
  assert.ok(twos.includes('Career Avg 2P%') && twos.includes('Includes the SuproLeague, 2000-01.'));
  assert.ok(!html.split('<div class="records-grid">')[0].includes('SuproLeague'));
});

const GAP = "SuproLeague team rebounds and turnovers add up the players' figures, so they are slightly low.";

test('a team search on rebounds or turnovers says the SuproLeague figures are slightly low', () => {
  const team = o => search({ who: 'team', ...o });
  const reb = stat => ({ conds: [{ stat, op: 'le', val: 25 }] });
  for (const o of [reb('reb'), reb('oreb'), reb('dreb'), reb('tov'), { sort: { key: 'tov', dir: 'asc' } }]) {
    assert.ok(FT.teamGapNote(team(o), H).includes(GAP), JSON.stringify(o));
  }
  for (const s of [search(reb('reb')), team({ ...reb('reb'), comp: 'E' }), team({ ...reb('reb'), from: 2001 }),
    team(reb('ast')), team({ conds: [...reb('reb').conds, { stat: 'pir', op: 'ge', val: 1 }] }),
    team({ ...reb('reb'), phases: ['TS'] })]) {
    assert.equal(FT.teamGapNote(s, H), '', JSON.stringify(s));
  }
});

test('Arthur Long has one career: ASVEL in the SuproLeague and Baskonia', async () => {
  const p = await playerPage('BTZ');
  assert.deepEqual(p.errors, []);
  const rows = /<table class="stat-table">.*?<\/table>/s.exec(p.body)[0].split('<tr').map(text);
  assert.ok(rows.some(r => r.includes('2000-01 SuproLeague')) && rows.some(r => r.includes('2002')));
  assert.ok(!fs.existsSync(path.join(DOCS, 'data/players/F125890.json')));
  for (const f of ['current/search_index.json', 'current/player_index.json', 'current/player_career_stats.json', 'finder/players.json', 'clubs/ASV/2000.json']) {
    assert.ok(!fs.readFileSync(path.join(DOCS, 'data', f), 'utf8').includes('F125890'), f);
  }
});
