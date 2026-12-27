/* Links to the club pages: the helper (club-links.js) and the pages that use it, run with their real scripts and data in a vm
   context with a small stand-in for the document. */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { createClubLinks } = require('../../docs/club-links.js');
const ClubsCore = require('../../docs/clubs-core.js');

const DOCS = path.join(__dirname, '../../docs');
const json = f => JSON.parse(fs.readFileSync(path.join(DOCS, 'data', f), 'utf8'));
const INDEX = { season: 2026, clubs: [{ c: 'OLY', f: 2007, l: 2026 }, { c: 'SIE', f: 2007, l: 2013 }] };
const L = createClubLinks(INDEX);

/* ── The helper ───────────────────────────────────────────────── */

test('url: a club, a season of it, and the same address as the club pages use themselves', () => {
  assert.equal(L.url('OLY'), 'clubs.html?team=OLY');
  assert.equal(L.url('SIE', 2013), 'clubs.html?team=SIE&season=2013');
  assert.equal(L.url('OLY', '2012'), ClubsCore.url('OLY', 2012));
  assert.equal(L.url('OLY'), ClubsCore.url('OLY'));
});

test('url: null for a page that does not exist', () => {
  for (const [t, s] of [['XXX'], [''], [null], [undefined, 2012], ['OLY;SIE', 2012], ['constructor'], ['OLY', 2006], ['SIE', 2014], ['OLY', 2027], ['OLY', NaN], ['OLY', '2012-13']]) {
    assert.equal(L.url(t, s), null, t + ' ' + s);
  }
  assert.equal(createClubLinks(null).url('OLY'), null);
  assert.equal(createClubLinks({}).url('OLY'), null);
});

test('link: wraps ready HTML, or gives it back as it is', () => {
  assert.equal(L.link('OLY', 2012, '<b>Olympiacos</b>'), '<a class="club-link" href="clubs.html?team=OLY&amp;season=2012"><b>Olympiacos</b></a>');
  assert.equal(L.link('OLY', 2012, 'x', 'co-link'), '<a class="co-link" href="clubs.html?team=OLY&amp;season=2012">x</a>');
  assert.equal(L.link('OLY', 2006, 'x'), 'x');
});

/* ── Pages ────────────────────────────────────────────────────── */

const SKIP = ['nav.js', 'scroll-hint.js', 'updated-stamp.js'];

function element() {
  const el = {
    innerHTML: '', textContent: '', hidden: false, dataset: {}, clientWidth: 600, attrs: {}, children: [], firstChild: null,
    style: { setProperty() {} }, classList: { add() {}, remove() {}, toggle() {}, contains: () => false },
    setAttribute(k, v) { el.attrs[k] = v; }, getAttribute: k => el.attrs[k], removeAttribute(k) { delete el.attrs[k]; },
    addEventListener() {}, appendChild() {}, insertBefore() {}, append() {}, remove() {}, querySelector: () => element(), querySelectorAll: () => [],
    scrollIntoView() {}, focus() {}, closest: () => null,
  };
  el.nextElementSibling = null;
  return el;
}

/* The page's scripts at `search`. `files`: path under data/ -> replacement, null = the request fails. */
async function open(page, search, files = {}) {
  const html = fs.readFileSync(path.join(DOCS, page + '.html'), 'utf8');
  const els = new Map(), ready = [], errors = [];
  let asked = 0;
  const get = id => { if (!els.has(id)) els.set(id, element()); return els.get(id); };
  const sandbox = {
    document: { title: '', readyState: 'complete', body: element(), documentElement: element(), getElementById: get, createElement: element, querySelector: () => element(), querySelectorAll: () => [],
      addEventListener(type, fn) { if (type === 'DOMContentLoaded') ready.push(fn); } },
    location: { search, hash: '', pathname: '/' + page + '.html' }, history: { replaceState() {}, pushState() {} }, URLSearchParams, URL, innerWidth: 1280, addEventListener() {}, removeEventListener() {},
    setTimeout: (fn, ms) => setTimeout(fn, ms).unref(), setInterval: () => 0, clearInterval() {}, requestAnimationFrame() {},
    getComputedStyle: () => ({ getPropertyValue: () => '' }), matchMedia: () => ({ matches: false, addEventListener() {} }), Plotly: { newPlot: async () => {}, react: async () => {}, purge() {} },
    console: { error: (...a) => errors.push(a), warn() {}, log() {} },
    fetch: async url => {
      const f = url.replace(/^data\//, '');
      asked++;
      const ok = f in files ? files[f] !== null : fs.existsSync(path.join(DOCS, 'data', f));
      return ok ? { ok: true, status: 200, json: async () => (f in files ? files[f] : json(f)) } : { ok: false, status: 404, json: async () => { throw new Error('404'); } };
    },
  };
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  for (const m of html.matchAll(/<script src="([^":]+)"><\/script>/g)) {
    if (!SKIP.includes(m[1])) vm.runInContext(fs.readFileSync(path.join(DOCS, m[1]), 'utf8'), sandbox, { filename: m[1] });
  }
  ready.forEach(fn => fn());
  for (let quiet = 0, n = asked; quiet < 20; n = asked) {
    await new Promise(r => setImmediate(r));
    quiet = asked === n ? quiet + 1 : 0;
  }
  return { el: get, errors, run: code => vm.runInContext(code, sandbox) };
}

const hrefs = html => [...html.matchAll(/href="(clubs\.html[^"]*)"/g)].map(m => m[1].replace(/&amp;/g, '&'));

