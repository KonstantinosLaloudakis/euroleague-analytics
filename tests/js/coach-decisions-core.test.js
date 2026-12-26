const test = require('node:test');
const assert = require('node:assert/strict');
const D = require('../../docs/coach-decisions-core.js');

const coach = (n, k, beyond) => Object.assign({ n, k, lg: 0.8149 }, beyond ? { beyond } : {});
const FILE = {
  season: 2026, from: 2011, min: 25,
  early: { n: 4382, share: 0.8152, one: 0.2196, games: 4410, rested: { n: 3572, out: 0.0767 }, stayed: { n: 810, out: 0.0988 }, diff: 0.04, pm: 0.63 },
  coaches: {},
  two: { n: 9575, early: 0.2805, per: 1.08, quick: 0.819, later: 0.379, gain: 0.33, pm: 0.092 },
  three: { foul: [193, 178], none: [275, 247], years: [[2011, 2014, 102, 0.56], [2023, 2026, 134, 0.27]] },
};
const file = change => Object.assign({}, FILE, change);
/* shares 0.90, 0.89 ... one coach per step; two with the same share and other counts */
const many = count => {
  const coaches = {}, rows = [];
  for (let i = 0; i < count; i++) {
    coaches['C' + i] = coach(100, 90 - i);
    rows.push({ code: 'C' + i, name: 'Coach ' + i, active: i % 2 === 0 });
  }
  return { f: file({ coaches }), rows };
};
const codes = g => g.rows.map(r => r.code);

test('the sentences as the spec words them', () => {
  const s = D.sentences(FILE);
  assert.equal(s.lead, 'Every season since 2011-12, when the play-by-play clock starts to show seconds.');
  assert.equal(s.early, 'When a starter picks up a second foul in the first quarter, coaches take him off within a minute 82% of the time. After a first foul it is 22%.');
  assert.equal(s.rest, 'We can’t see that it does. From a minute after the foul to half-time, teams did about the same either way (0.0 points, give or take 0.6). '
    + 'Coaches choose whom to take off, so this is not proof. 8% of those taken off and 10% of the others ended up fouling out.');
  assert.equal(s.two, 'Shoot early enough near the end of a quarter and you usually get the ball back. From 32 to 43 seconds left, going early (with 28 or more to go) '
    + 'was worth about 0.3 points more than waiting (give or take 0.1). Teams did it 28% of the time.');
  assert.equal(s.twoNote, 'Quick shots are often good looks, so the same comparison in ordinary minutes is taken off first. Quarters one to three. The chance comes about once a game for each team.');
  assert.deepEqual(s.tiles, [{ value: '92%', label: 'Won after fouling', small: '193 cases' }, { value: '90%', label: 'Won without fouling', small: '275 cases' }]);
  assert.equal(s.three, 'With 4 to 24 seconds left and the other team on the ball. There are too few cases to tell the two apart. '
    + 'Teams foul less than before: 56% of the time in 2011–15, 27% since 2023-24.');
});

