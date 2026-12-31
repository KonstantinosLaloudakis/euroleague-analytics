const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const C = require('../../docs/clubs-core.js');

const DATA = path.join(__dirname, '../../docs/data/clubs');
const read = f => JSON.parse(fs.readFileSync(path.join(DATA, f), 'utf8'));
const row = (season, o) => Object.assign({ season, gp: 30, w: 20, l: 10, po: [0, 0], finish: 'rs', reached: 'rs', rating: 1.2, rank: 5, teams: 18,
  place: 4, group: 'Regular Season', coaches: [], penalty: null, top: null }, o);

test('parseQuery: upper-cases the team, takes 4-digit seasons only', () => {
  assert.deepEqual(C.parseQuery(''), { team: null, season: null });
  assert.deepEqual(C.parseQuery('?team='), { team: null, season: null });
  assert.deepEqual(C.parseQuery('?team=oly'), { team: 'OLY', season: null });
  assert.deepEqual(C.parseQuery('?team=OLY&season=2012'), { team: 'OLY', season: 2012 });
  for (const bad of ['2012-13', '12', 'abc', '20123']) {
    assert.deepEqual(C.parseQuery('?team=OLY&season=' + bad), { team: 'OLY', season: NaN }, bad);
  }
});

test('url: list, club, team-season', () => {
  assert.equal(C.url(), 'clubs.html');
  assert.equal(C.url('OLY'), 'clubs.html?team=OLY');
  assert.equal(C.url('OLY', 2012), 'clubs.html?team=OLY&season=2012');
  assert.deepEqual(C.parseQuery(C.url('OLY', 2012).slice('clubs.html'.length)), { team: 'OLY', season: 2012 });
});

test('small formats', () => {
  assert.equal(C.season(2012), '2012-13');
  assert.equal(C.season(2099), '2099-00');
  assert.equal(C.span(2009, 2009), '2009-10');
  assert.equal(C.span(2009, 2026), '2009-10 to 2026-27');
  assert.equal(C.signed(7.73), '+7.7');
  assert.equal(C.signed(-4.6), '−4.6');
  assert.equal(C.signed(-0.02), '0.0');
  assert.equal(C.signed(null), '–');
  assert.deepEqual([1, 2, 3, 4, 11, 12, 13, 21].map(C.ordinal), ['1st', '2nd', '3rd', '4th', '11th', '12th', '13th', '21st']);
  assert.equal(C.date('2011-03-22'), '22 Mar 2011');
  assert.equal(C.date(null), '');
});

/* ── List ─────────────────────────────────────────────────────── */

const CLUBS = [
  { c: 'AAA', f: 2007, l: 2026, n: 20, gp: 100, w: 60, l_: 40, ff: 4, fi: 2, ti: 1, et: 2, a: true },
  { c: 'BBB', f: 2009, l: 2015, n: 5, gp: 50, w: 40, l_: 10, ff: 1, fi: 0, ti: 0, et: 0, a: false },
  { c: 'CCC', f: 2025, l: 2026, n: 2, gp: 40, w: 10, l_: 30, ff: 0, fi: 0, ti: 0, et: 0, a: true },
];
const NAMES = { AAA: 'Zeta', BBB: 'Beta' };

test('listRows: names, losses, win share; a club without a name shows its code', () => {
  const rows = C.listRows(CLUBS, NAMES);
  assert.deepEqual(rows.map(r => r.name), ['Zeta', 'Beta', 'CCC']);
  assert.equal(rows[0].l, 40);
  assert.equal(rows[0].last, 2026);
  assert.equal(rows[0].pct, 0.6);
});

test('filterRows and sortRows: ties keep the order of the file', () => {
  const rows = C.listRows(CLUBS, NAMES);
  assert.deepEqual(C.filterRows(rows, true).map(r => r.code), ['AAA', 'CCC']);
  assert.equal(C.filterRows(rows, false).length, 3);
  assert.deepEqual(C.sortRows(rows, 'pct', 'desc').map(r => r.code), ['BBB', 'AAA', 'CCC']);
  assert.deepEqual(C.sortRows(rows, 'titles', 'desc').map(r => r.code), ['AAA', 'BBB', 'CCC']);
  assert.deepEqual(C.sortRows(rows, 'titles', 'asc').map(r => r.code), ['BBB', 'CCC', 'AAA']);
  assert.deepEqual(C.sortRows(rows, 'name', 'asc').map(r => r.code), ['BBB', 'CCC', 'AAA']);
  assert.equal(rows[0].code, 'AAA');
});

