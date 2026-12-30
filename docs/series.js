'use strict';

/* Playoff Series page: the list of one season, or one series with ?id=. Wording, URL state and the merging of the two
   data sources come from SeriesCore (series-core.js). Seasons with a dashboard (2025-26 on) also have the tale of the
   tape, momentum, simulation and recaps; older ones come from data/series/{S}.json. */

const S = SeriesCore;
const SR_DIR = 'data/series/';
const TITLE = 'Playoff Series — EuroLeague Analytics';

let _dashSeason = 2025;
let _comp;                      // the SuproLeague's `comp` while one of its series is shown
let _run = 0;                   // the latest route() call; an older one still loading must not draw
const _json = new Map();

const esc = s => PlayerNames.escape(s == null ? '' : s);
const nameOf = code => (Object.prototype.hasOwnProperty.call(TEAM_NAMES, code) ? TEAM_NAMES[code] : String(code));

/* Fetch once per page view; a failed load is tried again next time. */
function load(url) {
  if (!_json.has(url)) _json.set(url, fetchJSON(url).catch(e => { _json.delete(url); throw e; }));
  return _json.get(url);
}

const orNull = (promise, what) => promise.catch(e => { console.warn(what + ' unavailable:', e); return null; });

let _default = null;
function loadDefault() {
  if (!_default) _default = loadPlayoffDashboard().catch(e => { _default = null; throw e; });
  return _default;
}

const indexRows = () => orNull(load(SR_DIR + 'index.json').then(x => withSuproRow(x.seasons, x.suproleague)), 'series index');
const seasonFile = s => load(SR_DIR + s + '.json').then(x => x.series);

/* The season had two competitions (the index says so): then the name says which. */
const nameOfSeason = (season, comp, rows) => competitionName(season, comp, !!rows && rows.some(r => r.comp));

async function fromDashboard(dash, banner) {
  const season = dashboardSeason(dash);
  return { season, dash, banner: banner || '', series: S.mergeSeason(dash.series, await orNull(seasonFile(season), 'series data')) };
}

/* {season, comp, series, dash, banner}, or {none: season} without playoffs, {early: season} before they start,
   or {unknown: true}. */
async function pick(state, rows) {
  const source = S.sourceOf(state, rows);
  if (source === 'unknown') return { unknown: true };
  if (source === 'none') return { none: state.season };
  if (state.comp) return { season: state.season, comp: state.comp, series: await seasonFile(seasonId(state.season, state.comp)) };
  if (source === 'archive') {
    const dash = await orNull(load('data/archive/' + state.season + '/dashboard.json'), 'dashboard');
    return dash ? fromDashboard(dash) : { season: state.season, series: await seasonFile(state.season) };
  }
  if (source === 'default') {
    let r = null;
    try {
      r = await loadDefault();
    } catch (e) {
      if (!rows) throw e;
      console.warn('dashboard unavailable:', e);
    }
    const usable = r && S.hasSeries(r.dash.series);
    if (usable && (state.season === null || dashboardSeason(r.dash) === state.season)) {
      return fromDashboard(r.dash, state.season === null ? seasonBannerHTML(r) : '');
    }
    if (state.season === null) {
      const latest = rows && rows.find(x => x.played !== false);
      if (!latest) throw new Error('no playoffs to show');
      return { season: latest.season, series: await seasonFile(latest.season) };
    }
    if (rows && !rows.some(x => x.season === state.season)) {
      const current = r && (r.archived ? r.currentSeason : dashboardSeason(r.dash));
      return current === state.season ? { early: state.season } : { unknown: true };
    }
  }
  return { season: state.season, series: await seasonFile(state.season) };
}

/* ── List ─────────────────────────────────────────────────────── */

function cardHTML(c, season) {   // season = its id in addresses
  const team = t => {
    if (!t.code) return '<span class="sr-team sr-tbd"><span class="sr-name">TBD</span></span>';
    const value = t.value != null ? String(t.value) : t.chance != null ? fmtOdds(t.chance) : '';
    return '<span class="sr-team' + (t.won ? ' sr-won' : t.lost ? ' sr-lost' : '') + '">' + TeamLogos.html(t.code, { size: 26 })
      + '<span class="sr-name">' + esc(nameOf(t.code)) + '</span>'
      + (t.won ? '<span class="sr-check" role="img" aria-label="Winner">✓</span>' : '')
      + '<span class="sr-value">' + esc(value) + '</span></span>';
  };
  const note = c.status === 'in_progress' ? 'In progress: ' + c.line
    : c.status === 'not_started' && c.teams[0].chance != null ? 'Chance to win'
      : c.status === 'awaiting_teams' ? 'Teams not known yet'
        : c.line || S.dateTxt(c.date, { year: true });
  return '<a class="sr-card" href="' + esc(S.url(season, c.id)) + '">' + c.teams.map(team).join('')
    + (note ? '<span class="sr-note">' + esc(note) + '</span>' : '') + '</a>';
}

