/* Projections: pure helpers (address, rows, wording, numbers). No DOM, no other script needed: the Careers page loads it too.
   Browser global ProjectionsCore; also exported for Node. Data: docs/data/projections.json, written by build_projections.py
   (its docstring gives the shape). */
(function () {
  'use strict';

  const stat = (key, label, short, signed) => ({ key, label, short, digits: 1, signed: Boolean(signed) });
  const STATS = [
    stat('impact', 'Impact', 'Impact', true), stat('min', 'Minutes', 'Min'), stat('pts', 'Points', 'Pts'),
    stat('reb', 'Rebounds', 'Reb'), stat('ast', 'Assists', 'Ast'), stat('pir', 'PIR', 'PIR'),
  ];
  const ORDERS = ['exp', 'diff', 'now'];   // 'now' is last season in the next season's view
  const MIN_GAMES = 10, MIN_MINUTES = 10;  // who can be named as a surprise
  const SHOWN_SURPRISES = 8;

  const statOf = key => STATS.find(s => s.key === key) || STATS[0];
  const seasonLabel = year => year + '-' + String((year + 1) % 100).padStart(2, '0');

  /* ── Numbers ────────────────────────────────────────────────── */

  /* '+', '−', '±' or '' and the digits; `sign` = always show one. A value that rounds to zero has no direction. */
  function number(value, digits, sign) {
    if (value === null || value === undefined) return '\u2013';
    const size = Math.abs(value).toFixed(digits);
    if (Number(size) === 0) return (sign ? '\u00b1' : '') + size;
    return (value < 0 ? '\u2212' : sign ? '+' : '') + size;
  }
  const fmt = (value, key) => number(value, statOf(key).digits, statOf(key).signed);
  const fmtDiff = (value, key) => number(value, statOf(key).digits, true);
  const rangeText = (row, key) => (row.lo === null || row.lo === undefined || row.hi === null ? '' : fmt(row.lo, key) + ' to ' + fmt(row.hi, key));

  /* ── States of the season ───────────────────────────────────── */

  /* Next season's view opens once the current season is over, and stands alone after the rollover. */
  function views(data) {
    if (data.next && data.now && data.now.over) return ['next', 'now'];
    if (data.now) return ['now'];
    return data.next ? ['next'] : [];
  }

  const playersOf = (data, view) => (data[view] && data[view].players) || [];

  /* ── Address ────────────────────────────────────────────────── */

  function parseQuery(search, data) {
    const p = new URLSearchParams(search);
    const open = views(data), home = open[0] || 'now';
    const view = open.includes(p.get('view')) ? p.get('view') : home;
    const key = (p.get('stat') || '').toLowerCase(), team = (p.get('team') || '').toUpperCase(), order = p.get('order');
    return {
      stat: STATS.some(s => s.key === key) ? key : STATS[0].key,
      team: playersOf(data, view).some(x => x.t === team) ? team : null,
      order: ORDERS.includes(order) ? order : ORDERS[0],
      view,
      home,
    };
  }

  /* Only what differs from the default, so the plain page has a clean address. */
  function query(state) {
    const p = new URLSearchParams();
    if (state.stat !== STATS[0].key) p.set('stat', state.stat);
    if (state.team) p.set('team', state.team);
    if (state.order !== ORDERS[0]) p.set('order', state.order);
    if (state.view !== state.home) p.set('view', state.view);
    const s = p.toString();
    return s && '?' + s;
  }

  /* ── Rows ───────────────────────────────────────────────────── */

  const known = v => (v === undefined ? null : v);

  /* One player's numbers of one stat. `diff` = now against expected, or in the next season's view projected against last. */
  function row(player, key, view) {
    const [exp, lo, hi, last, now, rest, restLo, restHi] = (player.s[key] || []).map(known);
    const r = {
      c: player.c, n: player.n, t: player.t, age: player.age, gp: player.gp, mpg: player.mpg, ls: player.ls, why: player.why,
      exp: known(exp), lo: known(lo), hi: known(hi), last: known(last), now: known(now), rest: known(rest), restLo: known(restLo), restHi: known(restHi),
    };
    const [a, b] = view === 'next' ? [r.exp, r.last] : [r.now, r.exp];
    r.diff = a === null || b === null ? null : Math.round((a - b) * 10) / 10 + 0;
    return r;
  }

  /* Largest first, unknown values last. */
  const by = pick => (a, b) => {
    const x = pick(a), y = pick(b);
    if (x === y) return (b.exp === null ? -1e9 : b.exp) - (a.exp === null ? -1e9 : a.exp) || a.n.localeCompare(b.n);
    if (x === null) return 1;
    if (y === null) return -1;
    return y - x;
  };

  function rows(data, state) {
    const pick = state.order === 'diff' ? r => r.diff : state.order === 'now' ? r => (state.view === 'next' ? r.last : r.now) : r => r.exp;
    return playersOf(data, state.view).filter(p => !state.team || p.t === state.team).map(p => row(p, state.stat, state.view)).sort(by(pick));
  }

  /* The eight furthest above and below. This season only regulars so far can be named. */
  function surprises(data, key, view, team) {
    const all = rows(data, { stat: key, view, team: team || null, order: 'diff' })
      .filter(r => r.diff !== null && (view === 'next' || (r.gp >= MIN_GAMES && r.mpg >= MIN_MINUTES)));
    return {
      up: all.filter(r => r.diff > 0).slice(0, SHOWN_SURPRISES),
      down: all.filter(r => r.diff < 0).reverse().slice(0, SHOWN_SURPRISES),
    };
  }

  /* ── Reasons ────────────────────────────────────────────────── */

  /* `last` = how to call the season the projection is compared with. */
  const REASONS = {
    age: n => 'age ' + n,
    young: n => 'still improving at ' + n,
    above: (n, last) => last + ' was above the usual level',
    below: (n, last) => last + ' was below the usual level',
    short: () => 'one season to go on',
    back: n => 'back after ' + (n === 1 ? 'a year' : (['two', 'three'][n - 2] || n) + ' years') + ' away',
  };

  /* The reasons of one stat for a projection of `season`; '' without any. */
  function whyText(player, key, season) {
    const last = season && player.ls && player.ls < season - 1 ? seasonLabel(player.ls) : 'last season';
    return ((player.why && player.why[key]) || []).filter(([code]) => REASONS[code]).map(([code, n]) => REASONS[code](n, last)).join('; ');
  }

  const api = { STATS, MIN_GAMES, MIN_MINUTES, statOf, seasonLabel, fmt, fmtDiff, rangeText, views, playersOf, parseQuery, query, row, rows, surprises, whyText };
  if (typeof window !== 'undefined') window.ProjectionsCore = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
