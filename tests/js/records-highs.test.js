/* The Game Highs tab of the All-Time Records page, on made-up rows and on the real file. */
const test = require('node:test');
const assert = require('node:assert/strict');
const { json, open } = require('./page-harness.js');
const { seasonLabel } = require('../../docs/constants.js');

const KEYS = ['points', 'rebounds', 'assists', 'threes', 'steals', 'blocks', 'pir'];
const TITLES = ['Points', 'Rebounds', 'Assists', 'Threes', 'Steals', 'Blocks', 'PIR'];
const records = () => open({ page: 'records.html', body: 'records-content', busy: false }, '');

const row = extra => ({ rank: 1, tied: false, season: 2003, phase: 'RS', round: 4, gamecode: 113, player: 'AAB',
  player_name: 'BEARD, TANOKA', team: 'ZAL', opp: 'BAR', home: true, won: false, final: '107-117', ot: false,
  line: { points: 10, rebounds: 5, assists: 3, threes: 2, steals: 9, blocks: 7, pir: 28 }, value: 9,
  season_label: '2003-04', has_replay: false, ...extra });
const file = (keys, extra) => ({ seasons: [2000, 2026], current_season: 2026, games_scanned: 6791,
  ...Object.fromEntries(keys.map(k => [k, [row(extra)]])) });
const titles = html => [...html.matchAll(/<span class="rch-title [\w ]+">([^<]*)<\/span>/g)].map(m => m[1]);
const cards = html => html.split('<div class="record-card">').slice(1);

test('seven cards in order, from the made-up rows and from the real file', async () => {
  const w = (await records()).global;
  for (const d of [file(KEYS), json('current/game_highs.json')]) assert.deepEqual(titles(w.renderHighs(d)), TITLES);
});

test('steals and blocks add their number to the small line', async () => {
  const w = (await records()).global;
  const small = cards(w.renderHighs(file(KEYS))).map(c => /<span class="p-meta stat-line">(.*)<\/span>\s*<\/td>/.exec(c)[1]);
  const spans = (...own) => ['10 PTS', '5 REB', '3 AST', ...own, '28 PIR'].map(p => `<span>${p}</span>`).join(' ');
  assert.deepEqual(small, [spans(), spans(), spans(), spans('2 3PM'), spans('9 STL'), spans('7 BLK'), spans()]);
  assert.equal(small[4].replace(/<[^>]*>/g, ''), '10 PTS 5 REB 3 AST 9 STL 28 PIR');   // as read aloud or copied
});

test('the small line wraps only between its pairs: the dots are CSS, and a phone has one pair a line', () => {
  const html = require('node:fs').readFileSync(require('node:path').join(__dirname, '../../docs/records.html'), 'utf8');
  assert.match(html, /\.stat-line > span \{ white-space: nowrap; \}/);
  assert.match(html, /\.stat-line > span:not\(:last-child\)::after \{ content: '\\00a0·'; \}/);   // no line starts with a dot
  assert.match(html, /@media \(max-width: 640px\) \{\s*\.stat-line > span \{ display: block; \}\s*\.stat-line > span:not\(:last-child\)::after \{ content: none; \}\s*\}/);
});

test('the Game Highs and Comebacks tables give up cell padding up to 900px, so that the unbroken pairs fit their card', async () => {
  const w = (await records()).global;
  assert.equal((w.renderHighs(file(KEYS)).match(/<table class="lb-table gr-table hi-table">/g) || []).length, 7);
  const html = require('node:fs').readFileSync(require('node:path').join(__dirname, '../../docs/records.html'), 'utf8');
  assert.match(html, /@media \(max-width: 900px\) \{\s*\.hi-table td, \.hi-table thead th, \.cb-table td, \.cb-table thead th \{ padding-left: 8px; padding-right: 8px; \}\s*\}/);
});

test('the text above the cards', async () => {
  const w = (await records()).global;
  for (const d of [file(KEYS), json('current/game_highs.json')]) {
    const text = /<span class="filter-legend">(.*?)<\/span>/.exec(w.renderHighs(d))[1].replace(/&nbsp;/g, ' ').replace(/ +/g, ' ');
    assert.equal(text, `Single-game bests from the box scores · ${d.games_scanned.toLocaleString()} games since ${seasonLabel(d.seasons[0])} · click a game for its replay (from 2007-08)`);
  }
});

