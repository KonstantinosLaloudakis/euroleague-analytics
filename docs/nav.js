/* Site navigation: menu data, pure search helpers, and (in a browser) the
   rendering of <nav id="site-nav"> plus the player/team/coach search box.
   Every page includes it right after its empty <nav> placeholder, so the bar is
   built synchronously before the rest of the page renders.
   Wrapped in an IIFE so it defines no browser globals (it reads PlayerNames from
   names.js at render time); loads as a classic script or a CommonJS module,
   where the DOM part is skipped. */

(function () {
  'use strict';

  // text = the page's name (its <h1> too: tests/test_nav_pages.py), desc = what a visitor finds there,
  // words = what else people may type in the search box to find the page.
  const NAV_GROUPS = [
    { label: 'Season', links: [
      { href: 'index.html', text: 'Season Hub',
        desc: 'Results, standings, playoff odds and forecasts',
        words: 'standings table playoff odds forecasts predictions oracle power ratings rankings elo results schedule' },
      { href: 'next-round.html', text: 'Next Round',
        desc: 'What each game of the next round is worth',
        words: 'previews fixtures schedule stakes' },
      { href: 'recap.html', text: 'Game Recap',
        desc: 'Results and box scores, round by round',
        words: 'results box scores' },
      { href: 'mvp.html', text: 'MVP Race',
        desc: 'Who leads the race, and why',
        words: 'ladder' },
      { href: 'playoffs.html', text: 'Playoffs',
        desc: 'Play out the bracket yourself',
        words: 'bracket simulator play-in' },
      { href: 'title-race.html', text: 'Title Race',
        desc: 'How title chances moved through the playoffs',
        words: 'championship chances odds' },
      { href: 'starts.html', text: 'Is It Real Yet?',
        desc: 'What teams with a similar start did next',
        words: 'starts records' },
      { href: 'how-the-game-changed.html', text: 'How the Game Changed',
        desc: 'League trends and averages since 2000-01',
        words: 'averages eras history threes scoring trends evolution' },
    ] },
    { label: 'Teams', links: [
      { href: 'team.html', text: 'Team Deep-Dive',
        desc: 'One team this season: form, splits and fixtures',
        words: 'fixtures form stats rotation' },
      { href: 'clubs.html', text: 'Clubs',
        desc: 'Every club’s story since 1991-92',
        words: 'club history' },
      { href: 'coaches.html', text: 'Coaches',
        desc: 'Every head coach: record, style and decisions',
        words: 'coach coaching' },
      { href: 'transfers.html', text: 'Transfers',
        desc: 'Who signed whom, and how it turned out',
        words: 'signings moves trades' },
      { href: 'pace.html', text: 'Pace',
        desc: 'How fast teams play, season by season',
        words: 'possessions tempo' },
      { href: 'possession-starts.html', text: 'How Possessions Start',
        desc: 'What a steal, a rebound or a timeout is worth',
        words: 'steals rebounds' },
      { href: 'the-bonus.html', text: 'The Bonus',
        desc: 'What a team’s fifth foul changes',
        words: 'team fouls free throws penalty limit' },
      { href: 'h2h.html', text: 'Head-to-Head',
        desc: 'Two teams side by side, and their history',
        words: 'h2h vs versus rivalry matchup compare teams' },
      { href: 'game-control.html', text: 'Game Control',
        desc: 'Who controls games, and who makes them dramatic',
        words: 'gci index drama comebacks' },
      { href: 'timeouts.html', text: 'Timeouts',
        desc: 'Do timeouts stop runs?',
        words: 'icing' },
      { href: 'lineups.html', text: 'Lineups',
        desc: 'The best five-man lineups and pairs',
        words: 'pairs net rating rotation' },
      { href: 'network.html', text: 'Playmaking',
        desc: 'Who assists whom, and where the assists land',
        words: 'assists passing network' },
      { href: 'home-court.html', text: 'Home Court',
        desc: 'What playing at home is worth, and the crowds',
        words: 'home away advantage crowd attendance arena spectators fans' },
    ] },
    { label: 'Players', links: [
      { href: 'players.html', text: 'Player Stats',
        desc: 'This season’s averages and ratings',
        words: 'leaders leaderboards scorers averages rapm' },
      { href: 'player.html', text: 'Player Careers',
        desc: 'Every player’s seasons, games and honours',
        words: 'career percentiles twins splits' },
      { href: 'onoff.html', text: 'On/Off',
        desc: 'A team with and without a player on court',
        words: 'onoff teammates' },
      { href: 'compare.html', text: 'Compare Players',
        desc: 'Any two players side by side',
        words: 'comparison' },
      { href: 'scouting.html', text: 'Scouting Report',
        desc: 'What a player would bring to another club',
        words: 'roles' },
      { href: 'projections.html', text: 'Projections',
        desc: 'What to expect from each player',
        words: 'expected' },
      { href: 'shots.html', text: 'Shot Lab',
        desc: 'Shot maps and zones, this season',
        words: 'shots charts heatmap paint' },
      { href: 'shotquality.html', text: 'Shot Quality',
        desc: 'How good the shots are, and who makes more of them',
        words: 'shots shot-making luck expected points xpts' },
      { href: 'fouls-drawn.html', text: 'Fouls Drawn',
        desc: 'Who gets fouled most, and how',
        words: 'fouls foul fouled free throws line offensive charges drawn' },
      { href: 'how-players-age.html', text: 'How Players Age',
        desc: 'When players peak, and the youngest and oldest',
        words: 'age youngest oldest young old aging' },
    ] },
    { label: 'History', links: [
      { href: 'seasons.html', text: 'Seasons',
        desc: 'Every season: champion, leaders and story',
        words: 'champions history' },
      { href: 'records.html', text: 'All-Time Records',
        desc: 'Top 25 lists, comebacks and game-winners',
        words: 'highs comebacks winners' },
      { href: 'awards.html', text: 'Awards',
        desc: 'Every award winner since 2004-05',
        words: 'mvp trophies winners honours' },
      { href: 'series.html', text: 'Playoff Series',
        desc: 'Every playoff series since 1991-92',
        words: 'final four finals' },
      { href: 'moments.html', text: 'Big Moments',
        desc: 'The shots that changed games most',
        words: 'clutch wpa' },
      { href: 'greatest.html', text: 'Greatest Players',
        desc: 'Ranked by the wins they added',
        words: 'best impact ranking' },
      { href: 'greatest-teams.html', text: 'Greatest Teams',
        desc: 'Every team-season ranked, and who would win',
        words: 'best ranking' },
      { href: 'local-players.html', text: 'Local Players',
        desc: 'How much players born in the club’s country play',
        words: 'nationality country homegrown' },
      { href: 'finder.html', text: 'Game Finder',
        desc: 'Search every box score since 1991-92',
        words: 'streaks search' },
      { href: 'gci-history.html', text: 'Game Control History',
        desc: 'Drama and comebacks since 2007-08',
        words: 'gci' },
      { href: 'replay.html', text: 'Game Replay',
        desc: 'Any game, play by play, with win chances',
        words: 'win probability' },
    ] },
  ];

  const NAV_ABOUT = { href: 'about.html', text: 'About', words: 'methodology glossary' };

  // What people call a club when neither its name nor its code says it.
  const CLUB_WORDS = { BAR: 'barca barsa', OLY: 'olympiakos', RED: 'red star belgrade', ULK: 'fener', PAN: 'pao', PAR: 'belgrade',
    ZAL: 'kaunas', MUN: 'munchen', VIR: 'bologna', PRS: 'paris', ASV: 'lyon', HTA: 'hapoel', TEL: 'maccabi',
    MIL: 'olimpia milano', IST: 'efes', BAS: 'vitoria',
    COL: 'koln', DYN: 'dinamo', OOS: 'ostend', PAO: 'thessaloniki', PET: 'saint', TRE: 'benetton', WRO: 'wroclaw' };

  function currentPage(pathname) {
    let last = String(pathname).split('/').pop();
    if (last === '') return 'index.html';
    if (!last.includes('.')) last += '.html'; // GitHub Pages serves /team for team.html
    return last;
  }

  const FOLD = { 'đ': 'dj', 'Đ': 'dj', 'ł': 'l', 'Ł': 'l', 'ø': 'o', 'Ø': 'o',
    'ß': 'ss', 'ı': 'i', 'İ': 'i' };

  function normalizeText(s) {
    // NFD can't decompose these, so fold them by hand (data is transliterated: Đorđević -> DJORDJEVIC).
    const folded = String(s).replace(/[đĐłŁøØßıİ]/g, c => FOLD[c]);
    return folded.normalize('NFD').replace(/[̀-ͯ]/g, '')
      .toLowerCase().replace(/['’]/g, '');
  }

  function tokens(s) {
    return normalizeText(s).split(/[^a-z0-9]+/).filter(Boolean);
  }

  function capitalizePart(part) {
    return part.charAt(0).toUpperCase() + part.slice(1).toLowerCase();
  }

  // names.js (loaded just before this file) owns player-name formatting; read it at call time.
  function playerLabel(raw) {
    return typeof PlayerNames !== 'undefined' && PlayerNames.full ? PlayerNames.full(raw) : raw;
  }

  const TEAM_ACRONYMS = new Set(['LDLC', 'ASVEL', 'IBI']);

  function formatTeamName(raw) {
    return raw.split(/\s+/).filter(Boolean).map(w =>
      (w.length <= 2 || /\d/.test(w) || TEAM_ACRONYMS.has(w.toUpperCase()))
        ? w.toUpperCase() : w.split('-').map(capitalizePart).join('-')).join(' ');
  }

  // constants.js (loaded after this file) has the club names; read them at call time.
  function clubLabel(code) {
    return (typeof TEAM_NAMES !== 'undefined' && TEAM_NAMES[code]) || code;
  }

  // Codes as in the index ('OLY/PAR'), as names; more than two clubs are only counted.
  function clubsLabel(codes) {
    return codes.length > 2 ? codes.length + ' teams' : codes.map(clubLabel).join(' / ');
  }

  function matchesAll(queryTokens, nameTokens) {
    return queryTokens.every(q => nameTokens.some(t => t.startsWith(q)));
  }

  // Index row of docs/data/coaches/index.json: n = "First Last", t = team codes, f/l = first and last season.
  function coachDetail(c) {
    return 'Coach · ' + clubsLabel(c.t) + ' · ' + (c.f === c.l ? c.f : c.f + '–' + c.l);
  }

  // Row of docs/data/clubs/index.json: c = team code, f/l = first and last season.
  function clubItem(c) {
    return { type: 'club', href: 'clubs.html?team=' + encodeURIComponent(c.c), label: clubLabel(c.c),
      detail: 'Club \u00b7 ' + (c.f === c.l ? c.f : c.f + '\u2013' + c.l) };
  }

  const MIN_CLUB_LETTERS = 4;   // from here on former clubs, and pages named in full, are listed before players and coaches

  // Pages of the site whose name or `words` match: first those with every typed word in full.
  function searchPages(q) {
    const found = [];
    for (const l of NAV_GROUPS.flatMap(g => g.links).concat(NAV_ABOUT)) {
      const name = tokens(l.text), all = name.concat(tokens(l.words));
      if (!matchesAll(q, all)) continue;
      found.push({ whole: q.every(w => all.includes(w)), named: matchesAll(q, name),
        item: { type: 'page', href: l.href, label: l.text, detail: 'Page' } });
    }
    return found.sort((a, b) => (b.whole - a.whole) || (b.named - a.named));
  }

  // index.coaches and index.clubs are optional: the search works without them.
  function search(index, query, limit = 8) {
    const q = tokens(query);
    if (!q.length) return [];
    const teams = (index.teams || [])
      .filter(t => matchesAll(q, tokens(t.n).concat(tokens(t.c), tokens(clubLabel(t.c)), tokens(CLUB_WORDS[t.c] || ''))))
      .map(t => ({ type: 'team', href: 'team.html?team=' + encodeURIComponent(t.c),
        label: clubLabel(t.c) === t.c ? formatTeamName(t.n) : clubLabel(t.c), detail: 'Team' }));

    // This season's teams open the Team page and are in the list above already.
    const current = new Set((index.teams || []).map(t => t.c));
    const former = (index.clubs || [])
      .filter(c => !current.has(c.c) && matchesAll(q, tokens(clubLabel(c.c)).concat(tokens(c.c))));
    // Short searches are mostly for players: there a former club comes last, unless its exact code was typed.
    const typed = q.join('');
    const first = c => typed.length >= MIN_CLUB_LETTERS || typed === normalizeText(c.c);
    const clubs = former.filter(first).map(clubItem), clubsLast = former.filter(c => !first(c)).map(clubItem);

    const scored = [];
    for (const p of index.players || []) {
      if (!matchesAll(q, tokens(p.n))) continue;
      const surname = tokens(p.n.split(',')[0]);
      scored.push({
        surnameHit: surname.some(t => t.startsWith(q[0])),
        exact: q.every(w => surname.includes(w)),
        active: p.l === index.season,
        coach: false,
        seasons: p.s,
        name: p.n,
        item: {
          type: 'player',
          href: 'player.html?code=' + encodeURIComponent(p.c),
          label: playerLabel(p.n),
          detail: clubsLabel(p.t.split('/')) + ' · ' + (p.f === p.l ? p.f : p.f + '–' + p.l),
        },
      });
    }
    for (const c of index.coaches || []) {
      const name = tokens(c.n);
      if (!matchesAll(q, name)) continue;
      scored.push({
        surnameHit: name.slice(1).some(t => t.startsWith(q[0])),
        exact: q.every(w => name.slice(1).includes(w)),
        active: !!c.a,
        coach: true,
        seasons: c.gp,
        name: c.n,
        item: { type: 'coach', href: 'coaches.html?code=' + encodeURIComponent(c.c), label: c.n, detail: coachDetail(c) },
      });
    }
    scored.sort((a, b) =>
      (b.surnameHit - a.surnameHit) || (b.active - a.active) || (a.coach - b.coach) ||
      (b.seasons - a.seasons) || a.name.localeCompare(b.name));
    const pages = searchPages(q), early = p => p.whole && typed.length >= MIN_CLUB_LETTERS;
    // A page typed in full comes before people, except those with exactly that surname ("best").
    const top = pages.filter(early), before = top.length ? scored.filter(s => s.exact) : [];
    return teams.concat(clubs, before.map(s => s.item), top.map(p => p.item),
      scored.filter(s => !before.includes(s)).map(s => s.item), clubsLast,
      pages.filter(p => !early(p)).map(p => p.item)).slice(0, limit);
  }

  /* ── DOM: rendering ─────────────────────────────────────────────── */

  const SEARCH_INDEX_URL = 'data/current/search_index.json';
  const EXTRA_INDEX_URLS = { coaches: 'data/coaches/index.json', clubs: 'data/clubs/index.json' };
  const SEARCH_ICON = '<svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" ' +
    'stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><circle cx="11" cy="11" r="7"/>' +
    '<path d="m20 20-4-4"/></svg>';

  function h(tag, attrs, ...children) {
    const el = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) el.setAttribute(k, v);
    el.append(...children);
    return el;
  }

  function navLink(link, page) {
    const a = h('a', { href: link.href, class: 'nav-link' }, h('span', { class: 'nav-link-text' }, link.text));
    if (link.desc) a.append(' ', h('span', { class: 'nav-link-desc' }, link.desc));
    if (link.href === page) {
      a.classList.add('active');
      a.setAttribute('aria-current', 'page');
    }
    return a;
  }

  function renderGroup(group, i, page) {
    const menuId = 'nav-menu-' + i;
    const isActive = group.links.some(l => l.href === page);
    const btn = h('button', {
      type: 'button', class: 'nav-link nav-more-btn' + (isActive ? ' active' : ''),
      'aria-expanded': 'false', 'aria-controls': menuId,
    }, group.label + ' ', h('span', { 'aria-hidden': 'true' }, '▾'));
    const heading = h('span', { class: 'nav-group-label' }, group.label);
    const menu = h('div', { class: 'nav-more-dropdown', id: menuId },
      ...group.links.map(l => navLink(l, page)));
    return h('div', { class: 'nav-more' }, btn, heading, menu);
  }

  function renderSearchBox() {
    const input = h('input', {
      type: 'search', id: 'nav-search-input', class: 'nav-search-input',
      placeholder: 'Player, team or page', 'aria-label': 'Search players, teams, coaches and pages',
      role: 'combobox', 'aria-autocomplete': 'list', 'aria-expanded': 'false',
      'aria-controls': 'nav-search-listbox', autocomplete: 'off', spellcheck: 'false',
    });
    const list = h('ul', { class: 'nav-search-list', id: 'nav-search-listbox', role: 'listbox',
      'aria-label': 'Search results' });
    // The live region lives outside the panel (never hidden) so its text changes are
    // announced; the panel keeps a visible copy of the message for sighted users.
    const status = h('p', { class: 'nav-search-sr', role: 'status' });
    const message = h('p', { class: 'nav-search-status', 'aria-hidden': 'true' });
    const panel = h('div', { class: 'nav-search-panel', hidden: '' }, list, message);
    const box = h('div', { class: 'nav-search', id: 'nav-search' }, input, panel, status);
    return { box, input, list, status, message, panel };
  }

  function renderNav(nav, page) {
    const searchBtn = h('button', {
      type: 'button', class: 'nav-toggle nav-search-btn', 'aria-label': 'Search',
      'aria-expanded': 'false', 'aria-controls': 'nav-search',
    });
    searchBtn.innerHTML = SEARCH_ICON;
    const toggle = h('button', {
      type: 'button', class: 'nav-toggle nav-menu-btn', 'aria-expanded': 'false', 'aria-controls': 'site-nav',
    }, h('span', { 'aria-hidden': 'true' }, '☰'), ' Menu');
    const search = renderSearchBox();
    nav.replaceChildren(
      h('a', { href: 'index.html', class: 'site-nav-brand' }, '🏀 EuroLeague Analytics'),
      searchBtn,
      toggle,
      ...NAV_GROUPS.map((g, i) => renderGroup(g, i, page)),
      navLink(NAV_ABOUT, page),
      search.box,
    );
    return Object.assign({ nav, searchBtn, toggle }, search);
  }

  /* ── DOM: menu behavior ─────────────────────────────────────────── */

  function setupMenus(ui) {
    const groups = Array.from(ui.nav.querySelectorAll('.nav-more'));
    function setOpen(group, open) {
      group.classList.toggle('open', open);
      group.querySelector('.nav-more-btn').setAttribute('aria-expanded', String(open));
    }
    for (const group of groups) {
      const btn = group.querySelector('.nav-more-btn');
      btn.addEventListener('click', () => {
        const open = !group.classList.contains('open');
        for (const g of groups) setOpen(g, g === group && open);
      });
      group.addEventListener('keydown', e => {
        if (e.key === 'Escape' && group.classList.contains('open')) {
          setOpen(group, false);
          btn.focus();
        }
      });
      group.addEventListener('focusout', e => {
        if (!group.contains(e.relatedTarget)) setOpen(group, false);
      });
    }
    document.addEventListener('click', e => {
      for (const g of groups) if (!g.contains(e.target)) setOpen(g, false);
    });
  }

  // Compact bar (narrow screens): "☰ Menu" and the search button each reveal
  // one panel under the bar; opening one closes the other.
  function setupCompactBar(ui) {
    function show(panel) {
      ui.nav.classList.toggle('nav-open', panel === 'menu');
      ui.nav.classList.toggle('search-open', panel === 'search');
      ui.toggle.setAttribute('aria-expanded', String(panel === 'menu'));
      ui.searchBtn.setAttribute('aria-expanded', String(panel === 'search'));
    }
    ui.toggle.addEventListener('click', () => {
      show(ui.nav.classList.contains('nav-open') ? null : 'menu');
    });
    ui.searchBtn.addEventListener('click', () => {
      const opening = !ui.nav.classList.contains('search-open');
      show(opening ? 'search' : null);
      if (opening) ui.input.focus();
    });
    return {
      revealSearch() {
        const compact = ui.searchBtn.offsetParent !== null;
        if (compact && !ui.nav.classList.contains('search-open')) show('search');
      },
    };
  }

  /* ── DOM: search UI ─────────────────────────────────────────────── */

  function isTextField(el) {
    return !!el && (el.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName));
  }

  function setupSearch(ui, bar) {
    const { input, list, status, message, panel } = ui;
    let index = null;
    const extra = {};         // optional lists by name; without them the search covers players and teams
    const asked = new Set();
    let failed = false;
    let pending = null;
    let results = [];
    let active = -1;

    // Fetched on first use only; if the user typed meanwhile, their current
    // query runs when the index lands.
    function loadExtra(name) {
      if (asked.has(name)) return;
      asked.add(name);
      fetch(EXTRA_INDEX_URLS[name])
        .then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
        .then(data => {
          extra[name] = Array.isArray(data[name]) ? data[name] : null;
          // Refresh open results, unless the user is already moving through them.
          if (index && !panel.hidden && active <= 0) update();
        })
        .catch(() => { asked.delete(name); });
    }

    function loadIndex() {
      Object.keys(EXTRA_INDEX_URLS).forEach(loadExtra);
      if (index || pending) return;
      pending = fetch(SEARCH_INDEX_URL)
        .then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
        .then(data => { index = data; failed = false; }, () => { failed = true; })
        .then(() => { pending = null; if (document.activeElement === input || !panel.hidden) update(); });
    }

    function close() {
      panel.hidden = true;
      list.replaceChildren();
      status.textContent = '';
      message.textContent = '';
      results = [];
      active = -1;
      input.setAttribute('aria-expanded', 'false');
      input.removeAttribute('aria-activedescendant');
    }

    function showMessage(text) {
      close();
      status.textContent = text;
      message.textContent = text;
      panel.hidden = false;
    }

    function setActive(i) {
      const options = list.children;
      if (options[active]) options[active].setAttribute('aria-selected', 'false');
      active = i;
      options[i].setAttribute('aria-selected', 'true');
      options[i].scrollIntoView({ block: 'nearest' });
      input.setAttribute('aria-activedescendant', options[i].id);
    }

    function showResults(items) {
      close();
      results = items;
      list.append(...items.map((r, i) => h('li', {
        role: 'option', id: 'nav-search-opt-' + i, class: 'nav-search-option',
        'aria-selected': 'false', 'data-i': String(i),
      }, h('span', { class: 'nav-search-label' }, r.label),
         h('span', { class: 'nav-search-detail' }, r.detail))));
      panel.hidden = false;
      input.setAttribute('aria-expanded', 'true');
      setActive(0);
      status.textContent = items.length + (items.length === 1 ? ' result' : ' results');
    }

    function update() {
      const q = input.value.trim();
      if (!q) return close();
      if (failed) return showMessage('Search is unavailable right now.');
      if (!index) { loadIndex(); return showMessage('Loading…'); }
      const items = search(Object.assign({}, index, extra), q);
      if (!items.length) return showMessage('No player, team, coach or page matches "' + q + '"');
      showResults(items);
    }

    function open(result, newTab) {
      if (!result) return;
      if (newTab) window.open(result.href, '_blank', 'noopener');
      else window.location.href = result.href;
    }

    // Phone: the results must survive the on-screen keyboard being dismissed (a blur),
    // so in the open mobile search row they close on outside tap / Escape / the buttons.
    const isCompact = () => ui.searchBtn.offsetParent !== null && ui.nav.classList.contains('search-open');

    input.addEventListener('focus', () => { loadIndex(); update(); });
    input.addEventListener('input', update);
    input.addEventListener('keydown', e => {
      const n = results.length;
      if (e.key === 'ArrowDown' && n) {
        e.preventDefault();
        setActive((active + 1) % n);
      } else if (e.key === 'ArrowUp' && n) {
        e.preventDefault();
        setActive((active - 1 + n) % n);
      } else if (e.key === 'Enter' && n) {
        e.preventDefault();
        open(results[active], e.ctrlKey || e.metaKey);
      } else if (e.key === 'Escape') {
        e.preventDefault();
        input.value = '';
        close();
      }
    });
    input.addEventListener('blur', () => { if (!isCompact()) close(); });
    document.addEventListener('pointerdown', e => {
      if (isCompact() && !ui.box.contains(e.target) && !ui.searchBtn.contains(e.target)) close();
    });
    ui.searchBtn.addEventListener('click', close);
    ui.toggle.addEventListener('click', close);
    // Keep focus in the input while clicking a result, so blur doesn't close it first.
    panel.addEventListener('mousedown', e => e.preventDefault());
    list.addEventListener('click', e => {
      const option = e.target.closest('[role="option"]');
      if (option) open(results[Number(option.dataset.i)], e.ctrlKey || e.metaKey);
    });
    list.addEventListener('auxclick', e => {
      const option = e.target.closest('[role="option"]');
      if (option && e.button === 1) {
        e.preventDefault();
        open(results[Number(option.dataset.i)], true);
      }
    });

    document.addEventListener('keydown', e => {
      if (e.key !== '/' || e.ctrlKey || e.metaKey || e.altKey || e.defaultPrevented) return;
      if (isTextField(e.target)) return;
      e.preventDefault();
      bar.revealSearch();
      input.focus();
    });
  }

  /* The league's terms ask for a visible credit wherever its statistics are shown: one line at the foot of every page. */
  function addCredit() {
    const credit = h('div', { class: 'league-credit' }, 'Statistics: ',
      h('a', { href: 'https://www.euroleague.net', target: '_blank', rel: 'noopener' }, 'euroleague.net'));
    const footer = document.querySelector('.site-footer');
    if (footer) footer.append(credit);
    else document.body.append(h('footer', { class: 'site-footer' }, credit));
  }

  function initNav() {
    const nav = document.getElementById('site-nav');
    if (!nav) return;
    const ui = renderNav(nav, currentPage(window.location.pathname));
    setupMenus(ui);
    const bar = setupCompactBar(ui);
    setupSearch(ui, bar);
    window.SiteNav = {
      groups: NAV_GROUPS,
      openSearch() {
        bar.revealSearch();
        ui.input.focus();
      },
    };
  }

  if (typeof document !== 'undefined') {
    initNav();
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', addCredit);
    else addCredit();
  }

  if (typeof module === 'object' && module.exports) {
    module.exports = {
      NAV_GROUPS, NAV_ABOUT, currentPage, normalizeText, tokens,
      formatTeamName, search,
    };
  }
})();
