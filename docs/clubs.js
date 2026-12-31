'use strict';

/* Clubs page: the list without ?team=, one club with it, one team-season with ?team=&season=.
   Numbers, wording and links come from ClubsCore (clubs-core.js), shared page pieces from ClubUI (club-ui.js); data from build_clubs.py. */

const CL_DIR = 'data/clubs/';

const cl = { index: null, rows: [], activeOnly: false, sort: Object.assign({}, ClubsCore.DEFAULT_SORT), club: null, bestRows: null };

const C = ClubsCore;
const { $, esc, teamName, logo, card, cellLink, table, markSvg, finishHtml, SHAPES, storyList, winnerHtml, oneSourceNote, topRow, steps, tabs, bindTabs,
  tilesHtml, RATING_NOTE, focusRow } = ClubUI;
const coachLink = c => (c.name ? cellLink('coaches.html?code=' + encodeURIComponent(c.code), esc(c.name)) : 'Unknown');
const playerLink = p => PlayerLinks.link(p.name, null, { code: p.code });
const winner = w => winnerHtml(w, p => PlayerLinks.link(p.name, null, { code: p.code }, 'cl-link'));
const firstSeason = () => firstDataSeason(cl.index.seasons);
const NO_COACHES = 'FIBA\u2019s seasons name no coaches.';
const NO_PIR = 'FIBA\u2019s games have no PIR.';
const LOW_REBOUNDS = ', and their team rebounds add up the players\u2019 figures, so they are slightly low.';
const FIBA_TEAM_LIMITS = 'FIBA\u2019s games have no blocks and no PIR' + LOW_REBOUNDS;
const SUPRO_NO_PIR = 'The SuproLeague\u2019s games have no PIR.';
const SUPRO_TEAM_LIMITS = 'The SuproLeague\u2019s games have no PIR' + LOW_REBOUNDS;
const VENUES = [['all', 'All'], ['home', 'Home'], ['away', 'Away']];
/* A season of the club that only Points of the best team games can count: no team figure but the score. */
const pointsOnly = (season, why) => 'The ' + season + ' season counts only for points in the best team games: ' + why + '.';
const SIENA_GAP = 'the game logs of Ron Rowan of Siena are missing';

/* "2009-10 to 2026-27", breaking only around "to". */
const spanHtml = (f, l) => C.span(f, l).replace(/\d{4}-\d{2}/g, '<span class="cl-nb">$&</span>');

/* ── Page head ────────────────────────────────────────────────── */

function setHead({ title, sub, team, earlier }) {
  $('cl-title').textContent = title;
  $('cl-sub').textContent = sub;
  $('cl-logo').innerHTML = team ? logo(team, 48) : '';
  $('cl-logo').hidden = !team;
  $('cl-earlier').textContent = earlier || '';
  $('cl-earlier').hidden = !earlier;
  $('cl-season').hidden = true;
  document.title = title + ' — EuroLeague Analytics';
}

/* ── List ─────────────────────────────────────────────────────── */

/* The columns of the default order come first, so they are on screen on a phone. */
const COLS = [
  { col: 'name', label: 'Club' },
  { col: 'titles', label: 'Titles' },
  { col: 'finals', label: 'Finals' },
  { col: 'ff', label: 'Final Fours' },
  { col: 'w', label: 'W–L' },
  { col: 'pct', label: 'Win %' },
  { col: 'seasons', label: 'Seasons' },
  { col: 'first', label: 'First–last' },
];

function renderTable() {
  const rows = C.sortRows(C.filterRows(cl.rows, cl.activeOnly), cl.sort.col, cl.sort.dir);
  const head = COLS.map((c, i) => {
    const on = cl.sort.col === c.col;
    return '<th scope="col" class="sortable' + (i ? '' : ' l') + '"' + (on ? ' aria-sort="' + (cl.sort.dir === 'asc' ? 'ascending' : 'descending') + '"' : '')
      + '><button type="button" data-col="' + c.col + '">' + c.label + (on ? (cl.sort.dir === 'asc' ? ' ▲' : ' ▼') : '') + '</button></th>';
  }).join('');
  const body = rows.map(r => '<tr><td class="l">' + cellLink(C.url(r.code), logo(r.code, 28) + '<span>' + esc(r.name) + '</span>') + '</td>'
    + '<td>' + (r.titles || '–') + (r.earlier ? '<small>' + r.earlier + ' earlier</small>' : '') + '</td><td>' + (r.finals || '–') + '</td><td>' + (r.ff || '–') + '</td>'
    + '<td>' + C.wl(r.w, r.l) + '</td><td>' + C.pctTxt(r.pct) + '</td><td>' + r.seasons + '</td><td class="span">' + spanHtml(r.first, r.last) + '</td></tr>').join('');
  $('cl-list').innerHTML = '<div class="scroll-x"><table class="cl-table cl-list" data-sticky-cols="1"><thead><tr>' + head + '</tr></thead><tbody>' + body + '</tbody></table></div>';
}

