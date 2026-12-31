'use strict';

/* "How Possessions Start" page. Rows and sentences come from PossessionStartsCore (possession-starts-core.js), shared page pieces
   from ClubUI (club-ui.js), the chart from LineChart (line-chart.js); data from build_possession_starts.py. */

const PS_DIR = 'data/possession_starts/';
const LINES = PossessionStartsCore.STARTS.filter(k => k !== 'other');

/* files = season -> its file, null when it did not load. team = the one asked for, kept over seasons it did not play. */
const ps = { data: null, season: null, team: null, files: new Map(), pending: new Map(), width: 0 };

const C = ClubsCore;
const P = PossessionStartsCore;
const { $, esc, teamName, logo, card, table } = ClubUI;
const N = P.NAMES;

const option = (value, text, selected) => '<option value="' + esc(value) + '"' + (value === selected ? ' selected' : '') + '>' + esc(text) + '</option>';
const seasonText = s => C.season(s) + (ps.data.open && s === ps.data.season ? ' so far' : '');
const note = text => '<p class="cl-note">' + text + '</p>';
const line = text => (text ? '<p class="ps-line-under">' + esc(text) + '</p>' : '');
const state = text => '<p class="ps-state">' + text + '</p>';

/* The season whose teams are shown: there is no team table for all seasons together. */
const teamSeason = () => (ps.season === 'all' ? ps.data.season : ps.season);
const latestSaid = () => (ps.season === 'all' ? state('Team tables show one season at a time.') : '');
const waiting = season => state(ps.files.get(season) === null ? 'This season couldn\u2019t be loaded.' : 'Loading\u2026');

/* ── Marks ────────────────────────────────────────────────────── */

const SHAPES = {   // drawn around 0,0 in a 14 x 14 box
  steal: '<circle r="5.5"/>',
  turnover: '<path d="M-5-5H5V5H-5Z"/>',
  rebound: '<path d="M0-6 6.3 5H-6.3Z"/>',
  score: '<path d="M0-6.5 6.5 0 0 6.5-6.5 0Z"/>',
  timeout: '<path d="M-2-6H2V-2H6V2H2V6H-2V2H-6V-2H-2Z"/>',
  other: '<path d="M-6-1.5H6V1.5H-6Z"/>',
};
const mark = k => '<svg class="ps-mark ps-' + k + '" viewBox="-7 -7 14 14" aria-hidden="true">' + SHAPES[k] + '</svg>';
const startHtml = k => '<span class="ps-start">' + mark(k) + '<span>' + esc(N[k].row) + '</span></span>';
/* A start and its numbers. On phones the name has a row of its own (ps-sub) and the first column is hidden. */
const startRow = (k, cells) => '<tr class="ps-sub"><td class="l" colspan="' + (cells.split('<td').length - 1) + '">' + startHtml(k) + '</td></tr>'
  + '<tr><td class="l ps-first">' + startHtml(k) + '</td>' + cells + '</tr>';

/* ── What a start is worth ────────────────────────────────────── */

function drawWorth() {
  const all = ps.season === 'all', file = all ? ps.data.all : ps.files.get(ps.season);
  const title = '<h3>' + esc(all ? 'All seasons' : seasonText(ps.season)) + '</h3>';
  if (!file) {
    $('ps-worth').innerHTML = title + waiting(ps.season);
    return;
  }
  const rows = P.worthRows(file.league);
  const body = rows.filter(r => r.k !== 'other').map(r => startRow(r.k, '<td>' + P.percent(r.share) + '</td><td><b>' + P.points(r.ppp) + '</b></td><td>'
    + (r.sec === null ? '\u2013' : r.sec) + '</td><td>' + P.points(r.x) + '</td><td>' + r.n.toLocaleString('en-US') + '</td>')).join('');
  const head = [['Start', 1], ['How often'], ['Points per possession'], ['Seconds to first shot'], ['Shot value'], ['Possessions']];
  $('ps-worth').innerHTML = title + '<p class="ps-say">' + esc(P.lead(rows)) + '</p>'
    + table(head, body, 'ps-worth')
    + line(P.secondText(file.second, rows)) + line(P.otherText(rows))
    + note('Seconds = game clock from the start to the first shot; half were quicker, half slower. Shot value = the points an average shooter would score per shot from that spot.'
      + (file.timed === false ? esc(' ' + C.season(ps.season) + ' has no running game clock, so no seconds.') : ''));
}

