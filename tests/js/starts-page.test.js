/* The "Is it real yet?" page as a whole (page-harness.js). Similar starts come from the data file; the season in progress is made
   up, so nothing here changes with the games being played. */
const test = require('node:test');
const assert = require('node:assert/strict');
const { json, open: openPage } = require('./page-harness.js');
const S = require('../../docs/starts-core.js');

const FILE = 'starts/index.json';
const built = json(FILE);
const res = (w, n) => 'W'.repeat(w) + 'L'.repeat(n - w);
const NOW = { season: 2040, teams: [['OLY', 14, 19], ['MAD', 11, 19], ['BAR', 9, 18], ['PAN', 6, 18], ['ASV', 2, 18]].map(([t, w, n]) => ({ t, r: res(w, n) })) };
const data = change => ({ [FILE]: Object.assign(json(FILE), { now: NOW }, change) });
const open = (search, files, extra) => openPage({ page: 'starts.html', body: 'st-body', title: 'st-title', sub: 'st-since' }, search, files || data(), extra);

/* A file with just these teams of finished seasons. */
const made = teams => data({ now: null, teams: teams.map(([s, t, w, n, rw, rest, f]) => ({ s, t, r: res(w, n) + res(rw, rest), f })) });

const textOf = html => html.replace(/<span class="team-badge"[^>]*>[^<]*<\/span>/g, '').replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim();
const rows = html => html.split('<tr').slice(2).map(r => r.split('</tr>')[0]);
const nowCard = p => p.body.split(/(?=<section )/).find(s => s.includes('id="st-now-h"'));
const say = p => textOf(p.el('st-say').innerHTML);
const list = p => p.el('st-list').innerHTML;
const chart = p => p.el('st-svg').innerHTML;
const choose = (p, id, value) => { p.el(id).value = value; p.el(id).listeners.change.forEach(fn => fn({ target: p.el(id) })); };
const chosen = p => ['st-games', 'st-wins'].map(id => +/value="(\d+)" selected/.exec(p.el(id).innerHTML)[1]);
const everything = p => p.body + p.el('st-say').innerHTML + list(p) + chart(p) + p.el('st-curve').innerHTML;

test('the real file loads: no errors, nothing missing in the output, no words of a forecast', async () => {
  const p = await open('', {});
  assert.deepEqual(p.errors, []);
  assert.deepEqual(p.replaced, []);
  assert.match(p.body, /id="similar"/);
  assert.doesNotMatch(everything(p), /undefined|NaN|>null|Infinity/);
  assert.doesNotMatch(textOf(everything(p)), /chance|probability|\bwill\b|forecast/i);
  assert.equal(p.sub, ', since 2016-17');
});

test('the notes of the first card and of the curve link to About', async () => {
  const p = await open('');
  const how = /href="about\.html#starts">How it works<\/a>/g;
  assert.equal((p.body.match(how) || []).length, 2);
  assert.match(nowCard(p), how);
  assert.match(textOf(nowCard(p)), /Similar = the same number of games, wins within one, and at least 8 games still to play\./);
});

test('the three cards in order', async () => {
  const p = await open('');
  const at = ['st-now-h', 'st-pick-h', 'st-curve-h'].map(id => p.body.indexOf('id="' + id + '"'));
  assert.ok(at.every(i => i >= 0), String(at));
  assert.deepEqual(at, at.slice().sort((a, b) => a - b));
});

test('this season: every team with its own number of games, the club page, and a link to its start', async () => {
  const p = await open('');
  const card = nowCard(p), want = S.nowRows(data()[FILE]);
  assert.match(textOf(card), /after 18 or 19 games/);
  assert.equal(rows(card).length, 5);
  want.forEach((r, i) => {
    const row = rows(card)[i], text = textOf(row);
    assert.ok(row.includes('href="starts.html?games=' + r.games + '&amp;wins=' + r.w + '#similar"'), row);
    assert.ok(text.includes(r.w + '\u2013' + r.l + ' ' + r.n + ' '), text);
    if (r.pct !== null) assert.ok(text.includes(Math.round(100 * r.pct) + '% ' + Math.round(100 * r.lo) + '\u2013' + Math.round(100 * r.hi) + '%'), text);
    assert.ok(text.endsWith(r.playoffs[0] + ' of ' + r.playoffs[1] + ' ' + r.ff[0] + ' of ' + r.ff[1]), text);
  });
  assert.deepEqual(want.map(r => r.games), [19, 19, 18, 18, 18]);
});

test('this season: the club name leads to the season page of the club, where there is one', async () => {
  const season = json('clubs/index.json').season;
  const p = await open('', data({ now: { season, teams: NOW.teams } }));
  assert.ok(nowCard(p).includes('href="clubs.html?team=OLY&amp;season=' + season + '"'), nowCard(p));
});

