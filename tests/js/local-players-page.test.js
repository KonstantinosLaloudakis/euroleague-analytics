/* The Local Players page as a whole (page-harness.js): the real files for a smoke test, made-up ones for everything that would
   change with the games being played. */
const test = require('node:test');
const assert = require('node:assert/strict');
const { json, open: openPage } = require('./page-harness.js');

const INDEX = 'local_players/index.json';
const club = (s, t, b, k, of, f) => ({ s, t, b, n: b, p: b, k, of, f: f || 'rs' });
const INDEX_DATA = {
  seasons: [2007, 2008, 2009], open: 2009, steady: ['OLY', 'MAD'],
  trend: [{ s: 2007, b: 0.316, n: 0.39, p: 0.27, st: 0.314 }, { s: 2008, b: 0.351, n: 0.407, p: 0.33, st: 0.393 },
    { s: 2009, b: 0.169, n: 0.215, p: 0.15, st: 0.146 }],
  clubs: [club(2007, 'MAD', 0.3, 2, 2), club(2007, 'OLY', 0.5, 1, 2, 'title'), club(2008, 'MAD', 0.4, 2, 2, 'title'), club(2008, 'ZAL', 0.63, 1, 2),
    club(2009, 'OLY', 0.526, 1, 2, 'playing'), club(2009, 'ZAL', 0.004, 2, 2, 'playing')],
  origins: { 2007: [['USA', 0.24], ['ESP', 0.2]], 2008: [['USA', 0.3]], 2009: [['USA', 0.4], ['ESP', 0.1]] },
  countries: { USA: 'USA', ESP: 'Spain', GRE: 'Greece', CYP: 'Cyprus', '<B>': '<b>Bad</b>' },
  unknown: [{ p: 'X1', n: 'NOBODY, <NOEL>', t: 'ZAL', s: 2008, m: 153 }],
};
const man = (p, n, b, c, m, l) => ({ p, n, m: m || 100, pts: 50, s: 0.125, b, c, l: l === undefined ? !!b && b === c : l });
const season = clubs => ({ season: 2009, clubs });
const FILES = {
  [INDEX]: INDEX_DATA,
  'local_players/2007.json': season({ OLY: [man('A', 'OLDMAN, ONE', 'GRE', 'GRE')] }),
  'local_players/2008.json': season({ ZAL: [man('B', 'BALTIC, BEN', 'LTU', 'LTU')] }),
  'local_players/2009.json': season({
    OLY: [man('1', 'PAPADOPOULOS, ONE', 'GRE', 'GRE', 900), man('2', 'VEZENKOV, SASHA', 'CYP', 'GRE', 800), man('3', 'LAST, TWO', 'GRE', 'GRE', 700),
      man('4', 'LAST, THREE', 'GRE', 'GRE', 600), man('5', 'LAST, FOUR', 'GRE', 'GRE', 500), man('6', 'UNBORN, <I>', null, 'GRE', 90)],
    ZAL: [man('7', 'KAUNAS, KID', 'LTU', 'LTU', 40)],
  }),
  'current/player_index.json': {},
};
const data = (change, files) => Object.assign({}, FILES, { [INDEX]: Object.assign({}, INDEX_DATA, change) }, files);
const open = (search, files, extra) => openPage({ page: 'local-players.html', body: 'lp-body', title: 'lp-title' }, search, files || data(), extra);

const textOf = html => html.replace(/<span class="team-badge"[^>]*>[^<]*<\/span>/g, '').replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim();
const rows = html => html.split('<tr').slice(2).map(r => r.split('</tr>')[0]).filter(r => !/^ class="lp-sub"/.test(r)).map(r => r.replace(/^[^>]*>/, ''));
const html = (p, id) => p.el(id).innerHTML;
const settle = async () => { for (let i = 0; i < 10; i++) await new Promise(r => setImmediate(r)); };
const choose = async (p, id, value) => { p.el(id).value = value; p.el(id).listeners.change.forEach(fn => fn({ target: p.el(id) })); await settle(); };
const PARTS = ['lp-words', 'lp-season', 'lp-clubs', 'lp-team', 'lp-club', 'lp-players', 'lp-origins', 'lp-most', 'lp-champs', 'lp-notes'];
const everything = p => p.body + PARTS.map(id => html(p, id)).join('') + html(p, 'lp-svg') + html(p, 'lp-svg2');

