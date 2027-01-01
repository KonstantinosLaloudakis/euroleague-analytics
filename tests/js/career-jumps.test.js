const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const J = require('../../docs/career-jumps.js');
const { open: openPage } = require('./page-harness.js');

/* A stand-in for the page: `cards` = {id: html} already drawn. */
function page(cards, hash = '') {
  const els = new Map(), heard = {}, scrolls = [];
  const el = id => {
    const names = new Set(id.startsWith('to-') ? ['pj-wait'] : []);
    return { innerHTML: '', hidden: false, classList: { remove: c => names.delete(c), contains: c => names.has(c) }, scrollIntoView() { scrolls.push(id); },
      attrs: {}, setAttribute(k, v) { this.attrs[k] = v; }, focus() { this.focused = true; } };
  };
  for (const [id] of J.CARDS) els.set('to-' + id, el('to-' + id));
  els.set('shortcuts', el('shortcuts'));
  const draw = (id, html) => { if (!els.has(id)) els.set(id, el(id)); els.get(id).innerHTML = html; };
  for (const [id, html] of Object.entries(cards)) draw(id, html);
  const timers = [];
  const win = { location: { hash }, scrollY: 0, setTimeout: (fn, ms) => timers.push([fn, ms]),
    addEventListener(t, fn) { (heard[t] = heard[t] || []).push(fn); } };
  return { timers, doc: { getElementById: id => els.get(id) || null, documentElement: { scrollHeight: 9000 } }, win, draw, scrolls, els, heard, say: (t, e) => heard[t].slice().forEach(fn => fn(e)),
    state: id => { const a = els.get('to-' + id); return a.hidden ? 'gone' : a.classList.contains('pj-wait') ? 'waits' : 'shown'; } };
}
const later = () => { let done; const p = new Promise(r => { done = r; }); return [p, done]; };
const on = (hash, keys = {}) => ({ ...keys, target: { closest: s => (hash && s === 'a[href^="#"]' ? { hash } : null) } });   // a click
const tick = () => new Promise(r => setImmediate(r));

test('the row names every card once, in page order, and links straight to it', () => {
  const html = J.rowHtml();
  const links = [...html.matchAll(/href="#([^"]+)">([^<]+)</g)].map(m => [m[1], m[2]]);
  assert.deepEqual(links, J.CARDS);
  assert.equal(new Set(links.map(l => l[0])).size, 12);
  assert.match(html, /^<nav [^>]*id="shortcuts" aria-label="Jump to a card">/);
  assert.match(J.BACK, /href="#shortcuts"/);
});

test('the page draws every card the row links to', () => {
  const js = fs.readFileSync(path.join(__dirname, '../../docs/player.js'), 'utf8');
  for (const [id] of J.CARDS) assert.ok(js.includes(`id="${id}"`) || js.includes(`id = '${id}'`), id);
});

test('a link waits for its card and goes when there is none', async () => {
  const p = page({ 'trend-card': 'x', 'seasons-card': 'x', 'impact-card': '', 'twins-card': '' });
  const [impact, impactDone] = later(), [twins, twinsDone] = later();
  const all = J.start(p.doc, p.win, [[impact, ['impact-card']], [twins, ['twins-card']]]);
  assert.equal(p.state('trend-card'), 'shown');   // drawn with the page
  assert.equal(p.state('impact-card'), 'waits');
  p.draw('impact-card', 'bars'); impactDone();
  await tick();
  assert.equal(p.state('impact-card'), 'shown');
  assert.equal(p.state('twins-card'), 'waits');
  twinsDone();
  await all;
  assert.equal(p.state('twins-card'), 'gone');
  assert.equal(p.state('clock-card'), 'gone');   // never drawn
});

test('the EuroCup link shows for a card with content and goes when there is none', async () => {
  for (const [cards, want] of [[{ 'eurocup-card': '<table></table>' }, 'shown'], [{}, 'gone']]) {
    const p = page(cards);
    await J.start(p.doc, p.win, []);
    assert.equal(p.state('eurocup-card'), want);
  }
});

test('a card that fails to load loses its link, the others stay', async () => {
  const p = page({ 'trend-card': 'x' });
  await J.start(p.doc, p.win, [[Promise.reject(new Error('no')), ['impact-card']], [undefined, ['pct-card']]]);
  assert.equal(p.state('impact-card'), 'gone');
  assert.equal(p.state('trend-card'), 'shown');
});