/* ── Through the years ────────────────────────────────────────── */

/* From just under the lowest line, in tenths of a point. */
function pointsAxis(values) {
  if (!values.length) return { min: 1, gap: 0.1, marks: 1 };
  const low = Math.floor((Math.min(...values) - 0.02) * 10) / 10, high = Math.ceil((Math.max(...values) + 0.02) * 10) / 10;
  const gap = high - low > 0.65 ? 0.2 : 0.1;
  return { min: low, gap, marks: Math.max(1, Math.ceil((high - low) / gap - 1e-9)) };
}

function drawYears() {
  const { seasons, values } = P.yearLines(ps.data);
  const series = LINES.map(k => ({ cls: 'ps-' + k, name: N[k].short, values: values[k],
    mark: (x, y) => '<g class="ps-shape ps-' + k + '" transform="translate(' + x + ' ' + y + ')">' + SHAPES[k] + '</g>' }));
  ps.width = LineChart.draw($('ps-plot'), $('ps-svg'), { seasons, series, prefix: 'ps', season: C.season, title: seasonText, axis: pointsAxis,
    format: v => v.toFixed(1),
    label: 'Points per possession after each kind of start, season by season from ' + C.season(seasons[0]) + ' to ' + C.season(seasons[seasons.length - 1]),
    tip: i => series.map(s => s.name.toLowerCase() + ' ' + P.points(s.values[i])).join(', ') });
}

/* ── Where the margin comes from ──────────────────────────────── */

/* Long column heads may break in two on a narrow phone. */
const HEADS = { turnover: 'Turn&shy;over', rebound: 'Re&shy;bound', timeout: 'Time&shy;out' };
const marginCell = x => '<td>' + C.signed(x) + '</td>';

function drawMargin() {
  const season = teamSeason(), file = ps.files.get(season);
  const title = latestSaid() + '<h3>' + esc(seasonText(season)) + '</h3>';
  if (!file) {
    $('ps-margin').innerHTML = title + waiting(season);
    return;
  }
  const rows = P.marginRows(file.teams);
  const body = rows.map(r => '<tr><td class="l team">' + ClubLinks.link(r.t, season, logo(r.t) + '<span class="ps-name">' + esc(teamName(r.t)) + '</span><span class="ps-code">'
    + esc(r.t) + '</span>', 'cl-link') + '</td><td class="total">' + C.signed(r.total) + '</td>' + P.STARTS.map(k => marginCell(r.parts[k])).join('') + '</tr>').join('');
  const head = [['Team', 1], ['Total']].concat(P.STARTS.map(k => [mark(k) + ' ' + (HEADS[k] || esc(N[k].short))]));
  $('ps-margin').innerHTML = title + '<p class="ps-say">' + esc(P.marginText(rows, teamName)) + '</p>' + table(head, body, 'ps-margin')
    + note('Points a game for minus points against. A column is the team\u2019s points after that kind of start minus its opponents\u2019 points after theirs: Rebound = after a defensive rebound, Opp. score = after the opponent scores. Every possession counts here, late and garbage time too. The total is worked out before rounding, so the rounded parts may miss it by 0.1 or 0.2. '
      + 'A good defence shows up here too, because the misses it forces and rebounds start its own possessions.');
}

/* ── One team ─────────────────────────────────────────────────── */

const cell = v => '<td><b>' + P.points(v.ppp) + '</b><small>' + P.percent(v.share) + ' \u00b7 ' + v.n.toLocaleString('en-US') + '</small></td>';