function pickerHTML(rows, season, champ, comp) {
  if (!rows) return '';
  const options = S.pickerOptions(rows, season == null ? null : { season, comp, champion: champ && champ.winner }, nameOf);
  return '<label class="sr-field"><span>Season</span><select id="sr-season">' + options.map(o => '<option value="' + o.value + '"'
    + (o.selected ? ' selected' : '') + (o.disabled ? ' disabled' : '') + '>' + esc(o.text) + '</option>').join('') + '</select></label>';
}

/* The season's own page, next to the picker; nothing when there is none. */
const seasonPageHTML = (season, comp) => (SeasonLinks.url(season, comp)
  ? SeasonLinks.link(season, 'The ' + seasonName(season, comp) + ' season &rarr;', 'sr-season-link', comp) : '');

/* The playoffs of the season's other competition, where it had one. */
function twinHTML(rows, season, comp) {
  const two = (rows || []).filter(r => r.season === season);
  const other = two.length > 1 && two.find(r => r.comp !== comp);
  return other ? '<p class="sr-twin"><a class="sr-season-link" href="' + esc(S.url(seasonId(season, other.comp), null)) + '">The '
    + esc(nameOfSeason(season, other.comp, rows)) + ' playoffs &rarr;</a></p>' : '';
}

/* Whose statistics they are, where they are not the league's. */
const creditHTML = view => (view.comp ? SUPRO_CREDIT : isFiba(view.season) ? fibaCredit(view.season) : '');

function renderList(root, view, rows) {
  const champ = S.champion(view.series, nameOf);
  root.innerHTML = (view.banner || '') + '<div class="sr-top">' + pickerHTML(rows, view.season, champ, view.comp)
    + (champ ? '<p class="sr-champion">' + TeamLogos.html(champ.winner, { size: 32 }) + '<span>' + esc(champ.text) + '</span></p>' : '')
    + seasonPageHTML(view.season, view.comp) + '</div>' + twinHTML(rows, view.season, view.comp)
    + S.groups(view.series).map(g => '<section class="series-section"><h2 class="series-section-title">' + g.title + '</h2><div class="sr-grid">'
      + g.cards.map(c => cardHTML(c, seasonId(view.season, view.comp))).join('') + '</div></section>').join('')
    + creditHTML(view);
  document.title = nameOfSeason(view.season, view.comp, rows) + ' ' + TITLE;
}

function renderNone(root, season, rows) {
  root.innerHTML = '<div class="sr-top">' + pickerHTML(rows, season, null) + seasonPageHTML(season) + '</div><p class="series-empty">' + esc(S.noPlayoffsTxt(season)) + '</p>';
  document.title = TITLE;
}

/* ── Routing ──────────────────────────────────────────────────── */

function setBack(href, text) {
  const a = document.getElementById('sr-back');
  a.setAttribute('href', href);
  a.textContent = '← ' + text;
}

function renderNotFound(root, title, text, href, label) {
  document.title = TITLE;
  root.innerHTML = ErrorState.html({ title, text, actions: [{ label, href }] });
}

async function route() {
  const run = ++_run;
  const root = document.getElementById('series-root');
  const state = S.parseState(location.search);
  root.setAttribute('aria-busy', 'true');
  let rows, view;
  try {
    [rows] = await Promise.all([indexRows(), ClubLinks.ready, SeasonLinks.ready]);
    view = await pick(state, rows);
  } catch (e) {
    if (run !== _run) return;
    console.error('Series failed to load:', e);
    root.removeAttribute('aria-busy');
    root.innerHTML = ErrorState.loadFailed();
    return;
  }
  if (run !== _run) return;
  root.removeAttribute('aria-busy');
  const sub = document.getElementById('sr-sub');
  const since = seasonLabel(firstDataSeason((rows || []).map(r => r.season)));
  if (sub) sub.textContent = 'Every EuroLeague playoff series since ' + since
    + (rows && rows.some(r => r.comp) ? ', and those of the ' + seasonName(SUPRO.season, SUPRO.comp) : '');
  setBack('playoffs.html', 'Playoff bracket');
  if (view.unknown) {
    renderNotFound(root, 'We don’t have these playoffs', 'The link may be old or mistyped. The list has every EuroLeague playoffs since ' + since + '.',
      S.url(null, null), 'See all playoff series');
  } else if (view.early != null) {
    renderNotFound(root, 'Not started yet', 'The ' + S.seasonTxt(view.early) + ' playoffs start in April.', S.url(null, null), 'See the latest playoffs');
  } else if (view.none != null) {
    renderNone(root, view.none, rows);
  } else if (state.id === null) {
    renderList(root, view, rows);
  } else {
    const list = S.url(state.season === null ? null : seasonId(view.season, view.comp), null);
    const entry = state.id && view.series[state.id];
    const name = nameOfSeason(view.season, view.comp, rows);
    setBack(list, 'All ' + name + ' series');
    if (entry) renderSeries(root, entry, view, name);
    else renderNotFound(root, 'Series not found', 'There is no such series in the ' + name + ' playoffs.', list, 'See all ' + name + ' series');
  }
}

document.addEventListener('change', e => {
  if (e.target.id !== 'sr-season') return;
  history.pushState(null, '', S.url(e.target.value, null));
  route().then(() => { const s = document.getElementById('sr-season'); if (s) s.focus({ preventScroll: true }); });
});
window.addEventListener('popstate', route);

