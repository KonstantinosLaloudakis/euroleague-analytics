/* Awards: pure helpers (addresses, rows, wording, most honours). No DOM. Browser global AwardsCore; also exported for Node.
   Data: docs/data/awards/index.json and details.json, written by build_awards.py. Needs ClubsCore. */
(function () {
  'use strict';

  const C = typeof window !== 'undefined' ? window.ClubsCore : require('./clubs-core.js');

  const PAGE = 'awards.html';
  const AWARDS = [['mvp', 'MVP'], ['f4mvp', 'Final Four MVP'], ['first', 'All-EuroLeague First Team'], ['second', 'All-EuroLeague Second Team'],
    ['defender', 'Best Defender'], ['rising', 'Rising Star'], ['scorer', 'Top Scorer'], ['coach', 'Coach of the Year']];
  const TEAMS = ['first', 'second'];   // shown together, on the tab 'all'
  const TABS = [['mvp', 'MVP'], ['f4mvp', 'Final Four MVP'], ['all', 'All-EuroLeague'], ['defender', 'Best Defender'], ['rising', 'Rising Star'],
    ['scorer', 'Top Scorer'], ['coach', 'Coach of the Year'], ['most', 'Most honours']];
  const PLAYER_AWARDS = AWARDS.map(a => a[0]).filter(k => k !== 'coach');

  const tabOf = key => (TEAMS.includes(key) ? 'all' : key);

  /* The tab an address asks for. */
  function parseAward(search) {
    const key = tabOf(new URLSearchParams(search).get('award'));
    return TABS.some(t => t[0] === key) ? key : 'mvp';
  }

  const url = key => PAGE + '?award=' + tabOf(key);

  /* ── One tab's seasons ──────────────────────────────────────── */

  /* Newest first, from the first season of the awards to the latest with a winner. A season without this award (not announced
     yet) has no row. `x` = the winner's numbers: details.json lists them in the order of the rows of index.json. */
  function rows(index, details, key) {
    const won = new Map(), seen = {};
    for (const row of index.rows) {
      const id = row.s + ' ' + row.a, i = seen[id] || 0;
      seen[id] = i + 1;
      if (tabOf(row.a) !== key) continue;
      const d = details[row.s];
      if (!won.has(row.s)) won.set(row.s, []);
      won.get(row.s).push({ row, x: (d && d.win[row.a] && d.win[row.a][i]) || null });
    }
    const last = Math.max(...index.rows.map(r => r.s));
    const out = [];
    for (let s = last; s >= index.first; s--) {
      if (index.not_awarded.includes(s)) out.push({ season: s, notAwarded: true });
      else if (won.has(s)) out.push({ season: s, winners: won.get(s), lists: (details[s] && details[s].lists) || null });
    }
    return out;
  }

  /* ── Wording ────────────────────────────────────────────────── */

  /* From the MVP tab's rows: how many winners also led in PIR, and how many were in the top ten by impact. */
  function headline(tabRows) {
    const found = [];
    for (const r of tabRows) for (const w of r.winners || []) if (w.x && w.x.pir) found.push({ season: r.season, x: w.x });
    const n = found.length;
    if (!n) return '';
    const led = found.filter(f => f.x.pir[1] === 1).length;
    const placed = found.filter(f => f.x.impact && f.x.impact[1] !== null);
    const top = placed.filter(f => f.x.impact[1] <= 10).length;
    const of = placed.length === n ? top + ' of ' + n : top + ' of the ' + placed.length + ' with an impact place';
    return led + ' of ' + C.count(n, 'MVP') + ' since ' + C.season(Math.min(...found.map(f => f.season))) + ' also led the league in PIR'
      + (placed.length ? ', and ' + of + (top === 1 || placed.length === 1 ? ' was' : ' were') + ' in the top ten by impact.' : '.');
  }

  /* +5.66, −0.50: two decimals, as on Greatest Players. */
  function impact(v) {
    const s = Math.abs(v).toFixed(2);
    return (Number(s) === 0 ? '' : v > 0 ? '+' : '\u2212') + s;
  }

  const placed = place => ' \u00b7 ' + (place === null ? 'too few games to rank' : C.ordinal(place));

  /* list of x -> the value's text */
  const VALUE = {
    pir: v => v.toFixed(1) + ' PIR', young: v => v.toFixed(1) + ' PIR', pts: v => v.toFixed(1) + ' points',
    impact: v => 'Impact ' + impact(v), def: v => 'Defensive impact ' + impact(v),
  };
  /* award, or 'impact' for the second number of an MVP or All-EuroLeague winner -> its list in x */
  const LIST = { mvp: 'pir', first: 'pir', second: 'pir', impact: 'impact', defender: 'def', rising: 'young', scorer: 'pts' };

  /* [record and finish, rating] of a winning coach's club. */
  function coachParts(x, season) {
    if (!x || x.w === undefined) return ['', ''];
    const rating = x.rating === null ? '' : 'rating ' + C.signed(x.rating) + (x.place === null ? '' : ', ' + C.ordinal(x.place) + ' of ' + x.of);
    return [[C.wl(x.w, x.l), x.finish ? C.finishText(x.finish, null, season) : ''].filter(Boolean).join(' \u00b7 '), rating];
  }

  /* The numbers beside a winner as one line; '' when we have none. A coach's finish has the words of his `season`. */
  function numbers(key, x, season) {
    if (!x) return '';
    if (key === 'coach') return coachParts(x, season).filter(Boolean).join(' \u00b7 ');
    if (key === 'f4mvp') return x.f4 ? x.pts.toFixed(1) + ' points, ' + x.f4[0].toFixed(1) + ' PIR' + placed(x.f4[1]) : '';
    const list = LIST[key], v = x[list];
    return v ? VALUE[list](v[0]) + placed(v[1]) : '';
  }

  /* The same as [first line, second line]; the second is a coach's rating, or the impact of an MVP or All-EuroLeague winner. */
  function lines(key, x, season) {
    if (key === 'coach') return coachParts(x, season);
    return [numbers(key, x), key === 'mvp' || TEAMS.includes(key) ? numbers('impact', x) : ''];
  }

  /* ── Most honours ───────────────────────────────────────────── */

  /* "LAST, FIRST" to sort by; a winner without a code is stored as "First Last". */
  const surnameFirst = name => (name.includes(',') ? name : name.replace(/^(.*) (\S+)$/, '$2, $1'));

  /* Players by their awards and titles together, then MVPs, then name. Equal totals share a `place` (1, 1, 3). A winner
     without a code is known by name. */
  function mostHonours(index) {
    const players = new Map();
    const player = (code, name) => {
      const id = code || name;
      if (!players.has(id)) {
        players.set(id, { code, name, total: 0, titles: 0, counts: Object.fromEntries(PLAYER_AWARDS.map(k => [k, 0])) });
      }
      return players.get(id);
    };
    for (const r of index.rows) {
      if (r.a === 'coach') continue;
      const p = player(r.c, r.n);
      p.counts[r.a]++;
      p.total++;
    }
    for (const [code, won] of Object.entries(index.titles)) {
      const p = player(code, index.names[code] || code);
      p.titles = won.length;
      p.total += won.length;
    }
    const list = [...players.values()].sort((a, b) => b.total - a.total || b.counts.mvp - a.counts.mvp
      || surnameFirst(a.name).localeCompare(surnameFirst(b.name)));
    list.forEach((p, i) => { p.place = i && p.total === list[i - 1].total ? list[i - 1].place : i + 1; });
    return list;
  }

  const api = { AWARDS, TABS, parseAward, url, rows, headline, impact, numbers, lines, mostHonours };
  if (typeof window !== 'undefined') window.AwardsCore = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
