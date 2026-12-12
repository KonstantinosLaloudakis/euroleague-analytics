'use strict';

/* Big Moments page: wiring only. Labels and URL state come from MomentsCore (moments-core.js). */

const MM_INDEX_URL = 'data/moments/index.json';
const MM_BIG = 20;
const MM_FIRST_SEASON = 2007;

const mm = {
  seasons: [],
  state: null,
  cache: {},   // 'all' | season -> Promise of the file
  token: 0,    // drops results of superseded loads
};

const $ = id => document.getElementById(id);
const esc = s => PlayerNames.escape(s);

function load(key) {
  if (!mm.cache[key]) {
    const url = key === 'all' ? MM_INDEX_URL : 'data/moments/' + key + '.json';
    mm.cache[key] = fetchJSON(url).catch(e => { delete mm.cache[key]; throw e; });
  }
  return mm.cache[key];
}

function replayUrl(m) { return 'replay.html?season=' + m.season + '&game=' + m.gamecode; }

function playerLink(code, name) { return PlayerLinks.link(name, null, { code }); }

function momentRow(m, i) {
  const when = MomentsCore.clockLabel(m.period, m.clock);
  const label = seasonLabel(m.season) + ' · ' + MomentsCore.phaseLabel(m.phase) + (m.round ? ' R' + m.round : '');
  const score = esc(m.before) + ' → ' + esc(m.after);
  return '<li class="mm-row">'
    + '<span class="mm-rank">' + (i + 1) + '</span>'
    + '<span class="mm-swing">' + MomentsCore.swingLabel(m.swing) + '</span>'
    + '<span class="mm-who">' + playerLink(m.player, m.name)
    + '<span class="mm-shot">' + esc(MomentsCore.shotLabel(m)) + '</span></span>'
    + '<span class="mm-teams">' + TeamLogos.html(m.team, { size: 22 }) + 'vs' + TeamLogos.html(m.opp, { size: 22 }) + '</span>'
    + '<span class="mm-when"><a href="' + replayUrl(m) + '" aria-label="Open replay, ' + esc(label + ', ' + when) + '"><b>' + esc(when) + '</b> '
    + '<span>' + score + '</span></a>'
    + '<span>' + esc(label) + '</span></span>'
    + '</li>';
}

function renderShots(file, st) {
  const list = ((file.moments || {})[st.phase]) || [];
  if (!list.length) return '<div class="mm-empty">No moments for this filter yet.</div>';
  return '<ol class="mm-list">' + list.map(momentRow).join('') + '</ol>';
}

function leaderRow(l, i, st) {
  const logos = (l.teams || []).map(t => TeamLogos.html(t, { size: 20 })).join('');
  const b = l.best;
  const best = b
    ? '<a href="' + replayUrl(b) + '">' + MomentsCore.swingLabel(b.swing) + ' ' + esc(MomentsCore.shotLabel(b))
      + '</a><small>vs ' + esc(b.opp) + ', ' + esc(seasonLabel(b.season)) + '</small>'
    : '';
  return '<tr>'
    + '<td class="rk">' + (i + 1) + '</td>'
    + '<td class="l">' + playerLink(l.player, l.name) + '</td>'
    + '<td class="l mm-hide-sm"><span class="mm-logos">' + logos + '</span></td>'
    + '<td class="mm-hide-sm">' + l.games + '</td>'
    + '<td class="' + (st.sort === 'all' ? 'sorted' : '') + '">' + MomentsCore.wpaLabel(l.wpa) + '</td>'
    + '<td class="' + (st.sort === 'clutch' ? 'sorted' : '') + '">' + MomentsCore.wpaLabel(l.clutch) + '</td>'
    + '<td class="mm-hide-sm">' + l.big + '</td>'
    + '<td class="best">' + best + '</td>'
    + '</tr>';
}