/* ── One series ───────────────────────────────────────────────── */

function renderSeries(root, entry, view, name) {
  _dashSeason = view.season;
  _comp = view.comp;
  const [high, low] = S.teamsOf(entry);
  document.title = (high && low ? nameOf(high) + ' vs ' + nameOf(low) : S.roundTitle(entry)) + ', ' + name + ' playoffs — EuroLeague Analytics';
  const ids = ['hero', 'timeline', 'players', 'tale', 'momentum', 'simulate', 'h2h', 'recaps'];
  root.innerHTML = (view.banner || '') + ids.map(id => `<section id="series-${id}" class="series-section"></section>`).join('')
    + creditHTML(view);
  const box = id => document.getElementById('series-' + id);
  renderHero(box('hero'), entry, view.season, view.comp, name);
  renderTimeline(box('timeline'), entry);
  renderPlayers(box('players'), entry);
  renderTaleOfTheTape(box('tale'), entry);
  renderMomentum(box('momentum'), entry);
  renderSimulate(box('simulate'), entry, view.dash);
  renderH2H(box('h2h'), entry, view.season);
  renderRecaps(box('recaps'), entry, view.dash);
  ids.forEach(id => { if (!box(id).innerHTML) box(id).remove(); });
  // names become links once the player index is in
  PlayerLinks.ready.then(() => { const p = box('players'); if (p && p.dataset.series === seriesKey(entry)) renderPlayers(p, entry); });
}

const seriesKey = e => seasonId(_dashSeason, _comp) + '/' + e.id;

function teamColor(code) {
  return (typeof TEAM_COLORS !== 'undefined' && TEAM_COLORS[code] && typeof teamInk === 'function' && teamInk(code)) || '#6b7280';
}

function renderHero(container, entry, season, comp, name) {
  const { high_seed, low_seed, status, winner, series_win_prob } = entry;
  const isAwaiting = status === 'awaiting_teams';
  const isCompleted = status === 'completed';

  const teamPanel = (s, side) => {
    if (!s) {
      return `<div class="series-team-panel series-team-pending">
        <div class="series-team-logo-wrap"><div class="series-team-logo-placeholder">?</div></div>
        <div class="series-team-info">
          <div class="series-team-seed">TBD</div>
          <div class="series-team-name">Awaiting opponent</div>
        </div>
      </div>`;
    }
    const seed = S.seedTxt(entry, side);
    const prob = series_win_prob && series_win_prob[side] != null ? series_win_prob[side] : null;
    const showProb = !isAwaiting && !isCompleted && prob != null;
    const isWinner = isCompleted && winner === s.team;
    return `<div class="series-team-panel${isWinner ? ' series-team-panel-winner' : ''}" style="--team-color:${teamColor(s.team)}">
      <div class="series-team-logo-wrap">${TeamLogos.html(s.team, { size: 48 })}</div>
      <div class="series-team-info">
        ${seed ? `<div class="series-team-seed">${esc(seed)}</div>` : ''}
        <div class="series-team-name">${ClubLinks.link(s.team, season, esc(nameOf(s.team)))}</div>
        ${showProb ? `<div class="series-team-prob">${fmtOdds(prob)}</div>` : ''}
        ${isWinner ? '<div class="series-team-winner-tag">✓ Winner</div>' : ''}
      </div>
    </div>`;
  };

  const chip = isAwaiting ? ['awaiting', 'Matchup pending']
    : status === 'not_started' ? ['not-started', entry.format === 'single_game' ? 'Not played yet' : 'Series not started']
      : isCompleted ? ['completed', (entry.round === 'final' ? 'Champion: ' : 'Winner: ') + nameOf(winner)]
        : ['live', S.leadTxt(entry, nameOf)];

  const probBar = () => {
    if (isCompleted || isAwaiting || !series_win_prob) return '';
    const part = (s, pct) => `<div class="series-prob-fill" style="width:${Number(pct) || 0}%;background:${teamColor(s && s.team)}"></div>`;
    return `<div class="series-prob-bar">${part(high_seed, series_win_prob.high)}${part(low_seed, series_win_prob.low)}</div>`;
  };

  const score = S.finalScore(entry);
  container.innerHTML = `
    <div class="series-hero">
      <div class="series-hero-top">
        <h2 class="series-title">${esc(S.roundTitle(entry))} · ${SeasonLinks.link(season, esc(name), 'sr-season-link', comp)}</h2>
        <div class="series-hero-meta">
          <span class="series-status-chip ${chip[0]}">${esc(chip[1])}</span>
          <span class="series-format-chip">${S.formatTxt(entry, comp || isFiba(season))}</span>
        </div>
      </div>
      <div class="series-teams">
        ${teamPanel(high_seed, 'high')}
        ${score ? `<div class="series-score">${score.map(esc).join('-')}</div>` : '<div class="series-vs">VS</div>'}
        ${teamPanel(low_seed, 'low')}
      </div>
      ${probBar()}
    </div>
  `;
}

// ── Best players ────────────────────────────────────────────────────────

