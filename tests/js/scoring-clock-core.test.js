/* The "When he scores" card on Careers: its model and sentences (made-up numbers), and the page with the card
   (page-harness.js). */
const test = require('node:test');
const assert = require('node:assert/strict');
const Core = require('../../docs/scoring-clock-core.js');
const { open: openPage, json } = require('./page-harness.js');

const player = over => Object.assign({
  g: 100, out: 0,
  m: [400, 400, 200, 400, 400, 300, 300, 400, 59],
  p: [150, 160, 80, 170, 140, 120, 110, 270, 27],
  f: [120, 130, 60, 130, 100, 90, 80, 180, 17],
  l: [15.3, 16.0, 14.6, 16.2, 14.3, 15.8, 13.9, 18.3],
  lf: [13.8, 13.2, 12.7, 12.8, 12.4, 12.2, 11.9, 13.3],
  last: [27.0, 21.4, 3.1],
}, over);
const file = (players, over) => Object.assign({
  season: 2040, listed: 217, marked: [['B', 'BEE, BEN', -1], ['T1', 'DOE, JOHN', 1]],
  check: { role: { ast: 0.39, reb: -0.38 } }, players,
}, over);

test('eight blocks with his rate, the league and his minutes a game', () => {
  const m = Core.model(file({ T1: player({ beyond: true }) }), 'T1', 'all');
  assert.deepEqual(m.blocks.map(b => b.label), ['0-5', '5-10', '10-15', '15-20', '20-25', '25-30', '30-35', '35-40']);
  assert.deepEqual([m.blocks[0].value, m.blocks[0].league, m.blocks[0].minutes], [15, 15.3, 4]);
  assert.equal(m.blocks[7].value, 27);
  assert.equal(m.beyond, true);
  assert.equal(m.overtime, 'Overtime: 27 points in 59 minutes.');
  assert.equal(m.sentence, 'Last five minutes: 27.0, where his scoring in the rest of the game points to 21.4 (luck alone: about \u00B13.1).');
  assert.equal(m.sentence, Core.lastSentence(player()));
});

test('without free throws: other points, the same scale, no sentence and no chip', () => {
  const f = file({ T1: player({ beyond: true }) });
  const all = Core.model(f, 'T1', 'all'), field = Core.model(f, 'T1', 'field');
  assert.equal(field.blocks[0].value, 12);
  assert.equal(field.blocks[7].value, 18);
  assert.equal(field.blocks[0].league, 13.8);
  assert.equal(field.max, all.max);
  assert.equal(field.max, 27);
  assert.equal(field.beyond, false);
  assert.equal(field.sentence, 'The last-five-minutes check counts all points.');
  assert.equal(field.overtime, 'Overtime: 17 points in 59 minutes.');
});

test('the notes: league line, what it is not, and only what applies', () => {
  const notes = p => Core.model(file({ T1: p }), 'T1', 'all').notes.join(' ');
  const plain = notes(player());
  assert.match(plain, /league line/i);
  assert.match(plain, /not a forecast/);
  assert.match(plain, /Ball-handlers tend to score more late and big men less/);
  assert.doesNotMatch(plain, /left out|2011-12/);
  assert.match(notes(player({ out: 3 })), /3 of his games lack reliable court times and are left out\./);
  assert.match(notes(player({ out: 1 })), /1 of his games lacks reliable court times and is left out\./);
  assert.match(notes(player({ early: true })), /Before 2011-12 the clock shows only minutes, so some points can fall in the block next door\./);
  for (const role of [{ ast: 0.05, reb: -0.4 }, { ast: 0.4, reb: -0.05 }, { ast: null, reb: null }, undefined]) {
    assert.doesNotMatch(Core.model(file({ T1: player() }, { check: { role } }), 'T1', 'all').notes.join(' '), /Ball-handlers/);
  }
});

test('no free throws, no overtime, an empty block: no NaN', () => {
  const p = player({ m: [400, 0, 200, 400, 400, 300, 300, 400, 0], p: [150, 0, 80, 170, 140, 120, 110, 270, 0],
    f: [150, 0, 80, 170, 140, 120, 110, 270, 0], l: [15.3, null, 14.6, 16.2, 14.3, 15.8, 13.9, 18.3],
    lf: [13.8, null, 12.7, 12.8, 12.4, 12.2, 11.9, 13.3] });
  for (const view of ['all', 'field']) {
    const m = Core.model(file({ T1: p }), 'T1', view);
    assert.equal(m.blocks[1].value, null);
    assert.equal(m.blocks[1].league, null);
    assert.equal(m.overtime, null);
    assert.ok(Number.isFinite(m.max) && Number.isFinite(m.maxMinutes));
    assert.doesNotMatch(JSON.stringify(m), /NaN|Infinity/);
  }
  assert.equal(Core.lastSentence(player({ last: null })), null);
  assert.equal(Core.model(file({ T1: player({ last: null }) }), 'T1', 'all').sentence, null);
  assert.equal(Core.model(file({ T1: player({ m: [400, 400, 200, 400, 400, 300, 300, 400, 1], p: [1, 1, 1, 1, 1, 1, 1, 1, 1] }) }), 'T1', 'all').overtime,
    'Overtime: 1 point in 1 minute.');
});

