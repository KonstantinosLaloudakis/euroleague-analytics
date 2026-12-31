/* Honours on the Careers, Coaches, Clubs and Seasons pages: the helper (honours.js) and each page as a whole (page-harness.js).
   The winners are made up; the pages' own numbers come from finished seasons. */
const test = require('node:test');
const assert = require('node:assert/strict');
const { createHonours, words } = require('../../docs/honours.js');
const { json, open } = require('./page-harness.js');

const row = (s, a, c, n, t, more) => ({ s, a, c, n, t, ...more });
const INDEX = {
  first: 2004, numbers_from: 2007, not_awarded: [2019], rs_trophy: 2024,
  rows: [   // newest first, then award order, as built
    row(2012, 'mvp', 'JKO', 'DIAMANTIDIS, DIMITRIS', 'OLY'), row(2012, 'first', 'JKO', 'DIAMANTIDIS, DIMITRIS', 'OLY'),
    row(2012, 'coach', 'ADG', 'Same <Code>', 'OLY'),
    row(2011, 'defender', 'JKO', 'DIAMANTIDIS, DIMITRIS', 'PAN'), row(2011, 'rising', 'ADG', 'PLAYER, SAME CODE', 'PAN'),
    row(2004, 'mvp', null, 'Old <Player>', 'Scavolini Pesaro'),
    row(2004, 'defender', 'JKO', 'DIAMANTIDIS, DIMITRIS', 'OLY', { one: true }),
  ],
  titles: { JKO: [[2008, 'PAN'], [2010, 'PAN']], CHAMP: [[2012, 'OLY']] },
  names: { JKO: 'DIAMANTIDIS, DIMITRIS', CHAMP: 'ONLY, CHAMPION' },
  early: ['JKO'],
};
const many = n => ({ ...INDEX, rows: Array.from({ length: n }, (_, i) => row(2020 - i, 'mvp', 'JKO', 'DIAMANTIDIS, DIMITRIS', 'OLY')) });

/* ── The helper ───────────────────────────────────────────────── */

test('words: the count before the name, each season as text, one source and the SuproLeague said', () => {
  const entry = { label: 'Champion', seasons: [2000, 2004], one: [2004], comps: { 2000: 'S' } };
  assert.deepEqual(words(entry), { label: '2\u00d7 Champion', seasons: ['2000-01 SuproLeague', '2004-05 (one source)'] });
  assert.deepEqual(words({ label: 'MVP', seasons: [2012], one: [] }), { label: 'MVP', seasons: ['2012-13'] });
  assert.equal(createHonours(INDEX).words, words);
});

test('chips: the HTML of an entry', () => {
  assert.equal(createHonours(INDEX).chips([{ label: 'Best Defender', seasons: [2004, 2011], one: [2004], url: 'awards.html?award=defender' }]),
    '<li><a class="hon-chip" href="awards.html?award=defender"><b>2\u00d7 Best Defender</b> <small><span>2004-05 (one source)</span>, '
    + '<span>2011-12</span></small></a></li>');
});

test('player: awards grouped, in award order, then titles', () => {
  assert.deepEqual(createHonours(INDEX).player('JKO'), [
    { key: 'mvp', label: 'MVP', seasons: [2012], one: [], url: 'awards.html?award=mvp' },
    { key: 'first', label: 'All-EuroLeague First Team', seasons: [2012], one: [], url: 'awards.html?award=all' },
    { key: 'defender', label: 'Best Defender', seasons: [2004, 2011], one: [2004], url: 'awards.html?award=defender' },
    { key: 'title', label: 'Champion', seasons: [2008, 2010], one: [], url: 'seasons.html' },
  ]);
});