test('between seasons there is no table, and the start is 6 wins in 10 games', async () => {
  const p = await open('', data({ now: null }));
  assert.doesNotMatch(p.body, /st-now-h/);
  assert.deepEqual(chosen(p), [10, 6]);
  assert.match(say(p), /within one win of 6\u20134 after 10 games since 2016-17/);
  assert.deepEqual(p.errors, []);
});

test('before anyone has three games, a sentence instead of the table', async () => {
  const p = await open('', data({ now: { season: 2040, teams: [{ t: 'OLY', r: 'WW' }] } }));
  assert.match(textOf(nowCard(p)), /This season\u2019s starts appear here once teams have played three games\./);
  assert.doesNotMatch(nowCard(p), /<table/);
  assert.deepEqual(chosen(p), [10, 6]);
  assert.deepEqual(p.errors, []);
});

test('the start in the address is picked; a bad one gives the middle team\u2019s', async () => {
  assert.deepEqual(chosen(await open('?games=10&wins=6')), [10, 6]);
  const usual = S.defaultStart(data()[FILE]);
  for (const q of ['', '?games=99&wins=40', '?games=abc', '?games=10']) {
    const p = await open(q);
    assert.deepEqual(chosen(p), [usual.games, usual.wins], q);
    assert.deepEqual(p.errors, [], q);
    assert.deepEqual(p.replaced, [], q);
  }
});

test('the selects offer every number of games and wins up to it; a change updates the address and keeps the wins if it can', async () => {
  const p = await open('?games=10&wins=6');
  const values = id => [...p.el(id).innerHTML.matchAll(/value="(\d+)"/g)].map(m => +m[1]);
  assert.deepEqual([values('st-games')[0], values('st-games').length], [built.first, built.last - built.first + 1]);
  assert.deepEqual(values('st-wins'), [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]);
  choose(p, 'st-games', '19');
  assert.deepEqual(chosen(p), [19, 6]);
  assert.equal(values('st-wins').length, 20);
  choose(p, 'st-games', '4');
  assert.deepEqual(chosen(p), [4, 4]);
  choose(p, 'st-wins', '1');
  assert.deepEqual(p.replaced, ['starts.html?games=19&wins=6', 'starts.html?games=4&wins=4', 'starts.html?games=4&wins=1']);
  assert.match(say(p), /within one win of 1\u20133 after 4 games/);
});

