/* The SuproLeague of 2000-01 on the club, season, series, awards, head-to-head and hub pages. */
const test = require('node:test');
const assert = require('node:assert/strict');
const K = require('../../docs/constants.js');
const C = require('../../docs/clubs-core.js');
const S = require('../../docs/seasons-core.js');
const SR = require('../../docs/series-core.js');
const R = require('../../docs/rivalry-text.js');
const H = require('../../docs/hub-hooks.js');
const { createHonours } = require('../../docs/honours.js');
const data = p => require('../../docs/data/' + p);

test('season=2000 is the EuroLeague, 2000s the SuproLeague, 2000x and 2001s are unknown', () => {
  assert.equal(S.parseQuery('?season=2000'), 2000);
  assert.deepEqual(S.parseQuery('?season=2000s'), { season: 2000, comp: 'S' });
  assert.deepEqual(SR.parseState('?season=2000'), { season: 2000, id: null });
  assert.deepEqual(SR.parseState('?season=2000s&id=r1'), { season: 2000, comp: 'S', id: 'r1' });
  for (const bad of ['2000x', '2001s', '2000S ', 's']) {
    assert.ok(Number.isNaN(S.parseQuery('?season=' + encodeURIComponent(bad))), bad);
    assert.ok(Number.isNaN(SR.parseState('?season=' + encodeURIComponent(bad)).season), bad);
  }
});

const ROWS = [{ season: 2001, champion: 'PAN' }, { season: 2000, champion: 'VIR' }];
const SUPRO_ROW = { season: 2000, comp: 'S', champion: 'TEL' };
const nameOf = c => c;

test('lists and pickers show two entries for 2000-01, the EuroLeague first; without the row one entry with the plain label', () => {
  const two = K.withSuproRow(ROWS, SUPRO_ROW);
  assert.deepEqual(two.map(r => [r.season, r.comp]), [[2001, undefined], [2000, undefined], [2000, 'S']]);
  assert.deepEqual(two.map(r => K.competitionName(r.season, r.comp, true)), ['2001-02', '2000-01 EuroLeague', '2000-01 SuproLeague']);
  assert.deepEqual(K.withSuproRow(ROWS, undefined), ROWS);
  assert.equal(K.competitionName(2000, undefined, false), '2000-01');
  const options = SR.pickerOptions(two, { season: 2000, comp: 'S' }, nameOf);
  assert.deepEqual(options.map(o => [o.value, o.text, o.selected]), [[2001, '2001-02 · PAN', false],
    [2000, '2000-01 EuroLeague · VIR', false], ['2000s', '2000-01 SuproLeague · TEL', true]]);
  assert.deepEqual(SR.pickerOptions(ROWS, { season: 2000 }, nameOf).map(o => [o.value, o.text, o.selected]),
    [[2001, '2001-02 · PAN', false], [2000, '2000-01 · VIR', true]]);
  assert.equal(SR.sourceOf({ season: 2000, comp: 'S' }, two), 'file');
  assert.equal(SR.sourceOf({ season: 2000, comp: 'S' }, ROWS), 'unknown');
  assert.equal(SR.sourceOf({ season: 2000 }, two), 'file');
});

test('the bracket of 2000s has a round of 16 and a Final Four', () => {
  const titles = SR.groups(data('series/2000s.json').series).map(g => g.title);
  assert.deepEqual(titles, ['Final', 'Semifinals', 'Third place', 'Quarterfinals', 'Round of 16']);
  const line = S.formatLine(data('season_pages/2000s.json').format);
  assert.equal(line, '20 teams, 2 groups, round of 16, best-of-three quarterfinals, Final Four');
});

test('a club row shows SuproLeague in the wide table and S with an explanation in the narrow one', () => {
  const html = C.seasonCellText({ season: 2000, comp: 'S' });
  assert.match(html, /^2000-01 <span class="supro-word cl-wide">SuproLeague<\/span><abbr class="supro-mark cl-narrow" title="SuproLeague">S<\/abbr>$/);
  assert.equal(C.seasonCellText({ season: 2000 }), '2000-01');
});

test('a SuproLeague round of 16 is not called a Top 16', () => {
  assert.equal(C.finishText('ts', 'ts', 2000, 'S'), 'Round of 16');
  assert.equal(C.finishText('ts', 'ts', 2008), 'Top 16');
  assert.equal(C.finishText('title', 'title', 2000, 'S'), 'Champions');
});

