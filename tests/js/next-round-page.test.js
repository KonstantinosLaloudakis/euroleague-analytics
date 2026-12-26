const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { DOCS, json, open } = require('./page-harness.js');

const SPEC = { page: 'next-round.html', body: 'nr-body' };
const FILE = 'current/next_round.json';
const NOTES = 'current/rivalry_notes.json';
const data = json(FILE);
const load = (search, files, hash, extra) => open(SPEC, search || '', { [NOTES]: FIXED_NOTES, ...files },
  Object.assign(hash ? { location: { search: '', hash, pathname: '/next-round.html' } } : {}, extra));
const fact = text => ({ fresh: false, text, type: 'series' });
const FIXED_NOTES = { since: '2007-08', players: {}, pairs: { 'PAR-ZAL': { facts: ['one', 'two', 'three', 'four'].map(n => fact('{t:ZAL} fact ' + n + '.')) } } };
const ids = body => [...body.matchAll(/<section class="cl-card nr-card" id="([^"]+)"/g)].map(m => m[1]);

/* The real file may be of a finished season; these tests need an open round. */
const OPEN = { season: 2026, round: 20, status: 'open', league: { threes: 42, pace: 75.4 }, games: [
  { h: 'MAD', a: 'DUB', date: '2099-12-29', time: '21:00', gc: 195, p: 70.3, m: 5.49, style: {}, out: [{ t: 'DUB', c: '012606', n: 'WRIGHT IV, MCKINLEY', k: 3 }],
    stakes: { h: { k: 6, now: 44.5, win: 52.11, loss: 27.14 }, a: { k: 6, now: 67.4, win: 82.89, loss: 59.89 } } },
  { h: 'PAR', a: 'ZAL', date: '2099-12-29', time: '20:45', gc: 194, p: 64.4, m: 3.77, style: {}, out: [], stakes: { h: null, a: null } },
] };

test('the real file: a card per game in the file’s order, and no errors', async () => {
  const page = await load();
  assert.deepEqual(ids(page.body), data.status === 'open' ? data.games.map(g => g.h + '-' + g.a) : []);
  assert.deepEqual(page.errors, []);
  assert.equal(page.el('nr-body').attrs['aria-busy'], undefined);
});

test('an open round: round in the subtitle, links, history filled in', async () => {
  const page = await load('', { [FILE]: OPEN });
  assert.equal(page.el('nr-sub').textContent, 'What each game of round 20 is worth, and what to expect.');
  assert.match(page.body, /href="clubs\.html\?team=PAR&amp;season=2026"/);
  assert.match(page.body, /href="player\.html\?code=012606">McKinley Wright IV<\/a>/);
  const history = page.el('nr-history-PAR-ZAL');
  assert.equal(history.hidden, false);
  assert.deepEqual([...history.innerHTML.matchAll(/<li>([^<]*)<\/li>/g)].map(m => m[1]), ['one', 'two', 'three'].map(n => 'Zalgiris fact ' + n + '.'));
  assert.deepEqual(page.errors, []);
});

test('without the rivalry notes, or for a pair without any, the page reads the same', async () => {
  const [with_, without, none] = await Promise.all([load('', { [FILE]: OPEN }), load('', { [FILE]: OPEN, [NOTES]: null }),
    load('', { [FILE]: OPEN, [NOTES]: { pairs: {}, players: {} } })]);
  for (const page of [without, none]) {
    assert.equal(page.body, with_.body);
    assert.equal(page.el('nr-history-PAR-ZAL').hidden, true);
    assert.equal(page.el('nr-history-PAR-ZAL').innerHTML, '');
    assert.deepEqual(page.errors, []);
  }
});

test('the file missing: the site’s error state', async () => {
  const page = await load('', { [FILE]: null });
  assert.match(page.body, /class="error-state"/);
  assert.equal(page.el('nr-body').attrs['aria-busy'], undefined);
  assert.equal(page.asked.includes(NOTES), false);
});

test('each status', async () => {
  const over = await load('', { [FILE]: { ...OPEN, round: null, status: 'over', games: [] } });
  assert.match(over.body, /The regular season is over\./);
  const waiting = await load('', { [FILE]: { ...OPEN, round: null, status: 'waiting', games: [] } });
  assert.match(waiting.body, /once there is a forecast for them/);
  assert.equal(waiting.el('nr-sub').textContent, 'What each game of the next round is worth, and what to expect.');
});

test('old dates: the line at the top', async () => {
  const old = { ...OPEN, games: OPEN.games.map(g => ({ ...g, date: '2020-01-01' })) };
  const page = await load('', { [FILE]: old });
  assert.match(page.body, /^<p class="nr-stale"/);
});

test('a hash scrolls to its card, again once the history is in, and focuses it', async () => {
  const page = await load('', { [FILE]: OPEN }, '#PAR-ZAL');
  assert.equal(page.el('PAR-ZAL').scrolls.length, 2);
  assert.equal(page.el('PAR-ZAL').attrs.tabindex, '-1');
  assert.equal(page.el('PAR-ZAL').focused, true);
  assert.equal(page.el('MAD-DUB') && page.el('MAD-DUB').scrolls, undefined);
});

