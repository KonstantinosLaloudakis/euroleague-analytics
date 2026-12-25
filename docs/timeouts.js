'use strict';

/* Timeouts page: wiring only. Numbers and sorting come from TimeoutsCore (timeouts-core.js). */

const TO_DIR = 'data/timeouts/';
const TO_MIN_RUNS_ALL = 40;
const TO_MIN_RUNS_SEASON = 8;

const to = {
  index: null,
  files: {},        // season -> Promise of the file
  coachSeason: 'all',
  sort: { col: 'edge', dir: 'desc' },
  showAll: false,
  token: 0,         // verdict requests
  atoToken: 0,
  iceToken: 0,
  coachToken: 0,    // coaches requests
};

const $ = id => document.getElementById(id);
const esc = s => PlayerNames.escape(s);
const fmtInt = n => n.toLocaleString('en-GB');
const fmtPct = x => (x == null ? '–' : (x * 100).toFixed(1) + '%');
const fmtNet = x => (x == null ? '–' : (x > 0 ? '+' : x < 0 ? '−' : '') + Math.abs(x).toFixed(2));

function loadSeason(s) {
  if (!to.files[s]) to.files[s] = fetchJSON(TO_DIR + s + '.json').catch(e => { delete to.files[s]; throw e; });
  return to.files[s];
}

/* ── Verdict card ─────────────────────────────────────────────── */

function barRow(cells, valueOf, fmt, lo, hi) {
  const span = hi - lo || 1;
  return ['to', 'no'].map(side => {
    const v = valueOf(cells[side]);
    if (v == null) {
      return '<div class="to-bar"><div class="to-track"></div><span class="to-val none">n/a</span></div>';
    }
    const left = (Math.min(v, 0) - lo) / span * 100;
    const width = Math.abs(v) / span * 100;
    return '<div class="to-bar"><div class="to-track"><i class="to-fill ' + side + '" style="left:' + left.toFixed(2)
      + '%;width:' + width.toFixed(2) + '%"></i></div><span class="to-val">' + fmt(v) + '</span></div>';
  }).join('');
}

function metricBlock(title, rows, valueOf, fmt, lo, hi) {
  return '<div class="to-metric"><h3>' + title + '</h3>' + rows.map(r => {
    return '<div class="to-bucket"><div class="to-blabel">' + esc(r.label) + '<small>n = '
      + fmtInt(r.cells.to.n) + ' timeout · ' + fmtInt(r.cells.no.n) + ' none</small></div>'
      + '<div class="to-bars">' + barRow(r.cells, valueOf, fmt, lo, hi) + '</div></div>';
  }).join('') + '</div>';
}

function renderVerdict(league) {
  const v = TimeoutsCore.verdict(league);
  const rows = [{ label: 'All runs of 8+', cells: v.all }]
    .concat(v.buckets.map(b => ({ label: b.key === '14+' ? '14+ run' : b.key + ' run', cells: b })));
  const nets = rows.flatMap(r => [r.cells.to.net, r.cells.no.net]).filter(x => x != null);
  const netLo = Math.min(0, ...nets), netHi = Math.max(0, ...nets);
  const stops = rows.flatMap(r => [r.cells.to.stop, r.cells.no.stop]).filter(x => x != null);
  const stopHi = Math.max(0.8, ...stops);
  $('to-verdict').innerHTML = '<p class="to-sentence">' + esc(TimeoutsCore.sentence(v.all)) + '</p>'
    + '<div class="to-legend"><span><i class="to-sw-to"></i>Timeout</span><span><i class="to-sw-no"></i>No timeout</span></div>'
    + metricBlock('Scored next', rows, c => c.stop, fmtPct, 0, stopHi)
    + metricBlock('Net points, next 2 min', rows, c => c.net, fmtNet, netLo, netHi)
    + '<p class="to-why">Runs often end by themselves, because the trailing team usually scores next anyway. So a timeout is judged against'
    + ' the same situation without one (same run size), never against &ldquo;did the run stop&rdquo;. Net points are the trailing'
    + ' team&rsquo;s points minus the runner&rsquo;s over the next 2 minutes.</p>'
    + '<p class="to-note">Decision points: the moment a run reaches 8+ points, counted after the free throws of that trip (an and-one, say). A timeout counts when the trailing team calls it before the ball is live again; one called after it has used a possession counts as no timeout. Excludes the last 2 minutes of a period, the last 3 minutes of the 4th quarter, overtime and garbage time.</p>';
}

