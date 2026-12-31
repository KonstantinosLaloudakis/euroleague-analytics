'use strict';

/* Seasons page: the list without ?season=, one season with it. Numbers, wording and links come from SeasonsCore (seasons-core.js)
   and ClubsCore, shared page pieces from ClubUI (club-ui.js); data from build_seasons.py. */

const SN_DIR = 'data/season_pages/';

const sn = { index: null, page: null };

const C = ClubsCore;
const S = SeasonsCore;
const { $, esc, teamName, logo, card, cellLink, table, markSvg, finishHtml, storyList, winnerHtml, oneSourceNote, topRow, steps, tabs, bindTabs, tilesHtml,
  RATING_NOTE } = ClubUI;

/* Logo and name, linked to the team's season where that has a page. */
const teamLink = (code, season, label) => ClubLinks.link(code, season, logo(code) + (label || '<span>' + esc(teamName(code)) + '</span>'), 'cl-link');
const textLink = (code, season) => ClubLinks.link(code, season, esc(teamName(code)), 'sn-inline');
const playerLink = p => PlayerLinks.link(p.name, null, { code: p.code });
const winner = w => winnerHtml(w, p => PlayerLinks.link(p.name, null, { code: p.code }, 'cl-link'));
const dash = '–';
const firstSeason = () => firstDataSeason(sn.index.seasons.map(r => r.season));

function setHead(title, sub) {
  $('sn-title').textContent = title;
  $('sn-sub').textContent = sub;
  $('sn-sub').hidden = !sub;
  document.title = title + ' — EuroLeague Analytics';
}

/* ── List ─────────────────────────────────────────────────────── */

/* The season's name, with its competition where the season had two. */
const nameOfSeason = (season, comp) => competitionName(season, comp, !!sn.index.suproleague);

function listRow(r) {
  const s = r.season, id = seasonId(s, r.comp), none = '<td class="l">' + dash + '</td>';
  const champion = r.champion ? teamLink(r.champion, s) : r.status === 'stopped' ? 'Stopped, no champion' : r.status === 'playing' ? 'In progress' : dash;
  const final = r.champion && r.score
    ? '<td class="l">' + cellLink(S.seriesUrl(id, 'final'), esc(C.wl(r.score[0], r.score[1]))) + '<small>vs ' + esc(teamName(r.runner_up)) + '</small></td>' : none;
  return '<tr><td class="l">' + cellLink(S.url(id), esc(nameOfSeason(s, r.comp))) + '</td><td class="l team">' + champion + '</td>' + final
    + (r.scorer ? '<td class="l">' + playerLink(r.scorer) + '<small>' + Number(r.scorer.v).toFixed(1) + ' points a game</small></td>' : none)
    + (r.top ? '<td class="l team">' + teamLink(r.top.code, s) + '<small>' + C.signed(r.top.rating) + '</small></td>' : none) + '</tr>';
}

function showList() {
  setHead('Seasons', 'Every EuroLeague season since ' + C.season(firstSeason())
    + (sn.index.suproleague ? ', and the ' + seasonName(SUPRO.season, SUPRO.comp) : ''));
  $('sn-body').innerHTML = card('sn-list-h', 'All seasons', table([['Season', 1], ['Champion', 1], ['Final', 1], ['Leading scorer', 1], ['Best rating', 1]],
    withSuproRow(sn.index.seasons, sn.index.suproleague).map(listRow).join(''), 'sn-list') + '<p class="cl-note">' + RATING_NOTE + '.</p>');
}

/* ── One season ───────────────────────────────────────────────── */