test('the real files load: no errors, nothing missing in the output, none of the words we do not use', async () => {
  const p = await open('', {});
  assert.deepEqual(p.errors, []);
  assert.deepEqual(p.replaced, []);
  assert.doesNotMatch(everything(p), /undefined|NaN|>null|Infinity/);
  assert.doesNotMatch(textOf(everything(p)), /foreigner|homegrown|home-grown/i);
  assert.match(everything(p), /href="about\.html#local-players">How it works<\/a>/);
  assert.equal(p.el('lp-body').attrs['aria-busy'], undefined);
});

test('the real files: a few addresses, a club that did not play, and nonsense', async () => {
  for (const q of ['?season=2010&team=ZAL', '?season=2026&team=DUB', '?season=2023&team=MCO', '?season=1999&team=XXX']) {
    const p = await open(q, {});
    assert.deepEqual(p.errors, [], q);
    assert.doesNotMatch(everything(p), /undefined|NaN|>null|Infinity/, q);
  }
  const index = json(INDEX);
  assert.match(textOf(html(await open('?season=2023&team=DUB', {}), 'lp-players')), /Dubai Basketball did not play in the EuroLeague in 2023-24\./);
  assert.ok(index.seasons.includes(2023));
});

test('the cards in the order of the spec, the season menu before the three it rules', async () => {
  const p = await open('');
  const at = ['id="lp-trend-h"', 'id="lp-season"', 'id="lp-clubs-h"', 'id="lp-club-h"', 'id="lp-origin-h"', 'id="lp-most-h"', 'id="lp-champs-h"', 'id="lp-notes-h"']
    .map(x => p.body.indexOf(x));
  assert.ok(at.every(i => i >= 0), String(at));
  assert.deepEqual(at, at.slice().sort((a, b) => a - b));
  assert.equal((p.body.match(/id="lp-season"/g) || []).length, 1);
});

test('the default is the latest season, so far, and its most local club', async () => {
  const p = await open('');
  assert.match(html(p, 'lp-season'), /value="2009" selected>2009-10 so far</);
  assert.match(html(p, 'lp-team'), /value="OLY" selected/);
  assert.match(textOf(html(p, 'lp-clubs')), /2009-10 so far/);
});

test('the club menu lists every club of the history by name', async () => {
  const p = await open('');
  const names = [...html(p, 'lp-team').matchAll(/>([^<]+)<\/option>/g)].map(m => m[1]);
  assert.deepEqual(names, names.slice().sort((a, b) => a.localeCompare(b)));
  assert.equal(names.length, 3);
});

test('the clubs table: place order, shares, three local players with most minutes', async () => {
  const p = await open('');
  const table = html(p, 'lp-clubs'), r = rows(table);
  assert.equal(r.length, 2);
  assert.match(textOf(r[0]), /^1 Olympiacos 53%/);
  assert.match(textOf(r[1]), /^2 Zalgiris under 1%/);
  assert.ok(r[0].includes('href="local-players.html?season=2009&amp;team=OLY#club"'));
  /* born elsewhere and unknown birth are not among the three */
  const first = textOf(table.split('</tr>')[1] + table.split('</tr>')[2]);
  assert.match(first, /O\. Papadopoulos.*T\. Last.*T\. Last/);
  assert.doesNotMatch(first, /Vezenkov|Unborn/);
});

