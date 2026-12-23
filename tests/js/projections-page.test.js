/* The Projections page as a whole (page-harness.js). The players are made up, so nothing here changes with the games being
   played; only the test block is taken from the built file. */
const test = require('node:test');
const assert = require('node:assert/strict');
const { json, open: openPage } = require('./page-harness.js');

const FILE = 'projections.json';
const built = json(FILE);
const CLUBS = ['OLY', 'MAD', 'BAR', 'PAN'];

const values = (k, next) => {
  const one = (exp, now, rest) => (next ? [exp, exp - 3, exp + 3, 9] : [exp, exp - 3, exp + 3, 9, now, rest, rest === null ? null : rest - 2, rest === null ? null : rest + 2]);
  const s = {};
  built.stats.forEach(stat => { s[stat] = one(10 + k / 10, 10 + (k % 2 ? 5 : -5) + k / 10, 11); });
  s.impact = next ? [1.5, -0.7, 3.7, -0.5] : [1.5, -0.7, 3.7, -0.5, k % 2 ? 3 : -3, null, null, null];
  return s;
};
const player = (i, season, next) => Object.assign({ c: i === 0 ? '013380' : 'X' + i, n: i === 0 ? 'FOURNIER, EVAN' : 'PLAYER, N' + i, t: CLUBS[i % 4], age: i === 1 ? null : 30,
  ls: season - 1, why: i === 0 ? { impact: [['age', 33]], pts: [['above']] } : {}, s: values(i, next) }, next ? {} : { gp: 12, mpg: 20 });
const block = (season, n, next) => Array.from({ length: n }, (_, i) => player(i, season, next));

const NONE = [['Z1', 'NEWCOMER, ABE', 'OLY'], ['Z2', 'ROOKIE, BO', 'MAD']];
/* A finished season has no rest of season in the file. */
const noRest = list => list.map(x => Object.assign({}, x, { s: Object.fromEntries(Object.entries(x.s).map(([k, v]) => [k, v.slice(0, 5).concat([null, null, null])])) }));
const nowBlock = over => ({ season: 2040, over, players: over ? noRest(block(2040, 40)) : block(2040, 40), none: NONE });
const nextBlock = { season: 2041, players: block(2041, 30, true) };
const file = (now, next) => ({ [FILE]: Object.assign({}, built, { now, next }) });
const PLAYING = file(nowBlock(false), null), OVER = file(nowBlock(true), nextBlock), ROLLOVER = file(null, nextBlock);

const open = (search, files) => openPage({ page: 'projections.html', body: 'pj-body', title: 'pj-title', sub: 'pj-sub' }, search, files || PLAYING);

