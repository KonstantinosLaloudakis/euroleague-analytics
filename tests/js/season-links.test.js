/* The season-link helper: which seasons get a link, what happens without the list, and the Season Hub's line. */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const { createSeasonLinks } = require('../../docs/season-links.js');

const index = status => ({ current: 2031, seasons: [{ season: 2031, status }, { season: 2030, status: 'done' }] });

test('a link only for a season in the list', () => {
  const l = createSeasonLinks(index('playing'));
  assert.equal(l.url(2030), 'seasons.html?season=2030');
  assert.equal(l.url('2030'), 'seasons.html?season=2030');
  assert.equal(l.link(2030, '2030-31', 'x'), '<a class="x" href="seasons.html?season=2030">2030-31</a>');
  assert.match(l.link(2030, 'a'), /class="season-link"/);
  for (const s of [2029, null, undefined, '', '"><img>']) {
    assert.equal(l.url(s), null, String(s));
    assert.equal(l.link(s, 'as it was'), 'as it was');
  }
});

test('no list, or an unusable one: no links', () => {
  for (const bad of [null, {}, { seasons: null }]) {
    const l = createSeasonLinks(bad);
    assert.equal(l.url(2030), null);
    assert.equal(l.hub(), '');
  }
});

test('the Season Hub line: so far while the season is played, in full after it, nothing before its first game', () => {
  assert.match(createSeasonLinks(index('playing')).hub(), /href="seasons\.html\?season=2031">The season so far &rarr;</);
  assert.match(createSeasonLinks(index('done')).hub(), /href="seasons\.html\?season=2031">The season in full &rarr;</);
  assert.equal(createSeasonLinks(Object.assign(index('playing'), { current: null })).hub(), '');
  assert.equal(createSeasonLinks(Object.assign(index('playing'), { current: 2040 })).hub(), '');
});

/* The script in a page: it fills #hub-season when the page has one. */
async function inPage(respond, hasSlot) {
  const slot = { hidden: true, innerHTML: '' };
  const sandbox = { document: { getElementById: id => (hasSlot && id === 'hub-season' ? slot : null) }, fetch: respond, setTimeout: (f, ms) => setTimeout(f, ms).unref() };
  sandbox.window = sandbox;
  vm.createContext(sandbox);
  vm.runInContext(fs.readFileSync(path.join(__dirname, '../../docs/season-links.js'), 'utf8'), sandbox);
  await sandbox.SeasonLinks.ready;
  return { slot, links: sandbox.SeasonLinks };
}

test('in a page: the hub line shows once the list is in; a failed list leaves it hidden', async () => {
  const good = async () => ({ ok: true, json: async () => index('playing') });
  const p = await inPage(good, true);
  assert.equal(p.slot.hidden, false);
  assert.match(p.slot.innerHTML, /The season so far/);
  assert.equal(p.links.url(2030), 'seasons.html?season=2030');
  assert.equal((await inPage(good, false)).slot.innerHTML, '');
  for (const bad of [async () => ({ ok: false, status: 404 }), async () => { throw new Error('offline'); }]) {
    const q = await inPage(bad, true);
    assert.equal(q.slot.hidden, true);
    assert.equal(q.links.url(2030), null);
  }
});
