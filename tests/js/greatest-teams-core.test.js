/* GreatestTeamsCore on made-up rows, so nothing here changes with the games being played. */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const constants = fs.readFileSync(path.join(__dirname, '../../docs/constants.js'), 'utf8');
globalThis.TEAM_NAMES = new Function('return ' + /const TEAM_NAMES = (\{[\s\S]*?\n\});/.exec(constants)[1])();
const G = require('../../docs/greatest-teams-core.js');

/* [team, season, strength, finish] in score order; `b` follows strength alone. */
function make(list, now) {
  const bonus = { title: 4, final: 2, ff: 1 };
  const teams = list.map(([t, s, st, f]) => ({ t, s, w: 20, l: 2, f, r: 1, n: 18, st, sc: st + (bonus[f] || 0) }));
  teams.sort((a, b) => b.sc - a.sc);
  const strong = teams.slice().sort((a, b) => b.st - a.st);
  teams.forEach((r, i) => { r.a = i + 1; r.b = strong.indexOf(r) + 1; });
  return { seasons: [2007, 2025], bonus, sd: 11.6, teams, now: now || null };
}

const data = make([
  ['BAR', 2009, 8.8, 'title'],      // a1 b1
  ['MAD', 2013, 8.7, 'final'],      // a2 b2
  ['CSK', 2015, 4.1, 'title'],
  ['BAR', 2008, 6.7, 'ff'],
  ['OLY', 2011, 1.2, 'title'],
  ['PAN', 2023, -0.3, 'title'],
  ['OLY', 2019, 3.0, 'stopped'],
  ['MAD', 2016, 2.0, 'po'],
  ['CED', 2014, -5.0, 'rs'],
  ['IST', 2020, 3.8, 'title'],
  ['ULK', 2024, 2.5, 'title'],
], { season: 2026, teams: [
  { t: 'PAM', s: 2026, w: 5, l: 1, r: 1, n: 20, st: 4.0, b: 4 },
  { t: 'OLY', s: 2026, w: 4, l: 2, r: 2, n: 20, st: 1.0, b: 9 },
] });
const row = (t, s) => data.teams.find(r => r.t === t && r.s === s);
const DEFAULTS = { by: 'score', team: null, era: null, a: 'OLY-2011', b: 'PAN-2023', match: false };
const state = change => Object.assign({}, DEFAULTS, change);
const keys = rows => rows.map(r => r.t + '-' + r.s);

test('parseQuery: the defaults', () => {
  assert.deepEqual(G.parseQuery('', data), DEFAULTS);
});

test('parseQuery: good values', () => {
  assert.deepEqual(G.parseQuery('?by=strength&team=oly&era=old&a=BAR-2009&b=PAM-2026', data),
    { by: 'strength', team: 'OLY', era: 'old', a: 'BAR-2009', b: 'PAM-2026', match: true });
  assert.deepEqual(G.parseQuery('?a=bar-2009&b=Pam-2026', data), state({ a: 'BAR-2009', b: 'PAM-2026', match: true }));
});

test('parseQuery: a bad value falls back by itself, the others stay', () => {
  const bad = ['?by=luck', '?team=XXX', '?team=PAM', '?era=middle', '?a=OLY-1999', '?a=x', '?a=BAR-2009-1', '?b=%3Cscript%3E', '?a=', '?zz=1'];
  for (const q of bad) assert.deepEqual(G.parseQuery(q, data), DEFAULTS, q);
  assert.deepEqual(G.parseQuery('?a=BAR-2009', data), state({ a: 'BAR-2009', match: true }));
  assert.deepEqual(G.parseQuery('?a=x&b=x', data), DEFAULTS);
  assert.deepEqual(G.parseQuery('?team=XXX&era=new&b=MAD-2013', data), state({ era: 'new', b: 'MAD-2013', match: true }));
  assert.deepEqual(G.parseQuery('?a=BAR-2009&b=BAR-2009', data), state({ a: 'BAR-2009', b: 'BAR-2009', match: true }));
  assert.deepEqual(G.parseQuery('?b=PAN-2023', data), state({ match: true }));   // a shared default pair
});

