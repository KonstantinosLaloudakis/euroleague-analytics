// The Shot Quality page run as a whole: where the luck range, the Beyond chance chip and the sentence appear.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { DOCS, open } = require('./page-harness.js');
const Q = require('../../docs/shotquality-core.js');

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

// ── Leaders by shot zone ────────────────────────────────────────────────────
// Other threes: B made the most, A is the most accurate. The league made 35.0% of them.
const shooterOf = (code, name, corner, other) => ({ code, name, teams: ['OLY'], corner, other });
const zoneSeason = min => ({
  min: Object.assign({ close: 60, long: 30, corner: 25, other: 60 }, min),
  league: { close: [100, 60], long: [100, 40], corner: [1000, 400], other: [1000, 350] },
  players: [shooterOf('A', 'HOT, ALAN', [50, 30], [100, 50]), shooterOf('B', 'PLAIN, BOB', [30, 10], [200, 75])],
  beyond: { close: [], long: [], corner: ['A'], other: ['A'] },
});
const careerOf = (code, name, fga, made, exp, beyond) => Object.assign(
  { code, name, first: 2020, last: 2025, fga, made, exp, var: exp * 0.6 }, beyond ? { beyond: true } : {});
const careerList = [careerOf('A', 'HOT, ALAN', 100, 55, 40, true), careerOf('B', 'PLAIN, BOB', 1997, 641, 700)];
const CAREER_ZONES = {
  min: { close: 300, long: 150, corner: 100, other: 300 },
  lists: { close: careerList, long: careerList, corner: careerList, other: careerList },
  check: { from: 2007, to: 2025, zones: { close: { top5: { now: 0.146, next: 0.081, n: 50 } }, long: { top5: { now: 0.158, next: 0.066, n: 46 } }, corner: { top5: { now: 0.135, next: 0.041, n: 33 } }, other: { top5: { now: 0.112, next: 0.04, n: 49 } } } },
};
const ZONE_FILES = { 'shots/zones/2025.json': zoneSeason(), 'shots/zones/2026.json': zoneSeason(), 'shots/zones/career.json': CAREER_ZONES };
const zones = (search, files) => show(search, Object.assign({}, ZONE_FILES, files));
const openZones = (search, files) => open(SPEC, search, Object.assign({}, FILES, ZONE_FILES, files));
const settle = async () => { for (let i = 0; i < 20; i++) await new Promise(r => setImmediate(r)); };
const choose = (page, id, value) => page.el(id).listeners.change[0]({ target: { value } });
const FADE = 'Of a season\'s five most accurate, those listed again the next season went from 11.2 points above the league to 4.0 on average.';
const names = body => [...body.matchAll(/>(Alan Hot|Bob Plain)</g)].map(m => m[1]);