function showList() {
  const first = firstSeason();
  $('cl-sub').textContent = 'Every EuroLeague club ' + C.since(first)
    + (cl.index.suproleague == null ? '' : ', and every club of the ' + seasonName(cl.index.suproleague, SUPRO.comp));
  const counted = cl.index.suproleague == null
    ? 'EuroLeague games only. &ldquo;Earlier&rdquo; = titles won before that, and Maccabi&rsquo;s 2001 SuproLeague title.'
    : 'EuroLeague games and the SuproLeague of ' + C.season(cl.index.suproleague) + '. &ldquo;Earlier&rdquo; = titles won before that.';
  $('cl-body').innerHTML = '<section class="cl-card" aria-labelledby="cl-list-h"><div class="cl-head"><h2 id="cl-list-h">All ' + cl.rows.length + ' clubs</h2>'
    + '<button type="button" class="cl-btn" id="cl-active" aria-pressed="false">This season&rsquo;s teams</button></div>'
    + '<div id="cl-list"></div><p class="cl-note">Numbers count from ' + C.season(first) + ', ' + counted + ' Playoff and Final Four games are part of W–L. '
    + (first < FIRST_BOX_SEASON ? FIBA_TOTALS_NOTE + ' ' : '')
    + noFinalFourNote(cl.index.suproleague != null) + '</p>'
    + '<p class="cl-note">Home games and crowds: <a href="home-court.html">Home Court</a></p></section>';
  renderTable();
  $('cl-active').addEventListener('click', e => {
    cl.activeOnly = !cl.activeOnly;
    e.currentTarget.setAttribute('aria-pressed', String(cl.activeOnly));
    $('cl-list-h').textContent = cl.activeOnly ? 'Clubs in ' + C.season(cl.index.season) : 'All ' + cl.rows.length + ' clubs';
    renderTable();
  });
  $('cl-list').addEventListener('click', e => {
    const b = e.target.closest('button[data-col]');
    if (!b) return;
    const col = b.dataset.col;
    cl.sort = { col, dir: cl.sort.col === col ? (cl.sort.dir === 'asc' ? 'desc' : 'asc') : (col === 'name' || col === 'first' ? 'asc' : 'desc') };
    renderTable();
    $('cl-list').querySelector('button[data-col="' + col + '"]').focus();
  });
}

/* ── One club ─────────────────────────────────────────────────── */

function storyCard(club) {
  if (club.story.length < 2) return '';
  const coaches = new Map(club.coaches.map(c => [c.code, c.name]));
  const deps = {
    self: club.code, escape: esc, teamName: t => TEAM_NAMES[t], coachName: c => coaches.get(c),
    playerLink: code => (club.players[code] ? PlayerLinks.link(club.players[code], PlayerNames.full(club.players[code]), { code }) : null),
  };
  return card('cl-story-h', 'The story', storyList(club.story, deps));
}

/* ── Honours ──────────────────────────────────────────────────── */

const HONOURS_SHOWN = 10;

/* The club's award winners; no card without any. */
function fillHonours(code) {
  const won = Honours.club(code), box = $('cl-honours');
  if (!won.length) return;
  const draw = all => {
    const shown = all ? won : won.slice(0, HONOURS_SHOWN);
    const body = shown.map(w => '<tr><td class="l">' + C.season(w.season) + '</td><td class="l">' + w.label + '</td><td class="l">' + winner(w) + '</td></tr>').join('');
    box.innerHTML = '<h2 id="cl-honours-h">Honours</h2><p class="cl-lead">EuroLeague awards to the club&rsquo;s players and coaches since '
      + C.season(Honours.first()) + '. <a href="awards.html">All winners</a></p>'
      + table([['Season', 1], ['Award', 1], ['Winner', 1]], body, 'cl-honours')
      + (shown.length < won.length ? '<button type="button" class="cl-btn cl-honours-all">Show all ' + won.length + '</button>' : '') + oneSourceNote(won);
  };
  draw(false);
  box.hidden = false;
  box.addEventListener('click', e => {
    if (!e.target.closest('.cl-honours-all')) return;
    draw(true);
    focusRow(box.querySelectorAll('tbody tr')[HONOURS_SHOWN]);   // the button is gone: go on from the first new row
  });
}

/* The winners of one team-season, in the facts card. */
function fillSeasonHonours(code, season) {
  const won = Honours.clubSeason(code, season), box = $('cl-awards');
  if (!won.length) return;
  const awards = [...new Set(won.map(w => w.label))].map(label => '<span><small>' + label + '</small> '
    + won.filter(w => w.label === label).map(winner).join(', ') + '</span>');
  box.innerHTML = '<dt>Awards</dt><dd>' + awards.join('') + '</dd>';
  box.hidden = false;
}

function bestCard(club) {
  const rows = C.bestRows(club);
  if (!rows.length) return '';
  const own = rows.some(r => r.comp) ? ' A SuproLeague rating is against that competition\u2019s own teams.' : '';
  return card('cl-best-h', 'Best seasons', '<p class="cl-lead">Ordered by how far the club went, then by rating. ' + RATING_NOTE + '.' + own + '</p><ol class="cl-best">'
    + rows.map(r => '<li><a href="' + esc(C.url(club.code, r.season)) + '"><span class="yr">' + C.season(r.season) + (isFiba(r.season) ? ' ' + FIBA_MARK : '') + (r.comp ? ' <span class="supro-word">' + SUPRO.name + '</span>' : '') + '</span><span class="fin">' + finishHtml(r) + '</span>'
      + '<span class="rec"><b>' + C.wl(r.w, r.l) + '</b></span><span class="rat">Rating ' + C.signed(r.rating) + (r.rank ? ', ' + C.rankText(r) : '') + '</span>'
      + (r.coaches.length ? '<span class="who"><small>Coach</small>' + esc(C.mainCoach(C.coachList(r))) + '</span>' : '')
      + (r.top ? '<span class="who"><small>Best player</small>' + esc(PlayerNames.full(r.top.name)) + '</span>' : '') + '</a></li>').join('') + '</ol>');
}