/* Who won and how, or how things stand. */
function heroCard(d) {
  const f = d.final, s = d.season, id = seasonId(s, d.comp), now = !d.comp && s === sn.index.current;
  const hub = now ? '<a class="cl-btn" href="index.html">Season Hub &rarr;</a>' : '';
  let body;
  if (d.champion && f) {
    const links = [cellLink(S.seriesUrl(id, 'final'), 'The final')].concat(f.replay ? cellLink(S.replayUrl(s, f.gamecode), 'Replay') : []);
    body = '<span class="sn-label">Champions</span><div class="sn-champion">' + teamLink(d.champion, s, '<span>' + esc(teamName(d.champion)) + '</span>') + '</div>'
      + '<p>Beat ' + textLink(f.loser, s) + ' <b>' + esc(C.wl(f.score[0], f.score[1])) + '</b> in the final' + (f.ot ? ' ' + esc(S.otText(f.ot)) : '')
      + ', ' + esc(C.date(f.date)) + '.</p><div class="sn-links">' + links.join('') + hub + '</div>';
  } else if (d.status === 'stopped') {
    body = '<div class="sn-status">Stopped, no champion</div><p>' + esc(C.seasonNotes({ finish: 'stopped' }, '')[0]) + '</p>';
  } else {
    body = '<div class="sn-status">' + (d.status === 'playing' ? 'In progress' : 'No final in our data') + '</div>'
      + (d.status === 'playing' ? '<p>No champion yet. Everything on this page is so far.</p>' : '') + (hub ? '<div class="sn-links">' + hub + '</div>' : '');
  }
  return '<section class="cl-card sn-hero' + (d.champion ? ' champ' : '') + '" aria-label="Result">' + (d.champion ? logo(d.champion, 64) : '')
    + '<div>' + body + '</div></section>';
}

/* 2021-22: who is left out of what. It follows the summary, which tells of the expulsion; without that sentence the clubs are
   named here. */
function annulledCard(d) {
  const note = d.notes.find(n => n.key === 'annulled');
  if (!note) return '';
  const names = note.teams.map(t => textLink(t, d.season));
  const who = d.summary.some(s => s.kind === 'expelled') ? 'The expelled clubs are'
    : 'The league expelled ' + (names.length > 1 ? names.slice(0, -1).join(', ') + ' and ' : '') + names[names.length - 1]
      + ' during the season and annulled their results. They are';
  return '<section class="cl-card sn-notice" aria-label="Annulled results"><p class="cl-lead">' + who
    + ' not in the table or the ratings, and games against them count in no team’s record.</p>'
    + '<p class="cl-lead">Players’ numbers still count those games, as on the Careers pages. Pace and points a game, as on the Pace page, '
    + 'and the three-point share include the annulled games too.</p></section>';
}

/* What the season's numbers leave out, or who was not there. */
function notesCard(d) {
  const league = sn.index.suproleague ? '<a class="sn-inline" href="' + S.url(SUPRO.id) + '">' + SUPRO.name + '</a>' : SUPRO.name;
  const note = {
    fiba: n => ['FIBA ran the competition, called the European League until ' + C.season(n.renamed - 1) + ' and the EuroLeague from '
      + C.season(n.renamed) + '.'],
    fiba_missing: () => ['Its statistics have no PIR, plus-minus, starters, coaches or blocks, and no rebounds or turnovers credited to a team alone.'],
    incomplete: n => [esc(teamName(n.team) + '’s team figures are left out. ' + n.why + '.')],
    no_box: n => [esc((['No', 'One', 'Two', 'Three'][n.games] || n.games) + ' of ' + teamName(n.team) + '’s games '
      + (n.games === 1 ? 'has no box score, so it counts' : 'have no box score, so they count') + ' for the clubs and not for the players.')],
    split_europe: () => ['Maccabi, Panathinaikos, CSKA and Efes played in a rival competition, the ' + league + '.'],
    supro_missing: () => ['The SuproLeague’s statistics have no PIR, starters or coaches.'],
    no_team_figures: n => [esc(n.teams.join() === 'SIE' ? C.SIENA_NOTE : 'The team figures of ' + n.teams.map(teamName).join(', ') + ' are left out.')],
    forfeit: n => n.games.map(g => {
      const home = g.score[0] > g.score[1], won = home ? g.home : g.away, lost = home ? g.away : g.home;
      return textLink(won, d.season) + ' was awarded a forfeit against ' + textLink(lost, d.season) + ', '
        + esc(C.wl(Math.max(...g.score), Math.min(...g.score))) + '. It counts in the official standings, but in no record, rating or streak.';
    }),
  };
  const lines = d.notes.flatMap(n => (note[n.key] ? note[n.key](n) : []));
  return lines.length ? '<section class="cl-card sn-notice" aria-label="About this season">' + lines.map(l => '<p class="cl-lead">' + l + '</p>').join('') + '</section>' : '';
}

