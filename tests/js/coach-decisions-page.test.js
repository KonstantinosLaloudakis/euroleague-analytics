/* The Coaches page with the coaching decisions card (page-harness.js): the real files for a smoke test, a made-up
   decisions file for what would change with the games being played. */
const test = require('node:test');
const assert = require('node:assert/strict');
const { json, open: openPage } = require('./page-harness.js');

const FILE = 'coach_decisions.json';
const INDEX = json('coaches/index.json');
const names = INDEX.coaches.slice(0, 14);
const coach = (n, k, beyond) => Object.assign({ n, k, lg: 0.8149 }, beyond ? { beyond } : {});
const coaches = count => Object.fromEntries(names.slice(0, count).map((c, i) => [c.c, coach(100, 90 - i, i ? 0 : 1)]));
const data = c => ({
  season: 2026, from: 2011, min: 25,
  early: { n: 4382, share: 0.8152, one: 0.2196, games: 4410, rested: { n: 3572, out: 0.0767 }, stayed: { n: 810, out: 0.0988 }, diff: 0.04, pm: 0.63 },
  coaches: c || coaches(14),
  two: { n: 9575, early: 0.2805, per: 1.08, quick: 0.819, later: 0.379, gain: 0.33, pm: 0.092 },
  three: { foul: [193, 178], none: [275, 247], years: [[2011, 2014, 102, 0.56], [2023, 2026, 134, 0.27]] },
});
const open = (search, files, extra) => openPage({ page: 'coaches.html', body: 'co-body', title: 'co-title', busy: false }, search, files, extra);
const textOf = html => html.replace(/<span class="team-badge"[^>]*>[^<]*<\/span>/g, '').replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim();
const rows = html => html.split('<li>').length - 1;
const settle = async () => { for (let i = 0; i < 20; i++) await new Promise(r => setImmediate(r)); };
const click = async (p, id) => {
  const b = p.el(id);
  b.id = id;
  p.el('co-body').listeners.click.forEach(fn => fn({ target: { closest: () => b } }));
  await settle();
};
const BAD = /undefined|NaN|>null|Infinity/;
const WORDS = /\b(good|bad|smart|mistake|should|will|proven)\b/i;   // "good looks" is the spec's own wording about shots
const all = p => p.body + ['co-decisions', 'co-dec-rows', 'co-decisions-coach'].map(id => (p.el(id) ? p.el(id).innerHTML : '')).join('');

test('the real files: the list and coaches load with no error and nothing missing', async () => {
  const p = await open('', {});
  assert.deepEqual(p.errors, []);
  assert.ok(p.asked.includes(FILE));
  assert.match(textOf(p.el('co-decisions').innerHTML), /^Coaching decisions Every season since 2011-12/);
  assert.ok(rows(p.el('co-dec-rows').innerHTML) === 10);
  assert.doesNotMatch(all(p), BAD);
  assert.doesNotMatch(textOf(p.el('co-decisions').innerHTML + p.el('co-dec-rows').innerHTML).replace('good looks', ''), WORDS);
  const listed = Object.entries(json(FILE).coaches).filter(([, c]) => c.n >= 25).map(([code]) => code);
  for (const code of [listed[0], 'WCL']) {
    const one = await open('?code=' + code, {});
    assert.deepEqual(one.errors, [], code);
    assert.match(textOf(one.el('co-decisions-coach').innerHTML), /Early foul trouble \d+% Starter taken off \d+ cases, league \d+% in the same seasons/, code);
    assert.doesNotMatch(all(one), BAD, code);
    assert.doesNotMatch(textOf(one.el('co-decisions-coach').innerHTML), WORDS, code);
  }
});

test('the card: the three questions in order below the changes of coach, two groups of five', async () => {
  const p = await open('', { [FILE]: data() });
  assert.ok(p.el('co-body').innerHTML.indexOf('co-bounce-h') < p.el('co-body').innerHTML.indexOf('id="co-decisions"'));
  const card = p.el('co-decisions').innerHTML;
  const at = ['Early foul trouble', 'Does taking him off help?', 'Two-for-one', 'Fouling when up three', 'about.html#coaching-decisions'].map(x => card.indexOf(x));
  assert.deepEqual(at, at.slice().sort((a, b) => a - b));
  assert.ok(at[0] > 0);
  assert.match(textOf(card), /Won after fouling.*193 cases|92% Won after fouling 193 cases/);
  const list = p.el('co-dec-rows').innerHTML;
  assert.equal(rows(list), 10);
  assert.match(textOf(list), /^Take the starter off most often /);
  assert.match(textOf(list), /Show all 14 coaches$/);
  assert.equal(list.split('Beyond chance').length - 1, 1);
  assert.match(list, /left:81\.5%/);
  assert.equal(p.el('co-decisions').scrolls, undefined);
});

