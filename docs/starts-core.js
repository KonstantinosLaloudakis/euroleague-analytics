/* "Is it real yet?": pure helpers (address, similar starts, their sums, this season's rows, the curve in words). No DOM. Browser
   global StartsCore; also exported for Node. Data: docs/data/starts/index.json, written by build_starts.py. */
(function () {
  'use strict';

  const PAGE = 'starts.html';
  const FALLBACK = { games: 10, wins: 6 };              // when no team of an open season has a start to show
  const PLAYOFFS = ['po', 'ff', 'final', 'title'];      // quarterfinals or further; the play-in is not enough
  const FINAL_FOUR = ['ff', 'final', 'title'];
  const CURVE_AT = [5, 10, 20];

  const winsIn = (r, n) => r.slice(0, n).split('W').length - 1;

  const url = (games, wins) => PAGE + '?games=' + games + '&wins=' + wins;

  /* Team-seasons with a record within one win after `games`, and enough games after that. w, l = the start; rw, rl = the rest. */
  function similar(data, games, wins) {
    return data.teams.filter(t => t.r.length - games >= data.min_left)
      .map(t => {
        const w = winsIn(t.r, games), rw = winsIn(t.r, t.r.length) - w;
        return { s: t.s, t: t.t, w, l: games - w, rw, rl: t.r.length - games - rw, f: t.f };
      })
      .filter(r => Math.abs(r.w - wins) <= 1)
      .sort((a, b) => Math.abs(a.w - wins) - Math.abs(b.w - wins) || b.s - a.s || a.t.localeCompare(b.t));
  }

  /* The seasons of the sample in which no team has enough games after `games`, so none of theirs can be similar. */
  function shortSeasons(data, games) {
    const longest = new Map();
    data.teams.forEach(t => longest.set(t.s, Math.max(longest.get(t.s) || 0, t.r.length)));
    return [...longest.keys()].filter(s => longest.get(s) - games < data.min_left).sort((a, b) => a - b);
  }

  /* The value below which the share `q` of the sorted values lies, linear between two of them (as numpy does). */
  function percentile(sorted, q) {
    const at = q * (sorted.length - 1), i = Math.floor(at);
    return sorted[i] + (at - i) * ((sorted[i + 1] === undefined ? sorted[i] : sorted[i + 1]) - sorted[i]);
  }

  /* n = similar teams; pct, lo, hi = mean, 10th and 90th percentile of their win percentages in the rest (null when there are too
     few); playoffs, ff, titles = [k, m]. The stopped season had no playoffs, so its teams are not in m. */
  function summary(rows, data) {
    const rest = rows.map(r => r.rw / (r.rw + r.rl)).sort((a, b) => a - b);
    const enough = rows.length >= data.min_similar;
    const ran = rows.filter(r => r.s !== data.stopped);
    const count = stages => [ran.filter(r => stages.includes(r.f)).length, ran.length];
    return {
      n: rows.length,
      pct: enough ? rest.reduce((s, x) => s + x, 0) / rest.length : null,
      lo: enough ? percentile(rest, 0.1) : null,
      hi: enough ? percentile(rest, 0.9) : null,
      playoffs: count(PLAYOFFS), ff: count(FINAL_FOUR), titles: count(['title']),
    };
  }

  /* The open season's teams with a start: their record after at most `last` games, best first, with what similar ones did. */
  function nowRows(data) {
    if (!data.now) return [];
    return data.now.teams.filter(t => t.r.length >= data.first)
      .map(t => {
        const games = Math.min(t.r.length, data.last), w = winsIn(t.r, games);
        return Object.assign({ t: t.t, games, w, l: games - w }, summary(similar(data, games, w), data));
      })
      .sort((a, b) => b.w / b.games - a.w / a.games || b.w - a.w || a.t.localeCompare(b.t));
  }

  /* The start of the team in the middle of this season's table. */
  function defaultStart(data) {
    const rows = nowRows(data);
    if (!rows.length) return Object.assign({}, FALLBACK);
    const { games, w } = rows[Math.floor(rows.length / 2)];
    return { games, wins: w };
  }

  function parseQuery(search, data) {
    const p = new URLSearchParams(search);
    const whole = k => (/^\d+$/.test(p.get(k) || '') ? +p.get(k) : NaN);
    const games = whole('games'), wins = whole('wins');
    return games >= data.first && games <= data.last && wins >= 0 && wins <= games ? { games, wins } : defaultStart(data);
  }

  const percent = x => Math.round(100 * x) + '%';
  const listed = a => (a.length < 2 ? a.join('') : a.slice(0, -1).join(', ') + ' and ' + a[a.length - 1]);

  /* The chart's shares after 5, 10 and 20 games, and after how many games each first passes half. */
  function curveText(data) {
    const at = CURVE_AT.map(n => data.curve.find(p => p.n === n)).filter(Boolean);
    if (!at.length) return '';
    const last = data.curve[data.curve.length - 1].n;
    const half = key => (data.curve.find(p => p[key][0] > 0.5) || {}).n;
    const rec = half('rec'), net = half('net');
    const shares = 'About ' + percent(at[0].rec[0]) + ' of a team\u2019s edge over .500 lasts after '
      + listed(at.map((p, i) => (i ? percent(p.rec[0]) + ' after ' + p.n : p.n + ' games')))
      + '; for its net rating edge the shares are ' + listed(at.map(p => percent(p.net[0]))) + '.';
    const passes = rec && net ? 'The record passes half after ' + rec + ' games, net rating after ' + net + '.'
      : rec ? 'The record passes half after ' + rec + ' games; net rating does not within ' + last + '.'
        : net ? 'The record does not pass half within ' + last + ' games; net rating does after ' + net + '.'
          : 'Neither passes half within ' + last + ' games.';
    return shares + ' ' + passes;
  }

  const api = { parseQuery, url, similar, shortSeasons, summary, nowRows, defaultStart, curveText };
  if (typeof window !== 'undefined') window.StartsCore = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
