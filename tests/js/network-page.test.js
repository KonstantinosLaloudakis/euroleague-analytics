// The Playmaking page run as a whole: the season menu, the Where assists land card and the pinned player.
const test = require('node:test');
const assert = require('node:assert/strict');
const { open } = require('./page-harness.js');

const SPEC = { page: 'network.html', body: 'team-grid', busy: false };
const EXTRA = () => ({ matchMedia: () => ({ matches: false, addEventListener() {} }), scrollTo() {} });

const INDEX = { season: 2026, open: true, seasons: [2025, 2026], lasting: { same: [0.47, 218], moved: [0.31, 85] } };
const file = (season, min, teams, players) => ({
  season, min,
  league: { assisted: [50, 10, 25, 15, 0], baskets: [90, 12, 60, 40, 0], worth: [1.554, 1.23, 1.063, 0.911], exp: 1.227, unassisted: 1.111 },
  names: { a: 'ALPHA, ANN', b: 'BRAVO, BOB', c: 'CHARLIE, CAT', x: 'XSS<IMG SRC=X>, AL' },
  teams, players,
});
const club = pairs => ({ players: { a: 4, b: 5, c: 2, x: 1 }, pairs, zones: [10, 1, 3, 4, 0], exp: 1.2 });
const PLAYERS = { a: { t: ['OLY'], zones: [6, 1, 0, 2, 0], exp: 1.31 }, b: { t: ['OLY'], zones: [0, 0, 3, 2, 0], exp: 1.02 } };
const OLD = file(2025, 60, { OLY: club([['a', 'b', 6, 1, 0, 0, 0, 1], ['b', 'a', 0, 0, 3, 2, 0, 3], ['a', 'c', 0, 0, 0, 2, 0, 0]]), BAR: club([['x', 'a', 7, 0, 0, 0, 0, 0]]) }, PLAYERS);
const NOW = file(2026, 30, { BAR: club([['a', 'b', 9, 0, 0, 0, 0, 0]]), PAN: club([['b', 'a', 5, 0, 0, 0, 1, 0]]) }, {});
const FILES = { 'assists/index.json': INDEX, 'assists/2025.json': OLD, 'assists/2026.json': NOW, 'current/highlights.json': { standings_leader: 'PAN' } };

const show = async (search, files, extra) => {
  const p = await open(SPEC, search, Object.assign({}, FILES, files), Object.assign(EXTRA(), extra));
  return p;
};
const ok = p => { assert.deepEqual(p.errors, []); return p; };
const html = (p, id) => p.el(id).innerHTML;
const settle = async () => { for (let i = 0; i < 20; i++) await new Promise(r => setImmediate(r)); };
const fire = async (p, id, type, event) => { for (const fn of p.el(id).listeners[type] || []) fn(event); await settle(); };
const click = (p, id, data) => fire(p, id, 'click', { target: { closest: sel => {
  const key = (/\[data-([a-z]+)\]/.exec(sel) || [])[1];
  return key in data ? { dataset: data } : null;
} } });
const pick = async (p, season) => { p.el('season-select').value = String(season); await fire(p, 'season-select', 'change'); };
const teams = p => [...html(p, 'team-grid').matchAll(/data-team="([A-Z]+)"/g)].map(m => m[1]);

test('without a season the latest one, on the standings leader; the card says so far', async () => {
  const p = ok(await show(''));
  assert.deepEqual(teams(p), ['BAR', 'PAN']);
  assert.match(p.el('chord-title').textContent, /^Panathinaikos/);
  assert.equal(p.el('topical-label').hidden, false);
  assert.match(html(p, 'season-select'), /<option value="2026" selected>2026-27 so far<\/option><option value="2025">2025-26<\/option>/);
  assert.equal(p.el('land-say').textContent, 'In 2026-27 so far, an assisted basket came from a spot worth 1.23 points on average; a basket without an assist, 1.11.');
  assert.deepEqual(p.replaced, []);
});

test('a season with nobody listed says so; the teams and the league tables are there', async () => {
  const p = ok(await show(''));
  assert.match(html(p, 'land-table'), /No player has 30 or more assists yet\./);
  assert.match(html(p, 'combos-table'), /B\. Bravo|A\. Alpha/);
  assert.equal(p.el('combos-title').textContent, 'Top 20 Assist Combos · 2026-27 so far');
  await click(p, 'land-tabs', { tab: 'teams' });
  assert.match(html(p, 'land-table'), /Panathinaikos/);
});

