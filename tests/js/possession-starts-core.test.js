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
    'Teams scored 1.31 points per possession after a steal and 1.10 after the opponent scores and after their own timeout: a gap of 0.21, the widest in this table.');
  const other = league([[100, 105], [100, 113], [100, 125], [400, 440], [50, 60], [50, 80]]);   // rebounds first, steals last; "other" never counts
  assert.equal(P.lead(P.worthRows(other)),
    'Teams scored 1.25 points per possession after a defensive rebound and 1.05 after a steal: a gap of 0.20, the widest in this table.');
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
  assert.equal(P.otherText(rows), 'Not in the table: 5% of possessions. They open a period or follow the team’s own free throws, or the play-by-play does not show how they began. They scored 1.04 points each.');
  assert.equal(P.otherText(P.worthRows(league([[100, 100], [0, 0], [0, 0], [0, 0], [0, 0], [3, 2]]))),
    'Not in the table: 3% of possessions. They open a period or follow the team’s own free throws, or the play-by-play does not show how they began.');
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
    'Team BBB has the best margin, +13.3 points a game. Its biggest plus, +13.3 a game, comes from possessions after a defensive rebound.');
  const best = (k, i) => P.marginText(P.marginRows({ AAA: { g: 1, margin: margin(Array.from({ length: 6 }, (_, j) => (j === i ? [9, 4] : [1, 1]))) } }), name);
  assert.match(best('steal', 0), / comes from possessions that start with a steal\.$/);
  assert.match(best('timeout', 4), / comes from possessions after its own timeout\.$/);
  assert.match(best('other', 5), / Its biggest plus, \+5\.0 a game, comes from other starts\.$/);
  assert.equal(P.marginText(P.marginRows({ DDD: TEAMS.BBB, BBB: TEAMS.BBB, CCC: TEAMS.CCC }), name),
    'Team BBB and Team DDD share the best margin, +13.3 points a game.');
  assert.equal(P.marginText(P.marginRows({ AAA: { g: 1, margin: margin(Array(6).fill([4, 4])) } }), name), 'No team has scored more than its opponents yet.');
  assert.equal(P.marginText([], name), '');
  assert.deepEqual(P.marginRows({ AAA: { g: 0, margin: margin(Array(6).fill([0, 0])) } }), []);   // no game in the margin yet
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

/* A season row's misses: possessions, points, quick first shots, timed first shots. */
test('misses over the seasons with real clocks only, all three figures from the same rows', () => {
  const seasons = [{ s: 2007, misses: { rim: [500, 900, null, 0], mid: [500, 900, null, 0], three: [500, 900, null, 0] } },
    { s: 2011, misses: { rim: [100, 110, 40, 100], mid: [100, 120, 30, 100], three: [100, 130, 20, 80], ft: [9, 9, 1, 9] } },
    { s: 2012, misses: { rim: [200, 230, 50, 100], three: [50, 50, 10, 20] } }, { s: 2013, misses: { mid: [3, 2, 0, 0] } }];
  const all = { rim: { quick: 0.99 }, mid: { quick: 0.99 }, three: { quick: 0.99 } };   // not read
  assert.deepEqual(P.missSums({ seasons, all: { misses: all } }),
    { seasons: [2011, 2012, 2013], zones: { rim: zone(300, 340, 0.45), mid: zone(103, 122, 0.3), three: zone(150, 180, 0.3) } });
});

test('the answer about long rebounds reads right whichever way the numbers fall', () => {
  const say = (three, rim) => P.missText({ three, rim, mid: zone(1000, 1100, 0.3) });
  assert.equal(say(zone(1000, 1125, 0.265), zone(1000, 1136, 0.404)),
    'Less often than misses at the rim do. After a missed three (the long rebounds), 27% of first shots came within 8 seconds, against 40% after a miss at the rim. Points per possession were much the same: 1.13 and 1.14.');
  assert.equal(say(zone(1000, 1300, 0.5), zone(1000, 1100, 0.3)),
    'More often than misses at the rim do. After a missed three (the long rebounds), 50% of first shots came within 8 seconds, against 30% after a miss at the rim. Points per possession were 1.30 after a missed three and 1.10 after a miss at the rim.');
  assert.equal(say(zone(1000, 1100, 0.301), zone(1000, 1100, 0.299)),
    'As often as misses at the rim do. After a missed three (the long rebounds) as after a miss at the rim, 30% of first shots came within 8 seconds. Points per possession were much the same: 1.10 and 1.10.');
  assert.equal(say(zone(19, 20, 0.3), zone(1000, 1100, 0.3)), 'Too few timed misses yet to say.');
  assert.equal(say(zone(100, 110, null), zone(1000, 1100, 0.3)), 'Too few timed misses yet to say.');
  assert.equal(P.missText({}), 'Too few timed misses yet to say.');
});

test('what repeats is said only while the numbers say it', () => {
  const stability = (often, worth) => ({ often: { steal: often, turnover: 0.6 }, worth: { steal: worth, turnover: 0.01 } });
  assert.equal(P.stabilityText(stability(0.47, 0.11)),
    'How often a team gets each start is something it mostly keeps doing. How well it scores after it, compared with its own average, is not.');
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
