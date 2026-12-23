/* The Clubs page as a whole: its real scripts, in the order of clubs.html, run in a vm context with a small stand-in for the document.
   Files come from docs/ unless a test replaces them. No number of the current season is pinned. */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const DOCS = path.join(__dirname, '../../docs');
const HTML = fs.readFileSync(path.join(DOCS, 'clubs.html'), 'utf8');
const SKIP = ['nav.js', 'scroll-hint.js', 'updated-stamp.js'];   // they draw outside the page's own part
const SCRIPTS = [...HTML.matchAll(/<script src="([^"]+)"><\/script>/g)].map(m => m[1]).filter(s => !SKIP.includes(s));
const json = f => JSON.parse(fs.readFileSync(path.join(DOCS, 'data', f), 'utf8'));

function element() {
  const parts = new Map();   // '.name' -> element, for the classes written into innerHTML
  const el = {
    innerHTML: '', textContent: '', hidden: false, dataset: {}, clientWidth: 0, attrs: {}, listeners: {},
    style: { setProperty(k, v) { el.style[k] = v; } },
    setAttribute(k, v) { el.attrs[k] = v; }, removeAttribute(k) { delete el.attrs[k]; },
    addEventListener(t, fn) { (el.listeners[t] || (el.listeners[t] = [])).push(fn); },
    querySelector(sel) {
      if (!new RegExp('class="(?:[^"]* )?' + sel.slice(1) + '[ "]').test(el.innerHTML)) return null;
      if (!parts.has(sel)) parts.set(sel, element());
      return parts.get(sel);
    },
    querySelectorAll: () => [], scrollIntoView() {}, focus() {},
  };
  return el;
}