test('player: only titles, an unknown code; player and coach codes are apart', () => {
  const h = createHonours(INDEX);
  assert.deepEqual(h.player('CHAMP'), [{ key: 'title', label: 'Champion', seasons: [2012], one: [], url: 'seasons.html?season=2012' }]);
  for (const code of ['NOBODY', '', null, 'constructor']) {
    assert.deepEqual(h.player(code), [], String(code));
    assert.deepEqual(h.coach(code), [], String(code));
  }
  assert.deepEqual(h.player('ADG').map(x => x.key), ['rising']);
  assert.deepEqual(h.coach('ADG').map(x => [x.key, x.seasons]), [['coach', [2012]]]);
});

test('club, team-season and season: the winners, newest first', () => {
  const h = createHonours(INDEX), short = list => list.map(w => [w.season, w.key, w.code]);
  assert.deepEqual(short(h.club('OLY')), [[2012, 'mvp', 'JKO'], [2012, 'first', 'JKO'], [2012, 'coach', 'ADG'], [2004, 'defender', 'JKO']]);
  assert.deepEqual(short(h.clubSeason('PAN', 2011)), [[2011, 'defender', 'JKO'], [2011, 'rising', 'ADG']]);
  assert.deepEqual(short(h.season(2004)), [[2004, 'mvp', null], [2004, 'defender', 'JKO']]);
  assert.deepEqual(h.club('OLY')[2], { season: 2012, key: 'coach', label: 'Coach of the Year', code: 'ADG', name: 'Same <Code>', club: 'OLY', coach: true, one: false });
  assert.deepEqual([h.club('XXX'), h.clubSeason('OLY', 2011), h.season(2030)], [[], [], []]);
  assert.deepEqual([h.notAwarded(2019), h.notAwarded(2012), h.first()], [true, false, 2004]);
});

test('before the file loads, or without it, there is nothing', () => {
  for (const h of [createHonours(null), createHonours({})]) {
    assert.deepEqual([h.player('JKO'), h.coach('ADG'), h.club('OLY'), h.clubSeason('OLY', 2012), h.season(2012)], [[], [], [], [], []]);
    assert.equal(h.notAwarded(2019), false);
  }
});

test('chips: the count, the seasons, one source in words', () => {
  const h = createHonours(INDEX), text = h.chips(h.player('JKO')).replace(/<[^>]*>/g, '');
  assert.match(text, /^MVP 2012-13/);
  assert.match(text, /2× Best Defender 2004-05 \(one source\), 2011-12/);
  assert.match(text, /2× Champion 2008-09, 2010-11$/);
  assert.equal(h.chips([]), '');
});

test('early: the line under the chips, with the seasons of the file', () => {
  const h = createHonours(INDEX);
  assert.equal(h.early('JKO'), 'Awards since 2004-05, titles since 2007-08');
  assert.equal(createHonours({ ...INDEX, first: 2001, numbers_from: 2003 }).early('JKO'), 'Awards since 2001-02, titles since 2003-04');
  assert.deepEqual([h.early('CHAMP'), h.early('NOBODY'), h.early(null)], ['', '', '']);
  assert.equal(createHonours(null).early('JKO'), '');
});

test('a file without rows counts as no file', () => {
  for (const data of [[], 'x', { titles: INDEX.titles }, { ...INDEX, rows: 'x' }]) {
    const h = createHonours(data);
    assert.deepEqual([h.player('JKO'), h.player('CHAMP'), h.early('JKO'), h.notAwarded(2019)], [[], [], '', false], JSON.stringify(data));
  }
});

/* ── The pages ────────────────────────────────────────────────── */

const FILE = 'awards/index.json';
const textOf = html => html.replace(/&rarr;/g, '→').replace(/<span class="team-badge"[^>]*>[^<]*<\/span>/g, '').replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').replace(/ ,/g, ',').trim();
const newRow = link => ({
  attrs: {}, querySelector: () => link, setAttribute(k, v) { this.attrs[k] = v; }, focus() { this.focused = true; },
});
const clean = html => assert.doesNotMatch(textOf(html), /undefined|NaN|null/);