test('the default sort of the page is the order of the real file', () => {
  const rows = C.listRows(read('index.json').clubs, {});
  assert.deepEqual(C.sortRows(rows, C.DEFAULT_SORT.col, C.DEFAULT_SORT.dir).map(r => r.code), rows.map(r => r.code));
});

/* ── Wording ──────────────────────────────────────────────────── */

test('finishText', () => {
  const want = { title: 'Champions', final: 'Lost the final', ff: 'Final Four', po: 'Playoffs', pi: 'Play-in', ts: 'Top 16', rs: 'Regular season',
    stopped: 'Season stopped', expelled: 'Expelled, results annulled', playing: 'In progress' };
  for (const k of Object.keys(want)) assert.equal(C.finishText(k), want[k]);
  assert.equal(C.finishText('playing', 'rs'), 'In progress');
  assert.equal(C.finishText('playing', 'po'), 'Playoffs, in progress');
  assert.equal(C.finishText('title', 'title'), 'Champions');
});

test('every finish in the data has words', () => {
  for (const f of fs.readdirSync(DATA).filter(f => /^[A-Z]{3}\.json$/.test(f))) {
    for (const s of read(f).seasons) assert.notEqual(C.finishText(s.finish, s.reached), s.finish, f);
  }
});

test('headline: titles only when there are some, singular forms', () => {
  assert.equal(C.headline({ seasons: 20, gp: 604, titles: 3 }), '20 seasons · 604 games · 3 titles since 2000-01');
  assert.equal(C.headline({ seasons: 1, gp: 1, titles: 1 }), '1 season · 1 game · 1 title since 2000-01');
  assert.equal(C.headline({ seasons: 1, gp: 10, titles: 0 }), '1 season · 10 games since 2000-01');
});

test('earlierText', () => {
  const y = (...years) => years.map(year => ({ year, note: null }));
  assert.equal(C.earlierText(y(1996, 1999), 3), 'Also champions in 1996 and 1999 (before 2000-01)');
  assert.equal(C.earlierText(y(1997), 3), 'Also champions in 1997 (before 2000-01)');
  assert.equal(C.earlierText(y(1982, 1983), 0), 'Champions in 1982 and 1983 (before 2000-01)');
  assert.equal(C.earlierText([], 2), '');
});

test('penaltyText: the official record after the league took wins off', () => {
  assert.equal(C.penaltyText(row(2022, { w: 11, l: 23, penalty: 2 }), 'Panathinaikos'),
    'The league later took two wins off Panathinaikos for breaching its financial rules: officially 9–23.');
  assert.equal(C.penaltyText(row(2022), 'Panathinaikos'), '');
});

test('placeText and ratingText', () => {
  assert.equal(C.placeText(row(2020)), '4th');
  assert.equal(C.placeText(row(2012, { place: 2, group: 'C' })), '2nd, group C');
  assert.equal(C.placeText(row(2021, { place: null, group: null })), '–');
  assert.equal(C.rankText(row(2025, { rank: 1, teams: 20 })), 'best of 20');
  assert.equal(C.rankText(row(2012, { rank: 5, teams: 24 })), '5th of 24');
  assert.equal(C.rankText(row(2021, { rank: null, teams: null })), '');
});

/* ── Story ────────────────────────────────────────────────────── */

const DEPS = {
  self: 'OLY',
  escape: s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;'),
  teamName: c => ({ OLY: 'Olympiacos', CSK: 'CSKA <Moscow>' }[c]),
  playerLink: code => (code === '1' ? '<a href="player.html?code=1">Sasha Vezenkov</a>' : null),
  coachName: code => (code === 'WAG' ? 'Dusan "Dule" Ivkovic' : null),
};

test('storyHtml: clubs, players, coaches and seasons become links, text is escaped', () => {
  assert.equal(C.storyHtml('{t:OLY} beat {t:CSK} in {s:2012} & <b>won</b>', DEPS),
    'Olympiacos beat <a href="clubs.html?team=CSK">CSKA &lt;Moscow&gt;</a> in <a href="clubs.html?team=OLY&amp;season=2012">2012-13</a> &amp; &lt;b&gt;won&lt;/b&gt;');
  assert.equal(C.storyHtml('{p:1} under {c:WAG}.', DEPS),
    '<a href="player.html?code=1">Sasha Vezenkov</a> under <a href="coaches.html?code=WAG">Dusan &quot;Dule&quot; Ivkovic</a>.');
});

test('storyHtml: unknown codes show as plain escaped text', () => {
  assert.equal(C.storyHtml('{t:X<X} {p:9} {c:Q"} {s:20x}', DEPS), 'X&lt;X 9 Q&quot; 20x');
});

