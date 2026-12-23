/* The projection card on the Careers page, run as a whole (page-harness.js). The projection is made up. */
const test = require('node:test');
const assert = require('node:assert/strict');
const { json, open: openPage } = require('./page-harness.js');

const CODE = '013380';
const FILE = 'projections.json';
const values = [10, 7, 13, 9, 12, 11, 9, 13];
const made = { now: { season: 2040, over: false, none: [], players: [{ c: CODE, n: 'FOURNIER, EVAN', t: 'OLY', age: 33, gp: 12, mpg: 20, ls: 2039,
  why: { impact: [['age', 33]] }, s: { impact: [1, -1, 3, 0.5, 2, null, null, null], pts: values } }] }, next: null };
/* The percentile and game-log cards need more of a document than the stand-in has, so they get no files here. */
const NO_PERCENTILES = Object.fromEntries(Array.from({ length: 60 }, (_, i) => ['percentiles/' + (2007 + i) + '.json', null]).concat([['players/' + CODE + '.json', null], ['players/000229.json', null]]));
const open = (file, code) => openPage({ page: 'player.html', body: 'player-content', busy: false }, '?code=' + (code || CODE), Object.assign({ [FILE]: file }, NO_PERCENTILES));
const card = p => p.el('projection-card');
const textOf = html => html.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ');

test('the card sits between the percentile card and Impact and shows the projection', async () => {
  const p = await open(made);
  const at = ['pct-card', 'projection-card', 'impact-card'].map(id => p.body.indexOf('id="' + id + '"'));
  assert.ok(at.every(i => i >= 0) && at[0] < at[1] && at[1] < at[2], String(at));
  assert.equal(card(p).hidden, false);
  const text = textOf(card(p).innerHTML);
  assert.match(text, /Projection 2040-41/);
  assert.match(text, /Expected .*Now .*Rest of season/);
  assert.match(text, /Points 10\.0 7\.0 to 13\.0 12\.0 11\.0 9\.0 to 13\.0/);
  assert.match(text, /Why the Impact projection differs from last season: age 33\./);
  assert.match(card(p).innerHTML, /href="projections\.html"/);
  assert.doesNotMatch(card(p).innerHTML, /undefined|NaN|>null/);
});

test('without the file, or without a row, the card stays hidden and the page works', async () => {
  const usual = await open(made);
  for (const [file, code] of [[null], [{}], [made, '000229']]) {
    const p = await open(file, code);
    assert.equal(card(p).hidden, true);
    assert.equal(card(p).innerHTML, '');
    if (!code) assert.equal(p.body, usual.body);
    assert.deepEqual(p.errors.filter(e => !/percentile/i.test(String(e[0]))), []);
  }
});
