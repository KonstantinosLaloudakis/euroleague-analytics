const test = require('node:test');
const assert = require('node:assert/strict');
const { json } = require('./page-harness.js');
const { seasonLabel, TEAM_NAMES } = require('../../docs/constants.js');
const H = require('../../docs/home-court-core.js');

const data = () => json('home_court.json');
const league = d => d.rows.filter(r => !r.comp);
const trace = (spec, name) => spec.data.find(t => t.name === name);
/* The file with a season being played: between a final and the next first game it has none, so the last row is made it. */
const playing = () => {
  const d = data();
  if (!d.current) d.current = d.rows.at(-1).s;
  return d;
};
const inside = (p, label) => {
  for (const v of [p.from, p.to, p.dot, p.zero]) assert.ok(v >= 0 && v <= 1, label + ' ' + v);
  assert.ok(p.from <= p.dot && p.dot <= p.to, label);
};

test('a range is written with one decimal, rounded once', () => {
  assert.equal(H.rangeText(3.92, 0.34), '3.9 ±0.3');
  assert.equal(H.rangeText(-0.98, 1.324), '−1.0 ±1.3');
  assert.equal(H.rangeText(-0.04, 2), '0.0 ±2.0');
  assert.equal(H.rangeText(2.949, 1.45), '2.9 ±' + (1.45).toFixed(1));
  assert.equal(H.rangeText(3.9, null), '3.9');
  assert.equal(H.rangeText(null, null), '–');
});

test('the four tiles: home wins, points, the last finished season and the largest crowd', () => {
  const d = playing();
  const tiles = H.headTiles(d);
  const last = league(d).filter(r => r.s !== d.current).at(-1);
  assert.deepEqual(tiles.map(t => t.value), [Math.round(d.spans.new.win) + '%', H.rangeText(d.spans.new.v, d.spans.new.e),
    last.crowd.toLocaleString('en-US'), d.largest[0].crowd.toLocaleString('en-US')]);
  assert.equal(tiles[2].sub, seasonLabel(last.s));
  assert.equal(tiles[3].club, d.largest[0].c);
});

test('a tile without its figure is left out, an unknown average says so', () => {
  const d = data();
  delete d.spans.new;
  d.largest = [];
  assert.deepEqual(H.headTiles(d).map(t => t.label), ['Average crowd']);
  league(d).at(-1).crowd = null;
  d.current = null;
  assert.equal(H.headTiles(d)[0].value, 'not known');
});

test('the edge by season: one point a finished season, the season being played an open dot', () => {
  const d = playing(), spec = H.edgeSpec(d);
  const done = league(d).filter(r => r.s !== d.current);
  assert.deepEqual(trace(spec, 'completed').x, done.map(r => seasonLabel(r.s)));
  assert.deepEqual(trace(spec, 'completed').error_y.array, done.map(r => r.e));
  const now = trace(spec, 'current');
  assert.deepEqual(now.x, [seasonLabel(d.current)]);
  assert.match(now.marker.symbol, /open/);
  assert.deepEqual(now.text, ['so far']);
  /* the two averages as lines over their own seasons, and the season without crowds marked */
  const averages = spec.layout.shapes.filter(s => s.type === 'line');
  assert.deepEqual(averages.map(s => s.y0), [d.spans.old.v, d.spans.new.v]);
  assert.ok(spec.layout.annotations.some(a => /no crowds/.test(a.text) && a.x === done.findIndex(r => r.s === d.no_crowds)));
  d.current = null;
  assert.equal(trace(H.edgeSpec(d), 'current'), undefined);
  delete d.spans.old;
  assert.equal(H.edgeSpec(d).layout.shapes.filter(s => s.type === 'line').length, 1);
});

