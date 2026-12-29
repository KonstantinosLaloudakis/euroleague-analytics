'use strict';

/* On/Off page: wiring only. All numbers come from OnOffCore (onoff-core.js). */

const OO_INDEX_URL = 'data/onoff/index.json';
const OO_SEARCH_URL = 'data/current/search_index.json';
const OO_HIGHLIGHTS_URL = 'data/current/highlights.json';
const OO_TEAMMATES_URL = 'data/teammate_shots.json';
const OO_ALLOWED_URL = 'data/shots_allowed.json';

const oo = {
  index: null,        // data/onoff/index.json
  searchPlayers: [],  // [{code, name, team}] limited to players with on/off data
  seasonCache: {},    // season -> Promise of season file
  data: null,         // season file in use
  state: { code: null, season: null, team: null },
  rows: [],           // filter rows: {idx, code, side, mode}; idx null while nothing is picked
  cands: null,        // OnOffCore.candidates() for the current player/team
  teams: [],
  garbage: false,     // include garbage-time stints
  gameLog: undefined, // player's game log (undefined = not tried, null = failed)
  token: 0,           // drops results of superseded loads
  cardFiles: null,    // Promise of the card's two files (null for one that is missing)
  cardCode: null,     // player whose teammates card is drawn
  // a link to the card or to its second part: scroll there once drawn
  toCard: ['#teammates', '#shots-allowed'].includes(location.hash) ? location.hash.slice(1) : null,
};

const $ = id => document.getElementById(id);
const esc = s => PlayerNames.escape(s);

function ooSeasonLabel(s) { return seasonLabel(s); }

function loadSeason(s) {
  if (!oo.seasonCache[s]) {
    oo.seasonCache[s] = fetchJSON('data/onoff/' + s + '.json').catch(e => { delete oo.seasonCache[s]; throw e; });
  }
  return oo.seasonCache[s];
}

function fail() {
  $('oo-content').innerHTML = ErrorState.loadFailed();
}

document.addEventListener('DOMContentLoaded', async () => {
  try {
    oo.index = await fetchJSON(OO_INDEX_URL);
  } catch (e) {
    console.error('on/off index load failed', e);
    fail();
    return;
  }
  loadSearch();
  bindControls();
  const parsed = OnOffCore.parseState(location.search);
  oo.garbage = parsed.garbage;
  $('oo-garbage').checked = oo.garbage;
  try {
    if (parsed.code) await openPlayer(parsed);
    else await openDefault();
  } catch (e) {
    console.error('on/off load failed', e);
    fail();
  }
});

async function loadSearch() {
  try {
    const [s] = await Promise.all([fetchJSON(OO_SEARCH_URL), PlayerLinks.ready]);
    oo.searchPlayers = (s.players || [])
      .filter(p => oo.index.players[p.c])
      .map(p => ({ code: p.c, name: p.n, team: p.t }));
  } catch (e) {
    console.error('player search index load failed', e);
  }
}

// Highlights MVP #1 if he has the current season, else the most-possessions player of the latest file.
async function openDefault() {
  let code = null;
  let season = null;
  try {
    const h = await fetchJSON(OO_HIGHLIGHTS_URL);
    const top = h.mvp_top2 && h.mvp_top2[0];
    if (top && oo.index.players[top.code] && oo.index.players[top.code].indexOf(h.season) !== -1) {
      code = top.code;
      season = h.season;
    }
  } catch (e) { /* fall through to the latest file */ }
  if (!code) {
    season = Math.max.apply(null, oo.index.seasons);
    const data = await loadSeason(season);
    code = busiestPlayer(data);
  }
  await openPlayer({ code, season, team: null, filters: [] });
}

function busiestPlayer(data) {
  const S = data.stints;
  const tot = new Array(data.players.length).fill(0);
  for (let i = 0; i < S.g.length; i++) {
    S.a[i].forEach(p => { tot[p] += S.poss[i]; });
    S.b[i].forEach(p => { tot[p] += S.poss[i]; });
  }
  let best = -1;
  for (let p = 0; p < tot.length; p++) {
    if (data.players[p].code && (best < 0 || tot[p] > tot[best])) best = p;
  }
  return data.players[best].code;
}

