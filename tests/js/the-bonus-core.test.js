const test = require('node:test');
const assert = require('node:assert/strict');
const { json } = require('./page-harness.js');
const { seasonLabel, TEAM_NAMES } = require('../../docs/constants.js');
const B = require('../../docs/the-bonus-core.js');

const data = () => json('team_fouls/index.json');
const file = s => json('team_fouls/' + s + '.json');

test('about points a game: one decimal, signed, never "-0.0"', () => {
  assert.equal(B.aboutPoints(8.55, { v: 0.052 }), '+0.4');
  assert.equal(B.aboutPoints(-0.45, { v: 0.052 }), '0.0');
  assert.equal(B.aboutPoints(-10, { v: 0.052 }), '\u22120.5');
});

test('a balance with its range', () => {
  assert.equal(B.rangeText(6.28, 4.06), '+6.3 \u00b14.1');
  assert.equal(B.rangeText(-6.34, null), '\u22126.3');
  assert.equal(B.rangeText(null, null), '\u2013');
});

test('the seven fouls, the fifth marked', () => {
  const d = data(), rows = B.priceRows(d);
  assert.deepEqual(rows.map(r => r.label), ['1st foul', '2nd foul', '3rd foul', '4th foul', '5th foul', '6th foul', '7th or later']);
  assert.deepEqual(rows.filter(r => r.fifth).map(r => r.label), ['5th foul']);
  assert.deepEqual(rows.map(r => r.bonus), [false, false, false, false, true, true, true]);
  assert.deepEqual(rows.map(r => r.text), d.fts.map(f => Math.round(f.share) + '%'));
  assert.equal(rows[4].share, d.fts[4].share / 100);
});

test('the eight points: four fouls marked and every range inside the scale', () => {
  const d = data(), rows = B.valueRows(d), { min, max, step } = B.valueScale(d);
  assert.equal(rows.length, 8);
  assert.deepEqual(rows.filter(r => r.marked).map(r => r.k), [4]);
  assert.ok(min > 0 && min < Math.min(...d.value.map(v => v.pts - v.e)) && max > Math.max(...d.value.map(v => v.pts + v.e)));
  for (const r of rows) assert.ok(r.from >= 0 && r.from <= r.dot && r.dot <= r.to && r.to <= 1, r.label);
  assert.equal(rows[4].text, d.value[4].pts.toFixed(2));
  assert.equal(rows[4].range, '\u00b1' + d.value[4].e.toFixed(2));
  assert.equal(step, '+' + d.steps[3].v.toFixed(2));
});

test('who is fouled: three fouls beside four for each position, on one scale', () => {
  const d = data(), groups = B.targetGroups(d), at = k => d.target.share.find(s => s.k === k);
  assert.deepEqual(groups.map(g => g.label), ['Guards', 'Forwards', 'Centers']);
  for (const [i, p] of ['Guard', 'Forward', 'Center'].entries()) {
    assert.deepEqual(groups[i].rows.map(r => r.label), ['3 fouls', '4 fouls']);
    assert.deepEqual(groups[i].rows.map(r => r.bonus), [false, true]);
    assert.deepEqual(groups[i].rows.map(r => r.text), [3, 4].map(k => at(k)[p].toFixed(1) + '%'));
  }
  const rows = groups.flatMap(g => g.rows);
  assert.equal(Math.max(...rows.map(r => r.share)), 1);
  assert.ok(Math.abs(rows[1].share / rows[5].share - at(4).Guard / at(4).Center) < 1e-9);
  assert.deepEqual(B.cards(d).target.groups.map(g => g.label), ['Guards', 'Forwards', 'Centers']);
  for (const none of [null, undefined, { share: [] }]) assert.deepEqual(B.targetGroups({ target: none }), []);
});

test('the three sizes are points a game on one scale', () => {
  const d = data(), rows = B.sizeRows(d);
  assert.deepEqual(rows.map(r => r.text), [d.line.toFixed(1), B.aboutPoints(d.spread.hi, d.limit), B.aboutPoints(d.spread.lo, d.limit)]);
  assert.equal(rows[0].label, 'Free throws made after fifth and later fouls');
  assert.equal(rows[0].share, 1);
  assert.equal(rows[2].share, Math.abs(d.spread.lo * d.limit.v) / d.line);
});