test('not listed, no file or an old-shaped one: nothing', () => {
  const good = file({ T1: player() });
  assert.equal(Core.model(good, 'T2', 'all'), null);
  assert.equal(Core.model(good, 'constructor', 'all'), null);
  for (const bad of [null, undefined, {}, [], { players: null }, { players: { T1: {} } }, { players: { T1: { m: [1], p: [1] } } }]) {
    assert.equal(Core.model(bad, 'T1', 'all'), null);
    assert.equal(Core.markedLists(bad), null);
  }
});

test('the marked players, both ways, by name', () => {
  const lists = Core.markedLists(file({}, { marked: [['B', 'BEE, BEN', -1], ['C', 'CEE, CAT', 1], ['T1', 'DOE, JOHN', 1]] }));
  assert.equal(lists.summary, '3 of 217 players are marked Beyond chance');
  assert.deepEqual(lists.more.map(p => p.code), ['C', 'T1']);
  assert.deepEqual(lists.less, [{ code: 'B', name: 'BEE, BEN' }]);
  assert.equal(Core.markedLists(file({}, { marked: [['B', 'BEE, BEN', -1]] })).summary, '1 of 217 players is marked Beyond chance');
  assert.equal(Core.markedLists(file({}, { marked: [] })), null);
});

test('the words the card never uses', () => {
  const m = Core.model(file({ T1: player({ beyond: true, out: 2, early: true }) }), 'T1', 'all');
  assert.doesNotMatch(JSON.stringify(m), /clutch|\bwill\b|skill|proven/i);
});

/* ── The page ── */

const season = { season: '2040-41', team_code: 'OLY', team_name: 'Olympiacos', ppg: 10, rpg: 2, apg: 3, pir: 11, games: 12 };
const career = code => ({ code, name: 'DOE, JOHN', seasons: [season], career: {} });
const settle = async () => { for (let i = 0; i < 30; i++) await new Promise(r => setImmediate(r)); };

async function open(code, clock) {
  const p = await openPage({ page: 'player.html', body: 'player-content', busy: false }, '?code=' + code, {
    'careers/T1.json': career('T1'), 'careers/T2.json': career('T2'), 'scoring_clock.json': clock,
    'current/player_index.json': { 'DOE, JOHN': 'T1', 'BEE, BEN': 'B' },
  });
  await settle();
  const added = p.el('player-content').appended || [];
  return Object.assign(p, { card: added.find(e => e.id === 'clock-card'), added });
}

test('a listed player gets the card, under the game cards', async () => {
  const p = await open('T1', file({ T1: player({ beyond: true }) }));
  assert.ok(p.card);
  assert.equal(p.added[p.added.length - 1], p.card);
  const html = p.card.innerHTML;
  assert.match(html, /When he scores/);
  assert.match(html, /Points per 40 minutes on court, whole career/);
  assert.match(html, /All points/);
  assert.match(html, /Without free throws/);
  assert.match(html, />35-<span class="sc-to">40</);
  assert.match(html, /href="about\.html#scoring-clock"[^>]*>Beyond chance</);
  assert.match(html, /2 of 217 players are marked Beyond chance/);
  assert.match(html, /Score more late than the rest of their game suggests/);
  assert.match(html, /Score less late than the rest of their game suggests/);
  assert.match(html, /player\.html\?code=B/);
  assert.doesNotMatch(html, /NaN|undefined|null/);
  assert.deepEqual(p.errors, []);
});

test('no card for a player who is not listed, or without a usable file', async () => {
  for (const [code, clock] of [['T2', file({ T1: player() })], ['T1', null], ['T1', {}], ['T1', { players: { T1: {} } }]]) {
    const p = await open(code, clock);
    assert.equal(p.card, undefined, code);
    assert.deepEqual(p.errors, []);
  }
});

test('the welcome page does not ask for the file', async () => {
  const p = await openPage({ page: 'player.html', body: 'player-content', busy: false }, '', {});
  assert.ok(!p.asked.includes('scoring_clock.json'));
});

test('the built file reads in the model', () => {
  const built = json('scoring_clock.json');
  for (const code of Object.keys(built.players)) {
    for (const view of ['all', 'field']) {
      const m = Core.model(built, code, view);
      assert.ok(m, code);
      assert.doesNotMatch(JSON.stringify(m), /NaN|Infinity/, code);
    }
  }
  assert.equal(Core.markedLists(built).more.length + Core.markedLists(built).less.length, built.marked.length);
});