test('resting: the words follow the numbers', () => {
  const rest = (diff, pm) => D.sentences(file({ early: Object.assign({}, FILE.early, { diff, pm }) })).rest;
  assert.match(rest(0.6, 0.6), /did about the same either way \(\+0\.6 points, give or take 0\.6\)/);
  assert.match(rest(0.8, 0.6), /^From a minute after the foul to half-time, teams did better when they took him off, by 0\.8 points \(give or take 0\.6\)\. Coaches choose/);
  assert.match(rest(-0.8, 0.6), /teams did worse when they took him off, by 0\.8 points/);
  assert.match(rest(-0.04, 0.6), /\(0\.0 points/);
  assert.equal(rest(null, null), null);
});

test('two-for-one: more, less or about the same as waiting', () => {
  const two = (gain, pm) => D.sentences(file({ two: Object.assign({}, FILE.two, { gain, pm }) })).two;
  assert.match(two(0.3, 0.1), /worth about 0\.3 points more than waiting \(give or take 0\.1\)/);
  assert.match(two(-0.3, 0.1), /worth about 0\.3 points less than waiting/);
  assert.match(two(0.1, 0.2), /was worth about the same as waiting \(\+0\.1 points, give or take 0\.2\)/);
  assert.equal(two(null, null), null);
});

test('up three: a clear difference is said, the trend only from 10 points', () => {
  const three = t => D.sentences(file({ three: Object.assign({}, FILE.three, t) })).three;
  assert.match(three({ foul: [400, 390], none: [400, 300] }), /Teams won more often when they fouled\./);
  assert.match(three({ foul: [400, 300], none: [400, 390] }), /Teams won more often when they did not foul\./);
  assert.match(three({ foul: [0, 0] }), /too few cases/);
  assert.match(three({ years: [[2011, 2014, 100, 0.3], [2023, 2026, 100, 0.4]] }), /foul more than before: 30% of the time in 2011–15, 40% since 2023-24\./);
  assert.doesNotMatch(three({ years: [[2011, 2014, 100, 0.36], [2023, 2026, 100, 0.27]] }), /than before/);
  assert.doesNotMatch(three({ years: [] }), /than before/);
  assert.equal(D.sentences(file({ three: { foul: [0, 0], none: [0, 0], years: [] } })).tiles, null);
});

test('two groups of five, most first and least first', () => {
  const { f, rows } = many(14);
  const out = D.list(f, rows, {});
  assert.deepEqual(out.groups.map(g => g.title), ['Take the starter off most often', 'Take the starter off least often']);
  assert.deepEqual(codes(out.groups[0]), ['C0', 'C1', 'C2', 'C3', 'C4']);
  assert.deepEqual(codes(out.groups[1]), ['C13', 'C12', 'C11', 'C10', 'C9']);
  assert.equal(out.more, 'Show all 14 coaches');
  assert.equal(out.league, f.early.share);
  const first = out.groups[0].rows[0];
  assert.deepEqual([first.name, first.pct, first.cases, first.share, first.beyond], ['Coach 0', '90%', '100 cases', 0.9, false]);
  const all = D.list(f, rows, { all: true });
  assert.equal(all.groups.length, 1);
  assert.equal(all.groups[0].rows.length, 14);
  assert.equal(all.more, 'Show the most and least only');
});

test('the same share: more cases first; under 25 cases, unknown to the page or not active: left out', () => {
  const f = file({ coaches: { A: coach(50, 40), B: coach(100, 80, 1), C: coach(24, 24), D: coach(25, 25), E: coach(100, 100) } });
  const rows = ['A', 'B', 'C', 'D'].map(c => ({ code: c, name: c, active: c !== 'D' }));   // E is not in the page's index
  assert.deepEqual(codes(D.list(f, rows, {}).groups[0]), ['D', 'B', 'A']);
  assert.equal(D.list(f, rows, {}).groups[0].rows[1].beyond, true);
  assert.deepEqual(codes(D.list(f, rows, { currentOnly: true }).groups[0]), ['B', 'A']);
});

test('10 or fewer are one list, none gives none', () => {
  const ten = many(10), eleven = many(11);
  assert.equal(D.list(ten.f, ten.rows, {}).groups.length, 1);
  assert.equal(D.list(ten.f, ten.rows, {}).more, null);
  assert.equal(D.list(eleven.f, eleven.rows, {}).groups.length, 2);
  assert.deepEqual(D.list(ten.f, [], {}).groups, []);
  const one = D.list(file({ coaches: { A: coach(30, 30) } }), [{ code: 'A', name: 'A', active: false }], { currentOnly: true });
  assert.deepEqual(one.groups, []);
});

test('a coach: no case, one, 24 and 25', () => {
  const one = (n, k, beyond) => D.coach(file({ coaches: { A: coach(n, k, beyond) } }), 'A');
  assert.equal(D.coach(FILE, 'A'), null);
  assert.equal(one(0, 0), null);
  assert.equal(one(1, 1).line, 'Took the starter off within a minute 1 of 1 time after a second foul in the first quarter. A percentage is shown from 25 cases.');
  assert.equal(one(24, 9).line, 'Took the starter off within a minute 9 of 24 times after a second foul in the first quarter. A percentage is shown from 25 cases.');
  assert.deepEqual(one(25, 24, 1), { value: '96%', label: 'Starter taken off', small: '25 cases, league 81% in the same seasons', beyond: true,
    note: 'Within a minute of a second foul in the first quarter. A habit, not a grade.' });
  assert.equal(D.coach(FILE, 'toString'), null);
});

test('a missing file or one of another shape gives nothing', () => {
  for (const bad of [null, undefined, {}, { coaches: {} }, []]) {
    assert.equal(D.sentences(bad), null);
    assert.equal(D.list(bad, [], {}), null);
    assert.equal(D.coach(bad, 'A'), null);
  }
});

test('no cases at all: no numbers, no NaN', () => {
  const empty = file({
    early: { n: 0, share: null, one: null, rested: { n: 0, out: null }, stayed: { n: 0, out: null }, diff: null, pm: null },
    two: { n: 0, early: null, per: null, quick: null, later: null, gain: null, pm: null },
    three: { foul: [0, 0], none: [0, 0], years: [] },
  });
  const s = D.sentences(empty);
  assert.deepEqual([s.early, s.rest, s.two, s.tiles], [null, null, null, null]);
  assert.doesNotMatch(JSON.stringify(s), /NaN|undefined/);
});
