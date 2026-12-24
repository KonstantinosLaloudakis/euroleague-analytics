/* The Transfers page as a whole (page-harness.js). Moves and results are made up, so nothing here changes with a new season. */
const test = require('node:test');
const assert = require('node:assert/strict');
const { open: openPage } = require('./page-harness.js');

const inn = (c, n, k, more) => ({ c, n, gp: 20, mpg: 20, pts: 8.4, reb: 3.1, pir: 9.2, k, f: null, fn: null, via: null, w: null, p: null, d: null, ...more });
const out = (c, n, k, more) => ({ c, n, gp: 20, k, t: null, tn: null, ts: null, via: null, w: null, ...more });
const INDEX = { season: 2026, seasons: [2026, 2025, 2012], first_projection: 2012, wiki: { 2025: 'https://en.wikipedia.org/wiki/Example' }, over: false };
const S2025 = {
  season: 2025,
  clubs: [
    { c: 'PAN',
      in: [inn('a', 'ALPHA, AL', 'el', { f: 'PRS', p: 19, d: -11.1, pir: 7.9 }), inn('b', 'BRAVO, BO', 'out', { fn: 'Reyer <Venezia>', mpg: 25 }),
        inn('c', 'CARTER, CY', 'unknown'), inn('d', 'DIAZ, DI', 'out', { fn: 'Tiny Club', gp: 2, w: 'during' }),
        inn('e', 'EVANS, ED', 'own', { p: 5, d: 0, pir: 5 })],
      out: [out('f', 'FOX, FA', 'out', { tn: 'Dubai' }), out('g', 'GRAY, GI', 'unknown'), out('h', 'HILL, HU', 'retired', { gp: 1 })],
      there: [inn('i', 'IVES, IO', 'out', { f: 'PAN' }), inn('m', 'MOSS, MO', 'unknown')] },
    { c: 'OLY', in: [], out: [], there: [] },
  ],
  left: [{ c: 'BER', out: [out('j', 'JAY, JO', 'out', { tn: 'Ulm <b>' })] }],
};
const S2026 = { season: 2026, clubs: [{ c: 'PAN', in: [inn('k', 'KING, KY', 'out', { fn: 'Somewhere', gp: 2 })], out: [], there: [] }], left: [] };
const RESULTS = {
  first: 2012, last: 2025,
  groups: { move: { n: 538, mean: -0.2, miss: 2.95, low: -0.51, high: 0.11 }, stay: { n: 1289, mean: 0.23, miss: 2.4, low: 0.06, high: 0.39 },
    back: { n: 113, mean: 0.23, miss: 2.76, low: -0.42, high: 0.88 } },
  above: [{ s: 2014, c: 'a', n: 'ALPHA, AL', f: 'SIE', fn: null, t: 'NOV', p: 5.8, a: 21, d: 15.1 }],
  below: [{ s: 2025, c: 'b', n: 'BRAVO, BO', f: null, fn: '<Away>', t: 'PAN', p: 19, a: 7.9, d: -11.1 }],
};
const FILES = { 'transfers/index.json': INDEX, 'transfers/2025.json': S2025, 'transfers/2026.json': S2026, 'transfers/results.json': RESULTS };
const open = (search, files) => openPage({ page: 'transfers.html', body: 'tr-body', title: 'tr-title' }, search, { ...FILES, ...files });

const ENTITY = { '&middot;': '·', '&ldquo;': '“', '&rdquo;': '”', '&rsquo;': '’', '&ndash;': '–', '&rarr;': '→' };
const textOf = html => html.replace(/&\w+;/g, e => ENTITY[e] || e).replace(/<span class="team-badge"[^>]*>[^<]*<\/span>/g, '').replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ');
const panel = p => p.el('tr-panel').innerHTML;
const clean = p => assert.doesNotMatch(textOf(panel(p)), /undefined|NaN|null/);
const settle = async () => { for (let i = 0; i < 20; i++) await new Promise(r => setImmediate(r)); };
const fire = (p, id, type, target) => p.el(id).listeners[type].forEach(fn => fn({ target }));
const block = (html, c) => {
  const at = html.indexOf('id="tr-c-' + c + '"');
  const end = html.indexOf('</section>', at);
  return at < 0 ? '' : html.slice(at, end);
};

test('a plain or bad address is the latest season, all clubs, Moves', async () => {
  for (const q of ['', '?season=abc&team=zz9&view=nope', '?season=2050&team=XYZ']) {
    const p = await open(q);
    assert.equal(p.el('tr-tab-moves').attrs['aria-selected'], 'true', q);
    assert.match(textOf(panel(p)), /2026-27 so far/, q);
    assert.ok(block(panel(p), 'PAN'), q);
    assert.deepEqual(p.errors, [], q);
    assert.deepEqual(p.replaced, [], q);
    clean(p);
  }
});