function drawTeam() {
  const season = teamSeason(), file = ps.files.get(season);
  const title = latestSaid() + '<h3>' + esc(seasonText(season)) + '</h3>';
  if (!file) {
    $('ps-team').innerHTML = '';
    $('ps-rows').innerHTML = title + waiting(season);
    return;
  }
  const teams = Object.keys(file.teams), top = P.marginRows(file.teams)[0];
  const team = teams.includes(ps.team) ? ps.team : top ? top.t : teams[0];
  $('ps-team').innerHTML = teams.sort((a, b) => teamName(a).localeCompare(teamName(b))).map(t => option(t, teamName(t), team)).join('');
  const body = P.teamRows(file, team).map(r => startRow(r.k, cell(r.team) + cell(r.opp) + cell(r.league))).join('');
  $('ps-rows').innerHTML = title + table([['Start', 1], [esc(teamName(team))], ['Opponents'], ['League']], body, 'ps-rows');
}

/* ── Long rebounds ────────────────────────────────────────────── */

const ZONES = [['rim', 'At the rim'], ['mid', 'Mid-range'], ['three', 'A three']];

function drawMisses() {
  const { seasons, zones } = P.missSums(ps.data);
  const span = seasons.length ? 'All seasons with a running game clock, ' + C.season(seasons[0]) + ' to ' + seasonText(seasons[seasons.length - 1]) + '.' : '';
  const body = ZONES.filter(([z]) => zones[z]).map(([z, name]) => {
    const v = zones[z];
    return '<tr><td class="l">' + name + '</td><td><b>' + P.percent(v.quick) + '</b></td><td>' + P.points(v.n ? v.pts / v.n : null) + '</td><td>' + v.n.toLocaleString('en-US') + '</td></tr>';
  }).join('');
  $('ps-misses').innerHTML = '<p class="ps-say">' + esc(P.missText(zones)) + '</p>'
    + (body ? table([['Missed shot', 1], ['First shot within 8 seconds'], ['Points per possession'], ['Possessions']], body, 'ps-miss') : '')
    + note(esc('Possessions that start with a defensive rebound, by where the missed shot was taken. ' + span));
}

/* ── Notes ────────────────────────────────────────────────────── */

function notesHtml() {
  const first = ps.data.seasons[0].s, timed = P.missSums(ps.data).seasons[0];
  const paragraphs = [
    'A possession is one team&rsquo;s turn with the ball; an offensive rebound keeps it going. Points per possession are what the team that got the ball scored.',
    'A steal start follows a turnover where the ball was stolen. Another turnover is one without a steal, such as an offensive foul or a ball out of bounds. '
      + 'A defensive rebound can follow a missed free throw. A possession after a team&rsquo;s own timeout counts as a timeout start, whatever came before.',
    'The start tables leave out garbage time, the last 24 seconds of a period, the last 2 minutes of the 4th quarter and overtime. '
      + 'All games with play-by-play count, playoffs included, except the annulled games of 2021-22.',
    timed > first ? esc(C.season(first) + ' to ' + C.season(timed - 1) + ', and a few later games, have no running game clock, so no seconds.') : '',
    'These possessions are counted from the play-by-play. The <a href="pace.html">Pace</a> page estimates them from box scores, so the two differ a little.',
    esc(P.stabilityText(ps.data.stability)),
    'What a team&rsquo;s fifth foul of a quarter changes is on <a href="the-bonus.html">The Bonus</a>.',
    '<a href="about.html#possession-starts">How it works</a>',
  ];
  return '<div class="ps-notes">' + paragraphs.filter(Boolean).map(p => '<p>' + p + '</p>').join('') + '</div>';
}

/* ── The page ─────────────────────────────────────────────────── */