test('a zone in a season: most made first, chip, luck in points, the two sentences, the notes', async () => {
  const body = await zones('?season=2025&from=other');
  assert.deepEqual(names(body), ['Bob Plain', 'Alan Hot']);
  assert.match(body, /class="sq-table sq-zones"/);
  assert.match(body, /data-sort="made">Made ▼.*data-sort="fg">FG%<.*data-sort="diff">Against league</s);
  assert.match(row(body, 'Alan Hot'), /<span class="sq-chip">Beyond chance<\/span>.*50 of 100.*50\.0%.*\+15\.0<small class="sq-range">luck ±9\.3<\/small>/s);
  assert.match(row(body, 'Bob Plain'), /75 of 200.*37\.5%.*\+2\.5<small class="sq-range">luck ±6\.6<\/small>/s);
  assert.doesNotMatch(row(body, 'Bob Plain'), /sq-chip/);
  assert.equal(lead(body), '1 of 2 players is outside their luck range. Luck alone would put about 1 player in 20 there. This one is clear enough to be marked Beyond chance. '
    .replace(/'/g, '&#39;') + FADE.replace(/'/g, '&#39;'));
  assert.match(body, /Threes from everywhere but the corners\. The league made 35\.0% of them\. Players with at least 60 attempts from there\./);
  assert.match(body, /Against league: his FG% minus the league&#39;s from the same zone in the same season\. Luck ±: an average shooter with as many attempts lands within this of the league 95 times in 100\. The mark can be for shooting above or below the league\. No mark does not mean it was all luck\. This says how often he scores from there, not how hard his shots were\. <a href="about\.html#zone-leaders">How it works<\/a>\./);
  assert.doesNotMatch(body, /Dunks and layups/);
});

test('the mark below the league: the note says so; without z and on an empty list it says nothing of the mark', async () => {
  const BOTH_WAYS = /The mark can be for shooting above or below the league\. No mark does not mean it was all luck\./;
  const cold = Object.assign(zoneSeason(), { players: [shooterOf('A', 'HOT, ALAN', [50, 30], [200, 40])], beyond: { corner: [], other: ['A'] } });
  const body = await zones('?season=2025&from=other', { 'shots/zones/2025.json': cold });
  assert.match(row(body, 'Alan Hot'), /<span class="sq-chip">Beyond chance<\/span>.*−15\.0/s);
  assert.match(body, BOTH_WAYS);
  const noZ = await zones('?season=2025&from=other', { 'shots/index.json': Object.assign({}, INDEX, { chance: undefined }), 'shots/zones/2025.json': cold });
  assert.ok(row(noZ, 'Alan Hot'));
  assert.doesNotMatch(noZ, BOTH_WAYS);
  assert.doesNotMatch(noZ, /Luck ±/);
  const empty = await zones('?season=2025&from=corner', { 'shots/zones/2025.json': zoneSeason({ corner: 200 }) });
  assert.match(empty, /No players meet/);
  assert.doesNotMatch(empty, BOTH_WAYS);
});

test('the season being played scales its minimum; close twos warn of the big men', async () => {
  const file = Object.assign(zoneSeason({ close: 20 }), { players: [{ code: 'A', name: 'HOT, ALAN', teams: ['OLY'], close: [30, 20] }] });
  const body = await zones('?season=2026&from=close', { 'shots/zones/2026.json': file });
  assert.match(body, /Twos from within 3 metres of the basket\. The league made 60\.0% of them\. Players with at least 20 attempts from there \(scaled to games played this season\)\./);
  assert.match(body, /not how hard his shots were\. Dunks and layups count as close twos, so big men lead that list\. <a /);
});

test('a zone over careers: best against the league first, "Over whole careers", no sentence about the next season', async () => {
  const body = await zones('?season=career&from=corner');
  assert.deepEqual(names(body), ['Alan Hot', 'Bob Plain']);
  assert.match(body, /data-sort="diff">Against league ▼/);
  assert.match(row(body, 'Alan Hot'), /<small><span class="sq-nw">2020-21 –<\/span> <span class="sq-nw">2025-26<\/span><\/small>.*sq-chip.*55 of 100.*\+15\.0/s);
  assert.match(row(body, 'Bob Plain'), /641 of 1,997.*32\.1%.*−3\.0/s);
  assert.doesNotMatch(body, /seasons<\/small>|five most accurate|The league made/);
  assert.match(lead(body), /^Over whole careers, /);
  assert.match(body, /at most 3 metres up the court from it\. Careers with at least 100 attempts from there\./);
  assert.match(body, /in the same season, weighted by his attempts in each season\. Luck ±/);
});

test('Anywhere keeps its own empty sentence, in a finished season too', async () => {
  const body = await show('?season=2025', { 'shots/2025.json': season([]) });
  assert.equal(body, '<div class="sq-empty">No players meet the minimum attempts for this season yet.</div>');
});

test('Anywhere is as before', async () => {
  const asked = await openZones('?season=2025');
  assert.equal(asked.body, await zones('?season=2025', { 'shots/zones/2025.json': null, 'shots/zones/career.json': null }));
  assert.equal(asked.body, await show('?season=2025'));
  assert.deepEqual(asked.asked.filter(f => f.startsWith('shots/zones/')), []);
});

test('the choice shows on Players only; More columns not with a zone', async () => {
  const hidden = async search => {
    const p = await openZones(search);
    return [p.el('sq-from-field').hidden, p.el('sq-more-field').hidden];
  };
  assert.deepEqual(await hidden('?season=2025'), [false, false]);
  assert.deepEqual(await hidden('?season=2025&from=corner'), [false, true]);
  assert.deepEqual(await hidden('?season=2025&tab=teams'), [true, true]);
  assert.deepEqual(await hidden('?season=2025&tab=luck&from=corner'), [true, false]);
});

test('the address keeps the zone and drops the old sort; between zones the sort stays', async () => {
  const p = await openZones('?season=2025&sort=pae');
  choose(p, 'sq-from', 'corner');
  await settle();
  assert.match(p.replaced.at(-1), /\?tab=players&season=2025&from=corner$/);
  p.el('sq-content').listeners.click[0]({ target: { closest: s => (s === 'button[data-sort]' ? { dataset: { sort: 'fg' } } : null) } });
  await settle();
  choose(p, 'sq-from', 'other');
  await settle();
  assert.match(p.replaced.at(-1), /from=other&sort=fg$|sort=fg&from=other$/);
  choose(p, 'sq-from', '');
  await settle();
  assert.match(p.replaced.at(-1), /\?tab=players&season=2025$/);
});

test('?tab=teams&from=corner shows the teams, and no from in the address', async () => {
  const p = await openZones('?tab=teams&season=2025&from=corner');
  assert.match(p.body, /Offence shows/);
  assert.match(p.replaced.at(-1), /\?tab=teams&season=2025$/);
  assert.deepEqual(p.asked.filter(f => f.startsWith('shots/zones/')), []);
});

test('a missing zone file says so, and it is asked for again', async () => {
  const gone = 'The list for this part of the court could not be loaded. Choose Anywhere to see all shots.';
  const p = await openZones('?season=2025&from=corner', { 'shots/zones/2025.json': null });
  assert.deepEqual(p.errors, []);
  assert.equal(p.body, '<div class="sq-empty sq-zone-fail">' + gone + '</div>');
  choose(p, 'sq-from', 'other');
  await settle();
  assert.equal(p.asked.filter(f => f === 'shots/zones/2025.json').length, 2);
  choose(p, 'sq-from', '');
  await settle();
  assert.ok(row(p.el('sq-content').innerHTML, 'Alan Hot'));
  assert.equal(await zones('?season=career&from=corner', { 'shots/zones/career.json': null }), '<div class="sq-empty sq-zone-fail">' + gone + '</div>');
});

test('without career.json a season list stays, without the sentence about the next season', async () => {
  const body = await zones('?season=2025&from=corner', { 'shots/zones/career.json': null });
  assert.ok(row(body, 'Alan Hot'));
  assert.match(lead(body), /outside their luck range/);
  assert.doesNotMatch(body, /five most accurate/);
});

const NOBODY = 'No players meet the minimum attempts for this season';
const CORNER_NOTE = 'Threes from the corners: at least 6 metres to the side of the basket and at most 3 metres up the court from it.';

test('nobody listed yet, in the season being played: the zone and its minimum stay', async () => {
  const body = await zones('?season=2026&from=corner', { 'shots/zones/2026.json': zoneSeason({ corner: 200 }) });
  assert.equal(body, '<div class="sq-empty">' + NOBODY + ' yet.</div><p class="sq-note">' + CORNER_NOTE
    + ' The league made 40.0% of them. Players with at least 200 attempts from there (scaled to games played this season).</p>');
});

test('nobody listed in a finished season: no "yet"', async () => {
  const body = await zones('?season=2025&from=corner', { 'shots/zones/2025.json': zoneSeason({ corner: 200 }) });
  assert.equal(body, '<div class="sq-empty">' + NOBODY + '.</div><p class="sq-note">' + CORNER_NOTE
    + ' The league made 40.0% of them. Players with at least 200 attempts from there.</p>');
});

test('no attempts from a zone in the league: no percentage, nothing broken', async () => {
  const none = (players) => Object.assign(zoneSeason(), { league: { corner: [0, 0] }, players, beyond: { corner: [] } });
  const empty = await zones('?season=2026&from=corner', { 'shots/zones/2026.json': none([]) });
  assert.equal(empty, '<div class="sq-empty">' + NOBODY + ' yet.</div><p class="sq-note">' + CORNER_NOTE
    + ' Players with at least 25 attempts from there (scaled to games played this season).</p>');
  // a file that lists players all the same
  const listed = await zones('?season=2026&from=corner', { 'shots/zones/2026.json': none([shooterOf('A', 'HOT, ALAN', [50, 30], [100, 50])]) });
  assert.ok(row(listed, 'Alan Hot'));
  assert.doesNotMatch(listed, /NaN|The league made/);
});

test('the last choice is shown', async () => {
  const p = await openZones('?season=2025');
  choose(p, 'sq-from', 'corner');
  choose(p, 'sq-from', 'other');
  await settle();
  assert.match(p.el('sq-content').innerHTML, /Threes from everywhere but the corners\./);
  assert.doesNotMatch(p.el('sq-content').innerHTML, /Threes from the corners/);

  let arrive;
  const slow = await openZones('?season=2026', { 'shots/zones/2025.json': new Promise(r => { arrive = r; }) });
  choose(slow, 'sq-from', 'corner');
  choose(slow, 'sq-season', '2025');
  choose(slow, 'sq-season', '2026');
  await settle();
  arrive(zoneSeason({ corner: 200 }));
  await settle();
  assert.match(slow.el('sq-content').innerHTML, /scaled to games played this season/);
});

test('the options of "Shots from" are Anywhere and the zones', () => {
  const html = fs.readFileSync(path.join(DOCS, SPEC.page), 'utf8');
  const select = /<select id="sq-from">([\s\S]*?)<\/select>/.exec(html)[1];
  assert.deepEqual([...select.matchAll(/<option value="(\w*)">([^<]*)<\/option>/g)].map(m => [m[1], m[2]]),
    [['', 'Anywhere'], ...Q.ZONES.map(z => [z.key, z.label])]);
});
