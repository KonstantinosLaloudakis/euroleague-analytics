/* Pure logic for the Game Finder: decode season files, filter, sort, group, switch between
   players and teams or games and streaks, and encode/decode the search as a URL query. No DOM, no fetch.
   Defines one browser global, FinderCore; also exported for Node. */

(function () {
  'use strict';

  // In the browser a `const` of constants.js is no property of `window`: named here, constants.js having run.
  const K = typeof module !== 'undefined' && module.exports ? require('./constants.js') : { SUPRO, isSupro, isFiba };

  const STAT_DEFS = [
    ['pts', 'PTS'], ['reb', 'REB'], ['oreb', 'OREB'], ['dreb', 'DREB'], ['ast', 'AST'],
    ['stl', 'STL'], ['blk', 'BLK'], ['tov', 'TOV'], ['pf', 'PF'], ['pir', 'PIR'],
    ['fg3m', '3PM'], ['fg3a', '3PA'], ['fg2m', '2PM'], ['fg2a', '2PA'], ['ftm', 'FTM'],
    ['fta', 'FTA'], ['min', 'MIN'], ['pm', '+/-'],
  ];
  const TEAM_STAT_DEFS = [
    ['pts', 'PTS'], ['op', 'Opp PTS'], ['mar', 'Margin'], ['reb', 'REB'], ['oreb', 'OREB'], ['dreb', 'DREB'],
    ['ast', 'AST'], ['stl', 'STL'], ['blk', 'BLK'], ['tov', 'TOV'], ['pf', 'PF'], ['pir', 'PIR'],
    ['fg3m', '3PM'], ['fg3a', '3PA'], ['fg2m', '2PM'], ['fg2a', '2PA'], ['ftm', 'FTM'], ['fta', 'FTA'],
  ];
  function statTable(defs) {
    const out = {};
    defs.forEach(([k, label]) => {
      out[k] = k === 'min'
        ? { label, get: r => (r.sec == null ? null : r.sec / 60) }
        : { label, get: r => r[k] };
    });
    return out;
  }
  const STATS = statTable(STAT_DEFS);
  const TEAM_STATS = statTable(TEAM_STAT_DEFS);
  const statsFor = who => (who === 'team' ? TEAM_STATS : STATS);

  const PHASES = ['RS', 'TS', 'PI', 'PO', 'FF'];
  const PHASE_LABELS = { RS: 'Regular season', TS: 'Top 16', PI: 'Play-in', PO: 'Playoffs', FF: 'Final Four' };
  const MAX_CONDS = 6;
  const RAW_SORT_KEYS = { player: ['date', 'team', 'opp', 'won', 'st'], team: ['date', 'team', 'opp', 'won', 'ot'] };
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

  // One row per team per game; `p` is the team code, so sorting and grouping work as for players.
  function decodeTeamSeason(file) {
    const cols = file.cols;
    const n = (file.data[0] || []).length;
    const d = {};
    cols.forEach((c, j) => { d[c] = file.data[j]; });
    const out = new Array(n);
    for (let i = 0; i < n; i++) {
      out[i] = {
        season: file.season,
        p: d.team[i], gc: d.gc[i], date: d.date[i], ph: d.ph[i], rd: d.rd[i], team: d.team[i], opp: d.opp[i],
        home: d.home[i], won: d.won[i], tp: d.tp[i], op: d.op[i], ot: d.ot[i], pts: d.tp[i], mar: d.tp[i] - d.op[i],
        fg2m: d.fg2m[i], fg2a: d.fg2a[i], fg3m: d.fg3m[i], fg3a: d.fg3a[i], ftm: d.ftm[i], fta: d.fta[i],
        oreb: d.oreb[i], dreb: d.dreb[i], reb: d.reb[i], ast: d.ast[i], stl: d.stl[i], tov: d.tov[i],
        blk: d.blk[i], pf: d.pf[i], pir: d.pir[i],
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

  // The Final Four is played on neutral ground, whoever is listed as the home team.
  function isNeutral(row) {
    return row.ph === 'FF';
  }

  // Does the search ask for something no SuproLeague game has (PIR, plus-minus, who started)?
  function asksWhatSuproLacks(s) {
    return !!s.role || s.conds.some(c => c.stat === 'pir' || c.stat === 'pm');
  }
  // The same for the games of FIBA's seasons, which have no blocks either.
  function asksWhatFibaLacks(s) {
    return asksWhatSuproLacks(s) || s.conds.some(c => c.stat === 'blk');
  }
  // A game of a competition or season that never has what the search asks for.
  function neverHas(row, s) {
    return (asksWhatSuproLacks(s) && K.isSupro(row.season, row.gc)) || (asksWhatFibaLacks(s) && K.isFiba(row.season));
  }

  // Is a figure the search asks for missing from the game?
  function lacksFigure(row, s) {
    const stats = statsFor(s.who);
    return s.conds.some(c => stats[c.stat].get(row) == null)
      || ((s.dd || s.td) && TEN_STATS.some(k => k !== 'blk' && row[k] == null));
  }

  // Can the game not be judged: a figure the search asks for is missing, and nothing it has rules the game out?
  function cannotTell(row, s) {
    if (neverHas(row, s)) return true;
    if ((s.res === 'W' && !row.won) || (s.res === 'L' && row.won)) return false;
    const stats = statsFor(s.who);
    let missing = false;
    for (const c of s.conds) {
      const v = stats[c.stat].get(row);
      if (v == null) missing = true;
      else if (!(c.op === 'ge' ? v >= c.val : v <= c.val)) return false;
    }
    const need = s.td ? 3 : s.dd ? 2 : 0;
    if (tens(row) < need) {             // ten blocks in a game is out of reach: a missing BLK decides nothing
      if (tens(row) + TEN_STATS.filter(k => k !== 'blk' && row[k] == null).length < need) return false;
      missing = true;
    }
    return missing;
  }

  function matchRow(row, s) {
    if (row.season != null && (row.season < s.from || row.season > s.to)) return false;
    if (s.comp && K.isSupro(row.season, row.gc) !== (s.comp === K.SUPRO.comp)) return false;
    if (s.phases.length && s.phases.indexOf(row.ph) < 0) return false;
    if (s.team && row.team !== s.team) return false;
    if (s.opp && row.opp !== s.opp) return false;
    if (s.ha && isNeutral(row)) return false;
    if (s.ha === 'home' && !row.home) return false;
    if (s.ha === 'away' && row.home) return false;
    if (s.res === 'W' && !row.won) return false;
    if (s.res === 'L' && row.won) return false;
    // st null: the box score does not say who started
    if (s.role === 'starter' && row.st !== 1) return false;
    if (s.role === 'bench' && row.st !== 0) return false;
    if (s.player && row.p !== s.player) return false;
    if (s.td ? tens(row) < 3 : (s.dd && tens(row) < 2)) return false;
    const stats = statsFor(s.who);
    for (const c of s.conds) {
      const v = stats[c.stat].get(row);
      if (v == null || (c.op === 'ge' ? !(v >= c.val) : !(v <= c.val))) return false;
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
    const def = STATS[key] || TEAM_STATS[key];
    return def ? def.get(row) : row[key];
  }
  function cmp(a, b) { return a < b ? -1 : a > b ? 1 : 0; }

  // A row without the value comes last whatever the direction.
  function sortRows(rows, sort) {
    const mul = sort.dir === 'asc' ? 1 : -1;
    return rows.slice().sort((a, b) => {
      const va = sortValue(a, sort.key), vb = sortValue(b, sort.key);
      return (va == null) - (vb == null)
        || (va == null ? 0 : mul * cmp(va, vb))
        || cmp(b.date, a.date) || cmp(a.gc, b.gc) || cmp(a.p, b.p);
    });
  }

  // Matching games per player, or per team.
  function groupBySubject(rows, s) {
    const c = s.conds[0];
    const stat = c ? c.stat : 'pts';
    const higher = !c || c.op === 'ge';
    const by = new Map();
    const def = statsFor(s.who)[stat];
    rows.forEach(r => {
      const v = def.get(r);
      const g = by.get(r.p);
      if (!g) {
        by.set(r.p, { p: r.p, games: 1, first: r.date, last: r.date, best: v });
        return;
      }
      g.games++;
      if (r.date < g.first) g.first = r.date;
      if (r.date > g.last) g.last = r.date;
      if (v != null && (g.best == null || (higher ? v > g.best : v < g.best))) g.best = v;
    });
    const mul = higher ? -1 : 1;
    return Array.from(by.values()).sort((a, b) =>
      (b.games - a.games) || ((a.best == null) - (b.best == null)) || mul * cmp(a.best, b.best) || cmp(a.p, b.p));
  }

  function seasonsInRange(s, seasons) {
    return seasons.filter(y => y >= s.from && y <= s.to);
  }

  function baseSearch(from, to) {
    return {
      from, to, comp: '', phases: [], team: '', opp: '', ha: '', res: '', role: '', dd: false, td: false,
      player: '', conds: [], view: 'games', sort: null, who: 'player', mode: 'games', one: false, active: false,
    };
  }

  // Games open on the latest season, streaks on all of them.
  function defaultSearch(seasons, current, who = 'player', mode = 'games') {
    const ok = seasons.filter(y => y <= current);
    const y = ok.length ? Math.max.apply(null, ok) : Math.max.apply(null, seasons);
    const streaks = mode === 'streaks';
    const s = baseSearch(streaks ? Math.min.apply(null, seasons) : y, streaks ? Math.max.apply(null, seasons) : y);
    s.who = who;
    s.mode = mode;
    if (who === 'team' && streaks) s.res = 'W';
    else s.conds = [{ stat: 'pts', op: 'ge', val: who === 'team' ? 110 : streaks ? 20 : 30 }];
    return s;
  }

  function fallbackSearch(s, seasons) {
    const earlier = seasons.filter(y => y < s.from);
    if (!earlier.length) return null;
    const y = Math.max.apply(null, earlier);
    return Object.assign({}, s, { from: y, to: y });
  }

  // Is this still a default (or the season it fell back to), whatever the view and sort?
  function isDefault(s, seasons, current) {
    const key = x => encodeSearch(Object.assign({}, x, { view: 'games', sort: null }));
    const dflt = defaultSearch(seasons, current, s.who, s.mode);
    const fb = fallbackSearch(dflt, seasons);
    return key(s) === key(dflt) || (!!fb && key(s) === key(fb));
  }

  // The search after a switch: an untouched default gives the other default, a changed search keeps what applies.
  function switchSearch(s, who, mode, seasons, current) {
    if (isDefault(s, seasons, current)) return defaultSearch(seasons, current, who, mode);
    const stats = statsFor(who);
    const out = Object.assign({}, s, {
      who, mode, view: 'games', sort: null, conds: s.conds.filter(c => has(stats, c.stat)),
    });
    if (who === 'team') Object.assign(out, { role: '', dd: false, td: false, player: '' });
    if (mode !== 'streaks') Object.assign(out, { one: false, active: false });
    return out;
  }

  // With `latest` (the latest season there is), an Active search that ends there leaves `to` out, so a
  // shared link still ends at the latest season a year later.
  function encodeSearch(s, latest) {
    const q = new URLSearchParams();
    if (s.who === 'team') q.set('who', 'team');
    if (s.mode === 'streaks') q.set('mode', 'streaks');
    q.set('from', String(s.from));
    if (!(s.active && s.to === latest)) q.set('to', String(s.to));
    if (s.comp) q.set('comp', s.comp);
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
    if (s.one) q.set('one', '1');
    if (s.active) q.set('active', '1');
    if (s.view !== 'games') q.set('view', s.view);
    if (s.sort) q.set('sort', s.sort.key + ':' + s.sort.dir);
    return q.toString();
  }

  const has = (obj, key) => Object.prototype.hasOwnProperty.call(obj, key);

  function parseCond(text, stats) {
    const parts = String(text).split(':');
    if (parts.length !== 3) return null;
    const [stat, op, raw] = parts;
    if (!has(stats, stat)) return null;
    if (op !== 'ge' && op !== 'le') return null;
    if (raw.trim() === '') return null;
    const val = Number(raw);
    if (!Number.isFinite(val)) return null;
    return { stat, op, val };
  }

  function parseSort(text, who) {
    const [key, dir, extra] = String(text || '').split(':');
    if ((dir !== 'asc' && dir !== 'desc') || extra !== undefined) return null;
    return has(statsFor(who), key) || RAW_SORT_KEYS[who].indexOf(key) >= 0 ? { key, dir } : null;
  }

  const whoOf = q => (q.get('who') === 'team' ? 'team' : 'player');
  // The name of the grouped view: games by player, or by team.
  const groupView = who => (who === 'team' ? 'teams' : 'players');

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
    s.who = whoOf(q);
    s.mode = q.get('mode') === 'streaks' ? 'streaks' : 'games';
    s.comp = COMP_LABELS[q.get('comp')] ? q.get('comp') : '';

    const ph = (q.get('ph') || '').split(',');
    s.phases = PHASES.filter(p => ph.indexOf(p) >= 0);
    s.team = q.get('team') || '';
    s.opp = q.get('opp') || '';
    const ha = q.get('ha');
    s.ha = ha === 'home' || ha === 'away' ? ha : '';
    const res = q.get('res');
    s.res = res === 'W' || res === 'L' ? res : '';
    if (s.who === 'player') {
      const role = q.get('role');
      s.role = role === 'starter' || role === 'bench' ? role : '';
      s.dd = q.get('dd') === '1';
      s.td = q.get('td') === '1';
      s.player = q.get('p') || '';
    }
    s.conds = q.getAll('c').map(c => parseCond(c, statsFor(s.who))).filter(Boolean).slice(0, MAX_CONDS);
    if (s.mode === 'streaks') {
      s.one = q.get('one') === '1';
      s.active = q.get('active') === '1';
    }
    s.view = q.get('view') === groupView(s.who) ? groupView(s.who) : 'games';
    s.sort = parseSort(q.get('sort'), s.who);
    return s;
  }

  const FLAG_KEYS = ['dd', 'td'];
  // True when the query holds at least one recognized key with a usable value.
  function hasSearchParams(query) {
    const q = new URLSearchParams(String(query || '').replace(/^\?/, ''));
    const num = v => v != null && v.trim() !== '' && Number.isFinite(Number(v));
    const who = whoOf(q);
    return who === 'team' || q.get('mode') === 'streaks'
      || num(q.get('from')) || num(q.get('to'))
      || (q.get('ph') || '').split(',').some(p => PHASES.indexOf(p) >= 0)
      || !!q.get('team') || !!q.get('opp') || !!q.get('p') || !!COMP_LABELS[q.get('comp')]
      || ['home', 'away'].indexOf(q.get('ha')) >= 0
      || ['W', 'L'].indexOf(q.get('res')) >= 0
      || ['starter', 'bench'].indexOf(q.get('role')) >= 0
      || FLAG_KEYS.some(k => q.get(k) === '1')
      || q.getAll('c').some(c => parseCond(c, statsFor(who)))
      || q.get('view') === groupView(who)
      || !!parseSort(q.get('sort'), who);
  }

  // The competition choice; no key in the address means both.
  const COMP_LABELS = { E: 'EuroLeague only', S: 'SuproLeague only' };
  const HA_LABELS = { home: 'Home', away: 'Away' };
  const RES_LABELS = { W: 'Wins', L: 'Losses' };
  const ROLE_LABELS = { starter: 'Starters', bench: 'Bench' };

  function condText(c, who) {
    const def = statsFor(who)[c.stat];
    return (def ? def.label : c.stat) + ' ' + (c.op === 'le' ? '\u2264' : '\u2265') + ' ' + c.val;
  }

  // One-line description of a search, for the collapsed form on phones.
  // `names` supplies display text: { season(y), team(code), player(code) }.
  function summarizeSearch(s, names) {
    const n = names || {};
    const season = n.season || String;
    const team = n.team || String;
    const player = n.player || String;
    const parts = [];
    if (s.who === 'team') parts.push(s.mode === 'streaks' ? 'Team streaks' : 'Team games');
    else if (s.mode === 'streaks') parts.push('Player streaks');
    if (s.player) parts.push(player(s.player));
    s.conds.forEach(c => parts.push(condText(c, s.who)));
    if (s.dd) parts.push('Double-double');
    if (s.td) parts.push('Triple-double');
    if (s.team) parts.push(team(s.team));
    if (s.opp) parts.push('vs ' + team(s.opp));
    if (HA_LABELS[s.ha]) parts.push(HA_LABELS[s.ha]);
    if (RES_LABELS[s.res]) parts.push(RES_LABELS[s.res]);
    if (ROLE_LABELS[s.role]) parts.push(ROLE_LABELS[s.role]);
    if (s.phases.length) parts.push(s.phases.map(p => PHASE_LABELS[p] || p).join(', '));
    parts.push(s.from === s.to ? season(s.from) : season(s.from) + ' to ' + season(s.to));
    if (s.comp) parts.push(COMP_LABELS[s.comp]);
    if (s.one) parts.push('Within one season');
    if (s.active) parts.push('Active only');
    return parts.join(' \u00B7 ');
  }

  const api = {
    STATS, TEAM_STATS, statsFor, PHASES, PHASE_LABELS, MAX_CONDS, decodeSeason, decodeTeamSeason, tens,
    isNeutral, matchRow, filterRows, defaultSort, sortRows, groupBySubject, groupByPlayer: groupBySubject,
    encodeSearch, decodeSearch, defaultSearch, isDefault, switchSearch, fallbackSearch, seasonsInRange,
    hasSearchParams, formatDate, condText, summarizeSearch, asksWhatSuproLacks, asksWhatFibaLacks, cannotTell, neverHas, lacksFigure, COMP_LABELS,
  };
  if (typeof window !== 'undefined') window.FinderCore = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