test('a finished season: who came, from where, and who left', async () => {
  const p = await open('?season=2025');
  const pan = textOf(block(panel(p), 'PAN'));
  assert.doesNotMatch(textOf(panel(p)), /so far/);
  assert.match(pan, /from Paris Basketball .*projected 19\.0 PIR · got 7\.9 .*−11\.1/);
  assert.match(pan, /from Reyer &lt;Venezia&gt;|from Reyer <Venezia>/);
  assert.match(pan, /from the club’s own ranks .*±0\.0/);
  assert.match(pan, /to Dubai/);
  assert.match(pan, /not known/);
  assert.match(pan, /Already at the club:.*Io Ives/);
  assert.match(pan, /Not known whether they were already at the club:.*Mo Moss/);
  assert.ok(pan.indexOf('Mo Moss') > pan.indexOf(' Out '));   // not among the arrivals
  assert.match(pan, /5 in · 3 out/);
  assert.match(pan, /and 1 more/);
  assert.match(pan, /during the season/);
  // order: signings by minutes, then own ranks, then not known
  const at = name => pan.indexOf(name);
  assert.ok(at('Bo Bravo') < at('Al Alpha') && at('Al Alpha') < at('Ed Evans') && at('Ed Evans') < at('Cy Carter'));
  // under 5 games: inside the fold
  const html = block(panel(p), 'PAN');
  assert.ok(html.indexOf('<details') < html.indexOf('Di Diaz'));
  assert.match(textOf(panel(p)), /Clubs that left the EuroLeague .*ALBA Berlin .*Jo Jay/);
  clean(p);
});

test('club names are escaped', async () => {
  const p = await open('?season=2025');
  assert.doesNotMatch(panel(p), /<Venezia>|Ulm <b>/);
  assert.match(panel(p), /Reyer &lt;Venezia&gt;/);
  assert.match(panel(p), /Ulm &lt;b&gt;/);
  const r = await open('?view=results');
  assert.doesNotMatch(panel(r), /<Away>/);
});

test('the current season says so far and folds nothing while every player has under 5 games', async () => {
  const p = await open('?season=2026');
  assert.match(textOf(panel(p)), /2026-27 so far/);
  assert.doesNotMatch(panel(p), /<details/);
  assert.match(textOf(panel(p)), /Ky King/);
});

test('one club; a club that was not in the season says so and links to its nearest season', async () => {
  const one = await open('?season=2025&team=PAN');
  assert.ok(block(panel(one), 'PAN'));
  assert.doesNotMatch(panel(one), /id="tr-c-OLY"/);
  assert.equal(one.el('tr-club').value, 'PAN');

  const gone = await open('?season=2025&team=PAR', { 'clubs/PAR.json': { seasons: [{ season: 2026 }, { season: 2012 }] } });
  assert.match(textOf(panel(gone)), /Partizan was not in the EuroLeague in 2025-26/);
  assert.match(panel(gone), /href="transfers\.html\?season=2026&amp;team=PAR"/);

  const left = await open('?season=2025&team=BER', { 'clubs/BER.json': null });
  assert.match(textOf(panel(left)), /ALBA Berlin was not in the EuroLeague in 2025-26/);
  assert.match(textOf(panel(left)), /Jo Jay/);
  clean(left);
});

test('choosing a season, a club or a tab changes the address', async () => {
  const p = await open('');
  fire(p, 'tr-season', 'change', { value: '2025' });
  await settle();
  assert.match(textOf(panel(p)), /Reyer/);
  fire(p, 'tr-club', 'change', { value: 'PAN' });
  await settle();
  fire(p, 'tr-panel-tabs', 'click', { closest: () => ({ dataset: { key: 'results' } }) });
  await settle();
  assert.equal(p.el('tr-pickers').hidden, true);
  assert.deepEqual(p.replaced, ['transfers.html?season=2025', 'transfers.html?season=2025&team=PAN',
    'transfers.html?season=2025&team=PAN&view=results']);
});

test('the results tab: three groups, sentences and both lists', async () => {
  const p = await open('?view=results');
  const text = textOf(panel(p));
  assert.match(text, /538/);
  assert.match(text, /about as well as projected/);
  assert.match(text, /Furthest above their projection .*Al Alpha .*\+15\.1/);
  assert.match(text, /Furthest below their projection .*Bo Bravo .*−11\.1/);
  assert.match(text, /2012-13 to 2025-26/);
  assert.doesNotMatch(text, /flop|bust|steal|good signing|bad signing/i);
  assert.deepEqual(p.errors, []);
  clean(p);
});