async function showVerdict(season) {
  const my = ++to.token;
  try {
    const league = season === 'all' ? to.index.league_all : (await loadSeason(season)).league;
    if (my !== to.token) return;
    renderVerdict(league);
  } catch (e) {
    if (my === to.token) $('to-verdict').innerHTML = ErrorState.loadFailed();
  }
}

/* ── After-timeout card ───────────────────────────────────────── */

const fmtPpp = x => (x == null ? '–' : x.toFixed(2));

function renderAto(ato) {
  const s = TimeoutsCore.atoSummary(ato);
  const rows = [
    { key: 'ato', label: 'After timeout', c: s.ato },
    { key: 'dead', label: 'Other dead-ball', c: s.dead },
    { key: 'live', label: 'Live-ball', c: s.live },
  ];
  const hi = Math.max(1.5, ...rows.map(r => r.c.ppp || 0));
  const bars = rows.map(r => {
    const bar = r.c.ppp == null
      ? '<div class="to-bar"><div class="to-track"></div><span class="to-val none">n/a</span></div>'
      : '<div class="to-bar"><div class="to-track"><i class="to-fill ' + r.key + '" style="left:0;width:' + (r.c.ppp / hi * 100).toFixed(2)
        + '%"></i></div><span class="to-val">' + fmtPpp(r.c.ppp) + '</span></div>';
    return '<div class="to-bucket"><div class="to-blabel">' + r.label + '<small>n = ' + fmtInt(r.c.n) + '</small></div>'
      + '<div class="to-bars">' + bar + '</div></div>';
  }).join('');
  $('to-ato').innerHTML = '<p class="to-sentence">' + esc(TimeoutsCore.atoSentence(s)) + '</p>'
    + '<div class="to-metric"><h3>Points per possession</h3>' + bars + '</div>'
    + '<p class="to-why">Live-ball possessions (after a defensive rebound or a steal) are shown separately because fast breaks'
    + ' score more. The fair comparison for a play drawn up in a timeout is another dead-ball possession, such as one after a made basket, a made last free throw or a turnover without a steal.</p>'
    + '<p class="to-note">A possession counts if it is not in garbage time, has more than 24 seconds left in the period, and is not in the last 2 minutes of the 4th quarter or in overtime. After timeout = the team that called the timeout, in the possession that follows. <a href="possession-starts.html">How Possessions Start</a> compares every kind of start.</p>';
}

async function showAto(season) {
  const my = ++to.atoToken;
  try {
    const ato = season === 'all' ? to.index.ato_all : (await loadSeason(season)).ato;
    if (my !== to.atoToken) return;
    renderAto(ato);
  } catch (e) {
    if (my === to.atoToken) $('to-ato').innerHTML = ErrorState.loadFailed();
  }
}

/* ── Icing card ───────────────────────────────────────────────── */

function iceBar(cls, v, text) {
  return v == null ? '<div class="to-track"></div><span class="to-val wide none">n/a</span>'
    : '<div class="to-track"><i class="to-fill ' + cls + '" style="left:0;width:' + (v * 100).toFixed(2)
      + '%"></i></div><span class="to-val wide">' + text + '</span>';
}

function iceGroup(title, g) {
  const row = (label, cls, c) => '<div class="to-bucket"><div class="to-blabel">' + label + '<small>n = ' + fmtInt(c.n) + '</small></div>'
    + '<div class="to-bars">'
    + '<div class="to-bar"><span class="to-tag">Made</span>' + iceBar(cls, c.pct, fmtPct(c.pct)) + '</div>'
    + '<div class="to-bar"><span class="to-tag">Expected</span>' + iceBar(cls + ' exp', c.exp, fmtPct(c.exp)) + '</div>'
    + '<div class="to-gap">' + (c.gap == null ? 'no data' : 'Gap ' + TimeoutsCore.gapTxt(c.gap) + ' points') + '</div></div></div>';
  return '<div class="to-metric"><h3>' + title + '</h3>' + row('Iced', 'ato', g.iced) + row('Not iced', 'dead', g.not) + '</div>';
}