test('a past season: shares, expected points, the league row, players first by expected points', async () => {
  const p = ok(await show('?season=2025'));
  assert.match(p.el('chord-title').textContent, /^FC Barcelona/);
  assert.equal(p.el('topical-label').hidden, true);
  const table = html(p, 'land-table');
  assert.ok(table.indexOf('League') < table.indexOf('Alpha') && table.indexOf('Alpha') < table.indexOf('Bravo'));
  assert.match(table, /<td>67%<\/td><td>11%<\/td><td>0%<\/td><td>22%<\/td><td class="land-exp">1\.31<\/td>/);
  assert.match(p.el('land-worth').textContent, /rim 1\.55 · corner 3 1\.23/);
  assert.match(html(p, 'land-note'), /Listed: players with 60 or more assists\./);
  assert.match(html(p, 'land-note'), /Only passes that led to a basket are counted here: a pass to a missed shot counts nowhere, so this does not measure how well/);
  assert.match(html(p, 'land-note'), /Expected points = what an average player scores with a shot from where the basket was scored, averaged over the assisted baskets\./);
});

test('a column header sorts: high first, again for low first', async () => {
  const p = ok(await show('?season=2025'));
  await click(p, 'land-table', { sort: 'mid' });
  let table = html(p, 'land-table');
  assert.ok(table.indexOf('Bravo') < table.indexOf('Alpha'));
  assert.match(table, /aria-sort="descending"><button type="button" id="sort-mid"/);
  await click(p, 'land-table', { sort: 'mid' });
  table = html(p, 'land-table');
  assert.ok(table.indexOf('Alpha') < table.indexOf('Bravo'));
  assert.match(table, /aria-sort="ascending"/);
});

test('a long list shows 20 players until asked for all', async () => {
  const players = {}, names = {};
  for (let i = 0; i < 25; i++) {
    players['p' + i] = { t: ['OLY'], zones: [1, 0, 0, 0, 0], exp: 1 + i / 100 };
    names['p' + i] = 'PLAYER' + i + ', AL';
  }
  const many = file(2025, 60, OLD.teams, players);
  Object.assign(many.names, names);
  const p = ok(await show('?season=2025', { 'assists/2025.json': many }));
  const rows = () => (html(p, 'land-table').match(/class="land-row"/g) || []).length;
  assert.equal(rows(), 20);
  assert.match(html(p, 'land-table'), />Show all 25 players</);
  await click(p, 'land-table', { more: '' });
  assert.equal(rows(), 25);
});

test('the club is kept over a season change when it played, else the first; the address follows', async () => {
  const p = ok(await show('?season=2025&team=OLY'));
  assert.match(p.el('chord-title').textContent, /^Olympiacos/);
  await pick(p, 2026);
  assert.match(p.el('chord-title').textContent, /^FC Barcelona/);
  assert.equal(p.replaced.at(-1), 'network.html?season=2026&team=OLY');
  await pick(p, 2025);
  assert.match(p.el('chord-title').textContent, /^Olympiacos/);
  await click(p, 'team-grid', { team: 'BAR' });
  assert.equal(p.replaced.at(-1), 'network.html?season=2025&team=BAR');
  await pick(p, 2026);
  assert.match(p.el('chord-title').textContent, /^FC Barcelona/);
});

test('a season or a club that does not exist falls back', async () => {
  const p = ok(await show('?season=1999&team=ZZZ'));
  assert.match(p.el('chord-title').textContent, /^Panathinaikos/);
  assert.equal(p.el('land-say').textContent.slice(0, 10), 'In 2026-27');
});

test('a late answer does not replace the season picked after it', async () => {
  let release;
  const held = new Promise(r => { release = r; });
  const p = ok(await show('', {}, {}));
  const real = p.global.fetch;
  p.global.fetch = async url => (url.endsWith('2025.json') ? (await held, real(url)) : real(url));
  await pick(p, 2025);
  assert.equal(p.el('season-state').textContent, 'Loading…');
  assert.equal(p.el('chord-card').hidden, true);
  assert.equal(p.el('land-card').hidden, true);
  await pick(p, 2026);
  release();
  await settle();
  assert.equal(p.el('land-say').textContent.slice(0, 10), 'In 2026-27');
  assert.match(p.el('chord-title').textContent, /^Panathinaikos/);
  assert.equal(p.el('chord-card').hidden, false);
});

test('a season that fails to load says so and is tried again when picked again', async () => {
  const p = await show('', { 'assists/2025.json': null });
  await pick(p, 2025);
  assert.equal(p.el('season-state').textContent, 'This season couldn’t be loaded.');
  assert.equal(p.el('league-tables').hidden, true);
  await pick(p, 2026);
  assert.equal(p.el('season-state').hidden, true);
  const asked = () => p.asked.filter(f => f === 'assists/2025.json').length;
  await pick(p, 2025);
  assert.equal(asked(), 2);
});