test('a SuproLeague club that reached the last four reached the Final Four', () => {
  assert.equal(C.finishText('ff', 'ff', 2000, 'S'), 'Final Four');
  assert.equal(C.finishText('po', 'po', 2000, 'S'), 'Quarterfinals');
  assert.equal(C.finishText('ff', 'ff', 2000), 'Semifinals');
});

test('a roster figure nobody has is a dash, and minutes are divided by the games that have them', () => {
  const [p] = C.rosterRows([{ code: 'X', name: 'X', gp: 4, min_gp: 2, min: 22, pts: 8, reb: 4, ast: 0, stl: 0, tov: 0, blk: 0,
    pir: null, gs: null, fg2: null, fg3: null, ft: null, shared: true }]);
  assert.deepEqual([p.min, p.pts, p.pir, p.gs, p.ast], ['11.0', '2.0', '–', '–', '0.0']);
  const [q] = C.rosterRows([{ code: 'Y', name: 'Y', gp: 1, min_gp: 0, min: null, pts: 0, reb: 0, ast: 0, stl: 0, tov: 0, blk: 0,
    pir: null, gs: null, fg2: null, fg3: null, ft: null }]);
  assert.equal(q.min, '–');
});

test('a SuproLeague club row has no coach entry and says what its data lacks', () => {
  assert.deepEqual(C.coachList({ season: 2000, comp: 'S', gp: 20, w: 10, coaches: [] }), []);
  assert.deepEqual(C.seasonNotes({ comp: 'S', finish: 'rs' }, 'Siena'), ['The SuproLeague’s statistics have no PIR, starters or coaches.']);
});

test('series and season links from a SuproLeague page keep 2000s', () => {
  const page = data('season_pages/2000s.json');
  const links = S.playoffRounds('2000s', page.series).flatMap(g => g.lines).map(l => l.series);
  assert.ok(links.length && links.every(l => l.startsWith('series.html?season=2000s&id=')));
  assert.equal(S.seriesUrl('2000s', 'final'), 'series.html?season=2000s&id=final');
  assert.equal(S.url('2000s'), 'seasons.html?season=2000s');
  assert.equal(SR.url('2000s', 'final'), 'series.html?season=2000s&id=final');
  const team = data('clubs/TEL/2000.json');
  const rows = C.seriesRows(2000, team.series, team.games, 'S');
  assert.deepEqual(rows.map(r => r.title), ['Round of 16', 'Quarterfinal', 'Semifinal', 'Final']);
  assert.deepEqual(rows.map(r => r.url), team.series.map(id => 'series.html?season=2000s&id=' + id));
  assert.ok(rows.every(r => r.opp && r.score));
  assert.equal(rows[0].score.split('–')[0], '2');
});

test('a SuproLeague title is marked in the honours and leads to its page', () => {
  const [one] = createHonours({ rows: [], titles: { X: [[2000, 'TEL', 'S']] } }).player('X');
  assert.equal(one.url, 'seasons.html?season=2000s');
  assert.match(createHonours({ rows: [], titles: {} }).chips([one]), />2000-01 SuproLeague</);
  const [two] = createHonours({ rows: [], titles: { Y: [[2001, 'PAN'], [2000, 'TEL', 'S']] } }).player('Y');
  assert.equal(two.url, 'seasons.html');
});

test('meetings that include SuproLeague games are named so', () => {
  const pair = { meetings: 3, wins: { PAN: 2, TEL: 1 }, supro: 1 };
  assert.equal(R.summary(pair, 'PAN', 'TEL', '2000-01', nameOf), 'PAN lead 2-1 · 3 EuroLeague and SuproLeague meetings since 2000-01');
  assert.equal(R.summary({ meetings: 1, wins: { PAN: 1 }, supro: 1 }, 'PAN', 'TEL', '2000-01', nameOf), 'PAN lead 1-0 · 1 SuproLeague meeting since 2000-01');
});