test('an open season does not state that a club has no arrivals', async () => {
  const none = { season: 2026, clubs: [{ c: 'PAN', in: [], out: [out('f', 'FOX, FA', 'out', { tn: 'Dubai' })], there: [] },
    { c: 'OLY', in: [], out: [], there: [] }], left: [] };   // rosters, but no game yet
  const p = await open('?season=2026', { 'transfers/2026.json': none });
  for (const c of ['PAN', 'OLY']) {
    assert.match(textOf(block(panel(p), c)), /No new player has played yet/, c);
    assert.doesNotMatch(textOf(block(panel(p), c)), /No arrivals/, c);
  }
  assert.match(textOf(panel(p)), /Fa Fox/);
  const done = await open('?season=2025');
  assert.match(textOf(block(panel(done), 'OLY')), /No arrivals\./);
  clean(p);
});

test('names of links and buttons hold the words on them; clubs that left sit below their heading', async () => {
  const p = await open('?season=2025');
  assert.match(panel(p), /aria-label="Only this club: Panathinaikos"/);
  assert.match(panel(p), /aria-label="PAN, Panathinaikos"/);
  assert.match(block(panel(p), 'BER'), /<h3 id="tr-h-BER">[\s\S]*<h4>Out<\/h4>/);
  assert.match(block(panel(p), 'PAN'), /<h2 id="tr-h-PAN">[\s\S]*<h3>In<\/h3>/);
  const r = await open('?view=results');
  assert.match(panel(r), /aria-label="2025-26 moves of Panathinaikos"/);
  assert.match(textOf(panel(r)), /95% interval/);
  assert.match(textOf(panel(r)), /would have been/);
  assert.doesNotMatch(textOf(panel(r)), /we project every|could easily lie/);
  assert.match(textOf(panel(r)), /1,289/);
});

test('the open season note names both conditions for a comparison', async () => {
  const p = await open('');
  assert.match(textOf(panel(p)), /10 games.*10 minutes a game/);
});

test('all clubs: each club has a button for phones with its counts; a chip opens its club without adding history', async () => {
  const p = await open('?season=2025');
  const html = block(panel(p), 'PAN');
  assert.match(html, /<button type="button" class="tr-toggle" id="tr-b-PAN" data-club="PAN" aria-expanded="false" aria-controls="tr-f-PAN">/);
  assert.match(textOf(block(panel(p), 'BER')), /1 out/);
  const press = (selector, el) => fire(p, 'tr-panel', 'click', { closest: s => (s === selector ? el : null) });
  press('.tr-toggle', { dataset: { club: 'PAN' } });
  assert.equal(p.el('tr-b-PAN').attrs['aria-expanded'], 'true');
  assert.equal(p.el('tr-c-PAN').attrs['data-open'], 'true');
  press('.tr-toggle', { dataset: { club: 'PAN' } });
  assert.equal(p.el('tr-b-PAN').attrs['aria-expanded'], 'false');
  let stopped = false;
  p.el('tr-panel').listeners.click.forEach(fn => fn({ preventDefault: () => { stopped = true; },
    target: { closest: s => (s === 'a[href^="#"]' ? { getAttribute: () => '#tr-c-OLY' } : null) } }));
  assert.ok(stopped);
  assert.equal(p.el('tr-b-OLY').attrs['aria-expanded'], 'true');
  assert.ok(p.el('tr-c-OLY').scrolls.length);
  assert.deepEqual(p.replaced, []);
});

test('one club arrives open and has a way back to all clubs', async () => {
  for (const q of ['?season=2025&team=PAN', '?season=2025&team=BER']) {
    const p = await open(q);
    assert.doesNotMatch(panel(p), /tr-toggle|data-open="false"/, q);
    assert.match(panel(p), /<a class="tr-all" href="transfers\.html\?season=2025">/, q);
  }
});

test('a number that is missing shows a dash and the page still draws', async () => {
  const data = { season: 2025, clubs: [{ c: 'PAN', in: [inn('a', 'ALPHA, AL', 'el', { pir: null, pts: null, reb: null }),
    inn('b', 'BRAVO, BO', 'el', { p: 10, d: null, pir: null })], out: [], there: [] }], left: [] };
  const p = await open('?season=2025', { 'transfers/2025.json': data });
  assert.match(textOf(panel(p)), /– PTS · – REB · – PIR/);
  assert.match(textOf(panel(p)), /got –/);
  assert.doesNotMatch(textOf(panel(p)), /±0\.0/);
  clean(p);
});