test('a reader who has moved is left where they are', async () => {
  const page = await load('', { [FILE]: OPEN }, '#PAR-ZAL', { addEventListener: (type, fn) => { if (type === 'wheel') fn(); } });
  assert.equal(page.el('PAR-ZAL').scrolls, undefined);
  assert.equal(page.el('PAR-ZAL').focused, undefined);
});

test('an unknown hash (a game of another round) leaves the page at the top', async () => {
  const page = await load('', { [FILE]: OPEN }, '#AAA-BBB');
  assert.equal(page.el('PAR-ZAL').scrolls, undefined);
  assert.deepEqual(page.errors, []);
  assert.equal(ids(page.body).length, 2);
});

/* ── Links to the page ── */

function script(file, names, globals) {
  const sandbox = Object.assign({ console: { error() {}, log() {}, warn() {} } }, globals);
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(fs.readFileSync(path.join(DOCS, file), 'utf8') + ';this.out = {' + names + '};', sandbox);
  return sandbox.out;
}

const { previewHref } = script('constants.js', 'previewHref', { document: { addEventListener() {} } });
const team = (code, more) => Object.assign({
  team: code, name: code, wins: 10, losses: 9, win_pct: 52.6, adj_net: 1, adj_off: 85, adj_def: 84, elo: 1500, sos: 50, remaining: 19,
  top4_pct: 20, top6_pct: 40, top10_pct: 60, avg_wins: 20, current_wins: 10, last5: ['W', 'L'], home_record: { W: 5, L: 4 },
  away_record: { W: 5, L: 5 }, round_results: [], position: 1, rank_history: [1], record_history: [[1, 0]],
  clinched: {}, eliminated: {}, remaining_opponents: [], win_distribution: {}, seed_distribution: {},
}, more);
const pred = (h, a) => ({ Round: 20, Local: h, Road: a, HomeWinProb: 60, Margin: 3, Winner: h, Conf: 60 });
const fixed = (more, teamMore) => Object.assign({
  round: 19, season: 2026, regular_season_complete: false,
  teams: ['PAR', 'ZAL', 'OLY', 'BAR'].map(c => team(c, teamMore && teamMore[c])),
  oracle: { round: 20, predictions: [pred('PAR', 'ZAL'), pred('OLY', 'BAR')] },
}, more);
const playedOlyBar = { OLY: { round_results: [{ round: 20, opp: 'BAR', home: true, result: 'W' }] } };

test('a forecast card links to its preview until the game is played', () => {
  const at = results => previewHref(fixed({}, { PAR: { round_results: results } }), pred('PAR', 'ZAL'));
  assert.equal(at([]), 'next-round.html#PAR-ZAL');
  assert.equal(at([{ round: 19, opp: 'ZAL', home: true }]), 'next-round.html#PAR-ZAL');
  assert.equal(at([{ round: 20, opp: 'ZAL', home: true }]), null);
});

test('no preview once the regular season is over, or for a club nobody knows', () => {
  assert.equal(previewHref(fixed({ regular_season_complete: true }), pred('PAR', 'ZAL')), null);
  const done = fixed({ regular_season_complete: undefined });
  done.teams.forEach(t => { t.remaining = 0; });
  assert.equal(previewHref(done, pred('PAR', 'ZAL')), null);
  assert.equal(previewHref(fixed(), pred('UNKNOWN', 'UNKNOWN')), null);
  assert.equal(previewHref(fixed(), pred('PAR', 'UNKNOWN')), null);
  const archived = json('archive/2025/dashboard.json');   // its play-in forecasts, as round 39
  assert.ok(archived.oracle.predictions.length);
  assert.deepEqual(archived.oracle.predictions.map(p => previewHref(archived, p)), archived.oracle.predictions.map(() => null));
});

test('the Season Hub and Head-to-Head use it', async () => {
  const files = { 'current/dashboard.json': fixed({}, playedOlyBar), 'current/oracle_backtest_predictions.json': [],
    'current/highlights.json': {}, [NOTES]: FIXED_NOTES };
  const hub = await open({ page: 'index.html', body: 'oracle-cards', busy: false }, '', files, { addEventListener() {}, Plotly: undefined });
  assert.deepEqual([...hub.body.matchAll(/href="(next-round\.html[^"]*)"/g)].map(m => m[1]), ['next-round.html#PAR-ZAL']);
  const h2h = (a, b) => open({ page: 'h2h.html', body: 'h2h-oracle', busy: false }, '?a=' + a + '&b=' + b, files);
  assert.match((await h2h('ZAL', 'PAR')).body, /href="next-round\.html#PAR-ZAL">Preview of this game/);
  const played = await h2h('OLY', 'BAR');
  assert.match(played.body, /Round 20 Prediction/);
  assert.doesNotMatch(played.body, /next-round/);
});
