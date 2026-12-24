/* Transfers on the Careers, Clubs, Projections and Seasons pages: the helper (moves.js) and each page as a whole
   (page-harness.js). The moves are made up; the pages' own numbers come from finished seasons. */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { createMoves } = require('../../docs/moves.js');
const { DOCS, json, open } = require('./page-harness.js');

const move = (season, side, club, k, code, name, w, via) => [season, side, club, k, code || null, name || null, w || null, via || null];
const PLAYERS = {
  JKO: [
    move(2007, 'in', 'PAN', 'out', null, 'Too Early'),
    move(2008, 'in', 'PAN', 'out', null, 'Outside <Club>'),
    move(2010, 'out', 'PAN', 'el', 'OLY'), move(2010, 'in', 'OLY', 'el', 'PAN'),
    move(2011, 'out', 'OLY', 'el', 'MAD', null, null, [null, 'Phoenix Suns']), move(2011, 'in', 'MAD', 'el', 'OLY', null, 'during', [null, 'Phoenix Suns']),
    move(2012, 'out', 'MAD', 'out', null, 'Bilbao'),
    move(2013, 'in', 'BAR', 'own'),
    move(2014, 'out', 'BAR', 'unknown'),
    move(2015, 'in', 'BAR', 'unknown'),
    move(2016, 'out', 'BAR', 'retired'),
  ],
  SHORT: [move(2012, 'out', 'OLY', 'el', 'MAD')],
};
const row = (c, n, gp, more) => ({ c, n, gp, mpg: 20, pts: 8, reb: 3, pir: 9, k: 'out', f: null, fn: null, via: null, w: null, p: null, d: null, ...more });
const gone = (c, n, gp, more) => ({ c, n, gp, k: 'out', t: null, tn: null, ts: null, via: null, w: null, ...more });
const ENTRY = {
  c: 'OLY',
  in: [row('A', 'ADAMS, AL', 20, { fn: 'Bad <Club> & Co' }), row('B', 'BROWN, BO', 12, { k: 'el', f: 'PAN', w: 'during' }), row('C', 'COLE, CY', 2, { fn: 'Aris' })],
  out: [gone('D', 'DAVIS, DI', 30, { tn: 'Dubai' }), gone('E', 'EVANS, ED', 18, { k: 'retired' }), gone('F', 'FOX, FA', 1, { k: 'unknown' })],
  there: [row('G', 'GREEN, GO', 15, { f: 'OLY' }), row('H', 'HILL, HU', 9, { k: 'unknown' })],
};
const season = clubs => ({ season: 2012, clubs, left: [] });
const INDEX = { season: 2026, seasons: [2026, 2025, 2012], first_projection: 2012, wiki: {}, over: false };
const FILES = { 'transfers/players.json': PLAYERS, 'transfers/2012.json': season([ENTRY]), 'transfers/index.json': INDEX };
const NONE = { 'transfers/players.json': null, 'transfers/2012.json': null, 'transfers/index.json': null };
const BROKEN = [
  { 'transfers/players.json': 'x', 'transfers/2012.json': 'x', 'transfers/index.json': 'x' },
  { 'transfers/players.json': { JKO: 'x' }, 'transfers/2012.json': { clubs: 'x' }, 'transfers/index.json': { seasons: 'x' } },
  { 'transfers/players.json': { JKO: [null, 5, [2012]] }, 'transfers/2012.json': season([{ c: 'OLY', in: 'x' }]), 'transfers/index.json': [] },
  { 'transfers/players.json': [], 'transfers/2012.json': season([{ c: 'OLY', in: [null], out: [], there: [] }]), 'transfers/index.json': null },
];

