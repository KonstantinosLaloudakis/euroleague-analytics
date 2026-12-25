const test = require('node:test');
const assert = require('node:assert/strict');
const P = require('../../docs/possession-starts-core.js');

const STARTS = ['steal', 'turnover', 'rebound', 'score', 'timeout', 'other'];
const INDEX = { season: 2026, open: true, seasons: [{ s: 2024 }, { s: 2025 }, { s: 2026 }] };
/* [possessions, points] per start, in STARTS order, as a league block of a season file */
const league = list => Object.fromEntries(STARTS.map((k, i) => [k, { n: list[i][0], pts: list[i][1], sec: k === 'other' ? null : 10 + i, x: 1.05 }]));
const PLAIN = league([[100, 131], [100, 113], [300, 345], [400, 440], [50, 55], [50, 52]]);

test('the address: the season and team asked for, and the defaults for wrong or missing ones', () => {
  assert.deepEqual(P.parseQuery('', INDEX), { season: 2026, team: null });
  assert.deepEqual(P.parseQuery('?season=2025&team=oly', INDEX), { season: 2025, team: 'OLY' });
  assert.deepEqual(P.parseQuery('?season=all&team=OLY', INDEX), { season: 'all', team: 'OLY' });
  for (const q of ['?season=1999&team=XXXX', '?season=abc&team=%3Cb%3E', '?season=2025.5&team=', '?season=']) {
    assert.deepEqual(P.parseQuery(q, INDEX), { season: 2026, team: null }, q);
  }
  assert.equal(P.parseQuery('?season=1999&team=XXX', INDEX).team, 'XXX');   // a code no season has: the page falls back
});

test('the address written', () => {
  assert.equal(P.url(2025, 'OLY', INDEX), 'possession-starts.html?season=2025&team=OLY');
  assert.equal(P.url('all', null, INDEX), 'possession-starts.html?season=all');
  assert.equal(P.url(1999, null, INDEX), 'possession-starts.html');
});

test('a row per start: share of all possessions, points per possession, seconds and shot value', () => {
  const rows = P.worthRows(PLAIN);
  assert.deepEqual(rows.map(r => r.k), STARTS);
  assert.deepEqual(rows[0], { k: 'steal', n: 100, share: 0.1, ppp: 1.31, sec: 10, x: 1.05 });
  assert.equal(rows[5].sec, null);
});

test('under 20 possessions there is no rate, seconds or shot value; a start that never happened is a row of nothing', () => {
  const rows = P.worthRows({ steal: { n: 19, pts: 30, sec: 6, x: 1.2 }, turnover: { n: 20, pts: 30, sec: null, x: null } });
  assert.deepEqual(rows[0], { k: 'steal', n: 19, share: 19 / 39, ppp: null, sec: null, x: null });
  assert.equal(rows[1].ppp, 1.5);
  assert.deepEqual(rows[4], { k: 'timeout', n: 0, share: 0, ppp: null, sec: null, x: null });
  assert.equal(P.worthRows({})[0].share, null);
});

test('the sentence names the largest gap, from the numbers', () => {
  assert.equal(P.lead(P.worthRows(PLAIN)),
    'Teams scored 1.31 points per possession after a steal and 1.10 after the opponent scores and after their own timeout: a gap of 0.21, the largest between two kinds of start.');
  const other = league([[100, 105], [100, 113], [100, 125], [400, 440], [50, 60], [50, 80]]);   // rebounds first, steals last; "other" never counts
  assert.equal(P.lead(P.worthRows(other)),
    'Teams scored 1.25 points per possession after a defensive rebound and 1.05 after a steal: a gap of 0.20, the largest between two kinds of start.');
});

