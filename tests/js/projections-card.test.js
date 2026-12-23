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
const open = (file, code, extra) => openPage({ page: 'player.html', body: 'player-content', busy: false }, '?code=' + (code || CODE), Object.assign({ [FILE]: file }, NO_PERCENTILES), extra);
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
  assert.match(text, /Why the Impact projection differs from last season: some decline expected at 33\./);
  assert.match(card(p).innerHTML, /href="projections\.html"/);
  assert.match(text, /8 in 10 players who stay regulars/);
  assert.match(text, /Impact starts near average, so compare it with the projection only after the season\./);
  assert.match(text, /shown from 5 games, until the club has fewer than 8 left\./);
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

test('a missing file is silent; a file that breaks the card is reported, and the page still works', async () => {
  for (const [file, warned] of [[null, 0], [{ now: { season: 2040, players: 5 }, next: null }, 1]]) {
    const warnings = [];
    const p = await open(file, CODE, { console: { warn: (...a) => warnings.push(a), error() {}, log() {} } });
    assert.equal(warnings.filter(a => /projection/i.test(String(a[0]))).length, warned);
    assert.equal(card(p).hidden, true);
    assert.match(p.body, /id="impact-card"/);
  }
});

const withSeason = (patch, player) => ({ now: Object.assign({}, made.now, patch, { players: [Object.assign({}, made.now.players[0], player)] }), next: null });
const noRest = { s: { impact: [1, -1, 3, 0.5, 2, null, null, null], pts: [10, 7, 13, 9, 12, null, null, null] } };

test('card early and late in the season, and once it is over', async () => {
  const early = textOf(card(await open(withSeason({}, Object.assign({ gp: 3 }, noRest)))).innerHTML);
  assert.match(early, /shown from 5 games, until the club has fewer than 8 left\./);
  const late = textOf(card(await open(withSeason({}, Object.assign({ gp: 33 }, noRest)))).innerHTML);
  assert.doesNotMatch(late, /from 5 games|Rest of season/);
  assert.match(late, /only projected while a club has 8 or more games left\./);
  const done = textOf(card(await open(withSeason({ over: true }, noRest))).innerHTML);
  assert.doesNotMatch(done, /from 5 games|8 or more|only after the season/);
});
