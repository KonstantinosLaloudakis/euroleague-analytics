/* Seasons: pure helpers (addresses, format line, playoffs, standings, rating bars, leaders, trends). No DOM. Browser global
   SeasonsCore; also exported for Node. Small formats come from ClubsCore. Data shapes: docs/data/season_pages/, written by
   build_seasons.py. */
(function () {
  'use strict';

  const C = typeof module !== 'undefined' && module.exports ? require('./clubs-core.js') : window.ClubsCore;
  const K = typeof module !== 'undefined' && module.exports ? require('./constants.js') : { SUPRO };

  /* The season asked for: null when none, {season, comp} for the SuproLeague ("2000s"), NaN when it is neither that nor a
     4-digit year. */
  function parseQuery(search) {
    const s = new URLSearchParams(search).get('season') || '';
    if (s === K.SUPRO.id) return { season: K.SUPRO.season, comp: K.SUPRO.comp };
    return !s ? null : /^\d{4}$/.test(s) ? +s : NaN;
  }

  const url = season => (season == null ? 'seasons.html' : 'seasons.html?season=' + encodeURIComponent(season));
  const seriesUrl = (season, id) => 'series.html?season=' + encodeURIComponent(season) + '&id=' + encodeURIComponent(id);
  const replayUrl = (season, gamecode) => C.replayUrl({ season: encodeURIComponent(season), gamecode });

  const QF = { best_of_3: 'best-of-three', best_of_5: 'best-of-five' };

  /* "24 teams, 4 groups, Top 16, best-of-five quarterfinals, Final Four": what is known of it. `r16` marks the one season
     with a round of 16 and, in place of the Final Four, best-of-five series. */
  function formatLine(f) {
    return [
      f.teams && C.count(f.teams, 'team'),
      f.groups === 1 ? 'one table' : f.groups > 1 && f.groups + ' groups',
      f.top16 && 'Top 16',
      f.playin && 'play-in',
      f.r16 && 'round of 16',
      QF[f.qf] && QF[f.qf] + ' quarterfinals',
      f.final_four ? 'Final Four' : f.r16 && 'best-of-five semifinals and final',
    ].filter(Boolean).join(', ');
  }

  const otText = ot => (!ot ? '' : ot === 1 ? 'after overtime' : 'after ' + ot + ' overtimes');

  /* ── Playoffs ───────────────────────────────────────────────── */

  const ROUNDS = [['pi', 'Play-in'], ['r16', 'Round of 16'], ['qf', 'Quarterfinals'], ['sf', 'Semifinals'], ['third', 'Third place'], ['final', 'Final']];

  /* [{title, lines}] of the rounds that have games. A line: {label, title, sides: [{code, score, won}], note, series, replay};
     series and replay = addresses or null (the play-in has no series page). */
  function playoffRounds(season, series) {
    return ROUNDS.map(([round, title]) => ({
      title,
      lines: series.filter(s => s.round === round).map(s => ({
        label: s.label,
        title,
        sides: [s.home, s.away].map((code, i) => ({ code, score: s.score[i], won: s.winner === code })),
        note: s.best_of > 1 ? 'Best of ' + s.best_of + (s.winner ? '' : ', not over') : '',
        series: s.id ? seriesUrl(season, s.id) : null,
        replay: s.replay && s.gamecode != null ? replayUrl(season, s.gamecode) : null,
      })),
    })).filter(g => g.lines.length);
  }

  /* ── Standings ──────────────────────────────────────────────── */

  /* The tables in order, each with its heading; null when the season had a single table. */
  function standingsBlocks(standings) {
    return standings.RS.map(g => ({ title: g.group == null ? null : 'Group ' + g.group, rows: g.rows }))
      .concat(standings.TS.map(g => ({ title: 'Top 16' + (g.group == null ? '' : ', group ' + g.group), rows: g.rows })));
  }

  /* No column when all it could say is that the season is being played or was stopped. */
  const showFinish = rows => rows.some(r => r.finish && r.finish !== 'playing' && r.finish !== 'stopped');

  /* row: the official record and the wins taken off. */
  function penaltyNote(row, name) {
    const played = row.w + row.penalty;
    return C.penaltyText({ w: played, l: row.l, penalty: row.penalty }, name) + ' The record as played was ' + C.wl(played, row.l) + '.';
  }

  /* ── Team ratings ───────────────────────────────────────────── */

  /* Bars from a shared zero; positions and widths in percent of the track. */
  function ratingBars(ratings) {
    const values = ratings.map(r => Number(r.rating));
    const lo = Math.min(0, ...values), size = Math.max(0, ...values) - lo || 1;
    const at = v => 100 * (v - lo) / size;
    return {
      zero: at(0),
      rows: ratings.map((r, i) => Object.assign({}, r, {
        side: values[i] < 0 ? 'down' : 'up', left: at(Math.min(0, values[i])), width: at(Math.max(0, values[i])) - at(Math.min(0, values[i])),
      })),
    };
  }

  /* ── Players ────────────────────────────────────────────────── */

  const LEADERS = [['pts', 'PTS'], ['reb', 'REB'], ['ast', 'AST'], ['stl', 'STL'], ['blk', 'BLK'], ['pir', 'PIR'], ['impact', 'Impact']];
  const BESTS = [['pts', 'PTS'], ['reb', 'REB'], ['ast', 'AST'], ['fg3m', '3PM'], ['pir', 'PIR']];

  const leaderTabs = leaders => LEADERS.filter(([k]) => (leaders[k] || []).length);
  const bestTabs = best => BESTS.filter(([k]) => (best[k] || []).length);
  const leaderValue = (key, v) => (key === 'impact' ? C.signed(v) : Number(v).toFixed(1));

  const qualification = (n, status) => 'Players with at least ' + C.count(n, 'game') + ' (half of the most any club '
    + (status === 'playing' ? 'has played so far' : 'played') + ').';

  /* ── The league ─────────────────────────────────────────────── */

  const TRENDS = [['pace', 'Pace', '', '', 'possessions a game for each team'], ['pts', 'Points a game', '', '', 'for each team'],
    ['fg3_rate', 'Three-point share', '%', ' points', 'of all shots from the field']];

  /* [{key, label, value, change, detail}] of the numbers the season has. */
  function trendTiles(trend, season) {
    const before = C.season(season - 1);
    return TRENDS.filter(([k]) => trend[k] && trend[k].v != null).map(([key, label, unit, points, detail]) => {
      const { v, diff } = trend[key];
      const change = diff == null ? '' : diff === 0 ? 'the same as in ' + before
        : (diff > 0 ? 'up ' : 'down ') + Math.abs(diff).toFixed(1) + points + ' from ' + before;
      return { key, label, value: Number(v).toFixed(1) + unit, change, detail };
    });
  }

  /* seasons.trend (seasons.py) again, for pace and points: pace.json is rewritten after the season files are built, so the season
     being played takes these two from it. paceLeague = its `league` rows. A number it lacks for `season` stays as given; a new
     trend is returned and nothing is changed. */
  function liveTrend(trend, season, paceLeague) {
    const rows = Array.isArray(paceLeague) ? paceLeague : [];
    const value = (s, field) => {
      const row = rows.find(r => r && r.season === s);
      return row && Number.isFinite(row[field]) ? row[field] : null;
    };
    const shown = v => Number(v.toFixed(1));
    const out = Object.assign({}, trend);
    for (const [key, field] of [['pace', 'pace'], ['pts', 'pts_per_game']]) {
      const v = value(season, field), prev = value(season - 1, field);
      if (v != null) out[key] = { v, prev, diff: prev == null ? null : shown(shown(v) - shown(prev)) + 0 };
    }
    return out;
  }

  const api = {
    LEADERS, BESTS, parseQuery, url, seriesUrl, replayUrl, formatLine, otText, playoffRounds, standingsBlocks, showFinish, penaltyNote,
    ratingBars, leaderTabs, bestTabs, leaderValue, qualification, trendTiles, liveTrend,
  };
  if (typeof window !== 'undefined') window.SeasonsCore = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
