const test = require('node:test');
const assert = require('node:assert');
const { storyText, sparklinePath, renderHubLatest } = require('../../docs/hub-latest.js');

const NAMES = { PAM: 'Valencia Basket', PAN: 'Panathinaikos', OLY: 'Olympiacos' };
const deps = {
  names: NAMES,
  short: n => 'N. Hayes-Davis',
  logo: c => '<img class="logo" alt="' + c + '">',
  playerLink: n => '<a>' + n + '</a>',
};
const opts = { names: NAMES, short: deps.short };

test('winner headline', () => {
  const s = (shot, clock) => storyText({ type: 'winner', player_name: 'HAYES-DAVIS, NIGEL', shot, clock }, opts);
  assert.strictEqual(s('3PT', '00:01'), 'N. Hayes-Davis wins it with a three with 0:01 left');
  assert.strictEqual(s('2PT', '00:12'), 'N. Hayes-Davis wins it with a two with 0:12 left');
  assert.strictEqual(s('Layup', '01:05'), 'N. Hayes-Davis wins it with a layup with 1:05 left');
});

test('comeback headline', () => {
  assert.strictEqual(storyText({ type: 'comeback', team: 'OLY', min_wp: 7 }, opts),
    'Olympiacos came back from a 7% chance to win');
});

test('margin headline', () => {
  assert.strictEqual(storyText({ type: 'margin', team: 'OLY', margin: 2 }, opts), 'Olympiacos hold on by 2');
  assert.strictEqual(storyText({ type: 'margin', team: 'OLY', margin: 12 }, opts), 'Olympiacos win by 12');
  assert.strictEqual(storyText(null, opts), null);
});

test('sparkline flips for away winner', () => {
  const wp = [[0, 0.9], [1, 0.2]];
  const nums = d => d.match(/-?\d+(\.\d+)?/g).map(Number);
  const home = nums(sparklinePath(wp, { width: 100, height: 40, winnerIsHome: true }));
  const away = nums(sparklinePath(wp, { width: 100, height: 40, winnerIsHome: false }));
  assert.ok(home[1] < 10 && home[3] > 30);   // starts at top, ends near bottom
  assert.ok(away[1] > 30 && away[3] < 10);   // starts near bottom, ends at top
  assert.strictEqual(home[2], 100);
});

const HL = {
  season: 2026,
  latest_round: { round: 14, games: [{ gamecode: 135, home: 'PAM', away: 'PAN', home_score: 83, away_score: 86 }] },
  game_of_round: { season: 2026, gamecode: 135, round: 14, home: 'PAM', away: 'PAN', home_score: 83, away_score: 86,
    wp: [[0, 0.6], [1, 0]], story: { type: 'winner', player_name: 'HAYES-DAVIS, NIGEL', shot: '3PT', clock: '00:01' } },
  top_performers: { round: 14, players: [{ name: 'WRIGHT, MOSES', team: 'MIL', pts: 29, reb: 8, ast: 2, pir: 35 }] },
};

test('render hides missing parts', () => {
  const html = renderHubLatest({ latest_round: null, game_of_round: { season: 2026, gamecode: 1, home: 'PAM', away: 'PAN',
    home_score: 1, away_score: 2, round: 1 } }, deps);
  assert.ok(!html.includes('hub-results'));
  assert.ok(!html.includes('hub-headline'));
  assert.strictEqual(renderHubLatest({}, deps), '');
  assert.strictEqual(renderHubLatest(null, deps), '');
});

test('render links', () => {
  const html = renderHubLatest(HL, deps);
  assert.ok(html.includes('href="recap.html?round=14&amp;game=135"') || html.includes('href="recap.html?round=14&game=135"'));
  assert.ok(html.includes('href="recap.html?round=14"'));
  assert.ok(html.includes('replay.html?season=2026'));
  assert.ok(html.includes('game=135'));
  assert.ok(html.includes('Round 14 results'));
  assert.ok(html.includes('wins it with a three'));
  assert.ok(html.includes('WRIGHT, MOSES'));
});

test('render escapes data', () => {
  const bad = JSON.parse(JSON.stringify(HL));
  bad.latest_round.games[0].home = '<b>';
  assert.ok(!renderHubLatest(bad, { ...deps, logo: () => '' }).includes('<b>'));
});