// Open a player. `parsed` = {code, season, team, filters:[{code, mode}]}.
async function openPlayer(parsed) {
  const token = ++oo.token;
  const seasons = oo.index.players[parsed.code];
  const box = $('oo-content');
  const search = $('oo-search');
  if (parsed.code !== oo.cardCode) hideTeammates();
  if (!seasons) {
    oo.state = { code: null, season: null, team: null };
    oo.rows = [];
    $('oo-season').innerHTML = '';
    $('oo-team-field').hidden = true;
    box.innerHTML = '<div class="oo-card oo-empty"><p>No on/off data for this player. The page covers players with lineup data since '
      + esc(ooSeasonLabel(Math.min.apply(null, oo.index.seasons))) + '. Search for another player above.</p></div>';
    return;
  }
  let season = parsed.season;
  const latest = Math.max.apply(null, seasons);
  const missing = season != null && seasons.indexOf(season) === -1;
  if (season == null || missing) season = latest;
  oo.gameLog = undefined;
  const logP = loadGameLog(parsed.code);
  const data = await loadSeason(season);
  if (token !== oo.token) return;
  oo.data = data;
  const p = OnOffCore.playerIndex(data, parsed.code);
  if (p < 0) {
    box.innerHTML = '<div class="oo-card oo-empty"><p>No lineup data for this player in ' + esc(ooSeasonLabel(season)) + '.</p></div>';
    showTeammates(parsed.code, token);
    return;
  }
  oo.teams = OnOffCore.teamsFor(data, p);
  let team = parsed.team;
  if (!oo.teams.some(t => t.team === team)) team = oo.teams.length ? oo.teams[0].team : null;
  oo.state = { code: parsed.code, season, team };
  oo.cands = OnOffCore.candidates(data, p, team);
  oo.rows = resolveFilters(parsed.filters || [], p);
  buildPickers(seasons, season);
  oo.gameLog = await logP;
  if (token !== oo.token) return;
  search.value = '';
  render(missing ? parsed.season : null);
  syncUrl();
  showTeammates(parsed.code, token);   // not awaited: the page is drawn without it
}

// ── Better shots for teammates ────────────────────────────────────────────
// One box, a career card that follows the player only, in two parts with a file each: his teammates' shots, and the
// opponents' shots with him on court. A part without its file is left out.
function hideTeammates() {
  const box = $('teammates');
  box.hidden = true;
  box.innerHTML = '';
  oo.cardCode = null;
}

async function showTeammates(code, token) {
  if (oo.cardCode === code) return;
  if (!oo.cardFiles) oo.cardFiles = Promise.all([OO_TEAMMATES_URL, OO_ALLOWED_URL].map(url => fetchJSON(url).catch(() => null)));
  try {
    const [mates, allowed] = await oo.cardFiles;
    if (token !== oo.token) return;
    const html = cardPart(() => teammatesHtml(TeammateShotsCore.model(mates, code), TeammateShotsCore.markedLists(mates)))
      + cardPart(() => allowedHtml(ShotsAllowedCore.model(allowed, code), ShotsAllowedCore.markedLists(allowed)));
    if (!html) return;
    const box = $('teammates');
    box.innerHTML = html;
    box.hidden = false;
    oo.cardCode = code;
    if (oo.toCard) ($(oo.toCard) || box).scrollIntoView();   // without the part the link names: to the box
    oo.toCard = null;
  } catch (e) {
    console.warn('teammate shots card failed', e);
  }
}

// A part that cannot be drawn does not take the other one with it.
function cardPart(draw) {
  try {
    return draw();
  } catch (e) {
    console.warn('teammate shots card failed', e);
    return '';
  }
}

// A list of marked players: names only, linking to the same part of their own page. Nothing for an empty list.
function markedList(head, players, anchor) {
  return players.length ? '<div><h3>' + head + '</h3><ul>' + players.map(p =>
    '<li><a href="onoff.html?code=' + encodeURIComponent(p.code) + '#' + anchor + '">' + esc(PlayerNames.full(p.name)) + '</a></li>').join('')
    + '</ul></div>' : '';
}

const foldOut = (summary, lists) => '<details class="tm-fold"><summary>' + summary + '</summary><div class="tm-lists">' + lists + '</div></details>';