/* In place of the list on phones: a stack of names there makes rows tall while the column itself is off screen. */
function mainCoachHtml(coaches) {
  const { coach, more } = C.coachSplit(coaches);
  return '<span class="cl-coach-main">' + coachLink(coach) + ' ' + more + '</span>';
}

function seasonRow(club, r) {
  const note = C.penaltyText(r, teamName(club.code));
  const coaches = C.coachList(r), many = coaches.length > 1;
  return '<tr><td class="l">' + cellLink(C.url(club.code, r.season), C.seasonCellText(r)) + '</td><td>' + C.wl(r.w, r.l) + '</td>'
    + '<td class="l' + (note ? ' wrap' : '') + '">' + finishHtml(r) + (note ? '<small>' + esc(note) + '</small>' : '') + '</td>'
    + '<td class="l">' + C.placeText(r) + '</td><td>' + C.signed(r.rating) + (r.rank ? '<small>' + C.rankText(r) + '</small>' : '') + '</td>'
    + '<td>' + (r.po[0] + r.po[1] ? C.wl(r.po[0], r.po[1]) : '–') + '</td>'
    + '<td class="l"><div class="cl-names' + (many ? ' cl-coach-all' : '') + '">' + (coaches.map(c => '<span>' + coachLink(c) + (many ? '<small>' + C.count(c.gp, 'game') + '</small>' : '') + '</span>').join('') || '–') + '</div>'
    + (many ? mainCoachHtml(coaches) : '') + '</td>'
    + '<td class="l">' + (r.top ? playerLink(r.top) + '<small>' + r.top.pts.toFixed(1) + ' points a game</small>' : '–') + '</td></tr>';
}

const LEGEND = ['title', 'final', 'ff', 'po', 'stopped', 'expelled'];

function seasonsCard(club) {
  const chart = C.chart(club.seasons);
  const has = f => club.seasons.some(r => r.finish === f);
  const word = f => C.stageWord(f, club.seasons.filter(r => r.finish === f));
  const two = hasSuproSeason(club.seasons);
  const fourThen = club.seasons.some(r => r.season === SERIES_FINAL && !r.comp && C.FOUR.includes(r.reached));
  const legend = chart ? LEGEND.filter(has).map(f => '<li>' + markSvg(f) + word(f) + '</li>')
    .concat(has('playing') ? '<li><svg class="cl-mark" viewBox="-7 -7 14 14" aria-hidden="true"><rect x="-4" y="-5.5" width="8" height="11" rx="2" fill="var(--team)" fill-opacity=".25" stroke="var(--team)" stroke-width="1.5"/></svg>In progress</li>' : [])
    .concat(chart.bars.some(b => !b.row) ? '<li>Gap: not in the EuroLeague</li>' : []).join('') : '';
  const lead = (chart ? 'Each bar is the rating of one season. Open a season from its bar or its row. ' : '')
    + (chart && two ? 'The ' + C.season(SUPRO.season) + ' bar is the SuproLeague\u2019s, rated against its own teams. ' : '')
    + (club.best.length ? '' : RATING_NOTE + '.');
  return card('cl-seasons-h', 'Season by season', (lead ? '<p class="cl-lead">' + lead + '</p>' : '')
    + (chart ? '<div class="cl-chart" id="cl-chart"></div><ul class="cl-legend">' + legend + '</ul>' : '')
    + table([['Season', 1], ['W–L'], ['Finish', 1], ['Place', 1], ['Rating'], ['Playoffs'], ['Coach', 1], ['Best player', 1]],
      club.seasons.map(r => seasonRow(club, r)).join(''))
    + '<p class="cl-note">Place = in the regular season. Playoffs include the Final Four. Best player = the highest total PIR for the club that season.'
    + (hasFibaSeason(club.seasons) ? ' In FIBA&rsquo;s seasons' + (two ? ' and the SuproLeague' : '') + ', which have no PIR, the most points.'
      : two ? ' In the SuproLeague, which has no PIR, the most points.' : '')
    + (two ? '<span class="cl-narrow"> ' + SUPRO_KEY + '</span>' : '')
    + (fourThen ? ' ' + seasonLabel(SERIES_FINAL) + ' had no Final Four: a semifinal of that season counts as one.' : '') + '</p>');
}

