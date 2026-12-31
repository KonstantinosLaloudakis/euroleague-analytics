/* The Fouls Drawn page (page-harness.js) on the real files and on made-up ones. */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { DOCS, json, open } = require('./page-harness.js');
const { seasonLabel } = require('../../docs/constants.js');

const SPEC = { page: 'fouls-drawn.html', body: 'fd-body' };
const INDEX = 'fouls_drawn/index.json';
const seasonFile = s => 'fouls_drawn/' + s + '.json';
const index = () => json(INDEX);
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
const load = (search = '', files, extra) => open(SPEC, search, files, extra);
const settle = () => new Promise(r => setTimeout(r, 20));
const list = p => p.el('fd-list').innerHTML;
const rows = html => [...html.matchAll(/<tr class="fd-row[^"]*">[\s\S]*?<\/tr>/g)].map(m => m[0]);
const heads = html => [...html.matchAll(/<th[^>]*scope="col"[^>]*>([\s\S]*?)<\/th>/g)].map(m => m[1].replace(/<[^>]*>/g, '').replace(/ [▲▼]$/, ''));
const listed = s => json(seasonFile(s)).players.filter(p => p.l).length;
const below = html => (html.split('Below the minimum of ')[1] || '');
const pick = async (p, season, wait = true) => {
  const el = p.el('fd-season');
  el.value = String(season);
  el.listeners.change[0]();
  if (wait) await settle();
};
const type = async (p, q) => {
  const el = p.el('fd-search');
  el.value = q;
  el.listeners.input[0]();
  await settle();
};
const click = (p, dataset) => p.el('fd-list').listeners.click[0]({ target: { closest: () => ({ dataset }) } });

/* A made-up player and season. */
const player = (c, n, more) => Object.assign({ c, n, t: ['OLY'], g: 20, m: 500, fd: 50, s: [200, 1300, 13000], k: [20, 5, 25], l: true, exp: 4 }, more);
const made = players => ({ season: 2025, games: 100, min: 300, players });

test('the real files: findings, the newest listed season, 50 rows and the rest on request', async () => {
  const d = index(), p = await load();
  assert.deepEqual(p.errors, []);
  for (const text of Object.values(d.findings)) assert.ok(p.body.includes(esc(text)), text);
  const s = d.seasons[0];
  assert.equal(p.el('fd-season').value, String(s));
  assert.equal(rows(list(p)).length, Math.min(50, listed(s)));
  assert.equal(list(p).includes('Show all ' + listed(s)), listed(s) > 50);   // early in a season fewer are listed
  assert.deepEqual(heads(list(p)), ['#', 'Player', 'Per 40 min', 'Difference', 'Expected from role', 'Fouls drawn', 'Minutes', 'Led to free throws', 'Offensive fouls', 'Neither']);
  assert.ok(list(p).includes('Listed: at least ' + json(seasonFile(s)).min + ' minutes. Expected from role: what players with similar shots, assists, turnovers and offensive rebounds draw on average.'));
  assert.ok(list(p).includes('This says how often he is fouled, not why. His style, his strength and how referees see him all play a part, and the numbers cannot separate them.'));
  assert.ok(list(p).includes('± is how far luck could have moved the figure per 40 minutes. Figures are rounded, so a difference can look 0.1 off.'));
  assert.ok(p.body.includes('href="the-bonus.html"') && p.body.includes('href="about.html#fouls-drawn"'));
  assert.ok(!/undefined|NaN|>null</.test(p.body + list(p)));
  click(p, { act: 'all' });
  assert.equal(rows(list(p)).length, listed(s));
  assert.ok(!list(p).includes('Show all'));
  assert.deepEqual(p.asked.filter(f => f.startsWith('fouls_drawn/')), [INDEX, seasonFile(s)], 'only what is shown is loaded');
});

test('the season menu: Careers first, then every season, "so far" on the open one', async () => {
  const d = Object.assign(index(), { open: true }), p = await load('', { [INDEX]: d });
  const options = [...p.body.matchAll(/<option value="([^"]+)"[^>]*>([^<]*)<\/option>/g)];
  assert.deepEqual(options.map(o => o[1]), ['career', ...d.all.map(String)]);
  assert.equal(options[0][2], 'Careers');
  assert.match(options[1][2], / so far$/);
  assert.ok(!/ so far$/.test(options[2][2]));
});

test('findings that are absent are left out', async () => {
  const d = index();
  const role = d.findings.role;
  delete d.findings.role;
  const p = await load('', { [INDEX]: d });
  assert.ok(!p.body.includes(esc(role)) && p.body.includes(esc(d.findings.lasts)));
  assert.ok(!/undefined/.test(p.body));
});

test('a traded player is one row with both clubs', async () => {
  const p = await load('?season=2025', { [seasonFile(2025)]: made([player('T1', 'DOE, JOHN', { t: ['PAN', 'OLY'] })]) });
  const all = rows(list(p));
  assert.equal(all.length, 1);
  assert.ok(all[0].includes('clubs.html?team=PAN&amp;season=2025') && all[0].includes('clubs.html?team=OLY&amp;season=2025'), all[0]);
});

test('in Careers the club logos are pictures, not links', async () => {
  const p = await load('?season=career');
  const first = rows(list(p))[0];
  assert.ok(first.includes('class="team-logo'), first);
  assert.ok(!first.includes('clubs.html'), first);
  assert.ok(first.includes('player.html?code='), 'the name still opens the player');
  assert.match(first, /class="fd-who fd-career"/);
});

test('a club without a logo or a page does not break the row', async () => {
  const p = await load('?season=2025', { [seasonFile(2025)]: made([player('T1', 'DOE, JOHN', { t: ['ZZZ'] })]) });
  assert.equal(rows(list(p)).length, 1);
  assert.deepEqual(p.errors, []);
});

test('nobody listed yet: the page opens on the last season with listed players, and the new one says why it is empty', async () => {
  const d = Object.assign(index(), { open: true });
  const next = d.all[0] + 1;
  d.all = [next, ...d.all];
  const empty = { season: next, games: 10, min: 20, players: [player('T1', 'DOE, JOHN', { g: 2, m: 50, l: false, exp: null })] };
  const files = { [INDEX]: d, [seasonFile(next)]: empty };
  const p = await load('', files);
  assert.equal(p.el('fd-season').value, String(d.seasons[0]));
  assert.ok(p.body.includes('<option value="' + next + '">' + seasonLabel(next) + ' so far</option>'));
  const q = await load('?season=' + next, files);
  assert.ok(list(q).includes('Nobody has reached the minimum of 20 minutes yet (and 5 games).'), list(q));
  assert.equal(rows(list(q)).length, 0);
  await type(q, 'doe');
  assert.equal(rows(below(list(q))).length, 1);
  await type(q, 'zzz');
  const sentence = 'No player of ' + seasonLabel(next) + ' by that name.';
  assert.ok(list(q).includes(sentence));
  assert.ok(!list(q).includes('Nobody has reached'), list(q));
  assert.equal(q.el('fd-status').textContent, sentence);
});

test('a player below the minimum: his own numbers, no rank, also in small letters and without accents', async () => {
  const files = { [seasonFile(2025)]: made([player('T1', 'DOE, JOHN'), player('T2', 'DONČIĆ, LUKA', { g: 4, m: 80, fd: 20, l: false, exp: null })]) };
  const p = await load('?season=2025', files);
  assert.equal(rows(list(p)).length, 1);
  assert.ok(!list(p).includes('Below the minimum'));
  await type(p, 'doncic');
  assert.ok(list(p).includes('Below the minimum of 300 minutes'));
  const found = rows(below(list(p)));
  assert.equal(found.length, 1);
  assert.match(found[0], /<td class="rk"><\/td>/);
  assert.ok(found[0].includes('10.0'), 'per 40 minutes');
  assert.ok(!found[0].includes('±'), 'no luck range under five games');
  assert.ok(found[0].includes('<td class="fd-diff">–</td>'));
  assert.ok(!/No player/.test(list(p)));
});

test('a search keeps the rank of the whole list, and says when nobody is found', async () => {
  const files = { [seasonFile(2025)]: made([player('T1', 'DOE, JOHN', { fd: 90 }), player('T2', 'ROE, RICHARD')]) };
  const p = await load('?season=2025', files);
  await type(p, 'roe');
  assert.equal(rows(list(p)).length, 1);
  assert.match(rows(list(p))[0], /<td class="rk">2<\/td>/);
  await type(p, 'zzz');
  assert.ok(list(p).includes('No player of 2025-26 by that name.'));
  assert.ok(!list(p).includes('<table'));
  const c = await load('?season=career&q=zzz');
  assert.ok(list(c).includes('No career of 2,000 minutes or more by that name since 2000-01.'), list(c));
});

test('the search of the address is in the box, and careers take it', async () => {
  const p = await load('?season=career&q=Nadir%20Hifi');
  assert.equal(p.el('fd-search').value, 'Nadir Hifi');
  assert.equal(rows(list(p)).length, 1);
  assert.ok(p.asked.includes('fouls_drawn/career.json'));
  assert.ok(list(p).includes('since 2007-08'));
  assert.ok(list(p).includes('a dash means fewer than 2,000 minutes in seasons with complete play-by-play.'), list(p));
});

test('a season says what a dash in the kinds means, only when a row on show has one', async () => {
  const sentence = 'A dash means that the play-by-play of one of his games is missing.';
  const gap = { [seasonFile(2025)]: made([player('T1', 'DOE, JOHN'), player('T2', 'ROE, RICHARD', { k: null })]) };
  const p = await load('?season=2025', gap);
  assert.ok(list(p).includes(sentence), list(p));
  await type(p, 'doe');
  assert.ok(!list(p).includes(sentence), 'the row with the dash is not on show');
  const q = await load('?season=2025', { [seasonFile(2025)]: made([player('T1', 'DOE, JOHN')]) });
  assert.ok(!list(q).includes(sentence));
  const old = await load('?season=2003', { [seasonFile(2003)]: made([player('T1', 'DOE, JOHN', { k: null })]) });
  assert.ok(!list(old).includes(sentence), 'no kinds before play-by-play');
});

test('quick changes of season while a file loads slowly: the last choice wins', async () => {
  const p = await load();
  const held = new Map(), real = p.global.fetch;
  p.global.fetch = url => new Promise(go => held.set(url, () => go(real(url))));
  await pick(p, 2015, false);
  await pick(p, 2014, false);
  assert.ok(list(p).includes('Loading'));
  held.get('data/' + seasonFile(2014))();
  await settle();
  const shown = list(p);
  held.get('data/' + seasonFile(2015))();
  await settle();
  assert.equal(list(p), shown);
  assert.equal(rows(shown).length, Math.min(50, listed(2014)));
  assert.match(p.el('fd-status').textContent, /2014-15/);
});

test('one season failing leaves the menu usable, and it can be asked for again', async () => {
  const files = { [seasonFile(2015)]: null };
  const p = await load('', files);
  await pick(p, 2015);
  assert.ok(list(p).includes('This season couldn’t be loaded.'));
  assert.ok(list(p).includes('Try again'));
  assert.equal(p.el('fd-status').textContent, 'This season couldn’t be loaded.');
  await pick(p, 2014);
  assert.equal(rows(list(p)).length, Math.min(50, listed(2014)));
  delete files[seasonFile(2015)];
  await pick(p, 2015);
  assert.equal(rows(list(p)).length, Math.min(50, listed(2015)));
  assert.equal(p.asked.filter(f => f === seasonFile(2015)).length, 2);
  const q = await load('?season=2015', Object.assign(files, { [seasonFile(2015)]: null }));
  delete files[seasonFile(2015)];
  click(q, { act: 'retry' });
  await settle();
  assert.ok(q.el('fd-season').focused, 'the button is gone: the keyboard is on the season menu');
  assert.equal(rows(list(q)).length, Math.min(50, listed(2015)));
});

test('a season file without a list of players counts as failed', async () => {
  for (const file of [{}, { players: null }, null]) {
    const p = await load('?season=2025', { [seasonFile(2025)]: file === null ? 'x' : file });
    assert.ok(list(p).includes('This season couldn’t be loaded.'), JSON.stringify(file) + list(p));
  }
});

test('without the index the page says it could not load', async () => {
  const p = await load('', { [INDEX]: null });
  assert.ok(p.body.includes('error-state'));
});

test('names and search text with markup are escaped', async () => {
  const bad = '<IMG SRC=X>, "A&B"';
  const p = await load('?season=2025&q=' + encodeURIComponent('"><u>'), { [seasonFile(2025)]: made([player('T1', bad)]) });
  assert.ok(!(p.body + list(p)).includes('<u>'), 'the search text is not written into the page');
  await type(p, '');
  assert.ok(!/<img src=x/i.test(list(p)), list(p));
  assert.ok(/&lt;img/i.test(list(p)));
});

test('the address follows the choices, and one column only has aria-sort', async () => {
  const p = await load();
  const sorted = () => [...list(p).matchAll(/<th[^>]* aria-sort="(\w+)"[^>]*><button type="button" data-sort="(\w+)"/g)].map(m => m[2] + ' ' + m[1]);
  assert.deepEqual(sorted(), ['per40 descending']);
  click(p, { sort: 'fd' });
  assert.deepEqual(sorted(), ['fd descending']);
  click(p, { sort: 'fd' });
  assert.deepEqual(sorted(), ['fd ascending']);
  assert.equal(p.replaced.at(-1), 'fouls-drawn.html?season=' + index().seasons[0] + '&sort=fd&asc=1');
  await pick(p, 2015);
  assert.equal(p.replaced.at(-1), 'fouls-drawn.html?season=2015&sort=fd&asc=1');
  await type(p, 'a b');
  assert.equal(p.replaced.at(-1), 'fouls-drawn.html?season=2015&sort=fd&asc=1&q=a+b');
  await type(p, '');
  click(p, { sort: 'ft' });
  assert.deepEqual(sorted(), ['ft descending']);
  await pick(p, 2003);
  assert.deepEqual(sorted(), ['per40 descending'], 'no kinds before play-by-play');
});

test('before play-by-play the three kinds are not shown, and a sentence says why', async () => {
  const p = await load('?season=2003');
  assert.deepEqual(heads(list(p)), ['#', 'Player', 'Per 40 min', 'Difference', 'Expected from role', 'Fouls drawn', 'Minutes']);
  assert.ok(list(p).includes('play-by-play, which starts in 2007-08'));
});

test('More columns is a toggle', async () => {
  const p = await load(), button = p.el('fd-more');
  assert.match(p.body, /id="fd-more"[^>]*aria-pressed="false"/);
  assert.ok(!list(p).includes('show-more'));
  button.listeners.click[0]();
  assert.equal(button.attrs['aria-pressed'], 'true');
  assert.ok(list(p).includes('fd-table show-more'));
});

test('none of the forbidden words, and no "Beyond chance", in the page\u2019s files', () => {
  for (const f of ['fouls-drawn.html', 'fouls-drawn.js', 'fouls-drawn-core.js']) {
    const text = fs.readFileSync(path.join(DOCS, f), 'utf8');
    assert.ok(!/flop|\bearns?\b|\bsells?\b|protected|gets the calls|\bshould\b|deserve|beyond chance/i.test(text), f);
  }
});

test('the expected figure reads as the tenth of its unrounded value', async () => {
  const p = await load('?season=2025', { [seasonFile(2025)]: made([player('T1', 'DOE, JOHN', { exp: 7.3533 })]) });
  assert.ok(rows(list(p))[0].includes('<td class="fd-extra">7.4</td>'), rows(list(p))[0]);
});

test('a finished season: every expected figure on the page is the fit of the index, rounded once', async () => {
  const season = 2025, file = json(seasonFile(season)), b = index().fit.b;
  const p = await load('?season=' + season);
  click(p, { act: 'all' });
  const shown = new Map(rows(list(p)).map(r => [r.match(/player\.html\?code=([^"&]+)/)[1],
    r.match(/<td class="fd-extra">([^<]*)<\/td>/)[1]]));
  const roles = ['fg2a', 'fg3a', 'ast', 'tov', 'oreb'];
  const wrong = file.players.filter(x => x.l).filter(x => {
    const exp = roles.reduce((v, role, i) => v + b[i + 1] * (x.r[i] / x.m * 40 - file.inputs[role]), file.league.fd + b[0]);
    return shown.get(x.c) !== exp.toFixed(1);
  });
  assert.deepEqual(wrong.map(x => x.n), []);
});

const HIDDEN = ['exp', 'fd', 'm', 'ft', 'off', 'other'];
const pressed = p => p.el('fd-more').attrs['aria-pressed'];
const toggle = p => p.el('fd-more').listeners.click[0]();

test('sorted by a column that phones hide: More columns starts on', async () => {
  for (const sort of HIDDEN) {
    const p = await load('?season=2025&sort=' + sort);
    assert.equal(pressed(p), 'true', sort);
    assert.ok(list(p).includes('fd-table show-more'), sort);
  }
  for (const search of ['?season=2025', '?season=2025&sort=diff', '?season=2003&sort=ft']) {
    const p = await load(search);
    assert.notEqual(pressed(p), 'true', search);
    assert.ok(!list(p).includes('show-more'), search);
  }
});

test('More columns off while sorted by a hidden column: back to per 40 minutes, highest first', async () => {
  for (const sort of HIDDEN) {
    const p = await load('?season=2025&asc=1&sort=' + sort);
    toggle(p);
    assert.equal(pressed(p), 'false', sort);
    assert.match(list(p), /aria-sort="descending"[^>]*><button type="button" data-sort="per40"/, sort);
    assert.equal(p.replaced.at(-1), 'fouls-drawn.html?season=2025', sort);
  }
  const p = await load('?season=2025&sort=diff&asc=1');
  toggle(p);
  toggle(p);
  assert.match(list(p), /aria-sort="ascending"[^>]*><button type="button" data-sort="diff"/, 'a column on show stays');
});