function storyCard(d) {
  if (!d.summary.length) return '';
  const deps = {
    self: null, escape: esc, teamName: t => TEAM_NAMES[t], teamUrl: t => ClubLinks.url(t, d.season), coachName: () => null,
    playerLink: code => {
      const p = d.leaders.pts.find(x => x.code === code);
      return p ? PlayerLinks.link(p.name, PlayerNames.full(p.name), { code }) : null;
    },
  };
  return card('sn-story-h', 'The season in short', storyList(d.summary, deps));
}

function playoffsCard(d) {
  const groups = S.playoffRounds(seasonId(d.season, d.comp), d.series);
  if (!groups.length) return '';
  const line = x => '<li>' + (x.label === x.title ? '' : '<span class="sn-label">' + esc(x.label) + '</span>')
    + x.sides.map(t => '<div class="sn-side' + (t.won ? ' won' : '') + '">' + teamLink(t.code, d.season) + '<b>' + esc(t.score) + '</b>'
      + (t.won ? '<span class="sr-only">winner</span>' : '') + '</div>').join('')
    + '<div class="sn-foot">' + (x.note ? '<span>' + esc(x.note) + '</span>' : '') + (x.series ? cellLink(x.series, 'Series') : '')
    + (x.replay ? cellLink(x.replay, 'Replay') : '') + '</div></li>';
  return card('sn-playoffs-h', 'Playoffs', groups.map(g => '<h3>' + g.title + '</h3><ul class="sn-series">' + g.lines.map(line).join('') + '</ul>').join(''));
}

/* The season's award winners; no card before they are listed. */
function fillAwards(season) {
  const won = Honours.season(season), skipped = Honours.notAwarded(season), box = $('sn-awards');
  if (!won.length && !skipped) return;
  const awards = [...new Set(won.map(w => w.key))].map(key => {
    const mine = won.filter(w => w.key === key);
    return '<div><dt>' + mine[0].label + '</dt>' + mine.map(w => '<dd>' + winner(w) + shortTeam(w.club, season) + '</dd>').join('') + '</div>';
  }).join('');
  box.innerHTML = '<h2 id="sn-awards-h">Awards</h2>' + (skipped ? '<p class="cl-lead">Not awarded: the season was stopped.</p>'
    : '<dl class="sn-awards">' + awards + '</dl>' + oneSourceNote(won))
    + '<div class="sn-links"><a class="cl-link" href="awards.html">All winners &rarr;</a></div>';
  box.hidden = false;
}

/* The link to the season on the Transfers page, when that page has it. */
function fillMoves(season, there) {
  const box = $('sn-moves');
  if (!there || !box) return;
  box.innerHTML = cellLink(TransfersCore.url({ season }), 'Who signed whom in ' + esc(C.season(season)) + ' &rarr;');
  box.hidden = false;
}

/* Every club on the offence / defence map, game by game; the card stays away without its file. */
async function fillReplay(d) {
  const box = $('sn-replay');
  try {
    const data = await fetchJSON('data/starts/' + d.season + '.json');
    SeasonReplay.mount(box, data, { champion: d.champion, playing: d.status === 'playing', top16: d.format.top16 });
  } catch (e) {
    box.innerHTML = '';
    box.hidden = true;
  }
}

