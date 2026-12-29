/* Coaches: pure helpers (list rows, wording, style bars, coaching changes). No DOM. Browser global CoachesCore; also exported for Node. */
(function () {
  'use strict';

  const MINUS = '\u2212';
  const K = typeof module !== 'undefined' && module.exports ? require('./constants.js') : { SERIES_FINAL, SERIES_FINAL_FINISH };

  const pct = (w, gp) => (gp ? w / gp : null);
  const pctTxt = x => (x == null ? '\u2013' : (x * 100).toFixed(1) + '%');

  /* +3.9, −4.1, 0.0: a rounded zero never carries a sign. */
  function signed(x, nd) {
    if (x == null) return '\u2013';
    const s = Math.abs(x).toFixed(nd == null ? 1 : nd);
    return (Number(s) === 0 ? '' : x > 0 ? '+' : MINUS) + s;
  }

  function ordinal(n) {
    const v = n % 100;
    return n + ((v >= 11 && v <= 13) ? 'th' : ({ 1: 'st', 2: 'nd', 3: 'rd' }[n % 10] || 'th'));
  }

  const season = s => s + '-' + String(s + 1).slice(-2);
  const span = (f, l) => (f === l ? season(f) : season(f) + ' to ' + season(l));
  const games = n => n + (n === 1 ? ' game' : ' games');

  /* A coach's league code from the URL, or null. */
  function cleanCode(raw) {
    const c = String(raw == null ? '' : raw).trim().toUpperCase();
    return /^[A-Z0-9]+$/.test(c) ? c : null;
  }

  const url = code => 'coaches.html?code=' + encodeURIComponent(code);

  /* ── List ───────────────────────────────────────────────────── */

  function listRows(coaches) {
    return coaches.map(c => ({
      code: c.c, name: c.n, teams: c.t, first: c.f, last: c.l, gp: c.gp, w: c.w, l: c.l_, pct: pct(c.w, c.gp),
      margin: c.m, pw: c.pw, pl: c.pl, ff: c.ff, finals: c.fi, titles: c.ti, active: c.a,
    }));
  }

  function filterRows(rows, minGames, currentOnly) {
    return rows.filter(r => r.gp >= minGames && (!currentOnly || r.active));
  }

  /* Ties: more wins first, then the name. */
  function sortRows(rows, col, dir) {
    const sign = dir === 'asc' ? 1 : -1;
    return rows.slice().sort((a, b) => {
      const x = a[col], y = b[col];
      if (x == null || y == null) return (x == null) - (y == null);
      const d = typeof x === 'string' ? x.localeCompare(y) : x - y;
      return sign * d || b.w - a.w || a.name.localeCompare(b.name);
    });
  }

  /* ── Header ─────────────────────────────────────────────────── */

  const COUNTRIES = { 'United States of America': 'USA', 'Russian Federation': 'Russia', Turkiye: 'T\u00fcrkiye' };
  const country = c => COUNTRIES[c] || c || null;

  /* Whole years on `today` (a Date), null for a missing or odd date. */
  function age(born, today) {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(born || '');
    if (!m) return null;
    const before = today.getMonth() + 1 < +m[2] || (today.getMonth() + 1 === +m[2] && today.getDate() < +m[3]);
    const n = today.getFullYear() - m[1] - (before ? 1 : 0);
    return n >= 18 && n < 100 ? n : null;
  }

  /* Age only for a coach active this season; for the others the birth year. */
  function bornTxt(p, today) {
    const a = age(p.born, today);
    if (a == null) return null;
    return p.active ? 'age ' + a : 'born ' + p.born.slice(0, 4);
  }

  /* ── Season table ───────────────────────────────────────────── */

  const FINISH = {
    title: 'Champion', final: 'Lost the final', ff: 'Final Four', po: 'Playoffs', pi: 'Play-in', ts: 'Top 16', rs: 'Regular season',
  };
  const CANCELLED = 2019;   // stopped in March 2020, no champion

  const word = row => (row.season === K.SERIES_FINAL && K.SERIES_FINAL_FINISH[row.finish]) || FINISH[row.finish];

  /* index = data/coaches/index.json: `season` is the latest one with games, `playing` the teams whose season is not over. */
  function finishTxt(row, index) {
    if (row.season === index.season && !row.left && (index.playing || []).includes(row.team)) {
      return row.finish === 'rs' ? 'In progress' : word(row) + ', in progress';
    }
    if (row.finish === 'rs' && !row.left && row.season === CANCELLED) return 'Season cancelled';
    return word(row) || row.finish;
  }

  /* Under a coach's playoff record. The season with a final series had no Final Four to include. */
  function playoffsNote(p) {
    if (!(p.career.po_w + p.career.po_l)) return 'no playoff games';
    const played = p.seasons.filter(s => s.po_w + s.po_l);
    return played.length && played.every(s => s.season === K.SERIES_FINAL) ? '' : 'Final Four included';
  }

  /* took_over / left are literal: another coach had the team's first / last game (so far). `before` = the team's games
     before this coach's first: with only one, the coach may just have missed the opening game. */
  function seasonNote(row, currentSeason) {
    const n = row.no_coach;
    const unknown = n ? games(n) + ' of the team ' + (n === 1 ? 'has' : 'have') + ' no known coach' : '';
    return [flagNote(row, currentSeason), unknown].filter(Boolean).join('; ');
  }

  function flagNote(row, currentSeason) {
    const now = row.season === currentSeason;
    const came = row.before === 1 ? 'In charge from the second game' : 'Took over during the season';
    if (row.took_over && row.left) {
      return row.gp <= 3 ? 'Stand-in, ' + games(row.gp)
        : came + ', not in charge ' + (now ? 'of the latest game' : 'at the end');
    }
    if (row.took_over) {
      if (row.gp <= 3) return 'Came in for the ' + (now ? 'latest' : 'last') + (row.gp === 1 ? ' game' : ' games');
      return came;
    }
    if (row.left) return 'Not in charge ' + (now ? 'of the latest game' : 'at the end');
    return '';
  }

  /* ── Splits ─────────────────────────────────────────────────── */

  const SPLITS = [
    ['home', 'Home'], ['away', 'Away'], ['close', 'Close games'], ['RS', 'Regular season'], ['TS', 'Top 16'], ['PI', 'Play-in'],
    ['PO', 'Playoffs'], ['FF', 'Final Four'],
  ];

  function splitRows(splits) {
    return SPLITS.map(([key, label]) => {
      const [gp, w] = splits[key] || [0, 0];
      return { key, label, gp, w, l: gp - w, pct: pct(w, gp) };
    }).filter(r => r.gp);
  }

  /* ── Style ──────────────────────────────────────────────────── */

  /* key, title, what it is, value format, wording when high / low, and `good`: which side is good (ratings only). */
  const p1 = x => (x * 100).toFixed(1);
  const STYLE = [
    { key: 'pace', title: 'Pace', what: 'possessions per 40 minutes', fmt: x => x.toFixed(1), hi: 'Faster than', lo: 'Slower than', top: 'The fastest of all', bottom: 'The slowest of all' },
    { key: 'ortg', title: 'Attack', what: 'points scored per 100 possessions', fmt: x => x.toFixed(1), hi: 'Scored more than', lo: 'Scored less than', top: 'Scored the most of all', bottom: 'Scored the least of all', good: 1 },
    { key: 'drtg', title: 'Defence', what: 'points allowed per 100 possessions', fmt: x => x.toFixed(1), hi: 'Allowed more than', lo: 'Allowed less than', top: 'Allowed the most of all', bottom: 'Allowed the least of all', good: -1 },
    { key: 'fg3_rate', title: 'Three-pointers', what: 'share of shots taken from three', fmt: x => p1(x) + '%', hi: 'More threes than', lo: 'Fewer threes than', top: 'The most threes of all', bottom: 'The fewest threes of all' },
    { key: 'ast_rate', title: 'Assists', what: 'share of made baskets that came from a pass', fmt: x => p1(x) + '%', hi: 'More assists than', lo: 'Fewer assists than', top: 'The most assists of all', bottom: 'The fewest assists of all' },
    { key: 'tov_rate', title: 'Turnovers', what: 'share of possessions that ended in a turnover', fmt: x => p1(x) + '%', hi: 'More turnovers than', lo: 'Fewer turnovers than', top: 'The most turnovers of all', bottom: 'The fewest turnovers of all' },
    { key: 'oreb_rate', title: 'Offensive rebounds', what: 'share of own misses rebounded', fmt: x => p1(x) + '%', hi: 'More than', lo: 'Fewer than', top: 'The most of all', bottom: 'The fewest of all' },
    { key: 'fta_rate', title: 'Free throws', what: 'free throws taken per 100 shots', fmt: p1, hi: 'More than', lo: 'Fewer than', top: 'The most of all', bottom: 'The fewest of all' },
    { key: 'pf_rate', title: 'Fouls', what: 'fouls committed per 100 possessions', fmt: p1, hi: 'More fouls than', lo: 'Fewer fouls than', top: 'The most fouls of all', bottom: 'The fewest fouls of all' },
    { key: 'rotation', title: 'Rotation', what: 'players with 10+ minutes in a game', fmt: x => x.toFixed(1), hi: 'Longer rotation than', lo: 'Shorter rotation than', top: 'The longest rotation of all', bottom: 'The shortest rotation of all' },
    { key: 'bench', title: 'Bench', what: 'share of minutes played by non-starters', fmt: x => p1(x) + '%', hi: 'More bench minutes than', lo: 'Fewer bench minutes than', top: 'The most bench minutes of all', bottom: 'The fewest bench minutes of all' },
  ];
  const Z_MAX = 2.5;

  /* "Slower than 84% of coaches": always the side with the larger share. `p` = share of the other coaches below. */
  function rankTxt(m, p) {
    if (p == null) return '';
    if (p >= 100) return m.top;
    if (p <= 0) return m.bottom;
    return p >= 50 ? m.hi + ' ' + p + '% of coaches' : m.lo + ' ' + (100 - p) + '% of coaches';
  }

  /* One row per metric: bar from the centre (league average), `left`/`width` in % of the track, cut at Z_MAX. */
  function styleRows(style) {
    if (!style) return [];
    return STYLE.filter(m => style.metrics[m.key] && style.metrics[m.key].v != null && style.metrics[m.key].z != null).map(m => {
      const s = style.metrics[m.key];
      const half = Math.min(Math.abs(s.z), Z_MAX) / Z_MAX * 50;
      return {
        key: m.key, title: m.title, what: m.what, v: m.fmt(s.v), lg: m.fmt(s.lg), rank: rankTxt(m, s.pct),
        left: s.z < 0 ? 50 - half : 50, width: half,
        tone: m.good ? (s.z * m.good > 0 ? 'good' : s.z === 0 ? 'plain' : 'bad') : 'plain',
      };
    });
  }

  /* ── Coaching changes ───────────────────────────────────────── */

  const SIMILAR = 'similar teams that didn\u2019t change coach at that point';

  /* 'none' = the difference is under two standard errors (or cannot be judged). */
  function bounceVerdict(b) {
    if (!b || !b.n || b.diff == null) return 'nodata';
    if (b.se == null || Math.abs(b.diff) < 2 * b.se) return 'none';
    return b.diff > 0 ? 'better' : 'worse';
  }

  function bounceSentence(b) {
    const v = bounceVerdict(b);
    if (v === 'nodata') return 'Not enough coaching changes yet to say.';
    const x = Math.abs(b.diff).toFixed(1);
    if (v === 'better') {
      return 'It seems to: teams that changed coach did ' + x + ' points a game better than ' + SIMILAR + '.';
    }
    if (v === 'worse') {
      return 'It does not look like it: teams that changed coach did ' + x + ' points a game worse than ' + SIMILAR + '.';
    }
    return b.post > b.pre && b.expected > b.pre
      ? 'No measurable difference. Teams do play better after changing coach, but ' + SIMILAR + ' recover about as much.'
      : 'No measurable difference between teams that changed coach and ' + SIMILAR + '.';
  }

  const gain = c => (c.expected == null ? null : c.post - c.expected);

  function changeRows(changes) {
    return changes.map(c => Object.assign({}, c, { gain: gain(c) }))
      .sort((a, b) => (b.gain == null ? -Infinity : b.gain) - (a.gain == null ? -Infinity : a.gain) || b.season - a.season);
  }

  /* The `k` largest gains and the `k` largest drops, each side only with changes on that side of zero. */
  function extremes(rows, k) {
    const up = rows.filter(r => r.gain > 0), down = rows.filter(r => r.gain < 0);
    return { up: up.slice(0, k), down: down.slice(-k).reverse() };
  }

  const api = {
    pct, pctTxt, signed, ordinal, season, span, games, cleanCode, url, listRows, filterRows, sortRows, country, age, bornTxt,
    finishTxt, playoffsNote, seasonNote, splitRows, STYLE, rankTxt, styleRows, bounceVerdict, bounceSentence, changeRows, extremes,
  };
  if (typeof window !== 'undefined') window.CoachesCore = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