test('the sentence when the starts are level, and when there is too little to compare', () => {
  const level = league([[100, 110], [100, 110], [100, 110], [100, 110], [100, 110], [100, 200]]);
  assert.equal(P.lead(P.worthRows(level)), 'Teams scored 1.10 points per possession after every kind of start.');
  const early = league([[30, 39], [12, 20], [30, 33], [30, 30], [0, 0], [30, 30]]);
  assert.match(P.lead(P.worthRows(early)), /^Teams scored 1\.30 points per possession after a steal and 1\.00 after the opponent scores: a gap of 0\.30/);
  assert.equal(P.lead(P.worthRows(league([[12, 20], [3, 3], [30, 33], [1, 0], [0, 0], [30, 30]]))), 'Too few possessions yet to compare the starts.');
});

test('second chances and other starts in words', () => {
  const rows = P.worthRows(PLAIN);
  assert.equal(P.secondText({ n: 130, pts: 165 }, rows),
    'Second chances: 13% of possessions had an offensive rebound, and from that rebound on they scored 1.27 points each. The table counts these points too.');
  assert.equal(P.secondText({ n: 19, pts: 30 }, rows), '');
  assert.equal(P.otherText(rows), 'Not in the table: 5% of possessions open a period, or the play-by-play does not show how they began. They scored 1.04 points each.');
  assert.equal(P.otherText(P.worthRows(league([[100, 100], [0, 0], [0, 0], [0, 0], [0, 0], [3, 2]]))),
    'Not in the table: 3% of possessions open a period, or the play-by-play does not show how they began.');
  assert.equal(P.otherText(P.worthRows(league([[100, 100], [0, 0], [0, 0], [0, 0], [0, 0], [0, 0]]))), '');
});

const margin = list => Object.fromEntries(STARTS.map((k, i) => [k, list[i]]));
const TEAMS = {
  AAA: { g: 3, margin: margin([[10, 9], [10, 9], [10, 9], [10, 9], [10, 9], [10, 9]]) },
  BBB: { g: 3, margin: margin([[30, 20], [10, 20], [70, 30], [10, 10], [0, 0], [5, 5]]) },
  CCC: { g: 3, margin: margin([[5, 9], [5, 9], [5, 9], [5, 9], [5, 9], [5, 9]]) },
};

test('margin rows: best first, points a game, and the parts add up to the total', () => {
  const rows = P.marginRows(TEAMS);
  assert.deepEqual(rows.map(r => r.t), ['BBB', 'AAA', 'CCC']);
  assert.equal(rows[0].parts.rebound, 40 / 3);
  assert.equal(rows[0].total.toFixed(1), '13.3');
  for (const r of rows) assert.equal(Object.values(r.parts).reduce((a, b) => a + b, 0).toFixed(1), r.total.toFixed(1));
});

test('the sentence for the top team, tied and early', () => {
  const name = t => 'Team ' + t;
  assert.equal(P.marginText(P.marginRows(TEAMS), name),
    'Team BBB has the best margin, +13.3 points a game. Its largest part, +13.3, comes from possessions after a defensive rebound.');
  assert.equal(P.marginText(P.marginRows({ DDD: TEAMS.BBB, BBB: TEAMS.BBB, CCC: TEAMS.CCC }), name),
    'Team BBB and Team DDD share the best margin, +13.3 points a game.');
  assert.equal(P.marginText(P.marginRows({ AAA: { g: 1, margin: margin(Array(6).fill([4, 4])) } }), name), 'No team has scored more than its opponents yet.');
  assert.equal(P.marginText([], name), '');
});

test('one team: its own, its opponents\u2019 and the league\u2019s rows', () => {
  const file = { league: PLAIN, teams: { OLY: { off: { steal: [40, 60], timeout: [5, 9] }, def: { steal: [20, 22], score: [60, 60] } } } };
  const rows = P.teamRows(file, 'OLY');
  assert.deepEqual(rows.map(r => r.k), STARTS);
  assert.deepEqual(rows[0].team, { n: 40, share: 40 / 45, ppp: 1.5 });
  assert.deepEqual(rows[0].opp, { n: 20, share: 0.25, ppp: 1.1 });
  assert.deepEqual(rows[0].league, { n: 100, share: 0.1, ppp: 1.31 });
  assert.deepEqual(rows[4].team, { n: 5, share: 5 / 45, ppp: null });
  assert.equal(P.teamRows(file, 'XXX')[0].team.share, null);
});

