const test = require('node:test');
const assert = require('node:assert');
const FC = require('../../docs/finder-core.js');
const FT = require('../../docs/finder-tables.js');
const PN = require('../../docs/names.js');

const names = { P1: 'LARKIN, SHANE', X: 'EVIL, <b>"Q"' };
const h = {
  esc: PN.escape,
  playerLink: c => '<a class="player-link" data-p="' + PN.escape(c) + '">' + PN.responsiveHtml(names[c] || c) + '</a>',
  playerName: c => PN.responsiveHtml(names[c] || c),
  playerText: c => PN.full(names[c] || c),
  teamLogo: c => '<img data-logo="' + PN.escape(c) + '">',
  teamLink: (c, season, html) => '<a class="club-link" href="clubs.html?team=' + PN.escape(c) + '&amp;season=' + season + '">' + html + '</a>',
  teamText: c => ({ OLY: 'Olympiacos', BAD: '<i>Bad</i>' })[c] || c,
  hasReplay: season => season >= 2007, firstPbp: 2007,
};

const row = o => Object.assign({
  season: 2020, p: 'P1', gc: 7, date: '2020-01-05', ph: 'RS', team: 'OLY', opp: 'PAN', home: 0, won: 1,
  tp: 90, op: 78, st: 1, sec: 1500, pts: 25, reb: 4, ast: 6, stl: 1, blk: 0, tov: 2, fg3m: 3, pir: 27, pm: 5,
}, o);
const teamRow = o => row(Object.assign({ p: 'OLY', ot: 0, mar: 12, pts: 90, reb: 38 }, o));
const search = o => Object.assign({
  from: 2007, to: 2020, phases: [], team: '', opp: '', ha: '', res: '', role: '', dd: false, td: false,
  player: '', conds: [], view: 'games', sort: null, who: 'player', mode: 'games', one: false, active: false,
}, o);
const team = o => search(Object.assign({ who: 'team' }, o));
const headers = html => (html.match(/<th[ >].*?<\/th>/g) || []).map(t => t.replace(/<[^>]+>/g, '').replace(/ [\u25B2\u25BC]/, ''));
const games = (rows, s, shown = 100) => FT.gamesTable(rows, s, FC.defaultSort(s), shown, h);

test('player games keep their columns, sticky cells and "Show more"', () => {
  const html = games([row(), row({ gc: 8 })], search({ conds: [{ stat: 'fta', op: 'ge', val: 1 }] }), 1);
  assert.deepStrictEqual(headers(html),
    ['Date', 'Player', 'Team', 'Opp', 'Result', 'GS', 'MIN', 'PTS', 'REB', 'AST', 'STL', 'BLK', '3PM', 'PIR', '+/-', 'FTA']);
  assert.ok(html.includes('data-sticky-cols="2"'));
  assert.ok(html.includes('href="replay.html?season=2020&game=7"'));
  assert.ok(html.includes('<span>@</span>') && html.includes('W 90-78') && html.includes('25:00'));
  assert.ok(html.includes('Show more (1 of 2)'));
});

test('a Final Four row has no "@"', () => {
  assert.ok(games([row()], search()).includes('@'));
  assert.ok(!games([row({ ph: 'FF' })], search()).includes('@'));
  assert.ok(!games([teamRow({ ph: 'FF' })], team()).includes('@'));
  assert.ok(!games([row({ home: 1 })], search()).includes('@'));
});

test('team games: columns, official score, signed margin, team-season links', () => {
  const s = team({ conds: [{ stat: 'op', op: 'le', val: 80 }, { stat: 'mar', op: 'ge', val: 1 }] });
  const html = games([teamRow()], s);
  assert.deepStrictEqual(headers(html),
    ['Date', 'Team', 'Opp', 'Result', 'Margin', 'PTS', 'REB', 'AST', 'STL', 'BLK', 'TOV', '3PM', 'PIR', 'Opp PTS']);
  assert.ok(html.includes('W 90-78') && html.includes('>+12<') && html.includes('>78<'));
  assert.ok(html.includes('clubs.html?team=OLY&amp;season=2020') && html.includes('clubs.html?team=PAN&amp;season=2020'));
  const lost = games([teamRow({ won: 0, tp: 70, op: 75, mar: -5 })], team());
  assert.ok(lost.includes('L 70-75') && lost.includes('>-5<'));
});

test('an overtime game shows "OT", two show "2OT"', () => {
  assert.ok(!/OT</.test(games([teamRow()], team())));
  assert.ok(games([teamRow({ ot: 1 })], team()).includes('>OT<'));
  assert.ok(games([teamRow({ ot: 2 })], team()).includes('>2OT<'));
});

