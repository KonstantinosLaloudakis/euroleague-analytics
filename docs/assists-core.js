/* Rows and sentences of the Playmaking page from one season file of build_assists.py (network.html, "Where assists land").
   No DOM here. One browser global, AssistsCore; in Node the same object is module.exports. */
(function () {
  'use strict';

  /* A zone list of the files is [rim, corner 3, three above the break, mid-range, no shot row]. */
  const ZONES = [
    { key: 'rim', label: 'Rim', word: 'rim' },
    { key: 'corner', label: 'Corner 3', word: 'corner 3' },
    { key: 'above', label: 'Other 3', word: 'other 3' },
    { key: 'mid', label: 'Mid-range', word: 'mid-range' },
  ];
  const TOP = 20;          // rows of a league table
  const MIN_PLAYMAKER = 5; // assists to be in the playmakers table
  const FULL_BAR = 60;     // assists to be listed in a whole season

  /* ── Address ── */

  function parseQuery(search, index) {
    const q = new URLSearchParams(search);
    const season = Number(q.get('season'));
    return { season: index.seasons.includes(season) ? season : index.season, team: q.get('team') };
  }

  function url(season, team) {
    const q = new URLSearchParams();
    if (season !== null) q.set('season', season);
    if (team) q.set('team', team);
    return 'network.html?' + q;
  }

  /* ── Zone lists ── */

  const sum = list => list.reduce((s, n) => s + n, 0);
  const total = zones => sum(zones);
  const add = (into, zones) => zones.forEach((n, i) => { into[i] += n; });
  const none = () => [0, 0, 0, 0, 0];

  /* Shares of the baskets with a spot. */
  function shares(zones) {
    const placed = sum(zones.slice(0, ZONES.length));
    return ZONES.map((_, i) => (placed ? zones[i] / placed : null));
  }

  /* "8 rim, 2 corner 3": the counts, the empty zones left out. */
  function breakdown(zones) {
    return ZONES.map(z => z.word).concat('spot unknown')
      .map((word, i) => (zones[i] ? zones[i] + ' ' + word : ''))
      .filter(Boolean).join(', ');
  }

  /* ── Pairs ── */

  /* [passer, scorer, rim, corner, above, mid, no shot row, threes] of one club */
  function pairOf(row) {
    const zones = row.slice(2, 7), count = total(zones);
    return { from: row[0], to: row[1], count, fg2: count - row[7], fg3: row[7], zones };
  }

  const byCode = (a, b) => (a < b ? -1 : a > b ? 1 : 0);

  /* One club's players (most involved first) and pairs (most assists first). */
  function clubData(file, code) {
    const club = file.teams[code];
    const edges = club.pairs.map(pairOf);
    const players = Object.entries(club.players).map(([id, gp]) => {
      const given = edges.filter(e => e.from === id), zones = none();
      given.forEach(e => add(zones, e.zones));
      const ast = total(zones);
      return { id, name: file.names[id], gp, ast_given: ast,
        ast_received: sum(edges.filter(e => e.to === id).map(e => e.count)),
        ast_per_game: gp ? Math.round(10 * ast / gp) / 10 : 0, unique_targets: given.length, zones };
    });
    players.sort((a, b) => (b.ast_given + b.ast_received) - (a.ast_given + a.ast_received) || byCode(a.id, b.id));
    return { players, edges };
  }

  /* A listed player's own expected points and how many clubs they cover; null when not listed. */
  function ownExp(file, id) {
    const p = file.players[id];
    return p && p.exp !== null ? { exp: p.exp, clubs: p.t.length } : null;
  }

  /* ── League tables ── */

  /* Every passer over all his clubs: assists, games, targets {scorer: counts}, and his club (the latest one,
     or, when the file does not say, the one with most of his assists). */
  function passers(file) {
    const found = new Map();
    for (const [code, club] of Object.entries(file.teams)) {
      const here = new Map();
      for (const row of club.pairs) {
        const pair = pairOf(row);
        here.set(pair.from, (here.get(pair.from) || 0) + pair.count);
        if (!found.has(pair.from)) found.set(pair.from, { id: pair.from, ast: 0, gp: 0, targets: new Map(), clubs: new Map() });
        const p = found.get(pair.from);
        /* `team` = the club where most of the pair's assists were */
        const t = p.targets.get(pair.to) || { count: 0, fg2: 0, fg3: 0, team: code, most: 0 };
        if (pair.count > t.most) Object.assign(t, { team: code, most: pair.count });
        t.count += pair.count;
        t.fg2 += pair.fg2;
        t.fg3 += pair.fg3;
        p.targets.set(pair.to, t);
      }
      for (const [id, ast] of here) {
        const p = found.get(id);
        p.ast += ast;
        p.gp += club.players[id];
        p.clubs.set(code, ast);
      }
    }
    for (const p of found.values()) {
      const listed = file.players[p.id];
      p.team = listed ? listed.t[listed.t.length - 1]
        : [...p.clubs].sort((a, b) => b[1] - a[1] || byCode(a[0], b[0]))[0][0];
    }
    return [...found.values()];
  }

  const perGame = (n, gp, places) => (gp ? Number((n / gp).toFixed(places)) : 0);

  function combos(file) {
    const rows = [];
    for (const p of passers(file)) {
      for (const [to, t] of p.targets) {
        rows.push({ passer: file.names[p.id], passer_id: p.id, scorer: file.names[to], scorer_id: to, team: t.team,
          count: t.count, fg2: t.fg2, fg3: t.fg3, per_game: perGame(t.count, p.gp, 2) });
      }
    }
    rows.sort((a, b) => b.count - a.count || b.per_game - a.per_game || byCode(a.passer_id, b.passer_id) || byCode(a.scorer_id, b.scorer_id));
    return rows.slice(0, TOP);
  }

  function playmakers(file) {
    const rows = passers(file).filter(p => p.ast >= MIN_PLAYMAKER).map(p => {
      const [to, top] = [...p.targets].sort((a, b) => b[1].count - a[1].count || byCode(a[0], b[0]))[0];
      return { player: file.names[p.id], player_id: p.id, team: p.team, ast: p.ast, per_game: perGame(p.ast, p.gp, 1),
        unique_targets: p.targets.size, top_target: file.names[to], top_target_id: to, top_target_count: top.count };
    });
    rows.sort((a, b) => b.ast - a.ast || b.per_game - a.per_game || byCode(a.player_id, b.player_id));
    return rows.slice(0, TOP);
  }

  /* ── Where assists land ── */

  /* id, ast, the share of each zone and the expected points */
  function landRow(id, zones, exp) {
    const row = { id, ast: total(zones), exp };
    shares(zones).forEach((s, i) => { row[ZONES[i].key] = s; });
    return row;
  }

  const playerRows = file => sortRows(Object.entries(file.players).map(([id, p]) =>
    Object.assign(landRow(id, p.zones, p.exp), { name: file.names[id], teams: p.t })), 'exp', false);

  const teamRows = file => sortRows(Object.entries(file.teams).map(([code, t]) => landRow(code, t.zones, t.exp)), 'exp', false);

  const leagueRow = file => landRow('league', file.league.assisted, file.league.exp);

  /* A new list by `key`; rows without a value go last, ties by assists. */
  function sortRows(rows, key, asc) {
    return [...rows].sort((a, b) => {
      const x = a[key], y = b[key];
      if ((x === null) !== (y === null)) return x === null ? 1 : -1;
      return (x === y ? 0 : (x - y) * (asc ? 1 : -1)) || b.ast - a.ast || byCode(a.id, b.id);
    });
  }

  /* ── Words ── */

  const points = x => x.toFixed(2);

  /* `season` = its label, `open` = it is still being played. */
  function sentence(file, season, open) {
    const { exp, unassisted } = file.league;
    if (exp === null) return '';
    return 'In ' + season + (open ? ' so far,' : '') + ' an assisted basket came from a spot worth ' + points(exp) + ' points on average'
      + (unassisted === null ? '.' : '; a basket without an assist, ' + points(unassisted) + '.');
  }

  function worthText(file) {
    const parts = ZONES.map((z, i) => (file.league.worth[i] === null ? '' : z.word + ' ' + points(file.league.worth[i]))).filter(Boolean);
    return parts.length ? 'Expected points of an assisted basket, by spot: ' + parts.join(' · ') : '';
  }

  function listedText(file, open) {
    return 'Listed: players with ' + file.min + ' or more assists'
      + (open && file.min < FULL_BAR ? ' so far. The bar rises to ' + FULL_BAR + ' as the season goes on.' : '.');
  }

  const api = { ZONES, parseQuery, url, total, shares, breakdown, clubData, ownExp, combos, playmakers, playerRows, teamRows, leagueRow,
    sortRows, sentence, worthText, listedText };
  if (typeof window !== 'undefined') window.AssistsCore = api;
  if (typeof module === 'object' && module.exports) module.exports = api;
})();