test('no token is left over in any real story, and every season linked was played', () => {
  for (const f of fs.readdirSync(DATA).filter(f => /^[A-Z]{3}\.json$/.test(f))) {
    const club = read(f), names = Object.fromEntries(club.coaches.map(c => [c.code, c.name]));
    const deps = Object.assign({}, DEPS, { self: club.code, teamName: c => c, playerLink: c => (club.players[c] ? 'P' : null), coachName: c => names[c] });
    for (const s of club.story) {
      const html = C.storyHtml(s.text, deps);
      assert.doesNotMatch(html, /[{}]/, f);
      for (const m of html.matchAll(/season=(\d+)/g)) assert.ok(club.seasons.some(r => r.season === +m[1]), f + ' ' + m[1]);
    }
  }
});

/* ── Chart ────────────────────────────────────────────────────── */

test('chart: oldest first, a null gap for each missed season, ticks around all ratings', () => {
  const c = C.chart([row(2012, { rating: -3.1, finish: 'ts' }), row(2009, { rating: 6.2, finish: 'title' }), row(2008, { rating: 0.4 })]);
  assert.deepEqual(c.bars.map(b => b.season), [2008, 2009, 2010, 2011, 2012]);
  assert.deepEqual(c.bars.map(b => b.rating), [0.4, 6.2, null, null, -3.1]);
  assert.deepEqual(c.bars.map(b => b.finish), ['rs', 'title', null, null, 'ts']);
  assert.equal(c.bars[1].row.season, 2009);
  assert.equal(c.bars[2].row, null);
  assert.ok(c.ticks.includes(0));
  assert.ok(c.ticks[0] <= -3.1 && c.ticks[c.ticks.length - 1] >= 6.2);
  assert.ok(c.ticks.length <= 7);
});

test('chart: an expelled season was played but has no rating', () => {
  const c = C.chart([row(2021, { rating: null, rank: null, finish: 'expelled' }), row(2020), row(2019, { finish: 'stopped' })]);
  assert.deepEqual([c.bars[2].rating, c.bars[2].finish], [null, 'expelled']);
});

test('chart: none under 3 seasons; all-positive ratings still start at zero', () => {
  assert.equal(C.chart([row(2009)]), null);
  assert.equal(C.chart([row(2009), row(2010)]), null);
  assert.equal(C.chart([row(2009), row(2010), row(2011)]).ticks[0], 0);
});

test('mark: each finish worth marking has its own shape', () => {
  const marks = ['title', 'final', 'ff', 'po', 'stopped', 'expelled'].map(C.mark);
  assert.equal(new Set(marks).size, 6);
  assert.ok(marks.every(Boolean));
  assert.deepEqual(['pi', 'ts', 'rs', 'playing', null].map(C.mark), [null, null, null, null, null]);
});

/* ── Tiles, best seasons, leaders, records ────────────────────── */

const club = o => Object.assign({ code: 'OLY', active: true, totals: { seasons: 3, gp: 90, w: 60, l: 30, po: [5, 4], ff: 1, finals: 0, titles: 0 },
  seasons: [row(2012), row(2011, { finish: 'ff', reached: 'ff' }), row(2010)], best: [2011, 2010, 2012] }, o);

test('tiles: record, playoffs, then honours', () => {
  const t = C.tiles(club());
  assert.deepEqual(t.map(x => x.label), ['Wins–losses', 'Playoffs W–L', 'Final Four', 'Finals', 'Titles']);
  assert.deepEqual(t.map(x => x.value), ['60–30', '5–4', 1, 0, 0]);
  assert.equal(t[4].small, 'since 2000-01');
});

test('tiles: a club that never reached a Final Four shows its best finish, no row of zeros', () => {
  const one = club({ totals: { seasons: 1, gp: 10, w: 2, l: 8, po: [0, 0], ff: 0, finals: 0, titles: 0 }, seasons: [row(2009)] });
  assert.deepEqual(C.tiles(one).map(x => [x.label, x.value]), [['Wins–losses', '2–8'], ['Best finish', 'Regular season']]);
  const fresh = club({ totals: { seasons: 1, gp: 5, w: 2, l: 3, po: [0, 0], ff: 0, finals: 0, titles: 0 }, seasons: [row(2026, { finish: 'playing' })] });
  assert.deepEqual(C.tiles(fresh).map(x => x.label), ['Wins–losses']);
});

test('bestRows follows `best`; empty for a one-season club', () => {
  assert.deepEqual(C.bestRows(club()).map(r => r.season), [2011, 2010, 2012]);
  assert.deepEqual(C.bestRows(club({ best: [] })), []);
});