test('grouped views: players and teams', () => {
  const groups = [{ p: 'P1', games: 3, first: '2019-01-02', last: '2020-01-05', best: 41 }];
  const players = FT.groupsTable(groups, search(), 100, h);
  assert.deepStrictEqual(headers(players), ['Player', 'Games', 'First', 'Last', 'Best PTS']);
  assert.ok(players.includes('data-pick="P1"') && players.includes('data-sticky-cols="1"'));
  const teams = FT.groupsTable([{ p: 'OLY', games: 2, first: '2019-01-02', last: '2020-01-05', best: 12 }],
    team({ conds: [{ stat: 'mar', op: 'ge', val: 1 }] }), 100, h);
  assert.deepStrictEqual(headers(teams), ['Team', 'Games', 'First', 'Last', 'Best Margin']);
  assert.ok(teams.includes('data-pick="OLY"') && teams.includes('Olympiacos') && teams.includes('>+12<'));
});

const run = o => Object.assign({
  p: 'P1', team: 'BAR', teams: ['OLY', 'BAR'], len: 2, from: '2019-10-01', to: '2020-01-05', active: false,
  games: [row({ season: 2019, date: '2019-10-01', team: 'OLY', gc: 1 }), row({ team: 'BAR', ot: 1 })],
}, o);
const PTS = [{ stat: 'pts', op: 'ge', val: 20 }];
const streaks = o => search(Object.assign({ mode: 'streaks', conds: PTS }, o));

test('a streak row has a closed button and marks only active runs', () => {
  const html = FT.streaksTable([run()], streaks(), 100, new Set(), h);
  assert.match(html, /<button type="button" class="streak-toggle" data-run="0" aria-expanded="false"/);
  assert.ok(!html.includes('Active</span>'));
  assert.ok(!html.includes('streak-games'));                 // games are built when opened
  assert.ok(html.includes('1 Oct 2019') && html.includes('5 Jan 2020'));
  // each club links to the last season of the run that was played for it
  assert.ok(html.includes('clubs.html?team=OLY&amp;season=2019') && html.includes('clubs.html?team=BAR&amp;season=2020'));
  assert.ok(FT.streaksTable([run({ active: true })], streaks(), 100, new Set(), h).includes('Active</span>'));
});

test('an opened run stays open, and a long list is cut', () => {
  const html = FT.streaksTable([run(), run(), run()], streaks(), 2, new Set([1]), h);
  assert.strictEqual((html.match(/class="streak-toggle"/g) || []).length, 2);
  assert.strictEqual((html.match(/aria-expanded="true"/g) || []).length, 1);
  assert.strictEqual((html.match(/class="streak-games"/g) || []).length, 1);
  assert.ok(html.includes('Show more (2 of 3)'));
});

test('a team streak names the team and links the season the run ended in', () => {
  const r = run({ p: 'OLY', team: 'OLY', teams: ['OLY'], games: [teamRow({ season: 2019 }), teamRow()] });
  const html = FT.streaksTable([r], streaks({ who: 'team', res: 'W', conds: [] }), 100, new Set(), h);
  assert.deepStrictEqual(headers(html).slice(0, 4), ['Games', 'Team', 'From', 'To']);
  assert.ok(html.includes('Olympiacos') && html.includes('clubs.html?team=OLY&amp;season=2020'));
});

test('the games of a run show the stats that were asked for', () => {
  const cols = s => headers(FT.streakGamesRow(run(), 0, s, h));
  assert.deepStrictEqual(cols(streaks({ conds: [{ stat: 'ast', op: 'ge', val: 5 }, { stat: 'ast', op: 'le', val: 9 }] })),
    ['Date', 'Opp', 'Result', 'AST']);
  assert.deepStrictEqual(cols(streaks({ conds: [], dd: true })), ['Date', 'Opp', 'Result', 'PTS', 'REB', 'AST']);
  assert.deepStrictEqual(cols(streaks({ conds: [{ stat: 'stl', op: 'ge', val: 1 }], td: true })),
    ['Date', 'Opp', 'Result', 'STL', 'PTS', 'REB', 'AST']);
  assert.deepStrictEqual(cols(streaks({ conds: [], res: 'W' })), ['Date', 'Opp', 'Result', 'PTS']);
  const html = FT.streakGamesRow(run(), 0, streaks(), h);
  assert.ok(html.includes('replay.html?season=2019&game=1') && html.indexOf('1 Oct 2019') < html.indexOf('5 Jan 2020'));
});

test('names are escaped', () => {
  const evil = [row({ p: 'X', team: 'BAD', opp: '<u>', date: '<s>', gc: '<e>' })];
  const out = [
    games(evil, search()),
    games([teamRow({ p: 'BAD', team: 'BAD', opp: '<u>' })], team()),
    FT.groupsTable([{ p: 'X', games: 1, first: '<s>', last: '<s>', best: 1 }], search(), 100, h),
    FT.groupsTable([{ p: 'BAD', games: 1, first: '<s>', last: '<s>', best: 1 }], team(), 100, h),
    FT.streaksTable([run({ p: 'X', teams: ['BAD'], from: '<s>', games: evil })], streaks(), 100, new Set([0]), h),
    FT.streaksTable([run({ p: 'BAD', team: 'BAD', games: evil })], streaks({ who: 'team' }), 100, new Set(), h),
  ].join('');
  for (const tag of ['<b>', '<i>', '<u>', '<s>', '<e>', '"Q"']) assert.ok(!out.includes(tag), tag);
});

