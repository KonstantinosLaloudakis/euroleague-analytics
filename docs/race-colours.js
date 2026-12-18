// MVP Race series: player order and line colours.
// Colours come from a fixed 8-hue categorical palette (dark steps, validated
// against the card surface #1f2029), assigned by position in the full ordered
// list, so showing fewer players never repaints the ones still drawn.
// Players past the 8th share one muted grey ("Others").
(function () {
  const RACE_PALETTE = ['#338ced', '#e76624', '#00a888', '#d28e05', '#e24d8b', '#0aac23', '#9887ef', '#eb6263'];
  const RACE_OTHER = '#6b7080';

  // rows: [{round, player, team, score, rank}] -> [{player, team, rounds, scores, colour, other}]
  // Ordered by the latest round each player was ranked in (newest first), then by rank in it,
  // so the current ladder comes first and players who dropped out follow, most recent first.
  function raceSeries(rows) {
    const byPlayer = new Map();
    for (const r of rows) {
      if (!byPlayer.has(r.player)) byPlayer.set(r.player, { player: r.player, team: r.team, points: [] });
      byPlayer.get(r.player).points.push(r);
    }
    const series = [...byPlayer.values()].map(p => {
      const pts = p.points.slice().sort((a, b) => a.round - b.round);
      const last = pts[pts.length - 1];
      return {
        player: p.player,
        team: last.team,
        rounds: pts.map(x => x.round),
        scores: pts.map(x => x.score),
        lastRound: last.round,
        lastRank: last.rank == null ? Infinity : last.rank,
        lastScore: last.score,
      };
    });
    series.sort((a, b) => (b.lastRound - a.lastRound) || (a.lastRank - b.lastRank) || (b.lastScore - a.lastScore));
    return series.map((s, i) => ({
      player: s.player,
      team: s.team,
      rounds: s.rounds,
      scores: s.scores,
      colour: i < RACE_PALETTE.length ? RACE_PALETTE[i] : RACE_OTHER,
      other: i >= RACE_PALETTE.length,
    }));
  }

  const api = { RACE_PALETTE, RACE_OTHER, raceSeries };
  if (typeof window !== 'undefined') window.RaceColours = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