test('leaderRows: marks who played for the club this season, only while it is in the competition', () => {
  const f = club({ leaders: { pts: [{ code: '1', name: 'A, B', gp: 9, v: 90, f: 2018, l: 2026 }, { code: '2', name: 'C, D', gp: 8, v: 80, f: 2010, l: 2020 }] } });
  const idx = { season: 2026, current: ['OLY'] };
  assert.deepEqual(C.leaderRows(f, 'pts', idx).map(r => r.now), [true, false]);
  assert.deepEqual(C.leaderRows(f, 'pts', { season: 2026, current: [] }).map(r => r.now), [false, false]);
  assert.deepEqual(C.leaderRows(f, 'pts', { season: 2026, current: ['PAN'] }).map(r => r.now), [false, false]);
});

const G = (o) => Object.assign({ season: 2010, gamecode: 172, date: '2011-03-22', opp: 'SIE', home: true, score: [89, 41] }, o);
const RECORDS = {
  biggest_win: G(), biggest_loss: G({ score: [64, 96] }), fewest_allowed: G(),
  win_run: { n: 14, from: G({ date: '2013-04-26' }), to: G({ date: '2014-01-03' }) }, loss_run: { n: 2, from: G(), to: G() },
  players: { pts: Object.assign({ code: '1', name: 'A, B', v: 45 }, G()), reb: null },
};

test('recordRows: values, no home or away claim, short runs hidden', () => {
  const r = C.recordRows(RECORDS);
  assert.deepEqual(r.team.map(x => [x.label, x.value]), [['Biggest win', '89–41'], ['Biggest loss', '64–96'], ['Fewest points allowed', '41']]);
  assert.deepEqual(r.runs, [{ label: 'Longest winning run', value: '14 games', detail: '26 Apr 2013 to 3 Jan 2014' }]);
  assert.deepEqual(r.players.map(x => [x.label, x.value, x.code]), [['Points', 45, '1']]);
  assert.equal(C.replayUrl(r.team[0].game), 'replay.html?season=2010&game=172');
});

test('bestFinish: play-in ranks above the Top 16, as in the data; a season being played does not count', () => {
  assert.equal(C.bestFinish([row(2012, { reached: 'ts' }), row(2023, { reached: 'pi' })]), 'pi');
  assert.equal(C.bestFinish([row(2026, { finish: 'playing', reached: 'po' }), row(2021, { finish: 'expelled', reached: null }), row(2020)]), 'rs');
  assert.equal(C.bestFinish([row(2026, { finish: 'playing' })]), null);
});

test('mainCoach: the one with most games, and how many others', () => {
  assert.equal(C.mainCoach([{ name: 'A', gp: 1 }, { name: 'B', gp: 17 }, { name: 'C', gp: 10 }]), 'B and 2\u00a0more');
  assert.equal(C.mainCoach([{ name: 'A', gp: 30 }]), 'A');
  assert.equal(C.mainCoach([{ name: null, gp: 30 }]), 'Unknown');
});

test('recordRows: says itself which values need the score printed next to the opponent', () => {
  const r = C.recordRows(RECORDS);
  assert.deepEqual(r.team.map(x => x.showScore), [false, false, true]);
});

const best = (v, n) => Object.assign({ v, n, ot: 0 }, G());

test('teamGameRows: stat order, how many other games had as many, nothing for missing data', () => {
  const games = { all: { pir: best(150, 1), pts: best(117, 3), fg3m: best(20, 1), ast: best(30, 2), reb: best(50, 1), blk: best(9, 1), stl: best(18, 1) }, home: { ast: best(28, 1) } };
  const rows = C.teamGameRows(games, 'all');
  assert.deepEqual(rows.map(r => [r.key, r.label]), [['pts', 'Points'], ['reb', 'Rebounds'], ['ast', 'Assists'], ['fg3m', 'Three-pointers'], ['stl', 'Steals'], ['blk', 'Blocks'], ['pir', 'PIR']]);
  assert.deepEqual(rows[0], { key: 'pts', label: 'Points', value: 117, more: 2, game: games.all.pts });
  assert.deepEqual(C.teamGameRows(games, 'home').map(r => [r.key, r.value, r.more]), [['ast', 28, 0]]);
  for (const [data, venue] of [[undefined, 'all'], [{}, 'all'], [games, 'away']]) assert.deepEqual(C.teamGameRows(data, venue), []);
});

test('finderUrl: the Finder search of one club, stat and venue', () => {
  assert.equal(C.finderUrl('OLY', 'ast', 'all'), 'finder.html?who=team&team=OLY&sort=ast:desc');
  assert.equal(C.finderUrl('OLY', 'ast', 'home'), 'finder.html?who=team&team=OLY&ha=home&sort=ast:desc');
  assert.equal(C.finderUrl('OLY', 'pts', 'away'), 'finder.html?who=team&team=OLY&ha=away&sort=pts:desc');
});

