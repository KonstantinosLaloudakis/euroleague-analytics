'use strict';

/* Numbers behind the season replay card (season-replay.js); data from build_starts.py: a club is {t, w: 'WLW…', o, d} with the
   offence and defence after each game, null before the first rating. One browser global, SeasonReplayCore; also exported for Node. */
(function () {
  const EARLY = 5;   // before this game the ratings swing too much: no axes set by them, no trail

  const games = data => Math.max(0, ...data.teams.map(t => t.w.length));

  /* The club at its last game up to n; over = it has played fewer than n. null without a rating. */
  function at(team, n) {
    const k = Math.min(n, team.w.length), o = team.o[k - 1], d = team.d[k - 1];
    if (o == null || d == null) return null;
    const w = team.w.slice(0, k).split('W').length - 1;
    return { n: k, o, d, w, l: k - w, over: team.w.length < n };
  }

  /* The first game that counts: EARLY, or 1 in a season with fewer games than that. */
  const start = data => (games(data) < EARLY ? 1 : EARLY);

  /* The club's positions from start(data) up to game n. */
  function trail(data, team, n) {
    const out = [];
    for (let k = start(data); k <= Math.min(n, team.w.length); k++) {
      const p = at(team, k);
      if (p) out.push(p);
    }
    return out;
  }

  /* Fixed axes for a season: every position from start(data) on, 1 point of room on each side. */
  function ranges(data) {
    const from = start(data);
    const range = key => {
      const v = data.teams.flatMap(t => t[key].slice(from - 1)).filter(x => x != null);
      return [Math.min(...v) - 1, Math.max(...v) + 1];
    };
    return { o: range('o'), d: range('d') };
  }

  /* Where a point sits in the plot, 0..1 each way, outside points at the edge. y = 0 is the top: the best (lowest) defence. */
  function place(point, r) {
    const share = (v, [lo, hi]) => Math.min(1, Math.max(0, (v - lo) / (hi - lo)));
    return { x: share(point.o, r.o), y: share(point.d, r.d) };
  }

  /* The club followed at first: the champion, else the best final net rating, ties by code. */
  function follow(data, champion) {
    if (data.teams.some(t => t.t === champion)) return champion;
    const net = t => {
      const p = at(t, t.w.length);
      return p ? Math.round((p.o - p.d) * 10) : -Infinity;   // in tenths, so that equal ratings tie
    };
    return data.teams.slice().sort((a, b) => net(b) - net(a) || a.t.localeCompare(b.t))[0].t;
  }

  function sentence(name, team, n) {
    const p = at(team, n);
    return p ? name + ' after ' + p.n + (p.n === 1 ? ' game: ' : ' games: ') + p.w + '–' + p.l
      + ', offence ' + p.o.toFixed(1) + ', defence ' + p.d.toFixed(1) : '';
  }

  const api = { EARLY, games, at, start, trail, ranges, place, follow, sentence };
  if (typeof window !== 'undefined') window.SeasonReplayCore = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
