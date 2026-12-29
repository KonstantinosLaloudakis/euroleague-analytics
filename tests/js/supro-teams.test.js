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
