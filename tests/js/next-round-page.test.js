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
const load = (search, files, hash) => open(SPEC, search || '', files, hash ? { location: { search: '', hash, pathname: '/next-round.html' } } : {});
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
  assert.equal((history.innerHTML.match(/<li>/g) || []).length, 3);
  assert.doesNotMatch(history.innerHTML, /\{[tp]:/);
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
  assert.match(waiting.body, /after the next update/);
  assert.equal(waiting.el('nr-sub').textContent, 'What each game of the next round is worth, and what to expect.');
});

test('old dates: the line at the top', async () => {
  const old = { ...OPEN, games: OPEN.games.map(g => ({ ...g, date: '2020-01-01' })) };
  const page = await load('', { [FILE]: old });
  assert.match(page.body, /^<p class="nr-stale"/);
});

test('a hash scrolls to its card, again once the history is in', async () => {
  const page = await load('', { [FILE]: OPEN }, '#PAR-ZAL');
  assert.equal(page.el('PAR-ZAL').scrolls.length, 2);
  assert.equal(page.el('MAD-DUB') && page.el('MAD-DUB').scrolls, undefined);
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
const dash = results => ({ oracle: { round: 20 }, teams: [{ team: 'PAR', round_results: results }] });
const game = { Local: 'PAR', Road: 'ZAL', Round: 20 };

test('a forecast card links to its preview until the game is played', () => {
  assert.equal(previewHref(dash([]), game), 'next-round.html#PAR-ZAL');
  assert.equal(previewHref(dash([{ round: 19, opp: 'ZAL', home: true }]), game), 'next-round.html#PAR-ZAL');
  assert.equal(previewHref(dash([{ round: 20, opp: 'ZAL', home: true }]), game), null);
  assert.equal(previewHref(dash([{ round: 20, opp: 'ZAL', home: true }]), { Local: 'PAR', Road: 'ZAL' }), null);
});

test('the Season Hub and Head-to-Head use it', async () => {
  const dashboard = json('current/dashboard.json');
  const preds = dashboard.oracle.predictions.slice(0, 2);
  const played = preds[1];
  const teams = dashboard.teams.map(t => (t.team === played.Local
    ? { ...t, round_results: [...t.round_results, { round: played.Round, opp: played.Road, home: true, result: 'W' }] } : t));
  const changed = { ...dashboard, teams, oracle: { ...dashboard.oracle, predictions: preds } };
  const hub = await open({ page: 'index.html', body: 'oracle-cards', busy: false }, '', { 'current/dashboard.json': changed },
    { addEventListener() {}, Plotly: undefined });
  const hrefs = [...hub.body.matchAll(/href="(next-round\.html[^"]*)"/g)].map(m => m[1]);
  assert.deepEqual(hrefs, preds.length && ['next-round.html#' + preds[0].Local + '-' + preds[0].Road]);

  const h2h = await open({ page: 'h2h.html', body: 'h2h-oracle', busy: false }, '?a=' + preds[0].Road + '&b=' + preds[0].Local, { 'current/dashboard.json': changed });
  if (preds.length) assert.match(h2h.body, new RegExp('href="next-round\\.html#' + preds[0].Local + '-' + preds[0].Road + '">Preview of this game'));
});