test('query: only what differs from the default, both sides of a chosen match-up, and back again', () => {
  assert.equal(G.query(DEFAULTS), '');
  assert.equal(G.query(state({ team: 'OLY' })), '?team=OLY');
  assert.equal(G.query(state({ match: true })), '?a=OLY-2011&b=PAN-2023');
  assert.equal(G.query(state({ by: 'strength', era: 'new', a: 'BAR-2009', match: true })), '?by=strength&era=new&a=BAR-2009&b=PAN-2023');
  for (const by of ['score', 'strength']) {
    for (const team of [null, 'BAR']) {
      for (const era of [null, 'old', 'new']) {
        for (const s of [state({ by, team, era }), state({ by, team, era, match: true }), state({ by, team, era, a: 'PAM-2026', b: 'BAR-2008', match: true })]) {
          assert.deepEqual(G.parseQuery(G.query(s), data), s);
        }
      }
    }
  }
});

test('list: the place is the all-time one for the chosen order, also under a filter', () => {
  const all = G.list(data, DEFAULTS);
  assert.deepEqual(all.map(r => r.place), data.teams.map((r, i) => i + 1));
  const strength = G.list(data, state({ by: 'strength' }));
  assert.deepEqual(keys(strength).slice(0, 3), ['BAR-2009', 'MAD-2013', 'BAR-2008']);
  assert.deepEqual(strength.map(r => r.place), data.teams.map((r, i) => i + 1));
  const bar = G.list(data, state({ team: 'BAR' }));
  assert.deepEqual(keys(bar), ['BAR-2009', 'BAR-2008']);
  assert.deepEqual(bar.map(r => r.place), [row('BAR', 2009).a, row('BAR', 2008).a]);
});

test('list: eras part at 2015-16, and a club can have no season in one', () => {
  const old = G.list(data, state({ era: 'old' })), since = G.list(data, state({ era: 'new' }));
  assert.ok(old.every(r => r.s <= 2015) && since.every(r => r.s >= 2016));
  assert.equal(old.length + since.length, data.teams.length);
  assert.deepEqual(keys(G.list(data, state({ team: 'CSK', era: 'old' }))), ['CSK-2015']);
  assert.deepEqual(G.list(data, state({ team: 'CSK', era: 'new' })), []);
});

test('odds: equal strengths are even, a huge gap stops at 99, and swapping the teams swaps the numbers', () => {
  assert.deepEqual(G.odds(3, 3, 11.6), [50, 50]);
  assert.deepEqual(G.odds(500, -500, 11.6), [99, 1]);
  assert.deepEqual(G.odds(-500, 500, 11.6), [1, 99]);
  assert.deepEqual(G.odds(11.6, 0, 11.6), [84, 16]);   // one sd: Phi(1) = 0.8413
  assert.deepEqual(G.odds(0, 5.8, 11.6), [31, 69]);    // half an sd
  for (let gap = -40; gap <= 40; gap += 0.07) {
    const [a, b] = G.odds(gap, 0, 11.6);
    assert.equal(a + b, 100);
    assert.ok(Number.isInteger(a) && a >= 1 && a <= 99);
    assert.deepEqual(G.odds(0, gap, 11.6), [b, a], String(gap));
  }
});

test('surprises: five champions, the weakest first', () => {
  assert.deepEqual(keys(G.surprises(data)), ['PAN-2023', 'OLY-2011', 'ULK-2024', 'IST-2020', 'CSK-2015']);
});

test('sentence: the title, and "the most" only for the strongest of all', () => {
  assert.equal(G.sentence(row('BAR', 2009), DEFAULTS, data),
    'FC Barcelona went 20–2 and won the title. They were 8.8 points a game better than the average of the season’s seven best other teams, the most since 2007-08.');
  assert.equal(G.sentence(row('MAD', 2013), DEFAULTS, data),
    'Real Madrid went 20–2 and lost the final. They were 8.7 points a game better than the average of the season’s seven best other teams.');
});

test('sentence: every other finish', () => {
  const first = (t, s) => G.sentence(row(t, s), DEFAULTS, data).split('. ')[0];
  assert.equal(first('BAR', 2008), 'FC Barcelona went 20–2 and reached the Final Four');
  assert.equal(first('MAD', 2016), 'Real Madrid had a record of 20–2 and went out in the playoffs');
  assert.equal(first('CED', 2014), 'Cedevita Zagreb had a record of 20–2 and did not get past the regular season');
  assert.equal(first('OLY', 2019), 'Olympiacos had a record of 20–2 when the season was stopped');
  for (const [f, words] of [['pi', 'went out in the play-in'], ['ts', 'went out in the Top 16']]) {
    assert.ok(G.sentence(Object.assign({}, row('MAD', 2016), { f }), DEFAULTS, data).includes(words), f);
  }
});