/* The rating chart, drawn at the real width of its box so text keeps its size. Decoration for screen readers: the table has the same numbers and links. */
function drawChart(club) {
  const box = $('cl-chart');
  if (!box) return;
  const data = C.chart(club.seasons), W = box.clientWidth, n = data.bars.length;
  if (!W) return;
  const LEFT = 30, TOP = 26, PLOT = W < 560 ? 180 : 220, H = TOP + PLOT + 24;
  const lo = data.ticks[0], hi = data.ticks[data.ticks.length - 1];
  const y = v => TOP + (hi - v) / (hi - lo) * PLOT;
  const band = (W - LEFT) / n, bw = Math.min(24, Math.max(4, band * 0.7)), zero = y(0);
  const every = Math.ceil(52 / band);
  const grid = data.ticks.map(t => '<line x1="' + LEFT + '" x2="' + W + '" y1="' + y(t) + '" y2="' + y(t) + '" stroke="var(' + (t ? '--border' : '--border-hover') + ')"/>'
    + '<text x="' + (LEFT - 6) + '" y="' + (y(t) + 4) + '" text-anchor="end">' + (t > 0 ? '+' : t < 0 ? '−' : '') + Math.abs(t) + '</text>').join('');
  const bars = data.bars.map((b, i) => {
    const mid = LEFT + band * (i + 0.5);
    const label = i % every === 0 ? '<text x="' + Math.min(mid, W - 22) + '" y="' + (H - 6) + '" text-anchor="middle">' + C.season(b.season) + '</text>' : '';
    if (!b.row) return label;
    let bar = '';
    if (b.rating != null) {
      const end = y(b.rating), h = Math.max(Math.abs(end - zero), 1.5), r = Math.min(4, h, bw / 2), s = b.rating < 0 ? 1 : -1, x = mid - bw / 2;
      bar = '<path d="M' + x + ' ' + zero + 'v' + s * (h - r) + 'q0 ' + s * r + ' ' + r + ' ' + s * r + 'h' + (bw - 2 * r) + 'q' + r + ' 0 ' + r + ' ' + -s * r + 'V' + zero + 'Z" fill="var(--team)"'
        + (b.finish === 'playing' ? ' fill-opacity=".25" stroke="var(--team)" stroke-width="1.5"' : '') + '/>';
    }
    const m = C.mark(b.finish);
    return label + '<a href="' + esc(C.url(club.code, b.season)) + '" tabindex="-1" data-i="' + i + '"><rect class="hit" x="' + (mid - band / 2) + '" y="0" width="' + band + '" height="' + (TOP + PLOT) + '"/>'
      + bar + (m ? '<g transform="translate(' + mid + ' 11)">' + SHAPES[m] + '</g>' : '') + '</a>';
  }).join('');
  box.innerHTML = '<svg viewBox="0 0 ' + W + ' ' + H + '" height="' + H + '" aria-hidden="true">' + grid + bars + '</svg><div class="cl-tip" hidden></div>';

  const tip = box.querySelector('.cl-tip');
  box.querySelectorAll('a').forEach(a => {
    a.addEventListener('pointerenter', e => {
      if (e.pointerType === 'touch') return;
      const b = data.bars[+a.dataset.i];
      tip.innerHTML = '<b>' + seasonName(b.season, b.row.comp) + '</b>' + C.finishText(b.finish, b.row.reached, b.season, b.row.comp) + ', ' + C.wl(b.row.w, b.row.l)
        + (b.rating == null ? '' : '<br>Rating ' + C.signed(b.rating) + ', ' + C.rankText(b.row));
      tip.hidden = false;
      const mid = LEFT + band * (+a.dataset.i + 0.5), w = tip.offsetWidth;
      const right = mid + band / 2 + 6;
      tip.style.left = (right + w <= W ? right : Math.max(0, mid - band / 2 - 6 - w)) + 'px';
      tip.style.top = TOP + 'px';
    });
    a.addEventListener('pointerleave', () => { tip.hidden = true; });
  });
}

/* A list nobody is on has no tab: a club of the SuproLeague alone has no PIR. */
const leaderTabs = club => C.LEADERS.filter(([k]) => club.leaders[k].length);

function leadersCard(club) {
  if (!club.leaders.gp.length) return '';
  const note = totalsNote(club.seasons);
  return card('cl-leaders-h', 'Greatest players', '<p class="cl-lead">Totals for this club ' + C.since(firstSeason()) + '.'
    + (note ? ' ' + note : '') + '</p>' + tabs('cl-leaders', 'cl-tab-', leaderTabs(club), 'Ranked by'));
}

function leadersTable(key) {
  const club = cl.club;
  const label = C.LEADERS.find(([k]) => k === key)[1], games = key === 'gp';
  const body = C.leaderRows(club, key, cl.index).map((p, i) => '<tr><td class="rk">' + (i + 1) + '</td><td class="l">' + playerLink(p) + (p.now ? '<small>Played this season</small>' : '') + '</td>'
    + '<td><b>' + p.v.toLocaleString('en-US') + '</b></td>' + (games ? '' : '<td>' + p.gp + '</td><td>' + (p.v / (p.have?.[key] ?? p.gp)).toFixed(1) + '</td>') + '<td class="span">' + spanHtml(p.f, p.l) + '</td></tr>').join('');
  const head = [['#'], ['Player', 1], [label]].concat(games ? [] : [['Games'], ['Per game']], [['Seasons']]);
  const without = key === 'pir' ? [hasFibaSeason(club.seasons) ? NO_PIR : '', hasSuproSeason(club.seasons) ? 'SuproLeague games have no PIR.' : '']
    .filter(Boolean).join(' ') : '';
  return table(head, body, '', 2) + (without ? '<p class="cl-note">' + without + '</p>' : '');
}

