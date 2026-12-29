/* The Seasons page as a whole (page-harness.js). The season in progress is made from a finished one, so nothing here changes with
   the games being played. */
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { DOCS, json, open: openPage } = require('./page-harness.js');

const open = (search, files) => openPage({ page: 'seasons.html', body: 'sn-body', title: 'sn-title', sub: 'sn-sub' }, search, files);
const season = s => json('season_pages/' + s + '.json');
const index = () => json('season_pages/index.json');
const heads = html => [...html.matchAll(/<h2 id="([^"]+)"/g)].map(m => m[1]);
const cardOf = (html, id) => (html.split(/(?=<section )/).find(s => s.includes('<h2 id="' + id + '"')) || '');
const rowsOf = html => html.split('<tr').slice(2).map(r => r.split('</tr>')[0]);
// without the letters that stand in for a logo that does not load
const textOf = html => html.replace(/<span class="team-badge"[^>]*>[^<]*<\/span>/g, '').replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ');
const SECTIONS = ['sn-story-h', 'sn-playoffs-h', 'sn-standings-h', 'sn-ratings-h', 'sn-leaders-h', 'sn-best-h', 'sn-league-h'];

/* The page of `s` as it would be while that season is the current one and unfinished. */
function unfinished(s, change) {
  const d = season(s), idx = index();
  Object.assign(d, { status: 'playing', champion: null, runner_up: null, final: null, next: null, series: [], summary: [] });
  const rows = [...d.ratings, ...['RS', 'TS'].flatMap(p => d.standings[p].flatMap(g => g.rows))];
  rows.forEach(r => { r.finish = 'playing'; });
  if (change) change(d);
  idx.current = idx.season = s;
  idx.seasons = idx.seasons.filter(r => r.season <= s);
  Object.assign(idx.seasons[0], { status: 'playing', champion: null, runner_up: null, score: null });
  return { ['season_pages/' + s + '.json']: d, 'season_pages/index.json': idx };
}

test('no season: the list, newest first, every season with a link', async () => {
  const p = await open('');
  assert.equal(p.title, 'Seasons');
  assert.deepEqual(heads(p.body), ['sn-list-h']);
  const all = index(), want = all.seasons.flatMap(r => (r.season === all.suproleague.season ? [String(r.season), r.season + 's'] : [String(r.season)]));
  assert.deepEqual([...p.body.matchAll(/seasons\.html\?season=(\d{4}s?)/g)].map(m => m[1]), want);
  assert.equal(rowsOf(p.body).length, want.length);
  assert.deepEqual(p.asked.filter(f => /^season_pages\/\d/.test(f)), []);
  assert.deepEqual(p.errors, []);
});

