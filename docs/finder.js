/* Game Finder page: form, season loading, results and history.
   The search model lives in finder-core.js, streaks in finder-streaks.js and the tables in finder-tables.js. */
(function () {
  'use strict';

  const FC = window.FinderCore;
  const FS = window.FinderStreaks;
  const FT = window.FinderTables;
  const DATA = 'data/finder/';
  const PAGE_SIZE = 100;
  const MIN_DEFAULT_GAMES = 10;
  const EXAMPLES_FROM = 2015;   // where the Real Madrid example starts

  const $ = id => document.getElementById(id);
  const esc = s => PlayerNames.escape(s);

  let seasons = [];
  let current = 0;
  let teams = [];
  let teamNames = {};          // code -> name for codes the site's TEAM_NAMES lacks
  let players = {};            // code -> "LAST, FIRST"
  const cache = new Map();     // season file -> promise of decoded rows
  let pickedCode = '';
  let who = 'player';          // the switches, as the form shows them
  let mode = 'games';
  let shownExamples = '';
  // { search, shown, failed } plus, for games, { rows, loaded, sorted, groups } and, for streaks, { runs, open }
  let state = null;
  let runId = 0;

  /* ---------- helpers ---------- */

  function playerName(code) { return players[code] || code; }
  function teamText(code) {
    return (typeof TEAM_NAMES !== 'undefined' && TEAM_NAMES[code]) || teamNames[code] || code;
  }
  const playerText = code => PlayerNames.full(playerName(code));
  function plural(n, one, many) { return FT.count(n) + ' ' + (n === 1 ? one : many); }
  const helpers = {
    esc,
    playerLink: code => PlayerLinks.link(playerName(code), null, { code }),
    playerName: code => PlayerNames.responsiveHtml(playerName(code)),
    playerText,
    teamLogo: code => TeamLogos.html(code, { size: 18 }),
    teamText,
    teamLink: (code, season, html) => ClubLinks.link(code, season, html),
    seasonLabel: y => seasonLabel(y),
    hasReplay: y => hasReplay(y),
    firstPbp: FIRST_PBP_SEASON,
    unknownStarter: UNKNOWN_STARTER,
    annulled: {},              // season -> codes of the clubs whose games the league annulled
    incomplete: {},            // season -> codes of the clubs without team figures
  };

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
    const stats = FC.statsFor(who);
    const row = document.createElement('div');
    row.className = 'cond-row';
    row.innerHTML =
      '<select class="c-stat" aria-label="Stat">' +
        Object.keys(stats).map(k => '<option value="' + k + '">' + esc(stats[k].label) + '</option>').join('') +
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
    $('f-player').value = code ? playerText(code) : '';
    $('f-clear').hidden = !code;
    hideSuggest();
    $('f-msg').textContent = '';
  }

  // Shows the switches, the fields that apply and the examples of one combination.
  function showCombination(s) {
    who = s.who;
    mode = s.mode;
    document.querySelectorAll('.finder-switches button').forEach(b => {
      b.setAttribute('aria-pressed', String(b.dataset.who ? b.dataset.who === who : b.dataset.mode === mode));
    });
    document.querySelectorAll('#finder-form [data-for]').forEach(el => {
      el.hidden = el.dataset.for === 'player' ? who !== 'player' : mode !== 'streaks';
    });
    if (shownExamples !== who + mode) {
      shownExamples = who + mode;
      buildExamples();
    }
  }

  function writeForm(s) {
    showCombination(s);
    setSelect($('f-from'), String(s.from));
    setSelect($('f-to'), String(s.to));
    document.querySelectorAll('#f-phases input').forEach(i => { i.checked = s.phases.indexOf(i.value) >= 0; });
    setSelect($('f-team'), s.team);
    setSelect($('f-opp'), s.opp);
    $('f-comp').value = s.comp;
    $('f-ha').value = s.ha;
    $('f-res').value = s.res;
    $('f-role').value = s.role;
    $('f-dd').checked = s.dd;
    $('f-td').checked = s.td;
    $('f-one').checked = s.one;
    $('f-active').checked = s.active;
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
    const player = who === 'player';
    const streaks = mode === 'streaks';
    return {
      who, mode, from, to, comp: $('f-comp').value,
      phases: Array.from(document.querySelectorAll('#f-phases input:checked')).map(i => i.value),
      team: $('f-team').value, opp: $('f-opp').value,
      ha: $('f-ha').value, res: $('f-res').value,
      role: player ? $('f-role').value : '',
      dd: player && $('f-dd').checked, td: player && $('f-td').checked,
      player: player ? pickedCode : '', conds,
      one: streaks && $('f-one').checked, active: streaks && $('f-active').checked,
      view: state && state.search.who === who ? state.search.view : 'games', sort: null,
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
  function loadSeason(y, subject) {
    const file = (subject === 'team' ? 'teams/' : '') + y + '.json';
    if (cache.has(file)) return cache.get(file);
    const p = (async () => {
      const res = await fetch(DATA + file);
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const json = await res.json();
      return subject === 'team' ? FC.decodeTeamSeason(json) : FC.decodeSeason(json);
    })();
    cache.set(file, p);
    p.catch(() => { if (cache.get(file) === p) cache.delete(file); });
    return p;
  }

  async function loadRange(search, onProgress) {
    const wanted = FC.seasonsInRange(search, seasons);
    let done = 0;
    const results = await Promise.all(wanted.map(async y => {
      try {
        const rows = await loadSeason(y, search.who);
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

  const latestSeason = () => Math.max(...seasons);
  function urlFor(s) { return location.pathname + '?' + FC.encodeSearch(s, latestSeason()); }
  function writeUrl(s, how) {
    if (how === 'push') history.pushState(null, '', urlFor(s));
    else if (how === 'replace') history.replaceState(null, '', urlFor(s));
  }

  async function show(next, historyMode, fold) {
    state = next;
    writeUrl(next.search, historyMode);
    setCollapsed(fold ? next.search : null);
    await renderResults();
  }

  // Loads, searches and renders; a later call wins. `fold`: on phones, replace the form with a one-line summary.
  // `fallback`: take the season before when the latest one has few games to show.
  async function runSearch(search, historyMode, { fold = true, fallback = false } = {}) {
    const id = ++runId;
    state = null;
    const streaks = search.mode === 'streaks';
    // Nothing is searched, and the form stays open to choose from.
    if (streaks && !FS.hasKeep(search)) { await show({ search }, historyMode, false); return; }

    $('results').innerHTML = '<p class="result-status" id="status"></p>';
    // Fold now, not after the seasons load, so the form doesn't sit open and then jump.
    if (fold) setCollapsed(search);
    const progress = (n, m) => {
      if (id === runId) { const el = $('status'); if (el) el.textContent = 'Loading ' + n + ' of ' + m + ' seasons'; }
    };
    let loaded = await loadRange(search, progress);
    if (id !== runId) return;
    if (streaks) {
      // A run could be joined across a season that did not load, so none is listed then.
      const runs = loaded.failed.length ? [] : FS.findStreaks(loaded.rows, search, latestSeason());
      await show({ search, runs, rules: FT.streakRules(search, loaded.rows), failed: loaded.failed, shown: PAGE_SIZE, open: new Set() }, historyMode, fold);
      return;
    }
    let rows = FC.filterRows(loaded.rows, search);
    const earlier = fallback && rows.length < MIN_DEFAULT_GAMES ? FC.fallbackSearch(search, seasons) : null;
    if (earlier) {
      search = earlier;
      writeForm(search);
      loaded = await loadRange(search, progress);
      if (id !== runId) return;
      rows = FC.filterRows(loaded.rows, search);
    }
    await show({ search, rows, failed: loaded.failed, loaded: loaded.loaded, sorted: null, groups: null, shown: PAGE_SIZE },
      historyMode, fold);
  }

  /* ---------- phone: collapsed form ---------- */

  const phoneMq = window.matchMedia('(max-width: 640px)');
  function setCollapsed(search) {
    const fold = !!search && phoneMq.matches;
    if (fold) {
      $('f-summary-text').textContent = FC.summarizeSearch(search, {
        season: seasonLabel,
        team: teamText,
        player: playerText,
      });
    }
    $('finder-form').classList.toggle('collapsed', fold);
    document.querySelector('.finder-page').classList.toggle('folded', fold);
  }
  function expandForm() {
    setCollapsed(null);
    $('f-from').focus();
  }

  // Runs the default of one combination.
  async function runDefault(subject, kind, historyMode) {
    const dflt = FC.defaultSearch(seasons, current, subject, kind);
    setCollapsed(null);
    writeForm(dflt);
    await runSearch(dflt, historyMode, { fold: false, fallback: kind === 'games' });
  }

  // A switch takes what the form holds over to the new combination.
  async function onSwitch(subject, kind) {
    if (subject === who && kind === mode) return;
    const next = FC.switchSearch(readForm(), subject, kind, seasons, current);
    const dflt = FC.defaultSearch(seasons, current, subject, kind);
    if (FC.encodeSearch(next) === FC.encodeSearch(dflt)) { await runDefault(subject, kind, 'push'); return; }
    writeForm(next);
    await runSearch(next, 'push');
  }

  async function onSubmit(ev) {
    if (ev) ev.preventDefault();
    const text = $('f-player').value.trim();
    if (who === 'player' && text && !pickedCode) {
      const hits = matchPlayers(text);
      const want = text.toLowerCase();
      const exact = hits.filter(c => playerText(c).toLowerCase() === want);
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

  async function renderResults() {
    const st = state;
    try { await Promise.all([PlayerLinks.ready, ClubLinks.ready]); } catch (e) { /* links fall back to plain text */ }
    if (!st || st !== state) return;
    $('results').innerHTML = st.search.mode === 'streaks' ? streakResults(st) : gameResults(st);
  }

  function gameResults(st) {
    const s = st.search;
    const games = st.rows.length;
    const team = s.who === 'team';
    const grouped = team ? 'teams' : 'players';
    let html = '';
    if (st.loaded || !st.failed.length) {
      const subjects = new Set(st.rows.map(r => r.p)).size;
      const text = games ? plural(games, 'game', 'games') + ' by ' +
        plural(subjects, team ? 'team' : 'player', grouped) : 'No games match';
      const button = (view, label) => '<button type="button" data-view="' + view + '" aria-pressed="' + (s.view === view) +
        '" class="' + (s.view === view ? 'active' : '') + '">' + label + '</button>';
      html += '<div class="result-bar"><div class="result-summary">' + esc(text) + '</div>' +
        '<div class="view-toggle" role="group" aria-label="View">' +
        button('games', 'Games') + button(grouped, team ? 'Teams' : 'Players') + '</div></div>';
    }
    st.failed.forEach(y => { html += '<div class="result-fails">' + esc(seasonLabel(y)) + ' could not be loaded</div>'; });
    const annulledNote = FT.sourceNote(st.rows, s.view === grouped, s.view !== grouped) + FT.leftOutNote(s, helpers) + FT.teamGapNote(s, helpers) +
      FT.incompleteNote(s, helpers.incomplete, helpers) + FT.sienaNote(st.rows, s, helpers) + FT.noSuproNote(s, helpers) + FT.pmNote(s, helpers) + FT.annulledNote(s, helpers.annulled, helpers);
    if (!games) return html + annulledNote;
    if (s.view === grouped) {
      if (!st.groups) st.groups = FC.groupBySubject(st.rows, s);
      html += FT.groupsTable(st.groups, s, st.shown, helpers);
    } else {
      const sort = s.sort || FC.defaultSort(s);
      if (!st.sorted) st.sorted = FC.sortRows(st.rows, sort);
      html += FT.gamesTable(st.sorted, s, sort, st.shown, helpers);
    }
    return html + annulledNote;
  }

  function streakResults(st) {
    const s = st.search;
    const message = text => '<p class="result-status">' + esc(text) + '</p>';
    if (!FS.hasKeep(s)) return message('Choose what the streak must keep: a stat condition, a milestone or a result.');
    if (st.failed.length) {
      const missing = esc(st.failed.map(seasonLabel).join(', '));
      return '<div class="result-fails">' + missing + ' could not be loaded</div>' +
        message('No streaks are listed, because a streak could be joined across the gap.') +
        '<button type="button" class="btn-more" id="f-retry">Retry</button>';
    }
    const title = FS.describe(s, {
      season: seasonLabel, team: teamText, player: playerText,
      first: Math.min(...seasons), last: Math.max(...seasons),
    });
    const annulledNote = FT.sourceNote([].concat(...st.runs.map(r => r.games)), true) + FT.leftOutNote(s, helpers) +
      FT.teamGapNote(s, helpers) + FT.incompleteNote(s, helpers.incomplete, helpers) + FT.sienaNote([].concat(...st.runs.map(r => r.games)), s, helpers) + FT.noSuproNote(s, helpers) + FT.pmNote(s, helpers) + FT.annulledNote(s, helpers.annulled, helpers);
    let html = '<div class="result-bar"><div><h2 class="streak-title">' + esc(title) + '</h2>';
    if (!st.runs.length) {
      return html + '</div></div>' + message(FT.noStreaksText(s, latestSeason(), helpers)) + annulledNote;
    }
    html += '<div class="result-status">' + esc([plural(st.runs.length, 'streak', 'streaks'), st.rules].filter(Boolean).join('. ')) + '</div></div></div>';
    return html + FT.streaksTable(st.runs, s, st.shown, st.open, helpers) +
      FT.streakNote(seasonLabel(Math.min(...seasons)), helpers) + annulledNote;
  }

  // The button goes away while loading: keep the keyboard focus on the results, then on a new Retry button.
  async function retry() {
    const results = $('results');
    results.focus();
    await runSearch(state.search, 'none');
    const again = $('f-retry');
    if (again && document.activeElement === results) again.focus();
  }

  // Adds or removes the games under one streak, leaving the rest of the table (and the focus) alone.
  function toggleStreak(button) {
    const i = Number(button.dataset.run);
    const row = button.closest('tr');
    const opening = !state.open.has(i);
    if (opening) {
      state.open.add(i);
      row.insertAdjacentHTML('afterend', FT.streakGamesRow(state.runs[i], i, state.search, helpers));
    } else {
      state.open.delete(i);
      row.nextElementSibling.remove();
    }
    button.setAttribute('aria-expanded', String(opening));
  }

  /* ---------- examples ---------- */

  const cond = (stat, val, op = 'ge') => ({ stat, op, val });
  // Per combination; each starts from a search over every season with nothing chosen.
  function examples() {
    const lo = Math.min.apply(null, seasons);
    return {
      playergames: [
        ['40-point games', { conds: [cond('pts', 40)] }],
        ['30+ in a Final Four', { phases: ['FF'], conds: [cond('pts', 30)] }],
        ['Triple-doubles', { td: true }],
        ['10+ assists off the bench', { role: 'bench', conds: [cond('ast', 10)] }],
        ['Most 25-point playoff games', { phases: ['PI', 'PO', 'FF'], conds: [cond('pts', 25)], view: 'players' }],
        ['20 & 10 vs Real Madrid since ' + EXAMPLES_FROM,
          { opp: 'MAD', from: Math.max(EXAMPLES_FROM, lo), conds: [cond('pts', 20), cond('reb', 10)] }],
      ],
      teamgames: [
        ['Biggest road wins', { ha: 'away', res: 'W', conds: [cond('mar', 30)] }],
        ['110+ points in a loss', { res: 'L', conds: [cond('pts', 110)] }],
        ['20+ threes', { conds: [cond('fg3m', 20)] }],
        ['30+ assists', { conds: [cond('ast', 30)] }],
        ['Opponent held to 45 or fewer', { conds: [cond('op', 45, 'le')] }],
        ['Biggest Final Four wins', { phases: ['FF'], res: 'W', conds: [cond('mar', 15)] }],
      ],
      playerstreaks: [
        ['20+ points', { conds: [cond('pts', 20)] }],
        ['10+ points, still going', { conds: [cond('pts', 10)], active: true }],
        ['Games with a three', { conds: [cond('fg3m', 1)] }],
        ['Double-doubles in a row', { dd: true }],
        ['Longest winning runs', { res: 'W' }],
        ['5+ assists', { conds: [cond('ast', 5)] }],
      ],
      teamstreaks: [
        ['Longest winning runs', { res: 'W' }],
        ['Home wins in a row', { res: 'W', ha: 'home' }],
        ['Road wins in a row', { res: 'W', ha: 'away' }],
        ['90+ points', { conds: [cond('pts', 90)] }],
        ['Longest losing runs', { res: 'L' }],
        ['Winning runs still going', { res: 'W', active: true }],
      ],
    }[who + mode];
  }
  function buildExamples() {
    const box = $('examples');
    box.querySelectorAll('button').forEach(b => b.remove());
    examples().forEach(([label, choice]) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.className = 'example-chip';
      b.textContent = label;
      b.addEventListener('click', () => {
        const base = FC.decodeSearch('who=' + who + '&mode=' + mode, seasons, current);
        const s = Object.assign(base, choice);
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

    document.querySelector('.finder-switches').addEventListener('click', ev => {
      const b = ev.target.closest('button');
      if (b) onSwitch(b.dataset.who || who, b.dataset.mode || mode);
    });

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
      if (ev.target.closest('#f-retry')) { retry(); return; }
      const toggle = ev.target.closest('.streak-toggle');
      if (toggle) { toggleStreak(toggle); return; }
      const th = ev.target.closest('th[data-sort]');
      if (th) { sortBy(th.dataset.sort); return; }
      const pick = ev.target.closest('[data-pick]');
      if (pick) {
        const chosen = state.search.who === 'team' ? { team: pick.dataset.pick } : { player: pick.dataset.pick };
        const s = Object.assign({}, state.search, chosen, { view: 'games', sort: null });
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
    if (!FC.hasSearchParams(location.search)) { await runDefault('player', 'games', 'replace'); return; }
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
      helpers.annulled = index.annulled || {};
      helpers.incomplete = index.incomplete || {};
      players = names || {};
      if (!seasons.length) throw new Error('no seasons');
    } catch (e) {
      console.error('Game Finder data load failed', e);
      $('results').innerHTML = ErrorState.loadFailed();
      return;
    }
    buildForm();
    bindEvents();
    await restoreFromUrl();
  }

  init();
})();