test('the player born elsewhere is marked, one of unknown birth too, and names are escaped', async () => {
  const p = await open('');
  const table = html(p, 'lp-players'), r = rows(table);
  assert.equal(r.length, 6);
  assert.match(textOf(r[1]), /Vezenkov.*born in Cyprus.*800/);
  assert.doesNotMatch(textOf(r[0]), /born in/);
  assert.match(textOf(r[5]), /birth country unknown/);
  assert.doesNotMatch(table, /<i>|<I>/);
  assert.match(table, /&lt;/);
});

test('the season menu changes the table, the players, the bars and the address', async () => {
  const p = await open('?season=2009&team=OLY');
  await choose(p, 'lp-season', '2007');
  assert.match(textOf(rows(html(p, 'lp-clubs'))[0]), /Olympiacos 50%/);
  assert.match(textOf(html(p, 'lp-players')), /Oldman/);
  assert.match(textOf(html(p, 'lp-origins')), /USA.*24%/);
  assert.deepEqual(p.replaced, ['local-players.html?season=2007&team=OLY']);
  assert.ok(p.asked.includes('local_players/2007.json'));
});

test('the bars: the chosen season beside the first one', async () => {
  const p = await open('');
  assert.match(textOf(html(p, 'lp-origins')), /2009-10 so far 2007-08.*USA.*40% 24%.*Spain 10% 20%/);
  await choose(p, 'lp-season', '2007');
  assert.equal((html(p, 'lp-origins').match(/lp-bar first/g) || []).length, 0);
});

test('the club menu changes the club card and the address, and a club absent that season says so and lists none', async () => {
  const p = await open('?season=2009&team=OLY');
  await choose(p, 'lp-team', 'MAD');
  assert.deepEqual(p.replaced, ['local-players.html?season=2009&team=MAD']);
  assert.match(textOf(html(p, 'lp-players')), /Real Madrid did not play in the EuroLeague in 2009-10\./);
  assert.doesNotMatch(html(p, 'lp-players'), /<table/);
  assert.match(html(p, 'lp-svg2'), /<polyline|<circle/);
});

test('a share in the clubs table opens the club card', async () => {
  const p = await open('?season=2009&team=OLY');
  let stopped = false;
  const link = { dataset: { club: 'ZAL' } };
  p.el('lp-clubs').listeners.click.forEach(fn => fn({ preventDefault: () => { stopped = true; }, target: { closest: () => link } }));
  await settle();
  assert.ok(stopped);
  assert.match(html(p, 'lp-team'), /value="ZAL" selected/);
  assert.match(textOf(html(p, 'lp-players')), /Kaunas|Kid/);
  assert.deepEqual(p.replaced, ['local-players.html?season=2009&team=ZAL']);
  assert.equal(p.el('lp-club-h').focused, true);
  assert.equal(p.el('lp-one').scrolls.length, 1);
});

test('the club line breaks over a season it missed', async () => {
  const p = await open('?season=2009&team=OLY');
  assert.equal((html(p, 'lp-svg2').match(/<polyline class="lp-line lp-club"/g) || []).length, 2);
  assert.match(p.el('lp-svg2').attrs['aria-label'], /Olympiacos.*league/i);
  assert.match(p.el('lp-svg').attrs['aria-label'], /birth.*nationality/i);
});

test('most local teams leave out the open season; champions newest first', async () => {
  const p = await open('');
  assert.match(textOf(rows(html(p, 'lp-most'))[0]), /2008-09.*Zalgiris.*63%/);
  assert.doesNotMatch(textOf(html(p, 'lp-most')), /2009-10/);
  assert.deepEqual(rows(html(p, 'lp-champs')).map(r => textOf(r).slice(0, 7)), ['2008-09', '2007-08']);
});

test('the unknown list is folded, with club, season and minutes; its names are escaped', async () => {
  const p = await open('');
  const notes = html(p, 'lp-notes');
  assert.match(notes, /<details(?![^>]* open)/);
  assert.match(textOf(notes), /Player without a known birth country \(1\).*Zalgiris 2008-09 153/);
  assert.doesNotMatch(notes, /<NOEL>|<Noel>/);
});