function renderPlayers(container, entry) {
  const teams = S.teamsOf(entry).filter(t => t && entry.players && entry.players[t] && entry.players[t].length);
  if (!teams.length) {
    container.innerHTML = '';
    return;
  }
  const one = S.single(entry);
  const noPir = teams.every(t => entry.players[t].every(p => p.pir == null));     // the SuproLeague has none
  const cols = [['gp', 'GP'], ['min', 'Min'], ['pts', 'Pts'], ['reb', 'Reb'], ['ast', 'Ast'], ['pir', 'PIR']]
    .filter(c => !(one && c[0] === 'gp') && !(noPir && c[0] === 'pir'));
  const by = noPir ? 'points' : 'PIR (Performance Index Rating)';
  const val = (p, k) => (p[k] == null ? '–' : k === 'gp' ? String(p[k]) : Number(p[k]).toFixed(one && k !== 'min' ? 0 : 1));
  const table = t => `<div class="sr-players"><h3>${TeamLogos.html(t, { size: 22 })}${ClubLinks.link(t, _dashSeason, esc(nameOf(t)))}</h3>
    <div class="scroll-x"><table><thead><tr><th scope="col">Player</th>${cols.map(c => `<th scope="col">${c[1]}</th>`).join('')}</tr></thead><tbody>
    ${entry.players[t].map(p => `<tr><td>${PlayerLinks.link(p.name, null, { code: p.code })}</td>${cols.map(c => `<td>${val(p, c[0])}</td>`).join('')}</tr>`).join('')}
    </tbody></table></div></div>`;
  container.dataset.series = seriesKey(entry);
  container.innerHTML = `<h2 class="series-section-title">Best players</h2><div class="sr-two">${teams.map(table).join('')}</div>
    <p class="sr-foot">${one ? `The five players of each team with the ${noPir ? 'most points' : 'highest ' + by} in this game.`
      : `Averages per game in this series. The best five of each team by ${by}, among players who played in at least half of its games.`}</p>`;
}

// ── Timeline ────────────────────────────────────────────────────────────

function renderTimeline(container, entry) {
  const games = entry.games || [];
  const visible = games.filter(g => g.status !== 'unnecessary');
  if (visible.length === 0) {
    container.innerHTML = '';
    return;
  }
  const title = S.single(entry) ? 'Game' : 'Games';
  const boxes = visible.map(g => renderGameBox(g, entry)).join('');
  container.innerHTML = `
    <h2 class="series-section-title">${title}</h2>
    <div class="series-timeline scroll-x">${boxes}</div>
  `;
  startCountdowns(container);
}

function renderGameBox(g, entry) {
  const isSingle = entry && entry.format === 'single_game';
  const num = isSingle ? S.roundTitle(entry) : `Game ${g.game_num}`;
  const homeColor = g.home ? teamColor(g.home) : '#6b7280';
  const neutralStyle = 'style="--home-color:#9fb7d9"';
  const homeStyle = `style="--home-color:${homeColor}"`;

  if (g.status === 'completed') {
    const winnerCls = g.winner === g.home ? 'home-win' : 'away-win';
    const link = g.gamecode && hasReplay(_dashSeason)
      ? `replay.html?season=${_dashSeason}&gamecode=${g.gamecode}`
      : null;
    const inner = `
      <div class="series-game-num">${num}</div>
      <div class="series-game-score ${winnerCls}">
        <span class="${g.winner === g.home ? 'winner' : ''}">${esc(g.home)} ${g.home_score}</span>
        <span class="${g.winner === g.away ? 'winner' : ''}">${esc(g.away)} ${g.away_score}</span>
      </div>
      <div class="series-game-date">${esc(S.dateTxt(g.date, { year: true }))}</div>
      <div class="series-game-status">${link ? 'Watch replay' : 'Final'}</div>
    `;
    return link
      ? `<a class="series-game-box completed" ${homeStyle} href="${link}">${inner}</a>`
      : `<div class="series-game-box completed" ${homeStyle}>${inner}</div>`;
  }

  if (g.neutral || isSingle) {
    const highTeam = entry && entry.high_seed && entry.high_seed.team;
    const lowTeam = entry && entry.low_seed && entry.low_seed.team;
    const highWp = g.pregame_wp && g.pregame_wp.high;
    const lowWp = g.pregame_wp && g.pregame_wp.low;
    const wpLine = (highTeam && lowTeam && highWp != null)
      ? `<div class="series-game-wp">${highTeam} ${highWp.toFixed(0)}% / ${lowTeam} ${lowWp.toFixed(0)}%</div>`
      : '';
    return `
      <div class="series-game-box upcoming" ${neutralStyle}>
        <div class="series-game-num">${num}</div>
        <div class="series-game-venue">Neutral venue</div>
        <div class="series-game-date">${formatUpcoming(g)}</div>
        <div class="series-game-countdown" data-tipoff-iso="${buildTipoffISO(g) || ''}"></div>
        ${wpLine}
      </div>
    `;
  }

  const homeWp = g.pregame_wp && g.pregame_wp.home;
  const awayWp = g.pregame_wp && g.pregame_wp.away;
  const venue = g.home ? `@ ${g.home}` : 'TBD';
  return `
    <div class="series-game-box upcoming" ${homeStyle}>
      <div class="series-game-num">${num}</div>
      <div class="series-game-venue">${venue}</div>
      <div class="series-game-date">${formatUpcoming(g)}</div>
      <div class="series-game-countdown" data-tipoff-iso="${buildTipoffISO(g) || ''}"></div>
      ${homeWp != null ? `<div class="series-game-wp">${g.home} ${homeWp.toFixed(0)}% / ${g.away} ${awayWp.toFixed(0)}%</div>` : ''}
    </div>
  `;
}

