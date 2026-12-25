/* How Possessions Start: pure helpers (address, table rows, sentences made from the numbers). No DOM. Browser global
   PossessionStartsCore, after clubs-core.js; also exported for Node.
   Data shapes: docs/data/possession_starts/index.json and {S}.json, written by build_possession_starts.py. */
(function () {
  'use strict';

  const C = typeof window !== 'undefined' && window.ClubsCore ? window.ClubsCore : require('./clubs-core.js');

  const DASH = '\u2013';
  const MIN = 20;   // fewer possessions have no rate
  const STARTS = ['steal', 'turnover', 'rebound', 'score', 'timeout', 'other'];
  /* A start as a table row, as a short label, and after "possessions" or "a team scored ...". */
  const NAMES = {
    steal: { row: 'Starts with a steal', short: 'Steal', after: 'after a steal' },
    turnover: { row: 'After another turnover', short: 'Turnover', after: 'after another turnover' },
    rebound: { row: 'After a defensive rebound', short: 'Rebound', after: 'after a defensive rebound' },
    score: { row: 'After the opponent scores', short: 'Opp. score', after: 'after the opponent scores' },
    timeout: { row: 'After its own timeout', short: 'Timeout', after: 'after their own timeout' },
    other: { row: 'Other starts', short: 'Other', after: 'from the other starts' },
  };

  /* ── Address ────────────────────────────────────────────────── */

  const has = (index, season) => season === 'all' || index.seasons.some(r => r.s === season);

  /* {season: 'all' or a start year, team: a code or null}. A team that did not play the season is the page's to drop. */
  function parseQuery(search, index) {
    const p = new URLSearchParams(search);
    const s = p.get('season') || '', team = (p.get('team') || '').toUpperCase();
    const season = s === 'all' ? s : /^\d{4}$/.test(s) && has(index, +s) ? +s : index.season;
    return { season, team: /^[A-Z0-9]{3}$/.test(team) ? team : null };
  }

  function url(season, team, index) {
    const q = (has(index, season) ? ['season=' + season] : []).concat(team ? ['team=' + encodeURIComponent(team)] : []);
    return 'possession-starts.html' + (q.length ? '?' + q.join('&') : '');
  }

  /* ── Formats ────────────────────────────────────────────────── */

  const points = x => (x === null ? DASH : x.toFixed(2));
  const percent = x => (x === null ? DASH : x > 0 && x < 0.005 ? 'under 1%' : Math.round(100 * x) + '%');
  const rate = (pts, n) => (n >= MIN ? pts / n : null);
  const sum = list => list.reduce((a, b) => a + b, 0);

  const listed = list => (list.length < 2 ? list.join('') : list.slice(0, -1).join(', ') + ' and ' + list[list.length - 1]);

  /* ── What a start is worth ──────────────────────────────────── */

  /* league = {start: {n, pts, sec, x}} -> a row per start; share = of all possessions. */
  function worthRows(league) {
    const total = sum(STARTS.map(k => (league[k] ? league[k].n : 0)));
    return STARTS.map(k => {
      const v = league[k] || { n: 0, pts: 0 };
      const enough = v.n >= MIN;
      return { k, n: v.n, share: total ? v.n / total : null, ppp: rate(v.pts, v.n), sec: enough && v.sec !== undefined ? v.sec : null,
        x: enough && v.x !== undefined ? v.x : null };
    });
  }

  /* The widest gap between two kinds of start, on the figures as shown. "Other" is not a kind of start. */
  function lead(rows) {
    const rated = rows.filter(r => r.k !== 'other' && r.ppp !== null).map(r => ({ k: r.k, v: points(r.ppp) }));
    if (rated.length < 2) return 'Too few possessions yet to compare the starts.';
    const all = rated.map(r => r.v).sort();
    const high = all[all.length - 1], low = all[0];
    if (high === low) return 'Teams scored ' + high + ' points per possession after every kind of start.';
    const at = v => listed(rated.filter(r => r.v === v).map(r => NAMES[r.k].after));
    return 'Teams scored ' + high + ' points per possession ' + at(high) + ' and ' + low + ' ' + at(low) + ': a gap of '
      + (high - low).toFixed(2) + ', the widest in this table.';
  }

  /* second = {n, pts}: possessions with an offensive rebound, and their points from the first one on. */
  function secondText(second, rows) {
    const total = sum(rows.map(r => r.n));
    if (second.n < MIN) return '';
    return 'Second chances: ' + percent(second.n / total) + ' of possessions had an offensive rebound, and from that rebound on they scored '
      + points(second.pts / second.n) + ' points each. The table counts these points too.';
  }

  function otherText(rows) {
    const r = rows.find(x => x.k === 'other');
    if (!r.n) return '';
    return 'Not in the table: ' + percent(r.share) + ' of possessions. They open a period or follow the team\u2019s own free throws, or the play-by-play does not show how they began.'
      + (r.ppp === null ? '' : ' They scored ' + points(r.ppp) + ' points each.');
  }

  /* ── Through the years ──────────────────────────────────────── */

  function yearLines(index) {
    const values = {};
    STARTS.forEach(k => {
      values[k] = index.seasons.map(r => {
        const [n, pts] = r.league[k] || [0, 0];
        return rate(pts, n);
      });
    });
    return { seasons: index.seasons.map(r => r.s), values };
  }

  /* ── Margin ─────────────────────────────────────────────────── */

  /* teams of a season file -> [{t, parts: {start: points a game for minus against}, total}], best total first. g = the
     games in the margin; a team without one is left out. */
  function marginRows(teams) {
    return Object.keys(teams).filter(t => teams[t].g > 0).map(t => {
      const { g, margin } = teams[t];
      const parts = {};
      STARTS.forEach(k => {
        const [f, a] = margin[k] || [0, 0];
        parts[k] = (f - a) / g;
      });
      const total = sum(STARTS.map(k => (margin[k] ? margin[k][0] - margin[k][1] : 0))) / g;
      return { t, parts, total };
    }).sort((a, b) => b.total - a.total || a.t.localeCompare(b.t));
  }

  /* Where the points of a margin's part come from. */
  const comesFrom = k => (k === 'other' ? 'other starts'
    : 'possessions ' + (k === 'steal' ? 'that start with a steal' : k === 'timeout' ? 'after its own timeout' : NAMES[k].after));

  /* One sentence about the best margin. name = team code -> name. */
  function marginText(rows, name) {
    if (!rows.length) return '';
    const best = C.signed(rows[0].total);
    if (!best.startsWith('+')) return 'No team has scored more than its opponents yet.';
    const top = rows.filter(r => C.signed(r.total) === best);
    if (top.length > 1) return listed(top.map(r => name(r.t))) + ' share the best margin, ' + best + ' points a game.';
    const { t, parts } = top[0];
    const k = STARTS.reduce((a, b) => (parts[b] > parts[a] ? b : a));
    const most = C.signed(parts[k]);
    return name(t) + ' has the best margin, ' + best + ' points a game.'
      + (most.startsWith('+') ? ' Its biggest plus, ' + most + ' a game, comes from ' + comesFrom(k) + '.' : '');
  }

  /* ── One team ───────────────────────────────────────────────── */

  /* A row per start: {n, share, ppp} for the team, its opponents and the league. */
  function teamRows(file, team) {
    const own = file.teams[team] || { off: {}, def: {} };
    const side = block => {
      const get = k => {
        const v = block[k] || [0, 0];
        return Array.isArray(v) ? v : [v.n, v.pts];
      };
      const total = sum(STARTS.map(k => get(k)[0]));
      return k => {
        const [n, pts] = get(k);
        return { n, share: total ? n / total : null, ppp: rate(pts, n) };
      };
    };
    const off = side(own.off), def = side(own.def), league = side(file.league);
    return STARTS.map(k => ({ k, team: off(k), opp: def(k), league: league(k) }));
  }

  /* ── Misses ─────────────────────────────────────────────────── */

  const ZONES = ['rim', 'mid', 'three'];

  /* Possessions, points and the share of quick first shots, all summed over the same rows: the seasons with real
     clocks. A row's misses are [possessions, points, quick, timed]. */
  function missSums(index) {
    const seasons = [], sums = {};
    index.seasons.forEach(r => {
      let timed = false;
      ZONES.forEach(z => {
        const v = r.misses[z];
        if (!v || v[2] === null) return;
        const out = sums[z] || (sums[z] = [0, 0, 0, 0]);
        v.forEach((x, i) => { out[i] += x; });
        timed = true;
      });
      if (timed) seasons.push(r.s);
    });
    const zones = {};
    Object.keys(sums).forEach(z => {
      const [n, pts, quick, shots] = sums[z];
      zones[z] = { n, pts, quick: shots ? quick / shots : null };
    });
    return { seasons, zones };
  }

  /* The answer to "do long rebounds start fast breaks?": a missed three against a miss at the rim. */
  function missText(misses) {
    const { three, rim } = misses;
    if (![three, rim].every(z => z && z.n >= MIN && z.quick !== null)) return 'Too few timed misses yet to say.';
    const q = percent(three.quick), qRim = percent(rim.quick);
    const p = points(three.pts / three.n), pRim = points(rim.pts / rim.n);
    const after = 'After a missed three (the long rebounds)';
    const shots = q === qRim ? 'As often as misses at the rim do. ' + after + ' as after a miss at the rim, ' + q + ' of first shots came within 8 seconds.'
      : (parseFloat(q) > parseFloat(qRim) ? 'More often than misses at the rim do. ' : 'Less often than misses at the rim do. ') + after + ', ' + q + ' of first shots came within 8 seconds, against ' + qRim
        + ' after a miss at the rim.';
    return shots + (Math.abs(p - pRim) < 0.045 ? ' Points per possession were much the same: ' + p + ' and ' + pRim + '.'
      : ' Points per possession were ' + p + ' after a missed three and ' + pRim + ' after a miss at the rim.');
  }

  /* ── What repeats ───────────────────────────────────────────── */

  /* stability = {often: {start: r}, worth: {start: r}}, first against second half of a team's season. */
  function stabilityText(stability) {
    const values = block => STARTS.filter(k => k !== 'other').map(k => block[k]).filter(v => v !== null && v !== undefined);
    const often = values(stability.often), worth = values(stability.worth);
    if (!often.length || !worth.length || Math.min(...often) < 0.3 || Math.max(...worth) >= 0.2) return '';
    return 'How often a team gets each start is something it mostly keeps doing. How well it scores after it, compared with its own average, is not.';
  }

  const api = { STARTS, NAMES, parseQuery, url, points, percent, worthRows, lead, secondText, otherText, yearLines, marginRows, marginText,
    teamRows, missSums, missText, stabilityText };
  if (typeof window !== 'undefined') window.PossessionStartsCore = api;
  if (typeof module === 'object' && module.exports) module.exports = api;
})();