test('finderUrl opens a Finder list that starts with the value on the card', () => {
  const FC = require('../../docs/finder-core.js');
  const finder = f => JSON.parse(fs.readFileSync(path.join(DATA, '../finder', f), 'utf8'));
  const { seasons, current } = finder('index.json');
  // without the season being played, whose Finder file can be newer than the club's
  const rows = seasons.filter(y => y !== current).flatMap(y => FC.decodeTeamSeason(finder('teams/' + y + '.json')));
  const games = read('OLY.json').records.team_games;
  let checked = 0;
  for (const venue of ['all', 'home', 'away']) {
    for (const r of C.teamGameRows(games, venue)) {
      const s = FC.decodeSearch(C.finderUrl('OLY', r.key, venue).split('?')[1], seasons, current);
      const first = FC.sortRows(FC.filterRows(rows, s), s.sort)[0][r.key];
      if (r.game.season === current) assert.ok(r.value > first, venue + ' ' + r.key);
      else { assert.equal(first, r.value, venue + ' ' + r.key); checked++; }
    }
  }
  assert.ok(checked > 10, String(checked));
});

test('overtimeText and the Final Four sentence', () => {
  const K = require('../../docs/constants.js');
  assert.deepEqual([0, null, undefined, 1, 2, 3].map(K.overtimeText), ['', '', '', 'OT', '2 OT', '3 OT']);
  assert.equal(K.NEUTRAL_NOTE, 'Final Four games count only under All: they are played on neutral ground.');
});

test('coachSplit: the main coach and how many others', () => {
  assert.deepEqual(C.coachSplit([{ name: 'A', gp: 1 }, { name: 'B', gp: 17 }]), { coach: { name: 'B', gp: 17 }, more: 'and 1\u00a0more' });
  assert.equal(C.coachSplit([{ name: 'A', gp: 30 }]).more, '');
});

/* ── Team-season page ─────────────────────────────────────────── */

const seasonFiles = () => fs.readdirSync(DATA).filter(d => /^[A-Z]{3}$/.test(d)).flatMap(d => fs.readdirSync(path.join(DATA, d)).map(f => [d + '/' + f, read(d + '/' + f)]));

test('seasonTiles: record with its split, place, rating, playoffs', () => {
  const r = row(2012, { gp: 31, w: 22, l: 9, home: [11, 4], away: [9, 5], po: [5, 2], finish: 'title', reached: 'title', rating: 5.87, rank: 5, teams: 24, place: 2, group: 'C' });
  assert.deepEqual(C.seasonTiles(r).map(t => [t.value, t.label, t.small]), [
    ['22–9', 'Wins–losses', 'home 11–4, away 9–5, Final Four 2–0'],
    ['2nd', 'Regular season', 'group C'],
    ['+5.9', 'Rating', '5th of 24'],
    ['5–2', 'Playoffs W–L', 'Final Four included'],
  ]);
});

test('seasonTiles: a season in progress says so; an expelled one has no place or rating', () => {
  const now = C.seasonTiles(row(2026, { home: [7, 2], away: [13, 8], finish: 'playing', rank: 1 }));
  assert.deepEqual(now.map(t => [t.label, t.small]), [['Wins–losses', 'home 7–2, away 13–8'], ['Regular season', 'so far'], ['Rating', 'best of 18']]);
  const out = C.seasonTiles(row(2021, { home: [8, 4], away: [12, 6], finish: 'expelled', reached: null, rating: null, rank: null, teams: null, place: null, group: null }));
  assert.deepEqual(out.map(t => t.label), ['Wins–losses']);
});

test('seasonNotes: expelled, stopped, penalty; nothing otherwise', () => {
  assert.deepEqual(C.seasonNotes(row(2012), 'X'), []);
  assert.match(C.seasonNotes(row(2021, { finish: 'expelled' }), 'CSKA Moscow')[0], /^The league expelled CSKA Moscow during the season and annulled all its results\./);
  assert.match(C.seasonNotes(row(2019, { finish: 'stopped' }), 'X')[0], /never finished: no playoffs and no champion/);
  assert.match(C.seasonNotes(row(2022, { w: 11, l: 23, penalty: 2 }), 'Panathinaikos')[0], /two wins off Panathinaikos .* officially 9–23\.$/);
});

const stat = (v, rank, teams = 24) => ({ v, rank, teams });
const STATS = { ortg: stat(107.1, 9), drtg: stat(101, 3), pace: stat(72, 1), fg3_rate: stat(37.1, 7), efg: stat(51.6, 12), opp_efg: stat(48.8, 4), tov_rate: stat(16.4, 6),
  opp_tov_rate: stat(15.5, 24), oreb_rate: stat(26.7, 17), dreb_rate: stat(72.3, 13), fta_rate: stat(33.4, 6), opp_fta_rate: stat(30.3, 1) };