const textOf = html => html.replace(/<span class="team-badge"[^>]*>[^<]*<\/span>/g, '').replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ');
const rows = html => html.split('<tr').slice(2).map(r => r.split('</tr>')[0]);
const fire = (p, id, type, target) => p.el(id).listeners[type].forEach(fn => fn({ target }));
const choose = (p, id, value) => fire(p, 'pj-panel', 'change', { id, value });
const tab = (p, key) => fire(p, 'pj-panel-tabs', 'click', { closest: () => ({ dataset: { key } }) });
const showAll = p => fire(p, 'pj-panel', 'click', { closest: () => ({}) });
const panel = p => p.el('pj-panel').innerHTML;
/* As first drawn the results are part of the panel; a choice rewrites them. */
const results = p => p.el('pj-results').innerHTML || panel(p).split(/<div id="pj-results">/)[1];
const card = (p, id) => results(p).split(/(?=<section )/).find(s => s.includes('id="' + id + '"')) || '';
const everything = p => p.body + panel(p) + results(p);
const clean = p => { assert.doesNotMatch(everything(p), /undefined|NaN|>null|\[object/); assert.deepEqual(p.errors, []); };

test('while the season is played: one view, in the order of the design', async () => {
  const p = await open('');
  assert.doesNotMatch(p.body, /role="tablist"/);
  const all = p.body.split('id="pj-panel"')[0] + panel(p) + p.body.split('id="pj-panel"')[1];
  const at = ['pj-intro', 'id="pj-stat"', 'id="pj-up-h"', 'id="pj-down-h"', 'id="pj-all-h"', 'id="pj-test-h"', 'id="pj-none"'].map(x => all.indexOf(x));
  assert.ok(at.every(i => i >= 0), String(at));
  assert.deepEqual(at, at.slice().sort((a, b) => a - b));
  assert.match(p.body, /about\.html#projections/);
  assert.match(textOf(p.body), /PIR is the EuroLeague's own index rating/);
  assert.match(textOf(p.body), /Impact means points per 100 possessions better than an average player/);
  assert.match(textOf(p.body), /8 in 10 players who stay regulars/);
  assert.match(textOf(panel(p)), /Projections for 2041-42 open after the final\./);
  assert.match(textOf(panel(p)), /in any games still to play, shown from 5 games, until the club has fewer than 8 left/);
  assert.match(textOf(card(p, 'pj-all-h')), /8 in 10 players who stay regulars land inside/);
  assert.ok(panel(p).includes('value="pir" selected'));
  assert.match(textOf(card(p, 'pj-up-h')), /Beating expectations/);
  assert.match(textOf(card(p, 'pj-down-h')), /Below expectations/);
  assert.equal(rows(card(p, 'pj-up-h')).length, 8);
  assert.equal(rows(card(p, 'pj-down-h')).length, 8);
  assert.equal(rows(card(p, 'pj-all-h')).length, 25);
  assert.match(card(p, 'pj-all-h'), />Show all 40</);
  assert.deepEqual(p.replaced, []);
  clean(p);
});

test('the list: expected with its range, now, difference and, apart from impact, the rest of the season', async () => {
  const p = await open('?stat=pts');
  const head = textOf(card(p, 'pj-all-h').split('</thead>')[0]);
  assert.match(head, /Player .*Age .*Expected .*Now .*Difference .*Rest of season/);
  showAll(p);
  const all = rows(card(p, 'pj-all-h')).find(r => r.includes('Fournier'));
  assert.match(textOf(all), /7\.0 to 13\.0/);
  assert.match(textOf(all), /9\.0 to 13\.0/);
  assert.match(textOf(all), /Last season was above the usual level/);
  assert.doesNotMatch(textOf(all), /age 33/);   // a reason of another stat
  assert.match(all, /href="player\.html\?code=013380"/);
  clean(p);
});

test('the club\'s logo leads to the season the player spent there, in both views', async () => {
  const played = { season: 2025, over: true, players: block(2025, 4), none: [] };
  const coming = { season: 2026, players: block(2026, 4, true) };
  const p = await open('', file(played, coming));
  const links = () => [...results(p).matchAll(/href="(clubs\.html\?team=OLY[^"]*)"/g)].map(m => m[1]);
  assert.ok(links().length > 0);
  assert.ok(links().every(l => l === 'clubs.html?team=OLY&amp;season=2025'), String(links()));   // next season: last season's club
  const now = await open('', file(Object.assign(played, { over: false }), null));
  const then = [...results(now).matchAll(/href="(clubs\.html\?team=OLY[^"]*)"/g)].map(m => m[1]);
  assert.ok(then.length > 0 && then.every(l => l === 'clubs.html?team=OLY&amp;season=2025'), String(then));
});

test('impact is signed and has no rest of season; a player without an age shows a dash', async () => {
  const p = await open('?stat=impact');
  showAll(p);
  const list = card(p, 'pj-all-h');
  assert.doesNotMatch(textOf(list.split('</thead>')[0]), /Rest of season/);
  assert.match(textOf(list), /\+1\.5/);
  assert.match(textOf(list), /\u22120\.7 to \+3\.7/);
  const noAge = rows(list).find(r => /code=X1"|N1 Player/.test(r));
  assert.match(noAge, /<td class="pj-age">\u2013<\/td>/);
});

test('the age is always under the name for phones; the reason words it differently', async () => {
  const p = await open('?stat=impact');
  showAll(p);
  const list = rows(card(p, 'pj-all-h'));
  assert.ok(list.every(r => r.includes('pj-agein')));
  assert.match(textOf(list.find(r => r.includes('Fournier'))), /Age 30 .*Some decline expected at 33/);
});

test('"Show all" shows everyone and moves focus to the first new row', async () => {
  const p = await open('');
  const links = [];
  const list = p.el('pj-results');
  list.querySelectorAll = sel => {
    assert.match(sel, /pj-list/);
    return Array.from({ length: 40 }, (_, i) => ({ querySelector: () => ({ focus: () => links.push(i) }) }));
  };
  showAll(p);
  assert.equal(rows(card(p, 'pj-all-h')).length, 40);
  assert.doesNotMatch(results(p), /Show all/);
  assert.deepEqual(links, [25]);
});

test('each control redraws and updates the address', async () => {
  const p = await open('');
  choose(p, 'pj-stat', 'pts');
  assert.match(textOf(card(p, 'pj-all-h')), /Rest of season/);
  choose(p, 'pj-team', 'OLY');
  assert.equal(rows(card(p, 'pj-all-h')).length, 10);
  choose(p, 'pj-order', 'now');
  assert.deepEqual(p.replaced, ['?stat=pts', '?stat=pts&team=OLY', '?stat=pts&team=OLY&order=now']);
  choose(p, 'pj-stat', 'impact');
  choose(p, 'pj-team', '');
  choose(p, 'pj-order', 'exp');
  assert.deepEqual(p.replaced.slice(-1), ['?stat=impact']);
  choose(p, 'pj-stat', 'pir');
  assert.deepEqual(p.replaced.slice(-1), ['/projections.html']);
  clean(p);
});

test('an address sets the controls; a bad one gives the usual page', async () => {
  const p = await open('?stat=pts&team=OLY&order=diff');
  assert.ok(['value="pts" selected', 'value="OLY" selected', 'value="diff" selected'].every(x => panel(p).includes(x)));
  assert.equal(rows(card(p, 'pj-all-h')).length, 10);
  for (const q of ['?stat=nope', '?team=XXX', '?view=next', '?order=x&view=x']) {
    const bad = await open(q);
    assert.equal(rows(card(bad, 'pj-all-h')).length, 25, q);
    assert.ok(panel(bad).includes('value="pir" selected'), q);
    clean(bad);
  }
});

test('once it is over: tabs, next season first, and this season as expected against what happened', async () => {
  const p = await open('', OVER);
  assert.match(p.body, /role="tablist"/);
  assert.ok(p.body.indexOf('id="pj-tab-next"') < p.body.indexOf('id="pj-tab-now"'));
  assert.equal(p.el('pj-tab-next').attrs['aria-selected'], 'true');
  assert.match(textOf(panel(p)), /Transfers and retirements are not known/);
  assert.match(textOf(panel(p)), /Only players with 10 games or more and 10 minutes or more a game in 2040-41 are listed\./);
  assert.match(p.el('pj-sub').textContent, /in 2041-42,/);
  assert.match(textOf(panel(p)), /2041-42/);
  assert.doesNotMatch(panel(p), /open after the final/);
  assert.match(textOf(card(p, 'pj-up-h')), /Expected to rise/);
  assert.match(textOf(card(p, 'pj-down-h')), /Expected to decline|No player/);
  const head = textOf(card(p, 'pj-all-h').split('</thead>')[0]);
  assert.match(head, /Player .*Age .*2040-41 .*Projection .*Change/);
  assert.doesNotMatch(head, /Rest of season|Now/);
  assert.equal(p.el('pj-none').hidden, true);
  tab(p, 'now');
  assert.equal(p.el('pj-tab-now').attrs['aria-selected'], 'true');
  assert.match(textOf(panel(p)), /against what happened/);
  const played = textOf(panel(p).split('<thead>').slice(-1)[0].split('</thead>')[0]);
  assert.match(played, /Expected .*Actual .*Difference/);
  assert.doesNotMatch(played, /Rest of season/);
  assert.equal(p.el('pj-none').hidden, false);
  assert.match(p.el('pj-sub').textContent, /in 2040-41,/);
  assert.deepEqual(p.replaced, ['?view=now']);
  const shared = await open('?view=now', OVER);
  assert.match(shared.el('pj-sub').textContent, /in 2040-41,/);
  clean(p);
});

test('after the rollover: next season is the only view', async () => {
  const p = await open('?view=now', ROLLOVER);
  assert.doesNotMatch(p.body, /role="tablist"/);
  assert.match(textOf(panel(p)), /Transfers and retirements are not known/);
  assert.equal(rows(card(p, 'pj-all-h')).length, 25);
  assert.doesNotMatch(p.body, /id="pj-none"/);
  clean(p);
});

test('the first games: no rest of season yet and no surprises, both said in words', async () => {
  const early = nowBlock(false);
  early.players = early.players.map(x => Object.assign({}, x, { gp: 3, s: Object.assign({}, x.s, { pts: x.s.pts.slice(0, 5).concat([null, null, null]) }) }));
  const p = await open('?stat=pts', file(early, null));
  assert.doesNotMatch(textOf(card(p, 'pj-all-h').split('</thead>')[0]), /Rest of season/);
  assert.match(textOf(panel(p)), /from 5 games/);
  assert.match(textOf(card(p, 'pj-up-h')), /once players have played 10 games/);
  assert.equal(rows(card(p, 'pj-up-h')).length, 0);
  clean(p);
});

test('how good are these: the file\'s numbers, weak spots included', async () => {
  const p = await open('');
  const t = built.test, box = textOf(p.body.split('id="pj-test-h"')[1].split('id="pj-none"')[0]);
  for (const stat of Object.values(t.stats)) {
    assert.ok(box.includes(stat.same.toFixed(2)) && box.includes(stat.proj.toFixed(2)) && box.includes(stat.won + ' of ' + stat.of), JSON.stringify(stat));
    assert.ok(box.includes(Math.round(stat.inside * 100) + '%'));
  }
  for (const stat of Object.values(t.rest)) assert.ok(box.includes(stat.now.toFixed(2)) && box.includes(stat.mix.toFixed(2)) && box.includes(stat.won + ' of ' + stat.of));
  for (const [all, big] of Object.values(t.right)) assert.ok(box.includes(Math.round(all * 100) + '%') && box.includes(Math.round(big * 100) + '%'));
  const gain = k => 1 - t.stats[k].proj / t.stats[k].same;
  const worst = Object.keys(t.stats).sort((a, b) => gain(a) - gain(b))[0];
  const named = k => ({ impact: 'impact', min: 'minutes', pts: 'points', reb: 'rebounds', ast: 'assists', pir: 'PIR' })[k];
  const best = Object.keys(t.stats).sort((a, b) => gain(b) - gain(a))[0];
  assert.match(box, new RegExp('The smallest gain is in ' + named(worst) + ': .* ' + Math.round(gain(worst) * 100) + '% smaller.*'
    + t.stats[worst].won + ' of ' + t.stats[worst].of + ' seasons\\. The largest is in ' + named(best) + ': ' + Math.round(gain(best) * 100) + '% smaller'));
  assert.match(box, /only known for players who stayed regulars/);
  assert.match(box.split('The rest of the season')[1].split('Up or down?')[0], /players who stayed regulars/);
  assert.match(box, /weights inside Impact are learned from all completed seasons/);
  assert.equal(t.misses.rows.length, 5);
  assert.equal(rows(p.body.split('id="pj-misses-h"')[1].split('</table>')[0] + '').length, 5);
});

test('no projection: the names, folded', async () => {
  const p = await open('');
  const none = p.el('pj-none').innerHTML || p.body.split(/<div id="pj-none"[^>]*>/)[1];
  assert.match(none, /^<details/);
  assert.match(textOf(none), /No projection \(2\)/);
  assert.match(textOf(none), /Abe Newcomer.*Bo Rookie/);
  const nobody = await open('', file(Object.assign(nowBlock(false), { none: [] }), null));
  assert.doesNotMatch(nobody.body, /<details/);
});

test('a file that does not load shows the load error', async () => {
  const p = await open('', { [FILE]: null });
  assert.match(p.body, /Couldn&#39;t load the data/);
  assert.equal(p.errors.length, 1);
});

test('a file with no season to show says so instead of an empty page', async () => {
  const p = await open('', file(null, null));
  assert.match(textOf(p.body), /No projections yet/);
  assert.match(p.body, /id="pj-test-h"/);
  assert.deepEqual(p.errors, []);
});

test('the built file draws without errors', async () => {
  const p = await open('', {});
  assert.ok(rows(card(p, 'pj-all-h')).length > 0);
  clean(p);
});

const WAIT = /Impact starts near average and spreads out as games are played, so it is compared with the projection only after the season\./;
const orderMenu = p => p.el('pj-order').innerHTML || panel(p).split('id="pj-order">')[1].split('</select>')[0];

test('impact while the season is open: expected and now, no difference and no surprise lists', async () => {
  const p = await open('?stat=impact&order=diff');
  assert.match(textOf(results(p)), WAIT);
  assert.equal(card(p, 'pj-up-h'), '');
  assert.equal(card(p, 'pj-down-h'), '');
  const list = card(p, 'pj-all-h');
  assert.match(textOf(list.split('</thead>')[0]), /Expected .*Now/);
  assert.doesNotMatch(list, /Difference|pj-diff|\+1\.5<\/small>|\+1\.5<\/td>/);
  assert.match(list, /<small class="pj-under"><\/small>/);
  assert.doesNotMatch(orderMenu(p), /Difference/);
  assert.match(orderMenu(p), /value="exp" selected/);
  clean(p);
});

test('switching to impact while ordered by difference falls back to expected, and back brings Difference again', async () => {
  const p = await open('?order=diff');
  assert.match(orderMenu(p), /value="diff" selected/);
  choose(p, 'pj-stat', 'impact');
  assert.deepEqual(p.replaced.slice(-1), ['?stat=impact']);
  assert.match(orderMenu(p), /value="exp" selected/);
  assert.doesNotMatch(orderMenu(p), /Difference/);
  assert.match(textOf(results(p)), WAIT);
  choose(p, 'pj-stat', 'pts');
  assert.match(orderMenu(p), /Difference/);
  assert.doesNotMatch(textOf(results(p)), WAIT);
  assert.ok(card(p, 'pj-up-h'));
  clean(p);
});

test('impact after the season, and for the next one, works like the other stats', async () => {
  for (const q of ['?stat=impact&order=diff&view=now', '?stat=impact&order=diff']) {
    const p = await open(q, OVER);
    assert.doesNotMatch(textOf(everything(p)), WAIT, q);
    assert.ok(card(p, 'pj-up-h') && card(p, 'pj-down-h'), q);
    assert.match(orderMenu(p), /value="diff" selected/);
  }
});

test('late in the season: no rest column, and the note does not describe one', async () => {
  const late = nowBlock(false);
  late.players = noRest(late.players).map(x => Object.assign(x, { gp: 33 }));
  const p = await open('', file(late, null));
  assert.doesNotMatch(card(p, 'pj-all-h'), /Rest of season/);
  const said = textOf(panel(p).split('class="pj-controls"')[0]);
  assert.doesNotMatch(said, /Rest of season|from 5 games/);
  assert.match(said, /only projected while a club has 8 or more games left/);
  clean(p);
});