test('the list: champion, final, scorer and best rating; the stopped season has no champion', async () => {
  const p = await open(''), row = s => rowsOf(p.body).find(t => t.includes('seasons.html?season=' + s + '"'));
  const r = index().seasons.find(x => x.season === 2012);
  assert.match(row(2012), /clubs\.html\?team=OLY&amp;season=2012/);
  assert.match(row(2012), /series\.html\?season=2012&amp;id=final">100–88</);
  assert.ok(row(2012).includes('player.html?code=' + r.scorer.code) && row(2012).includes('>' + r.scorer.v.toFixed(1) + ' '), 'scorer');
  assert.ok(row(2012).includes('clubs.html?team=' + r.top.code + '&amp;season=2012') && row(2012).includes('+' + r.top.rating.toFixed(1)), 'rating');
  assert.match(row(2019), /Stopped, no champion/);
  assert.doesNotMatch(row(2019), /series\.html/);
});

test('the list: the current season is in progress, with no champion', async () => {
  const p = await open('', unfinished(2012));
  const tr = rowsOf(p.body)[0];
  assert.match(tr, /In progress/);
  assert.doesNotMatch(tr, /series\.html|Champion/);
});

test('2012-13: header, sections in order, links', async () => {
  const p = await open('?season=2012'), d = season(2012);
  assert.equal(p.title, '2012-13 season');
  assert.equal(p.docTitle, '2012-13 season — EuroLeague Analytics');
  assert.equal(p.sub, '24 teams, 4 groups, Top 16, best-of-five quarterfinals, Final Four');
  assert.deepEqual(heads(p.body), SECTIONS);
  for (const href of ['seasons.html"', 'seasons.html?season=2011"', 'seasons.html?season=2013"', 'clubs.html?team=OLY&amp;season=2012"',
    'series.html?season=2012&amp;id=qf4"', 'series.html?season=2012&amp;id=final"', 'replay.html?season=2012&amp;game=253"', 'player.html?code=000129"']) {
    assert.ok(p.body.includes('href="' + href), href);
  }
  assert.match(textOf(p.body), /Champions Olympiacos/);
  assert.match(textOf(p.body), /won the title with only the 5th-best rating/);
  assert.doesNotMatch(p.body, /index\.html|undefined|NaN|>null|\{[tp]:/);
  assert.equal((cardOf(p.body, 'sn-ratings-h').match(/<li/g) || []).length, d.ratings.length);
  const rows = d.standings.RS.concat(d.standings.TS).reduce((n, g) => n + g.rows.length, 0);
  assert.equal((cardOf(p.body, 'sn-standings-h').match(/<tr><td/g) || []).length, rows);
  assert.match(cardOf(p.body, 'sn-leaders-h'), /Players with at least 16 games \(half of the most any club played\)\./);
  assert.deepEqual(p.errors, []);
});

test('the shown numbers are those of the file', async () => {
  const p = await open('?season=2012'), d = season(2012);
  const ratings = cardOf(p.body, 'sn-ratings-h').split('<li').slice(1);
  d.ratings.forEach((r, i) => {
    assert.ok(textOf('<li' + ratings[i]).includes(r.w + '–' + r.l), r.code);
    assert.ok(ratings[i].includes('>' + (r.rating < 0 ? '−' : r.rating > 0 ? '+' : '') + Math.abs(r.rating).toFixed(1) + '<'), r.code);
  });
  const leaders = rowsOf(p.el('sn-leaders').innerHTML);
  d.leaders.pts.forEach((x, i) => assert.ok(leaders[i].includes('code=' + x.code) && leaders[i].includes('>' + x.gp + '<') && leaders[i].includes('>' + x.v.toFixed(1) + '<'), x.name));
  const best = rowsOf(p.el('sn-best').innerHTML);
  d.best_games.pts.forEach((x, i) => assert.ok(best[i].includes('>' + x.v + '<') && best[i].includes(x.score.join('–')) && best[i].includes('game=' + x.gamecode), x.name));
  assert.equal(best.length, d.best_games.pts.length);
  const signed = v => (v < 0 ? '−' : v > 0 ? '+' : '') + Math.abs(v).toFixed(1);
  const rows = cardOf(p.body, 'sn-standings-h').match(/<tr><td[\s\S]*?<\/tr>/g);   // several tables
  const want = d.standings.RS.concat(d.standings.TS).flatMap(g => g.rows);
  assert.equal(rows.length, want.length);
  want.forEach((r, i) => {
    assert.ok(rows[i].includes('team=' + r.code + '&') && rows[i].includes('class="rk">' + r.pos + '<'), r.code);
    assert.ok(rows[i].includes('>' + r.w + '–' + r.l + '<') && rows[i].includes('>' + signed(r.rating) + '<'), r.code);
  });
  const tiles = cardOf(p.body, 'sn-league-h').split('<div class="cl-tile">').slice(1);
  const keys = [['pace', ''], ['pts', ''], ['fg3_rate', '%']];
  assert.equal(tiles.length, keys.length);
  keys.forEach(([key, unit], i) => {
    const t = d.trend[key];
    assert.ok(tiles[i].includes('<b>' + t.v.toFixed(1) + unit + '</b>'), key);
    assert.ok(textOf(tiles[i]).includes((t.diff > 0 ? 'up ' : t.diff < 0 ? 'down ' : 'the same') + (t.diff ? Math.abs(t.diff).toFixed(1) : '')), key);
  });
});

test('the league card: a season being played is called so far and compared as such', async () => {
  const now = cardOf((await open('?season=2012', unfinished(2012))).body, 'sn-league-h');
  assert.match(now, />The league so far</);
  assert.match(textOf(now), /This season’s numbers come from games played so far and are compared with 2011-12, counted the same way\./);
  const then = cardOf((await open('?season=2012')).body, 'sn-league-h');
  assert.match(then, />The league that season</);
  assert.doesNotMatch(then, /so far/);
});

test('“playoffs too” only once the season has had playoff games', async () => {
  const note = async (q, files) => cardOf((await open(q, files)).body, 'sn-ratings-h');
  assert.match(await note('?season=2012'), /counts all its games, playoffs too, as played/);
  for (const html of [await note('?season=2019'), await note('?season=2012', unfinished(2012))]) {
    assert.match(html, /counts all its games, as played/);
    assert.doesNotMatch(html, /playoffs too/);
  }
  const semis = unfinished(2012, d => { d.series = season(2012).series.filter(s => s.round === 'sf'); });
  assert.match(await note('?season=2012', semis), /playoffs too/);
});

test('group tables are marked to sit side by side, each table of a season with one alone is not', async () => {
  const card = async s => cardOf((await open('?season=' + s)).body, 'sn-standings-h');
  const parts = html => html.split('<div class="sn-blocks').slice(1).map(x => ({ two: x.startsWith(' two"'), tables: (x.match(/<table /g) || []).length }));
  assert.deepEqual(parts(await card(2012)), [{ two: true, tables: 4 }, { two: true, tables: 2 }]);
  assert.deepEqual(parts(await card(2007)), [{ two: true, tables: 3 }, { two: true, tables: 4 }]);
  assert.deepEqual(parts(await card(2016)), [{ two: false, tables: 1 }]);
});

test('tabs: arrows move along them and fill the panel', async () => {
  const p = await open('?season=2012'), d = season(2012);
  const key = (panel, k) => p.el(panel + '-tabs').listeners.keydown.forEach(fn => fn({ key: k, preventDefault() {} }));
  key('sn-leaders', 'ArrowRight');
  assert.equal(p.el('sn-tab-reb').attrs['aria-selected'], 'true');
  assert.equal(p.el('sn-tab-pts').tabIndex, -1);
  assert.equal(p.el('sn-tab-reb').focused, true);
  assert.ok(p.el('sn-leaders').innerHTML.includes('code=' + d.leaders.reb[0].code));
  key('sn-leaders', 'ArrowRight');
  assert.equal(p.el('sn-tab-ast').attrs['aria-selected'], 'true');   // on from the tab it is on, not from the first
  key('sn-leaders', 'ArrowLeft');
  key('sn-leaders', 'ArrowLeft');
  key('sn-leaders', 'ArrowLeft');
  assert.equal(p.el('sn-tab-impact').attrs['aria-selected'], 'true');
  assert.match(p.el('sn-leaders').innerHTML, /Impact/);
  key('sn-best', 'ArrowLeft');
  assert.equal(p.el('sn-btab-pir').attrs['aria-selected'], 'true');
  assert.ok(p.el('sn-best').innerHTML.includes('game=' + d.best_games.pir[0].gamecode));
});

test('no impact file of the season: no impact tab', async () => {
  const d = season(2012);
  d.leaders.impact = [];
  const p = await open('?season=2012', { 'season_pages/2012.json': d });
  assert.doesNotMatch(p.body, /Impact/);
});

test('2007-08: three groups and the Top 16, best-of-three, the season before it', async () => {
  const p = await open('?season=2007');
  assert.match(p.sub, /3 groups, Top 16, best-of-three/);
  const card = cardOf(p.body, 'sn-standings-h');
  assert.equal((card.match(/<h3>Group [A-C]<\/h3>/g) || []).length, 3);
  assert.equal((card.match(/<h3>Top 16, group [D-G]<\/h3>/g) || []).length, 4);
  assert.match(p.body, /Previous season 2006-07/);
  assert.match(p.body, /Next season 2008-09/);
});

test('2019-20: stopped, no champion, no playoffs, nobody missed them; the rest shows', async () => {
  const p = await open('?season=2019');
  assert.match(p.body, /Stopped, no champion/);
  assert.match(p.body, /stopped early and never finished/);
  assert.deepEqual(heads(p.body), SECTIONS.filter(s => s !== 'sn-playoffs-h'));
  assert.doesNotMatch(p.body, /Champions|[Mm]issed|cl-finish/);
});

test('2021-22: expelled clubs out of the table with their note, player and league numbers explained', async () => {
  const p = await open('?season=2021'), d = season(2021), t = textOf(p.body);
  // told once, by the summary; the notice under it adds what that leaves out
  assert.equal((t.match(/expelled (CSKA|UNICS|Zenit)|league expelled/g) || []).length, 1);
  assert.match(t, /expelled CSKA Moscow[ ,].*annulled their results/);
  assert.ok(p.body.indexOf('sn-story-h') < p.body.indexOf('sn-notice'), 'the notice follows the summary');
  assert.match(t, /The expelled clubs are not in the table or the ratings/);
  assert.equal((t.match(/before the results were annulled/g) || []).length, 1);
  assert.match(t, /Players’ numbers still count those games/);
  assert.match(t, /[Pp]ace and points.*(Pace page).*include the annulled games/);
  const table = cardOf(p.body, 'sn-standings-h');
  for (const e of d.standings.expelled) {
    assert.ok(rowsOf(table).every(r => !r.includes('team=' + e.code + '&')), e.code);
    assert.ok(cardOf(p.body, 'sn-ratings-h').split('<li').every(r => !r.includes('team=' + e.code + '&')), e.code);
    assert.ok(t.includes(e.w + '–' + e.l), e.code);
  }
});

test('2021-22 without the sentence in the summary: the notice names the clubs', async () => {
  const d = season(2021);
  d.summary = d.summary.filter(x => x.kind !== 'expelled');
  const t = textOf((await open('?season=2021', { 'season_pages/2021.json': d })).body);
  assert.match(t, /The league expelled CSKA Moscow[ ,].* during the season and annulled their results\./);
});

test('2022-23: the official record in the table and a note with the record as played', async () => {
  const p = await open('?season=2022');
  const card = cardOf(p.body, 'sn-standings-h');
  const tr = rowsOf(card).find(r => r.includes('team=PAN&'));
  assert.match(tr, />9–23</);
  assert.match(textOf(card), /two wins off Panathinaikos.*officially 9–23\. The record as played was 11–23\./);
});

test('2023-24: the play-in games open in Replay', async () => {
  const p = await open('?season=2023'), card = cardOf(p.body, 'sn-playoffs-h');
  assert.match(card, /Play-in/);
  assert.match(card, /replay\.html\?season=2023&amp;game=307/);
});

test('an unfinished season: so far, no champion, a link to the Season Hub', async () => {
  const p = await open('?season=2012', unfinished(2012));
  assert.match(p.body, /In progress/);
  assert.match(p.body, /href="index\.html"/);
  assert.match(p.body, /Standings so far/);
  assert.doesNotMatch(p.body, /Champions|Final standings|Lost the final|Season stopped|cl-finish|Next season/);
  assert.deepEqual(heads(p.body), SECTIONS.filter(s => !['sn-story-h', 'sn-playoffs-h'].includes(s)));
  assert.match(p.body, /has played so far/);
});

test('between the semifinals and the final: results so far, still no champion', async () => {
  const files = unfinished(2012, d => {
    d.series = season(2012).series.filter(s => s.round === 'sf');
    d.ratings.find(r => r.code === 'CSK').finish = 'ff';
  });
  const p = await open('?season=2012', files);
  assert.match(cardOf(p.body, 'sn-playoffs-h'), /Semifinals/);
  assert.doesNotMatch(p.body, /Champions|Final standings|<h3>Final</);
});

test('a current season without games: not in the list, and its address says so', async () => {
  const idx = index();
  idx.seasons = idx.seasons.filter(r => r.status !== 'playing');
  idx.current = null;
  idx.season = idx.seasons[0].season;
  const files = { 'season_pages/index.json': idx };
  const list = await open('', files);
  assert.equal(rowsOf(list.body).length, idx.seasons.length + 1);       // and the SuproLeague's
  assert.doesNotMatch(list.body, /In progress/);
  const p = await open('?season=' + (idx.season + 1), files);
  assert.match(p.body, /We don’t have this season/);
});

test('a bad address: a message with a way back, no request for a season file, nothing echoed', async () => {
  for (const q of ['?season=2012-13', '?season=1999', '?season=%3Cscript%3E']) {
    const p = await open(q);
    assert.equal(p.title, 'Season not found', q);
    assert.match(p.body, /We don’t have this season[\s\S]*href="seasons\.html"/);
    assert.doesNotMatch(p.body, /<script|1999|2012-13/);
    assert.deepEqual(p.asked.filter(f => /^season_pages\/\d/.test(f)), []);
    assert.deepEqual(p.errors, []);
  }
});

test('a file that does not load shows the load error', async () => {
  for (const [q, f] of [['', 'season_pages/index.json'], ['?season=2012', 'season_pages/index.json'], ['?season=2012', 'season_pages/2012.json']]) {
    const p = await open(q, { [f]: null });
    assert.match(p.body, /Couldn&#39;t load the data/, q + f);
    assert.equal(p.errors.length, 1);
    assert.equal(p.body.includes('href="seasons.html">&larr;'), f.endsWith('2012.json'));
  }
});

test('without the club and player indexes the page still reads, with names instead of links', async () => {
  const p = await open('?season=2012', { 'clubs/index.json': null, 'current/player_index.json': null });
  assert.deepEqual(heads(p.body), SECTIONS);
  assert.doesNotMatch(p.body + p.el('sn-leaders').innerHTML, /clubs\.html|player\.html/);
  assert.match(textOf(p.body), /Champions Olympiacos/);
});

test('every value from the data is escaped', async () => {
  const bad = '<img src=x>', d = season(2012), idx = index();
  d.summary = [{ kind: 'title', text: bad + ' {t:' + bad + '} {p:' + bad + '}' }];
  d.leaders.pts[0].name = d.best_games.pts[0].name = bad;
  d.leaders.pts[0].teams = [bad];
  d.ratings[0].code = bad;
  d.standings.RS[0].rows[0].code = d.standings.RS[0].rows[0].w = d.standings.RS[0].rows[0].pos = bad;
  d.standings.RS[0].group = bad;
  d.series[0].home = bad;
  d.series[1].score = [bad, bad];
  d.final.score = [bad, bad];
  d.best_games.pts[0].opp = d.best_games.pts[0].v = bad;
  d.format.teams = bad;
  const row = idx.seasons.find(r => r.season === 2012);
  row.champion = row.scorer.name = row.top.code = bad;
  row.score = [bad, bad];
  const files = { 'season_pages/2012.json': d, 'season_pages/index.json': idx };
  const p = await open('?season=2012', files), list = await open('', files);
  const all = p.body + p.el('sn-leaders').innerHTML + p.el('sn-best').innerHTML + list.body;
  assert.doesNotMatch(all, /<img src=x/i);
  assert.match(all, /&lt;img src=x&gt;/);
});

test('every season on disk renders without a gap', async () => {
  for (const f of fs.readdirSync(path.join(DOCS, 'data/season_pages')).filter(f => /^\d/.test(f))) {
    const p = await open('?season=' + f.slice(0, 4));
    const all = p.body + p.el('sn-leaders').innerHTML + p.el('sn-best').innerHTML;
    assert.doesNotMatch(all, /undefined|NaN|>null|\{[tp]:/, f);
    assert.deepEqual(p.errors, [], f);
  }
});

test('the league card says which games each number counts, the Top 16 only where there was one', async () => {
  const note = async (q, files) => textOf(cardOf((await open(q, files)).body, 'sn-league-h'));
  for (const s of [2007, 2012]) {
    assert.match(await note('?season=' + s), /Pace, points a game and the three-point share: regular season and Top 16 only\. Pace and points a game are those of the Pace page \./);
  }
  for (const [q, files] of [['?season=2016'], ['?season=2021'], ['?season=2012', unfinished(2012, d => { d.format.top16 = false; })]]) {
    const t = await note(q, files);
    assert.match(t, /Pace, points a game and the three-point share: regular season only\. Pace and points a game are those of the Pace page \./, q);
    assert.doesNotMatch(t, /Top 16/);
  }
});

test('the league card names the three-point share only when its tile is shown', async () => {
  const gone = change => unfinished(2012, d => { d.trend.fg3_rate = { v: null, prev: null, diff: null }; if (change) change(d); });
  const note = async (q, files) => textOf(cardOf((await open(q, files)).body, 'sn-league-h'));
  const t = await note('?season=2012', gone());
  assert.match(t, /Pace and points a game: regular season and Top 16 only\./);
  assert.doesNotMatch(t, /three-point/);
  assert.match(await note('?season=2012', gone(d => { d.format.top16 = false; })), /Pace and points a game: regular season only\./);
  const early = season(2000);
  early.trend.fg3_rate = { v: null, prev: null, diff: null };
  assert.match(await note('?season=2000', { 'season_pages/2000.json': early }), /Points a game: regular season only\./);
  assert.match(await note('?season=2000'), /Points a game and the three-point share: regular season only\./);
});

test('the league card names and credits only the tiles it shows', async () => {
  const none = { v: null, prev: null, diff: null };
  const files = hidden => Object.assign(unfinished(2012, d => { hidden.forEach(k => { d.trend[k] = none; }); }),
    { 'current/pace.json': { league: [] } });   // no row to take pace and points from
  const note = async hidden => textOf(cardOf((await open('?season=2012', files(hidden))).body, 'sn-league-h'));
  const all = await note([]);
  assert.match(all, /Pace, points a game and the three-point share: regular season and Top 16 only\. Pace and points a game are those of the Pace page \./);
  const noPace = await note(['pace']);
  assert.match(noPace, /Points a game and the three-point share: regular season and Top 16 only\./);
  assert.doesNotMatch(noPace, /Pace/);
  const points = await note(['pace', 'fg3_rate']);
  assert.match(points, /Points a game: regular season and Top 16 only\./);
  assert.doesNotMatch(points, /Pace|three-point/);
  const pace = await note(['pts']);
  assert.match(pace, /Pace and the three-point share: regular season and Top 16 only\. Pace is that of the Pace page \./);
  assert.doesNotMatch(pace, /oints a game/);
  assert.match(await note(['pace', 'pts']), /The three-point share: regular season and Top 16 only\./);
});

test('under the trend tiles, a link to How the Game Changed', async () => {
  const card = cardOf((await open('?season=2012')).body, 'sn-league-h');
  assert.match(card, /Every season side by side: <a href="how-the-game-changed\.html">How the Game Changed<\/a>/);
  assert.ok(card.indexOf('cl-tile') < card.indexOf('how-the-game-changed.html'));
});

const PACE = 'current/pace.json';
const newer = () => ({ league: [{ season: 2012, pace: 99.94, pts_per_game: 111.1 }, { season: 2011, pace: 90, pts_per_game: 100 }] });
const leagueOf = async (q, files) => { const p = await open(q, files); return { p, t: textOf(cardOf(p.body, 'sn-league-h')) }; };

test('the season being played takes pace and points from pace.json', async () => {
  const { p, t } = await leagueOf('?season=2012', Object.assign(unfinished(2012), { [PACE]: newer() }));
  assert.ok(p.asked.includes(PACE));
  assert.match(t, /99\.9 Pace up 9\.9 from 2011-12/);
  assert.match(t, /111\.1 Points a game up 11\.1 from 2011-12/);
  assert.ok(t.includes(season(2012).trend.fg3_rate.v.toFixed(1) + '%'));
});

test('at the start of a season, pace and points that the file lacks appear from pace.json', async () => {
  const none = { v: null, prev: null, diff: null };
  const files = unfinished(2012, d => { d.trend.pace = none; d.trend.pts = none; });
  const { t } = await leagueOf('?season=2012', Object.assign(files, { [PACE]: newer() }));
  assert.match(t, /99\.9 Pace/);
  assert.match(t, /111\.1 Points a game/);
});

test('a missing, broken or hanging pace.json leaves the page as its own file has it', async () => {
  const want = season(2012).trend;
  for (const bad of [null, {}, { league: 'x' }, [], new Promise(() => {})]) {
    const started = Date.now();
    const { p, t } = await leagueOf('?season=2012', Object.assign(unfinished(2012), { [PACE]: bad }));
    assert.deepEqual(heads(p.body).includes('sn-league-h'), true);
    assert.ok(t.includes(want.pace.v.toFixed(1) + ' Pace'), t);
    assert.ok(Date.now() - started < 4500);
  }
});

test('a finished or stopped season and the list do not ask for pace.json', async () => {
  for (const q of ['', '?season=2012', '?season=2019']) assert.ok(!(await open(q)).asked.includes(PACE), q);
});

/* ── The season replay card (season-replay.js) ── */

const starts = s => json('starts/' + s + '.json');
const clubsDrawn = p => (p.el('rp-svg').innerHTML.match(/<g class="rp-club"/g) || []).length;
const fire = (p, id, type, e) => p.el(id).listeners[type].forEach(fn => fn(e || {}));
const shown = (p, i) => p.el('rp-c-' + i);

/* The page with its timer in hand: tick() is one step of playback, running() whether there is a timer. */
async function replay(files, s = 2024) {
  let step = null;
  const p = await openPage({ page: 'seasons.html', body: 'sn-body', title: 'sn-title', sub: 'sn-sub' }, '?season=' + s, files,
    { setInterval: fn => { step = fn; return 1; }, clearInterval: () => { step = null; } });
  return { p, tick: () => step(), running: () => step !== null, to: n => { p.el('rp-range').value = String(n); fire(p, 'rp-range', 'input'); },
    of: () => p.el('rp-range').attrs['aria-valuetext'] };
}

test('replay: after the ratings card, every club, the champion followed, opened on the last game', async () => {
  const { p, of, running } = await replay();
  const d = starts(2024), champ = d.teams.find(t => t.t === season(2024).champion), n = Math.max(...d.teams.map(t => t.w.length));
  assert.match(p.body, /sn-ratings-h[\s\S]*<section[^>]* id="sn-replay"[\s\S]*sn-leaders-h/);
  const card = p.el('sn-replay');
  assert.equal(card.hidden, false);
  assert.match(card.innerHTML, />The season, game by game</);
  assert.match(card.innerHTML, /Each logo is a club: further right = better offence, higher = better defence, in points per 100 possessions\. Not adjusted for opponents\./);
  assert.match(card.innerHTML, /Regular season only\. Step = each club’s own games\./);
  assert.match(card.innerHTML, /<p class="cl-note">[^<]*<a href="about\.html#starts">How it works<\/a>/);
  assert.equal(d.teams.length, 18);
  assert.equal(clubsDrawn(p), 18);
  assert.equal(of(), 'Game ' + n + ' of ' + n);
  assert.match(p.el('rp-say').textContent, new RegExp(' after ' + champ.w.length + ' games: .*offence ' + champ.o.at(-1).toFixed(1)));
  assert.equal(running(), false);
  assert.deepEqual(p.errors, []);
});

test('replay: Play starts from game 1, stops at the end and can be paused', async () => {
  const { p, tick, running, of, to } = await replay();
  const n = Math.max(...starts(2024).teams.map(t => t.w.length));
  fire(p, 'rp-play', 'click');
  assert.equal(of(), 'Game 1 of ' + n);
  assert.equal(p.el('rp-play').textContent, 'Pause');
  tick();
  assert.equal(of(), 'Game 2 of ' + n);
  fire(p, 'rp-play', 'click');
  assert.equal(running(), false);
  assert.equal(p.el('rp-play').textContent, 'Play');
  fire(p, 'rp-play', 'click');
  assert.equal(of(), 'Game 2 of ' + n, 'on from where it was paused');
  to(n - 1);
  assert.equal(running(), false, 'dragging the slider pauses');
  assert.equal(p.el('rp-play').textContent, 'Play');
  fire(p, 'rp-play', 'click');
  tick();
  assert.equal(of(), 'Game ' + n + ' of ' + n);
  assert.equal(running(), false);
  assert.equal(p.el('rp-play').textContent, 'Play');
});

test('replay: the first games are faded with a line that says why', async () => {
  const { p, to } = await replay();
  assert.equal(p.el('rp-early').style.visibility, 'hidden');
  to(4);
  assert.equal(p.el('rp-early').style.visibility, 'visible');
  assert.match(shown(p, 0).attrs.class, /faded/);
  to(5);
  assert.equal(p.el('rp-early').style.visibility, 'hidden');
  assert.doesNotMatch(shown(p, 0).attrs.class, /faded/);
});

test('replay: the logos move, with a trail for the followed club, chosen in the list or by its logo', async () => {
  const { p, to } = await replay();
  const d = starts(2024);
  const points = () => (p.el('rp-trail').attrs.points || '').split(' ').filter(Boolean);
  to(6);
  const early = shown(p, 0).style.transform;
  assert.match(early, /^translate\([\d.]+px, [\d.]+px\)$/);
  assert.equal(points().length, 2, 'from game 5 on');
  to(20);
  assert.notEqual(shown(p, 0).style.transform, early);
  assert.equal(points().length, 16);
  to(4);
  assert.equal(points().length, 0, 'no trail in the first games');
  to(20);
  p.el('rp-follow').value = d.teams[1].t;
  fire(p, 'rp-follow', 'change');
  assert.ok(p.el('rp-say').textContent.startsWith(p.global.ClubUI.teamName(d.teams[1].t)));
  const g = { getAttribute: () => '2' };
  fire(p, 'rp-svg', 'click', { target: { closest: () => g } });
  assert.equal(p.el('rp-follow').value, d.teams[2].t);
  assert.ok(p.el('rp-say').textContent.startsWith(p.global.ClubUI.teamName(d.teams[2].t)));
  assert.match(shown(p, 2).attrs.class, /followed/);
  assert.doesNotMatch(shown(p, 1).attrs.class, /followed/);
});

test('replay: following another club lifts its group without drawing the chart again', async () => {
  const { p, tick } = await replay();
  const d = starts(2024);
  fire(p, 'rp-play', 'click');
  tick();
  const svg = p.el('rp-svg'), drawn = svg.innerHTML;
  p.el('rp-follow').value = d.teams[1].t;
  fire(p, 'rp-follow', 'change');
  assert.equal(svg.innerHTML, drawn, 'the glides go on');
  assert.equal(svg.appended.at(-1), shown(p, 1), 'on top of the others');
  assert.match(shown(p, 1).attrs.class, /followed/);
});

test('replay: the sentence is read out for a new followed club and when playback ends or pauses, not for the slider', async () => {
  const { p, tick, to } = await replay();
  const card = p.el('sn-replay').innerHTML, n = Math.max(...starts(2024).teams.map(t => t.w.length));
  const live = () => p.el('rp-live').textContent, say = () => p.el('rp-say').textContent;
  assert.doesNotMatch(card, /id="rp-say"[^>]*aria-live/);
  assert.match(card, /class="sr-only" id="rp-live" aria-live="polite"/);
  to(8);
  assert.equal(live(), '');
  p.el('rp-follow').value = starts(2024).teams[1].t;
  fire(p, 'rp-follow', 'change');
  assert.equal(live(), say());
  fire(p, 'rp-play', 'click');
  tick();
  assert.equal(live(), '', 'not at every step');
  fire(p, 'rp-play', 'click');
  assert.equal(live(), say(), 'paused');
  to(n - 1);
  assert.equal(live(), '');
  fire(p, 'rp-play', 'click');
  tick();
  assert.equal(live(), say(), 'ended');
});

test('replay: the line about the first games stands below the chart', async () => {
  const { p } = await replay();
  const card = p.el('sn-replay').innerHTML;
  assert.ok(card.indexOf('id="rp-early"') > card.indexOf('id="rp-svg"'));
});

test('replay: a club that is out stays where it was, faded; in the season being played it stays as it is', async () => {
  const d = starts(2012), n = Math.max(...d.teams.map(t => t.w.length)), out = d.teams.findIndex(t => t.w.length < n);
  assert.ok(out >= 0);
  const done = await replay({}, 2012);
  assert.match(shown(done.p, out).attrs.class, /faded/);
  assert.match(done.p.el('sn-replay').innerHTML, /Regular season and Top 16 only\./);
  const open = await replay(unfinished(2012), 2012);
  assert.match(open.p.el('sn-replay').innerHTML, />The season, game by game so far</);
  assert.doesNotMatch(shown(open.p, out).attrs.class, /faded/);
});

test('replay: a club without a rating yet is not drawn at that game', async () => {
  const d = starts(2024);
  d.teams[0].o[0] = d.teams[0].d[0] = null;
  const { p, to } = await replay({ 'starts/2024.json': d });
  to(1);
  assert.equal(shown(p, 0).style.display, 'none');
  assert.equal(shown(p, 1).style.display, '');
  to(2);
  assert.equal(shown(p, 0).style.display, '');
});

test('replay: one game, no Play button and no slider', async () => {
  const d = { season: 2024, teams: [{ t: 'OLY', w: 'W', o: [110], d: [100] }, { t: 'PAN', w: 'L', o: [100], d: [110] }] };
  const p = await open('?season=2024', { 'starts/2024.json': d });
  assert.equal(clubsDrawn(p), 2);
  assert.doesNotMatch(p.el('sn-replay').innerHTML, /rp-play|rp-range/);
  assert.deepEqual(p.errors, []);
});

test('replay: a file that is missing, broken or empty leaves the page as it was, without a word', async () => {
  for (const bad of [null, {}, { season: 2024, teams: [] }]) {
    const p = await open('?season=2024', { 'starts/2024.json': bad });
    assert.equal(p.el('sn-replay').hidden, true);
    assert.equal(p.el('sn-replay').innerHTML, '');
    assert.deepEqual(heads(p.body), SECTIONS);
    assert.deepEqual(p.errors, []);
  }
});

test('replay: names and codes are escaped', async () => {
  const d = starts(2024), bad = '<img src=x>';
  d.teams[0].t = bad;
  const p = await open('?season=2024', { 'starts/2024.json': d });
  const all = p.el('sn-replay').innerHTML + p.el('rp-svg').innerHTML;
  assert.equal(clubsDrawn(p), 18);
  assert.doesNotMatch(all, /<img src=x/i);
  assert.match(all, /&lt;img src=x&gt;/);
});

test('replay: every season on disk draws', async () => {
  for (const f of fs.readdirSync(path.join(DOCS, 'data/starts')).filter(f => /^\d/.test(f))) {
    const p = await open('?season=' + f.slice(0, 4));
    assert.equal(clubsDrawn(p), starts(f.slice(0, 4)).teams.length, f);
    assert.doesNotMatch(p.el('sn-replay').innerHTML + p.el('rp-svg').innerHTML + p.el('rp-say').textContent, /undefined|NaN|Infinity|>null/, f);
    assert.deepEqual(p.errors, [], f);
  }
});
