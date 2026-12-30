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

test('the Game Highs tables give up cell padding up to 900px, so that the unbroken pairs fit their card', async () => {
  const w = (await records()).global;
  assert.equal((w.renderHighs(file(KEYS)).match(/<table class="lb-table gr-table hi-table">/g) || []).length, 7);
  const html = require('node:fs').readFileSync(require('node:path').join(__dirname, '../../docs/records.html'), 'utf8');
  assert.match(html, /@media \(max-width: 900px\) \{\s*\.hi-table td, \.hi-table thead th \{ padding-left: 8px; padding-right: 8px; \}\s*\}/);
});

test('the text above the cards', async () => {
  const w = (await records()).global;
  for (const d of [file(KEYS), json('current/game_highs.json')]) {
    const text = /<span class="filter-legend">(.*?)<\/span>/.exec(w.renderHighs(d))[1].replace(/&nbsp;/g, ' ').replace(/ +/g, ' ');
    assert.equal(text, `Single-game bests from the official box scores · ${d.games_scanned.toLocaleString()} games since ${seasonLabel(d.seasons[0])} · click a game for its replay (from 2007-08)`);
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
