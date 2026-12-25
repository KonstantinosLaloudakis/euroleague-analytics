/* The On/Off page as a whole, for its card "Better shots for teammates": the real scripts and on/off files
   (page-harness.js), with a made-up teammate_shots.json. */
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
const FILES = { 'teammate_shots.json': FILE };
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
  const page = await openAt('?code=' + TEODOSIC, { 'teammate_shots.json': Object.assign({}, FILE, { players: {} }) });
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
    const page = await openAt('?code=' + TEODOSIC, { 'teammate_shots.json': file });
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
  const page = await openAt('?code=' + TEODOSIC, { 'teammate_shots.json': Object.assign({}, FILE, { players: { [TEODOSIC]: entry({ d: 0.4 }) } }) });
  assert.match(card(page).innerHTML, /This could be luck\./);
});

const later = () => { let resolve; const promise = new Promise(r => { resolve = r; }); return { promise, resolve }; };

test('a card file that arrives after another player was chosen draws nothing for the first one', async () => {
  const last = code => Math.max(...json('onoff/index.json').players[code]);
  assert.notEqual(last(BIRCH), last(TEODOSIC));
  const file = later();
  const page = await openAt('?code=' + TEODOSIC, { 'teammate_shots.json': file.promise, [`onoff/${last(BIRCH)}.json`]: later().promise });
  page.global.openPlayer({ code: BIRCH, season: null, team: null, filters: [] });   // his season never arrives
  file.resolve(FILE);
  await settle();
  assert.equal(card(page).hidden, true);
  assert.equal(card(page).innerHTML, '');
});

test('choosing a player in the search cancels the jump of a link to the card', async () => {
  const file = later();
  const page = await openAt('?code=' + TEODOSIC, { 'teammate_shots.json': file.promise },
    { location: { search: '?code=' + TEODOSIC, hash: '#teammates', pathname: '/onoff.html' } });
  const hit = { dataset: { code: BIRCH } };
  page.el('oo-results').listeners.click.forEach(fn => fn({ target: { closest: () => hit } }));
  await settle();
  file.resolve(FILE);
  await settle();
  assert.match(card(page).innerHTML, /\u22121\.6<\/b>/);
  assert.equal(card(page).scrolls, undefined);
});