test('a game without a replay is plain text, one with a replay links to it', async () => {
  const w = (await records()).global;
  const plain = w.renderHighs(file(['points']));
  assert.doesNotMatch(plain, /replay\.html/);
  assert.match(plain, /<span title="[^"]*">vs /);
  assert.match(w.renderHighs(file(['points'], { season: 2007, season_label: '2007-08', has_replay: true })),
    /<a href="replay\.html\?season=2007&game=113" title="[^"]*· open replay">vs /);
  const d = json('current/game_highs.json');
  const links = [...w.renderHighs(d).matchAll(/replay\.html\?season=(\d{4})/g)].map(m => +m[1]);
  assert.ok(links.length > 0 && links.every(s => s >= 2007));
});

test('a playoff or Final Four game of an early season names its stage', async () => {
  const w = (await records()).global;
  assert.match(w.renderHighs(file(['points'], { season: 2000, phase: 'PO', round: 16 })), /<span>Playoffs<\/span>/);
  assert.match(w.renderHighs(file(['points'], { season: 2005, phase: 'FF', round: 24 })), /<span>Final Four<\/span>/);
});

test('a row without a name shows the player code', async () => {
  const w = (await records()).global;
  assert.match(w.renderHighs(file(['points'], { player_name: null, player: 'ZZZ' })), /<span class="p-name">ZZZ<\/span>/);
});

test('a file without the new lists still shows the other five cards', async () => {
  const w = (await records()).global;   // an old file in the browser cache
  const html = w.renderHighs(file(KEYS.filter(k => k !== 'steals' && k !== 'blocks')));
  assert.deepEqual(titles(html), TITLES.filter(t => t !== 'Steals' && t !== 'Blocks'));
  assert.doesNotMatch(html, /No qualifying games|undefined/);
  assert.match(w.renderHighs({ ...file(KEYS), blocks: [] }), /No qualifying games yet/);   // a list with nothing on it stays
});

/* ── Teams ─────────────────────────────────────────────────────────────────── */
const FC = require('../../docs/finder-core.js');
const { NEUTRAL_NOTE, FIRST_BOX_SEASON } = require('../../docs/constants.js');

const teamRow = extra => ({ rank: 1, tied: false, season: 2025, phase: 'RS', round: 17, gamecode: 168, team: 'BAR', opp: 'BAS',
  home: true, won: true, final: '134-124', ot: 0, line: { points: 134, rebounds: 44, assists: 18, threes: 12, steals: 8, blocks: 3, pir: 152 },
  value: 134, season_label: '2025-26', has_replay: true, ...extra });
const teamFile = (extra, keys = KEYS) => {
  const lists = () => Object.fromEntries(keys.map(k => [k, [teamRow(extra)]]));
  return { seasons: [1991, 2026], current_season: 2026, games_scanned: 8000, all: lists(), home: lists(), away: lists() };
};
const TEAMS_URL = 'current/team_highs.json';
const VENUES = ['all', 'home', 'away'];
const text = html => html.replace(/<[^>]*>/g, ' ').replace(/&nbsp;/g, ' ').replace(/\s+/g, ' ').trim();
const legendText = html => text(/<span class="filter-legend">(.*?)<\/span>/s.exec(html)[1].replace(/<br>/g, ' '));
const foot = html => [...html.matchAll(/<a class="finder-all" href="([^"]*)" aria-label="([^"]*)">All games<\/a>/g)].map(m => [m[1].replace(/&amp;/g, '&'), m[2]]);
const pressed = (html, id) => new RegExp('id="' + id + '" aria-pressed="(true|false)"').exec(html)?.[1];

/* The page with its tabs working: the harness finds no elements by class, so the tab buttons are stand-ins. */
async function highsPage(files) {
  const p = await open({ page: 'records.html', body: 'records-content', busy: false }, '', files);
  const w = p.global;
  const tabs = ['scoring', 'highs'].map(tab => ({ dataset: { tab }, addEventListener(t, fn) { this.click = fn; } }));
  w.document.querySelectorAll = sel => (sel === '.cat-tab' ? tabs : []);
  w.renderPage();
  const html = () => p.el('records-content').innerHTML;
  const press = id => p.el(id).listeners.click.at(-1)();
  const tab = key => tabs.find(t => t.dataset.tab === key).click();
  await tab('highs');
  return { p, w, html, press, tab, asked: () => p.asked.filter(f => f === TEAMS_URL).length };
}
const settle = async () => { for (let i = 0; i < 10; i++) await new Promise(r => setImmediate(r)); };

