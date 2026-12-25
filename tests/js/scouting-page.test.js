/* The Scouting Report page as a whole (page-harness.js). The players and numbers are made up, so nothing here changes
   with the games being played. */
const test = require('node:test');
const assert = require('node:assert/strict');
const { open: openPage } = require('./page-harness.js');

const pl = (c, n, t, asd, used, more = {}) => Object.assign({
  c, n, t, age: 33, s: 2040, gp: 18, mpg: 25.7, pts: 10.9, v: { asd, used, f3: 0.61, efg: 0.574, ftr: 0 }, p: { tov: 0.696, oreb: 0.14, dreb: 0.624 },
  l: { s: 2040, v: { f3: 0.61, reb36: 4.7, ast36: 2.7, asd, used, pts36: 15.3, mpg: 25.7, p3: 0.372 } },
}, more);
const club = () => ({ fg3_rate: [40.7, 13, 20], efg: [57.1, 1, 20], tov_rate: [17.1, 9, 20], oreb_rate: [33, 7, 20], dreb_rate: [68.9, 8, 20], fta_rate: [33.9, 6, 20], gp: 19 });
const row = k => ({ k, a: 0.036, b: 0.932, lo: -0.092, hi: 0.101, n: 439, inside: 0.8 });
const move = (when, group, kind, n, less) => ({ when, group, kind, n, less, min: [-6.6, -17.8, -1], pts: [-4.1, -7.7, -1.8] });
const INDEX = {
  season: 2040, over: false,
  players: [
    pl('1', 'LOYD, JORDAN', 'IST', 0.68, 0.18),
    pl('2', 'WARD, TYSON', 'OLY', 0.67, 0.18),
    pl('3', 'JOSEPH, CORY', 'OLY', 0.6, 0.19),
    pl('4', 'FAR, AWAY', 'OLY', 0.1, 0.3, { s: 2039 }),
    pl('5', 'OLD, NUMBERS', 'MAD', 0.9, 0.1, { s: 2039, l: null, age: null, mpg: 12,
      b: { f3: 0.61, reb36: 4.7, ast36: 2.7, asd: 0.9, used: 0.1, pts36: 14.9, mpg: 12, p3: null } }),
  ],
  clubs: { IST: club(), OLY: club(), MAD: club() },
  sd: { asd: 0.2, used: 0.05, f3: 0.2 },
  lasting: ['f3', 'reb36', 'ast36', 'asd', 'used', 'pts36', 'mpg', 'p3'].map(row),
  after: ['during', 'between'].flatMap(w => ['low', 'high'].flatMap(g => [move(w, g, 'moved', w === 'during' ? 17 : 463, w === 'during' ? 17 : 347), move(w, g, 'stayed', 1432, 816)])),
};
const player = code => ({ c: code, seasons: [
  { s: 2039, t: ['RED'], gp: 30, mpg: 20, asd: [3, 7], lg: 0.55, shots: [] },
  { s: 2040, t: ['IST', 'MAD'], gp: 18, mpg: 25.7, asd: [47, 69], lg: 0.558, shots: [[-213, 75, 1], [144, 796, 0], [0, 40, 1]] },
] });
const FILES = { 'scouting/index.json': INDEX, 'scouting/1.json': player('1'), 'scouting/2.json': player('2'), 'scouting/5.json': player('5') };

const open = (search, files, extra) => openPage({ page: 'scouting.html', body: 'sc-body' }, search, Object.assign({}, FILES, files), extra);
/* The index with `n` more players of this season's numbers, spread over the map. */
const crowd = n => Object.assign({}, INDEX, { players: INDEX.players.concat(Array.from({ length: n },
  (_, i) => pl('c' + i, 'CROWD' + i + ', C', 'MAD', 0.15 + 0.06 * i, 0.12 + 0.012 * (i % 8), { pts: 1 }))) });