test('opened with a card in the address: scrolls there once it is in, and again when one above it comes later', async () => {
  const p = page({}, '#clock-card');
  const [impact, impactDone] = later(), [clock, clockDone] = later();
  const all = J.start(p.doc, p.win, [[impact, ['impact-card']], [clock, ['clock-card']]]);
  assert.deepEqual(p.scrolls, []);
  p.draw('clock-card', 'x'); clockDone(); await tick();
  assert.deepEqual(p.scrolls, ['clock-card']);
  p.draw('impact-card', 'x'); impactDone(); await all;
  assert.deepEqual(p.scrolls, ['clock-card', 'clock-card']);
});

test('a reader who scrolls is left alone; a tap on a link is followed', async () => {
  for (const how of ['wheel', 'touchmove', 'keydown', 'pointerdown']) {
    const p = page({ 'seasons-card': 'x' }, '#seasons-card');
    const [impact, impactDone] = later(), [twins, twinsDone] = later();
    const all = J.start(p.doc, p.win, [[impact, ['impact-card']], [twins, ['twins-card']]]);
    assert.equal(p.scrolls.length, 1);
    p.say(how);
    impactDone(); await tick();
    assert.equal(p.scrolls.length, 1, how);
    p.say('click', on('#shortcuts'));
    p.win.location.hash = '#shortcuts'; p.say('hashchange');
    twinsDone(); await all;
    assert.deepEqual(p.scrolls, ['seasons-card', 'shortcuts', 'shortcuts'], how);
  }
});

test('a second tap on the same link is held too, although the address stays', async () => {
  const p = page({ 'seasons-card': 'x' }, '#seasons-card');
  const [impact, impactDone] = later();
  const all = J.start(p.doc, p.win, [[impact, ['impact-card']]]);
  p.say('pointerdown');
  p.say('click', on('#seasons-card'));
  impactDone(); await all;
  assert.equal(p.scrolls.length, 3);   // the address, the tap, the late card
  const q = page({ 'seasons-card': 'x' }, '#seasons-card');   // a tap elsewhere is no such thing
  const [twins, twinsDone] = later();
  const end = J.start(q.doc, q.win, [[twins, ['twins-card']]]);
  q.say('click', on(null));   // without a pointer event, as from a screen reader
  twinsDone(); await end;
  assert.equal(q.scrolls.length, 1);
});

test('a link opened in another tab leaves this page alone', async () => {
  for (const key of ['ctrlKey', 'metaKey', 'shiftKey']) {
    const p = page({ 'seasons-card': 'x' });
    const [impact, impactDone] = later();
    const all = J.start(p.doc, p.win, [[impact, ['impact-card']]]);
    p.say('click', on('#seasons-card', { [key]: true }));
    impactDone(); await all;
    assert.deepEqual(p.scrolls, [], key);
  }
});

test('a scroll of any other kind lets go; one from the page growing does not', async () => {
  const run = async change => {
    const p = page({ 'seasons-card': 'x' }, '#seasons-card');
    const [impact, impactDone] = later();
    const all = J.start(p.doc, p.win, [[impact, ['impact-card']]]);
    change(p); p.say('scroll');
    impactDone(); await all;
    return p.scrolls.length;
  };
  assert.equal(await run(() => {}), 2);   // its own scroll
  assert.equal(await run(p => { p.win.scrollY = 700; }), 1);
  assert.equal(await run(p => { p.win.scrollY = 700; p.doc.documentElement.scrollHeight += 700; }), 2);
});

test('Back leaves the page where the browser puts it', async () => {
  const p = page({ 'seasons-card': 'x' });
  const [impact, impactDone] = later();
  const all = J.start(p.doc, p.win, [[impact, ['impact-card']]]);
  p.say('click', on('#shortcuts'));
  assert.deepEqual(p.scrolls, []);   // not before the browser has noted the old place
  p.win.location.hash = '#shortcuts'; p.say('hashchange');
  p.win.location.hash = '#seasons-card'; p.say('hashchange');
  impactDone(); await all;
  assert.deepEqual(p.scrolls, ['shortcuts']);
});

test('whatever else changes the height of the page while it loads, the reader stays on the card', async () => {
  const p = page({ 'seasons-card': 'x', 'player-content': 'x' }, '#seasons-card');
  let grow, seen, off = false;
  p.win.ResizeObserver = class { constructor(fn) { grow = fn; } observe(el) { seen = el; } disconnect() { off = true; } };
  await J.start(p.doc, p.win, []);
  assert.equal(seen, p.els.get('player-content'));
  grow();   // a line in the hero or the web font, after every card
  assert.equal(p.scrolls.length, 2);
  const [[stop, ms]] = p.timers;
  assert.equal(ms, J.CALM);
  assert.ok(!off);
  stop(); grow();   // settled: turning the phone or opening a fold moves nobody
  assert.equal(p.scrolls.length, 2);
  assert.ok(off);
  p.say('click', on('#seasons-card')); grow();
  assert.equal(p.scrolls.length, 2);   // the browser's own jump is enough
});

