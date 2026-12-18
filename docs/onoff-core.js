/* Pure logic for the On/Off page: on/off and with/without splits from per-season
   stint files, plus URL state. No DOM, no fetch.
   Defines one browser global, OnOffCore; also exported for Node. */

(function () {
  'use strict';

  const MAX_FILTERS = 3;
  const SMALL_POSS = 100;

  function playerIndex(data, code) {
    const players = data.players || [];
    for (let i = 0; i < players.length; i++) if (players[i].code === code) return i;
    return -1;
  }

  // Side of the stint the player is on: 'a', 'b' or null. Treated as a set.
  function sideOf(S, i, p) {
    if (S.a[i].indexOf(p) !== -1) return 'a';
    if (S.b[i].indexOf(p) !== -1) return 'b';
    return null;
  }

  function teamsFor(data, p) {
    const S = data.stints;
    const tot = {};
    for (let i = 0; i < S.g.length; i++) {
      const side = sideOf(S, i, p);
      if (!side) continue;
      const t = side === 'a' ? S.ta[i] : S.tb[i];
      tot[t] = (tot[t] || 0) + S.poss[i] / 2;
    }
    return Object.keys(tot).map(team => ({ team, poss: tot[team] }))
      .sort((x, y) => y.poss - x.poss || (x.team < y.team ? -1 : 1));
  }

  function candidates(data, p, team) {
    const S = data.stints;
    const mates = new Set();
    const opps = new Set();
    for (let i = 0; i < S.g.length; i++) {
      const side = sideOf(S, i, p);
      if (!side) continue;
      if ((side === 'a' ? S.ta[i] : S.tb[i]) !== team) continue;
      const mine = side === 'a' ? S.a[i] : S.b[i];
      const theirs = side === 'a' ? S.b[i] : S.a[i];
      mine.forEach(q => { if (q !== p) mates.add(q); });
      theirs.forEach(q => { if (q !== p) opps.add(q); });
    }
    const asc = (x, y) => x - y;
    return { teammates: Array.from(mates).sort(asc), opponents: Array.from(opps).sort(asc) };
  }

  function newAcc() {
    return { stints: 0, poss: 0, sec: 0, ptsFor: 0, ptsAgainst: 0 };
  }

  function finish(acc, box) {
    const s = {
      stints: acc.stints, poss: acc.poss / 2, sec: acc.sec,
      ptsFor: acc.ptsFor, ptsAgainst: acc.ptsAgainst,
      ortg: null, drtg: null, net: null, small: false, box: null,
    };
    if (s.poss > 0) {
      s.ortg = s.ptsFor / s.poss * 100;
      s.drtg = s.ptsAgainst / s.poss * 100;
      s.net = s.ortg - s.drtg;
    }
    s.small = s.poss < SMALL_POSS;
    if (box) s.box = box;
    return s;
  }

  function buildBox(c, poss) {
    const per = v => (poss > 0 ? v / poss * 100 : 0);
    const pts = 2 * c['2PM'] + 3 * c['3PM'] + c.FTM;
    return {
      per100: {
        PTS: per(pts), REB: per(c.OREB + c.DREB), AST: per(c.AST),
        STL: per(c.STL), BLK: per(c.BLK), TOV: per(c.TOV),
      },
      shooting: { '2P': [c['2PM'], c['2PA']], '3P': [c['3PM'], c['3PA']], 'FT': [c.FTM, c.FTA] },
    };
  }

  // View of `data` without garbage-time stints (column `gt`, missing = all 0).
  // Returns `data` itself when nothing is flagged. Cached per stints object.
  const viewCache = new WeakMap();
  function withoutGarbage(data) {
    const S = data.stints;
    if (!S || !S.gt || S.gt.indexOf(1) === -1) return data;
    let v = viewCache.get(S);
    if (!v) {
      const keep = [];
      for (let i = 0; i < S.g.length; i++) if (!S.gt[i]) keep.push(i);
      const stints = {};
      Object.keys(S).forEach(k => { if (k !== 'gt') stints[k] = keep.map(i => S[k][i]); });
      v = { stints, box: data.box ? keep.map(i => data.box[i]) : data.box };
      viewCache.set(S, v);
    }
    return Object.assign({}, data, { stints: v.stints, box: v.box });
  }

  function computeSplits(data, opts) {
    if (!opts.garbage) data = withoutGarbage(data);
    const p = opts.p;
    const team = opts.team;
    const filters = opts.filters || [];
    const S = data.stints;
    const n = S.g.length;
    const stats = data.stats || [];

    // Games where p played at least one stint for the chosen team.
    const played = new Set();
    for (let i = 0; i < n; i++) {
      const side = sideOf(S, i, p);
      if (side && (side === 'a' ? S.ta[i] : S.tb[i]) === team) played.add(S.g[i]);
    }

    const on = newAcc();
    const off = newAcc();
    const cnt = {};
    ['2PM', '2PA', '3PM', '3PA', 'FTM', 'FTA', 'OREB', 'DREB', 'AST', 'STL', 'BLK', 'TOV']
      .forEach(k => { cnt[k] = 0; });

    for (let i = 0; i < n; i++) {
      if (!played.has(S.g[i])) continue;
      let mySide;
      if (S.ta[i] === team) mySide = 'a';
      else if (S.tb[i] === team) mySide = 'b';
      else continue;
      const mine = mySide === 'a' ? S.a[i] : S.b[i];
      const theirs = mySide === 'a' ? S.b[i] : S.a[i];
      const isOn = mine.indexOf(p) !== -1;

      let ok = true;
      for (let f = 0; f < filters.length && ok; f++) {
        const flt = filters[f];
        const present = (flt.side === 'opp' ? theirs : mine).indexOf(flt.q) !== -1;
        ok = flt.mode === 'without' ? !present : present;
      }
      if (!ok) continue;

      const acc = isOn ? on : off;
      acc.stints++;
      acc.poss += S.poss[i];
      acc.sec += S.sec[i];
      acc.ptsFor += mySide === 'a' ? S.pa[i] : S.pb[i];
      acc.ptsAgainst += mySide === 'a' ? S.pb[i] : S.pa[i];

      if (isOn && data.box && data.box[i]) {
        const b = data.box[i];
        for (let k = 0; k + 2 < b.length; k += 3) {
          if (b[k] === p) cnt[stats[b[k + 1]]] += b[k + 2];
        }
      }
    }

    return {
      on: finish(on, buildBox(cnt, on.poss / 2)),
      off: finish(off, null),
      games: played.size,
    };
  }

  const CODE_RE = /^[0-9A-Za-z]+$/;

  function parseState(search) {
    const q = new URLSearchParams(search || '');
    const code = q.get('code');
    const seasonRaw = q.get('season');
    const season = seasonRaw && /^\d+$/.test(seasonRaw) ? parseInt(seasonRaw, 10) : null;
    const team = q.get('team') || null;
    const filters = [];
    const seen = new Set();
    (q.get('f') || '').split(',').forEach(part => {
      if (filters.length >= MAX_FILTERS) return;
      const bits = part.split(':');
      if (bits.length !== 2) return;
      const c = bits[0];
      const mode = bits[1];
      if (!CODE_RE.test(c) || (mode !== 'with' && mode !== 'without')) return;
      if (c === code || seen.has(c)) return;
      seen.add(c);
      filters.push({ code: c, mode });
    });
    return { code: code || null, season, team, filters, garbage: q.get('gt') === '1' };
  }

  function stateQuery(state) {
    const parts = [];
    if (state.code) parts.push('code=' + encodeURIComponent(state.code));
    if (state.season != null) parts.push('season=' + state.season);
    if (state.team) parts.push('team=' + encodeURIComponent(state.team));
    const seen = new Set();
    const fs = [];
    (state.filters || []).forEach(f => {
      if (fs.length >= MAX_FILTERS || f.code === state.code || seen.has(f.code)) return;
      seen.add(f.code);
      fs.push(f.code + ':' + f.mode);
    });
    if (fs.length) parts.push('f=' + fs.join(','));
    if (state.garbage) parts.push('gt=1');
    return parts.join('&');
  }

  // Lineup coverage of a player's official minutes for one team: per official game,
  // min(lineup on-court minutes, official minutes), so lineup minutes never exceed his official ones.
  // `rows` are game-log rows, `cols` the log columns (gc, team, min).
  function coverage(data, p, team, rows, cols) {
    // Data-quality measure against box-score minutes: counts every stint, garbage time included.
    const gi = cols.indexOf('gc'), mi = cols.indexOf('min'), ti = cols.indexOf('team');
    const S = data.stints;
    const onSec = {};
    for (let i = 0; i < S.g.length; i++) {
      const side = sideOf(S, i, p);
      if (side && (side === 'a' ? S.ta[i] : S.tb[i]) === team) onSec[S.g[i]] = (onSec[S.g[i]] || 0) + S.sec[i];
    }
    let covered = 0, official = 0;
    (rows || []).forEach(r => {
      if (ti >= 0 && r[ti] !== team) return;
      const off = +r[mi] || 0;
      official += off;
      covered += Math.min((onSec[r[gi]] || 0) / 60, off);
    });
    return { covered, official };
  }

  // True when the player has time for `team` only in garbage time (so the default view is empty).
  function onlyGarbage(data, p, team) {
    if (computeSplits(data, { p, team, filters: [], garbage: false }).games > 0) return false;
    return computeSplits(data, { p, team, filters: [], garbage: true }).games > 0;
  }

  const api = {
    onlyGarbage, coverage, withoutGarbage, MAX_FILTERS, SMALL_POSS, playerIndex, teamsFor, candidates, computeSplits, parseState, stateQuery,
  };
  if (typeof window !== 'undefined') window.OnOffCore = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