test('On this day orders a game without PIR by its points and names the SuproLeague', () => {
  const game = o => Object.assign({ year: 2001, season: 2000, gamecode: 1, name: 'A', player_id: 'A', team: 'PAN', opp: 'TEL',
    pts: 20, reb: 1, ast: 1, pir: 10 }, o);
  const otd = { '05-13': { games: [game({ name: 'LOW' }), game({ name: 'SUPRO', pir: null, pts: 27, comp: 'S', gamecode: 1213 }),
    game({ name: 'HIGH', pir: 40 })] } };
  const day = H.pickDay(otd, new Date(2026, 4, 13));
  assert.deepEqual(day.games.map(g => g.name), ['HIGH', 'SUPRO', 'LOW']);
  const deps = { short: n => n, surname: n => n, names: {}, logo: () => '', playerLink: (n, label) => label };
  const html = H.renderHubHooks({}, day, deps);
  assert.equal(html.split('SuproLeague').length, 2);
  assert.doesNotMatch(html, /null|NaN|undefined/);
});

test('the SuproLeague had a Final Four: no page of it says that 2000-01 had none', async () => {
  const { open } = require('./page-harness.js');
  const clubs = q => open({ page: 'clubs.html', body: 'cl-body', title: 'cl-title', sub: 'cl-sub' }, q);
  assert.match((await clubs('?team=TEL&season=2000')).body, /Final Four included/);
  assert.doesNotMatch((await clubs('?team=TEL')).body, /had no Final Four/);
  assert.match((await clubs('?team=VIR')).body, /2000-01 had no Final Four: a semifinal of that season counts as one\./);
  assert.match((await clubs('')).body, /The 2000-01 EuroLeague had no Final Four: its two losing semifinalists/);
});

test('a club\'s run says what part of it was played in the SuproLeague', () => {
  const g = (season, gamecode, date) => ({ season, gamecode, date });
  const supro = g(2000, 1140, '2001-02-15'), late = g(2000, 1178, '2001-03-15'), league = g(2001, 3, '2001-10-11');
  const run = (from, to) => C.recordRows({ players: {}, win_run: { n: 5, from, to } }).runs[0];
  assert.deepEqual([run(supro, late).from, run(supro, late).note], [supro, undefined]);      // the mark
  assert.deepEqual([run(supro, league).from, run(supro, league).note], [undefined, 'begins in the SuproLeague']);
  assert.deepEqual([run(league, supro).from, run(league, supro).note], [undefined, 'ends in the SuproLeague']);
  assert.deepEqual([run(league, league).from, run(league, league).note], [undefined, undefined]);
});

test('the list of clubs says which competition had no Final Four', () => {
  assert.equal(K.noFinalFourNote(false), '2000-01 had no Final Four: its two losing semifinalists are counted in that column.');
  assert.equal(K.noFinalFourNote(true), 'The 2000-01 EuroLeague had no Final Four: its two losing semifinalists are counted in that column.');
});

/* ── Task 5: the credit, the general subtitles, the old notes ─── */

const { open } = require('./page-harness.js');
const series = (q, files) => open({ page: 'series.html', body: 'series-root', title: 'sr-back', sub: 'sr-sub' }, q, files);
const seasons = (q, files) => open({ page: 'seasons.html', body: 'sn-body', title: 'sn-title', sub: 'sn-sub' }, q, files);
const clubs = (q, files) => open({ page: 'clubs.html', body: 'cl-body', title: 'cl-title', sub: 'cl-sub' }, q, files);
const greatest = (q, files) => open({ page: 'greatest-teams.html', body: 'gt-body' }, q, files);
const changed = (q, files) => open({ page: 'how-the-game-changed.html', body: 'gc-body' }, q, files);
const CREDIT = /SuproLeague statistics: <a href="https:\/\/www\.fiba\.basketball\/en\/history\/112-fiba-mens-european-club-competitions-tier-1\/2177"[^>]*>FIBA<\/a>/;
const without = f => { const index = Object.assign({}, data(f)); delete index.suproleague; if (index.seasons) index.seasons = index.seasons.filter(r => !r.comp); return { [f]: index }; };

test('the SuproLeague\'s season and series pages credit FIBA, the EuroLeague\'s do not', async () => {
  const final = await series('?season=2000s&id=final');
  assert.match(final.body + final.el('series-root').innerHTML, CREDIT);
  for (const p of [await seasons('?season=2000s'), await series('?season=2000s')]) assert.match(p.body, CREDIT);
  for (const p of [await seasons('?season=2000'), await seasons(''), await series('?season=2000'), await series('?season=2000&id=final')]) {
    assert.doesNotMatch(p.body, /FIBA/);
  }
});

