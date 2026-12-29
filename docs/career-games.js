/* Pure helpers that turn a player's game file (data/players/{code}.json) into
   career highs, counters and splits. No DOM, no fetch.
   Defines one browser global, CareerGames; also exported for Node. */

(function () {
  'use strict';

  const MONTH_ORDER = [9, 10, 11, 12, 1, 2, 3, 4, 5, 6, 7, 8];
  const MONTH_LABELS = { 1: 'Jan', 2: 'Feb', 3: 'Mar', 4: 'Apr', 5: 'May', 6: 'Jun',
    7: 'Jul', 8: 'Aug', 9: 'Sep', 10: 'Oct', 11: 'Nov', 12: 'Dec' };
  const PHASES = [['rs', 'Regular season'], ['po', 'Playoffs'], ['ff', 'Final Four']];

  function decode(file, season) {
    const out = [];
    const keys = season == null ? Object.keys(file.seasons) : [String(season)];
    keys.forEach(k => {
      (file.seasons[k] || []).forEach(r => {
        const g = { season: Number(k) };
        file.cols.forEach((c, i) => { g[c] = r[i]; });
        out.push(g);
      });
    });
    return out;
  }

  function phaseBucket(ph) {
    if (ph === 'RS' || ph === 'TS') return 'rs';
    if (ph === 'PI' || ph === 'PO') return 'po';
    if (ph === 'FF') return 'ff';
    return null;
  }

  function sum(games, k) { return games.reduce((s, g) => s + (g[k] || 0), 0); }

  // Percentages are totals made / totals attempted * 100, rounded to 1 decimal; null with no attempts.
  function pct(games, m, a) {
    const att = sum(games, a);
    return att > 0 ? Math.round(sum(games, m) / att * 1000) / 10 : null;
  }

  // An average uses the games that have the figure (no SuproLeague game has PIR, a few lack minutes); null with none.
  function averages(games) {
    const n = games.length;
    const mean = k => {
      const have = games.filter(g => g[k] !== null);
      return have.length ? sum(have, k) / have.length : null;
    };
    return {
      gp: n,
      min: mean('min'), pts: mean('pts'), reb: mean('reb'), ast: mean('ast'),
      stl: mean('stl'), blk: mean('blk'), tov: mean('tov'), pir: mean('pir'),
      fg2_pct: pct(games, 'fg2m', 'fg2a'),
      fg3_pct: pct(games, 'fg3m', 'fg3a'),
      ft_pct: pct(games, 'ftm', 'fta'),
    };
  }

  // Sort order of two values of a column; a missing one comes last in both directions.
  function compareValues(a, b, asc) {
    if (a == null || b == null) return (a == null) - (b == null);
    return (a < b ? -1 : a > b ? 1 : 0) * (asc ? 1 : -1);
  }

  function careerHighs(games) {
    const fields = { pts: 'pts', reb: 'reb', ast: 'ast', stl: 'stl', blk: 'blk', fg3m: 'fg3m', pir: 'pir', min: 'min' };
    const out = {};
    Object.keys(fields).forEach(key => {
      const k = fields[key];
      let best = null;
      games.forEach(g => {
        if (g[k] == null) return;
        if (!best || g[k] > best[k] || (g[k] === best[k] && g.date >= best.date)) best = g;
      });
      out[key] = best ? { value: best[k], game: best } : null;
    });
    return out;
  }

  function counters(games) {
    let pts20 = 0, doubleDoubles = 0;
    games.forEach(g => {
      if (g.pts >= 20) pts20++;
      const tens = ['pts', 'reb', 'ast', 'stl', 'blk'].filter(k => g[k] >= 10).length;
      if (tens >= 2) doubleDoubles++;
    });
    return { pts20, doubleDoubles };
  }

  function row(label, key, games) {
    return Object.assign({ label, key }, averages(games));
  }

  function splits(games) {
    const by = pred => games.filter(pred);
    const out = [];
    out.push({ group: 'Location', rows: [row('Home', 'home', by(g => g.home === 1)), row('Away', 'away', by(g => g.home !== 1))] });
    out.push({ group: 'Result', rows: [row('Wins', 'win', by(g => g.won === 1)), row('Losses', 'loss', by(g => g.won !== 1))] });
    out.push({ group: 'Role', rows: [row('Starter', 'starter', by(g => g.st === 1)), row('Bench', 'bench', by(g => g.st === 0))] });

    const phaseRows = [];
    PHASES.forEach(([key, label]) => {
      const gs = by(g => phaseBucket(g.ph) === key);
      if (gs.length) phaseRows.push(row(label, key, gs));
    });
    out.push({ group: 'Phase', rows: phaseRows });

    const monthRows = [];
    MONTH_ORDER.forEach(m => {
      const gs = by(g => Number(String(g.date).slice(5, 7)) === m);
      if (gs.length) monthRows.push(row(MONTH_LABELS[m], String(m), gs));
    });
    out.push({ group: 'Month', rows: monthRows });

    const opps = {};
    games.forEach(g => { (opps[g.opp] = opps[g.opp] || []).push(g); });
    const oppRows = Object.keys(opps).map(code => row(code, code, opps[code]));
    oppRows.sort((a, b) => b.gp - a.gp || (a.key < b.key ? -1 : 1));
    out.push({ group: 'Opponent', rows: oppRows });
    return out;
  }

  const api = { decode, phaseBucket, averages, compareValues, careerHighs, counters, splits };
  if (typeof window !== 'undefined') window.CareerGames = api;
  if (typeof module === 'object' && module.exports) module.exports = api;
})();
