// Historical twins for the Careers card (data/twins/{code}.json, written by build_twins.py).
//   seasonsWithTwins(file) -> season start years with at least one twin, newest first
//   defaultSeason(file)    -> the newest of those, or null
//   seasonLabel(y)         -> 2022 -> "2022-23"
//   rows(file, season)     -> [{code, name, label, team, score, line}] in file order
(function () {
  function seasonLabel(y) { return `${y}-${String(y + 1).slice(-2)}`; }

  function seasonsWithTwins(file) {
    const seasons = (file && file.seasons) || {};
    return Object.keys(seasons)
      .filter(k => seasons[k] && Array.isArray(seasons[k].twins) && seasons[k].twins.length)
      .map(Number)
      .sort((a, b) => b - a);
  }

  function defaultSeason(file) {
    const s = seasonsWithTwins(file);
    return s.length ? s[0] : null;
  }

  function rows(file, season) {
    const entry = file && file.seasons && file.seasons[String(season)];
    if (!entry || !Array.isArray(entry.twins)) return [];
    return entry.twins.map(t => ({
      code: t.code, name: t.name, label: seasonLabel(t.season), team: t.team, score: t.score, line: t.line,
    }));
  }

  const api = { seasonsWithTwins, defaultSeason, seasonLabel, rows };
  if (typeof window !== 'undefined') window.TwinsCore = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