function standingsCard(d) {
  const blocks = S.standingsBlocks(d.standings);
  if (!blocks.length) return '';
  const finish = S.showFinish(blocks.flatMap(b => b.rows));
  const row = r => '<tr><td class="rk">' + esc(r.pos) + '</td><td class="l team">' + teamLink(r.code, d.season)
    + (r.penalty ? '<small>' + esc(C.count(r.penalty, 'win')) + ' taken off</small>' : '')
    + (finish ? '<small class="sn-under">' + finishHtml({ ...r, season: d.season, comp: d.comp }) + '</small>' : '') + '</td><td>' + esc(C.wl(r.w, r.l)) + '</td>'
    + (finish ? '<td class="l fin">' + finishHtml({ ...r, season: d.season, comp: d.comp }) + '</td>' : '') + '<td>' + C.signed(r.rating) + (r.rank ? '<small>' + esc(C.ordinal(r.rank)) + '</small>' : '') + '</td></tr>';
  const head = [['#'], ['Team', 1], ['W–L']].concat(finish ? [['<span class="sn-fin-h">Finish</span>', 1]] : [], [['Rating']]);
  const penalties = d.standings.RS.flatMap(g => g.rows).filter(r => r.penalty).map(r => '<p class="cl-note">' + esc(S.penaltyNote(r, teamName(r.code))) + '</p>').join('');
  const gone = d.standings.expelled;
  const expelled = gone.length ? '<p class="cl-note">Not in the table, with their records before the results were annulled: '
    + gone.map(e => textLink(e.code, d.season) + ' (' + esc(C.wl(e.w, e.l)) + ')').join(', ') + '.</p>' : '';
  /* The tables of one stage; two or more sit side by side on wide screens (seasons.html). */
  const part = list => (list.length ? '<div class="sn-blocks' + (list.length > 1 ? ' two' : '') + '">' + list.map(b => '<div>'
    + (b.title ? '<h3>' + esc(b.title) + '</h3>' : '') + table(head, b.rows.map(row).join(''), 'sn-stand' + (finish ? ' has-finish' : ''), 2)
    + '</div>').join('') + '</div>' : '');
  const title = d.status === 'playing' ? 'Standings so far' : d.status === 'stopped' ? 'Standings when it stopped' : 'Final standings';
  // the SuproLeague's and FIBA's places come from our own tie rule, not from an official table
  const whose = d.comp || isFiba(d.season) ? 'Places and records worked out from the games, ' : 'Official places and records, ';
  const stages = d.notes.some(n => n.key === 'two_stages')
    ? '<p class="cl-lead">Two group stages: 10 games, then 6 in new groups. The tables count all 16.</p>' : '';
  return card('sn-standings-h', title, '<p class="cl-lead">' + whose + (d.standings.TS.length ? 'group by group' : 'regular season')
    + (d.series.length ? '. Playoff games are not in them.' : '.') + '</p>' + stages
    + part(blocks.slice(0, d.standings.RS.length)) + part(blocks.slice(d.standings.RS.length))
    + penalties + expelled);
}

function ratingsCard(d) {
  if (!d.ratings.length) return '';
  const bars = S.ratingBars(d.ratings), far = ['title', 'final', 'ff'];
  const row = r => '<li><span class="rk">' + esc(r.rank) + '</span><span class="tm">' + teamLink(r.code, d.season)
    + '<small>' + esc(C.wl(r.w, r.l)) + (far.includes(r.finish) ? ' ' + finishHtml({ ...r, season: d.season, comp: d.comp }) : '') + '</small></span>'
    + '<span class="bar" aria-hidden="true"><i style="left:' + bars.zero + '%"></i><b class="' + r.side + '" style="left:' + r.left + '%;width:' + r.width + '%"></b></span>'
    + '<span class="val">' + C.signed(r.rating) + '</span></li>';
  return card('sn-ratings-h', 'Team ratings' + (d.status === 'playing' ? ' so far' : ''), '<p class="cl-lead">' + RATING_NOTE
    + '. The record under each team counts all its games' + (d.series.length ? ', playoffs too,' : ',') + ' as played.' + (d.comp ? ' The average team is the SuproLeague’s own.' : '') + '</p><ol class="sn-rate">' + bars.rows.map(row).join('') + '</ol>');
}

function leadersCard(d) {
  const list = S.leaderTabs(d.leaders);
  if (!list.length) return '';
  return card('sn-leaders-h', 'Stat leaders' + (d.status === 'playing' ? ' so far' : ''), '<p class="cl-lead">' + esc(S.qualification(d.min_gp, d.status)) + '</p>'
    + tabs('sn-leaders', 'sn-tab-', list, 'Statistic'));
}