function recordsCard(club) {
  const r = C.recordRows(club.records);
  let marked = false;
  const mark = g => {
    if (isFiba(g.season)) return ' ' + FIBA_MARK;
    if (!isSupro(g.season, g.gamecode)) return '';
    marked = true;
    return ' ' + SUPRO_MARK;
  };
  const game = (g, score) => {
    const ot = overtimeText(g.ot);
    const text = (score ? C.wl(g.score[0], g.score[1]) + ' ' : '') + 'vs ' + esc(teamName(g.opp)) + ', ' + C.date(g.date) + (ot ? ', ' + ot : '') + mark(g);
    return hasReplay(g.season) ? '<a class="game" href="' + esc(C.replayUrl(g)) + '">' + text + '</a>' : '<span class="game">' + text + '</span>';
  };
  const teamGames = club.records.team_games;
  // of every venue: the sentences about Replay and the SuproLeague's mark hold whichever is chosen
  const venueGames = VENUES.flatMap(([v]) => C.teamGameRows(teamGames, v)).map(x => x.game);
  venueGames.forEach(mark);
  const games = r.team.concat(r.players).map(x => x.game).concat(venueGames);
  const opens = games.every(g => hasReplay(g.season)) ? ' Each game opens in Replay.'
    : games.some(g => hasReplay(g.season)) ? ' Games from ' + seasonLabel(FIRST_PBP_SEASON) + ' on open in Replay.' : '';
  const li = (label, value, detail) => '<li><span class="what">' + label + '</span><span class="val">' + value + '</span>' + detail + '</li>';
  const team = r.team.map(x => li(x.label, x.value, '<div>' + game(x.game, x.showScore) + '</div>')).join('')
    + r.runs.map(x => li(x.label, x.value, '<div><span class="game">' + x.detail + (x.from ? mark(x.from) : '') + (x.note ? ', ' + x.note : '') + '</span></div>')).join('');
  const players = r.players.map(x => li(x.label, x.value, '<div class="who">' + playerLink(x) + '</div><div>' + game(x.game, false) + '</div>')).join('');
  const bestRows = venue => {
    const rows = C.teamGameRows(teamGames, venue).map(x => li(x.label, x.value, '<div class="cl-tg-line"><span>' + game(x.game, x.key === 'pts') + '</span>'
      + (x.more > 0 ? '<span class="more">and ' + x.more + ' more</span>' : '')
      + '<a class="all" href="' + esc(C.finderUrl(club.code, x.key, venue)) + '" aria-label="All games sorted by ' + x.label + '">All games</a></div>')).join('');
    return (venue === 'all' ? '' : '<p class="cl-note">' + NEUTRAL_NOTE + '</p>') + '<ul class="cl-rec cl-tg-list">' + rows + '</ul>';
  };
  const hasBest = C.teamGameRows(teamGames, 'all').length > 0;
  const best = hasBest ? '<div class="cl-head cl-tg-head"><h3>Best team games</h3><div class="cl-tg-venues" role="group" aria-label="Venue">'
    + VENUES.map(([v, label]) => '<button type="button" class="cl-btn" id="cl-tg-' + v + '" aria-pressed="' + (v === 'all') + '">' + label + '</button>').join('')
    + '</div></div><div id="cl-tg">' + bestRows('all') + '</div>' : '';
  cl.bestRows = hasBest ? bestRows : null;
  const note = totalsNote(club.seasons);
  // with the team games, the longer sentences about FIBA's and the SuproLeague's games say what NO_PIR says
  const limits = !hasBest ? [hasFibaSeason(club.seasons) && NO_PIR]
    : [hasFibaSeason(club.seasons) && FIBA_TEAM_LIMITS,
      // Siena has no team figures there, so nothing of it is added up
      hasSuproSeason(club.seasons) && (club.code === 'SIE' ? SUPRO_NO_PIR : SUPRO_TEAM_LIMITS),
      ...club.seasons.filter(s => s.incomplete).map(s => pointsOnly(C.season(s.season), s.incomplete)),
      ...club.seasons.filter(s => club.code === 'SIE' && s.comp === SUPRO.comp).map(s => pointsOnly(seasonName(s.season, s.comp), SIENA_GAP))];
  return card('cl-records-h', 'Club records', '<p class="cl-lead">' + ['Best single games ' + C.since(firstSeason()) + '.' + opens, note, ...limits]
    .filter(Boolean).join(' ') + '</p><div class="cl-two"><div><h3>Team</h3><ul class="cl-rec">' + team
    + '</ul></div><div><h3>Players</h3><ul class="cl-rec">' + players + '</ul></div></div>' + best
    + (marked ? '<p class="cl-note">' + SUPRO_KEY + '</p>' : '')
    + (club.seasons.some(s => s.finish === 'expelled') ? '<p class="cl-note">Player totals and player records include the games that were annulled; team records do not.</p>' : ''));
}

/* The venue buttons of the best team games: only the list is redrawn, so the pressed button keeps the focus. */
function bindBestGames() {
  if (!cl.bestRows) return;
  VENUES.forEach(([venue]) => $('cl-tg-' + venue).addEventListener('click', () => {
    VENUES.forEach(([v]) => $('cl-tg-' + v).setAttribute('aria-pressed', String(v === venue)));
    $('cl-tg').innerHTML = cl.bestRows(venue);
  }));
}