test('statRows: offence and defence in the same order, each with its league rank', () => {
  const s = C.statRows(STATS);
  assert.deepEqual(s.offence.map(r => r.key), ['ortg', 'efg', 'tov_rate', 'oreb_rate', 'fta_rate', 'fg3_rate']);
  assert.deepEqual(s.defence.map(r => r.key), ['drtg', 'opp_efg', 'opp_tov_rate', 'dreb_rate', 'opp_fta_rate', 'pace']);
  const by = Object.fromEntries(s.offence.concat(s.defence).map(r => [r.key, r]));
  assert.deepEqual([by.ortg.value, by.ortg.rank], ['107.1', '9th of 24']);
  assert.deepEqual([by.drtg.value, by.drtg.rank], ['101.0', '3rd of 24']);
  assert.equal(by.efg.value, '51.6%');
  assert.equal(by.opp_fta_rate.rank, 'best of 24');
});

test('statRows: the first in pace or three-point share is not called the best', () => {
  const by = s => Object.fromEntries(s.offence.concat(s.defence).map(r => [r.key, r.rank]));
  assert.equal(by(C.statRows(STATS)).pace, 'fastest of 24');
  assert.equal(by(C.statRows(Object.assign({}, STATS, { fg3_rate: stat(50, 1) }))).fg3_rate, 'most of 24');
});

test('statRows: no rank for an expelled club, a dash for a missing value', () => {
  const none = Object.fromEntries(Object.keys(STATS).map(k => [k, { v: null, rank: null, teams: null }]));
  for (const r of C.statRows(none).offence) assert.deepEqual([r.value, r.rank], ['–', '']);
});

test('statRows covers every stat of the data, and rank 1 in defensive rating is the lowest of the season', () => {
  const lowest = new Map(), first = new Map();
  for (const [f, d] of seasonFiles()) {
    const s = C.statRows(d.stats);
    assert.deepEqual(s.offence.concat(s.defence).map(r => r.key).sort(), Object.keys(d.stats).sort(), f);
    if (d.stats.drtg.rank == null) continue;
    const s2 = d.season + (d.row.comp || '');      // each competition is ranked on its own
    lowest.set(s2, Math.min(lowest.has(s2) ? lowest.get(s2) : Infinity, d.stats.drtg.v));
    if (d.stats.drtg.rank === 1) first.set(s2, d.stats.drtg.v);
  }
  assert.deepEqual([...first].sort(), [...lowest].sort());
});

const game = o => Object.assign({ gc: 7, date: '2012-10-11', phase: 'RS', round: 1, opp: 'BAS', home: true, pf: 85, pa: 81, won: true, ot: 0, void: false, replay: true }, o);

test('gameRows: club score first, overtime, phase words, address of the replay', () => {
  const [a, b, c] = C.gameRows([game(), game({ gc: 9, home: false, pf: 90, pa: 92, won: false, ot: 2, phase: 'TS', round: 12, replay: false }), game({ phase: 'FF', ot: 1, round: null })], 2012);
  assert.deepEqual(a, { round: 1, date: '11 Oct 2012', opp: 'BAS', venue: 'Home', score: '85–81', ot: '', result: 'Won', phase: 'Regular season', annulled: false, replay: 'replay.html?season=2012&game=7' });
  assert.deepEqual([b.venue, b.score, b.ot, b.result, b.phase, b.replay], ['Away', '90–92', '2 OT', 'Lost', 'Top 16', null]);
  assert.deepEqual([c.venue, c.ot, c.round, c.phase], ['–', 'OT', '–', 'Final Four']);   // Final Four: only a listed home side
});

test('gameRows: every phase in the data has words', () => {
  for (const [f, d] of seasonFiles()) for (const g of C.gameRows(d.games, d.season)) assert.ok(g.phase.length > 2 && g.date, f);
});

test('annulled games are marked, and every 2021-22 page has some', () => {
  assert.equal(C.gameRows([game({ void: true })], 2021)[0].annulled, true);
  assert.equal(C.hasAnnulled([game(), game({ void: true })]), true);
  assert.equal(C.hasAnnulled([game()]), false);
  const files = seasonFiles();
  assert.ok(files.some(([, d]) => d.season === 2021));
  for (const [f, d] of files) assert.equal(C.hasAnnulled(d.games), d.season === 2021, f);
});