test('the unknown list counts players, not rows; one is singular, none is not shown', async () => {
  const row = (p, s) => ({ p, n: 'NOBODY, NOEL', t: 'ZAL', s, m: 10 });
  const notes = async unknown => html(await open('', data({ unknown })), 'lp-notes');
  const two = await notes([row('X1', 2008), row('X1', 2007), row('X2', 2008)]);
  assert.match(textOf(two), /Players without a known birth country \(2\)/);
  assert.equal(rows(two).length, 3);
  assert.match(textOf(await notes([row('X1', 2008), row('X1', 2007)])), /Player without a known birth country \(1\)/);
  assert.doesNotMatch(await notes([]), /<details|<table/);
});

test('the notes: not where a player grew up, where birth countries come from, Kosovo', async () => {
  const notes = textOf(html(await open(''), 'lp-notes'));
  assert.match(notes, /^A local player was born in the club&rsquo;s country\. It says nothing about where a player grew up or was trained\./);
  assert.match(notes, /Birth countries come from the league&rsquo;s player list\. Where it had none or a wrong one, often the player&rsquo;s nationality, we filled it in or corrected it from Wikidata and Wikipedia\./);
  assert.match(notes, /Birth countries are today&rsquo;s countries\..*Kosovo counts as a country, as it does in the league&rsquo;s own list\./);
});

test('Monaco\u2019s card and player note name France as well; other clubs say the club\u2019s country', async () => {
  const d = data({ clubs: INDEX_DATA.clubs.concat([club(2009, 'MCO', 0.2, 3, 3, 'playing')]) },
    { 'local_players/2009.json': season({ MCO: [man('9', 'PARIS, PAT', 'FRA', 'FRA', 300, true)], OLY: [man('1', 'ONE, ONE', 'GRE', 'GRE')] }) });
  const mco = textOf(html(await open('?season=2009&team=MCO', d), 'lp-players'));
  assert.match(mco, /Born in Monaco or France: 20% of minutes/);
  assert.match(mco, /Listed: players born in Monaco or France or holding one of those nationalities\./);
  assert.doesNotMatch(mco, /club\u2019s country|club&rsquo;s country/);
  const oly = textOf(html(await open('?season=2009&team=OLY', d), 'lp-players'));
  assert.match(oly, /Born in the club\u2019s country: 53% of minutes/);
  assert.match(oly, /Listed: players born in the club\u2019s country or holding its nationality\./);
});

test('the steady clubs in the notes: \u201cplayed every season\u201d when they all did', async () => {
  assert.match(textOf(html(await open(''), 'lp-notes')), /The 2 clubs that missed one season at most: Olympiacos, Real Madrid\./);
  const clubs = [2007, 2008, 2009].flatMap(s => [club(s, 'OLY', 0.5, 1, 2), club(s, 'MAD', 0.3, 2, 2)]);
  assert.match(textOf(html(await open('', data({ clubs })), 'lp-notes')), /The 2 clubs that played every season: Olympiacos, Real Madrid\./);
});

test('a club without local players: \u201cnone\u201d is marked for its own spacing on phones', async () => {
  const p = await open('');   // 2009: both clubs have locals
  assert.doesNotMatch(html(p, 'lp-clubs'), /lp-none/);
  const q = await open('', data({}, { 'local_players/2009.json': season({}) }));
  assert.equal((html(q, 'lp-clubs').match(/<span class="lp-names lp-none">none<\/span>/g) || []).length, 4);
});

test('a country name from the file is escaped', async () => {
  const p = await open('', data({ origins: { 2007: [], 2008: [], 2009: [['<B>', 0.5]] } }));
  assert.doesNotMatch(html(p, 'lp-origins'), /<b>Bad/);
  assert.match(html(p, 'lp-origins'), /&lt;b&gt;Bad/);
});

test('between seasons nothing is \u201cso far\u201d', async () => {
  const p = await open('', data({ open: null }));
  assert.doesNotMatch(textOf(everything(p)), /so far/);
});