test('the sentence and the table of a start', async () => {
  const p = await open('?games=19&wins=10');
  const found = S.similar(built, 19, 10), out = S.summary(found, built);
  const pct = x => Math.round(100 * x) + '%';
  assert.equal(say(p), out.n + ' teams with at least 8 games still to play had a record within one win of 10\u20139 after 19 games since 2016-17. They then won ' + pct(out.pct)
    + ' of their remaining games; the middle 8 in 10 won between ' + pct(out.lo) + ' and ' + pct(out.hi) + '. ' + out.playoffs[0] + ' of ' + out.playoffs[1]
    + ' reached the playoffs, ' + out.ff[0] + ' the Final Four, ' + out.titles[0] + ' won the title.');
  assert.equal(rows(list(p)).length, 15);
  assert.ok(list(p).includes('Show all ' + out.n));
  assert.ok(rows(list(p))[0].includes('href="seasons.html?season=' + found[0].s + '"'));
  assert.ok(rows(list(p))[0].includes('href="clubs.html?team=' + found[0].t + '&amp;season=' + found[0].s + '"'));
  assert.match(rows(list(p))[0], /class="cl-finish/);
  p.el('st-list').listeners.click.forEach(fn => fn({ target: { closest: () => ({}) } }));
  assert.equal(rows(list(p)).length, out.n);
  assert.doesNotMatch(list(p), /Show all/);
  choose(p, 'st-wins', '11');   // another start begins short again
  assert.equal(rows(list(p)).length, 15);
});

test('few similar teams: the count and how far they got, no percentage', async () => {
  const p = await open('?games=3&wins=3', made([[2017, 'OLY', 3, 3, 4, 8, 'title']]));
  assert.equal(say(p), '1 team with at least 8 games still to play had a record within one win of 3\u20130 after 3 games since 2016-17, too few for a percentage. '
    + '1 of 1 reached the playoffs, 1 the Final Four, 1 won the title.');
  assert.equal(rows(list(p)).length, 1);
  assert.doesNotMatch(list(p), /Show all/);
});

test('only teams of the stopped season: no playoffs part', async () => {
  const p = await open('?games=3&wins=3', made([[2019, 'OLY', 3, 3, 4, 8, 'stopped'], [2019, 'MAD', 3, 3, 2, 8, 'stopped']]));
  assert.equal(say(p), '2 teams with at least 8 games still to play had a record within one win of 3\u20130 after 3 games since 2016-17, too few for a percentage.');
});

test('a start nobody had', async () => {
  const p = await open('?games=3&wins=0', made([[2017, 'OLY', 3, 3, 4, 8, 'po']]));
  assert.equal(say(p), 'No team since 2016-17 had a start like that with at least 8 games still to play.');
  assert.equal(list(p), '');
});

test('a team with only 7 games left is not counted, and the sentence says which teams are', async () => {
  const p = await open('?games=3&wins=3', made([[2017, 'OLY', 3, 3, 4, 8, 'po'], [2017, 'MAD', 3, 3, 4, 7, 'title']]));
  assert.match(say(p), /^1 team with at least 8 games still to play had a record within one win of 3\u20130/);
  assert.equal(rows(list(p)).length, 1);
});

const short = p => textOf(p.el('st-short').innerHTML);

test('seasons too short for the chosen start are named, and follow the choice', async () => {
  /* 28 games in 2019 and 2021, 30 in 2017 */
  const p = await open('?games=21&wins=11', made([[2019, 'OLY', 11, 21, 4, 7, 'stopped'], [2021, 'MAD', 11, 21, 4, 7, 'po'], [2017, 'BAR', 11, 21, 4, 9, 'po']]));
  assert.equal(short(p), 'The seasons 2019-20 and 2021-22 were too short for a start of 21 games.');
  choose(p, 'st-games', '20');
  assert.equal(short(p), '');
  choose(p, 'st-games', '23');
  assert.equal(short(p), 'The seasons 2017-18, 2019-20 and 2021-22 were too short for a start of 23 games.');
  const one = await open('?games=21&wins=11', made([[2019, 'OLY', 11, 21, 4, 7, 'stopped'], [2017, 'BAR', 11, 21, 4, 9, 'po']]));
  assert.equal(short(one), 'The season 2019-20 was too short for a start of 21 games.');
});

test('on the real file no start is said to be one no team has had', async () => {
  const p = await open('');
  for (let games = built.first; games <= built.last; games++) {
    choose(p, 'st-games', String(games));
    for (let wins = 0; wins <= games; wins++) {
      choose(p, 'st-wins', String(wins));
      assert.doesNotMatch(say(p), /has started like that/, games + ' ' + wins);
      assert.match(say(p), /with at least 8 games still to play/, games + ' ' + wins);
    }
  }
});

const pickSection = p => textOf(p.body.split(/(?=<section )/).find(s => s.includes('id="st-pick-h"')));
const PLAYOFF_NOTE = 'Playoffs = quarterfinals or further, the play-in is not enough.';
const STOPPED_NOTE = '2019-20 was stopped early, so its teams count for games won, not for playoffs.';

test('the playoff notes are in the first card, or in the pick card when the first card has no table', async () => {
  const withTable = await open('');
  assert.ok(textOf(nowCard(withTable)).includes(PLAYOFF_NOTE + ' ' + STOPPED_NOTE));
  assert.ok(!pickSection(withTable).includes('quarterfinals'));
  assert.ok(!pickSection(withTable).includes('stopped early'));
  for (const now of [null, { season: 2040, teams: [{ t: 'OLY', r: 'WW' }] }]) {
    const p = await open('', data({ now }));
    assert.ok(pickSection(p).includes(PLAYOFF_NOTE + ' ' + STOPPED_NOTE), pickSection(p));
  }
  const without = await open('', data({ now: null, seasons: [2017, 2018] }));
  assert.ok(pickSection(without).includes(PLAYOFF_NOTE));
  assert.ok(!pickSection(without).includes('stopped early'));
});

test('the curve\u2019s lead says the shares are averages', async () => {
  assert.match((await open('')).body, /was still there, on average, in the rest of the season/);
});

test('a link to a start goes to the card; a plain visit stays at the top', async () => {
  const location = { search: '?games=10&wins=6', hash: '#similar', pathname: '/starts.html' };
  const p = await open(location.search, null, { location });
  assert.equal(p.el('similar').scrolls.length, 1);
  assert.equal((await open('?games=10&wins=6')).el('similar').scrolls, undefined);
});

test('how much lasts: two lines, named, with a text alternative in words', async () => {
  const p = await open('');
  assert.equal((chart(p).match(/<polyline/g) || []).length, 2);
  assert.equal((chart(p).match(/<polygon/g) || []).length, 2);
  assert.match(chart(p), />Record</);
  assert.match(chart(p), />Net rating</);
  assert.match(p.el('st-svg').attrs['aria-label'], /record and net rating.*after 1 to 20 games/i);
  assert.ok(textOf(p.el('st-curve').innerHTML).includes(S.curveText(built)));
});

test('a file that does not load shows the load error', async () => {
  const p = await open('', { [FILE]: null });
  assert.match(p.body, /Couldn&#39;t load the data/);
  assert.equal(p.errors.length, 1);
});
