// The Shot Quality page run as a whole: where the luck range, the Beyond chance chip and the sentence appear.
const test = require('node:test');
const assert = require('node:assert/strict');
const { open } = require('./page-harness.js');

const SPEC = { page: 'shotquality.html', body: 'sq-content', busy: false };

// var 25 over 100 shots: the luck range is ±0.10 points a shot.
const player = (code, name, above, beyond) => Object.assign(
  { code, name, team: 'OLY', teams: ['OLY'], fga: 100, pts: 100 + above, xpts: 100, quality: 1, making: above / 100, pae: above,
    three_share: 0.3, rim_share: 0.3, mid_share: 0.4, q: true, var: 25, first: 2020, last: 2025, seasons: 6 },
  beyond ? { beyond: true } : {});
const PLAYERS = [player('A', 'HOT, ALAN', 30, true), player('B', 'PLAIN, BOB', 1), player('C', 'COLD, CARL', -30, true)];
const side = { fga: 100, pts: 130, xpts: 100, quality: 1, making: 0.3, pae: 30 };
const season = (players) => ({ players, teams: [{ code: 'OLY', off: side, def: side }] });
const INDEX = {
  seasons: [2025, 2026],
  constants: { current_season: 2026, min_fga_current: 50, min_fga_season: 150, min_fga_career: 1000, min_seasons_career: 3 },
  chance: { z: 1.96, fdr: 0.05, fade: { n: 9, now: 0.2, next: 0.1 } },
  league: [], career: PLAYERS,
};
const FILES = { 'shots/index.json': INDEX, 'shots/2025.json': season(PLAYERS), 'shots/2026.json': season(PLAYERS) };

const show = async (search, files) => {
  const p = await open(SPEC, search, Object.assign({}, FILES, files));
  assert.deepEqual(p.errors, []);
  return p.body;
};
const row = (body, name) => body.split('<tr>').find(r => r.includes(name));
const lead = body => (/<p class="sq-lead">([^<]*)<\/p>/.exec(body) || [])[1];
const SENTENCE = '2 of 3 players are outside their luck range. Luck alone would put about 1 player in 20 there. All 2 are clear enough to be marked Beyond chance.';
const LUCK = /sq-chip|sq-range|Beyond chance|luck range|Luck ±/;

test('a season: chip on the marked players, range under shot-making, sentence above the table, note', async () => {
  const body = await show('?season=2025');
  assert.match(row(body, 'Alan Hot'), /<span class="sq-chip">Beyond chance<\/span>/);
  assert.match(row(body, 'Carl Cold'), /sq-chip/);
  assert.doesNotMatch(row(body, 'Bob Plain'), /sq-chip/);
  assert.match(row(body, 'Bob Plain'), /\+0\.01<small class="sq-range">luck ±0\.10<\/small>/);
  assert.equal(lead(body), SENTENCE);
  assert.ok(body.indexOf('sq-lead') < body.indexOf('<table'));
  assert.match(body, /The mark can be for shooting above or below expected\./);
  assert.match(body, /After a season above their range, players kept about half of that shot-making in the next one\./);
  assert.match(body, /one season is often too short/);
});

test('the season being played reads like any season; Career says so', async () => {
  assert.equal(lead(await show('?season=2026')), SENTENCE);
  const career = await show('?season=career');
  assert.equal(lead(career), 'Over whole careers, ' + SENTENCE);
  assert.match(row(career, 'Alan Hot'), /sq-chip.*sq-range/s);
  assert.match(career, /even a career is often too short/);
});

test('no range or label on teams or the league view', async () => {
  for (const search of ['?tab=teams&season=2025', '?tab=teams&season=2025&side=def', '?tab=league']) {
    const body = await show(search);
    assert.ok(body.length > 100, search);
    assert.doesNotMatch(body, LUCK, search);
  }
});

test('a season file without var shows the players with nothing about luck', async () => {
  const old = PLAYERS.map(({ var: v, beyond, ...r }) => r);
  const body = await show('?season=2025', { 'shots/2025.json': season(old) });
  assert.ok(row(body, 'Alan Hot'));
  assert.doesNotMatch(body, LUCK);
});