// Schedule API serves CET/CEST. Playoffs run late Apr–May, always in CEST (UTC+2).
function _tipoffISO(date, tipoff) {
  const p = S.parseDate(date);
  const two = n => String(n).padStart(2, '0');
  return p && /^\d{1,2}:\d{2}$/.test(tipoff) ? `${p.y}-${two(p.m)}-${two(p.d)}T${tipoff.padStart(5, '0')}:00+02:00` : null;
}

// Build an ISO-8601 instant from a game's date + tipoff, treating it as CEST (+02:00).
// Returns null if the data is missing or unconfirmed.
function buildTipoffISO(g) {
  if (!g || !g.date) return null;
  const confirmed = g.tipoff_confirmed !== false;
  const tipoff = g.tipoff;
  if (!confirmed || !tipoff || tipoff === '00:00') return null;
  return _tipoffISO(g.date, tipoff);
}

// ── Countdown timers ────────────────────────────────────────────────────────
function _formatCountdown(isoStr) {
  if (!isoStr) return '';
  const target = new Date(isoStr);
  if (isNaN(target.getTime())) return '';
  const now = Date.now();
  const diff = target.getTime() - now;
  if (diff <= 0) return diff > -3600000 ? '⏱ Starting soon' : ''; // hide after 1h past
  const mins  = Math.floor(diff / 60000);
  const hours = Math.floor(mins / 60);
  const days  = Math.floor(hours / 24);
  if (days >= 2) return `⏳ ${days}d ${hours % 24}h`;
  if (days === 1) return `⏳ Tomorrow`;
  if (hours >= 1) return `⏳ Today · ${hours}h ${mins % 60}m`;
  return `⏳ ${mins}m`;
}

function startCountdowns(scope) {
  const root = scope || document;
  const tick = () => {
    root.querySelectorAll('.series-game-countdown[data-tipoff-iso]').forEach(el => {
      el.textContent = _formatCountdown(el.dataset.tipoffIso);
    });
  };
  tick();
  // Update every minute; store interval id on the root element to avoid duplicates
  if (root._countdownTimer) clearInterval(root._countdownTimer);
  root._countdownTimer = setInterval(tick, 60000);
}

function formatUpcoming(g) {
  if (!g || !g.date) return 'TBD';
  const confirmed = g.tipoff_confirmed !== false;
  const tipoff = g.tipoff;
  const hasUsableTime = confirmed && tipoff && tipoff !== '00:00';

  // Date-only fallback: no usable tip-off, render in CET (no TZ shift needed for date).
  if (!hasUsableTime) {
    return S.dateTxt(g.date, { weekday: true }) || esc(g.date);
  }

  // Build a real instant by treating "MMM DD, YYYY" + "HH:MM" as CEST (+02:00).
  const iso = _tipoffISO(g.date, tipoff);
  if (!iso) return esc(`${g.date} · ${tipoff}`);
  const dt = new Date(iso);

  // 2025 Final Four venue: Barclays Arena, Hamburg — UTC+2 (CEST)
  // Update this constant each season to reflect the host city's timezone.
  const F4_VENUE_TIMEZONE = 'Europe/Berlin';

  // Format in the home arena's local timezone; neutral/F4 games use venue timezone.
  const tz = (typeof TEAM_TIMEZONES !== 'undefined' && TEAM_TIMEZONES[g.home])
             || F4_VENUE_TIMEZONE;
  const dateLabel = dt.toLocaleDateString('en-US', {
    weekday: 'short', month: 'short', day: 'numeric', timeZone: tz,
  });
  const timeLabel = dt.toLocaleTimeString('en-GB', {
    hour: '2-digit', minute: '2-digit', hour12: false, timeZone: tz,
  });
  return `${dateLabel} · ${timeLabel}`;
}

// ── Earlier meetings ────────────────────────────────────────────────────

