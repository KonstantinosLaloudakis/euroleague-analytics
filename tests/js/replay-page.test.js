/* Game Replay opened on a season it cannot show. */
const test = require('node:test');
const assert = require('node:assert/strict');
const { open } = require('./page-harness.js');

const replay = q => open({ page: 'replay.html', body: 'replay-message', busy: false }, q, {}, { CSS: { escape: s => s } });

test('Replay: a season before play-by-play says where Replay starts', async () => {
  for (const q of ['?season=2004&game=1', '?season=2000', '?season=2006&gamecode=3']) {
    const p = await replay(q);
    assert.match(p.body, /Game Replay starts in 2007-08/, q);
    assert.doesNotMatch(p.body, /each morning/, q);
    assert.deepEqual(p.errors, [], q);
  }
});

test('Replay: an unknown game of a later season is not yet in Replay', async () => {
  for (const q of ['?season=2012&game=99999', '?season=2099&game=1', '?season=abc&game=1']) {
    assert.match((await replay(q)).body, /isn't in Game Replay yet|isn&#39;t in Game Replay yet/, q);
  }
});

/* The box score of one game, drawn from a made-up game file. */
async function boxScore(lines) {
  const game = { ta: 'AAA', tb: 'BBB', w0: 0.5, adv: { b: lines }, timeline: [
    { e: 60, s: 2340, a: 2, b: 0, p: 1, d: 'x', w: 0.55 }, { e: 2400, s: 0, a: 2, b: 0, p: 4, d: 'Final Buzzer', w: 1 }] };
  const p = await replay('');
  Object.assign(p.global, { matchMedia: () => ({ matches: false, addEventListener() {} }),
    Plotly: { newPlot: () => Promise.resolve(), react() {}, purge() {}, relayout() {}, restyle() {} } });
  p.global.renderChart(game, 'A', 'B');
  return p.el('box-score-container').innerHTML;
}

const line = (n, pir) => ({ t: 'AAA', n, pts: 2, reb: 1, ast: 0, stl: 0, blk: 0, to: 0,
  fgm: 1, fga: 3, fg3m: 0, fg3a: 0, ftm: 0, fta: 4, ...(pir === undefined ? {} : { pir }) });
const lastCells = html => [...html.matchAll(/<td[^>]*>([^<]*)<\/td>\s*<\/tr>/g)].map(m => m[1]);

test('Replay box score: PIR is the one in the file, for the total too', async () => {
  assert.deepEqual(lastCells(await boxScore([line('Jones', 17), line('Smith', -3)])), ['17', '-3', '14']);
});

test('Replay box score: a dash where the file has no PIR', async () => {
  assert.deepEqual(lastCells(await boxScore([line('Jones', 17), line('Smith')])), ['17', '-', '-']);
});

test('Replay box score: a game without one says so, and the sum is called what it is', async () => {
  assert.match(await boxScore([]), /No box score for this game/);
  assert.match(await boxScore([line('Jones', 17)]), /<td>ALL PLAYERS<\/td>/);
});

/* Top Lineups, drawn from the rotation file. */
const rotation = (extra = {}) => ({ gc: 1, ta: 'AAA', tb: 'BBB', len: 2400, approx: false, gt: null,
  players: ['JONES, CARLIK', 'JONES, TYRIQUE', 'C, X', 'D, X', 'E<b>, X'].map(name =>
    ({ code: null, name, t: 'a', st: 1, sec: 2400, pm: 0, iv: [[0, 2400, 0]] })),
  lu: { a: [{ p: [0, 1, 2, 3, 4], s: 754, n: 6 }], b: [] }, ...extra });

async function lineupsOf(files) {
  const p = await open({ page: 'replay.html', body: 'replay-message', busy: false }, '', files, { CSS: { escape: s => s } });
  const draw = async gc => { await p.global.renderRotation(2012, gc, 0, 'Home', 'Away'); return p.el('lineups-list').innerHTML; };
  return { p, draw };
}

test('Replay lineups: names, time and margin from the rotation file, escaped', async () => {
  const html = await (await lineupsOf({ 'rotations/2012/1.json': rotation() })).draw(1);
  assert.match(html, /C \+ C\. Jones \+ D \+ E&lt;B&gt; \+ T\. Jones/);
  assert.match(html, /Home/);
  assert.match(html, /lineup-score positive">\+6</);
  assert.match(html, /Played: 12\.6 mins/);
  assert.doesNotMatch(html, /approximate/i);
});

test('Replay lineups: approximate clocks are said, and so is a game without a rotation file', async () => {
  const { draw } = await lineupsOf({ 'rotations/2012/1.json': rotation({ approx: true }), 'rotations/2012/2.json': null,
    'rotations/2012/3.json': rotation({ lu: undefined }), 'rotations/2012/4.json': rotation({ lu: { a: [], b: [] } }) });
  assert.match(await draw(1), /Approximate/);
  assert.match(await draw(2), /lineups of this game are not available/);
  assert.match(await draw(3), /lineups of this game are not available/);
  assert.match(await draw(4), /No five played 1\.5 minutes/);
});

test('Replay lineups: opening another game takes the last one\u2019s lineups away at once', async () => {
  const { p, draw } = await lineupsOf({ 'rotations/2012/1.json': rotation() });
  await draw(1);
  Object.assign(p.el('season-select'), { value: '2012' });
  Object.assign(p.el('game-select'), { value: '9', options: [{ dataset: {} }], selectedIndex: 0 });
  p.el('game-select').listeners.change[0]();
  assert.equal(p.el('lineups-list').innerHTML, '');
});
