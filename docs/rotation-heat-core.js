// Data rules of the rotation heatmap card drawn by rotation-heat.js. Data: data/rotations/teams/{S}.json, written by build_rotations.py.
//   rows(summary, code, {all}) -> [{code, name, gp, gs, mpg, heat}]; players under 3 games unless all
//     (when nobody has 3 games yet, every player is shown)
//   hiddenCount(summary, code) -> players under 3 games the Show-all toggle would add (0 when nobody has 3 games)
//   seasonsFor(idx, code)      -> seasons of teams/index.json for the team, newest first, [] when absent
//   cellText(name, minute, pct) -> readout line (minute is 1-based; name already shortened)
//   quarterOf(minute)          -> 1..4
(function () {
  const MIN_GP = 3;

  function players(summary, code) {
    const t = summary && summary.teams && summary.teams[code];
    return t && Array.isArray(t.players) ? t.players : [];
  }

  function rows(summary, code, opts) {
    const all = !!(opts && opts.all);
    const list = players(summary, code);
    const regulars = list.filter(p => p.gp >= MIN_GP);
    return all || !regulars.length ? list : regulars;
  }

  function hiddenCount(summary, code) {
    const list = players(summary, code);
    const regulars = list.filter(p => p.gp >= MIN_GP).length;
    return regulars ? list.length - regulars : 0;
  }

  function seasonsFor(idx, code) {
    const l = idx && Array.isArray(idx[code]) ? idx[code] : [];
    return l.slice().sort((a, b) => b - a);
  }

  function cellText(name, minute, pct) {
    return `${name} · minute ${minute} · on court in ${pct}% of games`;
  }

  function quarterOf(m) { return Math.min(4, Math.max(1, Math.ceil(m / 10))); }

  const api = { rows, hiddenCount, seasonsFor, cellText, quarterOf };
  if (typeof window !== 'undefined') window.RotationHeat = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