test('a pinned player: where his assists landed, per target and in all, and his own line', async () => {
  const p = ok(await show('?season=2025&team=OLY'));
  p.global.pinPlayer('a');
  const given = html(p, 'pd-given');
  assert.match(given, /Expected points per assisted basket<\/span><span class="pd-stat-value">1\.31</);
  assert.match(given, /6 rim, 1 corner 3, 2 mid-range/);
  assert.match(given, /B\. Bravo<\/span><span class="pd-stat-value">7<\/span>.*6 rim, 1 corner 3/s);
  p.global.pinPlayer('c');
  assert.doesNotMatch(html(p, 'pd-given'), /Expected points/);   // not listed: no line of his own
});

test('names are escaped', async () => {
  const p = ok(await show('?season=2025'));
  assert.doesNotMatch(html(p, 'combos-table') + html(p, 'playmakers-table'), /<img src=x/i);
  assert.match(html(p, 'playmakers-table'), /&lt;img/i);
});

test('the column heads stand in the order of the cells', async () => {
  const p = ok(await show('?season=2025'));
  assert.deepEqual([...html(p, 'land-table').matchAll(/data-sort="([a-z]+)"/g)].map(m => m[1]), ['ast', 'rim', 'corner', 'above', 'mid', 'exp']);
  assert.match(html(p, 'land-table'), />Corner 3<\/button>.*>Other 3<\/button>/s);
});

test('the tooltip says where the assists landed', async () => {
  const p = ok(await show('?season=2025&team=OLY'));
  const svg = p.el('chord-svg');
  const ribbons = svg.appended.flatMap(g => g.appended || []).filter(e => e.attrs.class === 'chord-ribbon');
  const ribbon = ribbons.find(e => e.attrs['data-from'] === 'a' && e.attrs['data-to'] === 'b');
  p.el('chord-tooltip').getBoundingClientRect = () => ({ width: 260, height: 100 });
  ribbon.listeners.mouseenter[0]({ clientX: 100, clientY: 100 });
  assert.match(html(p, 'chord-tooltip'), /<div class="tt-spots">6 rim, 1 corner 3<\/div>/);
});

const rowClick = (p, table, row) => fire(p, table, 'click', { target: { closest: sel => (sel === '[data-row]' ? { dataset: { row: String(row) } } : null) } });
const wait = () => new Promise(r => setTimeout(r, 200));
const timers = { setTimeout: (fn, ms) => setTimeout(fn, ms) };   // the harness's own timers do not keep node running

test('a league table row opens its club with the passer pinned', async () => {
  const p = ok(await show('?season=2025&team=OLY', {}, timers));
  await rowClick(p, 'combos-table', 0);   // Xss (BAR) to Alpha, the most assists
  await wait();
  assert.match(p.el('chord-title').textContent, /^FC Barcelona/);
  assert.equal(p.el('pd-name').textContent.slice(0, 2), 'Al');
  assert.equal(p.el('player-detail').classList.contains('visible'), true);
});

test('no pin when another season is picked before it is due', async () => {
  const same = file(2026, 30, OLD.teams, {});
  const p = ok(await show('?season=2025', { 'assists/2026.json': same }, timers));
  await pick(p, 2026);
  await pick(p, 2025);
  await rowClick(p, 'combos-table', 0);
  await pick(p, 2026);
  await wait();
  assert.equal(p.el('player-detail').classList.contains('visible'), false);
});

test('the expected points of a player with two clubs say they cover all of them', async () => {
  const two = file(2025, 60, OLD.teams, { a: { t: ['BAR', 'OLY'], zones: [6, 1, 0, 2, 0], exp: 1.31 } });
  const p = ok(await show('?season=2025&team=OLY', { 'assists/2025.json': two }));
  p.global.pinPlayer('a');
  assert.match(html(p, 'pd-given'), /Expected points per assisted basket, all his clubs<\/span>/);
});

test('the chosen club chip is announced as pressed', async () => {
  const p = ok(await show('?season=2025&team=OLY'));
  assert.match(html(p, 'team-grid'), /role="button" tabindex="0" aria-pressed="false"/);
  assert.equal(p.el('chip-OLY').attrs['aria-pressed'], 'true');
});

test('without the index there is only the error box', async () => {
  const p = await show('', { 'assists/index.json': null });
  assert.equal(p.el('season-pick').hidden, true);
  assert.equal(p.el('team-card').hidden, true);
  assert.match(html(p, 'load-error'), /load the data/);
});

