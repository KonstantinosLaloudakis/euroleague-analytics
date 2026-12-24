'use strict';

/* "Is it real yet?" page. Similar starts and their sums come from StartsCore (starts-core.js), shared page pieces from ClubUI
   (club-ui.js); data from build_starts.py. */

const ST_FILE = 'data/starts/index.json';
const SHOWN = 15;
const SERIES = [['rec', 'Record'], ['net', 'Net rating']];
const HOW = '<a href="about.html#starts">How it works</a>';

const st = { data: null, start: null, all: false, width: 0 };

const C = ClubsCore;
const S = StartsCore;
const { $, esc, teamName, logo, card, table, finishHtml, focusRow } = ClubUI;

const percent = x => Math.round(100 * x) + '%';
const option = (value, text, selected) => '<option value="' + value + '"' + (value === selected ? ' selected' : '') + '>' + text + '</option>';
const range = (from, to) => Array.from({ length: to - from + 1 }, (_, i) => from + i);
const since = () => 'since ' + C.season(st.data.seasons[0]);
/* A club in a season: logo and name, linked to its page where there is one. */
const club = (team, season) => ClubLinks.link(team, season, logo(team) + '<span>' + esc(teamName(team)) + '</span>', 'cl-link');

/* What the playoff counts mean. Said once: under the first card's table, or in the pick card when there is none. */
function playoffNote() {
  const data = st.data;
  return 'Playoffs = quarterfinals or further, the play-in is not enough.'
    + (data.seasons.includes(data.stopped) ? ' ' + C.season(data.stopped) + ' was stopped early, so its teams count for games won, not for playoffs.' : '');
}

/* ── This season's starts ─────────────────────────────────────── */

/* "after 19 games", "after 18 or 19 games", "after 17 to 19 games" */
function gamesText(rows) {
  const n = [...new Set(rows.map(r => r.games))].sort((a, b) => a - b);
  return 'after ' + (n.length > 2 ? n[0] + ' to ' + n[n.length - 1] : n.join(' or ')) + ' games';
}

function nowRow(r) {
  const k = ([got, of]) => (of ? got + ' <span class="st-of">of ' + of + '</span>' : '\u2013');
  const found = '<a class="cl-link st-see" href="' + esc(S.url(r.games, r.w) + '#similar') + '" aria-label="' + esc('Similar starts to ' + teamName(r.t) + ': ' + r.n + ', show them') + '">' + r.n + '</a>';
  const then = r.pct === null ? '\u2013' : '<b>' + percent(r.pct) + '</b><small>' + Math.round(100 * r.lo) + '\u2013' + percent(r.hi) + '</small>';
  return '<tr><td class="l team">' + club(r.t, st.data.now.season) + '</td><td>' + C.wl(r.w, r.l) + '</td><td>' + found + '</td><td>' + then + '</td>'
    + '<td>' + k(r.playoffs) + '</td><td>' + k(r.ff) + '</td></tr>';
}

function nowCard() {
  const data = st.data;
  if (!data.now) return '';
  const rows = S.nowRows(data);
  const title = 'This season\u2019s starts';
  if (!rows.length) return card('st-now-h', title, '<p class="cl-lead">This season\u2019s starts appear here once teams have played three games.</p>');
  const cut = data.now.teams.some(t => t.r.length > data.last);
  return card('st-now-h', title, '<p class="cl-lead">Each team&rsquo;s record ' + gamesText(rows) + ', and what teams with a similar one did next.</p>'
    + table([['Team', 1], ['W–L'], ['Similar starts'], ['Then won'], ['Playoffs'], ['Final Four']], rows.map(nowRow).join(''), 'st-now')
    + '<p class="cl-note">Similar = the same number of games, wins within one, and at least ' + data.min_left + ' games still to play. Then won = the average share of their remaining games those teams won; '
    + 'the small range holds the middle 8 in 10 of them. ' + playoffNote()
    + (cut ? ' A team with more than ' + data.last + ' games is shown after its first ' + data.last + '.' : '') + ' ' + HOW + '</p>');
}

/* ── Pick a start ─────────────────────────────────────────────── */

function sentence(rows) {
  const { games, wins } = st.start;
  const left = 'with at least ' + st.data.min_left + ' games still to play';
  if (!rows.length) return 'No team ' + since() + ' had a start like that ' + left + '.';
  const out = S.summary(rows, st.data);
  const who = C.count(out.n, 'team') + ' ' + left + ' had a record within one win of ' + C.wl(wins, games - wins) + ' after ' + games + ' games ' + since();
  const then = out.pct === null ? who + ', too few for a percentage.'
    : who + '. They then won ' + percent(out.pct) + ' of their remaining games; the middle 8 in 10 won between ' + percent(out.lo) + ' and ' + percent(out.hi) + '.';
  const [made, of] = out.playoffs;
  return then + (of ? ' ' + made + ' of ' + of + ' reached the playoffs, ' + out.ff[0] + ' the Final Four, ' + out.titles[0] + ' won the title.' : '');
}