/* Name and logo where there is room, the three letters on a phone. */
const shortTeam = (code, season) => ClubLinks.link(code, season, logo(code) + '<span class="sn-full">' + esc(teamName(code)) + '</span><span class="sn-code">' + esc(code) + '</span>', 'cl-link');

function leadersTable(key) {
  const d = sn.page, label = S.LEADERS.find(([k]) => k === key)[1];
  const body = d.leaders[key].map((p, i) => '<tr><td class="rk">' + (i + 1) + '</td><td class="l">' + playerLink(p) + '</td>'
    + '<td class="l">' + p.teams.map(t => shortTeam(t, d.season)).join('<br>') + '</td><td>' + esc(p.gp) + '</td><td><b>' + S.leaderValue(key, p.v) + '</b></td></tr>').join('');
  return table([['#'], ['Player', 1], ['Team', 1], ['GP'], [label]], body, 'sn-leaders', 2)
    + (key === 'impact' ? '<p class="cl-note">Impact = points added per 100 possessions compared with an average player. <a href="about.html#impact">How impact works</a>.</p>' : '')
    + (key !== 'impact' ? '<p class="cl-note">Per game.</p>' : '');
}

function bestCard(d) {
  const list = S.bestTabs(d.best_games);
  if (!list.length) return '';
  return card('sn-best-h', 'Best games' + (d.status === 'playing' ? ' so far' : ''), '<p class="cl-lead">The highest single games of the season.</p>'
    + tabs('sn-best', 'sn-btab-', list, 'Statistic'));
}

function bestTable(key) {
  const d = sn.page, label = S.BESTS.find(([k]) => k === key)[1];
  const body = d.best_games[key].map(g => '<tr><td class="l">' + playerLink(g) + '</td><td><b>' + esc(g.v) + '</b></td><td class="l">' + shortTeam(g.team, d.season) + '</td>'
    + '<td class="l">' + shortTeam(g.opp, d.season) + '</td><td class="l">' + (g.score[0] > g.score[1] ? 'W ' : 'L ') + esc(C.wl(g.score[0], g.score[1])) + '</td>'
    + '<td class="l">' + esc(C.date(g.date)) + '</td><td class="l">' + (g.replay ? cellLink(S.replayUrl(d.season, g.gamecode), 'Replay') : dash) + '</td></tr>').join('');
  return table([['Player', 1], [label], ['Team', 1], ['Against', 1], ['Result', 1], ['Date', 1], ['', 1]], body, 'sn-best', 2);
}

function leagueCard(d) {
  const tiles = S.trendTiles(d.trend, d.season).map(t => ({ value: esc(t.value), label: t.label, small: esc(t.change ? t.change + ' · ' + t.detail : t.detail) }));
  if (!tiles.length) return '';
  const now = d.status === 'playing';
  const part = now && Object.values(d.trend).some(t => t.diff != null)
    ? '<p class="cl-note">This season’s numbers come from games played so far and are compared with ' + esc(C.season(d.season - 1)) + ', counted the same way.</p>' : '';
  const shown = new Set(tiles.map(t => t.label));
  const names = [['Pace', 'pace'], ['Points a game', 'points a game'], ['Three-point share', 'the three-point share']]
    .filter(([label]) => shown.has(label)).map(n => n[1]);
  const last = names.pop();
  const listed = (names.length ? names.join(', ') + ' and ' : '') + last;
  const source = !shown.has('Pace') ? ''
    : (shown.has('Points a game') ? ' Pace and points a game are those' : ' Pace is that') + ' of the <a href="pace.html">Pace page</a>.';
  return card('sn-league-h', now ? 'The league so far' : 'The league that season', tilesHtml(tiles) + part
    + '<p class="cl-note">' + listed[0].toUpperCase() + listed.slice(1) + ': regular season '
    + (d.format.top16 ? 'and Top 16 ' : '') + 'only.' + source + '</p>'
    + '<p class="cl-note">Every season side by side: <a href="how-the-game-changed.html">How the Game Changed</a></p>'
    + '<p class="cl-note">What playing at home is worth: <a href="home-court.html">Home Court</a></p>');
}