function renderH2H(container, entry, season) {
  const meetings = entry.rs_h2h || [];
  const [highTeam, lowTeam] = S.teamsOf(entry);
  const title = `<h2 class="series-section-title">${S.meetingsTitle(season)}</h2>`;
  if (!highTeam || !lowTeam || !meetings.length) {
    container.innerHTML = title + `<p class="series-empty">${highTeam && lowTeam ? S.meetingsNone(season) : 'Waiting for both teams to be determined.'}</p>`;
    return;
  }

  const cards = meetings.map(m => {
    const homeIsWinner = m.winner === m.home;
    const awayIsWinner = m.winner === m.away;
    const date = S.dateTxt(m.date, { year: true });
    const inner = `
        <div class="series-h2h-round">${esc(S.meetingStage(m))} · ${esc(m.home)} home${date ? ' · ' + date : ''}</div>
        <div class="series-h2h-teams">
          <div class="series-h2h-side${homeIsWinner ? ' winner' : ''}">
            ${TeamLogos.html(m.home, { size: 24 })}
            <span class="series-h2h-team">${esc(m.home)}</span>
            <span class="series-h2h-score-val">${m.home_score}</span>
          </div>
          <div class="series-h2h-dash">–</div>
          <div class="series-h2h-side${awayIsWinner ? ' winner' : ''}">
            <span class="series-h2h-score-val">${m.away_score}</span>
            <span class="series-h2h-team">${esc(m.away)}</span>
            ${TeamLogos.html(m.away, { size: 24 })}
          </div>
        </div>`;
    const attrs = `class="series-h2h-card" style="--winner-color:${teamColor(m.winner)}"`;
    return m.gamecode != null && hasReplay(season)
      ? `<a ${attrs} href="replay.html?season=${season}&gamecode=${encodeURIComponent(m.gamecode)}">${inner}</a>`
      : `<div ${attrs}>${inner}</div>`;
  }).join('');

  let highWins = 0, lowWins = 0, highPts = 0, lowPts = 0;
  meetings.forEach(m => {
    const highIsHome = m.home === highTeam;
    const hs = highIsHome ? m.home_score : m.away_score;
    const ls = highIsHome ? m.away_score : m.home_score;
    highPts += hs;
    lowPts += ls;
    if (m.winner === highTeam) highWins += 1;
    else lowWins += 1;
  });
  const margin = highPts - lowPts;
  const marginLeader = margin > 0 ? highTeam : (margin < 0 ? lowTeam : 'even');
  const marginStr = margin === 0 ? 'Combined margin: even' : `Combined margin: ${esc(marginLeader)} +${Math.abs(margin)}`;

  container.innerHTML = `
    ${title}
    <div class="series-h2h-cards">${cards}</div>
    <div class="series-h2h-summary">Season split: ${esc(highTeam)} ${highWins}-${lowWins} ${esc(lowTeam)} · ${marginStr}</div>
  `;
}

// ── Recaps ──────────────────────────────────────────────────────────────

function renderRecaps(container, entry, dashboard) {
  const matching = S.recapsOf(entry, dashboard && dashboard.playoff_recaps);
  if (matching.length === 0) {
    container.innerHTML = '';
    return;
  }

  const cards = matching.map(r => renderRecapCard(r)).join('');
  container.innerHTML = `
    <h2 class="series-section-title">Game recaps</h2>
    <div class="series-recaps">${cards}</div>
  `;
}

function renderRecapCard(r) {
  const score = `${r.home} ${r.home_score} – ${r.away} ${r.away_score}`;
  const pre = r.pre_game_win_prob != null ? `Pre-game ${r.winner} win prob: ${r.pre_game_win_prob}%` : '';
  const upset = r.is_upset ? '<span class="recap-upset">Upset</span>' : '';
  const title = (r.series_label || r.round || '').replace(/ leads (3-\d)$/, ' wins the series $1');    // older exports
  return `
    <div class="series-recap-card">
      <div class="recap-title">${esc(title)} ${upset}</div>
      <div class="recap-score ${r.winner === r.home ? 'home-win' : 'away-win'}">${score}</div>
      <div class="recap-pre">${pre}</div>
    </div>
  `;
}

// ── Tale of the Tape ────────────────────────────────────────────────────

function _formatTotValue(metric, value) {
  if (value == null || isNaN(value)) return '—';
  if (metric === 'ft_rate') return Number(value).toFixed(2);
  if (metric === 'pace') return Number(value).toFixed(1);
  return Number(value).toFixed(1);
}

function _suffixForMetric(metric) {
  if (metric === 'pace') return '';
  if (metric === 'ft_rate') return '';
  if (['three_pct', 'paint_pct', 'bench_share'].includes(metric)) return '%';
  return '';
}

