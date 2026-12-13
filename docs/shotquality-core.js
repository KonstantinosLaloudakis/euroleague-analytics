/* Shot Quality: pure helpers (formatting, sorting, URL state, row shaping). No DOM. Browser global ShotQualityCore; also exported for Node. */
(function () {
  'use strict';

  const TABS = ['players', 'teams', 'league'];
  const SORTS = ['making', 'pae', 'quality', 'fga', 'three_share', 'rim_share', 'mid_share'];

  const isNull = v => v === null || v === undefined || Number.isNaN(v);

  // Signed with a real minus; a value that rounds to zero carries no sign.
  function fmtSigned(v, d) {
    if (isNull(v)) return '—';
    const s = Math.abs(v).toFixed(d);
    if (Number(s) === 0) return (0).toFixed(d);
    return (v > 0 ? '+' : '−') + s;
  }

  function fmtFixed(v, d) {
    return isNull(v) ? '—' : Number(v).toFixed(d);
  }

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

  function parseParams(search) {
    const p = new URLSearchParams(String(search || '').replace(/^\?/, ''));
    const tab = p.get('tab'), sort = p.get('sort'), s = p.get('season');
    return {
      tab: TABS.includes(tab) ? tab : 'players',
      season: s === 'career' ? 'career' : /^\d{4}$/.test(s || '') ? parseInt(s, 10) : null,
      sort: SORTS.includes(sort) ? sort : null,
    };
  }

  // Career lists default to points above expected (the Careers-page rank); season views to shot-making.
  function defaultSort(season) { return season === 'career' ? 'pae' : 'making'; }

  // Qualifiers only, best first by the chosen key (default shot-making).
  function playerRows(file, sort) {
    const key = SORTS.includes(sort) ? sort : 'making';
    const rows = ((file && file.players) || []).filter(r => r.q === true);
    return sortRows(rows, key, 'desc');
  }

  // Career rows are qualifiers already but carry no q flag.
  function careerFile(index) {
    return { players: ((index && index.career) || []).map(r => Object.assign({}, r, { q: true })) };
  }

  // One row per team that has the side (a one-sided team has the other side null), best shot-making first.
  function teamRows(file, side) {
    const rows = [];
    ((file && file.teams) || []).forEach(t => {
      const o = t && t[side];
      if (o) rows.push(Object.assign({ code: t.code }, o));
    });
    return sortRows(rows, 'making', side === 'def' ? 'asc' : 'desc');
  }

  function trendSeries(index, key) {
    return ((index && index.league) || [])
      .filter(r => !isNull(r[key]))
      .map(r => ({ s: r.season, v: r[key] }));
  }

  // Season ticks every `step` from s0, a full step away from the newest season, which is always the last tick.
  function tickSeasons(s0, s1, step) {
    const out = [];
    for (let s = s0; s < s1; s += step) if (s === s0 || s1 - s >= step) out.push(s);
    out.push(s1);
    return out;
  }

  const api = { defaultSort, tickSeasons, TABS, SORTS, fmtSigned, fmtFixed, sortRows, parseParams, playerRows, careerFile, teamRows, trendSeries };
  if (typeof window !== 'undefined') window.ShotQualityCore = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