/* The other competition of the season, where it had one. */
function twinLink(d) {
  const other = sn.index.suproleague;
  if (!other || d.season !== other.season) return '';
  const comp = d.comp ? undefined : other.comp;
  return '<p class="sn-links">' + cellLink(S.url(seasonId(d.season, comp)), 'The ' + esc(nameOfSeason(d.season, comp)) + ' season &rarr;') + '</p>';
}

/* [previous, next] season. The SuproLeague's page has no neighbours of its own: its arrows go to the EuroLeague's. */
function neighbours(d) {
  if (!d.comp) return [d.prev, d.next];
  const all = sn.index.seasons.map(r => r.season).filter(s => s >= FIRST_BOX_SEASON);   // of the two competitions' own years
  const before = all.filter(s => s < d.season), after = all.filter(s => s > d.season);
  return [before.length ? Math.max(...before) : null, after.length ? Math.min(...after) : null];
}

function showSeason(d) {
  sn.page = d;
  setHead(nameOfSeason(d.season, d.comp) + ' season', S.formatLine(d.format));
  $('sn-body').innerHTML = topRow(S.url(), 'All seasons', steps(...neighbours(d), S.url)) + twinLink(d) + heroCard(d) + storyCard(d)
    + '<p class="sn-links" id="sn-moves" hidden></p>' + annulledCard(d) + notesCard(d) + playoffsCard(d)
    + '<section class="cl-card" id="sn-awards" aria-labelledby="sn-awards-h" hidden></section>' + standingsCard(d) + ratingsCard(d)
    + '<section class="cl-card" id="sn-replay" aria-labelledby="sn-replay-h" hidden></section>' + leadersCard(d) + bestCard(d) + leagueCard(d)
    + (d.comp ? SUPRO_CREDIT : isFiba(d.season) ? fibaCredit(d.season) : '');
  bindTabs('sn-leaders', 'sn-tab-', S.leaderTabs(d.leaders).map(([k]) => k), leadersTable);
  bindTabs('sn-best', 'sn-btab-', S.bestTabs(d.best_games).map(([k]) => k), bestTable);
  if (d.comp || isFiba(d.season)) return;   // FIBA's seasons and the SuproLeague have no awards, moves or season map
  Honours.ready.then(() => fillAwards(d.season));
  Moves.has(d.season).then(there => fillMoves(d.season, there));
  fillReplay(d);
}

function showUnknownSeason() {
  setHead('Season not found', 'Every EuroLeague season since ' + C.season(firstSeason()));
  $('sn-body').innerHTML = ErrorState.html({
    title: 'We don’t have this season',
    text: 'The link may be old or mistyped, or the season has no games yet. The list has every season with games since ' + C.season(firstSeason()) + '.',
    actions: [{ label: 'See all seasons', href: S.url() }],
  });
}

/* The league rows of pace.json; null when it fails or takes over 3 s, as with the link helpers. Never rejects. */
const paceLeague = () => Promise.race([
  fetchJSON('data/current/pace.json').then(d => d.league).catch(() => null),
  new Promise(resolve => setTimeout(resolve, 3000, null)),
]);

async function init() {
  const season = S.parseQuery(location.search);
  try {
    sn.index = await fetchJSON(SN_DIR + 'index.json');
    const other = sn.index.suproleague;
    const row = season !== null && typeof season === 'object'
      ? (other && other.season === season.season && other.comp === season.comp ? other : undefined)
      : sn.index.seasons.find(r => r.season === season);
    if (season !== null && !row) showUnknownSeason();
    else {
      const [page, pace] = await Promise.all([row ? fetchJSON(SN_DIR + seasonId(row.season, row.comp) + '.json') : null,
        row && row.status === 'playing' ? paceLeague() : null, PlayerLinks.ready, ClubLinks.ready]);
      if (pace) page.trend = S.liveTrend(page.trend, season, pace);
      if (page) showSeason(page);
      else showList();
    }
  } catch (e) {
    console.error('Seasons failed to load:', e);
    $('sn-body').innerHTML = (season !== null && sn.index ? topRow(S.url(), 'All seasons') : '') + ErrorState.loadFailed();
  }
  $('sn-body').removeAttribute('aria-busy');
}

init();
