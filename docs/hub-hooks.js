/* Season Hub "milestones, streaks and history" section: three cards (Milestones, Hot streaks,
   On this day) rendered from data/current/round_hooks.json and data/current/on_this_day.json.
   Defines one browser global, HubHooks. In Node only the pure functions are exported. */

(function () {
  'use strict';

  const K = typeof module !== 'undefined' && module.exports ? require('./constants.js')
    : { FIRST_BOX_SEASON, seasonLabel, hasReplay };

  function escapeHtml(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  const STAT_WORDS = { pts: 'points', reb: 'rebounds', ast: 'assists', fg3m: 'threes', gp: 'games' };
  const PHASES = { RS: null, PI: 'Play-in', PO: 'Playoffs', FF: 'Final Four', TS: 'Top 16' };
  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const SITE = 'EuroLeague Analytics';
  const MAX_LINES = 5, MAX_GAMES = 3, MAX_BIRTHDAYS = 5;
  const STREAKS_LINK = '<a class="hub-hook-more" href="finder.html?mode=streaks&amp;active=1&amp;c=pts:ge:10">' +
    'All active 10+ point streaks</a>';

  const num = n => Number(n).toLocaleString('en-US');

  function milestoneText(m) {
    const word = STAT_WORDS[m.stat] || m.stat;
    return m.kind === 'upcoming'
      ? num(m.gap) + ' from ' + num(m.value) + ' ' + word
      : num(m.value) + ' ' + word;
  }

  const STRAIGHT = {
    pts20: n => n + ' straight 20-point games',
    pts10: n => n + ' straight double-digit games',
    three: n => n + ' straight games with a three',
    pir15: n => n + ' straight 15+ PIR games',
    dd: n => n + ' straight double-doubles',
  };
  const ALL_SEASON = {
    pts20: n => '20+ points in all ' + n + ' games',
    pts10: n => 'double figures in all ' + n + ' games',
    three: n => 'a three in all ' + n + ' games',
    pir15: n => '15+ PIR in all ' + n + ' games',
    dd: n => 'a double-double in all ' + n + ' games',
  };

  function streakText(s) {
    const table = s.all_season ? ALL_SEASON : STRAIGHT;
    const f = table[s.type];
    return f ? f(s.length) : '';
  }

  // The visitor's own calendar day: up to 3 games from earlier years, birthdays with ages.
  function pickDay(otd, date) {
    const month = date.getMonth() + 1, dayOfMonth = date.getDate(), year = date.getFullYear();
    const key = String(month).padStart(2, '0') + '-' + String(dayOfMonth).padStart(2, '0');
    const entry = (otd && otd[key]) || {};
    const games = (entry.games || []).filter(g => g.year < year)
      // a game without a PIR (the SuproLeague's) is ordered by its points among the others' PIR
      .sort((a, b) => ((b.pir ?? b.pts) - (a.pir ?? a.pts)) || (b.pts - a.pts)).slice(0, MAX_GAMES);
    const birthdays = (entry.birthdays || []).map(b => Object.assign({}, b, { age: year - b.year }));
    return { month, day: dayOfMonth, games, birthdays };
  }

  function card(title, body, foot) {
    return '<div class="hub-hook"><h3>' + title + '</h3>' + body +
      '<div class="hub-hook-foot">' + foot + '</div></div>';
  }

  function lines(items) {
    return '<ul class="hub-hook-list">' + items.map(i => '<li>' + i + '</li>').join('') + '</ul>';
  }

  const LOGO_SIZE = 18;
  const logoHtml = (deps, code) => '<span class="hub-hook-logo">' + deps.logo(code, LOGO_SIZE) + '</span>';
  const ach = text => '<strong class="hub-hook-ach">' + escapeHtml(text) + '</strong>';

  // Muted running total after an upcoming milestone, e.g. "3,988 / 4,000".
  function countSpan(m) {
    const value = Number(m.value), gap = Number(m.gap);
    if (m.value == null || m.gap == null || !isFinite(value) || !isFinite(gap)) return '';
    return ' <span class="hub-hook-count">' + num(value - gap) + ' / ' + num(value) + '</span>';
  }

  /* `since`: the first season of the totals, when it is before the first one with box scores. */
  function milestonesCard(ms, deps, since) {
    const line = m => logoHtml(deps, m.team) + ' ' + deps.playerLink(m.name, deps.short(m.name), { code: m.player_id }) +
      ' ' + ach(milestoneText(m)) + (m.kind === 'reached' ? '' : countSpan(m));
    const list = (ms || []).filter(m => milestoneText(m)).slice(0, MAX_LINES);
    const reached = list.filter(m => m.kind === 'reached');
    const upcoming = list.filter(m => m.kind !== 'reached');
    if (!reached.length && !upcoming.length) return '';
    let body = '';
    if (reached.length) body += '<div class="hub-hook-sub">Reached</div>' + lines(reached.map(line));
    if (upcoming.length) body += '<div class="hub-hook-sub">Coming up</div>' + lines(upcoming.map(line));
    return card('Milestones', body, SITE + ' · since ' + K.seasonLabel(since ?? K.FIRST_BOX_SEASON));
  }

  function streaksCard(ss, deps) {
    const list = (ss || []).filter(s => streakText(s)).slice(0, MAX_LINES);
    if (!list.length) return '';
    return card('Hot streaks', lines(list.map(s =>
      logoHtml(deps, s.team) + ' ' + deps.playerLink(s.name, deps.short(s.name), { code: s.player_id }) +
      ' ' + ach(streakText(s)))), SITE + ' \u00B7 ' + STREAKS_LINK);
  }

  function dayCard(day, deps) {
    if (!day) return '';
    const names = deps.names || {};
    const nameOf = c => (Object.prototype.hasOwnProperty.call(names, c) && names[c]) || c;
    const hasScore = g => g.team_pts != null && g.opp_pts != null;
    // the match, linked to its Replay where there is one
    const match = g => {
      const text = escapeHtml(nameOf(g.team)) + ' ' +
        (hasScore(g) ? '<span class="hub-hook-score">' + escapeHtml(g.team_pts) + '\u2013' + escapeHtml(g.opp_pts) + '</span>' : 'vs') + ' ' +
        escapeHtml(nameOf(g.opp));
      return K.hasReplay(g.season) ? '<a class="hub-hook-replay" href="replay.html?season=' + encodeURIComponent(g.season) +
        '&amp;game=' + encodeURIComponent(g.gamecode) + '">' + text + '</a>' : text;
    };
    const items = (day.games || []).slice(0, MAX_GAMES).map(g =>
      '<span class="hub-hook-year">' + escapeHtml(g.year) + '</span> ' +
      deps.playerLink(g.name, deps.short(g.name), { code: g.player_id }) + ' ' +
      '<strong class="hub-hook-stat">' + escapeHtml(g.pts) + ' pts ' + escapeHtml(g.reb ?? '–') + ' reb ' +
      escapeHtml(g.ast ?? '–') + ' ast</strong> · ' +
      match(g) + (g.comp ? ' · SuproLeague' : ''));
    const bds = day.birthdays || [];
    if (bds.length) {
      const shown = bds.slice(0, MAX_BIRTHDAYS).map(b =>
        deps.playerLink(b.name, deps.surname(b.name), { code: b.player_id }) + ' (' + escapeHtml(b.age) + ')');
      const more = bds.length - shown.length;
      items.push('Birthdays: ' + shown.join(', ') + (more > 0 ? ' and ' + more + ' more' : ''));
    }
    if (!items.length) return '';
    return card('On this day · ' + escapeHtml(day.day) + ' ' + MONTHS[day.month - 1], lines(items), SITE);
  }

  function headingText(hooks) {
    const phase = hooks && hooks.phase;
    const tail = 'Milestones, streaks and history';
    if (phase === 'RS' && hooks.round != null) return 'Round ' + escapeHtml(hooks.round) + ' · ' + tail;
    if (PHASES[phase]) return PHASES[phase] + ' · ' + tail;
    return tail;
  }

  function renderHubHooks(hooks, day, deps) {
    const h = hooks || {};
    const cards = milestonesCard(h.milestones, deps, h.since) + streaksCard(h.streaks, deps) + dayCard(day, deps);
    if (!cards) return '';
    return '<div class="hub-section-head"><h2>' + headingText(h) + '</h2></div><div class="hub-hooks-grid">' + cards + '</div>';
  }

  if (typeof window !== 'undefined' && typeof document !== 'undefined') {
    window.HubHooks = { pickDay, milestoneText, streakText, renderHubHooks };
    document.addEventListener('DOMContentLoaded', () => {
      const el = document.getElementById('hub-hooks');
      if (!el) return;
      const getJson = url => fetch(url).then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); });
      const ready = typeof PlayerLinks !== 'undefined' && PlayerLinks.ready ? PlayerLinks.ready : Promise.resolve();
      Promise.all([getJson('data/current/round_hooks.json'), getJson('data/current/on_this_day.json'), ready])
        .then(([hooks, otd]) => {
          const deps = {
            short: n => (typeof PlayerNames !== 'undefined' ? PlayerNames.short(n) : n),
            surname: n => (typeof PlayerNames !== 'undefined' ? PlayerNames.surname(n) : n),
            names: typeof TEAM_NAMES !== 'undefined' ? TEAM_NAMES : {},
            logo: (c, size) => (typeof TeamLogos !== 'undefined' ? TeamLogos.html(c, { size }) : escapeHtml(c)),
            playerLink: (n, label, ids) => (typeof PlayerLinks !== 'undefined' ? PlayerLinks.link(n, label, ids) : escapeHtml(label)),
          };
          const html = renderHubHooks(hooks, pickDay(otd, new Date()), deps);
          if (html) el.innerHTML = html; else el.hidden = true;
        })
        .catch(() => { el.hidden = true; });
    });
  }

  if (typeof module === 'object' && module.exports) module.exports = { pickDay, milestoneText, streakText, renderHubHooks };
})();
