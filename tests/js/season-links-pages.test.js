/* The links into the season pages, on the pages themselves (page-harness.js). Expected seasons come from the data files. */
const test = require('node:test');
const assert = require('node:assert/strict');
const { json, open } = require('./page-harness.js');

const INDEX = 'season_pages/index.json';
const known = new Set(json(INDEX).seasons.map(r => r.season));
const without = () => ({ [INDEX]: null });
const linked = html => [...html.matchAll(/<a [^>]*href="seasons\.html\?season=(\d{4})"/g)].map(m => +m[1]);
const nested = /<a\b(?:(?!<\/a>)[\s\S])*<a\b/;
const bare = html => html.replace(/<a [^>]*href="seasons\.html[^"]*"[^>]*>([\s\S]*?)<\/a>/g, '$1');

const clubs = (q, files) => open({ page: 'clubs.html', body: 'cl-body', title: 'cl-title', sub: 'cl-sub' }, q, files);
const series = (q, files) => open({ page: 'series.html', body: 'series-root' }, q, files);
const records = files => open({ page: 'records.html', body: 'records-content', busy: false }, '', files);

test('a team-season header links to its season', async () => {
  const p = await clubs('?team=OLY&season=2012');
  assert.equal(p.el('cl-season').hidden, false);
  assert.deepEqual(linked(p.el('cl-season').innerHTML), [2012]);
  assert.match(p.el('cl-season').innerHTML, /2012-13 season/);
  assert.deepEqual(p.errors, []);
  for (const q of ['', '?team=OLY', '?team=OLY&season=1989']) assert.equal((await clubs(q)).el('cl-season').hidden, true, q);
});

test('a team-season page is the same without the list of seasons', async () => {
  const p = await clubs('?team=OLY&season=2012', without()), q = await clubs('?team=OLY&season=2012');
  assert.equal(p.el('cl-season').hidden, true);
  assert.equal(p.body, q.body);
  assert.deepEqual(p.errors, []);
});

test('the Series page: the season of the list and of a series', async () => {
  const list = await series('?season=2012');
  assert.deepEqual(linked(list.body), [2012]);
  assert.match(list.body, />The 2012-13 season &rarr;</);
  assert.doesNotMatch(list.body, nested);
  const one = await series('?season=2012&id=final');
  assert.match(one.el('series-hero').innerHTML, /<h2 class="series-title">Final · <a [^>]*href="seasons\.html\?season=2012">2012-13<\/a><\/h2>/);
  assert.deepEqual(one.errors, []);
});

test('the Series page: the stopped season has no playoffs and still its page', async () => {
  const p = await series('?season=2019');
  assert.deepEqual(linked(p.body), [2019]);
});

test('the Series page is the same without the list of seasons', async () => {
  const list = await series('?season=2012', without());
  assert.doesNotMatch(list.body, /seasons\.html|season &rarr;/);
  assert.match(list.body, /series\.html\?season=2012&amp;id=final/);
  const one = await series('?season=2012&id=final', without());
  assert.match(one.el('series-hero').innerHTML, /<h2 class="series-title">Final · 2012-13<\/h2>/);
  assert.deepEqual(one.errors, []);
});

test('Records: best seasons link to their season', async () => {
  const p = await records();
  // a SuproLeague row (its seventh value) leads to its own page, not to the EuroLeague's
  const want = json('current/records.json').season.scoring.filter(r => !r[6]).map(r => parseInt(r[1], 10)).filter(s => known.has(s));
  assert.ok(want.length > 0);
  assert.deepEqual(linked(p.body), want);
  assert.doesNotMatch(p.body, nested);
});

test('Records: each single-game list links the season of each row, never inside the game link', async () => {
  const p = await records(), w = p.global;
  const games = { comebacks: ['renderComebacks', ['overall', 'fourth_quarter', 'postseason']], game_highs: ['renderHighs', ['points', 'rebounds', 'assists', 'threes', 'steals', 'blocks', 'pir']],
    game_winners: ['renderWinners', ['all', 'buzzer_beaters']] };
  for (const [file, [render, lists]] of Object.entries(games)) {
    const d = json('current/' + file + '.json'), html = w[render](d);
    const want = lists.flatMap(k => d[k]).filter(r => !r.comp).map(r => r.season).filter(s => known.has(s));
    assert.ok(want.length > 0, file);
    assert.deepEqual(linked(html), want, file);
    assert.doesNotMatch(html, nested, file);
  }
});

test('Records: the line under a name is in separate parts, so a phone can wrap it without a stray separator', async () => {
  const p = await records(), w = p.global;
  for (const [file, render] of [['comebacks', 'renderComebacks'], ['game_highs', 'renderHighs'], ['game_winners', 'renderWinners']]) {
    const metas = [...w[render](json('current/' + file + '.json')).matchAll(/<span class="p-meta meta-line">(.*)<\/span>\n/g)].map(m => m[1]);
    assert.ok(metas.some(m => m.includes('seasons.html')), file);
    for (const m of metas) assert.ok(m.startsWith('<span>') && !m.replace(/<[^>]*>/g, '').includes('·'), m);
  }
});

test('Records is the same without the list of seasons', async () => {
  const p = await records(without()), q = await records();
  assert.doesNotMatch(p.body, /seasons\.html/);
  assert.equal(p.body, bare(q.body));
  const d = json('current/game_highs.json');
  assert.equal(p.global.renderHighs(d), bare(q.global.renderHighs(d)));
});

test('a season label from the data is escaped', async () => {
  const p = await records(), d = json('current/game_highs.json');
  d.points[0].season_label = '<img src=x>';
  assert.doesNotMatch(p.global.renderHighs(d), /<img src=x/);
});
