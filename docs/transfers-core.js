/* Transfers: pure helpers (addresses, wording, order and folding of rows, the results sentences). No DOM and no other script,
   so that Careers and Clubs can use url, fromText and toText. Browser global TransfersCore; also exported for Node.
   Data: docs/data/transfers/{S}.json, index.json and results.json, written by build_transfers.py. */
(function () {
  'use strict';

  const PAGE = 'transfers.html';
  const FIRST = 2008;          // the first season with arrivals and departures
  const FOLD_UNDER = 5;        // games; fewer are folded away
  const MINUS = '\u2212';

  const season = s => s + '-' + String(s + 1).slice(-2);

  /* ── Address ────────────────────────────────────────────────── */

  /* {season, team, view}: season null = the latest, team null = all clubs; anything bad falls back to those and to 'moves'. */
  function parse(search) {
    const p = new URLSearchParams(search);
    const s = p.get('season') || '', team = (p.get('team') || '').toUpperCase();
    return {
      season: /^\d{4}$/.test(s) && +s >= FIRST ? +s : null,
      team: /^[A-Z]{3}$/.test(team) ? team : null,
      view: p.get('view') === 'results' ? 'results' : 'moves',
    };
  }

  function url({ season: s, team, view } = {}) {
    const q = [];
    if (s != null) q.push('season=' + s);
    if (team) q.push('team=' + encodeURIComponent(team));
    if (view === 'results') q.push('view=results');
    return PAGE + (q.length ? '?' + q.join('&') : '');
  }

  /* ── Wording ────────────────────────────────────────────────── */

  const siteNames = () => (typeof TEAM_NAMES !== 'undefined' ? TEAM_NAMES : {});

  /* A club by our code, else by the name the sources give it; '' when neither. */
  function clubName(code, name, names) {
    const known = names || siteNames();
    if (code && Object.prototype.hasOwnProperty.call(known, code)) return known[code];
    return name || code || '';
  }

  const via = (v, names) => (v ? ', via ' + clubName(v[0], v[1], names) : '');

  /* An arrival's previous club, as plain text. row = {k, f, fn, via}. */
  function fromText(row, names) {
    if (row.k === 'own') return 'from the club\u2019s own ranks';
    const club = clubName(row.f, row.fn, names);
    return row.k === 'unknown' || !club ? 'not known' : 'from ' + club + via(row.via, names);
  }

  /* A departure's next club. row = {k, t, tn, ts, via}; `ts` = the season of the next club when it is a later one;
     `from` = the code of the club left, whose own youth side is then not named after it. */
  function toText(row, names, from) {
    if (row.k === 'retired') return 'retired';
    const club = clubName(row.t, row.tn, names);
    if (row.k === 'unknown' || !club) return 'not known';
    if (from && club === clubName(from, null, names) + ' (youth or second team)') {
      return (row.ts ? season(row.ts) + ': ' : 'to ') + 'the club\u2019s own youth or second team';
    }
    return (row.ts ? season(row.ts) + ': ' : 'to ') + club + via(row.via, names);
  }

  /* A club without a single arrival; `open` = the season is still being played. */
  const noArrivals = open => (open ? 'No new player has played yet.' : 'No arrivals.');

  /* A club without a single departure. `isNew` = it was not in the EuroLeague the season before, so its earlier departures
     are never listed. */
  const noDepartures = (isNew, open) => (isNew ? 'Departures from before it joined the EuroLeague are not covered.'
    : 'No departures listed' + (open ? ' yet.' : '.'));

  const whenText = w => (w === 'during' ? 'during the season' : '');

  /* +3.9, −4.1, ±0.0 */
  function diffText(d) {
    const s = Math.abs(d).toFixed(1);
    return (Number(s) === 0 ? '\u00b1' : d > 0 ? '+' : MINUS) + s;
  }

  /* -0.2 -> −0.2, for a number whose plus sign says nothing */
  const signed = x => {
    const s = Math.abs(x).toFixed(1);
    return (Number(s) === 0 ? '' : x > 0 ? '+' : MINUS) + s;
  };

  /* ── One club's season ──────────────────────────────────────── */

  const minutes = (a, b) => (b.mpg || 0) - (a.mpg || 0);

  /* A club entry of {S}.json (also one of `left`, which has only `out`):
     ins = signings by minutes a game, then from the club's own ranks, then from a club nobody names;
     outs = departures by games; for a club new to the EuroLeague, already = players who were there before and
     unsure = players no source places either way. Neither counts as an arrival. */
  function clubLists(entry) {
    const there = entry.there || [];
    const unsure = there.filter(r => r.k === 'unknown');
    const already = there.filter(r => r.k !== 'unknown' && r.f === entry.c);
    const arrivals = (entry.in || []).concat(there.filter(r => !already.includes(r) && !unsure.includes(r)));
    const rank = r => (r.k === 'own' ? 1 : r.k === 'unknown' ? 2 : 0);
    return {
      ins: arrivals.sort((a, b) => rank(a) - rank(b) || minutes(a, b)),
      outs: (entry.out || []).slice().sort((a, b) => b.gp - a.gp),
      already: already.sort(minutes),
      unsure: unsure.sort(minutes),
    };
  }

  /* keepAll = fold nothing */
  function fold(rows, keepAll) {
    const under = r => !keepAll && r.gp < FOLD_UNDER;
    return { shown: rows.filter(r => !under(r)), more: rows.filter(under) };
  }

  /* The first weeks of a season: nobody has played enough games for folding to mean anything. */
  const tooYoung = clubs => clubs.every(c => (c.in || []).concat(c.there || []).every(r => r.gp < FOLD_UNDER));

  /* ── Seasons ────────────────────────────────────────────────── */

  const pickSeason = (asked, index) => (index.seasons.includes(asked) ? asked : index.season);

  /* Of the seasons a club played (`own`), the one nearest to `s` that the page has; the later one of two as near. */
  function nearest(own, s, available) {
    const found = own.filter(x => available.includes(x)).sort((a, b) => Math.abs(a - s) - Math.abs(b - s) || b - a);
    return found.length ? found[0] : null;
  }

  /* ── What happens after a move ──────────────────────────────── */

  const inChance = g => g.low == null || (g.low <= 0 && g.high >= 0);
  const SMALL = 0.5;   // PIR a game: an average gap under this is called small
  const small = g => Math.abs(g.mean) < SMALL;
  const side = g => (small(g) ? 'a little ' : '') + (g.mean > 0 ? 'better' : 'worse');
  const WHO = { move: 'Players who changed EuroLeague clubs', stay: 'Players who stayed', back: 'Players who came back from outside' };

  /* The sentences under the results table, from results.json's `groups`; [] without any mover. */
  function findings(groups) {
    const { move, stay, back } = groups;
    if (!move || !move.n) return [];
    const out = [inChance(move)
      ? WHO.move + ' did about as well as projected on average: the gap (' + signed(move.mean) + ' PIR) is ' + (small(move) ? 'small and ' : '') + 'within what chance alone would give.'
      : WHO.move + ' did ' + side(move) + ' than projected on average (' + signed(move.mean) + ' PIR), more than chance would easily explain.'];
    if (stay && stay.n) {
      if (move.miss > stay.miss) {
        out.push((inChance(move) ? 'They are harder to predict, though' : 'They are also harder to predict')
          + ': a mover\u2019s projection is typically off by ' + move.miss.toFixed(1) + ' PIR, against ' + stay.miss.toFixed(1) + ' for a player who stayed.');
      } else {
        out.push('A projection for them is typically off by ' + move.miss.toFixed(1) + ' PIR, against ' + stay.miss.toFixed(1) + ' for a player who stayed.');
      }
    }
    for (const [key, g] of [['stay', stay], ['back', back]]) {
      if (!g || !g.n) continue;
      if (!inChance(g)) out.push(WHO[key] + ' did ' + side(g) + ' than projected (' + signed(g.mean) + ').');
    }
    out.push('These are averages of many players, and we don\u2019t know why any of them moved.');
    return out;
  }

  const api = { FIRST, FOLD_UNDER, season, parse, url, clubName, fromText, toText, noArrivals, noDepartures, whenText, diffText, signed, clubLists, fold, tooYoung,
    pickSeason, nearest, findings };
  if (typeof window !== 'undefined') window.TransfersCore = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
