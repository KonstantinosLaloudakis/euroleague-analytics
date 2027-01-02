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