/* The page with the honours file and without it: the same page, and the honours' own places stay empty and hidden without it. */
async function both(spec, search, slots, index = INDEX, files = {}) {
  const p = await open(spec, search, { ...files, [FILE]: index });
  const bare = await open(spec, search, { ...files, [FILE]: null });
  assert.equal(p.body, bare.body);
  assert.deepEqual([p.errors, bare.errors], [[], []]);
  for (const id of slots) {
    assert.ok(bare.el(id).hidden, id + ' is hidden without the file');
    assert.equal(bare.el(id).innerHTML, '', id);
  }
  return p;
}

const PLAYER = { page: 'player.html', body: 'player-content', busy: false };
const noExtras = code => Object.fromEntries([['players/' + code + '.json', null],
  ...json('careers/' + code + '.json').seasons.map(s => ['percentiles/' + s.season_code.slice(1) + '.json', null])]);

test('Careers: chips in the hero, linked to their tabs and the season pages', async () => {
  const p = await both(PLAYER, '?code=JKO', ['hero-honours', 'hero-since'], INDEX, noExtras('JKO'));
  assert.equal(p.el('hero-since').hidden, false);
  assert.equal(p.el('hero-since').textContent, 'Awards since 2004-05, titles since 2007-08');
  const chips = p.el('hero-honours');
  assert.equal(chips.hidden, false);
  assert.match(textOf(chips.innerHTML), /^MVP 2012-13 All-EuroLeague First Team 2012-13 2× Best Defender .* 2× Champion 2008-09, 2010-11$/);
  for (const href of ['awards.html?award=mvp', 'awards.html?award=all', 'awards.html?award=defender', 'seasons.html']) assert.ok(chips.innerHTML.includes('href="' + href + '"'), href);
  clean(chips.innerHTML);
});

test('Careers, real files: the line for players from before our data, none for a young one', async () => {
  const early = new Set(require('./page-harness.js').json('awards/index.json').early);
  assert.ok(early.size && !early.has('005929') && !early.has('ADI'));     // Navarro's whole career is in the data now
  for (const code of [[...early][0], 'ADI', '005929']) {
    const p = await open(PLAYER, '?code=' + code, noExtras(code));
    assert.equal(p.el('hero-honours').hidden, false, code);
    assert.equal(p.el('hero-since').hidden, !early.has(code), code);
    assert.equal(p.el('hero-since').textContent, early.has(code) ? 'Awards since 2004-05, titles since 1991-92' : '', code);
    assert.deepEqual(p.errors, [], code);
  }
});

test('Careers: a player without honours gets no box', async () => {
  const p = await both(PLAYER, '?code=JKO', ['hero-honours', 'hero-since'], { ...INDEX, rows: [], titles: {} }, noExtras('JKO'));
  assert.ok(p.el('hero-since').hidden);          // in `early` or not, there is nothing to explain
  assert.ok(p.el('hero-honours').hidden);
  assert.equal(p.el('hero-honours').innerHTML, '');
});

const COACH = { page: 'coaches.html', body: 'co-body', title: 'co-title', sub: 'co-sub' };
const coachIndex = code => ({ ...INDEX, rows: [row(2013, 'coach', code, 'X', 'ULK'), row(2012, 'coach', code, 'X', 'ULK')] });
const aCoach = () => json('coaches/index.json').coaches[0].c;

test('Coaches: Coach of the Year in the header card; nothing for other coaches', async () => {
  const code = aCoach();
  const p = await both(COACH, '?code=' + code, ['co-honours'], coachIndex(code));
  assert.equal(p.el('co-honours').hidden, false);
  assert.equal(textOf(p.el('co-honours').innerHTML), '2× Coach of the Year 2012-13, 2013-14');
  assert.ok(p.el('co-honours').innerHTML.includes('href="awards.html?award=coach"'));
  const none = await both(COACH, '?code=' + code, ['co-honours']);
  assert.ok(none.el('co-honours').hidden);
});

const CLUB = { page: 'clubs.html', body: 'cl-body', title: 'cl-title', sub: 'cl-sub' };

