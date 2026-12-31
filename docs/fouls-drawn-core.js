/* Fouls Drawn: the rows of docs/data/fouls_drawn (build_fouls_drawn.py), sorted, searched and put in the address. No DOM.
   Browser global FoulsDrawnCore, after constants.js and names.js; also exported for Node. */
(function () {
  'use strict';

  const node = typeof module !== 'undefined' && module.exports;
  const K = node ? require('./constants.js') : { FIRST_PBP_SEASON };
  const N = node ? require('./names.js') : window.PlayerNames;

  const KINDS = ['ft', 'off', 'other'];
  const SORTS = ['per40', 'diff', 'exp', 'fd', 'm'].concat(KINDS);
  const LUCK_GAMES = 5;
  const DEFAULT_SORT = 'per40';

  const known = v => v !== null && v !== undefined;

  /* Per 40 minutes. null = unknown. A career's kinds are over km, the minutes that have them. */
  function rates(p) {
    const per40 = p.m > 0 ? p.fd / p.m * 40 : null;
    const exp = known(p.exp) ? p.exp : null;
    const minutes = known(p.km) ? p.km : p.m;
    const kind = i => (p.k && minutes > 0 ? p.k[i] / minutes * 40 : null);
    return { per40, exp, diff: exp === null || per40 === null ? null : per40 - exp, ft: kind(0), off: kind(1), other: kind(2) };
  }

  /* 95%, from how much his fouls drawn vary from game to game around his own rate. s = sums of fd², fd·m and m². */
  function luck(p) {
    if (!(p.g >= LUCK_GAMES) || !p.s || !(p.m > 0)) return null;
    const q = p.fd / p.m;
    const v = Math.max(0, p.s[0] - 2 * q * p.s[1] + q * q * p.s[2]);
    return 1.96 * Math.sqrt(v * p.g / (p.g - 1)) / p.m * 40;
  }

  const row = p => Object.assign({ code: p.c, name: p.n, clubs: p.t || [], g: p.g, m: p.m, fd: p.fd, luck: luck(p), listed: p.l !== false }, rates(p));

  /* A season file marks who is listed; career.json holds only those. */
  const listRows = file => file.players.filter(p => p.l !== false).map(row);
  const belowRows = file => file.players.filter(p => p.l === false).map(row);

  /* A new list; unknown figures last in both directions, ties by name. */
  function sortRows(rows, key, asc) {
    const sign = asc ? 1 : -1;
    return rows.slice().sort((a, b) => {
      const x = a[key], y = b[key];
      if (known(x) !== known(y)) return known(x) ? -1 : 1;
      return (known(x) ? sign * (x - y) : 0) || a.name.localeCompare(b.name);
    });
  }

  const findPlayers = (rows, q) => rows.filter(r => N.matches(r.name, q));

  const hasKinds = season => season === 'career' || season >= K.FIRST_PBP_SEASON;
  /* A season before play-by-play has no kinds to sort by. */
  const sortFor = (sort, season) => (SORTS.includes(sort) && (hasKinds(season) || !KINDS.includes(sort)) ? sort : DEFAULT_SORT);

  /* index: seasons = those with a listed player, all = every season with a file; both newest first. */
  function parseParams(search, index) {
    const params = new URLSearchParams(search);
    const asked = params.get('season');
    const season = asked === 'career' ? 'career'
      : index.all.includes(Number(asked)) ? Number(asked)
        : index.seasons.length ? index.seasons[0] : index.all[0];
    return { season, sort: sortFor(params.get('sort'), season), asc: params.get('asc') === '1', q: params.get('q') || '' };
  }

  function buildQuery(state) {
    const params = new URLSearchParams({ season: String(state.season) });
    if (state.sort !== DEFAULT_SORT) params.set('sort', state.sort);
    if (state.asc) params.set('asc', '1');
    if (state.q) params.set('q', state.q);
    return '?' + params.toString();
  }

  const careerLine = p => 'Fouled ' + rates(p).per40.toFixed(1) + ' times per 40 minutes, career';

  /* The player's row among the careers: searched by the name career.json has, which can differ from his career page's. */
  const careerHref = p => 'fouls-drawn.html?season=career&q=' + encodeURIComponent(N.full(p.n));

  const api = { rates, luck, listRows, belowRows, sortRows, findPlayers, parseParams, buildQuery, careerLine, careerHref, hasKinds, sortFor };
  if (typeof window !== 'undefined') window.FoulsDrawnCore = api;
  if (node) module.exports = api;
})();