const five = (team, poss, o) => Object.assign({ season: 2012, team, players: ['A, A', 'B, B', 'C, C', 'D, D', 'E, E'], poss, ortg: 106.94, drtg: 103.7, netrtg: 3.3, gp: 12 }, o);

test('lineupRows: the club\'s five with most possessions', () => {
  const file = { fiveman: [five('OLY', 80), five('PAN', 500), ...[100, 300, 200, 90, 150].map(p => five('OLY', p)), five('OLY', 301.6, { netrtg: -2.04 })], pairs: [five('OLY', 999)] };
  const rows = C.lineupRows(file, 'OLY');
  assert.deepEqual(rows.map(r => r.poss), [302, 300, 200, 150, 100]);
  assert.deepEqual([rows[0].net, rows[0].ortg, rows[0].drtg, rows[0].gp, rows[0].players.length], ['−2.0', '106.9', '103.7', 12, 5]);
  assert.equal(file.fiveman[0].poss, 80);   // the file is not re-ordered
});

test('lineupRows: none for another club or an unusable file', () => {
  assert.deepEqual(C.lineupRows({ fiveman: [five('PAN', 100)] }, 'OLY'), []);
  assert.deepEqual(C.lineupRows(null, 'OLY'), []);
  assert.deepEqual(C.lineupRows({}, 'OLY'), []);
});

const man = o => Object.assign({ code: 'JUO', name: 'SPANOULIS, VASSILIS', gp: 31, gs: 30, min: 930.6, pts: 457, reb: 69, ast: 170, stl: 27, tov: 106, blk: 1, pir: 469,
  fg2: 46.3, fg3: 32.1, ft: 78.2, shared: false, impact: 4.21, wins: 2.99 }, o);

test('rosterRows: per game from the totals, shares and impact as they are', () => {
  const [r] = C.rosterRows([man()]);
  assert.deepEqual(C.ROSTER.map(([k, label]) => label + ' ' + r[k]), ['GP 31', 'GS 30', 'MIN 30.0', 'PTS 14.7', 'REB 2.2', 'AST 5.5', 'STL 0.9', 'TOV 3.4', 'BLK 0.0',
    'FG2% 46.3', 'FG3% 32.1', 'FT% 78.2', 'PIR 15.1', 'Impact +4.2', 'Wins +3.0']);
  assert.equal(r.shared, false);
});

test('rosterRows: starts nobody knows are a dash, no number and no zero', () => {
  assert.equal(C.rosterRows([man({ gs: null })])[0].gs, '\u2013');
  assert.equal(C.rosterRows([man({ gs: 0 })])[0].gs, 0);
});

test('rosterRows: no attempts and no impact are dashes; a negative PIR has a real minus', () => {
  const [r] = C.rosterRows([man({ gp: 2, pir: -4, fg3: null, ft: null, impact: null, wins: null, shared: true })]);
  assert.deepEqual([r.pir, r.fg3, r.ft, r.impact, r.wins, r.shared], ['−2.0', '–', '–', '–', '–', false]);   // no impact, nothing to mark
  assert.equal(C.rosterRows([man({ shared: true })])[0].shared, true);
});

test('seriesRows: opponent and result of each playoff series, from the season\'s games', () => {
  const po = (won, o) => game(Object.assign({ phase: 'PO', opp: 'IST', won }, o));
  const games = [game(), po(true), po(false), po(true), po(true), game({ phase: 'FF', opp: 'CSK', pf: 69, pa: 52 }), game({ phase: 'FF', opp: 'MAD', pf: 100, pa: 88 })];
  assert.deepEqual(C.seriesRows(2012, ['qf4', 'sf1', 'final'], games), [
    { title: 'Quarterfinal', opp: 'IST', score: '3–1', url: 'series.html?season=2012&id=qf4' },
    { title: 'Semifinal', opp: 'CSK', score: '69–52', url: 'series.html?season=2012&id=sf1' },
    { title: 'Final', opp: 'MAD', score: '100–88', url: 'series.html?season=2012&id=final' },
  ]);
  assert.deepEqual(C.seriesRows(2026, ['qf1'], [game()]), [{ title: 'Quarterfinal', opp: null, score: '', url: 'series.html?season=2026&id=qf1' }]);
  assert.deepEqual(C.seriesRows(2012, [], games), []);
});

test('seriesRows: 2000-01 had a series in every round, each with its own opponent and wins', () => {
  const d = read('VIR/2000.json');
  assert.deepEqual(C.seriesRows(2000, d.series, d.games).map(r => [r.title, r.opp, r.score]), [
    ['Round of 16', 'EST', '2–0'], ['Quarterfinal', 'LJU', '2–0'], ['Semifinal', 'FOR', '3–0'], ['Final', 'BAS', '3–2']]);
});