function skeleton() {
  const pick = (id, label) => '<div class="ps-pick"><label for="' + id + '">' + label + '</label><select id="' + id + '"></select></div>';
  const lead = text => '<p class="cl-lead">' + text + '</p>';
  return pick('ps-season', 'Season')
    + card('ps-worth-h', 'What a start is worth', '<div id="ps-worth" aria-live="polite"></div>')
    + card('ps-years-h', 'Through the years', lead('Points per possession after each kind of start, season by season. The timeout line jumps around: it has the fewest possessions, only 400 to 800 a season up to 2014-15.')
      + '<div id="ps-legend" class="ps-legend" aria-hidden="true"></div><div id="ps-plot"><svg id="ps-svg" class="ps-svg" role="img"></svg></div>')
    + card('ps-margin-h', 'Where the margin comes from', '<div id="ps-margin"></div>')
    + card('ps-one-h', 'One team', lead('In each cell: points per possession, then how often that start comes and the number of possessions. Opponents = the possessions of the teams it played. '
      + 'A dash: under 20 possessions.') + pick('ps-team', 'Team') + '<div id="ps-rows" aria-live="polite"></div>')
    + card('ps-miss-h', 'Do long rebounds start fast breaks?', '<div id="ps-misses"></div>')
    + card('ps-notes-h', 'Notes', '<div id="ps-notes"></div>');
}

/* Fetches a season, never twice at once; a failure is remembered as null until the season is picked again. */
function load(season) {
  if (ps.files.has(season)) return Promise.resolve();
  if (!ps.pending.has(season)) {
    ps.pending.set(season, fetchJSON(PS_DIR + season + '.json').then(file => file, e => {
      console.error('How Possessions Start: season ' + season + ' failed to load:', e);
      return null;
    }).then(file => {
      ps.files.set(season, file);
      ps.pending.delete(season);
    }));
  }
  return ps.pending.get(season);
}

/* The choice goes in the address too, so that what is on screen can be shared. */
const remember = () => history.replaceState(null, '', P.url(ps.season, ps.team, ps.data));

function drawSeason() {
  drawWorth();
  drawMargin();
  drawTeam();
}

async function pickSeason(season) {
  ps.season = season;
  const wanted = teamSeason();
  if (ps.files.get(wanted) === null) ps.files.delete(wanted);   // try a failed one again
  remember();
  drawSeason();
  if (ps.files.has(wanted)) return;
  await load(wanted);
  if (ps.season === season) drawSeason();   // unless another season was picked meanwhile
}

function pickTeam(team) {
  ps.team = team;
  remember();
  drawTeam();
}

function bind() {
  $('ps-season').addEventListener('change', () => pickSeason($('ps-season').value === 'all' ? 'all' : +$('ps-season').value));
  $('ps-team').addEventListener('change', () => pickTeam($('ps-team').value));
  if (typeof ResizeObserver === 'undefined') return;
  new ResizeObserver(() => {
    const w = $('ps-plot').clientWidth;
    if (w && w !== ps.width) drawYears();
  }).observe($('ps-plot'));
}

async function init() {
  try {
    [ps.data] = await Promise.all([fetchJSON(PS_DIR + 'index.json'), ClubLinks.ready]);
    const start = P.parseQuery(location.search, ps.data);
    ps.season = start.season;
    ps.team = start.team;
    await load(teamSeason());
    $('ps-body').innerHTML = skeleton();
    $('ps-season').innerHTML = [['all', 'All seasons']].concat(ps.data.seasons.slice().reverse().map(r => [String(r.s), seasonText(r.s)]))
      .map(([value, text]) => option(value, text, String(ps.season))).join('');
    $('ps-legend').innerHTML = LINES.map(k => '<span>' + mark(k) + esc(N[k].short) + '</span>').join('');
    drawYears();
    drawSeason();
    drawMisses();
    $('ps-notes').innerHTML = notesHtml();
    bind();
  } catch (e) {
    console.error('How Possessions Start failed to load:', e);
    $('ps-body').innerHTML = ErrorState.loadFailed();
  }
  $('ps-body').removeAttribute('aria-busy');
}

init();