test('Clubs: an honours card after the story, names escaped, plain text without a code', async () => {
  const index = { ...INDEX, rows: INDEX.rows.map(r => (r.c === null ? { ...r, t: 'OLY' } : r)) };
  const p = await both(CLUB, '?team=OLY', ['cl-honours'], index);
  const heads = [...p.body.matchAll(/id="(cl-[a-z]+(?:-h)?)"/g)].map(m => m[1]);
  assert.ok(heads.indexOf('cl-story-h') < heads.indexOf('cl-honours') && heads.indexOf('cl-honours') < heads.indexOf('cl-seasons-h'));
  const card = p.el('cl-honours');
  assert.equal(card.hidden, false);
  assert.match(textOf(card.innerHTML), /^Honours .*since 2004-05.* 2012-13 MVP .*2012-13 Coach of the Year Same &lt;Code&gt; .*2004-05 MVP Old &lt;Player&gt;/);
  assert.match(card.innerHTML, /href="coaches\.html\?code=ADG"/);
  assert.match(card.innerHTML, /href="player\.html\?code=JKO"/);
  assert.match(card.innerHTML, /href="awards\.html"/);
  assert.match(textOf(card.innerHTML), /one source.*only Wikipedia/);
  assert.doesNotMatch(card.innerHTML, /<Player>|<Code>|<button/);
  clean(card.innerHTML);
});

test('Clubs: the first 10 honours, then all of them', async () => {
  const p = await open(CLUB, '?team=OLY', { [FILE]: many(12) });
  const card = p.el('cl-honours');
  const rows = () => (card.innerHTML.match(/<tr><td/g) || []).length;
  assert.equal(rows(), 10);
  assert.match(card.innerHTML, /<button[^>]*>Show all 12</);
  card.listeners.click.forEach(fn => fn({ target: { closest: () => ({}) } }));
  assert.equal(rows(), 12);
  assert.doesNotMatch(card.innerHTML, /<button/);
});

test('Clubs: after Show all the focus is on the first new row, on its link or on the row itself', async () => {
  for (const link of [{ focus() { this.focused = true; } }, null]) {
    const p = await open(CLUB, '?team=OLY', { [FILE]: many(12) });
    const card = p.el('cl-honours'), rows = Array.from({ length: 12 }, () => newRow(link));
    card.querySelectorAll = () => rows;
    card.listeners.click.forEach(fn => fn({ target: { closest: () => ({}) } }));
    if (link) assert.deepEqual([link.focused, rows[10].focused, rows[10].attrs], [true, undefined, {}]);
    else assert.deepEqual([rows[10].focused, rows[10].attrs], [true, { tabindex: '-1' }]);
    assert.ok(rows.every((r, i) => i === 10 || !r.focused));
  }
});

test('Clubs: a club without honours has no card', async () => {
  const p = await both(CLUB, '?team=BAR', ['cl-honours']);
  assert.ok(p.el('cl-honours').hidden);
});

test('Clubs: a team-season lists its winners in the facts card', async () => {
  const p = await both(CLUB, '?team=OLY&season=2012', ['cl-awards']);
  const item = p.el('cl-awards');
  assert.equal(item.hidden, false);
  assert.match(textOf(item.innerHTML), /^Awards MVP .*All-EuroLeague First Team .*Coach of the Year Same &lt;Code&gt;$/);
  assert.equal(item.innerHTML.match(/<small>/g).length, 3);   // one line an award, however many won it
  clean(item.innerHTML);
  const none = await both(CLUB, '?team=OLY&season=2013', ['cl-awards']);
  assert.ok(none.el('cl-awards').hidden);
});

const SEASON = { page: 'seasons.html', body: 'sn-body', title: 'sn-title', sub: 'sn-sub' };