test('under 5 games only: the count without "and"', async () => {
  const data = { season: 2025, clubs: [{ c: 'PAN', in: [], out: [], there: [inn('i', 'IVES, IO', 'out', { f: 'PAN', gp: 2 })] }], left: [] };
  const p = await open('?season=2025', { 'transfers/2025.json': data });
  assert.match(textOf(panel(p)), /Already at the club: 1 more/);
});

test('no season data yet is one plain sentence; a missing file says it could not load', async () => {
  const none = await open('', { 'transfers/index.json': { season: null, seasons: [], wiki: {} } });
  assert.match(textOf(none.body), /No transfer data yet/);
  const empty = await open('', { 'transfers/2026.json': { season: 2026, clubs: [], left: [] } });
  assert.match(textOf(panel(empty)), /No moves to show for 2026-27 yet/);
  clean(empty);
  const broken = await open('', { 'transfers/index.json': null });
  assert.match(broken.body, /load the data/);
  const half = await open('', { 'transfers/2026.json': null });
  assert.match(panel(half), /load the data/);
});

test('every built season renders cleanly', async () => {
  const { json } = require('./page-harness.js');
  const index = json('transfers/index.json');
  for (const s of index.seasons) {
    const p = await openPage({ page: 'transfers.html', body: 'tr-body', title: 'tr-title' }, '?season=' + s);
    assert.deepEqual(p.errors, [], String(s));
    assert.match(panel(p), /id="tr-c-/, String(s));
    clean(p);
  }
});

test('an open season before its first game says it has not started', async () => {
  const none = { season: 2026, clubs: [{ c: 'PAN', in: [], out: [out('f', 'FOX, FA', 'out', { tn: 'Dubai' })], there: [] }], left: [] };
  const p = await open('?season=2026', { 'transfers/index.json': { ...INDEX, started: false }, 'transfers/2026.json': none });
  assert.match(textOf(panel(p)), /season has not started yet/);
  assert.doesNotMatch(textOf(panel(p)), /being played|numbers are so far|so far/);
  const playing = await open('?season=2026', { 'transfers/index.json': { ...INDEX, started: true } });
  assert.match(textOf(panel(playing)), /still being played/);
});

test('a club new to the EuroLeague does not promise departures from before it joined', async () => {
  const data = season => ({ season, clubs: [{ c: 'PAN', in: [], out: [], there: [], new: true }, { c: 'OLY', in: [], out: [], there: [] }], left: [] });
  for (const s of [2026, 2025]) {
    const p = await open('?season=' + s, { ['transfers/' + s + '.json']: { ...data(s), clubs: [...data(s).clubs.slice(0, 1), { c: 'OLY', in: [inn('k', 'KING, KY', 'unknown')], out: [], there: [] }] } });
    assert.match(textOf(block(panel(p), 'PAN')), /Departures from before it joined the EuroLeague are not covered/);
    assert.doesNotMatch(textOf(block(panel(p), 'PAN')), /No departures listed/);
    assert.match(textOf(block(panel(p), 'OLY')), /No departures listed/);
  }
});

test('the fold button and the club’s heading say the name once: their logos are hidden from readers', async () => {
  const p = await open('?season=2025');
  const head = block(panel(p), 'PAN').split('class="tr-fold"')[0];
  assert.equal((head.match(/class="team-logo-wrap"/g) || []).length, 2);
  assert.equal((head.match(/<span aria-hidden="true"><span class="team-logo-wrap"/g) || []).length, 2);
});

test('a jump with a modifier key or another button is left to the browser', async () => {
  const p = await open('?season=2025');
  for (const key of ['ctrlKey', 'metaKey', 'shiftKey', 'altKey', 'button']) {
    let stopped = false;
    p.el('tr-panel').listeners.click.forEach(fn => fn({ [key]: key === 'button' ? 1 : true, preventDefault: () => { stopped = true; },
      target: { closest: s => (s === 'a[href^="#"]' ? { getAttribute: () => '#tr-c-OLY' } : null) } }));
    assert.equal(stopped, false, key);
  }
});

test('an address with a club’s anchor arrives with that club open', async () => {
  const p = await openPage({ page: 'transfers.html', body: 'tr-body', title: 'tr-title' }, '?season=2025', FILES,
    { location: { search: '?season=2025', hash: '#tr-c-PAN', pathname: '/transfers.html' } });
  assert.equal(p.el('tr-b-PAN').attrs['aria-expanded'], 'true');
  assert.ok(p.el('tr-c-PAN').scrolls.length);
});