function teammatesHtml(m, lists) {
  if (!m) return '';
  const title = '<h2>Better shots for teammates</h2>';
  const fold = lists ? foldOut(lists.summary, markedList('Teammates got better shots', lists.better, 'teammates')
    + markedList('Teammates got worse shots', lists.worse, 'teammates')) : '';
  const how = ' <a href="about.html#teammate-shots">How it works</a>';
  if (!m.listed) return title + '<p class="tm-say">' + m.line + '</p>' + fold + '<p class="tm-note">' + how + '</p>';
  return title + '<p class="tm-sub">' + m.sub + '</p>'
    + '<p class="tm-main"><b>' + m.lift + '</b> ' + m.unit + '</p>'
    + '<p class="tm-luck">' + m.luck
    + (m.beyond ? ' <a class="tm-chip" href="about.html#teammate-shots">Beyond chance</a>' : '') + '</p>'
    + '<p class="tm-say">' + m.forty + '</p>'
    + (m.caveat ? '<p class="tm-say">' + m.caveat + '</p>' : '')
    + '<h3>Of every 100 teammate shots, how many more or fewer with him on court</h3><div class="tm-zones">'
    + m.zones.map(z => '<div class="tm-zone"><span>' + z.label + '</span><b>' + z.value + '</b></div>').join('') + '</div>'
    + '<p class="tm-note">' + m.based + '</p>' + fold
    + '<p class="tm-note">' + m.note + how + '</p>';
}

function allowedHtml(m, lists) {
  if (!m) return '';
  const part = body => '<div id="shots-allowed"><h2>Opponents\' shots with him on court</h2>' + body + '</div>';
  const fold = lists ? foldOut('Players marked Beyond chance', lists.map(l => markedList(l.head, l.players, 'shots-allowed')).join('')) : '';
  const how = ' <a href="about.html#shots-allowed">How it works</a>';
  if (!m.listed) return part('<p class="tm-say">' + m.line + '</p>' + fold + '<p class="tm-note">' + how + '</p>');
  return part('<p class="tm-sub">' + m.sub + '</p>'
    + m.lines.map(l => '<p class="tm-line">' + l.before + '<b>' + l.strong + '</b>' + l.after + '</p>'
      + '<p class="tm-luck">' + l.luck
      + (l.beyond ? ' <a class="tm-chip" href="about.html#shots-allowed">Beyond chance</a>' : '') + '</p>'
      + (l.say ? '<p class="tm-say">' + l.say + '</p>' : '')).join('')
    + (m.outside ? '<p class="tm-say tm-outside">' + m.outside + '</p>' : '')
    + '<p class="tm-note">' + m.based + '</p>' + fold
    + '<p class="tm-note">' + m.note + how + '</p>');
}

async function loadGameLog(code) {
  try {
    return await fetchJSON('data/players/' + encodeURIComponent(code) + '.json');
  } catch (e) {
    return null;
  }
}

// URL codes -> filter rows; unknown codes, the target and non-candidates are dropped.
function resolveFilters(list, p) {
  const mates = new Set(oo.cands.teammates);
  const opps = new Set(oo.cands.opponents);
  const rows = [];
  list.forEach(f => {
    if (rows.length >= OnOffCore.MAX_FILTERS) return;
    const idx = OnOffCore.playerIndex(oo.data, f.code);
    if (idx < 0 || idx === p) return;
    if (!mates.has(idx) && !opps.has(idx)) return;
    if (rows.some(r => r.idx === idx)) return;
    rows.push({ idx, code: f.code, side: mates.has(idx) ? 'mate' : 'opp', mode: f.mode });
  });
  return rows;
}

function buildPickers(seasons, season) {
  const ss = $('oo-season');
  ss.innerHTML = seasons.slice().sort((a, b) => b - a)
    .map(s => '<option value="' + s + '"' + (s === season ? ' selected' : '') + '>' + ooSeasonLabel(s) + '</option>').join('');
  const field = $('oo-team-field');
  const ts = $('oo-team');
  field.hidden = oo.teams.length < 2;
  ts.innerHTML = oo.teams.map(t => '<option value="' + esc(t.team) + '"'
    + (t.team === oo.state.team ? ' selected' : '') + '>' + esc(TEAM_NAMES[t.team] || t.team) + '</option>').join('');
}

function syncUrl() {
  const st = {
    code: oo.state.code, season: oo.state.season,
    team: oo.teams.length >= 2 ? oo.state.team : null,
    filters: oo.rows.filter(r => r.code).map(r => ({ code: r.code, mode: r.mode })),
    garbage: oo.garbage,
  };
  history.replaceState(null, '', location.pathname + '?' + OnOffCore.stateQuery(st));
}