function renderIce(ice) {
  const s = TimeoutsCore.iceSummary(ice);
  $('to-ice').innerHTML = '<p class="to-sentence">' + esc(TimeoutsCore.iceSentence(s)) + '</p>'
    + '<div class="to-legend"><span><i class="to-sw-to"></i>Iced</span><span><i class="to-sw-no"></i>Not iced</span></div>'
    + iceGroup('Whole game', s.all) + iceGroup('Last 2 minutes', s.late)
    + '<p class="to-why">Iced = the other team called a timeout just before the first free throw of a trip. Each shooter is judged against their own'
    + ' rate in that season on their other first free throws of a trip (shrunk toward the league first-free-throw rate with a weight of 20), so good and poor shooters are not mixed up.'
    + ' Gap = made minus expected, in percentage points; the paler bar is the expected rate.</p>'
    + '<p class="to-note">Only the first free throw of a trip is judged. Last 2 minutes = the last 2 minutes of the 4th quarter and overtime. Garbage time is excluded.</p>';
}

async function showIce(season) {
  const my = ++to.iceToken;
  try {
    const ice = season === 'all' ? to.index.ice_all : (await loadSeason(season)).ice;
    if (my !== to.iceToken) return;
    renderIce(ice);
  } catch (e) {
    if (my === to.iceToken) $('to-ice').innerHTML = ErrorState.loadFailed();
  }
}

/* ── Coaches card ─────────────────────────────────────────────── */

const COLS = [
  { col: 'name', label: 'Coach', cls: 'l', asc: 'asc' },
  { col: 'games', label: 'Games' },
  { col: 'runs', label: 'Runs faced' },
  { col: 'calledPct', label: 'Called timeout' },
  { col: 'trigger', label: 'Avg run when called' },
  { col: 'stopPct', label: 'Scored next after timeout' },
  { col: 'edge', label: 'Timeout edge' },
  { col: 'atoPpp', label: 'After-timeout pts/poss' },
  { col: 'atoEdge', label: 'ATO edge' },
];

function coachCell(r) {
  const logos = '<span class="to-logos">' + r.teams.map(t => TeamLogos.html(t, { size: 22 })).join('') + '</span>';
  // A league code opens the coach page (keys with other characters come from older data files).
  const link = /^[A-Z0-9]+$/.test(r.key || '');
  const name = link ? '<a class="to-coach-link" href="coaches.html?code=' + encodeURIComponent(r.key) + '">' + esc(r.name) + '</a>'
    : r.key ? '<b>' + esc(r.name) + '</b>' : '<span class="nr">' + esc(r.name) + '</span><small>' + esc(r.teams.join(', ')) + '</small>';
  return '<div class="to-coach">' + logos + '<span>' + name + '</span></div>';
}

function renderCoaches(season) {
  const rows = season === 'all' ? to.index.coaches : season.rows;
  const c = to.index.constants;
  const min = season === 'all' ? TO_MIN_RUNS_ALL : TO_MIN_RUNS_SEASON;
  const dead = season === 'all' ? to.index.ato_all.dead : (season.ato && season.ato.dead) || [0, 0];
  const atoOpts = { leagueDeadPpp: dead[0] ? dead[1] / dead[0] : 0, atoPriorK: c.ato_prior_k, deadPrior: c.dead_prior };
  const all = TimeoutsCore.coachRows(rows, to.index.league_all, c.prior_k, c.no_prior_k, atoOpts);
  const shown = TimeoutsCore.sortRows(TimeoutsCore.filterRows(all, min, to.showAll), to.sort.col, to.sort.dir);
  const hidden = all.length - TimeoutsCore.filterRows(all, min, false).length;
  if (!shown.length) {
    $('to-coaches').innerHTML = '<div class="to-empty">No coaches with ' + min + '+ runs faced. Use &ldquo;Show all&rdquo; to list everyone.</div>';
    return;
  }
  const head = COLS.map(c => {
    const active = to.sort.col === c.col;
    const aria = active ? ' aria-sort="' + (to.sort.dir === 'asc' ? 'ascending' : 'descending') + '"' : '';
    const arrow = active ? (to.sort.dir === 'asc' ? ' ▲' : ' ▼') : '';
    return '<th class="' + (c.cls || '') + '"' + aria + '><button type="button" data-col="' + c.col + '">' + c.label + arrow + '</button></th>';
  }).join('');
  const body = shown.map(r => {
    const cls = r.edge == null ? '' : r.edge > 0 ? ' to-pos' : r.edge < 0 ? ' to-neg' : '';
    const atoCls = r.atoEdge == null ? '' : r.atoEdge > 0 ? 'to-pos' : r.atoEdge < 0 ? 'to-neg' : '';
    return '<tr><td class="l">' + coachCell(r) + '</td><td>' + r.games + '</td><td>' + r.runs + '</td>'
      + '<td>' + (r.calledPct == null ? '–' : (r.calledPct * 100).toFixed(0) + '%') + '</td>'
      + '<td>' + (r.trigger == null ? '–' : r.trigger.toFixed(1)) + '</td>'
      + '<td>' + fmtPct(r.stopPct) + '</td>'
      + '<td class="' + cls.trim() + '">' + fmtNet(r.edge) + '<small>n = ' + r.n + '</small></td>'
      + '<td>' + fmtPpp(r.atoPpp) + '</td>'
      + '<td class="' + atoCls + '">' + fmtNet(r.atoEdge) + '<small>n = ' + r.atoN + '</small></td></tr>';
  }).join('');
  const note = to.showAll
    ? 'Showing every coach. Small samples are shrunk toward zero, but treat rows with few timeouts as noise.'
    : hidden + ' more with fewer than ' + min + ' runs faced hidden; use &ldquo;Show all&rdquo; to list them.';
  $('to-coaches').innerHTML = '<div class="to-scroll"><table class="to-table"><thead><tr>' + head + '</tr></thead><tbody>'
    + body + '</tbody></table></div>'
    + '<p class="to-note"><b>Timeout edge</b>: net points over the next 2 minutes after the coach&rsquo;s timeouts, minus what the'
    + ' same coach&rsquo;s team got at the same run sizes without one, per timeout. Comparing with the same team, not the league,'
    + ' keeps team strength out of it. Small samples are shrunk toward zero. ' + note + '</p>'
    + '<p class="to-note"><b>ATO edge</b>: points per possession after the coach&rsquo;s timeouts minus what the same coach&rsquo;s team scored on'
    + ' other dead-ball possessions (shrunk toward the league rate), per after-timeout possession, shrunk toward zero by n / (n + ' + c.ato_prior_k + ').</p>';
}

