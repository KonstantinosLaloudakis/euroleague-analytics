'use strict';

/* Greatest Players page: wiring only. Shaping, sorting and URL state come from GreatestCore (greatest-core.js). */

const GP_INDEX_URL = 'data/impact/index.json';

const gp = {
  index: null,
  seasons: [],
  state: null,           // {tab, view, season}
  sort: {},              // tab -> {key, dir}
  more: false,
  cache: {},             // season -> Promise of the file
  token: 0,              // drops results of superseded loads
};

const DEFAULT_SORT = {
  career: { key: 'wins', dir: 'desc' },
  best: { key: 'wins', dir: 'desc' },
  season: { key: 'rapm', dir: 'desc' },
};

const $ = id => document.getElementById(id);
const esc = s => PlayerNames.escape(s);

function loadSeason(s) {
  if (!gp.cache[s]) {
    gp.cache[s] = fetchJSON('data/impact/' + s + '.json').catch(e => { delete gp.cache[s]; throw e; });
  }
  return gp.cache[s];
}

function playerLink(code, name) { return PlayerLinks.link(name, null, { code }); }
function logos(codes, size) {
  return '<span class="gp-logos">' + (codes || []).filter(Boolean).map(t => TeamLogos.html(t, { size })).join('') + '</span>';
}
function windowLabel(start, end) { return start === end ? seasonLabel(end) : seasonLabel(start) + ' – ' + seasonLabel(end); }
function num(v, d) { return v === null || v === undefined ? '—' : Number(v).toFixed(d); }
function poss(v) { return v === null || v === undefined ? '—' : Number(v).toLocaleString('en-US'); }

// cols: {key, label, left, extra, cell(row) -> html}. Sorted column is highlighted.
function table(cols, rows, sort) {
  const head = cols.map(c => {
    const on = c.key === sort.key;
    return '<th' + (c.aria ? ' aria-label="' + c.aria + '"' : '') + ' class="' + (c.left ? 'l' : '') + (c.extra ? ' gp-extra' : '') + '"' + (on ? ' aria-sort="' + (sort.dir === 'asc' ? 'ascending' : 'descending') + '"' : '') + '>'
      + (c.key ? '<button type="button" data-sort="' + c.key + '">' + c.label + (on ? (sort.dir === 'asc' ? ' ▲' : ' ▼') : '') + '</button>' : '<span class="gp-plain">' + c.label + '</span>')
      + '</th>';
  }).join('');
  const body = rows.map((r, i) => '<tr>' + cols.map(c =>
    '<td class="' + [c.left ? 'l' : '', c.extra ? 'gp-extra' : '', c.rk ? 'rk' : '', c.key && c.key === sort.key ? 'sorted' : ''].join(' ').trim() + '">'
    + c.cell(r, i) + '</td>').join('') + '</tr>').join('');
  return '<div class="scroll-x"><table data-sticky-cols="2" class="gp-table' + (gp.more ? ' show-more' : '') + '"><thead><tr>' + head + '</tr></thead><tbody>' + body + '</tbody></table></div>';
}

const RANK = { rk: true, label: '#', aria: 'Rank', cell: (r, i) => String(i + 1) };
const PLAYER = { key: 'name', label: 'Player', left: true, cell: r => playerLink(r.code, r.name) };
const WINS = { key: 'wins', label: 'Wins added', cell: r => GreatestCore.fmtSigned(r.wins, 1) };
const IMPACT = { key: 'rapm', label: 'Impact', cell: r => GreatestCore.fmtSigned(r.rapm, 2) };
const OFF = { key: 'orapm', label: 'Off', extra: true, cell: r => GreatestCore.fmtSigned(r.orapm, 2) };
const DEF = { key: 'drapm', label: 'Def', extra: true, cell: r => GreatestCore.fmtSigned(r.drapm, 2) };
const POSS = { key: 'poss', label: 'Poss', extra: true, cell: r => poss(r.poss) };

function careerTable(sort) {
  const rows = GreatestCore.sortRows(gp.index.career || [], sort.key, sort.dir);
  const cols = [RANK, PLAYER,
    { key: 'first', label: 'Seasons', cell: r => esc(windowLabel(r.first, r.last)) + '<small>' + r.seasons + ' seasons</small>' },
    WINS,
    { key: 'rapm', label: 'Impact', cell: r => GreatestCore.fmtSigned(r.rapm, 2) },
    { key: 'peak3', label: 'Peak 3-season', cell: r => GreatestCore.fmtSigned(r.peak3, 2) + '<small>to ' + esc(seasonLabel(r.peak3_season)) + '</small>' },
    POSS];
  return table(cols, rows, sort)
    + '<p class="gp-note">Players with at least ' + gp.index.constants.min_seasons_career + ' qualifying seasons. Wins added is the sum over all seasons; impact is weighted by possessions played; peak is the best three-season window.</p>';
}

