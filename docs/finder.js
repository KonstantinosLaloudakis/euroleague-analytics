/* Game Finder page: form, season loading, rendering and history.
   Pure logic (filter, sort, group, URL encoding) lives in finder-core.js. */
(function () {
  'use strict';

  const FC = window.FinderCore;
  const DATA = 'data/finder/';
  const PAGE_SIZE = 100;
  const MIN_DEFAULT_GAMES = 10;
  const EXAMPLES_FROM = 2015;   // the "since 2015" example's own start

  const $ = id => document.getElementById(id);
  const esc = s => PlayerNames.escape(s);
  const statLabel = k => FC.STATS[k].label;

  let seasons = [];
  let current = 0;
  let teams = [];
  let teamNames = {};          // code -> name for codes the site's TEAM_NAMES lacks
  let players = {};            // code -> "LAST, FIRST"
  const cache = new Map();     // season -> promise of decoded rows
  let pickedCode = '';
  let state = null;            // { search, rows, failed, loaded, sorted, groups, shown }
  let runId = 0;

  /* ---------- helpers ---------- */

  function fmtMin(sec) {
    if (sec == null) return '\u2014';
    const total = Math.round(sec);
    const m = Math.floor(total / 60);
    const s = total - m * 60;
    return m + ':' + (s < 10 ? '0' : '') + s;
  }
  function fmtStat(key, row) {
    if (key === 'min') return fmtMin(row.sec);
    const v = row[key];
    return v == null ? '\u2014' : String(v);
  }
  function playerName(code) { return players[code] || code; }
  function teamText(code) {
    return (typeof TEAM_NAMES !== 'undefined' && TEAM_NAMES[code]) || teamNames[code] || code;
  }
  function teamCell(code) {
    return '<span class="team-cell">' + TeamLogos.html(code, { size: 18 }) + '<span>' + esc(code) + '</span></span>';
  }
  function plural(n, one, many) { return n + ' ' + (n === 1 ? one : many); }

  function options(select, items, keepFirst) {
    const first = keepFirst ? select.options[0].outerHTML : '';
    select.innerHTML = first + items.map(([v, t]) => '<option value="' + esc(v) + '">' + esc(t) + '</option>').join('');
  }
  function setSelect(select, value) {
    if (value && !Array.from(select.options).some(o => o.value === value)) {
      select.insertAdjacentHTML('beforeend', '<option value="' + esc(value) + '">' + esc(teamText(value)) + '</option>');
    }
    select.value = value;
  }

  /* ---------- form ---------- */

  function buildForm() {
    const yearOpts = seasons.map(y => [String(y), seasonLabel(y)]);
    options($('f-from'), yearOpts);
    options($('f-to'), yearOpts);
    $('f-phases').innerHTML = FC.PHASES.map(p =>
      '<label><input type="checkbox" name="ph" value="' + p + '"> ' + esc(FC.PHASE_LABELS[p]) + '</label>').join('');
    const teamOpts = teams.map(c => [c, teamText(c)]).sort((a, b) => a[1].localeCompare(b[1]));
    ['f-team', 'f-opp'].forEach(id => {
      $(id).innerHTML = '<option value="">Any</option>';
      options($(id), teamOpts, true);
    });
  }

  function addCondRow(c) {
    const row = document.createElement('div');
    row.className = 'cond-row';
    row.innerHTML =
      '<select class="c-stat" aria-label="Stat">' +
        Object.keys(FC.STATS).map(k => '<option value="' + k + '">' + esc(statLabel(k)) + '</option>').join('') +
      '</select>' +
      '<select class="c-op" aria-label="Comparator"><option value="ge">\u2265</option><option value="le">\u2264</option></select>' +
      '<input type="number" class="c-val" step="any" aria-label="Value">' +
      '<button type="button" class="c-del" aria-label="Remove condition">\u2715</button>';
    if (c) {
      row.querySelector('.c-stat').value = c.stat;
      row.querySelector('.c-op').value = c.op;
      row.querySelector('.c-val').value = c.val;
    }
    row.querySelector('.c-del').addEventListener('click', () => { row.remove(); syncAdd(); });
    $('f-conds').appendChild(row);
    syncAdd();
    return row;
  }
  function syncAdd() {
    $('f-add').hidden = $('f-conds').children.length >= FC.MAX_CONDS;
  }

  function setPlayer(code) {
    pickedCode = code || '';
    $('f-player').value = code ? PlayerNames.full(playerName(code)) : '';
    $('f-clear').hidden = !code;
    hideSuggest();
    $('f-msg').textContent = '';
  }

  function writeForm(s) {
    setSelect($('f-from'), String(s.from));
    setSelect($('f-to'), String(s.to));
    document.querySelectorAll('#f-phases input').forEach(i => { i.checked = s.phases.indexOf(i.value) >= 0; });
    setSelect($('f-team'), s.team);
    setSelect($('f-opp'), s.opp);
    $('f-ha').value = s.ha;
    $('f-res').value = s.res;
    $('f-role').value = s.role;
    $('f-dd').checked = s.dd;
    $('f-td').checked = s.td;
    setPlayer(s.player);
    $('f-conds').innerHTML = '';
    s.conds.forEach(addCondRow);
    syncAdd();
  }

  function readForm() {
    let from = Number($('f-from').value);
    let to = Number($('f-to').value);
    if (from > to) { const t = from; from = to; to = t; $('f-from').value = String(from); $('f-to').value = String(to); }
    const conds = [];
    $('f-conds').querySelectorAll('.cond-row').forEach(r => {
      const raw = r.querySelector('.c-val').value;
      if (raw.trim() === '' || !Number.isFinite(Number(raw))) return;
      conds.push({ stat: r.querySelector('.c-stat').value, op: r.querySelector('.c-op').value, val: Number(raw) });
    });
    return {
      from, to,
      phases: Array.from(document.querySelectorAll('#f-phases input:checked')).map(i => i.value),
      team: $('f-team').value, opp: $('f-opp').value,
      ha: $('f-ha').value, res: $('f-res').value, role: $('f-role').value,
      dd: $('f-dd').checked, td: $('f-td').checked,
      player: pickedCode, conds,
      view: state ? state.search.view : 'games', sort: null,
    };
  }

  /* ---------- player suggestions ---------- */

  function matchPlayers(text) {
    const out = [];
    for (const code of Object.keys(players)) {
      if (PlayerNames.matches(players[code], text)) out.push(code);
    }
    return out;
  }
  function hideSuggest() {
    $('f-suggest').hidden = true;
    $('f-player').setAttribute('aria-expanded', 'false');
  }
  function showSuggest() {
    const text = $('f-player').value.trim();
    const list = $('f-suggest');
    if (!text || pickedCode) { hideSuggest(); return; }
    const hits = matchPlayers(text).slice(0, 8);
    if (!hits.length) { hideSuggest(); return; }
    list.innerHTML = hits.map(c =>
      '<li role="option" data-code="' + esc(c) + '">' + esc(PlayerNames.full(players[c])) + '</li>').join('');
    list.hidden = false;
    $('f-player').setAttribute('aria-expanded', 'true');
  }

  /* ---------- loading ---------- */

  // Caches the promise so overlapping searches share one fetch; a failure is dropped so it can be retried.
  function loadSeason(y) {
    if (cache.has(y)) return cache.get(y);
    const p = (async () => {
      const res = await fetch(DATA + y + '.json');
      if (!res.ok) throw new Error('HTTP ' + res.status);
      return FC.decodeSeason(await res.json());
    })();
    cache.set(y, p);
    p.catch(() => { if (cache.get(y) === p) cache.delete(y); });
    return p;
  }

  async function loadRange(search, onProgress) {
    const wanted = FC.seasonsInRange(search, seasons);
    let done = 0;
    const results = await Promise.all(wanted.map(async y => {
      try {
        const rows = await loadSeason(y);
        return { y, rows };
      } catch (e) {
        return { y, rows: null };
      } finally {
        done++;
        onProgress(done, wanted.length);
      }
    }));
    return {
      rows: [].concat(...results.filter(r => r.rows).map(r => r.rows)),
      failed: results.filter(r => !r.rows).map(r => r.y),
      loaded: results.filter(r => r.rows).length,
    };
  }

  /* ---------- searching ---------- */

  function urlFor(s) { return location.pathname + '?' + FC.encodeSearch(s); }
  function writeUrl(s, mode) {
    if (mode === 'push') history.pushState(null, '', urlFor(s));
    else if (mode === 'replace') history.replaceState(null, '', urlFor(s));
  }

  // Loads and filters; renders the result unless `quiet`. Returns the new state, or null if superseded.
  async function execute(search, historyMode, quiet, fold) {
    const id = ++runId;
    if (!quiet) {
      $('results').innerHTML = '<p class="result-status" id="status"></p>';
      // Fold now, not after the seasons load, so the form doesn't sit open and then jump.
      if (fold) setCollapsed(search);
    }
    const progress = (n, m) => {
      if (id === runId && !quiet) { const el = $('status'); if (el) el.textContent = 'Loading ' + n + ' of ' + m + ' seasons'; }
    };
    const loaded = await loadRange(search, progress);
    if (id !== runId) return null;
    const rows = FC.filterRows(loaded.rows, search);
    const next = { search, rows, failed: loaded.failed, loaded: loaded.loaded, sorted: null, groups: null, shown: PAGE_SIZE };
    if (!quiet) {
      state = next;
      writeUrl(search, historyMode);
      setCollapsed(fold ? search : null);
      await renderResults();
    }
    return next;
  }

  // fold: on phones, replace the form with a one-line summary of this search.
  async function runSearch(search, historyMode, fold) {
    return execute(search, historyMode, false, fold !== false);
  }

  /* ---------- phone: collapsed form ---------- */

  const phoneMq = window.matchMedia('(max-width: 640px)');
  function setCollapsed(search) {
    const fold = !!search && phoneMq.matches;
    if (fold) {
      $('f-summary-text').textContent = FC.summarizeSearch(search, {
        season: seasonLabel,
        team: teamText,
        player: c => PlayerNames.full(playerName(c)),
      });
    }
    $('finder-form').classList.toggle('collapsed', fold);
    document.querySelector('.finder-page').classList.toggle('folded', fold);
  }
  function expandForm() {
    setCollapsed(null);
    $('f-from').focus();
  }

  async function runDefault() {
    const dflt = FC.defaultSearch(seasons, current);
    setCollapsed(null);
    writeForm(dflt);
    const first = await execute(dflt, 'none', true);
    if (!first) return;
    const fb = first.rows.length < MIN_DEFAULT_GAMES ? FC.fallbackSearch(dflt, seasons) : null;
    const chosen = fb || dflt;
    if (fb) writeForm(fb);
    await runSearch(chosen, 'replace', false);
  }

  async function onSubmit(ev) {
    if (ev) ev.preventDefault();
    const text = $('f-player').value.trim();
    if (text && !pickedCode) {
      const hits = matchPlayers(text);
      const want = text.toLowerCase();
      const exact = hits.filter(c => PlayerNames.full(playerName(c)).toLowerCase() === want);
      if (exact.length === 1) setPlayer(exact[0]);
      else if (hits.length === 1) setPlayer(hits[0]);
      else {
        $('f-msg').textContent = 'Pick a player from the list';
        showSuggest();
        return;
      }
    }
    $('f-msg').textContent = '';
    hideSuggest();
    await runSearch(readForm(), 'push');
  }

  /* ---------- rendering ---------- */

  const BASE_COLS = ['pts', 'reb', 'ast', 'stl', 'blk', 'fg3m', 'pir', 'pm'];

  function gameColumns(search) {
    const extra = [];
    search.conds.forEach(c => {
      if (BASE_COLS.indexOf(c.stat) < 0 && c.stat !== 'min' && extra.indexOf(c.stat) < 0) extra.push(c.stat);
    });
    const cols = [
      { key: 'date', label: 'Date', left: true, sortable: true,
        html: r => '<a href="replay.html?season=' + r.season + '&game=' + encodeURIComponent(r.gc) + '">' + esc(FC.formatDate(r.date)) + '</a>' },
      { key: 'p', label: 'Player', left: true, sortable: false,
        html: r => PlayerLinks.link(playerName(r.p), null, { code: r.p }) },
      { key: 'team', label: 'Team', left: true, sortable: true, html: r => teamCell(r.team) },
      { key: 'opp', label: 'Opp', left: true, sortable: true,
        html: r => '<span class="opp-cell">' + (r.home ? '' : '<span>@</span>') + TeamLogos.html(r.opp, { size: 18 }) + '<span>' + esc(r.opp) + '</span></span>' },
      { key: 'won', label: 'Result', left: true, sortable: true,
        html: r => '<span class="' + (r.won ? 'res-w' : 'res-l') + '">' + (r.won ? 'W' : 'L') + ' ' + r.tp + '-' + r.op + '</span>' },
      { key: 'st', label: 'GS', sortable: true, html: r => (r.st ? '\u2713' : '') },
      { key: 'min', label: 'MIN', sortable: true, html: r => fmtMin(r.sec) },
    ];
    BASE_COLS.concat(extra).forEach(k => {
      cols.push({ key: k, label: statLabel(k), sortable: true, strong: k === 'pts', html: r => esc(fmtStat(k, r)) });
    });
    return cols;
  }

  function gamesTable(st) {
    const s = st.search;
    const sort = s.sort || FC.defaultSort(s);
    if (!st.sorted) st.sorted = FC.sortRows(st.rows, sort);
    const cols = gameColumns(s);
    const head = cols.map(c => {
      const on = sort.key === c.key;
      const arrow = on ? (sort.dir === 'asc' ? ' \u25B2' : ' \u25BC') : '';
      return '<th class="' + (c.left ? 'l ' : '') + (c.sortable ? 'sortable ' : '') + (on ? 'sorted' : '') + '"' +
        (c.sortable ? ' data-sort="' + c.key + '" tabindex="0" aria-sort="' + (on ? (sort.dir === 'asc' ? 'ascending' : 'descending') : 'none') + '"' : '') +
        '>' + esc(c.label) + arrow + '</th>';
    }).join('');
    const body = st.sorted.slice(0, st.shown).map(r =>
      '<tr>' + cols.map(c => '<td class="' + (c.left ? 'l' : '') + (c.strong ? ' key' : '') + '">' + c.html(r) + '</td>').join('') + '</tr>').join('');
    return tableHtml(head, body, st.sorted.length, 'data-sticky-cols="2"');
  }

  function playersTable(st) {
    const s = st.search;
    if (!st.groups) st.groups = FC.groupByPlayer(st.rows, s);
    const stat = s.conds.length ? s.conds[0].stat : 'pts';
    const head = ['Player', 'Games', 'First', 'Last', 'Best ' + statLabel(stat)].map((t, i) =>
      '<th class="' + (i === 0 ? 'l' : '') + '">' + esc(t) + '</th>').join('');
    const body = st.groups.slice(0, st.shown).map(g =>
      '<tr><td class="l"><button type="button" class="pick-player" data-p="' + esc(g.p) + '">' +
      PlayerNames.responsiveHtml(playerName(g.p)) + '</button></td>' +
      '<td class="key">' + g.games + '</td><td>' + esc(FC.formatDate(g.first)) + '</td><td>' + esc(FC.formatDate(g.last)) + '</td>' +
      '<td>' + esc(stat === 'min' ? fmtMin(g.best * 60) : String(g.best)) + '</td></tr>').join('');
    return tableHtml(head, body, st.groups.length, 'data-sticky-cols="1"');
  }

  function tableHtml(head, body, total, stickyAttr) {
    const shown = Math.min(total, state.shown);
    return '<div class="finder-card"><div class="table-scroll scroll-x"><table class="finder-table" ' + stickyAttr + '><thead><tr>' + head +
      '</tr></thead><tbody>' + body + '</tbody></table></div>' +
      (total > shown ? '<div class="more-wrap"><button type="button" class="btn-more" id="f-more">Show more (' +
        shown + ' of ' + total + ')</button></div>' : '') + '</div>';
  }

  async function renderResults() {
    try { await PlayerLinks.ready; } catch (e) { /* links fall back to plain text */ }
    if (!state) return;
    const st = state;
    const games = st.rows.length;
    const byPlayers = new Set(st.rows.map(r => r.p)).size;
    let html = '';
    if (st.loaded || !st.failed.length) {
      const text = games ? plural(games, 'game', 'games') + ' by ' + plural(byPlayers, 'player', 'players') : 'No games match';
      html += '<div class="result-bar"><div class="result-summary">' + esc(text) + '</div>' +
        '<div class="view-toggle" role="group" aria-label="View">' +
        '<button type="button" data-view="games" class="' + (st.search.view === 'games' ? 'active' : '') + '">Games</button>' +
        '<button type="button" data-view="players" class="' + (st.search.view === 'players' ? 'active' : '') + '">Players</button></div></div>';
    }
    st.failed.forEach(y => { html += '<div class="result-fails">' + esc(seasonLabel(y)) + ' could not be loaded</div>'; });
    if (games) html += st.search.view === 'players' ? playersTable(st) : gamesTable(st);
    $('results').innerHTML = html;
  }

  /* ---------- examples ---------- */

  function exampleBase() {
    return FC.decodeSearch('', seasons, current);
  }
  function examples() {
    const lo = Math.min.apply(null, seasons);
    return [
      ['40-point games', s => { s.conds = [{ stat: 'pts', op: 'ge', val: 40 }]; }],
      ['30+ in a Final Four', s => { s.phases = ['FF']; s.conds = [{ stat: 'pts', op: 'ge', val: 30 }]; }],
      ['Triple-doubles', s => { s.td = true; }],
      ['10+ assists off the bench', s => { s.role = 'bench'; s.conds = [{ stat: 'ast', op: 'ge', val: 10 }]; }],
      ['Most 25-point playoff games', s => {
        s.phases = ['PI', 'PO', 'FF']; s.conds = [{ stat: 'pts', op: 'ge', val: 25 }]; s.view = 'players';
      }],
      ['20 & 10 vs Real Madrid since ' + EXAMPLES_FROM, s => {
        s.opp = 'MAD'; s.from = Math.max(EXAMPLES_FROM, lo);
        s.conds = [{ stat: 'pts', op: 'ge', val: 20 }, { stat: 'reb', op: 'ge', val: 10 }];
      }],
    ];
  }
  function buildExamples() {
    const box = $('examples');
    examples().forEach(([label, apply]) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'example-chip';
      b.textContent = label;
      b.addEventListener('click', () => {
        const s = exampleBase();
        apply(s);
        writeForm(s);
        runSearch(s, 'push');
      });
      box.appendChild(b);
    });
  }

  /* ---------- events ---------- */

  function bindEvents() {
    $('finder-form').addEventListener('submit', onSubmit);
    $('f-edit').addEventListener('click', expandForm);
    $('f-add').addEventListener('click', () => {
      if ($('f-conds').children.length < FC.MAX_CONDS) addCondRow({ stat: 'pts', op: 'ge', val: '' });
    });

    const input = $('f-player');
    input.addEventListener('input', () => {
      if (pickedCode) pickedCode = '';
      $('f-msg').textContent = '';
      $('f-clear').hidden = !input.value;
      showSuggest();
    });
    input.addEventListener('keydown', ev => {
      if (ev.key === 'Escape') hideSuggest();
    });
    input.addEventListener('blur', () => setTimeout(hideSuggest, 150));
    $('f-suggest').addEventListener('mousedown', ev => {
      const li = ev.target.closest('li');
      if (!li) return;
      ev.preventDefault();
      setPlayer(li.dataset.code);
    });
    $('f-clear').addEventListener('click', () => { setPlayer(''); input.focus(); });

    $('results').addEventListener('click', ev => {
      if (!state) return;
      const viewBtn = ev.target.closest('[data-view]');
      if (viewBtn) {
        state.search.view = viewBtn.dataset.view;
        state.shown = PAGE_SIZE;
        writeUrl(state.search, 'replace');
        renderResults();
        return;
      }
      if (ev.target.closest('#f-more')) { state.shown += PAGE_SIZE; renderResults(); return; }
      const th = ev.target.closest('th[data-sort]');
      if (th) { sortBy(th.dataset.sort); return; }
      const pick = ev.target.closest('.pick-player');
      if (pick) {
        const s = Object.assign({}, state.search, { player: pick.dataset.p, view: 'games', sort: null });
        writeForm(s);
        runSearch(s, 'push');
      }
    });
    $('results').addEventListener('keydown', ev => {
      const th = ev.target.closest && ev.target.closest('th[data-sort]');
      if (th && (ev.key === 'Enter' || ev.key === ' ')) { ev.preventDefault(); sortBy(th.dataset.sort); }
    });

    window.addEventListener('popstate', () => { restoreFromUrl(); });
  }

  function sortBy(key) {
    const s = state.search;
    const cur = s.sort || FC.defaultSort(s);
    const dir = cur.key === key ? (cur.dir === 'asc' ? 'desc' : 'asc') : (key === 'team' || key === 'opp' ? 'asc' : 'desc');
    s.sort = { key, dir };
    state.sorted = null;
    state.shown = PAGE_SIZE;
    writeUrl(s, 'replace');
    renderResults();
  }

  async function restoreFromUrl() {
    if (!FC.hasSearchParams(location.search)) { await runDefault(); return; }
    const s = FC.decodeSearch(location.search, seasons, current);
    if (teams.indexOf(s.team) < 0) s.team = '';
    if (teams.indexOf(s.opp) < 0) s.opp = '';
    if (s.player && !Object.prototype.hasOwnProperty.call(players, s.player)) s.player = '';
    writeForm(s);
    await runSearch(s, 'none');
  }

  /* ---------- start ---------- */

  async function getJson(name) {
    const res = await fetch(DATA + name);
    if (!res.ok) throw new Error(name + ': HTTP ' + res.status);
    return res.json();
  }

  async function init() {
    try {
      const [index, names] = await Promise.all([getJson('index.json'), getJson('players.json')]);
      seasons = (index.seasons || []).slice().sort((a, b) => a - b);
      current = index.current;
      teams = index.teams || [];
      teamNames = index.names || {};
      players = names || {};
      if (!seasons.length) throw new Error('no seasons');
    } catch (e) {
      console.error('Game Finder data load failed', e);
      $('results').innerHTML = ErrorState.loadFailed();
      return;
    }
    buildForm();
    buildExamples();
    bindEvents();
    await restoreFromUrl();
  }

  init();
})();