// ── Controls ────────────────────────────────────────────────────────────────
function bindControls() {
  $('oo-garbage').addEventListener('change', () => {
    oo.garbage = $('oo-garbage').checked;
    if (oo.data && oo.state.code) render();
    syncUrl();
  });
  $('oo-season').addEventListener('change', () => {
    openPlayer({ code: oo.state.code, season: parseInt($('oo-season').value, 10), team: null, filters: currentFilterCodes() }).catch(fail);
  });
  $('oo-team').addEventListener('change', () => {
    openPlayer({ code: oo.state.code, season: oo.state.season, team: $('oo-team').value, filters: currentFilterCodes() }).catch(fail);
  });
  const input = $('oo-search');
  const results = $('oo-results');
  let active = -1;
  const close = () => { results.classList.remove('open'); results.innerHTML = ''; active = -1; };
  const items = () => results.querySelectorAll('.oo-result');
  const choose = code => {
    close();
    oo.toCard = null;   // a link to the card is for the player it opened
    input.value = '';
    const has = oo.index.players[code] || [];
    const season = has.indexOf(oo.state.season) !== -1 ? oo.state.season : null;
    openPlayer({ code, season, team: null, filters: [] }).catch(fail);
  };
  input.addEventListener('input', () => {
    const q = input.value.trim();
    if (!q) { close(); return; }
    const hits = oo.searchPlayers.filter(p => PlayerNames.matches(p.name, q)).slice(0, 8);
    if (!hits.length) { close(); return; }
    results.innerHTML = hits.map(p => '<button type="button" class="oo-result" role="option" data-code="' + esc(p.code) + '"><span>'
      + PlayerNames.responsiveHtml(p.name) + '</span><small>' + esc(p.team || '') + '</small></button>').join('');
    results.classList.add('open');
    active = -1;
  });
  results.addEventListener('mousedown', e => {
    const b = e.target.closest('.oo-result');
    if (b) { e.preventDefault(); choose(b.dataset.code); }
  });
  results.addEventListener('click', e => {
    const b = e.target.closest('.oo-result');
    if (b) choose(b.dataset.code);
  });
  input.addEventListener('keydown', e => {
    const list = items();
    if (e.key === 'Escape') { close(); return; }
    if (!list.length) return;
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      active = e.key === 'ArrowDown' ? Math.min(active + 1, list.length - 1) : Math.max(active - 1, 0);
      list.forEach((el, i) => el.classList.toggle('active', i === active));
    } else if (e.key === 'Enter') {
      e.preventDefault();
      const el = list[active >= 0 ? active : 0];
      if (el) choose(el.dataset.code);
    }
  });
  input.addEventListener('blur', () => setTimeout(close, 150));

  // Filter rows live in #oo-content, so delegate.
  const content = $('oo-content');
  content.addEventListener('change', e => {
    const sel = e.target.closest('select[data-row]');
    if (!sel) return;
    const r = oo.rows[+sel.dataset.row];
    if (!sel.value) { r.idx = null; r.code = null; }
    else {
      const side = sel.value[0] === 'm' ? 'mate' : 'opp';
      const idx = parseInt(sel.value.slice(2), 10);
      r.idx = idx; r.side = side; r.code = oo.data.players[idx].code;
    }
    render(null);
    syncUrl();
  });
  content.addEventListener('click', e => {
    const t = e.target.closest('[data-act]');
    if (!t) return;
    const act = t.dataset.act;
    if (act === 'add') {
      if (oo.rows.length < OnOffCore.MAX_FILTERS) oo.rows.push({ idx: null, code: null, side: 'mate', mode: 'with' });
    } else if (act === 'remove') {
      oo.rows.splice(+t.dataset.row, 1);
    } else if (act === 'mode') {
      oo.rows[+t.dataset.row].mode = t.dataset.mode;
    } else return;
    render(null);
    syncUrl();
    if (act === 'add') {
      const sels = content.querySelectorAll('select[data-row]');
      if (sels.length) sels[sels.length - 1].focus();
    }
  });
}

function currentFilterCodes() {
  return oo.rows.filter(r => r.code).map(r => ({ code: r.code, mode: r.mode }));
}