const textOf = html => html.replace(/&rarr;/g, '→').replace(/<span class="team-badge"[^>]*>[^<]*<\/span>/g, '').replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').replace(/ ([,.:;])/g, '$1').trim();
const clean = html => assert.doesNotMatch(textOf(html), /undefined|NaN|null|\[object/);

/* The helper reads through `files`; a missing name is a failed request. */
const helper = (files = FILES) => {
  const asked = [];
  const moves = createMoves(async url => {
    const f = url.replace(/^data\//, '');
    asked.push(f);
    if (!files[f]) throw new Error('HTTP 404');
    return files[f];
  });
  return { moves, asked };
};

/* ── The helper ───────────────────────────────────────────────── */

test('player: nothing before ready, the rows from 2008 on after it, and nothing is fetched until asked', async () => {
  const { moves, asked } = helper();
  assert.deepEqual(asked, []);
  assert.deepEqual(moves.player('JKO'), []);
  await moves.ready;
  await moves.ready;
  assert.deepEqual(asked, ['transfers/players.json']);
  assert.equal(moves.player('JKO').length, PLAYERS.JKO.length - 1);
  assert.deepEqual([moves.player('NOBODY'), moves.player('constructor'), moves.player(null)], [[], [], []]);
});

test('ready never rejects and a broken file is no file', async () => {
  for (const files of [{}, ...BROKEN]) {
    const { moves } = helper(files);
    await moves.ready;
    assert.deepEqual(moves.lines('JKO'), [], JSON.stringify(files));
    assert.equal(await moves.clubSeason('OLY', 2012), null, JSON.stringify(files));
    assert.equal(await moves.has(2012), false, JSON.stringify(files));
  }
});

test('clubSeason: the club’s entry; null before 2008 without a request, and for a club not in the season', async () => {
  const { moves, asked } = helper();
  assert.equal(await moves.clubSeason('OLY', 2007), null);
  assert.deepEqual(asked, []);
  assert.equal((await moves.clubSeason('OLY', 2012)).c, 'OLY');
  assert.equal(await moves.clubSeason('BAR', 2012), null);
  assert.equal(await moves.clubSeason('OLY', 2011), null);
});

test('has: only the seasons of the index, from 2008', async () => {
  const { moves } = helper();
  assert.deepEqual(await Promise.all([2012, 2011, 2007].map(s => moves.has(s))), [true, false, false]);
});

test('lines: a move between two EuroLeague clubs once, oldest first, in words', async () => {
  global.TEAM_NAMES = { PAN: 'Panathinaikos', OLY: 'Olympiacos', MAD: 'Real Madrid', BAR: 'Barcelona' };
  const { moves } = helper();
  await moves.ready;
  assert.deepEqual(moves.lines('JKO').map(l => [l.season, l.text]), [
    [2008, 'Joined Panathinaikos from Outside <Club>'],
    [2010, 'Panathinaikos to Olympiacos'],
    [2011, 'Olympiacos to Real Madrid, via Phoenix Suns (during the season)'],
    [2012, 'Left Real Madrid to Bilbao'],
    [2013, 'Joined Barcelona from the club’s own ranks'],
    [2014, 'Left Barcelona, next club not known'],
    [2015, 'Joined Barcelona, previous club not known'],
    [2016, 'Left Barcelona, retired'],
  ]);
  assert.deepEqual(moves.lines('SHORT').map(l => l.text), ['Left Olympiacos to Real Madrid']);
  delete global.TEAM_NAMES;
});

test('lines: two moves of one season stay two', async () => {
  global.TEAM_NAMES = { OLY: 'Olympiacos', PAN: 'Panathinaikos', BAR: 'Barcelona' };
  const { moves } = helper({ 'transfers/players.json': { X: [
    move(2009, 'out', 'OLY', 'out', null, 'Bilbao'),
    move(2012, 'out', 'PAN', 'el', 'OLY'), move(2012, 'in', 'OLY', 'el', 'PAN'),
    move(2012, 'out', 'OLY', 'el', 'BAR', null, 'during'), move(2012, 'in', 'BAR', 'el', 'OLY', null, 'during'),
  ] } });
  await moves.ready;
  assert.deepEqual(moves.lines('X').map(l => l.text), ['Left Olympiacos to Bilbao', 'Panathinaikos to Olympiacos', 'Olympiacos to Barcelona (during the season)']);
  delete global.TEAM_NAMES;
});

test('groups: a player nobody can place is never an arrival, whether or not clubLists says `unsure`', () => {
  const core = require('../../docs/transfers-core.js');
  const unknown = ENTRY.there.filter(r => r.k === 'unknown'), already = ENTRY.there.filter(r => r.k !== 'unknown');
  const sorted = ENTRY.in.concat(unknown);
  const without = () => ({ ins: sorted.slice(), outs: ENTRY.out, already });
  const withKey = () => ({ ins: ENTRY.in.slice(), outs: ENTRY.out, already, unsure: unknown });
  for (const clubLists of [without, withKey]) {
    const g = createMoves(async () => null, { ...core, clubLists }).groups(ENTRY);
    assert.deepEqual([g.ins.map(r => r.c), g.already.map(r => r.c), g.unsure.map(r => r.c)], [['A', 'B', 'C'], ['G'], ['H']]);
  }
});

/* ── Careers ──────────────────────────────────────────────────── */

const PLAYER = { page: 'player.html', body: 'player-content', busy: false };
const noExtras = code => Object.fromEntries([['players/' + code + '.json', null],
  ...json('careers/' + code + '.json').seasons.map(s => ['percentiles/' + s.season_code.slice(1) + '.json', null])]);
const careers = (files, extra) => open(PLAYER, '?code=JKO', { ...noExtras('JKO'), ...files }, extra);

/* A fetch whose transfers files never answer. */
const slow = files => ({
  fetch: async url => {
    const f = url.replace(/^data\//, '');
    if (f.startsWith('transfers/')) return new Promise(() => {});
    if (f in files) return files[f] === null ? { ok: false, status: 404 } : { ok: true, json: async () => files[f] };
    const file = path.join(DOCS, 'data', f);
    return fs.existsSync(file) ? { ok: true, json: async () => json(f) } : { ok: false, status: 404 };
  },
});

test('Careers: the moves under the season table, six shown and the rest folded', async () => {
  const p = await careers(FILES), box = p.el('moves-card');
  assert.equal(box.hidden, false);
  const [shown, more] = box.innerHTML.split('<details');
  assert.equal((shown.match(/<li/g) || []).length, 6);
  assert.match(textOf('<details' + more), /^Show 2 more/);
  assert.match(textOf(box.innerHTML), /^Moves .*2008-09 Joined Panathinaikos from Outside &lt;Club&gt; 2010-11 Panathinaikos to Olympiacos/);
  assert.doesNotMatch(box.innerHTML, /<Club>|Too Early/);
  assert.ok(p.body.indexOf('id="table-wrap"') < p.body.indexOf('id="moves-card"'));
  assert.deepEqual(p.errors, []);
  clean(box.innerHTML);
});

test('Careers: six lines or fewer are not folded; no moves, no card', async () => {
  const six = await careers({ ...FILES, 'transfers/players.json': { JKO: PLAYERS.JKO.slice(1, 9) } });
  assert.doesNotMatch(six.el('moves-card').innerHTML, /<details/);
  for (const players of [{}, { JKO: [] }, { JKO: PLAYERS.JKO.slice(0, 1) }]) {
    const p = await careers({ ...FILES, 'transfers/players.json': players });
    assert.equal(p.el('moves-card').hidden, true);
    assert.equal(p.el('moves-card').innerHTML, '');
  }
});

test('Careers: missing, broken or slow, the page is as before', async () => {
  const bare = await careers(NONE);
  assert.ok(bare.el('moves-card').hidden);
  assert.deepEqual(bare.errors, []);
  for (const files of BROKEN) {
    const p = await careers(files);
    assert.equal(p.body, bare.body);
    assert.ok(p.el('moves-card').hidden, JSON.stringify(files));
    assert.deepEqual(p.errors, []);
  }
  const waiting = await careers({}, slow(noExtras('JKO')));
  assert.equal(waiting.body, bare.body);
  assert.ok(waiting.el('moves-card').hidden);
});

/* ── Clubs ────────────────────────────────────────────────────── */

const CLUB = { page: 'clubs.html', body: 'cl-body', title: 'cl-title', sub: 'cl-sub' };
const SEASON = '?team=OLY&season=2012';

test('Clubs: a team-season has "In and out", with a link to the Transfers page', async () => {
  const p = await open(CLUB, SEASON, FILES), box = p.el('cl-moves');
  assert.equal(box.hidden, false);
  assert.match(box.innerHTML, /href="transfers\.html\?season=2012&(amp;)?team=OLY"/);
  const [ins, outs] = box.innerHTML.split(/<h3>Out/);
  assert.match(textOf(ins), /In and out .*Adams.* from Bad &lt;Club&gt; &amp; Co .*Brown.* from Panathinaikos during the season .*and 1 more/);
  assert.match(textOf(outs), /Davis.* to Dubai .*Evans.* retired .*Fox.* not known/);
  assert.match(textOf(box.innerHTML), /Already at the club:? .*Green/);
  assert.doesNotMatch(box.innerHTML, /<Club>/);
  assert.ok(p.body.indexOf('cl-roster-h') < p.body.indexOf('id="cl-moves"'));
  assert.deepEqual(p.errors, []);
  clean(box.innerHTML);
});

test('Clubs: a player nobody can place is not an arrival', async () => {
  const p = await open(CLUB, SEASON, FILES), html = p.el('cl-moves').innerHTML;
  const [ins, outs] = html.split(/<h3>Out/);
  assert.doesNotMatch(ins, /Hill/);
  assert.match(textOf(ins), /In \(3\)/);
  assert.match(textOf(outs), /Not known whether already at the club:? .*Hill/);
});

test('Clubs: no card without moves, without the file, with a broken one or before 2008', async () => {
  const bare = await open(CLUB, SEASON, NONE);
  assert.ok(bare.el('cl-moves').hidden);
  assert.equal(bare.el('cl-moves').innerHTML, '');
  const empty = { ...FILES, 'transfers/2012.json': season([{ c: 'OLY', in: [], out: [], there: [] }]) };
  for (const files of [...BROKEN, empty, { ...FILES, 'transfers/2012.json': season([]) }]) {
    const p = await open(CLUB, SEASON, files);
    assert.equal(p.body, bare.body);
    assert.ok(p.el('cl-moves').hidden, JSON.stringify(files));
    assert.deepEqual(p.errors, []);
  }
  const waiting = await open(CLUB, SEASON, {}, slow({}));
  assert.equal(waiting.body, bare.body);
  const old = await open(CLUB, '?team=OLY&season=2007', FILES);
  assert.ok(old.el('cl-moves') === null || old.el('cl-moves').hidden);
  assert.ok(!old.asked.some(f => f.startsWith('transfers/')));
  const list = await open(CLUB, '', FILES), club = await open(CLUB, '?team=OLY', FILES);
  assert.ok(![...list.asked, ...club.asked].some(f => f.startsWith('transfers/')));
});

/* ── Projections and Seasons ──────────────────────────────────── */

const SEASONS = { page: 'seasons.html', body: 'sn-body', title: 'sn-title', sub: 'sn-sub' };
const PROJECTIONS = { page: 'projections.html', body: 'pj-body' };

test('Seasons: one link to the season’s transfers, only when there are some', async () => {
  const p = await open(SEASONS, '?season=2012', FILES), link = p.el('sn-moves');
  assert.equal(link.hidden, false);
  assert.match(link.innerHTML, /href="transfers\.html\?season=2012"/);
  assert.match(textOf(link.innerHTML), /2012-13/);
  for (const [search, files] of [['?season=2012', NONE], ['?season=2012', BROKEN[0]], ['?season=2011', FILES], ['?season=2007', FILES]]) {
    const q = await open(SEASONS, search, files);
    assert.ok(q.el('sn-moves').hidden, search);
    assert.equal(q.el('sn-moves').innerHTML, '');
    assert.deepEqual(q.errors, []);
  }
  const list = await open(SEASONS, '', FILES);
  assert.ok(!list.asked.some(f => f.startsWith('transfers/')));
});

test('Projections: one link to Transfers, only when its data is there', async () => {
  const p = await open(PROJECTIONS, '', FILES), link = p.el('pj-moves');
  assert.equal(link.hidden, false);
  assert.match(link.innerHTML, /href="transfers\.html"/);
  const bare = await open(PROJECTIONS, '', NONE);
  assert.ok(bare.el('pj-moves').hidden);
  assert.equal(bare.body, p.body);
  const waiting = await open(PROJECTIONS, '', {}, slow({}));
  assert.equal(waiting.body, p.body);
  assert.ok(waiting.el('pj-moves').hidden);
});
