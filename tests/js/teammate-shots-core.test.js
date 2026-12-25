/* "Better shots for teammates" on the On/Off page: its model and sentences (made-up numbers), and the page with the card
   (page-harness.js). */
const test = require('node:test');
const assert = require('node:assert/strict');
const Core = require('../../docs/teammate-shots-core.js');

const player = over => Object.assign({ d: 2.0, r: 0.6, on: 7754, off: 5978, rim: 4.4, three: -1.2, mid: -3.2 }, over);
const file = (players, over) => Object.assign({
  season: 2040, listed: 311, min: 2000, check: {},
  marked: [['B', 'BEE, BEN', -1], ['T1', 'DOE, JOHN', 1], ['T2', 'ROE, RAY', 1]], players,
}, over);

test('a marked player: the number, the luck range, the chip and no excuse', () => {
  const m = Core.model(file({ T1: player({ beyond: true }) }), 'T1');
  assert.equal(m.listed, true);
  assert.equal(m.sub, 'Career, all seasons since 2007-08. Garbage time is always left out.');
  assert.deepEqual([m.lift, m.unit], ['+2.0', 'expected points per 50 teammate shots, with him on court against without him']);
  assert.equal(m.luck, 'luck alone: about \u00B10.6');
  assert.equal(m.beyond, true);
  assert.equal(m.caveat, null);
  assert.equal(m.forty, 'Fifty shots is roughly what his teammates take in 40 minutes with him.');
  assert.equal(m.based, 'Based on 7,754 teammate shots with him on court and 5,978 without.');
});

test('unmarked, inside the range as printed: this could be luck', () => {
  for (const d of [0.4, -0.6, 0.6, 0]) {
    assert.equal(Core.model(file({ T1: player({ d }) }), 'T1').caveat, 'This could be luck.');
  }
});

test('unmarked, outside the range: why he is not marked', () => {
  const m = Core.model(file({ T1: player({ d: -0.7 }) }), 'T1');
  assert.equal(m.caveat, 'That is outside the luck range, but among 311 players about 1 in 20 land outside by luck alone, so only the clearest cases are marked.');
  assert.equal(m.lift, '\u22120.7');
  assert.equal(m.beyond, false);
});

test('the change by zone: whole numbers with a minus sign, no unit, never -0', () => {
  const zones = over => Core.model(file({ T1: player(over) }), 'T1').zones;
  assert.deepEqual(zones({}), [{ label: 'At the rim', value: '+4' }, { label: 'Threes', value: '\u22121' },
    { label: 'Mid-range', value: '\u22123' }]);
  assert.deepEqual(zones({ rim: -0.49, three: 0.49, mid: -0 }).map(z => z.value), ['0', '0', '0']);
  assert.equal(Core.model(file({ T1: player({ d: -0 }) }), 'T1').lift, '0.0');
});

test('a player who is not listed gets one line and no numbers', () => {
  const m = Core.model(file({ T1: player() }), 'NOBODY');
  assert.deepEqual(m, { listed: false, line: 'No number for this player: it takes 2,000 teammate shots with him on court and 2,000 without, counting only seasons at a club with 150 of each.' });
  assert.equal(Core.model(file({}), 'toString').listed, false);
});

test('the note says what is compared and what is not seen', () => {
  const note = Core.model(file({ T1: player() }), 'T1').note;
  assert.match(note, /Each teammate is compared with himself, in the same season and club/);
  assert.match(note, /how open it was, turnovers, free throws won and who else was on court are not seen/);
  assert.match(note, /not a forecast/);
});

test('a missing or old-shaped file gives no card', () => {
  for (const bad of [null, {}, [], { players: {} }, file({ T1: { d: 1 } }), file(null)]) {
    assert.equal(Core.model(bad, 'T1'), null);
    if (!bad || !bad.marked) assert.equal(Core.markedLists(bad), null);
  }
});

test('the marked players in two lists, by name as the file has them, with no numbers', () => {
  const lists = Core.markedLists(file({}));
  assert.equal(lists.summary, '3 of 311 players are marked Beyond chance');
  assert.deepEqual(lists.better, [{ code: 'T1', name: 'DOE, JOHN' }, { code: 'T2', name: 'ROE, RAY' }]);
  assert.deepEqual(lists.worse, [{ code: 'B', name: 'BEE, BEN' }]);
  assert.equal(Core.markedLists(file({}, { marked: [['B', 'BEE, BEN', -1]] })).summary, '1 of 311 players is marked Beyond chance');
  assert.equal(Core.markedLists(file({}, { marked: [] })), null);
});