function listHtml(rows) {
  if (!rows.length) return '';
  const body = (st.all ? rows : rows.slice(0, SHOWN)).map(r => {
    const finish = finishHtml({ finish: r.f });
    return '<tr><td class="l">' + SeasonLinks.link(r.s, esc(C.season(r.s)), 'cl-link') + '</td><td class="l team">' + club(r.t, r.s)
      + '<small class="st-under">' + finish + '</small></td><td>' + C.wl(r.w, r.l) + '</td><td>' + C.wl(r.rw, r.rl) + '</td><td class="l fin">' + finish + '</td></tr>';
  }).join('');
  return table([['Season', 1], ['Club', 1], ['Start'], ['Rest'], ['<span class="fin">Finish</span>', 1]], body, 'st-list', 2)
    + (!st.all && rows.length > SHOWN ? '<button type="button" class="cl-btn st-all" data-all="1">Show all ' + rows.length + '</button>' : '');
}

/* Seasons that cannot be among the similar ones, whatever the wins: '' when there are none. */
function shortNote() {
  const { games } = st.start;
  const short = S.shortSeasons(st.data, games).map(C.season);
  if (!short.length) return '';
  const names = short.length < 2 ? short[0] : short.slice(0, -1).join(', ') + ' and ' + short[short.length - 1];
  return '<p class="cl-note">' + esc((short.length < 2 ? 'The season ' + names + ' was' : 'The seasons ' + names + ' were')
    + ' too short for a start of ' + C.count(games, 'game') + '.') + '</p>';
}

/* The options of both selects: every number of games, and every number of wins up to the chosen one. */
function fillPicks() {
  const { games, wins } = st.start;
  $('st-games').innerHTML = range(st.data.first, st.data.last).map(n => option(n, C.count(n, 'game'), games)).join('');
  $('st-wins').innerHTML = range(0, games).map(n => option(n, C.count(n, 'win'), wins)).join('');
}

function pickCard() {
  const unsaid = !(st.data.now && S.nowRows(st.data).length);   // no table above to explain the playoff counts
  const field = (id, label) => '<div><label for="' + id + '">' + label + '</label><select id="' + id + '"></select></div>';
  return '<section class="cl-card" id="similar" aria-labelledby="st-pick-h"><h2 id="st-pick-h">Pick a start</h2>'
    + '<div class="st-picks">' + field('st-games', 'Games') + field('st-wins', 'Wins') + '</div>'
    + '<p class="st-say" id="st-say" aria-live="polite"></p><div id="st-list"></div>'
    + '<div id="st-short"></div>'
    + '<p class="cl-note">Start = the record after that many games. Rest = the record in the games after them.'
    + (unsaid ? ' ' + playoffNote() : '') + '</p></section>';
}

function drawStart() {
  const rows = S.similar(st.data, st.start.games, st.start.wins);
  $('st-say').innerHTML = esc(sentence(rows));
  $('st-list').innerHTML = listHtml(rows);
  $('st-short').innerHTML = shortNote();
}

/* A new start: in the address too, so that what is on screen can be shared. */
function pick(games, wins) {
  st.start = { games, wins: Math.min(wins, games) };
  st.all = false;
  history.replaceState(null, '', S.url(st.start.games, st.start.wins));
  fillPicks();
  drawStart();
}

/* ── How much of a start lasts ────────────────────────────────── */

function curveCard() {
  if (!st.data.curve.length) return '';
  return card('st-curve-h', 'How much of a start lasts', '<p class="cl-lead">How much of a team&rsquo;s edge over an average record (.500), or of its net rating, '
    + 'was still there, on average, in the rest of the season, by the number of games played.</p>'
    + '<div class="st-legend" aria-hidden="true">' + SERIES.map(([k, name]) => '<span><i class="st-' + k + '"></i>' + name + '</span>').join('') + '</div>'
    + '<div id="st-plot"><svg id="st-svg" class="st-svg" role="img"></svg></div>'
    + '<p class="st-words" id="st-curve"></p>'
    + '<p class="cl-note">The shaded bands show how far each share moves when the past team-seasons are drawn again at random, 1,000 times: the middle 8 in 10. ' + HOW + '</p>');
}