const NOTE_HELPERS = {
  esc: s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;'),
  seasonLabel: y => y + '-' + String((y + 1) % 100).padStart(2, '0'),
  teamText: c => ({ CSK: 'CSKA Moscow', DYR: 'Zenit St Petersburg', UNK: 'UNICS <Kazan>' })[c] || c,
};
const ANNULLED = { 2021: ['CSK', 'DYR', 'UNK'] };
const teamSearch = o => Object.assign({ who: 'team', from: 2007, to: 2026 }, o);

test('team results over the annulled season say which games are left out', () => {
  assert.strictEqual(FT.annulledNote(teamSearch(), ANNULLED, NOTE_HELPERS),
    '<p class="result-note">The 2021-22 games of CSKA Moscow, UNICS &lt;Kazan> and Zenit St Petersburg ' +
    'were annulled by the league and are left out.</p>');
  assert.notStrictEqual(FT.annulledNote(teamSearch({ from: 2021, to: 2021 }), ANNULLED, NOTE_HELPERS), '');
});

test('no annulled note for players, other seasons or an index without the list', () => {
  assert.strictEqual(FT.annulledNote(teamSearch({ who: 'player' }), ANNULLED, NOTE_HELPERS), '');
  assert.strictEqual(FT.annulledNote(teamSearch({ from: 2022 }), ANNULLED, NOTE_HELPERS), '');
  assert.strictEqual(FT.annulledNote(teamSearch({ to: 2020 }), ANNULLED, NOTE_HELPERS), '');
  assert.strictEqual(FT.annulledNote(teamSearch(), undefined, NOTE_HELPERS), '');
  assert.strictEqual(FT.annulledNote(teamSearch(), {}, NOTE_HELPERS), '');
});

test('an opened team streak that reaches into the annulled season says a game may be missing', () => {
  const helpers = Object.assign({}, h, { seasonLabel: NOTE_HELPERS.seasonLabel, annulled: ANNULLED });
  const open = (seasons, who) => {
    const games = seasons.map((season, i) => ({ season, gc: i + 1, date: season + '-10-0' + (i + 1), ph: 'RS', team: 'MAD',
      opp: 'BAR', home: true, won: true, tp: 80, op: 70, ot: 0, pts: 80, p: 'MAD' }));
    return FT.streakGamesRow({ games }, 0, streaks({ who }), helpers).includes('were annulled');
  };
  assert.ok(open([2021, 2021], 'team') && open([2020, 2022], 'team'));
  assert.ok(!open([2022, 2022], 'team') && !open([2021, 2021], 'player'));
});

test('the rules above streaks say what does not end one', () => {
  const rules = o => FT.streakRules(Object.assign({ who: 'player', one: false, from: 2007, to: 2026 }, o));
  assert.strictEqual(rules(), 'A game the player missed does not end a streak. Streaks carry over between seasons.');
  assert.strictEqual(rules({ one: true }), 'A game the player missed does not end a streak.');
  assert.strictEqual(rules({ from: 2026 }), 'A game the player missed does not end a streak.');
  assert.strictEqual(rules({ who: 'team' }), 'Streaks carry over between seasons.');
  assert.strictEqual(rules({ who: 'team', one: true }), '');
  assert.strictEqual(FT.streakNote('2007-08', NOTE_HELPERS),
    '<p class="result-note">Streaks are counted inside the chosen seasons; the data starts in 2007-08.</p>');
});

test('the message for no streaks', () => {
  const msg = o => FT.noStreaksText(Object.assign({ to: 2026, active: false }, o), 2026, NOTE_HELPERS);
  assert.strictEqual(msg(), 'No streaks of 2 or more games.');
  assert.strictEqual(msg({ to: 2012 }), 'No streaks of 2 or more games.');
  assert.strictEqual(msg({ active: true }),
    'No streaks of 2 or more games. Turn off "Active only" to see streaks that have ended.');
  assert.strictEqual(msg({ active: true, to: 2025 }),
    'No streaks of 2 or more games. Active streaks need the seasons up to 2026-27.');
});

test('counts have a thousands separator', () => {
  assert.strictEqual(FT.count(7), '7');
  assert.strictEqual(FT.count(12653), '12,653');
  const rows = Array.from({ length: 1300 }, () => row());
  assert.ok(games(rows, search()).includes('Show more (100 of 1,300)'));
});

test('a team result with a SuproLeague game of Siena says once why its figures are missing', () => {
  const siena = teamRow({ season: 2000, gc: 1002, p: 'SIE', team: 'SIE', reb: null });
  const note = /Ron Rowan/g;
  assert.equal(FT.sienaNote([siena, siena, teamRow()], team(), h).match(note).length, 1);
  assert.equal(FT.sienaNote([teamRow({ season: 2000, gc: 1002 })], team(), h), '');          // not Siena
  assert.equal(FT.sienaNote([teamRow({ season: 2010, gc: 7, p: 'SIE', team: 'SIE' })], team(), h), '');   // Siena, another season
  assert.equal(FT.sienaNote([row({ season: 2000, gc: 1002, team: 'SIE' })], search(), h), '');  // a player search has his figures
});