test('the average of the season without crowds says which games it is of, in the tooltip and the tile', () => {
  const d = data();
  const row = league(d).find(r => r.s === d.no_crowds);
  const share = 'of the ' + Math.floor(row.known) + '% of games that report a crowd';
  const said = x => {
    const line = trace(H.crowdSpec(x), 'completed');
    return line.customdata[line.x.indexOf(seasonLabel(x.no_crowds))];
  };
  assert.ok(said(d).includes(share), said(d));
  assert.equal(trace(H.crowdSpec(d), 'completed').customdata.filter(t => t.includes('report a crowd')).length, 1);
  /* the tile shows it only when that season is the last finished one */
  d.rows = d.rows.filter(r => r.s <= d.no_crowds);
  d.current = null;
  assert.equal(H.headTiles(d).find(t => t.label === 'Average crowd').sub, seasonLabel(d.no_crowds) + ', ' + share);
  row.known = 51.9;
  assert.ok(said(d).includes('of the 51% of games'));
});

test('crowds by season: an unknown one is a gap, never 0', () => {
  const d = playing(), spec = H.crowdSpec(d), line = trace(spec, 'completed');
  const done = league(d).filter(r => r.s !== d.current);
  assert.deepEqual(line.y, done.map(r => r.crowd));
  assert.ok(line.y.includes(null));
  assert.equal(line.connectgaps, false);
  assert.match(trace(spec, 'current').marker.symbol, /open/);
  assert.equal(spec.layout.yaxis.range[0], 0);
  assert.equal(line.customdata[done.findIndex(r => r.s === d.no_crowds)].includes('mostly without spectators'), true);
  d.current = null;
  assert.equal(trace(H.crowdSpec(d), 'current'), undefined);
});

test('a narrow chart has fewer seasons under it', () => {
  const d = data(), wide = H.edgeSpec(d, { width: 1100 }).layout.xaxis.tickvals, phone = H.edgeSpec(d, { width: 300 }).layout.xaxis.tickvals;
  assert.ok(phone.length < wide.length && 300 / phone.length >= 50, phone.join());
});

test('where the points come from: three bars and four quarters', () => {
  const d = data(), s = H.sourceRows(d);
  assert.deepEqual(s.points.map(r => r.label), ['Two-pointers', 'Threes', 'Free throws']);
  assert.deepEqual(s.points.map(r => r.text), [d.sources.two, d.sources.three, d.sources.ft].map(x => H.rangeText(x.v, x.e)));
  assert.equal(s.points[0].share, 1);
  assert.equal(s.quarters.length, d.sources.quarters.length);
  d.sources.quarters = [];
  assert.deepEqual(H.sourceRows(d).quarters, []);
});

test('the two pairs of the year without crowds, and which seasons are around it', () => {
  const d = data(), pairs = H.closedRows(d);
  assert.deepEqual(pairs.map(p => p.label), ['Home wins', 'Points a game']);
  const { closed, around } = d.spans;
  assert.deepEqual(pairs[0].rows.map(r => r.text), [closed, around].map(s => Math.round(s.win) + '% ±' + Math.round(s.win_e)));
  assert.deepEqual(pairs[1].rows.map(r => r.text), [closed, around].map(s => H.rangeText(s.v, s.e)));
  for (const p of pairs) for (const r of p.rows) inside(r, p.label);
  /* the seasons the label names are the file's blocks, and those are the ones the figures count */
  const named = league(d).filter(r => around.blocks.some(([a, b]) => r.s >= a && r.s <= b));
  assert.equal(named.reduce((n, r) => n + r.n, 0), around.n);
  assert.equal(pairs[0].rows[1].label, around.blocks.map(([a, b]) => seasonLabel(a) + ' to ' + seasonLabel(b)).join(' and '));
  around.blocks = [[2001, 2003]];
  assert.equal(H.closedRows(d)[0].rows[1].label, '2001-02 to 2003-04');
  around.blocks = [[2022, 2022]];
  assert.equal(H.closedRows(d)[1].rows[1].label, '2022-23');
  delete d.spans.around;
  assert.deepEqual(H.closedRows(d), []);
});