test('the highest and lowest of any season, as points on the same scale', () => {
  const d = data(), rows = B.sizeExtremes(d, TEAM_NAMES);
  assert.deepEqual(rows.map(r => r.text), [B.aboutPoints(d.high[0].net, d.limit), B.aboutPoints(d.low[0].net, d.limit)]);
  for (const [i, x] of [d.high[0], d.low[0]].entries()) {
    assert.ok(rows[i].label.includes(TEAM_NAMES[x.c] || x.c) && rows[i].label.includes(seasonLabel(x.s)), rows[i].label);
    assert.equal(rows[i].share, Math.abs(x.net * d.limit.v) / d.line);
  }
  assert.equal(B.cards(d).size.groups.length, 2);
  for (const key of ['high', 'low']) {
    const none = Object.assign(data(), { [key]: [] });
    assert.deepEqual(B.sizeExtremes(none, TEAM_NAMES), []);
    assert.equal(B.cards(none).size.groups.length, 1);
  }
});

test('the coaches keep the file\'s order, their clubs on the same scale', () => {
  const d = data(), rows = B.coachRows(d);
  assert.deepEqual(rows.map(r => r.name), d.coaches.map(c => c.name));
  const most = B.coachScale(d);
  for (const [i, r] of rows.entries()) {
    assert.equal(r.zero, 0.5);
    assert.ok(r.from >= 0 && r.to <= 1, r.name);
    assert.deepEqual(r.clubs.map(c => c.c), d.coaches[i].clubs.map(c => c.c));
    for (const [j, c] of r.clubs.entries()) assert.ok(Math.abs(c.at - (0.5 + d.coaches[i].clubs[j].v / (2 * most))) < 1e-9);
  }
});

test('the teams: by balance, ties by name, a missing range is a dash', () => {
  const d = data();
  const t = { g: 1, fouls: 20, d: 22, e: 24, net: 2, ci: null };
  const rows = B.teamRows({ teams: { PAN: t, BAR: t, OLY: Object.assign({}, t, { net: 3, ci: 1.25 }) } }, d.limit, TEAM_NAMES);
  assert.deepEqual(rows.map(r => r.code), ['OLY', 'BAR', 'PAN']);
  assert.equal(rows[1].range, '\u2013');
  assert.equal(rows[0].range, '\u00b11.3');
  const real = B.teamRows(file(2025), d.limit, TEAM_NAMES);
  assert.deepEqual(real.map(r => r.net), Object.values(file(2025).teams).map(x => x.net).sort((a, b) => b - a));
});

const notes = cards => Object.values(cards).map(c => c.note);

test('five pictures with rows, every note at most 185 characters', () => {
  const d = data(), cards = B.cards(d);
  assert.deepEqual(Object.keys(cards), ['price', 'value', 'target', 'size', 'habit']);
  for (const [key, c] of Object.entries(cards)) {
    assert.ok(c.note.length <= 185, key + ' ' + c.note.length);
    assert.equal(c.title, d.parts[key].title);
    assert.ok(c.groups.length, key);
  }
  /* the fifth foul is said in words, not only shown by colour */
  assert.match(cards.price.groups[1].label, /fifth/i);
  assert.match(cards.value.groups[1].label, /limit/i);
  assert.match(cards.value.groups[0].label, /scale 1\.05 to 1\.20, not from 0/);
});

test('a habit picture without room shows the coaches with more clubs and says so', () => {
  const d = data(), all = B.cards(d).habit.groups[0].rows;
  assert.equal(all.length, d.coaches.length);
  assert.ok(!B.cards(d).habit.note.includes('clubs only'));
  const two = d.coaches.filter(c => c.clubs.length === 2);
  while (d.coaches.length <= 26) d.coaches = d.coaches.concat(two);
  const fewer = B.cards(d).habit;
  assert.equal(fewer.groups[0].rows.length, d.coaches.filter(c => c.clubs.length >= 3).length);
  assert.ok(fewer.note.startsWith('3 or more clubs only. '), fewer.note);
  assert.ok(notes({ fewer }).every(n => n.length <= 185), fewer.note);
});

test('a part that is null has no picture', () => {
  const d = data();
  d.parts.value = null;
  assert.deepEqual(Object.keys(B.cards(d)), ['price', 'target', 'size', 'habit']);
});
