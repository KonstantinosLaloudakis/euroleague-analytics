/* Playoff Series: pure helpers (URL state, dates, cards, season picker, merging the two data sources). No DOM.
   A "series" is one entry of dashboard.json's `series` or of data/series/{S}.json: same shape, but the older seasons
   have no seeds and no win chances. Browser global SeriesCore; also exported for Node. */
(function () {
  'use strict';

  const FIRST_WITH_TOP16 = 2001, FIRST_WITHOUT_TOP16 = 2016;
  const CANCELLED = 2019;   // stopped in March 2020
  const K = typeof module !== 'undefined' && module.exports ? require('./constants.js') : { SUPRO, seasonId, competitionName };

  const seasonTxt = s => s + '-' + String(s + 1).slice(-2);

  /* ── URL ────────────────────────────────────────────────────── */

  const SLOT = /^(r[1-8]|qf[1-4]|sf[12]|final|third)$/;

  /* {season, id}: null when absent; season NaN and id '' when present but not usable. The SuproLeague's "2000s" also
     gives `comp`. */
  function parseState(search) {
    const p = new URLSearchParams(search);
    const s = p.get('season'), id = p.get('id');
    const second = s === K.SUPRO.id;
    return {
      season: s === null ? null : second ? K.SUPRO.season : (/^\d{4}$/.test(s) ? Number(s) : NaN),
      ...(second ? { comp: K.SUPRO.comp } : {}),
      id: id === null ? null : (SLOT.test(id) ? id : ''),
    };
  }

  function url(season, id) {
    const q = [];
    if (season != null) q.push('season=' + encodeURIComponent(season));
    if (id != null) q.push('id=' + encodeURIComponent(id));
    return 'series.html' + (q.length ? '?' + q.join('&') : '');
  }

  /* ── Dates ──────────────────────────────────────────────────── */

  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

  /* "2026-04-28" or the league's "Apr 28, 2026" -> {y, m (1-12), d}; null for anything else. Read from the text, never
     through new Date(text): that takes an ISO date as midnight UTC, which is the day before in America. */
  function parseDate(text) {
    const s = String(text == null ? '' : text).trim();
    let m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s), out = null;
    if (m) out = { y: +m[1], m: +m[2], d: +m[3] };
    else {
      m = /^([A-Z][a-z]{2}) (\d{1,2}), (\d{4})$/.exec(s);
      if (m) out = { y: +m[3], m: MONTHS.indexOf(m[1]) + 1, d: +m[2] };
    }
    return out && out.m >= 1 && out.m <= 12 && out.d >= 1 && out.d <= 31 ? out : null;
  }

  /* "Apr 28", with {year} "Apr 28, 2026", with {weekday} "Tue, Apr 28"; '' when missing or unreadable. */
  function dateTxt(text, opts) {
    const p = parseDate(text), o = opts || {};
    if (!p) return '';
    return (o.weekday ? DAYS[new Date(Date.UTC(p.y, p.m - 1, p.d)).getUTCDay()] + ', ' : '')
      + MONTHS[p.m - 1] + ' ' + p.d + (o.year ? ', ' + p.y : '');
  }

  /* ── One series ─────────────────────────────────────────────── */

  const single = e => e.format === 'single_game';
  const teamsOf = e => [e.high_seed, e.low_seed].map(s => (s && s.team) || null);
  const playedGames = e => (e.games || []).filter(g => g.status === 'completed');
  const winsOf = e => [(e.wins && e.wins.high) || 0, (e.wins && e.wins.low) || 0];

  /* A game's points seen from `team`: [own, other]. */
  const pointsFor = (g, team) => (g.home === team ? [g.home_score, g.away_score] : [g.away_score, g.home_score]);

  /* What stands between the two teams: [3, 0] in games, [92, 85] in points for a single game; null before the end. */
  function finalScore(e) {
    if (e.status !== 'completed') return null;
    if (!single(e)) return winsOf(e);
    const g = playedGames(e)[0];
    return g ? pointsFor(g, teamsOf(e)[0]) : null;
  }

  const ROUND_TITLE = { qf: 'Quarterfinal', sf: 'Semifinal', third: 'Third-place game', final: 'Final' };
  const roundTitle = e => ROUND_TITLE[e.round] || e.label || '';

  /* `unstated`: the home order is not stated, as for the SuproLeague and FIBA's seasons. */
  function formatTxt(e, unstated) {
    if (e.format === 'best_of_5') return 'Best-of-5 · 2-2-1 home pattern';
    if (e.format === 'best_of_3') return unstated ? 'Best-of-3' : 'Best-of-3 · 1-1-1 home pattern';
    return 'Final Four · Single game';
  }

  /* "Olympiacos lead 2-1", "Tied 1-1". */
  function leadTxt(e, nameOf) {
    const [h, l] = winsOf(e), t = teamsOf(e);
    if (h === l) return 'Tied ' + h + '-' + l;
    return nameOf(h > l ? t[0] : t[1]) + ' lead ' + Math.max(h, l) + '-' + Math.min(h, l);
  }

  /* Under the team name: the seed, or without seeds "Home court" for the team that hosted game 1 of a series. */
  function seedTxt(e, side) {
    const s = e[side + '_seed'];
    if (s && s.seed != null) return 'Seed #' + s.seed;
    return side === 'high' && s && !single(e) ? 'Home court' : '';
  }

  /* Recap cards of exactly these games: two teams can meet in two rounds. */
  function recapsOf(e, recaps) {
    const codes = playedGames(e).map(g => g.gamecode).filter(c => c != null);
    return (recaps || []).filter(r => r.gamecode != null && codes.includes(r.gamecode));
  }

  const hasTop16 = season => season >= FIRST_WITH_TOP16 && season < FIRST_WITHOUT_TOP16;
  const meetingsTitle = season => (hasTop16(season) ? 'Regular-season and Top 16 meetings' : 'Regular-season meetings');
  const meetingsNone = season => 'These teams did not meet in the regular season' + (hasTop16(season) ? ' or the Top 16.' : '.');
  const meetingStage = m => (m.phase === 'TS' ? 'Top 16' : 'Round ' + m.round);

  /* ── List ───────────────────────────────────────────────────── */

  /* Card of one series: two teams (`code` null = not known yet) with `value` = series wins, or points in a single game,
     or null before the first game; `chance` = win chance in % before the first game; `won` / `lost` once decided.
     `line` = game scores from the first team's side; `date` = a single game's date. */
  function cardOf(e) {
    const codes = teamsOf(e), games = playedGames(e), started = games.length > 0 && !!codes[0] && !!codes[1];
    const vals = !started ? [null, null] : single(e) ? pointsFor(games[0], codes[0]) : winsOf(e);
    const p = e.series_win_prob, chances = e.status === 'not_started' && p && p.high != null && p.low != null && p.high + p.low > 0;
    return {
      id: e.id, round: e.round, status: e.status,
      teams: codes.map((code, i) => ({
        code, value: vals[i], chance: chances ? [p.high, p.low][i] : null,
        won: !!e.winner && e.winner === code, lost: !!e.winner && e.winner !== code,
      })),
      line: started && !single(e) ? games.map(g => pointsFor(g, codes[0]).join('-')).join(', ') : '',
      date: single(e) && games[0] ? games[0].date || '' : '',
    };
  }

  const GROUPS = [['Final', ['final']], ['Semifinals', ['sf1', 'sf2']], ['Third place', ['third']], ['Quarterfinals', ['qf1', 'qf2', 'qf3', 'qf4']],
    ['Round of 16', ['r1', 'r2', 'r3', 'r4', 'r5', 'r6', 'r7', 'r8']]];

  function groups(series) {
    return GROUPS.map(([title, ids]) => ({ title, cards: ids.filter(id => series[id]).map(id => cardOf(series[id])) }))
      .filter(g => g.cards.length);
  }

  /* {winner, loser, text}, null while there is no champion. */
  function champion(series, nameOf) {
    const f = series && series.final, s = f && f.winner && finalScore(f);
    if (!s) return null;
    const loser = teamsOf(f).find(t => t !== f.winner);
    return { winner: f.winner, loser, text: nameOf(f.winner) + ' beat ' + nameOf(loser) + ' ' + Math.max(...s) + '-' + Math.min(...s) + ' in the final' };
  }

  /* ── Seasons ────────────────────────────────────────────────── */

  const sameSeason = (a, b) => a.season === b.season && a.comp === b.comp;

  /* Options newest first. `shown` = {season, comp, champion}: what is on screen, listed even when the index lacks it (the
     current playoffs before the index knows them) and with its own champion when the index has none yet. rows = the
     index's, with the SuproLeague's (`comp`) after its season's. */
  function pickerOptions(rows, shown, nameOf) {
    const all = rows.slice();
    if (shown && !all.some(r => sameSeason(r, shown))) all.push({ season: shown.season, champion: null });
    const two = all.some(r => r.comp);
    return all.sort((a, b) => b.season - a.season).map(r => {
      const here = !!shown && sameSeason(r, shown);
      const champ = r.champion || (here && shown.champion) || null;
      return {
        value: K.seasonId(r.season, r.comp), selected: here, disabled: r.played === false,
        text: K.competitionName(r.season, r.comp, two) + ' · ' + (r.played === false ? 'no playoffs' : champ ? nameOf(champ) : 'in progress'),
      };
    });
  }

  const noPlayoffsTxt = s => 'There were no playoffs in ' + seasonTxt(s)
    + (s === CANCELLED ? ': the season was stopped in March 2020.' : '.');

  const hasSeries = series => Object.values(series || {}).some(e => teamsOf(e).some(Boolean));

  /* Which data the page needs. state from parseState, rows = the index or null when it did not load.
     'default' = whatever season the playoff pages show now; 'archive' = that season's final dashboard; 'file' = box
     scores only; 'none' = a season without playoffs; 'unknown' = no such season.
     A newest season without a final dashboard may be the one being played, so it goes through 'default' first. */
  function sourceOf(state, rows) {
    if (state.season === null) return 'default';
    if (Number.isNaN(state.season)) return 'unknown';
    if (state.comp) return !rows || rows.some(r => sameSeason(r, state)) ? 'file' : 'unknown';
    if (!rows) return 'default';
    const row = rows.find(r => r.season === state.season && !r.comp);
    if (!row) return rows.every(r => r.season < state.season) ? 'default' : 'unknown';
    if (row.played === false) return 'none';
    if (row.dash) return 'archive';
    return rows.every(r => r.season <= state.season) ? 'default' : 'file';
  }

  const samePair = (a, b) => {
    const x = teamsOf(a), y = teamsOf(b);
    return x.every(Boolean) && y.every(Boolean) && x.slice().sort().join() === y.slice().sort().join();
  };

  /* Dashboard series plus what only the season's box scores have: missing dates, best players, dated meetings and the
     third-place game. Matched by round and teams, never by id: the two number the series differently at times. */
  function mergeSeason(dashSeries, fileSeries) {
    const out = {};
    const file = Object.values(fileSeries || {});
    for (const [id, e] of Object.entries(dashSeries || {})) {
      const f = file.find(x => x.round === e.round && samePair(x, e));
      if (!f) { out[id] = e; continue; }
      const dates = new Map(f.games.map(g => [g.gamecode, g.date]));
      out[id] = Object.assign({}, e, {
        games: (e.games || []).map(g => (g.date || g.gamecode == null || !dates.has(g.gamecode) ? g : Object.assign({}, g, { date: dates.get(g.gamecode) }))),
        rs_h2h: f.rs_h2h && f.rs_h2h.length >= (e.rs_h2h || []).length ? f.rs_h2h : e.rs_h2h,
        players: f.players,
      });
    }
    if (fileSeries && fileSeries.third && !out.third) out.third = fileSeries.third;
    return out;
  }

  const api = {
    seasonTxt, parseState, url, parseDate, dateTxt, single, teamsOf, playedGames, finalScore, roundTitle, formatTxt, leadTxt,
    seedTxt, recapsOf, meetingsTitle, meetingsNone, meetingStage, cardOf, groups, champion, pickerOptions, noPlayoffsTxt,
    hasSeries, sourceOf, mergeSeason,
  };
  if (typeof window !== 'undefined') window.SeriesCore = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