// ── Rendering ───────────────────────────────────────────────────────────────
const dash = '—';
const num = (v, d) => (v == null || !isFinite(v) ? dash : v.toFixed(d));
const signed = (v, d) => (v == null || !isFinite(v) ? dash : (v > 0 ? '+' : '') + v.toFixed(d));
const cls = v => (v == null || !isFinite(v) || Math.abs(v) < 0.05 ? '' : (v > 0 ? 'pos' : 'neg'));

function activeFilters() {
  return oo.rows.filter(r => r.idx != null).map(r => ({ q: r.idx, side: r.side === 'opp' ? 'opp' : 'mate', mode: r.mode }));
}

function render(badSeason) {
  const d = oo.data;
  const p = OnOffCore.playerIndex(d, oo.state.code);
  const team = oo.state.team;
  const base = OnOffCore.computeSplits(d, { p, team, filters: [], garbage: oo.garbage });
  const res = OnOffCore.computeSplits(d, { p, team, filters: activeFilters(), garbage: oo.garbage });
  const name = d.players[p].name;

  let html = '';
  if (badSeason != null) {
    const others = (oo.index.players[oo.state.code] || []).filter(s => s !== oo.state.season).sort((a, b) => b - a)
      .map(s => '<a href="onoff.html?code=' + encodeURIComponent(oo.state.code) + '&season=' + s + '">' + ooSeasonLabel(s) + '</a>');
    html += '<div class="oo-card oo-empty"><p>No lineup data for this player in ' + esc(ooSeasonLabel(badSeason))
      + '. Showing ' + esc(ooSeasonLabel(oo.state.season))
      + (others.length ? '; other seasons: ' + others.join(', ') : '') + '.</p></div>';
  }
  html += '<section class="oo-card"><div class="oo-head">' + TeamLogos.html(team, { size: 44 })
    + '<div><h2>' + PlayerLinks.link(name, null, { code: oo.state.code }) + '</h2>'
    + '<div class="oo-meta">' + esc(TEAM_NAMES[team] || team) + ' · ' + esc(ooSeasonLabel(oo.state.season)) + ' · '
    + base.games + ' games · ' + Math.round(base.on.sec / 60).toLocaleString('en-US') + ' min on court</div></div></div>'
    + coverageHtml() + '</section>';

  if (!oo.garbage && OnOffCore.onlyGarbage(d, p, team)) {
    html += '<div class="oo-card oo-empty"><p>All his minutes this season came in garbage time. Tick Include garbage time to see them.</p></div>';
  }
  html += '<section class="oo-card"><div class="oo-label" style="margin-bottom:8px">Filters</div><div class="oo-filters">'
    + oo.rows.map(filterRowHtml).join('')
    + (oo.rows.length < OnOffCore.MAX_FILTERS ? '<button type="button" class="oo-btn oo-add" data-act="add">+ Add filter</button>' : '')
    + '</div></section>';

  html += '<section class="oo-card">' + tableHtml(res) + boxHtml(res)
    + '<p class="oo-explain">Per 100 team possessions. Off = minutes he sat in games he played.</p></section>';
  $('oo-content').innerHTML = html;
}

function coverageHtml() {
  const log = oo.gameLog;
  if (!log || !log.cols || !log.seasons) return '';
  const rows = log.seasons[String(oo.state.season)];
  if (!rows || !rows.length || log.cols.indexOf('min') < 0 || log.cols.indexOf('gc') < 0) return '';
  const c = OnOffCore.coverage(oo.data, OnOffCore.playerIndex(oo.data, oo.state.code), oo.state.team, rows, log.cols);
  if (!(c.official > 0)) return '';
  const when = oo.state.season === Math.max.apply(null, oo.index.seasons)
    ? 'this season' : 'in ' + ooSeasonLabel(oo.state.season);
  const pct = Math.min(100, Math.round(c.covered / c.official * 100));
  return '<p class="oo-coverage">Lineup data covers ' + Math.round(c.covered).toLocaleString('en-US') + ' of his '
    + Math.round(c.official).toLocaleString('en-US') + ' minutes ' + when + ' (' + pct + '%)</p>';
}