test('the five groups of crowds: wins as they are, then the edge, the usual one without a range', () => {
  const d = data(), rows = H.groupRows(d);
  assert.deepEqual(rows.map(r => r.label), ['Under 70%', '70 to 90%', '90 to 110%', '110 to 130%', '130% and more']);
  assert.deepEqual(rows.map(r => r.winText), d.groups.map(g => Math.round(g.win) + '%'));
  assert.deepEqual(rows.map(r => r.usual), [false, false, true, false, false]);
  assert.equal(rows[2].edgeText, 'usual');
  assert.equal(rows[2].dot, rows[2].zero);
  d.groups[0].v = 0.066;
  d.groups[1].v = -0.37;
  d.groups[3].v = 0.04;
  const signs = H.groupRows(d);
  assert.equal(signs[0].edgeText, '+' + H.rangeText(0.066, d.groups[0].e));
  assert.equal(signs[1].edgeText, H.rangeText(-0.37, d.groups[1].e));
  assert.equal(signs[3].edgeText, H.rangeText(0.04, d.groups[3].e));
  for (const r of rows) inside(r, r.label);
  d.groups[0] = { lo: 0, hi: 70, n: 0, win: null, v: null, e: null };
  const empty = H.groupRows(d)[0];
  assert.deepEqual([empty.winText, empty.edgeText, empty.dot], ['–', '–', null]);
});

test('the clubs keep the order of the file, every range inside the scale', () => {
  const d = data(), rows = H.clubRows(d);
  assert.deepEqual(rows.map(r => r.code), d.clubs.map(c => c.c));
  for (const r of rows) inside(r, r.code);
  const up = d.clubs.findIndex(c => c.v > 1);
  assert.equal(rows[up].text, '+' + H.rangeText(d.clubs[up].v, d.clubs[up].e));
  const down = d.clubs.findIndex(c => c.v < -1);
  assert.equal(rows[down].text, H.rangeText(d.clubs[down].v, d.clubs[down].e));
});

/* ── The pictures ── */

const KEYS = ['worth', 'sources', 'closed', 'crowds', 'abroad', 'clubs', 'attendance'];
const groupsOf = card => card.groups.map(g => [g.label, g.rows.length]);

test('a card a finding, in the page\'s words, with the short note where there is one', () => {
  const d = data(), found = H.cards(d);
  assert.deepEqual(Object.keys(found), KEYS);
  for (const key of KEYS) {
    const card = found[key], part = d.parts[key];
    const note = (key === 'closed' ? 'The scale starts at 0. ' : '') + (part.card || part.note);
    assert.deepEqual([card.page, card.title, card.text, card.note], ['Home Court', part.title, part.text, note], key);
  }
  assert.deepEqual(KEYS.filter(k => found[k].plots), ['worth', 'attendance']);
});

test('FIBA is a source of the charts by season, the abroad games and the clubs, never of the figures since 2000-01', () => {
  const d = data();
  const fiba = found => KEYS.filter(k => found[k].fiba);
  assert.deepEqual(fiba(H.cards(d)), ['worth', 'abroad', 'clubs', 'attendance']);
  d.first = 2000;
  d.abroad.rows = d.abroad.rows.filter(r => r.s >= 2000);
  assert.deepEqual(fiba(H.cards(d)), []);
});

test('the pictures of the charts by season are the page\'s charts', () => {
  const d = data(), found = H.cards(d);
  for (const [key, spec, label] of [['worth', H.edgeSpec, 'Points a game more than the visitors, by season'],
    ['attendance', H.crowdSpec, 'Average crowd by season. A gap = not known.']]) {
    assert.deepEqual(found[key].plots.map(p => p.label), [label]);
    assert.deepEqual(found[key].plots[0].spec(540, 400), spec(d, { width: 540 }));
  }
});