/* Career rows of made-up seasons, in the real page. */
async function careerTable(seasons, files = {}) {
  const stats = { gp: 1 };
  const player = { name: 'TEST, PLAYER', seasons: seasons.map(s => ({ ...stats, season: s[0] + '-' + String(s[0] + 1).slice(2), season_code: 'E' + s[0], team_code: s[1], team_name: s[2] })), career: stats };
  const p = await open('player', '?code=TST', { 'careers/TST.json': player, ...files });
  assert.deepEqual(p.errors, []);
  return p.el('player-content').innerHTML;
}

test('Careers: each season links its club, a season with two clubs links both', async () => {
  const html = await careerTable([[2016, 'MIL;PAN', 'Armani Olimpia Milan / Panathinaikos AKTOR Athens'], [2012, 'BAS;MIL', 'Baskonia Vitoria-Gasteiz;Armani Olimpia Milan'],
    [2010, 'PAN/OLY', 'Panathinaikos;Olympiacos'], [2009, 'ORL', 'Orleans <b>']]);
  assert.deepEqual(hrefs(html), ['clubs.html?team=MIL&season=2016', 'clubs.html?team=PAN&season=2016', 'clubs.html?team=BAS&season=2012', 'clubs.html?team=MIL&season=2012',
    'clubs.html?team=PAN&season=2010', 'clubs.html?team=OLY&season=2010', 'clubs.html?team=ORL&season=2009']);
  assert.match(html, /team=MIL&amp;season=2016">Armani Olimpia Milan<\/a>/);
  assert.match(html, /team=PAN&amp;season=2016">Panathinaikos AKTOR Athens<\/a>/);
  assert.match(html, /season=2009">Orleans &lt;b&gt;<\/a>/);
});

test('Careers: no link to a page that does not exist, the name stays', async () => {
  const html = await careerTable([[2016, 'ORL', 'Orleans'], [2005, 'OLY', 'Olympiacos'], [2012, 'XXX', 'Unknown Club'], [2012, 'XXX;OLY', 'Unknown Club;Olympiacos'], [2012, null, null]]);
  assert.deepEqual(hrefs(html), ['clubs.html?team=OLY&season=2012']);
  assert.match(html, /<td>Orleans<\/td>/);
  assert.equal(html.match(/Unknown Club/g).length, 2);
  assert.doesNotMatch(html, /null|undefined/);
  const names = await careerTable([[2012, 'OLY;PAN', 'One name for two']]);   // names that cannot be matched to the codes
  assert.match(names, /team=OLY&amp;season=2012">Olympiacos<\/a>/);
  assert.match(names, /team=PAN&amp;season=2012">Panathinaikos<\/a>/);
});

test('Careers: the table is complete without the club index', async () => {
  const html = await careerTable([[2012, 'BAS;MIL', 'Baskonia;Milan']], { 'clubs/index.json': null });
  assert.deepEqual(hrefs(html), []);
  assert.match(html, /Baskonia/);
  assert.match(html, /Milan/);
});

test('Coaches: the season table links each team-season', async () => {
  const coach = json('coaches/001869.json');
  const p = await open('coaches', '?code=001869');
  assert.deepEqual(hrefs(p.el('co-body').innerHTML), coach.seasons.map(s => 'clubs.html?team=' + s.team + '&season=' + s.season));
  assert.deepEqual(p.errors, []);
  const none = await open('coaches', '?code=001869', { 'clubs/index.json': null });
  assert.deepEqual(hrefs(none.el('co-body').innerHTML), []);
  assert.match(none.el('co-body').innerHTML, /Season by season[\s\S]*Olympiacos/);
});

test('Series: team names of one series link the team-seasons; the list keeps its own links', async () => {
  const p = await open('series', '?season=2012&id=final');
  const e = json('series/2012.json').series.final;
  const want = [e.high_seed.team, e.low_seed.team].map(t => 'clubs.html?team=' + t + '&season=2012');
  assert.deepEqual(hrefs(p.el('series-hero').innerHTML), want);
  assert.deepEqual(hrefs(p.el('series-players').innerHTML), want);
  assert.deepEqual(p.errors, []);
  const list = await open('series', '?season=2012');
  assert.deepEqual(hrefs(list.el('series-root').innerHTML), []);   // each card is one link, to its series
  const none = await open('series', '?season=2012&id=final', { 'clubs/index.json': null });
  assert.deepEqual(hrefs(none.el('series-hero').innerHTML), []);
  assert.match(none.el('series-hero').innerHTML, /Olympiacos/);
});

test('Series: a season with a dashboard links that season, not the current one', async () => {
  const p = await open('series', '?season=2025&id=final');
  assert.equal(hrefs(p.el('series-hero').innerHTML).length, 2);
  assert.ok(hrefs(p.el('series-hero').innerHTML).every(h => h.endsWith('&season=2025')));
});

test('Team page: the header links the club, and has no link without a club page', async () => {
  const team = json('current/dashboard.json').teams[1].team;
  const p = await open('team', '?team=' + team);
  assert.equal(p.el('dd-club').hidden, false);
  assert.equal(p.el('dd-club').attrs.href, 'clubs.html?team=' + team);
  const index = json('clubs/index.json');
  for (const f of [null, { ...index, clubs: index.clubs.filter(c => c.c !== team) }]) {
    assert.equal((await open('team', '?team=' + team, { 'clubs/index.json': f })).el('dd-club').hidden, true);
  }
});
