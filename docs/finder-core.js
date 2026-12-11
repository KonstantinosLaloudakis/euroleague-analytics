/* Pure logic for the Game Finder: decode season files, filter, sort, group and
   encode/decode the search as a URL query. No DOM, no fetch.
   Defines one browser global, FinderCore; also exported for Node. */

(function () {
  'use strict';

  const STAT_DEFS = [
    ['pts', 'PTS'], ['reb', 'REB'], ['oreb', 'OREB'], ['dreb', 'DREB'], ['ast', 'AST'],
    ['stl', 'STL'], ['blk', 'BLK'], ['tov', 'TOV'], ['pf', 'PF'], ['pir', 'PIR'],
    ['fg3m', '3PM'], ['fg3a', '3PA'], ['fg2m', '2PM'], ['fg2a', '2PA'], ['ftm', 'FTM'],
    ['fta', 'FTA'], ['min', 'MIN'], ['pm', '+/-'],
  ];
  const STATS = {};
  STAT_DEFS.forEach(([k, label]) => {
    STATS[k] = k === 'min'
      ? { label, get: r => r.sec / 60 }
      : { label, get: r => r[k] };
  });

  const PHASES = ['RS', 'TS', 'PI', 'PO', 'FF'];
  const PHASE_LABELS = { RS: 'Regular season', TS: 'Top 16', PI: 'Play-in', PO: 'Playoffs', FF: 'Final Four' };
  const MAX_CONDS = 6;
  const RAW_SORT_KEYS = ['date', 'team', 'opp', 'won', 'st'];
  const TEN_STATS = ['pts', 'reb', 'ast', 'stl', 'blk'];

  const FINDER_COLS = ['p', 'gc', 'date', 'ph', 'rd', 'team', 'opp', 'home', 'won', 'tp', 'op', 'st', 'sec',
    'pts', 'fg2m', 'fg2a', 'fg3m', 'fg3a', 'ftm', 'fta', 'oreb', 'dreb', 'reb', 'ast', 'stl', 'tov',
    'blk', 'pf', 'pir', 'pm'];

  // Fixed-shape row literals keep V8 out of dictionary mode (about 6x less heap than computed keys).
  function decodeSeason(file) {
    const cols = file.cols;
    const n = cols.length ? (file.data[0] || []).length : 0;
    const ix = {};
    cols.forEach((c, j) => { ix[c] = j; });
    const d = {};
    FINDER_COLS.forEach(c => { d[c] = c in ix ? file.data[ix[c]] : []; });
    const out = new Array(n);
    for (let i = 0; i < n; i++) {
      out[i] = {
        season: file.season,
        p: d.p[i], gc: d.gc[i], date: d.date[i], ph: d.ph[i], rd: d.rd[i], team: d.team[i], opp: d.opp[i],
        home: d.home[i], won: d.won[i], tp: d.tp[i], op: d.op[i], st: d.st[i], sec: d.sec[i],
        pts: d.pts[i], fg2m: d.fg2m[i], fg2a: d.fg2a[i], fg3m: d.fg3m[i], fg3a: d.fg3a[i],
        ftm: d.ftm[i], fta: d.fta[i], oreb: d.oreb[i], dreb: d.dreb[i], reb: d.reb[i], ast: d.ast[i],
        stl: d.stl[i], tov: d.tov[i], blk: d.blk[i], pf: d.pf[i], pir: d.pir[i], pm: d.pm[i],
      };
    }
    return out;
  }

  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  // Same output as the career game log's date (player.js gcDate); unparseable input comes back as text.
  function formatDate(iso) {
    const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso == null ? '' : iso));
    return m ? Number(m[3]) + ' ' + MONTHS[Number(m[2]) - 1] + ' ' + m[1] : String(iso == null ? '' : iso);
  }

  function tens(row) {
    return TEN_STATS.reduce((n, k) => n + (row[k] >= 10 ? 1 : 0), 0);
  }

  function matchRow(row, s) {
    if (row.season != null && (row.season < s.from || row.season > s.to)) return false;
    if (s.phases.length && s.phases.indexOf(row.ph) < 0) return false;
    if (s.team && row.team !== s.team) return false;
    if (s.opp && row.opp !== s.opp) return false;
    if (s.ha === 'home' && !row.home) return false;
    if (s.ha === 'away' && row.home) return false;
    if (s.res === 'W' && !row.won) return false;
    if (s.res === 'L' && row.won) return false;
    if (s.role === 'starter' && !row.st) return false;
    if (s.role === 'bench' && row.st) return false;
    if (s.player && row.p !== s.player) return false;
    if (s.td ? tens(row) < 3 : (s.dd && tens(row) < 2)) return false;
    for (const c of s.conds) {
      const v = STATS[c.stat].get(row);
      if (c.op === 'ge' ? !(v >= c.val) : !(v <= c.val)) return false;
    }
    return true;
  }

  function filterRows(rows, s) {
    return rows.filter(r => matchRow(r, s));
  }

  function defaultSort(s) {
    if (s.conds.length) {
      const c = s.conds[0];
      return { key: c.stat, dir: c.op === 'ge' ? 'desc' : 'asc' };
    }
    return { key: 'date', dir: 'desc' };
  }

  function sortValue(row, key) {
    return STATS[key] ? STATS[key].get(row) : row[key];
  }
  function cmp(a, b) { return a < b ? -1 : a > b ? 1 : 0; }

  function sortRows(rows, sort) {
    const mul = sort.dir === 'asc' ? 1 : -1;
    return rows.slice().sort((a, b) =>
      mul * cmp(sortValue(a, sort.key), sortValue(b, sort.key))
      || cmp(b.date, a.date) || cmp(a.gc, b.gc) || cmp(a.p, b.p));
  }

  function groupByPlayer(rows, s) {
    const c = s.conds[0];
    const stat = c ? c.stat : 'pts';
    const higher = !c || c.op === 'ge';
    const by = new Map();
    rows.forEach(r => {
      const v = STATS[stat].get(r);
      const g = by.get(r.p);
      if (!g) {
        by.set(r.p, { p: r.p, games: 1, first: r.date, last: r.date, best: v });
        return;
      }
      g.games++;
      if (r.date < g.first) g.first = r.date;
      if (r.date > g.last) g.last = r.date;
      if (higher ? v > g.best : v < g.best) g.best = v;
    });
    const mul = higher ? -1 : 1;
    return Array.from(by.values()).sort((a, b) =>
      (b.games - a.games) || mul * cmp(a.best, b.best) || cmp(a.p, b.p));
  }

  function seasonsInRange(s, seasons) {
    return seasons.filter(y => y >= s.from && y <= s.to);
  }

  function baseSearch(from, to) {
    return {
      from, to, phases: [], team: '', opp: '', ha: '', res: '', role: '', dd: false, td: false,
      player: '', conds: [], view: 'games', sort: null,
    };
  }

  function defaultSearch(seasons, current) {
    const ok = seasons.filter(y => y <= current);
    const y = ok.length ? Math.max.apply(null, ok) : Math.max.apply(null, seasons);
    const s = baseSearch(y, y);
    s.conds = [{ stat: 'pts', op: 'ge', val: 30 }];
    return s;
  }

  function fallbackSearch(s, seasons) {
    const earlier = seasons.filter(y => y < s.from);
    if (!earlier.length) return null;
    const y = Math.max.apply(null, earlier);
    return Object.assign({}, s, { from: y, to: y });
  }

  function encodeSearch(s) {
    const q = new URLSearchParams();
    q.set('from', String(s.from));
    q.set('to', String(s.to));
    if (s.phases.length) q.set('ph', s.phases.join(','));
    if (s.team) q.set('team', s.team);
    if (s.opp) q.set('opp', s.opp);
    if (s.ha) q.set('ha', s.ha);
    if (s.res) q.set('res', s.res);
    if (s.role) q.set('role', s.role);
    if (s.dd) q.set('dd', '1');
    if (s.td) q.set('td', '1');
    if (s.player) q.set('p', s.player);
    s.conds.forEach(c => q.append('c', c.stat + ':' + c.op + ':' + c.val));
    if (s.view === 'players') q.set('view', 'players');
    if (s.sort) q.set('sort', s.sort.key + ':' + s.sort.dir);
    return q.toString();
  }

  function parseCond(text) {
    const parts = String(text).split(':');
    if (parts.length !== 3) return null;
    const [stat, op, raw] = parts;
    if (!Object.prototype.hasOwnProperty.call(STATS, stat)) return null;
    if (op !== 'ge' && op !== 'le') return null;
    if (raw.trim() === '') return null;
    const val = Number(raw);
    if (!Number.isFinite(val)) return null;
    return { stat, op, val };
  }

  function decodeSearch(query, seasons, current) {
    const q = new URLSearchParams(String(query || '').replace(/^\?/, ''));
    const lo = Math.min.apply(null, seasons);
    const hi = Math.max.apply(null, seasons);
    const yr = (name, dflt) => {
      const raw = q.get(name);
      const n = raw == null || raw.trim() === '' ? NaN : Number(raw);
      return Number.isFinite(n) ? Math.round(n) : dflt;
    };
    let from = yr('from', lo);
    let to = yr('to', hi);
    if (from > to) { const t = from; from = to; to = t; }
    from = Math.min(Math.max(from, lo), hi);
    to = Math.min(Math.max(to, lo), hi);
    const s = baseSearch(from, to);

    const ph = (q.get('ph') || '').split(',');
    s.phases = PHASES.filter(p => ph.indexOf(p) >= 0);
    s.team = q.get('team') || '';
    s.opp = q.get('opp') || '';
    const ha = q.get('ha');
    s.ha = ha === 'home' || ha === 'away' ? ha : '';
    const res = q.get('res');
    s.res = res === 'W' || res === 'L' ? res : '';
    const role = q.get('role');
    s.role = role === 'starter' || role === 'bench' ? role : '';
    s.dd = q.get('dd') === '1';
    s.td = q.get('td') === '1';
    s.player = q.get('p') || '';
    s.conds = q.getAll('c').map(parseCond).filter(Boolean).slice(0, MAX_CONDS);
    s.view = q.get('view') === 'players' ? 'players' : 'games';
    const sort = (q.get('sort') || '').split(':');
    if (sort.length === 2 && (sort[1] === 'asc' || sort[1] === 'desc')
        && (Object.prototype.hasOwnProperty.call(STATS, sort[0]) || RAW_SORT_KEYS.indexOf(sort[0]) >= 0)) {
      s.sort = { key: sort[0], dir: sort[1] };
    }
    return s;
  }

  const FLAG_KEYS = ['dd', 'td'];
  // True when the query holds at least one recognized key with a usable value.
  function hasSearchParams(query) {
    const q = new URLSearchParams(String(query || '').replace(/^\?/, ''));
    const num = v => v != null && v.trim() !== '' && Number.isFinite(Number(v));
    const sort = (q.get('sort') || '').split(':');
    return num(q.get('from')) || num(q.get('to'))
      || (q.get('ph') || '').split(',').some(p => PHASES.indexOf(p) >= 0)
      || !!q.get('team') || !!q.get('opp') || !!q.get('p')
      || ['home', 'away'].indexOf(q.get('ha')) >= 0
      || ['W', 'L'].indexOf(q.get('res')) >= 0
      || ['starter', 'bench'].indexOf(q.get('role')) >= 0
      || FLAG_KEYS.some(k => q.get(k) === '1')
      || q.getAll('c').some(c => parseCond(c))
      || q.get('view') === 'players'
      || (sort.length === 2 && (sort[1] === 'asc' || sort[1] === 'desc')
          && (Object.prototype.hasOwnProperty.call(STATS, sort[0]) || RAW_SORT_KEYS.indexOf(sort[0]) >= 0));
  }

  const HA_LABELS = { home: 'Home', away: 'Away' };
  const RES_LABELS = { W: 'Wins', L: 'Losses' };
  const ROLE_LABELS = { starter: 'Starters', bench: 'Bench' };

  // One-line description of a search, for the collapsed form on phones.
  // `names` supplies display text: { season(y), team(code), player(code) }.
  function summarizeSearch(s, names) {
    const n = names || {};
    const season = n.season || String;
    const team = n.team || String;
    const player = n.player || String;
    const parts = [];
    if (s.player) parts.push(player(s.player));
    s.conds.forEach(c => {
      const def = STATS[c.stat];
      parts.push((def ? def.label : c.stat) + ' ' + (c.op === 'le' ? '\u2264' : '\u2265') + ' ' + c.val);
    });
    if (s.dd) parts.push('Double-double');
    if (s.td) parts.push('Triple-double');
    if (s.team) parts.push(team(s.team));
    if (s.opp) parts.push('vs ' + team(s.opp));
    if (HA_LABELS[s.ha]) parts.push(HA_LABELS[s.ha]);
    if (RES_LABELS[s.res]) parts.push(RES_LABELS[s.res]);
    if (ROLE_LABELS[s.role]) parts.push(ROLE_LABELS[s.role]);
    if (s.phases.length) parts.push(s.phases.map(p => PHASE_LABELS[p] || p).join(', '));
    parts.push(s.from === s.to ? season(s.from) : season(s.from) + ' to ' + season(s.to));
    return parts.join(' \u00B7 ');
  }

  const api = {
    STATS, PHASES, PHASE_LABELS, MAX_CONDS, decodeSeason, tens, matchRow, filterRows,
    defaultSort, sortRows, groupByPlayer, encodeSearch, decodeSearch, defaultSearch,
    fallbackSearch, seasonsInRange, hasSearchParams, formatDate, summarizeSearch,
  };
  if (typeof window !== 'undefined') window.FinderCore = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