function renderTaleOfTheTape(container, entry) {
  if (!container) return;
  const tot = entry && entry.tale_of_the_tape;
  if (!tot || !Array.isArray(tot.rows) || tot.rows.length === 0) {
    container.innerHTML = '';
    return;
  }

  const high = entry.high_seed && entry.high_seed.team;
  const low = entry.low_seed && entry.low_seed.team;
  const colorH = teamColor(high);
  const colorL = teamColor(low);

  const rowsHtml = tot.rows.map(r => {
    const lowerBetter = !!r.lower_is_better;
    // "Winner" (visually emphasized) is the side with the better stat.
    const hWins = lowerBetter ? r.high <= r.low : r.high >= r.low;
    const lWins = !hWins;

    // Bar widths: proportional split, floor at 15% so the loser is still visible.
    const total = (Number(r.high) || 0) + (Number(r.low) || 0);
    let hPct = 50, lPct = 50;
    if (total > 0) {
      hPct = Math.max(15, Math.min(85, Math.round((r.high / total) * 100)));
      lPct = 100 - hPct;
    }

    return `
      <div class="tot-row-block">
        <div class="tot-row-label">${r.label}</div>
        <div class="tot-row">
          <div class="tot-value high ${lWins ? 'dim' : ''}">${_formatTotValue(r.metric, r.high)}${_suffixForMetric(r.metric)}</div>
          <div class="tot-bar-wrap">
            <div class="tot-bar-half high ${lWins ? 'dim' : ''}"
                 style="width:${hPct}%; background:${colorH || 'var(--accent-blue)'}"></div>
            <div class="tot-bar-half low ${hWins ? 'dim' : ''}"
                 style="width:${lPct}%; background:${colorL || 'var(--accent-red)'}"></div>
          </div>
          <div class="tot-value low ${hWins ? 'dim' : ''}">${_formatTotValue(r.metric, r.low)}${_suffixForMetric(r.metric)}</div>
        </div>
      </div>
    `;
  }).join('');

  const edgesHtml = (tot.edges || []).map(e => {
    let dotColor = 'var(--text-muted)';
    if (e.favor === 'high') dotColor = colorH || 'var(--accent-blue)';
    if (e.favor === 'low') dotColor = colorL || 'var(--accent-red)';
    return `
      <div class="tot-edge">
        <span class="tot-edge-dot" style="background:${dotColor}"></span>
        <span>${e.text}</span>
      </div>
    `;
  }).join('');

  container.innerHTML = `
    <div class="stat-card">
      <h3>Tale of the Tape</h3>
      <div class="tot-rows">${rowsHtml}</div>
      ${edgesHtml ? `
        <div class="tot-edges">
          <div class="tot-edges-title">Edges</div>
          ${edgesHtml}
        </div>` : ''}
    </div>
  `;
}

// ── Momentum ─────────────────────────────────────────────────────────────

function renderMomentum(container, entry) {
  if (!container) return;
  const m = entry && entry.momentum;
  if (!m || !Array.isArray(m.checkpoints) || m.checkpoints.length < 2) {
    container.innerHTML = '';
    return;
  }
  if (typeof Plotly === 'undefined') {
    container.innerHTML = '<div class="stat-card"><h3>Series Momentum</h3><p>Plotly failed to load.</p></div>';
    return;
  }

  const high = entry.high_seed && entry.high_seed.team;
  const low = entry.low_seed && entry.low_seed.team;
  const colorH = teamColor(high) || '#60a5fa';
  const colorL = teamColor(low) || '#f87171';

  container.innerHTML = `
    <div class="stat-card">
      <h3>Series Momentum</h3>
      <div id="momentum-chart" style="width:100%;height:280px"></div>
      ${_renderMomentumCallout(m.biggest_swing)}
    </div>
  `;

  const labels = m.checkpoints.map(c => c.label);
  const highVals = m.checkpoints.map(c => c.high_wp);
  const lowVals = m.checkpoints.map(c => c.low_wp);

  const traces = [
    {
      x: labels, y: highVals, mode: 'lines+markers',
      name: high || 'Higher seed',
      line: { color: colorH, width: 3 },
      marker: { size: 8, color: colorH },
    },
    {
      x: labels, y: lowVals, mode: 'lines+markers',
      name: low || 'Lower seed',
      line: { color: colorL, width: 3 },
      marker: { size: 8, color: colorL },
    },
  ];

  const layout = {
    margin: { l: 40, r: 16, t: 8, b: 36 },
    paper_bgcolor: 'rgba(0,0,0,0)',
    plot_bgcolor: 'rgba(0,0,0,0)',
    font: {
      family: 'Inter, sans-serif',
      color: getComputedStyle(document.documentElement).getPropertyValue('--text-secondary') || '#cbd5e1',
      size: 12,
    },
    xaxis: { gridcolor: 'rgba(255,255,255,0.06)', tickfont: { size: 11 } },
    yaxis: {
      title: { text: 'Series WP %', font: { size: 11 } },
      range: [0, 100], gridcolor: 'rgba(255,255,255,0.06)',
      ticksuffix: '%',
    },
    showlegend: true,
    legend: { orientation: 'h', y: -0.2, x: 0.5, xanchor: 'center' },
    hovermode: 'x unified',
  };

  Plotly.newPlot('momentum-chart', traces, layout, {
    displayModeBar: false, responsive: true,
  });
}

function _renderMomentumCallout(swing) {
  if (!swing) return '';
  const winner = swing.winner_team || (swing.shifted_to === 'high' ? 'higher seed' : 'lower seed');
  return `
    <div class="momentum-callout">
      <strong>Biggest swing:</strong>
      G${swing.game_num} — ${winner} win shifted series WP +${swing.delta_pct}%
    </div>
  `;
}

// ── Simulate From Here ─────────────────────────────────────────────────────
// Port of seriesOutcomeProbs() from playoffs.js, self-contained in series.js.
// Computes the probability of every possible final score from the current
// series state (winsHigh, winsLow) using the matchup probs from dashboard.json.