function coachesCard(club) {
  const fiba = hasFibaSeason(club.seasons);
  if (!club.coaches.length) return fiba ? card('cl-coaches-h', 'Coaches', '<p class="cl-note">' + NO_COACHES + '</p>') : '';
  // the games of FIBA's seasons are not games whose coach is unknown
  const coached = club.totals.gp - club.seasons.filter(r => isFiba(r.season)).reduce((n, r) => n + r.gp, 0);
  const body = club.coaches.map(c => '<tr><td class="l">' + coachLink(c) + '</td><td>' + c.seasons + '</td><td>' + (c.gp ? C.wl(c.w, c.l) : '–') + '</td><td>' + C.pctTxt(c.gp ? c.w / c.gp : null) + '</td>'
    + '<td class="l">' + finishHtml({ finish: c.finish, reached: c.reached, season: C.coachFinishSeason(c) }) + '</td></tr>').join('');
  return card('cl-coaches-h', 'Coaches', table([['Coach', 1], ['Seasons'], ['W–L'], ['Win %'], ['Best finish', 1]], body)
    + '<p class="cl-note">Most games first. Each game goes to the head coach the league lists for it, who was sometimes missing on the night. '
    + C.uncoachedText(coached, club.coaches) + (fiba ? ' ' + NO_COACHES : '')
    + (hasSuproSeason(club.seasons) ? ' The SuproLeague\u2019s data names no coaches.' : '') + '</p>');
}

function showClub(club) {
  const first = firstSeason(), note = totalsNote(club.seasons);
  setHead({ title: teamName(club.code), sub: C.headline(club.totals, first), team: club.code, earlier: C.earlierText(club.earlier, club.totals.titles, first) });
  const now = club.active && cl.index.current.includes(club.code);
  $('cl-body').innerHTML = topRow(C.url(), 'All clubs', now ? '<a class="cl-btn" href="team.html?team=' + encodeURIComponent(club.code) + '">This season &rarr;</a>' : '')
    + tilesHtml(C.tiles(club, first)) + (note ? '<p class="supro-note">' + note + '</p>' : '') + storyCard(club) + '<section class="cl-card" id="cl-honours" aria-labelledby="cl-honours-h" hidden></section>' + bestCard(club) + seasonsCard(club) + leadersCard(club) + recordsCard(club) + coachesCard(club);
  bindBestGames();
  bindTabs('cl-leaders', 'cl-tab-', leaderTabs(club).map(([k]) => k), leadersTable);
  drawChart(club);
  Honours.ready.then(() => fillHonours(club.code));
  let width = window.innerWidth;
  window.addEventListener('resize', () => {
    if (window.innerWidth === width) return;   // phones fire resize when the address bar hides
    width = window.innerWidth;
    drawChart(club);
  });
}

/* ── One team-season ──────────────────────────────────────────── */

const ANNULLED = 'Includes games that were later annulled.';   // the lineup and rotation files were made with them

/* Finish, coaches and playoff series, then whatever needs explaining about the season. */
function factsCard(d) {
  const r = d.row, item = (label, body) => '<div><dt>' + label + '</dt><dd>' + body + '</dd></div>';
  const list = C.coachList(r);
  const coaches = list.map(c => '<span>' + coachLink(c) + ' ' + C.wl(c.w, c.gp - c.w) + '</span>').join('');
  const series = C.seriesRows(d.season, d.series, d.games, r.comp)
    .map(x => '<span>' + cellLink(x.url, x.title) + (x.opp ? ' ' + x.score + ' vs ' + esc(teamName(x.opp)) : '') + '</span>').join('');
  const notes = C.seasonNotes(r, teamName(d.code)).concat((!r.comp && !isFiba(r.season) && C.uncoachedText(r.gp, r.coaches)) || []).map(n => '<p class="cl-lead">' + esc(n) + '</p>').join('');
  return '<section class="cl-card cl-facts" aria-label="Season summary"><dl>' + item('Finish', finishHtml(r)) + (coaches ? item(list.length > 1 ? 'Coaches' : 'Coach', coaches) : '')
    + (series ? item('Playoff series', series) : '') + '<div id="cl-awards" hidden></div></dl><p class="cl-note" id="cl-greatest" hidden></p><p class="cl-note" id="cl-local" hidden></p>' + notes + (r.rating == null ? '' : '<p class="cl-note">' + RATING_NOTE + '.</p>') + '</section>';
}

function rosterCard(d) {
  const rows = C.rosterRows(d.roster), shared = rows.some(p => p.shared), mark = '<small>season total</small>';
  const body = rows.map(p => '<tr><td class="l">' + playerLink(p) + '</td>'
    + C.ROSTER.map(([k]) => '<td>' + p[k] + (p.shared && (k === 'impact' || k === 'wins') ? mark : '') + '</td>').join('') + '</tr>').join('');
  return card('cl-roster-h', 'Roster', table([['Player', 1]].concat(C.ROSTER.map(([, label]) => [label])), body, 'cl-roster')
    + '<p class="cl-note">Averages per game, most total minutes first. Impact = points added per 100 possessions compared with an average player; wins = wins added. '
    + '<a href="about.html#impact">How impact works</a>.'
    + (hasReplay(d.season) ? '' : ' Impact and wins start in ' + C.season(FIRST_PBP_SEASON) + '.')
    + (d.roster.some(p => p.have) ? ' An average counts the games that have the figure.'
      : d.roster.some(p => p.min_gp != null) ? ' Minutes are averaged over the games that have them.' : '')
    + (shared ? ' Season total: the player also played for another club that season, and the number covers both.' : '')
    + (C.hasAnnulled(d.games) ? ' Player numbers include the games that were later annulled, as on the Careers pages.' : '') + '</p>');
}

