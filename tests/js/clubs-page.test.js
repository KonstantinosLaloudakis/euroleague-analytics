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
  assert.equal(season.docTitle, 'Olympiacos 2012-13 — EuroLeague Analytics');
  assert.ok(!heads(season.body).includes('cl-seasons-h'));
});

test('a file that does not load shows the load error', async () => {
  for (const [q, f] of [['', 'clubs/index.json'], ['?team=OLY', 'clubs/OLY.json'], ['?team=OLY&season=2012', 'clubs/OLY/2012.json']]) {
    const p = await open(q, { [f]: null });
    assert.match(p.body, /Couldn&#39;t load the data/, q);
    assert.equal(p.errors.length, 1);
    assert.equal(/class="cl-back" href="clubs\.html\?team=OLY">&larr; Olympiacos</.test(p.body), q.includes('season'), q);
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

test('games without a known coach are explained on the club and the season page, only there', async () => {
  const note = 'The coach of 1 of the club’s 14 games is not known, so the coach’s record has fewer games than the club’s.';
  for (const q of ['?team=ROA', '?team=ROA&season=2007']) assert.ok((await open(q)).body.includes(note), q);
  for (const q of ['?team=OLY&season=2012', '?team=CSK&season=2021']) assert.doesNotMatch((await open(q)).body, /not known/, q);
  // a club still playing can have a game without a coach any day, so its total is set here
  const c = json('clubs/OLY.json'), known = c.coaches.reduce((n, x) => n + x.gp, 0);
  c.totals.gp = known;
  assert.doesNotMatch((await open('?team=OLY', { 'clubs/OLY.json': c })).body, /not known/);
  c.totals.gp = known + 2;
  assert.ok((await open('?team=OLY', { 'clubs/OLY.json': c })).body.includes('The coach of 2 of the club’s ' + (known + 2) + ' games is not known'));
});

/* ── Team-season page ─────────────────────────────────────────── */

const SECTIONS = ['cl-roster-h', 'cl-stats-h', 'cl-lineups-h', 'cl-games-h'];

test('team-season: header, sections in order, links', async () => {
  const p = await open('?team=OLY&season=2012');
  const d = json('clubs/OLY/2012.json');
  assert.match(p.el('cl-lineups').innerHTML, /<h2 id="cl-lineups-h"/);
  assert.equal(p.el('cl-lineups').hidden, false);
  const at = ['cl-tiles', 'id="cl-roster-h"', 'id="cl-stats-h"', 'id="cl-rotation"', 'id="cl-lineups"', 'id="cl-games-h"'].map(x => p.body.indexOf(x));
  assert.ok(at.every(i => i >= 0), String(at));
  assert.deepEqual(at.slice().sort((a, b) => a - b), at);
  assert.match(p.body, /Champions/);
  for (const href of ['clubs.html?team=OLY"', 'clubs.html?team=OLY&amp;season=2011"', 'clubs.html?team=OLY&amp;season=2013"', 'coaches.html?code=001869"',
    'series.html?season=2012&amp;id=qf4"', 'series.html?season=2012&amp;id=final"', 'replay.html?season=2012&amp;game=253"', 'clubs.html?team=MAD&amp;season=2012"', 'about.html#clubs"']) {
    assert.ok(p.body.includes('href="' + href), href);
  }
  assert.equal(cardOf(p.body, 'cl-roster-h').split('<tr').length - 2, d.roster.length);
  assert.equal(cardOf(p.body, 'cl-games-h').split('<tr').length - 2, d.games.length);
  assert.doesNotMatch(p.body, /annulled|undefined|NaN|null/);
  assert.equal(p.el('cl-rotation').hidden, false);
  assert.equal(p.el('cl-rotation').querySelector('.rh-season'), null);
  assert.equal(p.el('cl-rotation').querySelector('.rh-extra'), null);
  assert.deepEqual(p.errors, []);
});

test('2021-22: every club has the annulled note on rotation and lineups, and its annulled games struck through', async () => {
  const seasons = json('lineups/2021.json').fiveman.map(l => l.team);
  const clubs = fs.readdirSync(path.join(DOCS, 'data/clubs')).filter(c => fs.existsSync(path.join(DOCS, 'data/clubs', c, '2021.json')));
  assert.equal(clubs.length, 18);
  for (const c of clubs) {
    const p = await open('?team=' + c + '&season=2021');
    assert.equal(p.el('cl-rotation').hidden, false, c);
    assert.equal(p.el('cl-rotation').querySelector('.rh-extra').textContent, 'Includes games that were later annulled.', c);
    if (seasons.includes(c)) assert.match(p.el('cl-lineups').innerHTML, /Includes games that were later annulled\./, c);
    else assert.equal(p.el('cl-lineups').hidden, true, c);
    const games = cardOf(p.body, 'cl-games-h'), d = json('clubs/' + c + '/2021.json');
    assert.equal((games.match(/<small>Annulled<\/small>/g) || []).length, d.games.filter(g => g.void).length, c);
    assert.equal((games.match(/class="void"/g) || []).length, d.games.filter(g => g.void).length, c);
    assert.match(games, /<s>\d+–\d+<\/s>/);
    assert.match(cardOf(p.body, 'cl-roster-h'), /annulled/, c);   // player totals keep those games
  }
});

test('season page: the rotation card has a heading of the same level as its neighbours, the roster says how it is ordered', async () => {
  const p = await open('?team=OLY&season=2012');
  assert.match(p.el('cl-rotation').innerHTML, /<h2>Rotation<\/h2>/);
  assert.match(cardOf(p.body, 'cl-roster-h'), /Averages per game, most total minutes first\./);
});

test('an expelled club: said in the head and the notes, no rank anywhere', async () => {
  const p = await open('?team=CSK&season=2021');
  assert.match(p.body, /Expelled, results annulled/);
  assert.match(p.body, /The league expelled CSKA Moscow/);
  assert.doesNotMatch(p.body, /\d(st|nd|rd|th) of |best of |of null/);
  assert.doesNotMatch(p.body, /Next season/);
});

test('a penalty is explained next to the record', async () => {
  const p = await open('?team=PAN&season=2022');
  assert.match(p.body, /took two wins off Panathinaikos/);
  assert.ok(p.body.indexOf('took two wins off') < p.body.indexOf('cl-roster-h'));
});

test('a player who also played for another club: impact marked as a season total', async () => {
  const p = await open('?team=ZAL&season=2023');
  const shared = json('clubs/ZAL/2023.json').roster.filter(r => r.shared && r.impact != null);
  assert.ok(shared.length);
  const roster = cardOf(p.body, 'cl-roster-h');
  assert.equal((roster.match(/<small>season total<\/small>/g) || []).length, shared.length * 2);
  assert.match(roster, /also played for another club/);
  const d = json('clubs/ZAL/2023.json');
  d.roster.forEach(r => { r.shared = false; });
  const none = await open('?team=ZAL&season=2023', { 'clubs/ZAL/2023.json': d });
  assert.doesNotMatch(none.body, /season total|also played for another club/);
});

test('no lineups, or lineups or rotation that fail to load: only that card is missing', async () => {
  const at = '?team=OLY&season=2012';
  const cases = [
    [{ 'lineups/2012.json': null }, 'cl-lineups'], [{ 'lineups/2012.json': { fiveman: [] } }, 'cl-lineups'], [{ 'lineups/2012.json': {} }, 'cl-lineups'],
    [{ 'rotations/teams/2012.json': null }, 'cl-rotation'], [{ 'rotations/teams/2012.json': { teams: {} } }, 'cl-rotation'], [{ 'rotations/teams/index.json': null }, 'cl-rotation'],
  ];
  for (const [files, id] of cases) {
    const p = await open(at, files), other = id === 'cl-lineups' ? 'cl-rotation' : 'cl-lineups', what = JSON.stringify(files);
    assert.equal(p.el(id).hidden, true, what);
    assert.equal(p.el(other).hidden, false, what);
    assert.ok(heads(p.body).includes('cl-games-h'), what);
    assert.doesNotMatch(p.body, /Couldn&#39;t load/);
    assert.deepEqual(p.errors, [], what);
  }
});

test('names from the data are escaped', async () => {
  const d = json('clubs/OLY/2012.json'), bad = '<img src=x>';
  d.roster[0].name = bad;
  d.row.coaches[0].name = bad;
  d.games[0].opp = bad;
  const l = json('lineups/2012.json');
  l.fiveman.find(x => x.team === 'OLY').players[0] = bad;
  l.fiveman = l.fiveman.filter(x => x.team === 'OLY').slice(0, 1);
  const p = await open('?team=OLY&season=2012', { 'clubs/OLY/2012.json': d, 'lineups/2012.json': l });
  assert.doesNotMatch(p.body + p.el('cl-lineups').innerHTML, /<img src=x>/i);
});

test('one name per player: rotation and lineups use the roster\'s', async () => {
  const cases = [['OLY', 2012, 'MANTZARIS', /Evangelos|E\. Mantzaris/, 'V. Mantzaris'], ['ULK', 2015, 'MUHAMMED', /Dixon/, 'A. Muhammed']];
  for (const [team, season, surname, wrong, short] of cases) {
    const p = await open('?team=' + team + '&season=' + season);
    const man = json('clubs/' + team + '/' + season + '.json').roster.find(r => r.name.startsWith(surname));
    const rot = p.el('cl-rotation').querySelector('.rh-grid').innerHTML, lin = p.el('cl-lineups').innerHTML;
    assert.doesNotMatch(rot + lin, wrong);
    assert.match(rot, new RegExp('player\\.html\\?code=' + man.code + '"'));
    assert.ok(lin.includes('href="player.html?code=' + man.code + '">' + short + '</a>'), short);
  }
});

test('lineups still show without the rotation file; a name that fits nobody stays plain', async () => {
  const p = await open('?team=OLY&season=2012', { 'rotations/teams/2012.json': null });
  assert.equal(p.el('cl-lineups').hidden, false);
  assert.match(p.el('cl-lineups').innerHTML, /player\.html\?code=JUO">V\. Spanoulis<\/a>/);
  assert.match(p.el('cl-lineups').innerHTML, /[ >]E\. Mantzaris[,<]/);
  assert.doesNotMatch(p.el('cl-lineups').innerHTML, />E\. Mantzaris<\/a>/);
});

test('fewer charted games than played: the rotation card says how many, also next to the annulled note', async () => {
  const games = (t, s) => [json('rotations/teams/' + s + '.json').teams[t].games, json('clubs/' + t + '/' + s + '.json').games.length];
  const [n, of] = games('PAR', 2009);
  assert.ok(n < of);
  const par = (await open('?team=PAR&season=2009')).el('cl-rotation');
  assert.match(par.querySelector('.rh-games').textContent, new RegExp('^Covers ' + n + ' of ' + of + ' games\\.'));
  assert.equal(par.querySelector('.rh-extra'), null);

  const file = json('rotations/teams/2021.json');
  const all = (await open('?team=BAR&season=2021')).el('cl-rotation');
  assert.deepEqual(games('BAR', 2021), [39, 39]);   // annulled games are charted too
  assert.equal(all.querySelector('.rh-games'), null);
  file.teams.BAR.games = 38;
  const both = (await open('?team=BAR&season=2021', { 'rotations/teams/2021.json': file })).el('cl-rotation');
  assert.match(both.querySelector('.rh-games').textContent, /^Covers 38 of 39 games\. For the other one, /);
  assert.equal(both.querySelector('.rh-extra').textContent, 'Includes games that were later annulled.');
});

test('the latest season opens for a club that played it', async () => {
  const idx = json('clubs/index.json');   // `season` is the latest with games: `current` is empty between the rollover and the first one
  const p = await open('?team=' + idx.clubs.find(c => c.l === idx.season).c + '&season=' + idx.season);
  assert.deepEqual(heads(p.body), SECTIONS.filter(s => s !== 'cl-lineups-h'));
  assert.doesNotMatch(p.body, /undefined|NaN|null/);
  assert.deepEqual(p.errors, []);
});

test('only a club with a game this season links to its Team page and marks its players', async () => {
  const club = json('clubs/OLY.json'), index = json('clubs/index.json');
  club.active = true;
  club.leaders.gp[0].l = index.season;
  const at = current => open('?team=OLY', { 'clubs/OLY.json': club, 'clubs/index.json': { ...index, current } });
  const now = await at(['OLY']);
  assert.match(now.body, /href="team\.html\?team=OLY">This season/);
  assert.match(now.el('cl-leaders').innerHTML, /Played this season/);
  for (const current of [[], ['PAN']]) {
    const p = await at(current);
    assert.doesNotMatch(p.body, /team\.html\?team=/, String(current));
    assert.doesNotMatch(p.el('cl-leaders').innerHTML, /Played this season/, String(current));
    assert.deepEqual(p.errors, []);
  }
});