test('the keyboard goes to the card in the address, once', async () => {
  const p = page({ 'seasons-card': 'x' }, '#seasons-card');
  await J.start(p.doc, p.win, []);
  const card = p.els.get('seasons-card');
  assert.ok(card.focused && card.attrs.tabindex === '-1');
  const q = page({ 'seasons-card': 'x' });
  const [impact, impactDone] = later();
  const all = J.start(q.doc, q.win, [[impact, ['impact-card']]]);
  q.say('click', on('#seasons-card'));   // the browser moves it itself after a tap
  impactDone(); await all;
  assert.ok(!q.els.get('seasons-card').focused);
});

test('a card that is written but hidden has no link', async () => {
  const p = page({ 'moves-card': 'x' });
  p.els.get('moves-card').hidden = true;
  await J.start(p.doc, p.win, []);
  assert.equal(p.state('moves-card'), 'gone');
});

test('an address that names no card is ignored', async () => {
  for (const hash of ['', '#', '#hero', '#to-pct-card']) {
    const p = page({ 'seasons-card': 'x' }, hash);
    await J.start(p.doc, p.win, []);
    assert.deepEqual(p.scrolls, [], hash);
  }
});

/* ── The page, with its real files ── */

const DATA = path.join(__dirname, '../../docs/data');
// `slow` = a part of the name of a file that comes after all others
async function career(code, slow) {
  const real = f => { const at = path.join(DATA, f.replace(/^data\//, '')); return fs.existsSync(at) ? { ok: true, json: async () => JSON.parse(fs.readFileSync(at, 'utf8')) } : { ok: false, status: 404 }; };
  const p = await openPage({ page: 'player.html', body: 'player-content', busy: false }, '?code=' + code, {},
    { fetch: async url => { if (slow && url.includes(slow)) await new Promise(r => setTimeout(r, 60)); return real(url); } });
  for (let i = 0; i < 100 && J.CARDS.some(([id]) => state(p, id) === 'waits'); i++) await new Promise(r => setTimeout(r, 10));
  return p;
}
const state = (p, id) => { const a = p.el('to-' + id); return !a ? 'no row' : a.hidden ? 'gone' : a.classList.contains('pj-wait') ? 'waits' : 'shown'; };
const opponents = p => (p.el('gc-splits-card').innerHTML.match(/class="gc-opp-cell"/g) || []).length;

test('Careers: a link for every card the player has, whichever file comes last', async () => {
  for (const slow of [null, 'percentiles/', 'transfers/players', 'impact/players', 'twins/', 'data/players/', 'scoring_clock', 'projections']) {
    const p = await career('JUO', slow);
    // the harness sees no content in cards written as part of something larger; the tests above cover those
    for (const [id] of J.CARDS.filter(c => !['trend-card', 'seasons-card', 'eurocup-card', 'highs-card'].includes(c[0]))) assert.equal(state(p, id), id === 'projection-card' ? 'gone' : 'shown', id + ' with a late ' + slow);
    assert.deepEqual(p.errors, []);
  }
});

test('Careers: the last three cards lead back to the shortcuts', async () => {
  const p = await career('JUO');
  const clock = p.el('player-content').appended.find(e => e.id === 'clock-card');
  for (const card of [p.el('gc-log-card'), p.el('gc-splits-card'), clock]) assert.equal(card.innerHTML.split(J.BACK).length, 2);
});

test('Careers: ten opponents, then all of them; a short list is not folded', async () => {
  const p = await career('JUO'), host = p.el('gc-splits-card');
  const all = Number(/class="gc-all">Show all (\d+)</.exec(host.innerHTML)[1]);
  const file = JSON.parse(fs.readFileSync(path.join(DATA, 'players/JUO.json'), 'utf8')), at = file.cols.indexOf('opp');
  assert.equal(all, new Set(Object.values(file.seasons).flat().map(g => g[at])).size);
  assert.equal(opponents(p), 10);
  const press = () => host.querySelector('.gc-all').listeners.click.at(-1)();
  press();
  assert.equal(opponents(p), all);
  assert.match(host.innerHTML, /class="gc-all">Show 10</);
  press();
  assert.equal(opponents(p), 10);
  const season = Object.keys(file.seasons).find(s => { const n = new Set(file.seasons[s].map(g => g[at])).size; return n > 0 && n <= 12; });
  host.querySelector('select').listeners.change.at(-1)({ target: { value: season } });
  assert.equal(opponents(p), new Set(file.seasons[season].map(g => g[at])).size);
  assert.doesNotMatch(host.innerHTML, /gc-all/);
});