test('teams: seven cards in order, from the made-up rows and from the real file, at each venue', async () => {
  const w = (await records()).global;
  for (const d of [teamFile(), json(TEAMS_URL)]) {
    for (const venue of VENUES) assert.deepEqual(titles(w.renderTeamHighs(d, venue)), TITLES, venue);
  }
});

test('teams: a row has the club link, season, stage, opponent, result, value and stat line', async () => {
  const w = (await records()).global;
  await w.ClubLinks.ready;
  const card = cards(w.renderTeamHighs(teamFile(), 'all'))[0];
  assert.match(card, /<tr><th>#<\/th><th>Team<\/th><th>Game<\/th><th>PTS<\/th><\/tr>/);
  assert.match(card, /<span class="p-name"><a class="club-link" href="clubs\.html\?team=BAR&amp;season=2025">[^<]+<\/a>/);
  assert.match(card, /<span><a class="season-link"[^>]*>2025-26<\/a><\/span><span>RS R17<\/span>/);
  assert.match(card, /<a href="replay\.html\?season=2025&game=168"[^>]*>vs [^<]+<\/a>/);
  assert.match(card, /<span class="p-meta">W 134-124<\/span>/);
  assert.match(card, /<td class="val-deficit">134\s*<span class="p-meta stat-line"><span>134 PTS<\/span> <span>44 REB<\/span> <span>18 AST<\/span> <span>152 PIR<\/span><\/span>/);
});

test('teams: away games say @, the Final Four always vs, and overtimes are counted', async () => {
  const w = (await records()).global;
  const game = extra => cards(w.renderTeamHighs(teamFile({ has_replay: false, ...extra }), 'all'))[0];
  assert.match(game({ home: false }), />@ [^<]+<\/span>/);
  assert.match(game({ home: false, phase: 'FF' }), /<span>Final Four<\/span>[\s\S]*>vs /);
  assert.match(game({ won: false, ot: 1 }), />L 134-124 OT</);
  assert.match(game({ ot: 3 }), />W 134-124 3\u00a0OT</);
  assert.doesNotMatch(game({}), /replay\.html/);
});

test('teams: each card links to its full list in the Game Finder, at the chosen venue', async () => {
  const w = (await records()).global;
  const stats = ['pts', 'reb', 'ast', 'fg3m', 'stl', 'blk', 'pir'];
  for (const venue of VENUES) {
    const ha = venue === 'all' ? '' : '&ha=' + venue;
    assert.deepEqual(foot(w.renderTeamHighs(teamFile(), venue)),
      stats.map((k, i) => [`finder.html?who=team${ha}&sort=${k}:desc`, `All games sorted by ${TITLES[i]}`]), venue);
  }
});

test('teams: the Finder list of a card starts with the card\'s top value (finished seasons)', async () => {
  const w = (await records()).global;
  const finder = f => json('finder/' + f);
  const { seasons, current } = finder('index.json');
  const rows = seasons.filter(y => y !== current).flatMap(y => FC.decodeTeamSeason(finder('teams/' + y + '.json')));
  const d = json(TEAMS_URL);
  for (const venue of VENUES) {
    foot(w.renderTeamHighs(d, venue)).forEach(([url], i) => {
      const s = FC.decodeSearch(url.split('?')[1], seasons, current);
      assert.equal(s.who, 'team');
      assert.deepEqual([s.from, s.to], [Math.min(...seasons), Math.max(...seasons)]);
      const top = FC.sortRows(FC.filterRows(rows, s), s.sort)[0];
      const best = d[venue][KEYS[i]].find(r => r.season !== current);
      assert.equal(top[s.sort.key], best.value, `${venue} ${KEYS[i]}`);
    });
  }
});

test('teams: the text above the cards', async () => {
  const w = (await records()).global;
  const d = json(TEAMS_URL);
  const all = `Single-game bests from the box scores · ${d.games_scanned.toLocaleString()} games since ${seasonLabel(d.seasons[0])} · click a game for its replay (from 2007-08) `
    + `Team rebounds before ${seasonLabel(FIRST_BOX_SEASON)} and in the SuproLeague add up the players' figures, so they are slightly low. `
    + `Some games before ${seasonLabel(FIRST_BOX_SEASON + 1)} have no team figures but the score, so they count only for points.`;
  assert.equal(legendText(w.renderTeamHighs(d, 'all')), all);
  for (const venue of ['home', 'away']) assert.equal(legendText(w.renderTeamHighs(d, venue)), `${all} ${NEUTRAL_NOTE}`);
  for (const [i, c] of cards(w.renderTeamHighs(d, 'all')).entries()) {
    assert.equal(c.includes('since 2000-01'), ['blocks', 'pir'].includes(KEYS[i]), KEYS[i]);
  }
});

test('teams: the games without any team figure but the score are all before 2001-02', () => {
  const { seasons } = json('finder/index.json');
  const bare = seasons.filter(y => FC.decodeTeamSeason(json('finder/teams/' + y + '.json'))
    .some(r => ['reb', 'ast', 'fg3m', 'stl', 'blk', 'pir'].every(k => r[k] == null)));
  assert.ok(bare.length > 0 && bare.every(y => y <= FIRST_BOX_SEASON), String(bare));
});

test('teams: a missing list leaves out its card', async () => {
  const w = (await records()).global;
  const html = w.renderTeamHighs(teamFile({}, KEYS.filter(k => k !== 'blocks')), 'home');
  assert.deepEqual(titles(html), TITLES.filter(t => t !== 'Blocks'));
  assert.doesNotMatch(html, /undefined/);
});

test('teams: the switches, and the file is fetched on the first click on Teams only', async () => {
  const t = await highsPage();
  assert.match(t.html(), /role="group" aria-label="Whose games"/);
  assert.equal(pressed(t.html(), 'hi-who-players'), 'true');
  assert.equal(pressed(t.html(), 'hi-who-teams'), 'false');
  assert.equal(pressed(t.html(), 'hi-venue-all'), undefined);   // Home and Away are for teams
  assert.equal(t.asked(), 0);

  await t.press('hi-who-teams');
  assert.equal(t.asked(), 1);
  assert.equal(pressed(t.html(), 'hi-who-teams'), 'true');
  assert.match(t.html(), /role="group" aria-label="Venue"/);
  assert.equal(pressed(t.html(), 'hi-venue-all'), 'true');
  assert.match(t.html(), /<th>Team<\/th>/);
  assert.equal(t.p.el('hi-who-teams').focused, true);

  await t.press('hi-venue-home');
  assert.equal(pressed(t.html(), 'hi-venue-home'), 'true');
  assert.equal(pressed(t.html(), 'hi-venue-all'), 'false');
  assert.match(t.html(), /ha=home/);
  assert.equal(t.p.el('hi-venue-home').focused, true);

  await t.tab('scoring');
  assert.doesNotMatch(t.html(), /hi-who-teams/);
  await t.tab('highs');   // Teams and Home are kept
  assert.equal(pressed(t.html(), 'hi-who-teams'), 'true');
  assert.equal(pressed(t.html(), 'hi-venue-home'), 'true');

  await t.press('hi-who-players');
  assert.match(t.html(), /<th>Player<\/th>/);
  await t.press('hi-who-teams');
  assert.equal(t.asked(), 1);
});

test('teams: a failed load says so under the switch, and Players still works', async () => {
  const t = await highsPage({ [TEAMS_URL]: null });
  await t.press('hi-who-teams');
  assert.equal(pressed(t.html(), 'hi-who-teams'), 'true');
  assert.match(t.html(), /error-state/);
  assert.equal(cards(t.html()).length, 0);
  await t.press('hi-who-players');
  assert.equal(cards(t.html()).length, 7);
});

test('teams: with a script of an older visit missing, the error box and not Loading for ever; Players still works', async () => {
  const t = await highsPage();
  t.w.ClubLinks = undefined;
  await t.press('hi-who-teams');
  await settle();
  assert.equal(pressed(t.html(), 'hi-who-teams'), 'true');
  assert.match(t.html(), /error-state/);
  assert.doesNotMatch(t.html(), /Loading…/);
  await t.press('hi-venue-home');
  assert.match(t.html(), /error-state/);
  await t.press('hi-who-players');
  assert.equal(cards(t.html()).length, 7);
});

test('teams: a list that cannot be drawn ends in the error box, drawn once', async () => {
  const d = teamFile();
  delete d.all;
  const t = await highsPage({ [TEAMS_URL]: d });
  let draws = 0;
  const draw = t.w.renderTeamHighs;
  t.w.renderTeamHighs = (...a) => { draws++; return draw(...a); };
  await t.press('hi-who-teams');
  await settle();
  assert.match(t.html(), /error-state/);
  assert.equal(pressed(t.html(), 'hi-who-teams'), 'true');
  assert.equal(draws, 2);   // the one that failed, and the error box
  await t.press('hi-who-players');
  assert.equal(cards(t.html()).length, 7);
});

test('teams: a file that arrives after the reader has left the tab does not bring it back; focus survives its arrival', async () => {
  for (const leave of [true, false]) {
    const t = await highsPage();
    const fetch = t.w.fetch;
    let release;
    t.w.fetch = url => (url.includes('team_highs') ? new Promise(r => { release = () => r(fetch(url)); }) : fetch(url));
    const done = t.press('hi-who-teams');
    assert.match(t.html(), /<p class="hi-loading" role="status">Loading…<\/p>/);
    if (leave) await t.tab('scoring');
    else { t.p.el('hi-who-teams').focused = false; t.w.document.activeElement = { id: 'hi-who-teams' }; }
    release();
    await done;
    await settle();
    assert.equal(/hi-who-teams/.test(t.html()), !leave);
    assert.equal(/Loading…/.test(t.html()), false);
    if (!leave) assert.equal(t.p.el('hi-who-teams').focused, true);
  }
});

test('teams: the focus stays on a category tab when the file arrives', async () => {
  const t = await highsPage();
  const fetch = t.w.fetch;
  let release;
  t.w.fetch = url => (url.includes('team_highs') ? new Promise(r => { release = () => r(fetch(url)); }) : fetch(url));
  const found = [];   // the redrawn tab, as the page looks it up
  t.w.document.querySelector = sel => ({ focus() { found.push(sel); } });
  const done = t.press('hi-who-teams');
  t.w.document.activeElement = { id: '', dataset: { tab: 'scoring' } };
  release();
  await done;
  await settle();
  assert.deepEqual(found, ['.cat-tab[data-tab="scoring"]']);
});

test('the Game Highs and Comebacks tables fit their cards: one column up to 720px, and narrower cells below 360px', () => {
  const html = require('node:fs').readFileSync(require('node:path').join(__dirname, '../../docs/records.html'), 'utf8');
  assert.match(html, /@media \(max-width: 720px\) \{ \.records-grid\.game-grid \{ grid-template-columns: 1fr; \} \}/);
  assert.match(html, /@media \(max-width: 359px\) \{\s*\.hi-table td, \.hi-table thead th, \.cb-table td, \.cb-table thead th \{ padding-left: 4px; padding-right: 4px; \}\s*\}/);
  assert.ok(html.indexOf('(max-width: 359px)') > html.indexOf('padding-left: 8px; padding-right: 8px'));   // the later rule wins
  assert.match(html, /\.finder-all:focus-visible \{ outline-offset: -2px; \}/);   // the card hides what is outside it
});

test('teams: the switches look like the Finder\'s and are tall enough for a thumb', () => {
  const html = require('node:fs').readFileSync(require('node:path').join(__dirname, '../../docs/records.html'), 'utf8');
  assert.match(html, /<script src="club-links\.js"><\/script>/);
  assert.match(html, /<meta name="description" content="[^"]*team[^"]*">/);
  assert.match(html, /\.error-msg, \.hi-loading \{/);
  assert.match(html, /\.hi-switches button\[aria-pressed="true"\] \{/);
  const phone = [...html.matchAll(/@media \(max-width: 640px\) \{([\s\S]*?)\n    \}/g)].map(m => m[1]).join('\n');
  for (const sel of ['.hi-switches button', '.finder-all', '.show-more-btn', '.th-table .p-name a']) {
    assert.match(phone, new RegExp(sel.replace(/\./g, '\\.') + '[^{}]*\\{[^}]*min-height: 44px'), sel);
  }
});

test('a comeback wraps only between "trailed", the score with its dot, and the clock', async () => {
  const w = (await records()).global;
  const d = json('current/comebacks.json');
  const r = { ...d.overall[0], trailing: '18-46', quarter: 2, clock: '03:04' };
  const line = /<span class="p-meta">(trailed .*)<\/span>\s*<\/td>/.exec(w.renderComebacks({ ...d, overall: [r] }))[1];
  assert.equal(line, 'trailed <span>18-46 ·</span> <span>Q2 3:04</span>');
  const html = require('node:fs').readFileSync(require('node:path').join(__dirname, '../../docs/records.html'), 'utf8');
  assert.match(html, /\.cb-table \.val-deficit \.p-meta > span \{ white-space: nowrap; \}/);
});
