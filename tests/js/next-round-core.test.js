const test = require('node:test');
const assert = require('node:assert');
const N = require('../../docs/next-round-core.js');

const NAMES = { PAR: 'Partizan', ZAL: 'Žalgiris' };
const ctx = {
  season: 2026, round: 20, league: { threes: 42, pace: 75.4 },
  name: t => NAMES[t] || t, club: t => '<a>' + (NAMES[t] || t) + '</a>', player: o => '<a>' + o.n + '</a>',
};
const stake = (k, now, win, loss) => ({ k, now, win, loss });
const game = over => Object.assign({
  h: 'PAR', a: 'ZAL', date: '2026-12-29', time: '20:45', gc: 194, p: 64.4, m: 3.77,
  stakes: { h: stake(10, 61.7, 71.19, 45.4), a: stake(10, 53.3, 67.45, 45.48) },
  style: { threes: [35.6, -1], pace: [73.7, -1] }, out: [{ t: 'ZAL', c: '002676', n: 'Arnas Butkevicius', k: 2 }],
}, over);
const text = html => html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();

test('percentages: whole, with <1% and >99% at the edges', () => {
  assert.deepEqual([0.49, 0.5, 53.3, 99.49, 99.5].map(v => N.pct(v)), ['<1%', '1%', '53%', '99%', '>99%']);
  assert.deepEqual([0, 100, 0.01, 99.99].map(v => N.pct(v, true)), ['0%', '100%', '<1%', '>99%']);
});

test('a published now of 0 or 100 may be rounded, so it is never shown as certain', () => {
  const html = N.stakesHtml(game({ stakes: { h: stake(10, 0, 0, 0), a: stake(10, 100, 100, 100) } }), ctx);
  const cells = [...html.matchAll(/<td[^>]*>([^<]*)<\/td>/g)].map(m => m[1].replace(/&lt;/, '<').replace(/&gt;/, '>'));
  assert.deepEqual(cells, ['<1%', '0%', '0%', '>99%', '100%', '100%']);
});

test('the forecast names the favourite, as the Season Hub rounds it, and the margin in whole points', () => {
  assert.equal(N.forecast(game(), ctx.name), 'Partizan 64% · by about 4 points');
  assert.equal(N.forecast(game({ p: 39.4, m: -2.73 }), ctx.name), 'Žalgiris 61% · by about 3 points');
  assert.equal(N.forecast(game({ p: 53, m: 0.9 }), ctx.name), 'Partizan 53% · by about 1 point');
  assert.equal(N.forecast(game({ p: 50.6, m: 0.49 }), ctx.name), 'Partizan 51% · by less than a point');
  assert.equal(N.forecast(game({ p: 49.8, m: -0.1 }), ctx.name), 'Žalgiris 50% · by less than a point');
});

test('one shared line is named once', () => {
  const html = N.stakesHtml(game(), ctx);
  assert.equal(html.split('Top 10 (at least the play-in)').length, 2);
  assert.match(text(html), /Top 10 \(at least the play-in\) now after a win after a loss Partizan 62% 71% 45% Žalgiris 53% 67% 45%/);
  assert.doesNotMatch(html, /<small>/);
  assert.match(html, /<th scope="row"/);
});

test('two different lines: each row names its own, and they are explained once', () => {
  const html = N.stakesHtml(game({ stakes: { h: stake(10, 40.2, 51.57, 30.98), a: stake(4, 40.5, 49.45, 30.02) } }), ctx);
  assert.match(text(html), /Partizan Top 10 40% 52% 31% Žalgiris Top 4 41% 49% 30%/);
  assert.equal(html.split('at least the play-in').length, 2);
  assert.equal(html.split('home advantage in the playoffs').length, 2);
});

test('a club without a line, and neither', () => {
  const one = text(N.stakesHtml(game({ stakes: { h: stake(6, 46.9, 51.47, 32.48), a: null } }), ctx));
  assert.match(one, /Top 6 \(straight to the playoffs\) .* Partizan 47% 51% 32% Žalgiris no clear change for first place or the top 4, 6, 8 or 10/);
  const none = text(N.stakesHtml(game({ stakes: { h: null, a: null } }), ctx));
  assert.match(none, /The result makes no clear difference to either club’s chance of first place or the top 4, 6, 8 or 10 ?\./);
  assert.doesNotMatch(none, /after a win/);
});

test('first place and the top 8, shared and beside another line', () => {
  const first = text(N.stakesHtml(game({ stakes: { h: stake(1, 62, 65, 45), a: stake(1, 2, 5, 0) } }), ctx));
  assert.match(first, /^First place \(meets the last play-in team\) now after a win after a loss Partizan 62% 65% 45% /);
  const mixed = text(N.stakesHtml(game({ stakes: { h: stake(8, 50, 100, 13), a: stake(1, 2, 5, 0) } }), ctx));
  assert.match(mixed, /Partizan Top 8 50% 100% 13% Žalgiris First place 2% 5% 0%/);
  assert.match(mixed, /First place \(meets the last play-in team\)\. Top 8 \(a second chance in the play-in\)\.$/);
});

test('how to read it names what is left out', () => {
  const page = text(N.pageHtml({ status: 'open', games: [game()] }, ctx, new Date(2026, 11, 26)));
  assert.match(page, /Other places, such as second against third, are not counted\./);
});