test('the list subtitles name the SuproLeague where the lists have it', async () => {
  const sub = async (run, q, el, files) => (await run(q, files)).el(el).textContent;
  assert.equal(await sub(seasons, '', 'sn-sub'), 'Every EuroLeague season since 2000-01, and the 2000-01 SuproLeague');
  assert.equal(await sub(series, '?season=2000s', 'sr-sub'), 'Every EuroLeague playoff series since 2000-01, and those of the 2000-01 SuproLeague');
  assert.equal(await sub(clubs, '', 'cl-sub'), 'Every EuroLeague club since 2000-01, and every club of the 2000-01 SuproLeague');
  assert.equal(await sub(seasons, '', 'sn-sub', without('season_pages/index.json')), 'Every EuroLeague season since 2000-01');
  assert.equal(await sub(series, '', 'sr-sub', without('series/index.json')), 'Every EuroLeague playoff series since 2000-01');
  assert.equal(await sub(clubs, '', 'cl-sub', without('clubs/index.json')), 'Every EuroLeague club since 2000-01');
});

test('the old notes on the split link to the SuproLeague\'s season, and are plain text without it', async () => {
  const link = /href="seasons\.html\?season=2000s"[^>]*>SuproLeague<\/a>/;
  for (const run of [greatest, changed]) {
    const with2 = await run('');
    assert.match(with2.body, link);
    const plain = await run('', without('season_pages/index.json'));
    assert.doesNotMatch(plain.body, /2000s/);
    assert.match(plain.body, /another competition that season, the SuproLeague,|rival competition, the SuproLeague,/);
    assert.deepEqual([with2.errors, plain.errors], [[], []]);
  }
});

test('the records card of a club page says that a run begins in the SuproLeague, and marks one wholly in it', async () => {
  // the two runs are set here: a longer run of this season could take the place of the real one
  const g = (season, gamecode, date) => ({ season, gamecode, date });
  const club = data('clubs/TEL.json');
  const records = Object.assign({}, club.records, {
    win_run: { n: 12, from: g(2000, 1140, '2001-02-15'), to: g(2001, 3, '2001-10-11') },
    loss_run: { n: 4, from: g(2000, 1018, '2000-10-26'), to: g(2000, 1050, '2000-11-16') },
  });
  const p = await clubs('?team=TEL', { 'clubs/TEL.json': Object.assign({}, club, { records }) });
  const run = label => p.body.split('<span class="what">' + label + '</span>')[1].split('</li>')[0];
  assert.match(run('Longest winning run'), /15 Feb 2001 to 11 Oct 2001, begins in the SuproLeague<\/span>/);
  assert.doesNotMatch(run('Longest winning run'), /supro-mark/);
  assert.match(run('Longest losing run'), /26 Oct 2000 to 16 Nov 2000 <abbr class="supro-mark" title="SuproLeague">S<\/abbr><\/span>/);
  assert.doesNotMatch(run('Longest losing run'), /begins in/);
  assert.match(p.body, /S = SuproLeague\./);
  assert.deepEqual(p.errors, []);
});

/* ── Final review ─────────────────────────────────────────────── */

test('without the series index the series page still draws', async () => {
  const none = { 'series/index.json': null };
  for (const q of ['', '?season=2011', '?season=2000&id=final', '?season=2000s', '?season=2000s&id=final']) {
    const p = await series(q, none);
    assert.deepEqual(p.errors, [], q);
    if (q.includes('id=')) assert.match(p.el('series-hero').innerHTML, /class="series-title"/, q);
    else assert.match(p.body + p.el('series-root').innerHTML, /class="sr-card"/, q);
    assert.equal(p.el('sr-sub').textContent, 'Every EuroLeague playoff series since 2000-01', q);
  }
});

test('the standings of the SuproLeague are not called official', async () => {
  const supro = (await seasons('?season=2000s')).body;
  assert.match(supro, /Places and records worked out from the games, regular season\./);
  assert.doesNotMatch(supro, /Official places/);
  assert.match((await seasons('?season=2000')).body, /Official places and records, /);
});

test('the stats of a SuproLeague club season say that Siena is left out of the ranks', async () => {
  const note = /Siena is left out of these ranks, as its team figures are unknown\./;
  assert.match((await clubs('?team=TEL&season=2000')).body, note);
  assert.doesNotMatch((await clubs('?team=SIE&season=2000')).body, note);
  assert.doesNotMatch((await clubs('?team=VIR&season=2000')).body, note);
});
