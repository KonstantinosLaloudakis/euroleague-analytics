/* Greatest Players: pure helpers (formatting, sorting, URL state, list shaping). No DOM. Browser global GreatestCore; also exported for Node. */
(function () {
  'use strict';

  const TABS = ['career', 'best', 'season'];
  const VIEWS = ['single', '3'];

  function fmtSigned(v, digits) {
    if (v === null || v === undefined || Number.isNaN(v)) return '—';
    const s = Math.abs(v).toFixed(digits);
    if (Number(s) === 0) return (0).toFixed(digits);
    return (v > 0 ? '+' : '−') + s;
  }

  const isNull = v => v === null || v === undefined || Number.isNaN(v);

  // Stable sort on one key; null/undefined always last, in either direction.
  function sortRows(rows, key, dir) {
    const sign = dir === 'asc' ? 1 : -1;
    return rows.map((r, i) => [r, i]).sort((a, b) => {
      const x = a[0][key], y = b[0][key];
      if (isNull(x) || isNull(y)) {
        if (isNull(x) && isNull(y)) return a[1] - b[1];
        return isNull(x) ? 1 : -1;
      }
      const c = x < y ? -1 : x > y ? 1 : 0;
      return c ? c * sign : a[1] - b[1];
    }).map(p => p[0]);
  }

  // Qualifying rows of a season file, mapped to one shape for either view, best impact first.
  function seasonView(file, view) {
    const three = view === '3';
    const out = ((file && file.rows) || []).filter(r => (three ? r.q3 : r.q)).map(r => ({
      code: r.code, name: r.name, team: r.team, teams: r.teams,
      rapm: three ? r.rapm3 : r.rapm, orapm: three ? r.orapm3 : r.orapm, drapm: three ? r.drapm3 : r.drapm,
      poss: three ? r.poss3 : r.poss, wins: three ? r.wins3 : r.wins,
    }));
    return sortRows(out, 'rapm', 'desc');
  }

  function bestList(index, view) {
    return ((index || {})[view === '3' ? 'peaks' : 'seasons_best']) || [];
  }

  function parseParams(search) {
    const p = new URLSearchParams(String(search || '').replace(/^\?/, ''));
    const tab = p.get('tab'), view = p.get('view'), s = p.get('season');
    return {
      tab: TABS.includes(tab) ? tab : 'career',
      view: VIEWS.includes(view) ? view : 'single',
      season: /^\d{4}$/.test(s || '') ? parseInt(s, 10) : null,
    };
  }

  // One player's season series (impact/players.json shape: s, rapm, rapm3, q) -> bars for a small chart; null when nothing to draw.
  function impactBars(series, view) {
    const three = view === '3';
    const bars = (series || [])
      .map(r => ({ s: r.s, v: three ? r.rapm3 : r.rapm, low: three ? false : !r.q }))
      .filter(b => !isNull(b.v));
    if (!bars.length) return null;
    const vs = bars.map(b => b.v);
    return { bars, min: Math.min.apply(null, vs), max: Math.max.apply(null, vs) };
  }

  const api = { TABS, VIEWS, fmtSigned, sortRows, seasonView, bestList, parseParams, impactBars };
  if (typeof window !== 'undefined') window.GreatestCore = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