function renderLeaders(file, st) {
  const lists = ((file.leaders || {})[st.phase]) || {};
  const list = lists[st.sort] || [];
  if (!list.length) return '<div class="mm-empty">No players meet the minimum games for this filter.</div>';
  return '<div class="mm-scroll"><table class="mm-table"><thead><tr>'
    + '<th class="rk"></th><th class="l">Player</th><th class="l mm-hide-sm">Team(s)</th><th class="mm-hide-sm">Games</th>'
    + '<th>Scoring WPA</th><th>Clutch WPA</th><th class="mm-hide-sm">Swings ≥ ' + MM_BIG + '</th><th>Best moment</th>'
    + '</tr></thead><tbody>' + list.map((l, i) => leaderRow(l, i, st)).join('') + '</tbody></table></div>'
    + '<p class="mm-note">Wins added by scoring; 1.0 = one full win. Clutch WPA counts only plays in the last five minutes '
    + 'of the 4th quarter or overtime with the score within five points. Swings ≥ ' + MM_BIG + ' counts plays that moved win probability by 20 points or more.</p>';
}

function syncControls() {
  const st = mm.state;
  ['shots', 'leaders'].forEach(t => {
    const b = $('mm-tab-' + t);
    b.setAttribute('aria-selected', String(st.tab === t));
    b.tabIndex = st.tab === t ? 0 : -1;
  });
  $('mm-season').value = String(st.season);
  $('mm-phase').value = st.phase;
  $('mm-sort-field').hidden = st.tab !== 'leaders';
  document.querySelectorAll('#mm-sort button').forEach(b =>
    b.setAttribute('aria-pressed', String(b.dataset.sort === st.sort)));
  history.replaceState(null, '', location.pathname + '?' + MomentsCore.stateQuery(st));
}

async function render() {
  const st = mm.state;
  const my = ++mm.token;
  syncControls();
  try {
    const file = await load(st.season);
    if (my !== mm.token) return;
    $('mm-content').innerHTML = st.tab === 'shots' ? renderShots(file, st) : renderLeaders(file, st);
  } catch (e) {
    if (my !== mm.token) return;
    $('mm-content').innerHTML = ErrorState.loadFailed();
  }
}

function update(patch) {
  mm.state = Object.assign({}, mm.state, patch);
  render();
}

function bind() {
  document.querySelectorAll('.mm-tab').forEach(b => b.addEventListener('click', () => update({ tab: b.dataset.tab })));
  $('mm-season').addEventListener('change', e => {
    const v = e.target.value;
    update({ season: v === 'all' ? 'all' : parseInt(v, 10) });
  });
  $('mm-phase').addEventListener('change', e => update({ phase: e.target.value }));
  document.querySelectorAll('#mm-sort button').forEach(b => b.addEventListener('click', () => update({ sort: b.dataset.sort })));
  $('mm-tab-shots').parentElement.addEventListener('keydown', e => {
    if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
    const t = mm.state.tab === 'shots' ? 'leaders' : 'shots';
    update({ tab: t });
    $('mm-tab-' + t).focus();
  });
}

// Season list comes from the small updated.json (latest season), so a single-season view
// fetches only its own file. Falls back to the index when that file is unavailable.
async function seasonList() {
  try {
    const u = await fetchJSON('data/current/updated.json');
    if (u && Number.isInteger(u.season) && u.season >= MM_FIRST_SEASON) {
      const out = [];
      for (let s = u.season; s >= MM_FIRST_SEASON; s--) out.push(s);
      return out;
    }
  } catch (e) { /* fall through */ }
  return ((await load('all')).seasons || []).slice().sort((a, b) => b - a);
}

async function init() {
  try {
    mm.seasons = await seasonList();
  } catch (e) {
    $('mm-content').innerHTML = ErrorState.loadFailed();
    return;
  }
  $('mm-season').innerHTML = '<option value="all">All seasons</option>'
    + mm.seasons.map(s => '<option value="' + s + '">' + esc(seasonLabel(s)) + '</option>').join('');
  $('mm-phase').innerHTML = MomentsCore.PHASES.map(p => '<option value="' + p + '">' + MomentsCore.phaseLabel(p) + '</option>').join('');
  mm.state = MomentsCore.parseState(location.search, mm.seasons);
  bind();
  await PlayerLinks.ready;
  render();
}

init();