/* The chart at the box's width: a grid, then for each series its band, its line and its name at the line's end. */
function drawCurve() {
  const curve = st.data.curve;
  st.width = $('st-plot').clientWidth || 860;
  const w = st.width, h = Math.round(Math.min(380, Math.max(240, w * 0.45)));
  const x0 = 40, x1 = w - 80, y0 = 8, y1 = h - 36;
  const first = curve[0].n, last = curve[curve.length - 1].n, step = (x1 - x0) / Math.max(1, last - first);
  const x = n => +(x0 + (n - first) * step).toFixed(1);
  const y = v => +(y1 - Math.min(1, Math.max(0, v)) * (y1 - y0)).toFixed(1);
  const text = (tx, ty, s, more) => '<text x="' + tx + '" y="' + ty + '"' + (more || ' text-anchor="middle"') + '>' + s + '</text>';
  const points = list => list.map(([n, v]) => x(n) + ',' + y(v)).join(' ');

  const grid = [0, 0.25, 0.5, 0.75, 1].map(v => '<line class="st-grid' + (v === 0.5 ? ' half' : '') + '" x1="' + x0 + '" y1="' + y(v) + '" x2="' + x1 + '" y2="' + y(v) + '"/>'
    + text(x0 - 6, y(v) + 4, percent(v), ' text-anchor="end"')).join('');
  const ticks = curve.filter(p => p.n === first || p.n % 5 === 0).map(p => text(x(p.n), y1 + 16, p.n)).join('');

  /* The two names stand at least a line apart, the higher line's name on top. */
  const end = curve[curve.length - 1];
  const at = { rec: y(end.rec[0]), net: y(end.net[0]) };
  const [top, low] = at.rec < at.net ? ['rec', 'net'] : ['net', 'rec'];
  const push = Math.max(0, 16 - (at[low] - at[top])) / 2;
  const labelAt = { [top]: at[top] - push, [low]: at[low] + push };

  const series = SERIES.map(([k, name]) => '<g class="st-' + k + '">'
    + '<polygon class="st-band" points="' + points(curve.map(p => [p.n, p[k][2]]).concat(curve.map(p => [p.n, p[k][1]]).reverse())) + '"/>'
    + '<polyline class="st-line" points="' + points(curve.map(p => [p.n, p[k][0]])) + '"/>'
    + '<circle class="st-dot" cx="' + x(end.n) + '" cy="' + at[k] + '" r="4"/>'
    + text(x1 + 9, +(labelAt[k] + 4).toFixed(1), name, ' class="st-end"') + '</g>').join('');

  const tip = (p, k) => percent(p[k][0]) + ' (' + Math.round(100 * p[k][1]) + '\u2013' + percent(p[k][2]) + ')';
  const hits = curve.map(p => '<rect class="st-hit" x="' + (x(p.n) - step / 2).toFixed(1) + '" y="' + y0 + '" width="' + step.toFixed(1) + '" height="' + (y1 - y0) + '">'
    + '<title>After ' + C.count(p.n, 'game') + ': record ' + tip(p, 'rec') + ', net rating ' + tip(p, 'net') + '</title></rect>').join('');

  const svg = $('st-svg');
  svg.setAttribute('viewBox', '0 0 ' + w + ' ' + h);
  svg.setAttribute('height', h);
  svg.setAttribute('aria-label', 'Share of a team\u2019s edge that lasts, record and net rating, after ' + first + ' to ' + last + ' games');
  svg.innerHTML = grid + ticks + text((x0 + x1) / 2, h - 4, 'Games played') + series + hits;
}

/* ── The page ─────────────────────────────────────────────────── */

function bind() {
  $('st-games').addEventListener('change', () => pick(+$('st-games').value, st.start.wins));
  $('st-wins').addEventListener('change', () => pick(st.start.games, +$('st-wins').value));
  $('st-list').addEventListener('click', e => {
    if (!e.target.closest('button[data-all]')) return;
    st.all = true;
    drawStart();
    focusRow($('st-list').querySelectorAll('tbody tr')[SHOWN]);   // the button is gone: go on from the first new row
  });
  if ($('st-plot') && typeof ResizeObserver !== 'undefined') {
    new ResizeObserver(() => {
      const w = $('st-plot').clientWidth;
      if (w && w !== st.width) drawCurve();
    }).observe($('st-plot'));
  }
}

async function init() {
  try {
    [st.data] = await Promise.all([fetchJSON(ST_FILE), ClubLinks.ready, SeasonLinks.ready]);
    st.start = S.parseQuery(location.search, st.data);
    $('st-since').textContent = ', ' + since();
    $('st-body').innerHTML = nowCard() + pickCard() + curveCard();
    fillPicks();
    drawStart();
    if (st.data.curve.length) {
      $('st-curve').innerHTML = esc(S.curveText(st.data));
      drawCurve();
    }
    bind();
    if (location.hash === '#similar') $('similar').scrollIntoView({ block: 'start', behavior: 'instant' });   // the card was not there when the page opened
  } catch (e) {
    console.error('Is It Real Yet? failed to load:', e);
    $('st-body').innerHTML = ErrorState.loadFailed();
  }
  $('st-body').removeAttribute('aria-busy');
}

init();
