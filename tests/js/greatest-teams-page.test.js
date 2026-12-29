/* The Greatest Teams page as a whole, and its line on a team-season page (page-harness.js). Expected teams come from the data
   file; the season in progress is made up, so nothing here changes with the games being played. */
const test = require('node:test');
const assert = require('node:assert/strict');
const { json, open: openPage } = require('./page-harness.js');

const FILE = 'greatest_teams.json';
const built = json(FILE);
const NOW = { season: 2040, teams: [1, 2, 3, 4, 5, 6].map(i => ({ t: ['OLY', 'MAD', 'BAR', 'PAN', 'IST', 'ULK'][i - 1], s: 2040, w: 9 - i, l: i, r: i, n: 20, st: 7 - i, b: i * 10 })) };
const data = change => ({ [FILE]: Object.assign(json(FILE), { now: NOW }, change) });
const open = (search, files, extra) => openPage({ page: 'greatest-teams.html', body: 'gt-body', title: 'gt-title', sub: 'gt-sub' }, search, files || data(), extra);

const rows = html => html.split('<tr').slice(2).map(r => r.split('</tr>')[0]);
const textOf = html => html.replace(/<span class="team-badge"[^>]*>[^<]*<\/span>/g, '').replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ');
const teamLinks = html => [...html.matchAll(/href="clubs\.html\?team=(\w+)&amp;season=(\d{4})"/g)].map(m => m[1] + '-' + m[2]);
const keys = list => list.map(r => r.t + '-' + r.s);
const fire = (p, id, type, target) => p.el(id).listeners[type].forEach(fn => fn({ target }));
const click = (p, id, dataset) => fire(p, id, 'click', { closest: () => ({ dataset }) });
const choose = (p, id, value) => { p.el(id).value = value; fire(p, id, 'change', p.el(id)); };
const list = p => p.el('gt-list').innerHTML;
const surprises = p => p.el('gt-surprises').innerHTML;
// as first written it is part of the body; a choice rewrites it
const resultHtml = p => p.el('gt-result').innerHTML || p.body.split(/id="gt-result"[^>]*>/)[1].split('<div id="gt-surprises"')[0];
const result = p => textOf(resultHtml(p));