function statsCard(d) {
  const fiba = isFiba(d.season);
  if ((d.row.comp || d.row.incomplete) && Object.values(d.stats).every(v => v.v == null)) {
    const why = d.row.incomplete ? d.row.incomplete + ', so the team figures are left out.'
      : d.code === 'SIE' ? C.SIENA_NOTE : 'The box scores are incomplete, so the team figures are left out.';
    return card('cl-stats-h', 'Team stats', '<p class="cl-note">' + esc(why) + '</p>');
  }
  const s = C.statRows(d.stats);
  const league = d.row.comp ? 'In the SuproLeague' : 'In the league';
  const side = (title, rows) => table([[title, 1], ['Value']].concat(d.row.rank == null ? [] : [[league]]),
    rows.map(r => '<tr><td class="l">' + r.label + '</td><td><b>' + r.value + '</b></td>' + (d.row.rank == null ? '' : '<td>' + r.rank + '</td>') + '</tr>').join(''), 'cl-stats');
  return card('cl-stats-h', 'Team stats', '<div class="cl-two">' + side('Offence', s.offence) + side('Defence and pace', s.defence) + '</div>'
    + '<p class="cl-note">Averages of the single games. Effective shooting counts a three as one and a half baskets; turnovers are per possession; rebounds are the share taken at that basket; '
    + 'free throws and three-pointers are attempts per shot attempted; pace is possessions per game.'
    // a club without team figures (Siena; an empty log) makes these ranks count fewer clubs than the rating's
    + ((d.row.comp || fiba) && Object.values(d.stats).some(v => v.rank != null && v.teams < d.row.teams)
      ? (fiba ? ' A club with an empty log is left out of these ranks, as its team figures are unknown.' : ' Siena is left out of these ranks, as its team figures are unknown.') : '')
    + (fiba ? ' FIBA\u2019s team rebounds and turnovers add up the players, so those credited to a team alone are missing.' : '')
    + (d.row.comp ? ' SuproLeague team rebounds and turnovers add up the players, so those credited to a team alone are missing.' : '')
    + (d.row.rank == null ? '' : ' Best = the better end for the club: fewest points allowed, for example. Pace and three-point share have no better end, so they are ranked from fastest and from most.') + '</p>');
}

function lineupsHtml(rows, note, find) {
  const player = raw => {
    const p = find(raw);
    return p ? PlayerLinks.link(p.name, PlayerNames.short(p.name), { code: p.code }) : esc(PlayerNames.short(raw));
  };
  const body = rows.map(l => '<tr><td class="l players-cell">' + l.players.map(player).join(', ') + '</td>'
    + '<td>' + l.poss + '</td><td><b>' + l.net + '</b></td><td>' + l.ortg + '</td><td>' + l.drtg + '</td><td>' + l.gp + '</td></tr>').join('');
  return '<h2 id="cl-lineups-h">Most used lineups</h2><p class="cl-lead">The five-man lineups with the most possessions together. Net = points better or worse than the opponent per 100 possessions.'
    + (note ? ' ' + note : '') + '</p>' + table([['Players', 1], ['Poss'], ['Net'], ['Scored'], ['Allowed'], ['GP']], body, 'cl-lineups')
    + '<p class="cl-note">Scored and Allowed are per 100 possessions. Garbage time is left out, and so are lineups with few possessions together.</p>';
}

function gamesCard(d) {
  const strike = (g, text) => (g.annulled ? '<s>' + text + '</s>' : text);
  const body = C.gameRows(d.games, d.season).map(g => '<tr' + (g.annulled ? ' class="void"' : '') + '><td>' + g.round + '</td><td class="l">' + g.date.replace(/ \d{4}$/, '<span class="cl-year">$&</span>') + '</td>'
    + '<td class="l opp">' + cellLink(C.url(g.opp, d.season), logo(g.opp) + '<span>' + esc(teamName(g.opp)) + '</span>') + '</td><td class="l">' + g.venue + '</td>'
    + '<td>' + strike(g, g.score) + (g.ot ? '<small>' + g.ot + '</small>' : '') + '</td><td class="l">' + strike(g, g.result) + (g.annulled ? '<small>Annulled</small>' : '') + '</td>'
    + '<td class="l">' + esc(g.phase) + '</td><td class="l">' + (g.replay ? cellLink(g.replay, 'Replay') : '–') + '</td></tr>').join('');
  return card('cl-games-h', 'Games', table([['Rd'], ['Date', 1], ['Opponent', 1], ['Where', 1], ['Score'], ['Result', 1], ['Phase', 1], ['', 1]], body, 'cl-games')
    + (d.row.finish !== 'expelled' && C.hasAnnulled(d.games)
      ? '<p class="cl-note">The league expelled three clubs during the season and annulled their games. Those are struck through and don’t count in the record, the rating or the team stats.</p>' : ''));
}

/* Extra cards: a missing or unusable file leaves its card hidden. */
async function fillLineups(d, note) {
  try {
    const [file, rotation] = await Promise.all([fetchJSON('data/lineups/' + d.season + '.json'), RotationHeatCard.season(d.season)]);
    const rows = C.lineupRows(file, d.code), team = rotation && rotation.teams && rotation.teams[d.code];
    if (!rows.length) return;
    $('cl-lineups').innerHTML = lineupsHtml(rows, note, C.playerFinder(d.roster, team && team.players));
    $('cl-lineups').hidden = false;
  } catch (e) {
    console.warn('Lineups failed to load:', e);
  }
}

/* Arrivals and departures; no card without the file, or before the first season that has them. */
function fillMoves(entry, season) {
  try {
    const html = entry && Moves.clubHtml(entry, season);
    if (!html) return;
    $('cl-moves').innerHTML = html;
    $('cl-moves').hidden = false;
  } catch (e) {
    console.warn('Moves failed to show:', e);
  }
}