let toCoachFile = null;
async function showCoaches() {
  const my = ++to.coachToken;
  try {
    const s = to.coachSeason;
    const file = s === 'all' ? 'all' : await loadSeason(s);
    if (my !== to.coachToken) return;
    toCoachFile = file;
    renderCoaches(toCoachFile);
  } catch (e) {
    if (my === to.coachToken) $('to-coaches').innerHTML = ErrorState.loadFailed();
  }
}

/* ── Wiring ───────────────────────────────────────────────────── */

function options(allLabel, seasons) {
  return '<option value="all">' + allLabel + '</option>'
    + seasons.map(s => '<option value="' + s + '">' + seasonLabel(s) + '</option>').join('');
}

function bind() {
  $('to-vseason').addEventListener('change', e => showVerdict(e.target.value === 'all' ? 'all' : +e.target.value));
  $('to-aseason').addEventListener('change', e => showAto(e.target.value === 'all' ? 'all' : +e.target.value));
  $('to-iseason').addEventListener('change', e => showIce(e.target.value === 'all' ? 'all' : +e.target.value));
  $('to-cseason').addEventListener('change', e => {
    to.coachSeason = e.target.value === 'all' ? 'all' : +e.target.value;
    showCoaches();
  });
  $('to-showall').addEventListener('click', e => {
    to.showAll = !to.showAll;
    e.currentTarget.setAttribute('aria-pressed', String(to.showAll));
    if (toCoachFile) renderCoaches(toCoachFile);
  });
  $('to-coaches').addEventListener('click', e => {
    const b = e.target.closest('button[data-col]');
    if (!b || !toCoachFile) return;
    const col = b.dataset.col;
    to.sort = { col, dir: to.sort.col === col ? (to.sort.dir === 'asc' ? 'desc' : 'asc') : (col === 'name' ? 'asc' : 'desc') };
    renderCoaches(toCoachFile);
  });
}

async function init() {
  try {
    to.index = await fetchJSON(TO_DIR + 'index.json');
  } catch (e) {
    $('to-verdict').innerHTML = ErrorState.loadFailed();
    $('to-coaches').innerHTML = ErrorState.loadFailed();
    $('to-ato').innerHTML = ErrorState.loadFailed();
    $('to-ice').innerHTML = ErrorState.loadFailed();
    return;
  }
  $('to-vseason').innerHTML = options('All seasons', to.index.seasons);
  $('to-cseason').innerHTML = options('All seasons', to.index.seasons);
  $('to-aseason').innerHTML = options('All seasons', to.index.seasons);
  $('to-iseason').innerHTML = options('All seasons', to.index.seasons);
  bind();
  showVerdict('all');
  showAto('all');
  showIce('all');
  showCoaches();
}

init();
