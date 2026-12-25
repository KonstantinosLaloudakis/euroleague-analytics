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
  assert.deepEqual(m.blocks.map(b => b.label), ['0\u20135', '5\u201310', '10\u201315', '15\u201320', '20\u201325', '25\u201330', '30\u201335', '35\u201340']);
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
  assert.match(notes(player({ early: true })), /Before 2011-12 the clock shows only minutes, so points and court time near a border can fall in the block next door\./);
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

test('outside the range but not marked: a line that says why', () => {
  const say = 'That is outside the luck range, but among 217 players about 1 in 20 land outside by luck alone, so only the clearest cases are marked.';
  const outside = (p, view) => Core.model(file({ T1: p }), 'T1', view || 'all').outside;
  assert.equal(outside(player()), say);                                   // 27.0 against 21.4 +-3.1
  assert.equal(outside(player({ last: [18.5, 20.9, 2.1] })), say);        // below the range too
  assert.equal(outside(player({ last: [22.0, 21.4, 3.1] })), null);       // inside
  assert.equal(outside(player({ last: [25.9, 22.6, 3.3] })), null);       // on the edge as printed
  assert.equal(outside(player({ last: [17.0, 13.1, 3.9] })), null);
  assert.equal(outside(player({ beyond: true })), null);
  assert.equal(outside(player(), 'field'), null);
  assert.equal(outside(player({ last: null })), null);
});

test('the fold-out says how many marks stand without free throws', () => {
  const line = (marked, kept) => Core.markedLists(file({}, {
    marked: Array.from({ length: marked }, (_, i) => ['P' + i, 'P, ' + i, 1]), kept,
  })).freeThrows;
  const lead = 'Late free throws count here: without them, ';
  assert.equal(line(12, 2), lead + '2 of these 12 would still be marked.');
  assert.equal(line(12, 1), lead + '1 of these 12 would still be marked.');
  assert.equal(line(12, 0), lead + 'none of these 12 would be marked.');
  assert.equal(line(1, 1), lead + 'this one would still be marked.');
  assert.equal(line(1, 0), lead + 'this one would not be marked.');
  assert.equal(line(12, undefined), null);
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
  const p = await open('T1', file({ T1: player({ beyond: true }) }, { kept: 1 }));
  assert.ok(p.card);
  assert.equal(p.added[p.added.length - 1], p.card);
  const html = p.card.innerHTML;
  assert.match(html, /When he scores/);
  assert.match(html, /All points/);
  assert.match(html, /Without free throws/);
  assert.match(html, />35\u2013<span class="sc-to">40</);
  assert.match(html, /Points per 40 minutes on court, all seasons since 2007-08/);
  assert.doesNotMatch(html, /whole career/);
  assert.match(html, /<td role="cell" class="sc-unit">Minute of the game</);
  assert.match(html, /Late free throws count here/);
  assert.doesNotMatch(html, /outside the luck range/);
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