const textOf = html => html.replace(/<span class="team-badge"[^>]*>[^<]*<\/span>/g, '').replace(/<title>[\s\S]*?<\/title>/g, '').replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ');
const fire = (p, id, type, event) => p.el(id).listeners[type].forEach(fn => fn(Object.assign({ preventDefault() {} }, event)));
const inner = (p, id) => (p.el(id) ? p.el(id).innerHTML : '');
const all = p => p.body + inner(p, 'sc-one') + inner(p, 'sc-map');
const clean = p => { assert.doesNotMatch(all(p), /undefined|NaN|>null|\bnull\b|\[object/); assert.deepEqual(p.errors, []); };
const settle = async () => { for (let i = 0; i < 20; i++) await new Promise(r => setImmediate(r)); };
const type = (p, text) => { p.el('sc-search').value = text; fire(p, 'sc-search', 'input', {}); };
const pick = (p, code) => fire(p, 'sc-results', 'click', { target: { closest: () => ({ dataset: { code } }) } });
const parts = p => ['sc-how-h', 'sc-fit-h', 'sc-beside-h', 'sc-lasts-h', 'sc-after-h'].filter(id => p.body.includes('id="' + id + '"'));

test('no parameters: every player\u2019s role, a few names, no pairing, no player file asked for', async () => {
  const p = await open('');
  assert.deepEqual(parts(p), ['sc-fit-h']);
  assert.deepEqual(p.asked.filter(f => /^scouting\//.test(f)), ['scouting/index.json']);
  const map = inner(p, 'sc-map');
  assert.equal((map.match(/<circle[^>]*class="sc-dot[^"]*"/g) || []).length, 5);
  assert.equal((map.match(/<title>/g) || []).length, 5);
  assert.match(textOf(p.body), /Every player.s role/);
  assert.doesNotMatch(p.body, /Where he/);
  assert.doesNotMatch(map, /class="sc-name/);   // only three with this season's numbers
  assert.doesNotMatch(textOf(p.body), /Named:/);
  assert.match(textOf(p.body), /pick a player/i);
  assert.deepEqual(p.replaced, []);
  clean(p);
});

test('player and club: five parts, the club players named, the two closest', async () => {
  const p = await open('?player=1&team=OLY');
  assert.deepEqual(parts(p), ['sc-how-h', 'sc-fit-h', 'sc-beside-h', 'sc-lasts-h', 'sc-after-h']);
  const text = textOf(p.body);
  assert.match(text, /Jordan Loyd/);
  assert.match(text, /33, Anadolu Efes/);
  assert.match(text, /10\.9 points 26 minutes 18 games/);
  assert.match(text, /2040-41 so far/);
  assert.match(text, /By assisted baskets, plays used and threes, his role is most like Ward ?.s and Joseph ?.s ?\./);
  assert.match(text, /Where he.d fit/);
  assert.doesNotMatch(text, /closest/);
  assert.match(inner(p, 'sc-map'), /<text[^>]*class="sc-name[^>]*>Ward</);
  assert.match(inner(p, 'sc-map'), /<text[^>]*class="sc-name sc-him"[^>]*>Loyd</);
  assert.match(text, /40\.7% 13th of 20 61\.0%/);
  assert.match(text, /ahead of more than 6 in 10 listed players/);
  assert.match(text, /0\.0%/);   // his free throws are 0, not a dash
  assert.match(text, /439 moves since 2007-08/);
  assert.match(text, /from 439 moves/);
  assert.doesNotMatch(text, /movers|players who changed/);
  assert.match(text, /Now 61%/);
  assert.doesNotMatch(text, /three-point tries/);
  assert.match(text, /It starts from his numbers of 2040-41 so far\./);
  assert.match(text, /Moved during a season 17 moves few cases 17 of 17 scored less\. Typical change \u22124\.1 points a game \(8 in 10 between \u22127\.7 and \u22121\.8\)/);
  assert.match(text, /Stayed [^.]*1,432 player seasons 816 of 1,432 scored less/);
  assert.match(p.body, /about\.html#scouting/);
  const one = textOf(inner(p, 'sc-one'));
  assert.match(one, /68% 47 of 69 baskets/);
  assert.match(one, /too few \(7 baskets\)/);
  assert.match(one, /2040-41: 3 shots, 2 made/);
  assert.equal((inner(p, 'sc-one').match(/class="sc-made"/g) || []).length, 2);
  assert.equal((inner(p, 'sc-one').match(/class="sc-missed"/g) || []).length, 1);
  clean(p);
});

test('a player alone: parts 1, 4 and 5 and the map without club names', async () => {
  const p = await open('?player=1');
  assert.deepEqual(parts(p), ['sc-how-h', 'sc-fit-h', 'sc-lasts-h', 'sc-after-h']);
  assert.doesNotMatch(inner(p, 'sc-map'), />Ward<\/text>/);
  assert.doesNotMatch(p.body, /most like/);
  clean(p);
});

test('his own club in the address is ignored and the address corrected', async () => {
  const p = await open('?player=1&team=IST');
  assert.deepEqual(parts(p), ['sc-how-h', 'sc-fit-h', 'sc-lasts-h', 'sc-after-h']);
  assert.deepEqual(p.replaced, ['?player=1']);
  assert.doesNotMatch(inner(p, 'sc-team'), /value="IST"/);
  const q = await open('?player=nobody&team=XXX');
  assert.deepEqual(parts(q), ['sc-fit-h']);
  assert.deepEqual(q.replaced, ['/scouting.html']);
});

test('the index fails: the load-failed box', async () => {
  const p = await open('?player=1', { 'scouting/index.json': null });
  assert.match(p.body, /Couldn.{1,6}t load the data/);
  assert.equal(p.el('sc-controls').hidden, true);
});

test('the player file fails: parts 2 to 5 are still there', async () => {
  const p = await open('?player=1&team=OLY', { 'scouting/1.json': null });
  assert.deepEqual(parts(p), ['sc-how-h', 'sc-fit-h', 'sc-beside-h', 'sc-lasts-h', 'sc-after-h']);
  assert.match(inner(p, 'sc-one'), /Couldn.{1,6}t load the data/);
  assert.match(inner(p, 'sc-map'), /<svg/);
});

test('two quick picks: a late first file does not overwrite the page', async () => {
  const waiting = {};
  const fetch = url => {
    const f = url.replace(/^data\//, '');
    const answer = data => ({ ok: true, json: async () => data });
    if (/^scouting\/\d/.test(f)) return new Promise(done => { waiting[f] = () => done(answer(FILES[f])); });
    return Promise.resolve(f in FILES ? answer(FILES[f]) : { ok: false, status: 404 });
  };
  const p = await open('', {}, { fetch });
  type(p, 'loyd');
  assert.match(inner(p, 'sc-results'), /data-code="1"/);
  pick(p, '1');
  type(p, 'ward');
  pick(p, '2');
  assert.deepEqual(p.replaced, ['?player=1', '?player=2']);
  waiting['scouting/2.json']();
  await settle();
  const second = inner(p, 'sc-one');
  assert.match(textOf(second), /2040-41: 3 shots/);
  waiting['scouting/1.json']();
  await settle();
  assert.equal(inner(p, 'sc-one'), second);
  assert.match(textOf(inner(p, 'sc-body')), /Tyson Ward/);
});

test('picking: from the search with Enter, from the map by dot or by the nearest tap; the club menu', async () => {
  const p = await open('?team=OLY');
  type(p, 'jord');
  fire(p, 'sc-search', 'keydown', { key: 'Enter' });
  await settle();
  assert.deepEqual(p.replaced, ['?player=1&team=OLY']);
  const q = await open('');
  fire(q, 'sc-body', 'click', { target: { closest: s => (s === '[data-c]' ? { dataset: { c: '2' } } : null) } });
  assert.deepEqual(q.replaced, ['?player=2']);
  const r = await open('');
  const at = /<circle[^>]*class="sc-dot[^"]*"[^>]*cx="([\d.]+)" cy="([\d.]+)"[^>]*><title>Jordan Loyd/.exec(inner(r, 'sc-map'));
  const svg = { getBoundingClientRect: () => ({ left: 10, top: 20 }) };
  fire(r, 'sc-body', 'click', { clientX: 10 + +at[1] + 1, clientY: 20 + +at[2], target: { closest: s => (s === 'svg.sc-role' ? svg : null) } });
  assert.deepEqual(r.replaced, ['?player=1']);
  /* dots lie on each other: the one nearest the tap counts, not the one on top */
  const u = await open('');
  fire(u, 'sc-body', 'click', { clientX: 10 + +at[1], clientY: 20 + +at[2], target: { closest: s => (s === 'svg.sc-role' ? svg : s === '[data-c]' ? { dataset: { c: '2' } } : null) } });
  assert.deepEqual(u.replaced, ['?player=1']);
  r.el('sc-team').value = 'OLY';
  fire(r, 'sc-team', 'change', {});
  assert.equal(r.replaced[r.replaced.length - 1], '?player=1&team=OLY');
  assert.ok(inner(r, 'sc-body').includes('id="sc-beside-h"'));
});

test('last season\u2019s numbers carry their label; without a lasting season there are numbers but no ranges', async () => {
  const p = await open('?player=5&team=OLY');
  const text = textOf(p.body);
  assert.match(text, /2039-40 numbers/);
  assert.match(text, /needs 12 games, 240 minutes and 40 baskets/);
  assert.doesNotMatch(p.body, /class="sc-range"/);
  for (const label of ['Threes, share of shots', 'Rebounds per 36', 'Assists per 36', 'Baskets assisted, share', 'Share of team', 'Points per 36', 'Minutes a game'])
    assert.ok(textOf(p.body).split('What usually lasts')[1].split('After such moves')[0].includes(label), label);
  assert.match(text, /Threes, share of shots 2039-40: 61%/);
  assert.match(text, /Points per 36 minutes 2039-40: 14\.9/);
  assert.match(text, /No three-point %: under 50 three-point tries\./);
  assert.match(text, /as he does \(12\.0 in 2039-40\)/);
  assert.match(text, /under 20 minutes/);
  assert.match(text, /shown with 2039-40 numbers: Far\./);   // a club player with last season's numbers
  clean(p);
});

test('after the final the page says the season is over, and calls it by its name', async () => {
  const index = Object.assign(crowd(9), { over: true });
  for (const search of ['', '?team=OLY', '?player=1&team=OLY', '?player=5&team=OLY', '?player=1']) {
    const p = await open(search, { 'scouting/index.json': index });
    const text = textOf(p.body);
    assert.match(text, /The 2040-41 season is over/, search);
    assert.doesNotMatch(all(p), /so far|\byet\b|this season|\bnow\b|until then/i, search);
    clean(p);
  }
  const p = await open('?player=1&team=OLY', { 'scouting/index.json': index });
  assert.match(textOf(p.body), /2040-41: 61%/);
  assert.match(textOf(p.body), /Not enough in 2040-41, so shown with 2039-40 numbers: Far\./);
  assert.match(textOf((await open('', { 'scouting/index.json': index })).body), /Named: some of the top scorers of 2040-41\./);
});

test('the club\u2019s games stand in the table header beside its season', async () => {
  const p = await open('?player=1&team=OLY');
  const head = /<thead>.*?<\/thead>/.exec(p.body)[0];
  assert.match(textOf(head), /Olympiacos 2040-41 so far, 19 games .*Loyd 2040-41 so far, 18 games/);
});

test('numbers from two clubs: the card says so and names them', async () => {
  const players = [Object.assign({}, INDEX.players[0], { tm: ['MAD', 'IST'] })].concat(INDEX.players.slice(1));
  const p = await open('?player=1', { 'scouting/index.json': Object.assign({}, INDEX, { players }) });
  const card = textOf(/<section class="cl-card sc-ident".*?<\/section>/s.exec(p.body)[0]);
  assert.match(card, /These numbers cover both clubs: Real Madrid and Anadolu Efes\./);
  assert.doesNotMatch(textOf((await open('?player=1')).body), /cover both clubs/);
  clean(p);
});

test('a pick from the search takes the focus off the field; a pick from the map does not touch it', async () => {
  const p = await open('');
  type(p, 'jord');
  assert.match(inner(p, 'sc-results'), /<button type="button" class="sc-result" role="option" tabindex="-1"/);
  fire(p, 'sc-search', 'keydown', { key: 'Enter' });
  assert.equal(p.el('sc-search').blurred, true);
  const q = await open('');
  type(q, 'ward');
  pick(q, '2');
  assert.equal(q.el('sc-search').blurred, true);
  const r = await open('');
  fire(r, 'sc-body', 'click', { target: { closest: s => (s === '[data-c]' ? { dataset: { c: '2' } } : null) } });
  assert.equal(r.el('sc-search').blurred, undefined);
});

test('ranges from last season\u2019s numbers name the season, not "now", also for a player with this season\u2019s numbers elsewhere', async () => {
  const lucic = pl('1', 'LUCIC, VLADIMIR', 'IST', 0.68, 0.18, { l: { s: 2039, v: { f3: 0.5, reb36: 4, ast36: 2, asd: 0.6, used: 0.2, pts36: 14.3, mpg: 24, p3: null } } });
  const p = await open('?player=1', { 'scouting/index.json': Object.assign({}, INDEX, { players: [lucic].concat(INDEX.players.slice(1)) }) });
  const lasts = textOf(p.body).split('What usually lasts')[1].split('After such moves')[0];
  assert.match(lasts, /2039-40: 14\.3 . after a move/);
  assert.doesNotMatch(lasts, /\bnow\b/i);
  assert.match(lasts, /No three-point %: under 50 three-point tries\./);
  assert.match(textOf(p.body), /as he does \(25\.7\)/);
  clean(p);
});

test('the search list: the arrow keys name the active option for screen readers', async () => {
  const p = await open('');
  type(p, 'j');
  const input = p.el('sc-search');
  assert.equal(input.attrs['aria-activedescendant'], undefined);
  fire(p, 'sc-search', 'keydown', { key: 'ArrowDown' });
  const first = input.attrs['aria-activedescendant'];
  assert.ok(inner(p, 'sc-results').includes('id="' + first + '"'));
  fire(p, 'sc-search', 'keydown', { key: 'ArrowDown' });
  assert.notEqual(input.attrs['aria-activedescendant'], first);
  fire(p, 'sc-search', 'keydown', { key: 'Escape' });
  assert.equal(input.attrs['aria-activedescendant'], undefined);
});

test('with a club and no player the map names that club\u2019s players', async () => {
  const p = await open('?team=OLY');
  const names = [...inner(p, 'sc-map').matchAll(/<text[^>]*class="sc-name[^"]*"[^>]*>([^<]+)</g)].map(m => m[1]).sort();
  assert.deepEqual(names, ['Far', 'Joseph', 'Ward']);
});

test('early in a season nobody is named yet, and the page does not say so', async () => {
  const players = INDEX.players.map(p => Object.assign({}, p, { s: 2039 }));
  const p = await open('', { 'scouting/index.json': Object.assign({}, INDEX, { players }) });
  assert.doesNotMatch(inner(p, 'sc-map'), /class="sc-name/);
  assert.doesNotMatch(textOf(p.body), /Named:/);
  assert.match(textOf(p.body), /pick a player/i);
  clean(p);
});

test('from 12 players on this season\u2019s numbers the opening map names some of them', async () => {
  const named = async n => open('', { 'scouting/index.json': crowd(n) });
  const eleven = await named(8), twelve = await named(9);
  assert.doesNotMatch(inner(eleven, 'sc-map'), /class="sc-name/);
  assert.match(inner(twelve, 'sc-map'), /<text[^>]*class="sc-name[^>]*>Loyd</);
  assert.doesNotMatch(inner(twelve, 'sc-map'), />Far<\/text>/);   // last season's numbers
  assert.match(textOf(twelve.body), /Named: some of this season.s top scorers\./);
  clean(twelve);
});
