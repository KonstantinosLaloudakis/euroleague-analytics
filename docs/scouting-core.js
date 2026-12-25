/* Scouting Report: pure helpers (address, what each part shows, numbers, label places). No DOM, no other script needed.
   Browser global ScoutingCore; also exported for Node. Data: docs/data/scouting/, written by build_scouting.py (its
   docstring gives the shape). */
(function () {
  'use strict';

  const DASH = '\u2013';
  const MIN_CASES = 30;         // fewer players than this are "few cases"
  const REGULAR = 20;           // minutes a game: from here the group is 'high' (scouting.py)
  const SCALE_FLOOR = 0.1;      // the root of a scaled range is taken of this at least (scouting.py)
  const BIG_LINE_FROM = 2010;   // the three-point line moved from 625 to 675 cm (shot_quality.line_cm)

  const seasonLabel = year => year + '-' + String((year + 1) % 100).padStart(2, '0');
  const known = v => (v === null || v === undefined || !Number.isFinite(v) ? null : v);
  const pct = share => (known(share) === null ? DASH : Math.round(share * 100) + '%');
  const one = v => (known(v) === null ? DASH : v.toFixed(1));
  const count = n => n.toLocaleString('en-US');
  /* One decimal with a sign; a value that rounds to zero has no direction. */
  function signed(v) {
    if (known(v) === null) return DASH;
    const size = Math.abs(v).toFixed(1);
    return Number(size) === 0 ? size : (v < 0 ? '\u2212' : '+') + size;
  }

  const playerOf = (index, code) => index.players.find(p => p.c === code) || null;
  const has = (object, key) => Object.prototype.hasOwnProperty.call(object, key);

  /* ── Address ── */

  /* {player, team}: null for a player who is not listed, a club without games or the player's own club. */
  function parse(search, index) {
    const q = new URLSearchParams(search);
    const player = playerOf(index, q.get('player'));
    const team = (q.get('team') || '').toUpperCase();
    return { player: player ? player.c : null, team: has(index.clubs, team) && !(player && player.t === team) ? team : null };
  }

  function url({ player, team }) {
    const q = new URLSearchParams();
    if (player) q.set('player', player);
    if (team) q.set('team', team);
    const s = q.toString();
    return s && '?' + s;
  }

  function clubsFor(index, code) {
    const own = (playerOf(index, code) || {}).t;
    return Object.keys(index.clubs).filter(t => t !== own);
  }

  /* ── Where he'd fit ── */

  const onMap = p => known(p.v.asd) !== null && known(p.v.used) !== null;
  /* A role: the two axes of the map and the share of threes. */
  const ROLE = ['asd', 'used', 'f3'];
  const hasRole = p => ROLE.every(k => known(p.v[k]) !== null);

  /* The club's listed players whose role is closest to his, each number in standard deviations of the league. */
  function nearest(index, code, team, n = 2) {
    const player = playerOf(index, code);
    if (!player || !hasRole(player) || !ROLE.every(k => index.sd[k])) return [];
    const far = p => Math.hypot(...ROLE.map(k => (p.v[k] - player.v[k]) / index.sd[k]));
    return index.players.filter(p => p.t === team && p.c !== player.c && hasRole(p))
      .map(p => ({ p, d: far(p) }))
      .sort((a, b) => a.d - b.d || a.p.n.localeCompare(b.p.n))
      .slice(0, n).map(x => x.p);
  }

  /* The players named on the map of the whole league, so that a reader finds their way: most points a game among those
     with this season's numbers. With fewer than MIN_NAMED of those, the early ones would pass for the league's best, so
     nobody is named. */
  const MIN_NAMED = 12;
  function landmarks(index, n = MIN_NAMED) {
    const current = index.players.filter(p => p.s === index.season && onMap(p) && known(p.pts) !== null);
    if (current.length < MIN_NAMED) return [];
    return current.sort((a, b) => b.pts - a.pts || a.n.localeCompare(b.n)).slice(0, n);
  }

  /* ── Beside the club ── */

  /* [club number, label, the player's number]. `own`: the same definition for a player and a club, so the two stand side
     by side. `place`: his place among the listed players. */
  const BESIDE = [
    { key: 'fg3_rate', label: 'Threes, share of shots', own: 'f3' },
    { key: 'efg', label: 'Effective shooting', own: 'efg' },
    { key: 'tov_rate', label: 'Turnovers', place: 'tov' },
    { key: 'oreb_rate', label: 'Offensive rebounds', place: 'oreb' },
    { key: 'dreb_rate', label: 'Defensive rebounds', place: 'dreb' },
    { key: 'fta_rate', label: 'Free throws per shot', own: 'ftr' },
  ];

  function placeText(share) {
    if (known(share) === null) return null;
    const tenths = Math.min(9, Math.floor(share * 10 + 1e-9));
    return (tenths < 1 ? 'fewer than 1' : 'more than ' + tenths) + ' in 10 listed players';
  }

  /* The club's six numbers, its worst place first. */
  function beside(index, code, team) {
    const player = playerOf(index, code);
    const club = index.clubs[team];
    if (!player || !club) return [];
    return BESIDE.map(b => {
      const [value, rank, teams] = club[b.key] || [null, null, null];
      const row = { key: b.key, label: b.label, club: value, rank, teams };
      if (b.own) row.own = known(player.v[b.own]);
      else row.place = placeText(player.p[b.place]);
      return row;
    }).sort((a, b) => (b.rank || 0) - (a.rank || 0));
  }

  /* ── What usually lasts ── */

  /* `share` rows are cut to 0-100%; `top` = the end of the row's scale, grown when a value lies past it. */
  const LASTING = [
    { key: 'f3', label: 'Threes, share of shots', share: true, top: 1 },
    { key: 'reb36', label: 'Rebounds per 36 minutes', top: 15 },
    { key: 'ast36', label: 'Assists per 36 minutes', top: 10 },
    { key: 'asd', label: 'Baskets assisted, share', share: true, top: 1 },
    { key: 'used', label: 'Share of team\u2019s plays used', share: true, top: 0.4 },
    { key: 'pts36', label: 'Points per 36 minutes', top: 30 },
    { key: 'mpg', label: 'Minutes a game', top: 40 },
    { key: 'p3', label: 'Three-point %', share: true, top: 0.6 },
  ];
  const fmtRow = (key, value) => (LASTING.find(r => r.key === key).share ? pct(value) : one(value));

  /* His latest season that reaches the bar, and where movers' numbers landed a season later; null without one. */
  function lasting(index, code) {
    const player = playerOf(index, code);
    if (!player || !player.l) return null;
    const rows = [];
    LASTING.forEach(r => {
      const fit = index.lasting.find(f => f.k === r.key);
      const now = known(player.l.v[r.key]);
      if (!fit || now === null) return;
      const cut = v => Math.max(0, r.share ? Math.min(1, v) : v);
      const expected = fit.a + fit.b * now;
      /* assists and rebounds: the higher the number, the wider the range */
      const width = fit.scaled ? Math.sqrt(Math.max(expected, SCALE_FLOOR)) : 1;
      const lo = cut(expected + fit.lo * width), hi = cut(expected + fit.hi * width);
      rows.push({ key: r.key, label: r.label, now, lo, hi, n: fit.n, top: Math.max(r.top, now, hi) });
    });
    return rows;
  }

  /* The same numbers without ranges, of the season his other numbers come from. */
  function bare(index, code) {
    const values = (playerOf(index, code) || {}).b;
    if (!values) return [];
    return LASTING.filter(r => r.key !== 'p3' || known(values.p3) !== null)
      .map(r => ({ key: r.key, label: r.label, now: known(values[r.key]) }));
  }

  /* His three-point percentage is left out because he has too few tries. */
  function noThrees(index, code) {
    const player = playerOf(index, code);
    const values = player && (player.l ? player.l.v : player.b);
    return Boolean(values) && known(values.p3) === null;
  }

  /* ── After such moves ── */

  const group = player => (player.mpg >= REGULAR ? 'high' : 'low');

  function after(index, code) {
    const player = playerOf(index, code);
    if (!player) return [];
    const rows = [];
    ['during', 'between'].forEach(when => ['moved', 'stayed'].forEach(kind => {
      const r = index.after.find(x => x.when === when && x.kind === kind && x.group === group(player));
      if (r) rows.push(Object.assign({}, r, { few: r.n < MIN_CASES }));
    }));
    return rows;
  }

  /* ── The court ── */

  /* In cm, x from the basket: the line's radius and how far out its straight corner part runs. */
  const court = season => (season >= BIG_LINE_FROM ? { radius: 675, corner: 660 } : { radius: 625, corner: 625 });

  /* ── Names on the map ── */

  const CHAR = 7, HALF = 7, DOT = 6;   // px of a 12px bold letter, half a label's height, half a dot's square
  const over = (a, b) => a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1;

  /* How far a point is from a box. */
  const gap = (p, b) => Math.hypot(Math.max(b.x0 - p.x, 0, p.x - b.x1), Math.max(b.y0 - p.y, 0, p.y - b.y1));
  const LEAD = 10;   // a name further from its dot than this, or as near to another, gets a line to it

  /* The points that can all be named plainly by their dots, taken in the order given. */
  function roomy(points, area) {
    return points.reduce((kept, p) => {
      const more = kept.concat([p]);
      return placeLabels(more, area).every(s => !s.far) ? more : kept;
    }, []);
  }

  /* A place for each point's name, {x, y, text}: beside its dot if there is room, else further out, never on another
     name or a named dot and never past the edges of `area` = {width, height}; where it can, nearer its own dot than any
     other. Returns the points with `tx`, `ty`, `anchor`, `box` and `far` (a line leads from the dot to the name), in the
     order given. */
  function placeLabels(points, area) {
    const dots = points.map(p => ({ x0: p.x - DOT, x1: p.x + DOT, y0: p.y - DOT, y1: p.y + DOT }));
    const crowd = p => points.filter(q => Math.hypot(p.x - q.x, p.y - q.y) < 40).length;
    const order = points.map((p, i) => i).sort((a, b) => Number(points[b].first || 0) - Number(points[a].first || 0) || crowd(points[b]) - crowd(points[a]) || a - b);
    const taken = [], out = [];
    order.forEach(i => {
      const p = points[i];
      const width = p.text.length * CHAR;
      let found = null, apart = null, clearOf = null, fallback = null;
      for (let r = 9; r <= 200 && !found; r += 6) {
        const steps = r < 20 ? 8 : 24;
        for (let k = 0; k < steps && !found; k++) {
          // right, left, above, below, then the angles between them
          const angle = steps === 8 ? [0, 180, -90, 90, -45, 45, -135, 135][k] : (k % 2 ? -1 : 1) * Math.ceil(k / 2) * 15;
          const rad = angle * Math.PI / 180, cos = Math.cos(rad);
          const cx = p.x + r * cos, cy = p.y + r * Math.sin(rad);
          const anchor = cos > 0.3 ? 'start' : cos < -0.3 ? 'end' : 'middle';
          const x0 = anchor === 'start' ? cx : anchor === 'end' ? cx - width : cx - width / 2;
          const box = { x0, x1: x0 + width, y0: cy - HALF, y1: cy + HALF };
          if (box.x0 < 0 || box.x1 > area.width || box.y0 < 0 || box.y1 > area.height) continue;
          if (taken.some(t => over(t, box))) continue;
          const own = gap(p, box);
          const spot = { tx: cx, ty: cy, anchor, box };
          const clear = !dots.some(d => over(d, box));
          const other = Math.min(...points.filter((q, j) => j !== i).map(q => gap(q, box)));
          spot.far = own > LEAD || other - own <= 2;   // not plainly by its dot
          // best: plainly by its dot; then not against another one; then any free place
          if (clear && other - own > 2) found = spot;
          else if (clear && other > LEAD) apart = apart || spot;
          else if (clear) clearOf = clearOf || spot;
          else fallback = fallback || spot;
        }
      }
      const spot = found || apart || clearOf || fallback || { tx: p.x, ty: p.y, anchor: 'start', box: { x0: p.x, x1: p.x + width, y0: p.y - HALF, y1: p.y + HALF }, far: false };
      taken.push(spot.box);
      out[i] = Object.assign({}, p, spot);
    });
    return out;
  }

  const api = { DASH, MIN_CASES, REGULAR, seasonLabel, pct, one, count, signed, parse, url, clubsFor, nearest, landmarks, beside, lasting, bare, noThrees, after, group,
    fmtRow, court, placeLabels, roomy };
  if (typeof window !== 'undefined') window.ScoutingCore = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