function computeOutcomeProbs(entry, matchupProbs) {
  const high = entry.high_seed && entry.high_seed.team;
  const low  = entry.low_seed  && entry.low_seed.team;
  if (!high || !low) return null;

  const fmt        = entry.format || 'best_of_5';
  const targetWins = fmt === 'single_game' ? 1 : 3;
  const pattern    = entry.home_pattern || ['high', 'high', 'low', 'low', 'high'];
  const wH = (entry.wins && entry.wins.high) || 0;
  const wL = (entry.wins && entry.wins.low)  || 0;

  const pair = ((matchupProbs || {})[high] || {})[low] || {};
  const getP = slot => {
    if (slot === 'high')    return pair.home    != null ? pair.home    : 0.5;
    if (slot === 'low')     return pair.away    != null ? pair.away    : 0.5;
    /* neutral */           return pair.neutral != null ? pair.neutral : 0.5;
  };

  const gamesPlayed = wH + wL;
  const remaining   = pattern.slice(gamesPlayed);
  const outcomes    = {};
  let   states      = new Map([[`${wH},${wL}`, 1.0]]);

  for (const slot of remaining) {
    const p    = getP(slot);
    const next = new Map();
    for (const [key, prob] of states) {
      const [a, b] = key.split(',').map(Number);

      const a1 = a + 1;
      if (a1 >= targetWins) {
        const k = `${a1}-${b}`;
        outcomes[k] = (outcomes[k] || 0) + prob * p;
      } else {
        const k = `${a1},${b}`;
        next.set(k, (next.get(k) || 0) + prob * p);
      }

      const b1 = b + 1;
      if (b1 >= targetWins) {
        const k = `${a}-${b1}`;
        outcomes[k] = (outcomes[k] || 0) + prob * (1 - p);
      } else {
        const k = `${a},${b1}`;
        next.set(k, (next.get(k) || 0) + prob * (1 - p));
      }
    }
    states = next;
  }
  return outcomes;
}

function renderSimulate(container, entry, dashboard) {
  if (!container) return;

  // Only render for in-progress series (has games played, not yet complete)
  const status = entry.status;
  if (status !== 'in_progress') return;
  const wH = (entry.wins && entry.wins.high) || 0;
  const wL = (entry.wins && entry.wins.low)  || 0;
  if (wH === 0 && wL === 0) return; // technically in_progress but no games yet

  const high    = entry.high_seed && entry.high_seed.team;
  const low     = entry.low_seed  && entry.low_seed.team;
  const colorH  = teamColor(high);
  const colorL  = teamColor(low);
  const nameH   = nameOf(high);
  const nameL   = nameOf(low);
  const matchupProbs = (dashboard && dashboard.playoff_matchup_probs) || {};
  const outcomes = computeOutcomeProbs(entry, matchupProbs);
  if (!outcomes || Object.keys(outcomes).length === 0) return;

  const targetWins = entry.format === 'single_game' ? 1 : 3;

  // Sort outcomes: high-seed wins first (desc prob), then low-seed wins (desc prob)
  const highWins = Object.entries(outcomes)
    .filter(([k]) => Number(k.split('-')[0]) >= targetWins)
    .sort((a, b) => b[1] - a[1]);
  const lowWins = Object.entries(outcomes)
    .filter(([k]) => Number(k.split('-')[1]) >= targetWins)
    .sort((a, b) => b[1] - a[1]);
  const sorted = [...highWins, ...lowWins];

  const maxProb = Math.max(...sorted.map(([, p]) => p), 1e-9);
  const probHighTotal = highWins.reduce((s, [, p]) => s + p, 0);

  const bars = sorted.map(([key, prob]) => {
    const [wA, wB] = key.split('-').map(Number);
    const isHighWin = wA >= targetWins;
    const color = isHighWin ? colorH : colorL;
    const winner = isHighWin ? nameH : nameL;
    const pct = (prob * 100).toFixed(1);
    const barW = (prob / maxProb * 100).toFixed(1);
    const label = isHighWin ? `${nameH} ${wA}–${wB}` : `${nameL} ${wB}–${wA}`;
    return `
      <div class="sim-bar-row">
        <div class="sim-bar-label">${label}</div>
        <div class="sim-bar-track">
          <div class="sim-bar-fill" style="width:${barW}%;background:${color}"></div>
        </div>
        <div class="sim-bar-pct">${pct}%</div>
      </div>`;
  }).join('');

  const currentScore = S.leadTxt(entry, nameOf);
  const highPctStr   = (probHighTotal * 100).toFixed(1);
  const lowPctStr    = ((1 - probHighTotal) * 100).toFixed(1);

  container.innerHTML = `
    <div class="stat-card sim-card">
      <div class="sim-header">
        <h3>🎲 Simulate From Here</h3>
        <span class="sim-subhead">From ${currentScore} · Projected outcomes</span>
      </div>
      <div class="sim-summary">
        <span style="color:${colorH}">${nameH}</span> wins series:
        <strong style="color:${colorH}">${highPctStr}%</strong>
        &nbsp;·&nbsp;
        <span style="color:${colorL}">${nameL}</span> wins series:
        <strong style="color:${colorL}">${lowPctStr}%</strong>
      </div>
      <div class="sim-bars">${bars}</div>
      <div class="sim-note">Probabilities computed from pre-series matchup model, resuming from current score.</div>
    </div>
  `;
}

route();