test('what to expect: both, one, none', () => {
  assert.equal(N.expectText({ threes: [35.6, -1], pace: [73.7, -1] }, ctx.league),
    'Fewer threes than usual: about 36% of shots (league 42%). Slower than usual: about 74 possessions a team (league 75).');
  assert.equal(N.expectText({ threes: [46, 1] }, ctx.league), 'More threes than usual: about 46% of shots (league 42%).');
  assert.equal(N.expectText({ pace: [77.1, 1] }, ctx.league), 'Faster than usual: about 77 possessions a team (league 75).');
  assert.equal(N.expectText({}, ctx.league), '');
  assert.doesNotMatch(text(N.cardHtml(game({ style: {} }), ctx)), /What to expect/);
});

test('missed the last game', () => {
  assert.equal(N.missedText(1), 'last game');
  assert.equal(N.missedText(3), 'last 3 games');
  assert.match(text(N.cardHtml(game(), ctx)), /Missed the last game Arnas Butkevicius \(Žalgiris\): last 2 games/);
  assert.doesNotMatch(text(N.cardHtml(game({ out: [] }), ctx)), /Missed the last game/);
});

test('the card: id, order of its parts, compare link with home first', () => {
  const html = N.cardHtml(game(), ctx);
  assert.match(html, /<section class="cl-card nr-card" id="PAR-ZAL" aria-labelledby="nr-PAR-ZAL">/);
  assert.match(html, /href="h2h\.html\?a=PAR&amp;b=ZAL" aria-label="Compare the teams: Partizan and Žalgiris"/);
  const at = ['29 Dec', 'Partizan', 'Forecast', 'What’s at stake', 'What to expect', 'Missed the last game', 'id="nr-history-PAR-ZAL" hidden', 'Compare the teams'].map(x => html.indexOf(x));
  assert.deepEqual(at, [...at].sort((a, b) => a - b));
  assert.ok(at[0] > 0);
  assert.match(html, /20:45/);
});

test('a played game: the score and the recap, nothing about what it was worth', () => {
  const html = N.cardHtml({ h: 'PAR', a: 'ZAL', date: '2026-12-29', time: '20:45', gc: 194, score: [84, 79] }, ctx);
  assert.match(text(html), /Final score 84–79/);
  assert.match(html, /href="recap\.html\?round=20&amp;game=194" aria-label="Game Recap: Partizan and Žalgiris"/);
  assert.doesNotMatch(html, /Forecast|at stake|What to expect|Missed/);
});

test('the date is the calendar day of the file, whatever the time zone', () => {
  assert.match(N.whenText('2026-12-29', '20:45:00'), /^Tue,? 29 Dec · 20:45$/);
  assert.match(N.whenText('2027-01-01', ''), /^Fri,? 1 Jan$/);
});

test('stale: from the day after the last unplayed game of the round', () => {
  const data = { games: [game(), game({ date: '2026-12-30' })] };
  assert.equal(N.stale(data, new Date(2026, 11, 30, 23, 59)), false);   // 0 days
  assert.equal(N.stale(data, new Date(2026, 11, 31, 0, 1)), true);      // 1 day
  assert.equal(N.stale({ games: [game({ score: [1, 2] })] }, new Date(2027, 0, 9)), false);
});

test('stale: a moved game does not silence it, and alone it brings no line', () => {
  const moved = game({ date: '2027-01-20' });
  assert.equal(N.stale({ games: [game(), moved] }, new Date(2026, 11, 30)), true);
  assert.equal(N.stale({ games: [game({ score: [1, 2] }), moved] }, new Date(2027, 1, 1)), false);
  // three days after the round's middle game (played or not) is still the round
  const late = game({ date: '2027-01-01' });
  assert.equal(N.stale({ games: [game({ score: [1, 2] }), late] }, new Date(2027, 0, 2)), true);
  assert.equal(N.stale({ games: [game(), late] }, new Date(2026, 11, 31)), false);
});

test('stale: a game played early does not silence it', () => {
  const games = [game({ date: '2026-03-10', score: [1, 2] }), game({ date: '2026-03-26' }), game({ date: '2026-03-27' })];
  assert.equal(N.stale({ games }, new Date(2026, 2, 27)), false);
  assert.equal(N.stale({ games }, new Date(2026, 2, 28)), true);
});

test('page: each status', () => {
  const now = new Date(2026, 11, 26);
  const open = N.pageHtml({ status: 'open', games: [game()] }, ctx, now);
  assert.match(open, /id="PAR-ZAL"/);
  assert.match(open, /<details class="nr-how"><summary>How to read this<\/summary>/);
  assert.match(open, /href="about\.html#next-round"/);
  assert.doesNotMatch(open, /being played or over/);
  assert.match(N.pageHtml({ status: 'open', games: [game()] }, ctx, new Date(2027, 0, 5)), /These games are being played or over; the next update brings the results\./);
  const over = N.pageHtml({ status: 'over', games: [] }, ctx, now);
  assert.match(over, /The regular season is over\./);
  assert.match(over, /href="playoffs\.html"/);
  for (const d of [{ status: 'waiting', games: [] }, { status: 'open', games: [] }]) {
    assert.match(N.pageHtml(d, ctx, now), /The next round’s games will show here once there is a forecast for them\./);
  }
});

test('names and codes are escaped', () => {
  const bad = '<img src=x>';
  const plain = { season: 2026, round: 20, league: ctx.league, name: () => bad, club: () => 'x', player: () => 'p' };
  const g = game({ h: '"><i>', time: bad, out: [{ t: 'ZAL', c: '1', n: 'x', k: 1 }] });
  const html = N.cardHtml(g, plain) + N.cardHtml({ h: 'A', a: 'B', date: '2026-12-29', time: bad, gc: '"<', score: ['<b>', 1] }, plain);
  assert.doesNotMatch(html, /<img|"><i>|<b><b>/);
  assert.match(html, /&lt;b&gt;–1/);
});