const zone = (n, pts, quick) => ({ n, pts, quick });

test('misses over the seasons with real clocks only', () => {
  const seasons = [{ s: 2007, misses: { rim: [500, 900, null], mid: [500, 900, null], three: [500, 900, null] } },
    { s: 2011, misses: { rim: [100, 110, 0.4], mid: [100, 120, 0.3], three: [100, 130, 0.2], ft: [9, 9, 0.1] } },
    { s: 2012, misses: { rim: [200, 230, 0.5], three: [50, 50, 0.3] } }];
  const all = { rim: { quick: 0.47 }, mid: { quick: 0.3 }, three: { quick: 0.23 } };
  assert.deepEqual(P.missSums({ seasons, all: { misses: all } }),
    { seasons: [2011, 2012], zones: { rim: zone(300, 340, 0.47), mid: zone(100, 120, 0.3), three: zone(150, 180, 0.23) } });
});

test('the answer about long rebounds reads right whichever way the numbers fall', () => {
  const say = (three, rim) => P.missText({ three, rim, mid: zone(1000, 1100, 0.3) });
  assert.equal(say(zone(1000, 1125, 0.265), zone(1000, 1136, 0.404)),
    'No. The first shot came within 8 seconds 27% of the time after a missed three, against 40% after a miss at the rim. Points per possession were much the same: 1.13 and 1.14.');
  assert.equal(say(zone(1000, 1300, 0.5), zone(1000, 1100, 0.3)),
    'Yes. The first shot came within 8 seconds 50% of the time after a missed three, against 30% after a miss at the rim. Points per possession were 1.30 after a missed three and 1.10 after a miss at the rim.');
  assert.equal(say(zone(1000, 1100, 0.301), zone(1000, 1100, 0.299)),
    'No. The first shot came within 8 seconds 30% of the time both after a missed three and after a miss at the rim. Points per possession were much the same: 1.10 and 1.10.');
  assert.equal(say(zone(19, 20, 0.3), zone(1000, 1100, 0.3)), 'Too few timed misses yet to say.');
  assert.equal(say(zone(100, 110, null), zone(1000, 1100, 0.3)), 'Too few timed misses yet to say.');
  assert.equal(P.missText({}), 'Too few timed misses yet to say.');
});

test('what repeats is said only while the numbers say it', () => {
  const stability = (often, worth) => ({ often: { steal: often, turnover: 0.6 }, worth: { steal: worth, turnover: 0.01 } });
  assert.match(P.stabilityText(stability(0.47, 0.11)), /^Teams differ more in how often they get each start than in what they score after it\./);
  assert.equal(P.stabilityText(stability(0.47, 0.3)), '');
  assert.equal(P.stabilityText(stability(0.1, 0.11)), '');
  assert.equal(P.stabilityText({ often: { steal: null }, worth: { steal: null } }), '');
});

test('the lines through the years: a value a season, none under 20 possessions', () => {
  const l = (n, pts) => Object.fromEntries(STARTS.map(k => [k, [n, pts]]));
  const lines = P.yearLines({ seasons: [{ s: 2025, league: l(100, 110) }, { s: 2026, league: Object.assign(l(100, 120), { timeout: [19, 30] }) }] });
  assert.deepEqual(lines.seasons, [2025, 2026]);
  assert.deepEqual(lines.values.steal, [1.1, 1.2]);
  assert.deepEqual(lines.values.timeout, [1.1, null]);
});

test('formats', () => {
  assert.equal(P.points(1.3), '1.30');
  assert.equal(P.points(null), '\u2013');
  assert.equal(P.percent(0.004), 'under 1%');
  assert.equal(P.percent(0), '0%');
  assert.equal(P.percent(null), '\u2013');
});