test('Seasons: an awards card after the playoffs, with a link to the Awards page', async () => {
  const p = await both(SEASON, '?season=2012', ['sn-awards']);
  const ids = [...p.body.matchAll(/id="(sn-[a-z]+(?:-h)?)"/g)].map(m => m[1]);
  assert.equal(ids[ids.indexOf('sn-playoffs-h') + 1], 'sn-awards');
  const card = p.el('sn-awards');
  assert.equal(card.hidden, false);
  assert.match(textOf(card.innerHTML), /^Awards MVP .*All-EuroLeague First Team .*Coach of the Year Same &lt;Code&gt; .*All winners →$/);
  assert.match(card.innerHTML, /href="awards\.html"/);
  clean(card.innerHTML);
});

test('Seasons: 2019-20 says not awarded; a season without winners has no card', async () => {
  const stopped = await both(SEASON, '?season=2019', ['sn-awards']);
  assert.match(textOf(stopped.el('sn-awards').innerHTML), /^Awards Not awarded: the season was stopped/);
  const none = await both(SEASON, '?season=2013', ['sn-awards']);
  assert.ok(none.el('sn-awards').hidden);
  assert.equal(none.el('sn-awards').innerHTML, '');
});

/* ── A file that is late, broken or partial ───────────────────── */

const PAGES = [
  { spec: PLAYER, search: '?code=JKO', slots: ['hero-honours', 'hero-since'], files: () => noExtras('JKO') },
  { spec: COACH, search: '?code=', slots: ['co-honours'] },
  { spec: CLUB, search: '?team=OLY', slots: ['cl-honours'] },
  { spec: CLUB, search: '?team=OLY&season=2012', slots: ['cl-awards'] },
  { spec: SEASON, search: '?season=2012', slots: ['sn-awards'] },
].map(x => (x.spec === COACH ? { ...x, search: '?code=ADG' } : x));
const settle = async () => { for (let i = 0; i < 10; i++) await new Promise(r => setImmediate(r)); };
/* What `await res.json()` gives: the answer of then(), whenever it comes. */
const answer = then => ({ then });

test('a file that arrives late still fills the pages', async () => {
  for (const { spec, search, slots, files } of PAGES) {
    let arrive;
    const late = new Promise(r => { arrive = r; });
    const code = spec === COACH ? aCoach() : null;
    // every timer of the page fires at once: nothing may give up on the file
    const p = await open(spec, code ? '?code=' + code : search, { ...(files && files()), [FILE]: late }, { setTimeout: fn => setImmediate(fn) });
    assert.ok(p.el(slots[0]).hidden, spec.page);
    arrive(code ? coachIndex(code) : INDEX);
    await settle();
    for (const id of slots) assert.equal(p.el(id).hidden, false, spec.page + search + ' ' + id);
    assert.deepEqual(p.errors, [], spec.page);
  }
});

test('a broken file leaves the pages as without honours', async () => {
  const broken = {
    'bad JSON': answer((ok, fail) => fail(new SyntaxError('bad JSON'))),
    '{}': {},
    'rows missing': { ...INDEX, rows: undefined },
    'rows of nulls': { ...INDEX, rows: [null] },
  };
  for (const { spec, search, slots, files } of PAGES) {
    for (const [what, data] of Object.entries(broken)) {
      const p = await both(spec, search, slots, data, files && files());
      await settle();
      for (const id of slots) assert.ok(p.el(id).hidden && !p.el(id).innerHTML, spec.page + ' ' + what);
      await p.global.Honours.ready;
    }
  }
});

test('a season with only the Top Scorer: the pages show what there is', async () => {
  const index = { ...INDEX, rows: [row(2012, 'scorer', 'JKO', 'DIAMANTIDIS, DIMITRIS', 'OLY')], titles: {}, early: [] };
  const club = await open(CLUB, '?team=OLY&season=2012', { [FILE]: index });
  assert.match(textOf(club.el('cl-awards').innerHTML), /^Awards Top Scorer .*Diamantidis$/);
  const season = await open(SEASON, '?season=2012', { [FILE]: index });
  assert.match(textOf(season.el('sn-awards').innerHTML), /^Awards Top Scorer .*All winners →$/);
  for (const p of [club, season]) assert.deepEqual(p.errors, []);
});