function bestTable(sort) {
  const three = gp.state.view === '3';
  const list = GreatestCore.bestList(gp.index, gp.state.view).map(r => three
    ? { code: r.code, name: r.name, when: windowLabel(r.start, r.season), season: r.season, rapm: r.rapm3, orapm: r.orapm3, drapm: r.drapm3, poss: r.poss3, wins: r.wins3 }
    : { code: r.code, name: r.name, when: seasonLabel(r.season), season: r.season, team: r.team, rapm: r.rapm, orapm: r.orapm, drapm: r.drapm, poss: r.poss, wins: r.wins });
  const rows = GreatestCore.sortRows(list, sort.key, sort.dir);
  const cols = [RANK, PLAYER,
    { key: 'season', label: three ? 'Window' : 'Season', cell: r => esc(r.when) },
    three ? null : { label: 'Team', extra: true, cell: r => logos([r.team], 20) },
    WINS, IMPACT, OFF, DEF, POSS].filter(Boolean);
  return table(cols, rows, sort)
    + '<p class="gp-note">' + (three ? 'The three seasons are pooled into one rating; a player needs ' + poss(gp.index.constants.min_poss_3) + ' possessions in the window. Top 100 shown.'
      : 'Single seasons with at least ' + gp.index.constants.min_poss_season + ' possessions, ranked by wins added by default. Top 100 shown.') + '</p>';
}

function seasonTable(file, sort) {
  const three = gp.state.view === '3';
  const rows = GreatestCore.sortRows(GreatestCore.seasonView(file, gp.state.view), sort.key, sort.dir);
  if (!rows.length) return '<div class="gp-empty">No players qualify for this season yet.</div>';
  const cols = [RANK, PLAYER,
    { label: 'Team', cell: r => logos(r.teams && r.teams.length ? r.teams : [r.team], 20) },
    WINS, IMPACT, OFF, DEF, POSS];
  return table(cols, rows, sort)
    + '<p class="gp-note">' + (three ? 'Pools ' + esc(seasonLabel(file.season)) + ' with the two seasons before it.' : '')
    + ' Qualifying players only; the possession minimum is lower while the current season is in progress.</p>';
}

function syncControls() {
  const st = gp.state;
  ['career', 'best', 'season'].forEach(t => {
    const b = $('gp-tab-' + t);
    b.setAttribute('aria-selected', String(st.tab === t));
    b.tabIndex = st.tab === t ? 0 : -1;
  });
  $('gp-season-field').hidden = st.tab !== 'season';
  $('gp-view-field').hidden = st.tab === 'career';
  $('gp-more-field').hidden = false;
  $('gp-more').setAttribute('aria-pressed', String(gp.more));
  if (st.season !== null) $('gp-season').value = String(st.season);
  document.querySelectorAll('#gp-view-field button').forEach(b =>
    b.setAttribute('aria-pressed', String(b.dataset.view === st.view)));
  let q = 'tab=' + st.tab;
  if (st.tab !== 'career') q += '&view=' + st.view;
  if (st.tab === 'season') q += '&season=' + st.season;
  history.replaceState(null, '', location.pathname + '?' + q);
}

async function render() {
  const st = gp.state;
  const my = ++gp.token;
  syncControls();
  const sort = gp.sort[st.tab] || DEFAULT_SORT[st.tab];
  try {
    let html;
    if (st.tab === 'career') html = careerTable(sort);
    else if (st.tab === 'best') html = bestTable(sort);
    else {
      $('gp-content').innerHTML = '<div class="gp-empty">Loading…</div>';
      const file = await loadSeason(st.season);
      if (my !== gp.token) return;
      html = seasonTable(file, sort);
    }
    $('gp-content').innerHTML = html;
  } catch (e) {
    if (my !== gp.token) return;
    $('gp-content').innerHTML = ErrorState.loadFailed();
  }
}

function update(patch) {
  gp.state = Object.assign({}, gp.state, patch);
  render();
}

function bind() {
  document.querySelectorAll('.gp-tab').forEach(b => b.addEventListener('click', () => update({ tab: b.dataset.tab })));
  document.querySelectorAll('#gp-view-field button').forEach(b => b.addEventListener('click', () => update({ view: b.dataset.view })));
  $('gp-season').addEventListener('change', e => update({ season: parseInt(e.target.value, 10) }));
  $('gp-more').addEventListener('click', () => { gp.more = !gp.more; render(); });
  $('gp-content').addEventListener('click', e => {
    const b = e.target.closest('button[data-sort]');
    if (!b) return;
    const tab = gp.state.tab;
    const cur = gp.sort[tab] || DEFAULT_SORT[tab];
    const key = b.dataset.sort;
    gp.sort[tab] = { key, dir: cur.key === key ? (cur.dir === 'desc' ? 'asc' : 'desc') : (key === 'name' ? 'asc' : 'desc') };
    render();
  });
  document.querySelector('.gp-tabs').addEventListener('keydown', e => {
    if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
    const tabs = GreatestCore.TABS;
    const i = tabs.indexOf(gp.state.tab) + (e.key === 'ArrowRight' ? 1 : tabs.length - 1);
    const t = tabs[i % tabs.length];
    update({ tab: t });
    $('gp-tab-' + t).focus();
  });
}

async function init() {
  try {
    gp.index = await fetchJSON(GP_INDEX_URL);
  } catch (e) {
    $('gp-content').innerHTML = ErrorState.loadFailed();
    return;
  }
  gp.seasons = (gp.index.seasons || []).slice().sort((a, b) => b - a);
  $('gp-season').innerHTML = gp.seasons.map(s => '<option value="' + s + '">' + esc(seasonLabel(s)) + '</option>').join('');
  const st = GreatestCore.parseParams(location.search);
  if (st.season === null || !gp.seasons.includes(st.season)) st.season = gp.seasons[0];
  gp.state = st;
  bind();
  await PlayerLinks.ready;
  render();
}

init();
