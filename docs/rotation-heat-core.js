// Rotation heatmap card on the Team page (data/rotations/teams/{S}.json, written by build_rotation_teams).
//   rows(summary, code, {all}) -> [{code, name, gp, gs, mpg, heat}]; players under 3 games unless all
//   hiddenCount(summary, code) -> number of players under 3 games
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
    return players(summary, code).filter(p => all || p.gp >= MIN_GP);
  }

  function hiddenCount(summary, code) {
    return players(summary, code).filter(p => p.gp < MIN_GP).length;
  }

  function cellText(name, minute, pct) {
    return `${name} · minute ${minute} · on court in ${pct}% of games`;
  }

  function quarterOf(m) { return Math.min(4, Math.max(1, Math.ceil(m / 10))); }

  const api = { rows, hiddenCount, cellText, quarterOf };
  if (typeof window !== 'undefined') window.RotationHeat = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