test('show all, back again, the current coaches and quick clicks', async () => {
  const p = await open('', { [FILE]: data() });
  await click(p, 'co-dec-all');
  assert.equal(rows(p.el('co-dec-rows').innerHTML), 14);
  await click(p, 'co-dec-all');
  await click(p, 'co-dec-all');
  await click(p, 'co-dec-all');
  assert.equal(rows(p.el('co-dec-rows').innerHTML), 10);
  const active = names.filter(c => c.a).length;
  await click(p, 'co-dec-current');
  assert.equal(p.el('co-dec-current').attrs['aria-pressed'], 'true');
  assert.equal(rows(p.el('co-dec-rows').innerHTML), active > 10 ? 10 : active);
  await click(p, 'co-dec-current');
  assert.equal(rows(p.el('co-dec-rows').innerHTML), 10);
});

test('a toggle can leave no row; a coach the page does not know is left out', async () => {
  const past = INDEX.coaches.find(c => !c.a);
  const p = await open('', { [FILE]: data({ [past.c]: coach(50, 40), ZZZZ: coach(50, 40) }) });
  assert.equal(rows(p.el('co-dec-rows').innerHTML), 1);
  await click(p, 'co-dec-current');
  assert.match(textOf(p.el('co-dec-rows').innerHTML), /^No coach has enough cases\.$/);
});

test('#co-decisions scrolls to the card once it is drawn', async () => {
  const p = await open('', { [FILE]: data() }, { location: { search: '', hash: '#co-decisions', pathname: '/coaches.html' } });
  assert.equal(p.el('co-decisions').scrolls.length, 1);
});

test('without the file the page is as before', async () => {
  for (const files of [{ [FILE]: null }, { [FILE]: {} }]) {
    const p = await open('', files);
    assert.deepEqual(p.errors, []);
    assert.equal(p.el('co-decisions').innerHTML, '');
    assert.match(p.el('co-list').innerHTML, /co-table/);
    const one = await open('?code=WCL', files);
    assert.deepEqual(one.errors, []);
    assert.equal(one.el('co-decisions-coach').innerHTML, '');
    assert.match(one.body, /Season by season/);
  }
});

test('a coach page: no case, 1, 24 and 25 cases', async () => {
  const card = async c => {
    const p = await open('?code=WCL', { [FILE]: data(c ? { WCL: c } : {}) });
    assert.deepEqual(p.errors, []);
    return p.el('co-decisions-coach').innerHTML;
  };
  assert.equal(await card(null), '');
  assert.match(textOf(await card(coach(1, 1))), /^Early foul trouble Took the starter off within a minute 1 of 1 time after .* from 25 cases\. Compare all coaches$/);
  assert.match(textOf(await card(coach(24, 9))), /9 of 24 times/);
  const full = await card(coach(25, 9, -1));
  assert.match(textOf(full), /^Early foul trouble 36% Starter taken off 25 cases, league 81% in the same seasons Beyond chance Within a minute/);
  assert.match(full, /href="coaches\.html#co-decisions"/);
});

test('without coach-decisions-core.js (an old cached page) the rest works and the cards are left out', async () => {
  const bare = search => openPage({ page: 'coaches.html', body: 'co-body', title: 'co-title', busy: false, skip: ['coach-decisions-core.js'] }, search, { [FILE]: data() });
  const p = await bare('');
  assert.deepEqual(p.errors, []);
  assert.match(p.el('co-list').innerHTML, /co-table/);
  assert.equal(p.el('co-decisions').innerHTML, '');
  const one = await bare('?code=WCL');
  assert.deepEqual(one.errors, []);
  assert.match(one.body, /Season by season/);
  assert.equal(one.el('co-decisions-coach').innerHTML, '');
});