test('seriesRows agrees with the series files, address included', () => {
  const S = require('../../docs/series-core.js');
  for (const [f, d] of seasonFiles()) {
    if (!d.series.length) continue;
    const comp = d.row.comp, id = d.season + (comp ? 's' : '');
    const file = JSON.parse(fs.readFileSync(path.join(DATA, '../series', id + '.json'), 'utf8')).series;
    C.seriesRows(d.season, d.series, d.games, comp).forEach((r, i) => {
      const e = file[d.series[i]];
      if (!e) return;   // the current season's own numbering can come from the dashboard
      assert.ok([e.high_seed.team, e.low_seed.team].includes(r.opp), f + ' ' + d.series[i] + ' ' + r.opp);
      assert.equal(r.url, S.url(id, d.series[i]));
      assert.equal(r.title, S.roundTitle(e));
    });
  }
});

/* ── One name per player on a season page ─────────────────────── */

test('playerFinder: a name of another file is matched to the roster, directly or through the rotation codes', () => {
  const roster = [man({ code: 'M1', name: 'MANTZARIS, VANGELIS' }), man({ code: 'D1', name: 'DJORDJEVIC, ALEKSA' }), man({ code: 'S1', name: 'SMITH, JOHN' }), man({ code: 'S2', name: 'SMITH, JOHN' })];
  const rotation = [{ code: 'M1', name: 'MANTZARIS, EVANGELOS' }, { code: 'S1', name: 'SMITH, J' }, { code: 'X9', name: 'STRANGER, A' }, { code: null, name: 'NOBODY, B' }];
  const find = C.playerFinder(roster, rotation);
  assert.deepEqual(find('MANTZARIS, EVANGELOS'), { code: 'M1', name: 'MANTZARIS, VANGELIS' });
  assert.deepEqual(find('MANTZARIS, VANGELIS'), { code: 'M1', name: 'MANTZARIS, VANGELIS' });
  assert.deepEqual(find('Djordjević, Aleksa '), { code: 'D1', name: 'DJORDJEVIC, ALEKSA' });   // accents, case and spaces do not matter
  assert.deepEqual(find('SMITH, J'), { code: 'S1', name: 'SMITH, JOHN' });
  for (const n of ['SMITH, JOHN', 'STRANGER, A', 'NOBODY, B', 'NEW, C']) assert.equal(find(n), null, n);   // two could match, or none in the roster
});

test('playerFinder: never chooses when the two files disagree, works without rotation', () => {
  const roster = [man({ code: 'A', name: 'BROWN, B' }), man({ code: 'B', name: 'BROWN, C' })];
  assert.equal(C.playerFinder(roster, [{ code: 'B', name: 'BROWN, B' }])('BROWN, B'), null);
  assert.equal(C.playerFinder(roster, [{ code: 'A', name: 'BROWN, X' }, { code: 'B', name: 'BROWN, X' }])('BROWN, X'), null);
  assert.equal(C.playerFinder(roster, null)('BROWN, B').code, 'A');
  assert.equal(C.playerFinder(roster, null)('BROWN, X'), null);
});

test('every lineup player of the completed seasons gets the roster\'s name, except where two namesakes were on the team', () => {
  const current = read('index.json').season, rot = new Map(), lin = new Map();
  const load = (m, dir, s) => m.get(s) || m.set(s, JSON.parse(fs.readFileSync(path.join(DATA, '..', dir, s + '.json'), 'utf8'))).get(s);
  for (const [f, d] of seasonFiles()) {
    if (d.season === current || d.season < 2007) continue;     // lineups start with the play-by-play
    const team = load(rot, 'rotations/teams', d.season).teams[d.code];
    const find = C.playerFinder(d.roster, team && team.players);
    for (const l of C.lineupRows(load(lin, 'lineups', d.season), d.code)) {
      for (const n of l.players) assert.ok(find(n) || d.roster.filter(p => p.name === n).length > 1, f + ' ' + n);
    }
  }
});

test('uncoachedText: only when the coaches have fewer games than the club', () => {
  const coaches = [{ code: 'A', gp: 10 }, { code: 'B', gp: 3 }];
  assert.equal(C.uncoachedText(13, coaches), '');
  assert.equal(C.uncoachedText(14, coaches), 'The coach of 1 of the club’s 14 games is not known, so the coaches’ records add up to less than the club’s.');
  assert.equal(C.uncoachedText(12, coaches.slice(0, 1)), 'The coach of 2 of the club’s 12 games is not known, so the coach’s record has fewer games than the club’s.');
  assert.equal(C.uncoachedText(5, []), 'The coach of the club’s games is not known.');
});