test('the pictures of the sources and of the season without crowds: two groups of rows', () => {
  const d = data(), found = H.cards(d);
  assert.deepEqual(found.sources.groups, [{ label: 'Points a game more than the visitors', rows: H.sourceRows(d).points },
    { label: 'By quarter', rows: H.sourceRows(d).quarters }]);
  assert.deepEqual(found.closed.groups, H.closedRows(d).map(p => ({ label: p.label, rows: p.rows })));
  assert.deepEqual(found.closed.groups.map(g => g.label), ['Home wins', 'Points a game']);
  d.sources.quarters = [];
  assert.deepEqual(groupsOf(H.cards(d).sources), [['Points a game more than the visitors', 3]]);
});

test('the picture of the crowds: only the comparison that allows for the opponent', () => {
  const d = data(), before = H.groupRows(d), rows = H.cards(d).crowds.groups[0].rows;
  assert.equal(H.cards(d).crowds.groups.length, 1);
  assert.deepEqual(rows.map(r => r.label), ['Under 70%', '70 to 90%', '90 to 110%', '110 to 130%', '130% and more']
    .map(range => range + ' of the usual crowd'));
  assert.deepEqual(rows.map(r => r.text), before.map(r => r.edgeText));
  assert.deepEqual(rows.map(r => [r.dot, r.from, r.to, r.zero]), before.map(r => [r.dot, r.from, r.to, r.zero]));
  assert.ok(rows.every(r => r.share === undefined && r.sub === undefined));
  assert.deepEqual(H.groupRows(d), before);   // the page's own rows are as they were
});

test('the picture of the games abroad: a row a club, in the order of its first season', () => {
  const d = data();
  d.abroad.rows = [{ c: 'TEL', s: 2023, n: 19, w: 14, city: 'Belgrade' }, { c: 'CIB', s: 1991, n: 1, w: 0, city: 'Puerto Real' },
    { c: 'TEL', s: 2002, n: 2, w: 1, city: 'Treviso' }, { c: 'TEL', s: 2024, n: 17, w: 9, city: 'Belgrade' }];
  const card = H.cards(d).abroad;
  assert.deepEqual(card.groups, [{ rows: [
    { label: 'Cibona Zagreb', sub: 'Puerto Real', text: '1 game, 0 won' },
    { label: 'Maccabi Tel Aviv', sub: 'Treviso, Belgrade', text: '38 games, 24 won' }] }]);
  assert.equal(card.fiba, true);
  d.abroad.rows = d.abroad.rows.filter(r => r.s >= 2000);
  assert.equal(H.cards(d).abroad.fiba, false);
});

test('the picture of the clubs: every club by name, named in full', () => {
  const d = data(), before = H.clubRows(d), rows = H.cards(d).clubs.groups[0].rows;
  assert.deepEqual(rows.map(r => r.code), d.clubs.map(c => c.c));
  assert.deepEqual(rows.map(r => r.label), d.clubs.map(c => TEAM_NAMES[c.c]));
  assert.ok(rows.every((r, i) => r.text === before[i].text && r.dot === before[i].dot));
  assert.ok(before.every(r => r.label === undefined));
});

test('a finding that is missing has no picture', () => {
  const d = data();
  for (const key of KEYS) d.parts[key] = null;
  d.spans = {};
  d.crowds = null;
  assert.deepEqual(H.cards(d), {});
});

test('the picture of the season without crowds says where its scales start, when both start at 0', () => {
  const d = data();
  assert.ok(H.closedRows(d).every(p => p.fromZero));
  assert.equal(H.cards(d).closed.note, 'The scale starts at 0. ' + d.parts.closed.card);
  d.spans.closed.v = 0.5;   // its range reaches below 0
  assert.equal(H.cards(d).closed.note, d.parts.closed.card);
});

test('a file without its games abroad has the other pictures', t => {
  t.mock.method(console, 'error', () => {});
  const d = data();
  delete d.abroad;
  assert.deepEqual(Object.keys(H.cards(d)), KEYS.filter(k => k !== 'abroad'));
});
