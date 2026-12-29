/* The On/Off page as a whole, for its card "Better shots for teammates" and the second part of it, "Opponents' shots with
   him on court": the real scripts and on/off files (page-harness.js), with a made-up teammate_shots.json and
   shots_allowed.json. */
const test = require('node:test');
const assert = require('node:assert/strict');
const { open, json } = require('./page-harness.js');

const PAGE = { page: 'onoff.html', body: 'oo-content', busy: false };
const TEODOSIC = 'JDR', BIRCH = '007182';
const entry = over => Object.assign({ d: 2.0, r: 0.6, on: 7754, off: 5978, rim: 4.4, three: -1.2, mid: -3.2 }, over);
const FILE = {
  season: 2040, listed: 311, min: 2000, check: {},
  marked: [[BIRCH, 'BIRCH, <KHEM>', -1], [TEODOSIC, 'TEODOSIC, MILOS', 1]],
  players: { [TEODOSIC]: entry({ beyond: true }), [BIRCH]: entry({ d: -1.6, r: 0.8, beyond: true }) },
};
const FILES = { 'teammate_shots.json': FILE, 'shots_allowed.json': null };
const allowed = over => Object.assign({ on: 11557, off: 8360, pts: [-3.9, 1.9, 1], q: [-0.8, 0.4, 1], rim: [-3.3, 1.1, 1] }, over);
const ALLOWED = {
  season: 2040, listed: 376, min: 2000, check: {},
  marked: { pts: [[BIRCH, 'BIRCH, <KHEM>', -1]], q: [], rim: [] },
  players: { [TEODOSIC]: allowed(), [BIRCH]: allowed({ pts: [2.5, 3.0] }) },
};
const BOTH = { 'teammate_shots.json': FILE, 'shots_allowed.json': ALLOWED };
const only = file => ({ 'teammate_shots.json': file, 'shots_allowed.json': null });
const openAt = (query, files = FILES, extra) => open(PAGE, query, files, extra);
const settle = async () => { for (let i = 0; i < 20; i++) await new Promise(r => setImmediate(r)); };
const card = page => page.el('teammates');