test('sentence: a strength below zero, and one that rounds to zero', () => {
  assert.equal(G.sentence(row('PAN', 2023), DEFAULTS, data),
    'Panathinaikos went 20–2 and won the title. Over the season they were 0.3 points a game behind the average of the seven best other teams, and won it anyway.');
  assert.match(G.sentence(row('CED', 2014), DEFAULTS, data), /they were 5\.0 points a game behind the average of the seven best other teams\.$/);
  assert.match(G.sentence(Object.assign({}, row('MAD', 2016), { st: -0.04 }), DEFAULTS, data), /They were level with the average of the season’s seven best other teams\.$/);
});

test('sentence: under a filter it says what it is the best of', () => {
  const last = s => G.sentence(G.list(data, s)[0], s, data).split(/(?<=\.) /).pop();
  assert.equal(last(state({ team: 'OLY' })), 'No Olympiacos team since 2007-08 ranks higher.');
  assert.equal(last(state({ era: 'old' })), 'No team from 2007-08 to 2015-16 ranks higher.');
  assert.equal(last(state({ era: 'new' })), 'No team since 2016-17 ranks higher.');
  assert.equal(last(state({ team: 'MAD', era: 'new' })), 'No Real Madrid team since 2016-17 ranks higher.');
});

test('matchText: the edge, the same team twice, no gap, and a season still being played', () => {
  const oly = row('OLY', 2011), pan = row('PAN', 2023);
  assert.equal(G.matchText(oly, pan, 11.6), 'The edge goes to Olympiacos 2011-12, with a strength of +1.2 against −0.3 for Panathinaikos 2023-24.');
  assert.equal(G.matchText(pan, oly, 11.6), G.matchText(oly, pan, 11.6));
  assert.equal(G.matchText(oly, oly, 11.6), 'That is the same team twice. Pick two different ones to compare them.');
  assert.equal(G.matchText(oly, Object.assign({}, pan, { st: 1.2 }), 11.6),
    'Too close to call: a strength of +1.2 for Olympiacos 2011-12 and +1.2 for Panathinaikos 2023-24.');
  assert.match(G.matchText(data.now.teams[0], oly, 11.6), /^The edge goes to Valencia Basket 2026-27 \(so far\), with/);
});

test('the pickers: every club and season there is, and the season that goes with a new club', () => {
  assert.deepEqual(G.find(data, 'PAM-2026'), data.now.teams[0]);
  assert.equal(G.find(data, 'PAM-2009'), null);
  const clubs = G.clubs(data);
  assert.deepEqual(clubs.map(c => c.name), clubs.map(c => c.name).slice().sort((a, b) => a.localeCompare(b)));
  assert.ok(clubs.some(c => c.code === 'PAM'), 'a club with only the current season');
  assert.deepEqual(G.seasonsOf(data, 'OLY'), [2026, 2019, 2011]);
  assert.equal(G.switchClub(data, 'OLY-2011', 'MAD'), 'MAD-2013');   // MAD has no 2011: its best
  assert.equal(G.switchClub(data, 'BAR-2008', 'OLY'), 'OLY-2011');   // the best by score
  assert.equal(G.switchClub(data, 'MAD-2016', 'OLY'), 'OLY-2011');
  assert.equal(G.switchClub(data, 'OLY-2019', 'OLY'), 'OLY-2019');
  assert.equal(G.switchClub(data, 'BAR-2009', 'PAM'), 'PAM-2026');
});

test('no season being played', () => {
  const none = make([['OLY', 2011, 1.2, 'title'], ['PAN', 2023, -0.3, 'title']]);
  assert.deepEqual(G.parseQuery('?a=PAM-2026', none), DEFAULTS);
  assert.deepEqual(G.seasonsOf(none, 'OLY'), [2011]);
});

test('placeLine: for the team-season page', () => {
  assert.deepEqual(G.placeLine(data, 'BAR', 2009), { text: '1st of 11 in Greatest Teams', href: 'greatest-teams.html?team=BAR' });
  assert.equal(G.placeLine(data, 'PAM', 2026), null);   // not ranked yet
  assert.equal(G.placeLine(data, 'BAR', 2010), null);
  assert.equal(G.placeLine(null, 'BAR', 2009), null);
  assert.equal(G.placeLine({}, 'BAR', 2009), null);
});

test('the list from 2001-02 says why 2000-01 is missing', () => {
  assert.equal(G.leftOutNote({ seasons: [2001, 2025] }),
    '2000-01 is left out: Maccabi, Panathinaikos, CSKA and Efes played in a rival competition, the SuproLeague, so its teams did not face Europe’s full field.');
  assert.equal(G.leftOutNote({ seasons: [2007, 2025] }), '');
});