/* Loads the page at `search` and waits until it stops asking for files. `files`: path under data/ -> replacement, or null for a failed request. */
async function open(search, files = {}) {
  const els = new Map(), asked = [], errors = [];
  const get = id => {   // an element exists once its tag is in clubs.html or in something the page wrote
    if (els.has(id)) return els.get(id);
    const tag = [HTML, ...[...els.values()].map(e => e.innerHTML)].map(h => new RegExp('<[^>]* id="' + id + '"[^>]*>([^<]*)').exec(h)).find(Boolean);
    if (!tag) return null;
    els.set(id, Object.assign(element(), { hidden: / hidden[ >]/.test(tag[0]), textContent: tag[1] }));
    return els.get(id);
  };
  get('cl-body').attrs['aria-busy'] = 'true';
  const page = element();
  const document = {
    title: '', readyState: 'complete', body: element(), getElementById: get, querySelector: s => (s === '.cl-page' ? page : get('cl-body').querySelector(s)),
    querySelectorAll: () => [], addEventListener() {},
  };
  const sandbox = {
    document, location: { search, hash: '' }, URLSearchParams, innerWidth: 1280, addEventListener() {},
    setTimeout: (fn, ms) => setTimeout(fn, ms).unref(),
    console: { error: (...a) => errors.push(a), warn() {}, log() {} },
    fetch: async url => {
      const f = url.replace(/^data\//, '');
      asked.push(f);
      if (f in files) return files[f] === null ? { ok: false, status: 404 } : { ok: true, json: async () => files[f] };
      return fs.existsSync(path.join(DOCS, 'data', f)) ? { ok: true, json: async () => json(f) } : { ok: false, status: 404 };
    },
  };
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  for (const s of SCRIPTS) vm.runInContext(fs.readFileSync(path.join(DOCS, s), 'utf8'), sandbox, { filename: s });
  for (let quiet = 0, n = asked.length; quiet < 5; n = asked.length) {
    await new Promise(r => setImmediate(r));
    quiet = asked.length === n && get('cl-body').attrs['aria-busy'] === undefined ? quiet + 1 : 0;
  }
  const text = id => (get(id) ? get(id).textContent : null);
  return { body: get('cl-body').innerHTML, el: get, title: text('cl-title'), sub: text('cl-sub'), docTitle: document.title, asked, errors };
}

const heads = html => [...html.matchAll(/<h2 id="([^"]+)"/g)].map(m => m[1]);
/* The card with this heading id, up to the next card. */
const cardOf = (html, id) => (html.split(/(?=<section )/).find(s => s.includes('<h2 id="' + id + '"')) || '');

/* ── Addresses ────────────────────────────────────────────────── */

test('no team: the list of all clubs', async () => {
  const p = await open('');
  assert.equal(p.title, 'Clubs');
  assert.deepEqual(heads(p.body), ['cl-list-h']);
  assert.match(p.body, new RegExp('All ' + json('clubs/index.json').clubs.length + ' clubs'));
  assert.match(p.el('cl-list').innerHTML, /clubs\.html\?team=OLY"/);
});

test('an unknown club: a message with a way back, and no request for its file', async () => {
  for (const q of ['?team=XXX', '?team=%3Cb%3E', '?team=XXX&season=2012']) {
    const p = await open(q);
    assert.equal(p.title, 'Club not found', q);
    assert.match(p.body, /We don’t have this club[\s\S]*href="clubs\.html"/);
    assert.deepEqual(p.asked.filter(f => /^clubs\/(?!index)/.test(f)), []);
    assert.deepEqual(p.errors, []);
  }
});

test('a mistyped season or one the club did not play: a message with a way back, and no request for its file', async () => {
  for (const q of ['?team=OLY&season=2012-13', '?team=OLY&season=1999', '?team=ORL&season=2012']) {
    const p = await open(q);
    assert.equal(p.sub, 'Season not found', q);
    assert.match(p.body, /We don’t have this season/);
    assert.match(p.body, new RegExp('href="clubs\\.html\\?team=' + q.slice(6, 9) + '"'));
    assert.deepEqual(p.asked.filter(f => /^clubs\/[A-Z]+\//.test(f)), []);
    assert.deepEqual(p.errors, []);
  }
});

test('a lower-case team opens the club, with a season its season page', async () => {
  const club = await open('?team=oly');
  assert.equal(club.title, 'Olympiacos');
  assert.ok(heads(club.body).includes('cl-seasons-h'));
  const season = await open('?team=oly&season=2012');
  assert.equal(season.title, 'Olympiacos 2012-13');
  assert.equal(season.docTitle, 'Olympiacos 2012-13 — Euroleague Analytics');
  assert.ok(!heads(season.body).includes('cl-seasons-h'));
});

test('a file that does not load shows the load error', async () => {
  for (const [q, f] of [['', 'clubs/index.json'], ['?team=OLY', 'clubs/OLY.json']]) {
    const p = await open(q, { [f]: null });
    assert.match(p.body, /Couldn&#39;t load the data/, q);
    assert.equal(p.errors.length, 1);
  }
});

/* ── Club page ────────────────────────────────────────────────── */

test('a one-season club: no best seasons, no chart, no empty card', async () => {
  const p = await open('?team=ORL');
  assert.deepEqual(heads(p.body).filter(h => h === 'cl-best-h'), []);
  assert.doesNotMatch(p.body, /id="cl-chart"|class="cl-legend"|class="cl-best"/);
  assert.match(cardOf(p.body, 'cl-seasons-h'), /clubs\.html\?team=ORL&amp;season=2009/);
  for (const id of heads(p.body)) {
    if (id !== 'cl-leaders-h') assert.match(cardOf(p.body, id), /<(td|li)[ >]/, id);
  }
  assert.match(p.el('cl-leaders').innerHTML, /<td/);
  const big = await open('?team=OLY');   // the same checks do find them on a big club's page
  assert.ok(heads(big.body).includes('cl-best-h'));
  assert.match(big.body, /id="cl-chart"/);
});

test('season table: all coaches, and for phones the main one with how many more', async () => {
  const p = await open('?team=PAN');
  const r = json('clubs/PAN.json').seasons.find(s => s.season === 2022);
  const tr = cardOf(p.body, 'cl-seasons-h').split('<tr>').find(t => t.includes('season=2022'));
  for (const c of r.coaches) assert.ok(tr.includes('coaches.html?code=' + c.code), c.name);
  assert.match(tr, /class="cl-names cl-coach-all"[\s\S]*class="cl-coach-main"[\s\S]*and 1\u00a0more<\/span>/);
  const one = cardOf(p.body, 'cl-seasons-h').split('<tr>').find(t => t.includes('season=2010"'));
  assert.doesNotMatch(one, /cl-coach-main/);
});

test('club records print the score only where the value is not the score', async () => {
  const p = await open('?team=OLY'), rec = json('clubs/OLY.json').records;
  const li = cardOf(p.body, 'cl-records-h').split('<li>');
  const of = label => li.find(x => x.includes('>' + label + '<'));
  assert.match(of('Most points'), new RegExp('>' + rec.most_points.score.join('–') + ' vs '));
  assert.match(of('Biggest win'), />vs /);
});
