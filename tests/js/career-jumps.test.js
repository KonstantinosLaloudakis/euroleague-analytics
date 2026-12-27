const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const J = require('../../docs/career-jumps.js');

/* A stand-in for the page: `cards` = {id: html} already drawn. */
function page(cards, hash = '') {
  const els = new Map(), heard = {}, scrolls = [];
  const el = id => {
    const names = new Set(id.startsWith('to-') ? ['pj-wait'] : []);
    return { innerHTML: '', hidden: false, classList: { remove: c => names.delete(c), contains: c => names.has(c) }, scrollIntoView() { scrolls.push(id); } };
  };
  for (const [id] of J.CARDS) els.set('to-' + id, el('to-' + id));
  els.set('shortcuts', el('shortcuts'));
  const draw = (id, html) => { if (!els.has(id)) els.set(id, el(id)); els.get(id).innerHTML = html; };
  for (const [id, html] of Object.entries(cards)) draw(id, html);
  const win = { location: { hash },
    addEventListener(t, fn) { (heard[t] = heard[t] || []).push(fn); }, removeEventListener(t, fn) { heard[t] = heard[t].filter(f => f !== fn); } };
  return { doc: { getElementById: id => els.get(id) || null }, win, draw, scrolls, els, heard, say: t => heard[t].slice().forEach(fn => fn()),
    state: id => { const a = els.get('to-' + id); return a.hidden ? 'gone' : a.classList.contains('pj-wait') ? 'waits' : 'shown'; } };
}
const later = () => { let done; const p = new Promise(r => { done = r; }); return [p, done]; };
const tick = () => new Promise(r => setImmediate(r));

test('the row names every card once, in page order, and links straight to it', () => {
  const html = J.rowHtml();
  const links = [...html.matchAll(/href="#([^"]+)">([^<]+)</g)].map(m => [m[1], m[2]]);
  assert.deepEqual(links, J.CARDS);
  assert.equal(new Set(links.map(l => l[0])).size, 11);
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
  assert.ok(Object.values(p.heard).every(l => l.length === 0));   // nothing left listening
});

test('a reader who scrolls is left alone; a tap on a link is followed', async () => {
  const p = page({ 'seasons-card': 'x' }, '#seasons-card');
  const [impact, impactDone] = later(), [twins, twinsDone] = later();
  const all = J.start(p.doc, p.win, [[impact, ['impact-card']], [twins, ['twins-card']]]);
  assert.equal(p.scrolls.length, 1);
  p.say('touchmove');
  impactDone(); await tick();
  assert.equal(p.scrolls.length, 1);
  p.win.location.hash = '#shortcuts'; p.say('hashchange');
  twinsDone(); await all;
  assert.deepEqual(p.scrolls, ['seasons-card', 'shortcuts']);
});

test('an address that names no card is ignored', async () => {
  for (const hash of ['', '#', '#hero', '#to-pct-card']) {
    const p = page({ 'seasons-card': 'x' }, hash);
    await J.start(p.doc, p.win, []);
    assert.deepEqual(p.scrolls, [], hash);
  }
});