test('a season file that fails leaves the rest of the page', async () => {
  const p = await open('', data({}, { 'local_players/2009.json': null }));
  assert.equal(rows(html(p, 'lp-clubs')).length, 2);
  assert.match(textOf(html(p, 'lp-players')), /couldn\u2019t be loaded/);
  assert.match(textOf(html(p, 'lp-clubs')), /couldn\u2019t be loaded/);
  assert.ok(html(p, 'lp-origins').includes('lp-bar'));
  assert.equal(p.el('lp-body').attrs['aria-busy'], undefined);
  assert.equal(p.errors.length, 1);
});

test('the index that does not load shows the load error', async () => {
  const p = await open('', { [INDEX]: null });
  assert.match(p.body, /Couldn&#39;t load the data/);
  assert.equal(p.errors.length, 1);
});

test('local by birth is what the file says, not what the countries suggest', async () => {
  const p = await open('?season=2009&team=OLY', data({}, { 'local_players/2009.json': season({
    OLY: [man('8', 'PARIS, PAT', 'FRA', 'USA', 300, true), man('9', 'ATHENS, AL', 'GRE', 'GRE', 200, false)] }) }));
  const r = rows(html(p, 'lp-players'));
  assert.doesNotMatch(textOf(r[0]), /born in/);
  assert.match(textOf(r[1]), /born in Greece/);
});

test('the clubs table says whose share it is by nationality', async () => {
  const p = await open('');
  assert.match(html(p, 'lp-clubs'), />Share of minutes, by nationality<\/th>/);
});

test('a club with one season here', async () => {
  const one = data({ clubs: INDEX_DATA.clubs.concat([club(2008, 'ARI', 0.3, 3, 3), club(2009, 'BUD', 0.1, 3, 3, 'playing')]) });
  assert.equal(textOf(html(await open('?team=ARI', one), 'lp-club')), 'Aris has one season here: local players had 30% of minutes in 2008-09 (league 35%).');
  assert.match(textOf(html(await open('?team=BUD', one), 'lp-club')), /had 10% of minutes in 2009-10 so far \(league 17%\)\.$/);
});

test('the trend in words is a paragraph each', async () => {
  const p = await open('');
  assert.equal((html(p, 'lp-words').match(/<p>/g) || []).length, 3);
});

test('the Seychelles take an article', async () => {
  const p = await open('?season=2009&team=OLY', data({ countries: { SEY: 'Seychelles' } }, {
    'local_players/2009.json': season({ OLY: [man('8', 'ISLE, IAN', 'SEY', 'GRE', 300)] }) }));
  assert.match(textOf(html(p, 'lp-players')), /born in the Seychelles/);
});

/* A fetch that answers when the test says so. */
function held(file) {
  const waiting = [];
  const fetch = url => {
    const f = url.replace(/^data\//, '');
    if (f !== file) return Promise.resolve(f in FILES ? { ok: true, json: async () => FILES[f] } : { ok: false, status: 404 });
    return new Promise(answer => waiting.push(ok => answer(ok ? { ok: true, json: async () => FILES[f] } : { ok: false, status: 404 })));
  };
  return { fetch, waiting };
}

test('a season is never fetched twice at once, and a failed one is tried again', async () => {
  const net = held('local_players/2007.json');
  const p = await open('?season=2009&team=OLY', {}, { fetch: net.fetch });
  await choose(p, 'lp-season', '2007');
  await choose(p, 'lp-season', '2009');
  await choose(p, 'lp-season', '2007');
  assert.equal(net.waiting.length, 1);
  net.waiting[0](false);
  await settle();
  assert.match(textOf(html(p, 'lp-players')), /couldn\u2019t be loaded/);
  await choose(p, 'lp-season', '2009');
  await choose(p, 'lp-season', '2007');
  assert.equal(net.waiting.length, 2);
  assert.match(textOf(html(p, 'lp-players')), /Loading/);
  net.waiting[1](true);
  await settle();
  assert.match(textOf(html(p, 'lp-players')), /Oldman/);
});