function filterRowHtml(r, i) {
  const taken = new Set(oo.rows.filter((o, j) => j !== i && o.idx != null).map(o => o.idx));
  const nm = idx => PlayerNames.full(oo.data.players[idx].name);
  const byName = (a, b) => (nm(a) < nm(b) ? -1 : 1);
  const mates = oo.cands.teammates.filter(x => !taken.has(x)).sort(byName);
  const mateSet = new Set(oo.cands.teammates);
  const opps = oo.cands.opponents.filter(x => !mateSet.has(x) && !taken.has(x)).sort(byName);
  const opt = (pre, idx) => '<option value="' + pre + ':' + idx + '"' + (r.idx === idx && (pre === 'm') === (r.side === 'mate') ? ' selected' : '')
    + '>' + esc(nm(idx)) + '</option>';
  const sel = '<select data-row="' + i + '" aria-label="Filter ' + (i + 1) + ' player"><option value="">Choose a player</option>'
    + '<optgroup label="Teammates">' + mates.map(x => opt('m', x)).join('') + '</optgroup>'
    + '<optgroup label="Opponents">' + opps.map(x => opt('o', x)).join('') + '</optgroup></select>';
  const tog = ['with', 'without'].map(m => '<button type="button" data-act="mode" data-row="' + i + '" data-mode="' + m
    + '" aria-pressed="' + (r.mode === m) + '">' + (m === 'with' ? 'With' : 'Without') + '</button>').join('');
  return '<div class="oo-filter">' + sel + '<div class="oo-toggle" role="group" aria-label="Filter ' + (i + 1) + ' mode">' + tog
    + '</div><button type="button" class="oo-btn oo-remove" data-act="remove" data-row="' + i + '" aria-label="Remove filter ' + (i + 1) + '">&times;</button></div>';
}

function tableHtml(res) {
  const row = (label, s) => {
    const empty = s.poss <= 0;
    return '<tr><td>' + label + (!empty && s.small ? '<span class="oo-note">small sample</span>' : '') + '</td>'
      + '<td>' + (empty ? dash : (s.sec / 60).toFixed(0)) + '</td>'
      + '<td>' + (empty ? dash : s.poss.toFixed(0)) + '</td>'
      + '<td>' + num(s.ortg, 1) + '</td><td>' + num(s.drtg, 1) + '</td>'
      + '<td class="' + cls(s.net) + '">' + signed(s.net, 1) + '</td></tr>';
  };
  const a = res.on;
  const b = res.off;
  const ok = a.poss > 0 && b.poss > 0;
  const df = (x, y) => (ok && x != null && y != null ? x - y : null);
  const dOr = df(a.ortg, b.ortg);
  const dDr = df(a.drtg, b.drtg);
  const dNet = df(a.net, b.net);
  const small = ok && (a.small || b.small);
  return '<table class="oo-table"><thead><tr><th></th><th>Min</th><th>Poss</th><th>ORtg</th><th>DRtg</th><th>Net</th></tr></thead><tbody>'
    + row('On', a) + row('Off', b)
    + '<tr class="oo-diff"><td>On &minus; Off' + (small ? '<span class="oo-note">small sample</span>' : '') + '</td><td>' + dash + '</td><td>' + dash + '</td>'
    + '<td class="' + cls(dOr) + '">' + signed(dOr, 1) + '</td>'
    + '<td class="' + cls(dDr == null ? null : -dDr) + '">' + signed(dDr, 1) + '</td>'
    + '<td class="' + cls(dNet) + '">' + signed(dNet, 1) + '</td></tr></tbody></table>';
}

function boxHtml(res) {
  const on = res.on;
  const label = '<div class="oo-label" style="margin-top:14px">On court, per 100 possessions</div>';
  if (on.poss <= 0 || !on.box) return label + '<p class="oo-explain">' + dash + '</p>';
  const per = on.box.per100;
  const stats = ['PTS', 'REB', 'AST', 'STL', 'BLK', 'TOV'].map(k => '<div class="oo-stat"><b>' + num(per[k], 1) + '</b><span>' + k + '</span></div>').join('');
  const shoot = ['2P', '3P', 'FT'].map(k => {
    const m = on.box.shooting[k][0];
    const a = on.box.shooting[k][1];
    return '<div class="oo-stat"><b>' + m + '/' + a + ' (' + (a > 0 ? Math.round(m / a * 100) + '%' : dash) + ')</b><span>' + k + '</span></div>';
  }).join('');
  return label + '<div class="oo-box">' + stats + '</div><div class="oo-box shoot">' + shoot + '</div>';
}