/* Where the season stands on the Greatest Teams page. No line without that file or for a season that is not ranked. */
async function fillPlace(d) {
  try {
    const line = GreatestTeamsCore.placeLine(await fetchJSON('data/greatest_teams.json'), d.code, d.season);
    if (!line) return;
    $('cl-greatest').innerHTML = cellLink(line.href, esc(line.text) + ' &rarr;');
    $('cl-greatest').hidden = false;
  } catch (e) {
    console.warn('Greatest Teams failed to load:', e);
  }
}

/* The share of the season's minutes played by local players. No line without that file or without the club's row. */
async function fillLocal(d) {
  try {
    const index = await fetchJSON('data/local_players/index.json');
    const row = index.clubs.find(r => r.s === d.season && r.t === d.code);
    if (!row) return;
    const text = 'Local players: ' + LocalPlayersCore.placeText(row) + (d.season === index.open ? ' so far' : '');
    $('cl-local').innerHTML = cellLink(LocalPlayersCore.url(d.season, d.code) + '#club', esc(text) + ' &rarr;');
    $('cl-local').hidden = false;
  } catch (e) {
    console.warn('Local Players failed to load:', e);
  }
}

/* `season` is one the club played. Waits for the season's own file only; rotation and lineups fill in when they arrive. */
async function renderSeason(club, season) {
  const row = club.seasons.find(r => r.season === season);
  setHead({ title: teamName(club.code) + ' ' + seasonName(season, row.comp), sub: C.finishText(row.finish, null, season, row.comp), team: club.code });
  const d = await fetchJSON(CL_DIR + club.code + '/' + season + '.json');
  const note = C.hasAnnulled(d.games) ? ANNULLED : '';
  $('cl-sub').textContent = C.finishText(d.row.finish, d.row.reached, season, d.row.comp);
  if (SeasonLinks.url(season, d.row.comp)) {
    $('cl-season').innerHTML = SeasonLinks.link(season, 'The ' + esc(seasonName(season, d.row.comp)) + ' season, all clubs &rarr;', 'cl-season-link', d.row.comp);
    $('cl-season').hidden = false;
  }
  $('cl-body').innerHTML = topRow(C.url(club.code), teamName(club.code), steps(d.prev, d.next, s => C.url(club.code, s))) + tilesHtml(C.seasonTiles(d.row)) + factsCard(d) + rosterCard(d)
    + '<section class="cl-card" id="cl-moves" aria-labelledby="cl-moves-h" hidden></section>' + statsCard(d)
    + '<div class="stat-card cl-rot" id="cl-rotation" hidden></div><section class="cl-card" id="cl-lineups" aria-labelledby="cl-lineups-h" hidden></section>' + gamesCard(d);
  if (hasReplay(season)) {   // rotations and lineups come from the play-by-play, as replays do
    RotationHeatCard.mount($('cl-rotation'), {
      team: club.code, season, picker: false, heading: 2, note, names: new Map(d.roster.map(p => [p.code, p.name])), played: d.games.length,
    });
    fillLineups(d, note);
  }
  fillPlace(d);
  fillLocal(d);
  Moves.clubSeason(club.code, season).then(entry => fillMoves(entry, season));
  Honours.ready.then(() => fillSeasonHonours(club.code, season));
}

function showUnknownClub() {
  const since = C.since(firstSeason());
  setHead({ title: 'Club not found', sub: 'Every EuroLeague club ' + since });
  $('cl-body').innerHTML = ErrorState.html({
    title: 'We don’t have this club',
    text: 'The link may be old or mistyped. The list has every club with a EuroLeague game ' + since + '.',
    actions: [{ label: 'See all clubs', href: C.url() }],
  });
}

function showUnknownSeason(club) {
  const name = teamName(club.code);
  setHead({ title: name, sub: 'Season not found', team: club.code });
  $('cl-body').innerHTML = topRow(C.url(club.code), name) + ErrorState.html({
    title: 'We don’t have this season',
    text: 'Either ' + name + ' did not play in the EuroLeague then, or the link is mistyped. The club page lists every season it played ' + C.since(firstSeason()) + '.',
    actions: [{ label: 'See ' + name, href: C.url(club.code) }],
  });
}

async function init() {
  const { team, season } = C.parseQuery(location.search);
  try {
    cl.index = await fetchJSON(CL_DIR + 'index.json');
    cl.rows = C.listRows(cl.index.clubs, TEAM_NAMES);
    if (!team) showList();
    else if (!cl.rows.some(r => r.code === team)) showUnknownClub();
    else {
      [cl.club] = await Promise.all([fetchJSON(CL_DIR + team + '.json'), PlayerLinks.ready, SeasonLinks.ready]);
      document.querySelector('.cl-page').style.setProperty('--team', teamInk(team));
      if (season == null) showClub(cl.club);
      else if (cl.club.seasons.some(r => r.season === season)) await renderSeason(cl.club, season);
      else showUnknownSeason(cl.club);
      if (location.hash === '#cl-seasons-h' && $('cl-seasons-h')) $('cl-seasons-h').scrollIntoView();
    }
  } catch (e) {
    console.error('Clubs failed to load:', e);
    $('cl-body').innerHTML = (season != null && cl.club ? topRow(C.url(cl.club.code), teamName(cl.club.code)) : '') + ErrorState.loadFailed();
  }
  $('cl-body').removeAttribute('aria-busy');
}

init();