test('the card of the chosen player, below the results', async () => {
  const page = await openAt('?code=' + TEODOSIC);
  const c = card(page);
  assert.equal(c.hidden, false);
  assert.match(c.innerHTML, /Better shots for teammates/);
  assert.match(c.innerHTML, /Career, all seasons since 2007-08\. Garbage time is always left out\./);
  assert.match(c.innerHTML, /\+2\.0<\/b> expected points per 50 teammate shots/);
  assert.match(c.innerHTML, /luck alone: about ±0\.6/);
  assert.match(c.innerHTML, /href="about\.html#teammate-shots">Beyond chance<\/a>/);
  assert.match(c.innerHTML, /with him on court against without him/);
  assert.match(c.innerHTML, /Of every 100 teammate shots, how many more or fewer with him on court<\/h3>/);
  assert.match(c.innerHTML, /At the rim<\/span><b>\+4<\/b>/);
  assert.match(c.innerHTML, /Based on 7,754 teammate shots with him on court and 5,978 without\./);
  assert.match(c.innerHTML, /Each teammate is compared with himself/);
  assert.match(c.innerHTML, /2 of 311 players are marked Beyond chance/);
  assert.match(c.innerHTML, /Teammates got better shots<\/h3>[\s\S]*code=JDR#teammates[\s\S]*Teammates got worse shots<\/h3>[\s\S]*code=007182#teammates/);
  assert.doesNotMatch(c.innerHTML, /<khem/i);   // the name comes out in title case
  assert.match(c.innerHTML, /&lt;khem/i);
  assert.equal(c.scrolls, undefined);
  assert.deepEqual(page.errors, []);
});

test('an unlisted player: one line and the marked players, no numbers of his own', async () => {
  const page = await openAt('?code=' + TEODOSIC, only(Object.assign({}, FILE, { players: {} })));
  const html = card(page).innerHTML;
  assert.match(html, /Better shots for teammates/);
  assert.match(html, /No number for this player/);
  assert.match(html, /are marked Beyond chance/);
  assert.doesNotMatch(html, /per 50 teammate shots|Where the change|Based on/);
});

test('season, team and garbage time leave the card as it is; another player changes it', async () => {
  const page = await openAt('?code=' + TEODOSIC);
  const c = card(page), before = c.innerHTML;
  c.innerHTML += '<!-- kept -->';                       // a redraw would lose it (and an open fold-out)
  const seasons = json('onoff/index.json').players[TEODOSIC];
  await page.global.openPlayer({ code: TEODOSIC, season: seasons[0], team: null, filters: [] });
  page.el('oo-garbage').checked = true;
  page.el('oo-garbage').listeners.change.forEach(fn => fn());
  await settle();
  assert.equal(c.innerHTML, before + '<!-- kept -->');
  await page.global.openPlayer({ code: BIRCH, season: null, team: null, filters: [] });
  await settle();
  assert.match(c.innerHTML, /\u22121\.6<\/b>/);
});

test('quick changes of player leave the last one’s card', async () => {
  const page = await openAt('?code=' + TEODOSIC);
  const go = code => page.global.openPlayer({ code, season: null, team: null, filters: [] });
  await Promise.all([go(BIRCH), go(TEODOSIC), go(BIRCH)]);
  await settle();
  assert.match(card(page).innerHTML, /\u22121\.6<\/b>/);
  assert.equal(card(page).hidden, false);
});

test('a player without on/off data takes the card away', async () => {
  const page = await openAt('?code=' + TEODOSIC);
  await page.global.openPlayer({ code: 'NOBODY', season: null, team: null, filters: [] });
  await settle();
  assert.equal(card(page).hidden, true);
  assert.equal(card(page).innerHTML, '');
});

test('a missing or old-shaped file leaves the page as it was', async () => {
  for (const file of [null, { players: {} }, { players: { JDR: { d: 1 } }, marked: 3 }]) {
    const page = await openAt('?code=' + TEODOSIC, only(file));
    assert.match(page.body, /On court, per 100 possessions/);
    assert.equal(card(page).hidden, true);
    assert.deepEqual(page.errors, []);
  }
});

test('a season that cannot be loaded shows no card', async () => {
  const season = Math.max(...json('onoff/index.json').players[TEODOSIC]);
  const page = await openAt('?code=' + TEODOSIC, Object.assign({ [`onoff/${season}.json`]: null }, FILES));
  assert.equal(card(page).hidden, true);
});

test('a link with #teammates scrolls to the card once, and the address drops the hash', async () => {
  const page = await openAt('?code=' + TEODOSIC, FILES,
    { location: { search: '?code=' + TEODOSIC, hash: '#teammates', pathname: '/onoff.html' } });
  assert.equal(card(page).scrolls.length, 1);
  assert.ok(page.replaced.length && !page.replaced.some(url => url.includes('#')));
  await page.global.openPlayer({ code: BIRCH, season: null, team: null, filters: [] });
  await settle();
  assert.equal(card(page).scrolls.length, 1);
});

test('an unmarked player gets the line that says why', async () => {
  const page = await openAt('?code=' + TEODOSIC, only(Object.assign({}, FILE, { players: { [TEODOSIC]: entry({ d: 0.4 }) } })));
  assert.match(card(page).innerHTML, /This could be luck\./);
});

const later = () => { let resolve; const promise = new Promise(r => { resolve = r; }); return { promise, resolve }; };

test('a card file that arrives after another player was chosen draws nothing for the first one', async () => {
  const last = code => Math.max(...json('onoff/index.json').players[code]);
  assert.notEqual(last(BIRCH), last(TEODOSIC));
  const file = later();
  const page = await openAt('?code=' + TEODOSIC, { 'teammate_shots.json': file.promise, 'shots_allowed.json': null, [`onoff/${last(BIRCH)}.json`]: later().promise });
  page.global.openPlayer({ code: BIRCH, season: null, team: null, filters: [] });   // his season never arrives
  file.resolve(FILE);
  await settle();
  assert.equal(card(page).hidden, true);
  assert.equal(card(page).innerHTML, '');
});

test('choosing a player in the search cancels the jump of a link to the card', async () => {
  const file = later();
  const page = await openAt('?code=' + TEODOSIC, only(file.promise),
    { location: { search: '?code=' + TEODOSIC, hash: '#teammates', pathname: '/onoff.html' } });
  const hit = { dataset: { code: BIRCH } };
  page.el('oo-results').listeners.click.forEach(fn => fn({ target: { closest: () => hit } }));
  await settle();
  file.resolve(FILE);
  await settle();
  assert.match(card(page).innerHTML, /\u22121\.6<\/b>/);
  assert.equal(card(page).scrolls, undefined);
});

// ── Opponents' shots with him on court ────────────────────────────────────
const parts = html => html.split('<div id="shots-allowed">');

test('both parts stand in one box, the teammates first', async () => {
  const page = await openAt('?code=' + TEODOSIC, BOTH);
  assert.equal(card(page).hidden, false);
  const [mates, opps] = parts(card(page).innerHTML);
  assert.match(mates, /Better shots for teammates[\s\S]*\+2\.0<\/b>/);
  assert.doesNotMatch(mates, /Opponents' shots/);
  assert.match(opps, /<h2>Opponents' shots with him on court<\/h2>/);
  assert.match(opps, /Opponents score <b>3\.9 points fewer<\/b> per 50 shots/);
  assert.match(opps, /Their shots are worth <b>0\.8 expected points less<\/b> per 50 shots, from where they are taken/);
  assert.match(opps, /<b>3\.3 fewer<\/b> of every 100 shots are at the rim/);
  assert.equal((opps.match(/href="about\.html#shots-allowed">Beyond chance<\/a>/g) || []).length, 3);
  assert.match(opps, /Based on 11,557 opponent shots with him on court and 8,360 without\./);
  assert.match(opps, /<summary>Players marked Beyond chance<\/summary>[\s\S]*Opponents scored less<\/h3>[\s\S]*href="onoff\.html\?code=007182#shots-allowed"/);
  assert.match(opps, /&lt;khem/i);
  assert.doesNotMatch(opps, /<khem/i);
  assert.match(opps, /href="about\.html#shots-allowed">How it works<\/a>/);
  assert.deepEqual(page.errors, []);
});

test('one file missing: the other part alone; both missing: no card', async () => {
  const mates = await openAt('?code=' + TEODOSIC, only(FILE));
  assert.match(card(mates).innerHTML, /Better shots for teammates/);
  assert.doesNotMatch(card(mates).innerHTML, /shots-allowed|Opponents' shots/);
  for (const bad of [null, { players: {} }]) {
    const opps = await openAt('?code=' + TEODOSIC, { 'teammate_shots.json': bad, 'shots_allowed.json': ALLOWED });
    assert.equal(card(opps).hidden, false);
    assert.doesNotMatch(card(opps).innerHTML, /Better shots for teammates/);
    assert.match(card(opps).innerHTML, /^<div id="shots-allowed">[\s\S]*3\.9 points fewer/);
    assert.deepEqual(opps.errors, []);
    const none = await openAt('?code=' + TEODOSIC, { 'teammate_shots.json': null, 'shots_allowed.json': bad });
    assert.equal(card(none).hidden, true);
    assert.equal(card(none).innerHTML, '');
    assert.match(none.body, /On court, per 100 possessions/);
  }
});

test('listed in one part only', async () => {
  const noMates = await openAt('?code=' + TEODOSIC, { 'teammate_shots.json': Object.assign({}, FILE, { players: {} }), 'shots_allowed.json': ALLOWED });
  let [mates, opps] = parts(card(noMates).innerHTML);
  assert.match(mates, /No number for this player: it takes 2,000 teammate shots/);
  assert.match(opps, /3\.9 points fewer/);
  const noOpps = await openAt('?code=' + TEODOSIC, { 'teammate_shots.json': FILE, 'shots_allowed.json': Object.assign({}, ALLOWED, { players: {} }) });
  [mates, opps] = parts(card(noOpps).innerHTML);
  assert.match(mates, /\+2\.0<\/b>/);
  assert.match(opps, /Opponents' shots with him on court/);
  assert.match(opps, /No number for this player: it takes 2,000 opponent shots/);
  assert.match(opps, /Players marked Beyond chance/);
  assert.doesNotMatch(opps, /per 50 shots|Based on/);
});

test('a link with #shots-allowed scrolls to that part once', async () => {
  const at = { location: { search: '?code=' + TEODOSIC, hash: '#shots-allowed', pathname: '/onoff.html' } };
  const page = await openAt('?code=' + TEODOSIC, BOTH, at);
  assert.equal(page.el('shots-allowed').scrolls.length, 1);
  assert.equal(card(page).scrolls, undefined);
  assert.ok(page.replaced.length && !page.replaced.some(url => url.includes('#')));
  await page.global.openPlayer({ code: BIRCH, season: null, team: null, filters: [] });
  await settle();
  assert.equal(page.el('shots-allowed').scrolls.length, 1);
  assert.equal(card(page).scrolls, undefined);
  const without = await openAt('?code=' + TEODOSIC, only(FILE), at);
  assert.equal(card(without).scrolls.length, 1);
});

test('quick changes of player leave the last one’s two parts', async () => {
  const page = await openAt('?code=' + TEODOSIC, BOTH);
  const go = code => page.global.openPlayer({ code, season: null, team: null, filters: [] });
  await Promise.all([go(BIRCH), go(TEODOSIC), go(BIRCH)]);
  await settle();
  const [mates, opps] = parts(card(page).innerHTML);
  assert.match(mates, /\u22121\.6<\/b>/);
  assert.match(opps, /2\.5 points more/);
});

test('one file still on its way: nothing is drawn until both are in', async () => {
  const file = later();
  const page = await openAt('?code=' + TEODOSIC, { 'teammate_shots.json': FILE, 'shots_allowed.json': file.promise });
  assert.ok(page.asked.includes('teammate_shots.json') && page.asked.includes('shots_allowed.json'));
  assert.equal(card(page).hidden, true);
  file.resolve(ALLOWED);
  await settle();
  assert.match(card(page).innerHTML, /Better shots for teammates[\s\S]*Opponents' shots/);
});
