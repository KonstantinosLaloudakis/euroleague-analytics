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
