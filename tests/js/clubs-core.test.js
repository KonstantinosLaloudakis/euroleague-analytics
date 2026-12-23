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
  assert.equal(C.headline({ seasons: 20, gp: 604, titles: 3 }), '20 seasons · 604 games · 3 titles since 2007-08');
  assert.equal(C.headline({ seasons: 1, gp: 1, titles: 1 }), '1 season · 1 game · 1 title since 2007-08');
  assert.equal(C.headline({ seasons: 1, gp: 10, titles: 0 }), '1 season · 10 games since 2007-08');
});

test('earlierText', () => {
  const y = (...years) => years.map(year => ({ year, note: null }));
  assert.equal(C.earlierText(y(1996, 2000, 2002, 2007), 3), 'Also champions in 1996, 2000, 2002 and 2007 (before our data starts)');
  assert.equal(C.earlierText(y(1997), 3), 'Also champions in 1997 (before our data starts)');
  assert.equal(C.earlierText(y(1982, 1983), 0), 'Champions in 1982 and 1983 (before our data starts)');
  assert.equal(C.earlierText([{ year: 2000, note: null }, { year: 2001, note: 'SuproLeague' }, { year: 2004, note: null }], 1),
    'Also champions in 2000, 2001 (SuproLeague) and 2004 (before our data starts)');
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
  assert.equal(t[4].small, 'since 2007-08');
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
  biggest_win: G(), biggest_loss: G({ score: [64, 96] }), most_points: G({ score: [117, 71] }), fewest_allowed: G(),
  win_run: { n: 14, from: G({ date: '2013-04-26' }), to: G({ date: '2014-01-03' }) }, loss_run: { n: 2, from: G(), to: G() },
  players: { pts: Object.assign({ code: '1', name: 'A, B', v: 45 }, G()), reb: null },
};

test('recordRows: values, no home or away claim, short runs hidden', () => {
  const r = C.recordRows(RECORDS);
  assert.deepEqual(r.team.map(x => [x.label, x.value]), [['Biggest win', '89–41'], ['Biggest loss', '64–96'], ['Most points', '117'], ['Fewest points allowed', '41']]);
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
  assert.deepEqual(r.team.map(x => x.showScore), [false, false, true, true]);
});

test('coachSplit: the main coach and how many others', () => {
  assert.deepEqual(C.coachSplit([{ name: 'A', gp: 1 }, { name: 'B', gp: 17 }]), { coach: { name: 'B', gp: 17 }, more: 'and 1\u00a0more' });
  assert.equal(C.coachSplit([{ name: 'A', gp: 30 }]).more, '');
});