test('the sections, in the order of the design', async () => {
  const p = await open('');
  const at = ['gt-by', 'gt-top', 'gt-list', 'gt-now-h', 'gt-match-h', 'gt-surprises'].map(id => p.body.indexOf('id="' + id + '"'));
  assert.ok(at.every(i => i >= 0), String(at));
  assert.deepEqual(at, at.slice().sort((a, b) => a - b));
  assert.match(textOf(p.body), /4 for the title, 2 for a lost final, 1 for a Final Four/);
  assert.match(p.body, /about\.html#greatest-teams/);
  assert.match(textOf(p.body), /Every finished team-season since 2001-02\./);
  assert.match(textOf(p.body), /2000-01 is left out: .* SuproLeague ?, so its teams did not face Europe’s full field\./);
  assert.doesNotMatch(textOf(p.body), /every team of/i);
  assert.doesNotMatch(p.body + list(p) + p.el('gt-top').innerHTML + surprises(p), /undefined|NaN|>null/);
  assert.deepEqual(p.errors, []);
  assert.deepEqual(p.replaced, []);
});

test('the number one card and 25 rows, each team-season linked to its page', async () => {
  const p = await open('');
  assert.deepEqual(teamLinks(p.el('gt-top').innerHTML), keys(built.teams.slice(0, 1)));
  assert.match(textOf(p.el('gt-top').innerHTML), / (went|had) .* seven best other teams/);
  assert.equal(rows(list(p)).length, 25);
  assert.deepEqual(teamLinks(list(p)), keys(built.teams.slice(0, 25)));
  assert.match(list(p), />Score</);
  assert.ok(list(p).includes('Show all ' + built.teams.length));
  click(p, 'gt-list', {});
  assert.equal(rows(list(p)).length, built.teams.length);
  assert.doesNotMatch(list(p), /Show all/);
});

test('strength only: no score column, numbered by strength, and the address follows', async () => {
  const p = await open('');
  click(p, 'gt-by', { by: 'strength' });
  const want = built.teams.slice().sort((a, b) => a.b - b.b).slice(0, 25);
  assert.deepEqual(teamLinks(list(p)), keys(want));
  assert.deepEqual([...list(p).matchAll(/<td class="rk">(\d+)</g)].map(m => +m[1]), want.map((r, i) => i + 1));
  assert.doesNotMatch(list(p), />Score</);
  assert.doesNotMatch(p.el('gt-top').innerHTML, /Score/);
  assert.equal(p.el('gt-by-strength').attrs['aria-pressed'], 'true');
  assert.equal(p.el('gt-by-score').attrs['aria-pressed'], 'false');
  assert.deepEqual(p.replaced, ['?by=strength']);
  click(p, 'gt-by', { by: 'score' });
  assert.deepEqual(p.replaced, ['?by=strength', '/greatest-teams.html']);
});

test('club and era filter the list, keep the all-time place and go into the address', async () => {
  const p = await open('');
  choose(p, 'gt-team', 'OLY');
  const want = built.teams.filter(r => r.t === 'OLY');
  assert.deepEqual(teamLinks(list(p)), keys(want.slice(0, 25)));
  assert.deepEqual([...list(p).matchAll(/<td class="rk">(\d+)</g)].map(m => +m[1]), want.slice(0, 25).map(r => r.a));
  assert.match(textOf(p.el('gt-top').innerHTML), /Number one in this list .*No Olympiacos team since 2001-02 ranks higher\./);
  choose(p, 'gt-era', 'new');
  assert.deepEqual(teamLinks(list(p)), keys(want.filter(r => r.s >= 2016).slice(0, 25)));
  assert.deepEqual(p.replaced, ['?team=OLY', '?team=OLY&era=new']);
});

test('an address sets the controls', async () => {
  const p = await open('?team=OLY&era=old&by=strength');
  assert.ok(p.body.includes('value="OLY" selected') && p.body.includes('value="old" selected'));
  assert.match(p.body, /id="gt-by-strength"[^>]*aria-pressed="true"/);
  assert.ok(teamLinks(list(p)).every(k => /^OLY-20(0\d|1[0-5])$/.test(k)));
});

test('a club with no season in the era: a friendly line and no number one card', async () => {
  const gone = built.teams.find(r => !built.teams.some(x => x.t === r.t && x.s >= 2016)).t;
  const p = await open('?team=' + gone + '&era=new');
  assert.equal(p.el('gt-top').innerHTML, '');
  assert.match(textOf(list(p)), /team-season since 2016-17 is in this list\. Choose another club or era\./);
  assert.doesNotMatch(list(p), /<table/);
  assert.deepEqual(p.errors, []);
});

test('this season: the five strongest with the place they would take; no card without it', async () => {
  const p = await open('');
  const card = p.body.split(/(?=<section )/).find(s => s.includes('id="gt-now-h"'));
  assert.deepEqual(teamLinks(card), []);   // 2040 has no team page
  assert.equal(rows(card).length, 5);
  assert.match(textOf(card), /2040-41/);
  assert.match(textOf(card), /so far, before any bonus/);
  assert.ok(rows(card)[0].includes('>10th<'));
  const none = await open('', data({ now: null }));
  assert.doesNotMatch(none.body, /gt-now-h/);
  assert.deepEqual(none.errors, []);
});

test('Who wins?: the default pair, a result in a live region, and pickers for both', async () => {
  const p = await open('');
  assert.match(p.body, /id="gt-result"[^>]*aria-live="polite"/);
  assert.match(textOf(p.body), /how far each team stood above the best teams of its own season, on a neutral court/);
  assert.match(textOf(p.body), /fun estimate, since nobody can know how good two seasons were against each other/);
  assert.match(result(p), /Olympiacos 2011-12/);
  assert.match(result(p), /Panathinaikos 2023-24/);
  const [a, b] = [...resultHtml(p).matchAll(/<b>(\d+)%<\/b>/g)].map(m => +m[1]);
  assert.equal(a + b, 100);
  for (const side of ['a', 'b']) {
    for (const part of ['team', 'season']) assert.match(p.body, new RegExp('<label for="gt-' + side + '-' + part + '">'));
  }
});

test('Who wins?: a new club keeps the season or takes its best, and the address follows', async () => {
  const p = await open('');
  choose(p, 'gt-a-team', 'PAN');   // Panathinaikos has a 2011-12
  assert.deepEqual(p.replaced, ['?a=PAN-2011&b=PAN-2023']);
  assert.match(result(p), /Panathinaikos 2011-12/);
  choose(p, 'gt-a-season', '2008');
  assert.deepEqual(p.replaced.slice(-1), ['?a=PAN-2008&b=PAN-2023']);
  choose(p, 'gt-b-team', 'BAR');   // Barcelona has a 2023-24 too
  assert.deepEqual(p.replaced.slice(-1), ['?a=PAN-2008&b=BAR-2023']);
  assert.ok(p.el('gt-b-season').innerHTML.includes('value="2023" selected'));
});

test('Who wins?: once used, the address keeps both sides, also back at the default pair and through the filters', async () => {
  const p = await open('');
  p.el('gt-a-team').value = 'OLY';   // the stand-in does not read the selected option
  choose(p, 'gt-a-season', '2012');
  choose(p, 'gt-a-season', '2011');
  assert.deepEqual(p.replaced.slice(-1), ['?a=OLY-2011&b=PAN-2023']);
  click(p, 'gt-by', { by: 'strength' });
  assert.deepEqual(p.replaced.slice(-1), ['?by=strength&a=OLY-2011&b=PAN-2023']);
});

const scrolls = p => (p.el('gt-match-h').scrolls || []);

test('a shared match-up opens at the match-up, its heading focused, the address with both sides', async () => {
  for (const q of ['?a=OLY-2025&b=BAR-2009', '?a=oly-2025&b=bar-2009', '?a=OLY-2011&b=PAN-2023', '?b=BAR-2009', '?a=OLY-2025&b=junk']) {
    const p = await open(q);
    assert.deepEqual(scrolls(p).map(o => o.behavior + ' ' + o.block), ['instant start'], q);
    assert.equal(p.el('gt-match-h').focused, true, q);
    assert.equal(p.el('gt-match-h').attrs.tabindex, '-1', q);
    assert.equal(p.replaced.length, 1, q);
    assert.match(p.replaced[0], /^\?a=[A-Z]{3}-\d{4}&b=[A-Z]{3}-\d{4}$/, q);
    assert.deepEqual(p.errors, [], q);
  }
});

test('without a valid side the page stays at the top, and nothing later scrolls it', async () => {
  for (const q of ['', '?team=OLY', '?a=x&b=x', '?a=OLY-1999']) {
    const p = await open(q);
    click(p, 'gt-by', { by: 'strength' });
    choose(p, 'gt-team', 'OLY');
    choose(p, 'gt-era', 'new');
    p.el('gt-a-team').value = 'OLY';
    choose(p, 'gt-a-season', '2012');
    assert.deepEqual(scrolls(p), [], q);
  }
});

/* A window that reports layout changes and input, to drive by hand. */
function watched() {
  const w = { listeners: {}, on: false };
  w.extra = {
    ResizeObserver: class { constructor(fn) { w.resize = fn; } observe() { w.on = true; } disconnect() { w.on = false; } },
    addEventListener: (t, fn) => { w.listeners[t] = fn; }, removeEventListener: (t) => { delete w.listeners[t]; },
    setTimeout: (fn) => { w.settled = fn; return 0; },
  };
  return w;
}

test('late layout puts the match-up back in place until the visitor does something', async () => {
  for (const input of ['wheel', 'touchstart', 'pointerdown', 'keydown', 'click', 'change', null]) {
    const w = watched();
    const p = await open('?a=OLY-2025&b=BAR-2009', null, w.extra);
    assert.equal(w.on, true);
    w.resize();
    assert.equal(scrolls(p).length, 2);
    if (input) w.listeners[input]();
    else w.settled();   // or after a while, by itself
    assert.equal(w.on, false, String(input));
    assert.deepEqual(w.listeners, {}, String(input));
  }
});

test('the jump link near the top goes to the match-up and leaves the address alone', async () => {
  const p = await open('');
  assert.match(p.body, /<a [^>]*id="gt-jump"[^>]*href="#gt-match-h"[^>]*>Who wins\? Match any two teams <span aria-hidden="true">&darr;<\/span><\/a>/);
  assert.ok(p.body.indexOf('id="gt-jump"') > p.body.indexOf('gt-intro') && p.body.indexOf('id="gt-jump"') < p.body.indexOf('id="gt-by"'));
  let prevented = false;
  p.el('gt-jump').listeners.click.forEach(fn => fn({ preventDefault: () => { prevented = true; } }));
  assert.equal(prevented, true);
  assert.equal(scrolls(p).length, 1);
  assert.equal(p.el('gt-match-h').focused, true);
  assert.deepEqual(p.replaced, []);
});

test('Who wins?: the same team twice gives a line, not odds', async () => {
  const p = await open('?a=OLY-2012&b=OLY-2012');
  assert.match(result(p), /That is the same team twice\./);
  assert.doesNotMatch(resultHtml(p), /%/);
});

test('bad and half addresses give the usual page', async () => {
  for (const q of ['?team=XXX', '?a=OLY-1999', '?a=OLY-2011', '?a=x&b=x', '?era=no&by=no']) {
    const p = await open(q);
    assert.equal(rows(list(p)).length, 25, q);
    assert.match(result(p), /Olympiacos 2011-12 .*Panathinaikos 2023-24/, q);
    assert.deepEqual(p.errors, [], q);
  }
});

test('surprises: five champions, the weakest first, linked', async () => {
  const p = await open('');
  const want = built.teams.filter(r => r.f === 'title').sort((a, b) => a.st - b.st || b.s - a.s).slice(0, 5);
  assert.deepEqual(teamLinks(surprises(p)), keys(want));
  assert.match(textOf(surprises(p)), /no criticism: they won it anyway/);
  assert.match(surprises(p), />Place in the list</);
  assert.doesNotMatch(surprises(p), /All-time place/);
});

test('a file that does not load shows the load error', async () => {
  const p = await open('', { [FILE]: null });
  assert.match(p.body, /Couldn&#39;t load the data/);
  assert.equal(p.errors.length, 1);
});

test('without the club index the names stand without links', async () => {
  const p = await open('', Object.assign(data(), { 'clubs/index.json': null }));
  assert.doesNotMatch(p.body + list(p) + p.el('gt-top').innerHTML + surprises(p), /clubs\.html/);
  assert.match(textOf(list(p)), /Real Madrid/);
});

/* ── The line on a team-season page ── */

const clubs = (q, files) => openPage({ page: 'clubs.html', body: 'cl-body', title: 'cl-title', sub: 'cl-sub' }, q, files);

test('a team-season page says where the season stands', async () => {
  const p = await clubs('?team=OLY&season=2012');
  const r = built.teams.find(x => x.t === 'OLY' && x.s === 2012), line = p.el('cl-greatest');
  assert.equal(line.hidden, false);
  assert.match(line.innerHTML, /href="greatest-teams\.html\?team=OLY"/);
  assert.ok(textOf(line.innerHTML).includes(' of ' + built.teams.length + ' in Greatest Teams') && line.innerHTML.includes('>' + r.a), line.innerHTML);
  assert.deepEqual(p.errors, []);
});

test('the team-season page reads as before without the file, or when the season is not ranked', async () => {
  const usual = await clubs('?team=OLY&season=2012');
  for (const file of [null, {}, Object.assign(json(FILE), { teams: [] })]) {
    const p = await clubs('?team=OLY&season=2012', { [FILE]: file });
    assert.equal(p.el('cl-greatest').hidden, true);
    assert.equal(p.body, usual.body);
    assert.deepEqual(p.errors, []);
  }
});
