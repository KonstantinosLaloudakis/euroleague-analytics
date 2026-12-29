/* Shot Quality: pure helpers (formatting, sorting, URL state, row shaping). No DOM. Browser global ShotQualityCore; also exported for Node. */
(function () {
  'use strict';

  const TABS = ['players', 'teams', 'games', 'luck', 'league'];
  const SORTS = ['making', 'pae', 'quality', 'fga', 'three_share', 'rim_share', 'mid_share'];
  // "Shots from": the parts of the court a list can be about, and what each is (shot_zones.py).
  const ZONES = [
    { key: 'close', label: 'Close twos', where: 'Twos from within 3 metres of the basket.' },
    { key: 'long', label: 'Long twos', where: 'Twos from more than 3 metres.' },
    { key: 'corner', label: 'Corner threes', where: 'Threes from the corners: at least 6 metres to the side of the basket and at most 3 metres up the court from it.' },
    { key: 'other', label: 'Other threes', where: 'Threes from everywhere but the corners.' },
  ];
  const ZONE_SORTS = ['made', 'fg', 'diff'];

  const isNull = v => v === null || v === undefined || Number.isNaN(v);

  // Signed with a real minus; a value that rounds to zero carries no sign.
  function fmtSigned(v, d) {
    if (isNull(v)) return '—';
    const s = Math.abs(v).toFixed(d);
    if (Number(s) === 0) return (0).toFixed(d);
    return (v > 0 ? '+' : '−') + s;
  }

  function fmtFixed(v, d) {
    return isNull(v) ? '—' : Number(v).toFixed(d);
  }

  // Stable sort on one key; null/undefined always last, in either direction.
  function sortRows(rows, key, dir) {
    const sign = dir === 'asc' ? 1 : -1;
    return rows.map((r, i) => [r, i]).sort((a, b) => {
      const x = a[0][key], y = b[0][key];
      if (isNull(x) || isNull(y)) {
        if (isNull(x) && isNull(y)) return a[1] - b[1];
        return isNull(x) ? 1 : -1;
      }
      const c = x < y ? -1 : x > y ? 1 : 0;
      return c ? c * sign : a[1] - b[1];
    }).map(p => p[0]);
  }

  function parseParams(search) {
    const p = new URLSearchParams(String(search || '').replace(/^\?/, ''));
    const tab = p.get('tab'), sort = p.get('sort'), s = p.get('season');
    const from = ZONES.some(z => z.key === p.get('from')) ? p.get('from') : null;
    return {
      tab: TABS.includes(tab) ? tab : 'players',
      season: s === 'career' || s === 'all' ? s : /^\d{4}$/.test(s || '') ? parseInt(s, 10) : null,
      sort: (from ? ZONE_SORTS : SORTS).includes(sort) ? sort : null,
      from,
    };
  }

  // Career lists default to points above expected (the Careers-page rank); season views to shot-making.
  function defaultSort(season) { return season === 'career' ? 'pae' : 'making'; }

  // Qualifiers only, best first by the chosen key (default shot-making).
  function playerRows(file, sort) {
    const key = SORTS.includes(sort) ? sort : 'making';
    const rows = ((file && file.players) || []).filter(r => r.q === true);
    return sortRows(rows, key, 'desc');
  }

  // Career rows are qualifiers already but carry no q flag.
  function careerFile(index) {
    return { players: ((index && index.career) || []).map(r => Object.assign({}, r, { q: true })) };
  }

  // One row per team that has the side (a one-sided team has the other side null), best shot-making first.
  function teamRows(file, side) {
    const rows = [];
    ((file && file.teams) || []).forEach(t => {
      const o = t && t[side];
      if (o) rows.push(Object.assign({ code: t.code }, o));
    });
    return sortRows(rows, 'making', side === 'def' ? 'asc' : 'desc');
  }

  function trendSeries(index, key) {
    return ((index && index.league) || [])
      .filter(r => !isNull(r[key]))
      .map(r => ({ s: r.season, v: r[key] }));
  }

  // Season ticks every `step` from s0, a full step away from the newest season, which is always the last tick.
  function tickSeasons(s0, s1, step) {
    const out = [];
    for (let s = s0; s < s1; s += step) if (s === s0 || s1 - s >= step) out.push(s);
    out.push(s1);
    return out;
  }

  const REGULAR = ['RS', 'TS'], PLAYOFFS = ['PI', 'PO', 'FF'];
  const PHASE_NAMES = { PI: 'Play-in', PO: 'Playoffs', FF: 'Final Four' };

  // Expected-standings rows, ranked; default sort is wins minus expected wins, best first.
  function standingsRows(file, sort) {
    const key = ['diff', 'w', 'xw', 'margin', 'xmargin'].includes(sort) ? sort : 'diff';
    return sortRows(((file && file.standings) || []).slice(), key, 'desc');
  }

  // phase: 'all' | 'regular' (RS + TS) | 'playoffs' (PI + PO + FF).
  function stealRows(list, phase) {
    const rows = list || [];
    if (phase === 'regular') return rows.filter(r => REGULAR.includes(r.phase));
    if (phase === 'playoffs') return rows.filter(r => PLAYOFFS.includes(r.phase));
    return rows.slice();
  }

  function phaseLabel(r) {
    if (r.phase === 'TS') return 'Top 16, round ' + r.round;
    return PHASE_NAMES[r.phase] || 'Round ' + r.round;
  }

  // Three-point luck rows, luckiest first, with each team's place by actual margin (rank) and by adjusted margin (adjRank).
  function luckRows(file) {
    const rows = ((file && file.threes) || []).map(r => Object.assign({}, r));
    sortRows(rows, 'margin', 'desc').forEach((r, i) => { r.rank = i + 1; });
    sortRows(rows, 'adj', 'desc').forEach((r, i) => { r.adjRank = i + 1; });
    return sortRows(rows, 'luck', 'desc');
  }

  // What drives a team's three-point luck: the bigger part, as a phrase.
  function luckReason(r) {
    const opp = Math.abs(r.opp) >= Math.abs(r.own);
    const p = opp ? r.opp_p3 : r.p3;
    if (isNull(p)) return '';
    return opp ? 'opponents made ' + p.toFixed(1) + '% of their threes' : 'they made ' + p.toFixed(1) + '% of their threes';
  }

  // What the clock does to a shot: the situations of clock.json, in words.
  const CLOCK = {
    steal: { label: 'Right after a steal', when: 'within 4 seconds' },
    break: { label: 'Other fast break', lead: 'On a fast break', when: 'steal or defensive rebound, within 8 seconds' },
    kickout: { label: 'Teammate\'s offensive rebound', lead: 'Right after a teammate\'s offensive rebound', when: 'within 3 seconds' },
    putback: { label: 'Putback', lead: 'On putbacks', when: 'own offensive rebound, within 3 seconds' },
    late: { label: 'Late in the possession', when: 'after about 21 seconds' },
    buzzer: { label: 'At the buzzer', when: 'last 2 seconds of a period' },
    other: { label: 'Everything else', when: '' },
  };
  const CLOCK_MIN = 200;

  // One row per situation, biggest boost first and "everything else" last. season: a key of file.seasons or 'all';
  // zone: 'rim' | 'mid' | 'three' or 'all'. diff = make rate minus expected, in percentage points; the rates are
  // null under CLOCK_MIN shots.
  function clockRows(file, season, zone) {
    const all = (file && file.seasons) || {};
    const tables = season === 'all' ? Object.values(all) : all[season] ? [all[season]] : [];
    const zones = zone === 'all' ? (file && file.zones) || [] : [zone];
    const rows = ((file && file.situations) || []).filter(k => CLOCK[k]).map(k => {
      const sum = [0, 0, 0];
      tables.forEach(t => zones.forEach(z => ((t.rows[k] || {})[z] || []).forEach((v, i) => { sum[i] += v; })));
      const n = sum[0], ok = n >= CLOCK_MIN;
      return { key: k, label: CLOCK[k].label, lead: CLOCK[k].lead || CLOCK[k].label, when: CLOCK[k].when, n,
        fg: ok ? 100 * sum[1] / n : null, exp: ok ? 100 * sum[2] / n : null, diff: ok ? 100 * (sum[1] - sum[2]) / n : null };
    });
    const total = rows.reduce((a, r) => a + r.n, 0);
    rows.forEach(r => { r.share = total ? 100 * r.n / total : 0; });
    return sortRows(rows.filter(r => r.key !== 'other'), 'diff', 'desc').concat(rows.filter(r => r.key === 'other'));
  }

  // A zone list opens on who made the most in a season, on who was most accurate against the league over careers.
  function zoneSort(sort, career) { return ZONE_SORTS.includes(sort) ? sort : career ? 'diff' : 'made'; }

  // A row of a zone list, with what luckRange and chanceSentence read: pts = makes, xpts = expected makes,
  // var = the variance of the makes. fg and diff (FG% against the league) are in percentage points.
  function zoneRow(who, fga, made, exp, variance, beyond) {
    return Object.assign(who, { fga, made, pts: made, xpts: exp, var: variance, beyond,
      fg: 100 * made / fga, diff: 100 * (made - exp) / fga });
  }

  // The listed players of a season's zone file.
  function zoneRows(file, zone, sort) {
    const league = file && file.league && file.league[zone];
    if (!league) return [];
    const p = league[1] / league[0];
    const marked = new Set(file.beyond[zone]);
    const rows = file.players.filter(r => r[zone] && r[zone][0] >= file.min[zone]).map(r => {
      const [fga, made] = r[zone];
      return zoneRow({ code: r.code, name: r.name, teams: r.teams }, fga, made, fga * p, fga * p * (1 - p), marked.has(r.code));
    });
    return sortRows(rows, zoneSort(sort, false), 'desc');
  }

  // The careers of career.json, listed already.
  function zoneCareerRows(career, zone, sort) {
    const rows = ((career && career.lists && career.lists[zone]) || []).map(r =>
      zoneRow({ code: r.code, name: r.name, first: r.first, last: r.last }, r.fga, r.made, r.exp, r.var, !!r.beyond));
    return sortRows(rows, zoneSort(sort, true), 'desc');
  }

  // What the five most accurate of a season did the season after, from career.json's check.zones[zone].top5.
  function zoneFade(top5) {
    if (!top5 || !top5.n) return '';
    return 'Of a season\'s five most accurate, those listed again the next season went from ' + (100 * top5.now).toFixed(1)
      + ' points above the league to ' + (100 * top5.next).toFixed(1) + ' on average.';
  }

  // Points a shot that luck moves a player either way, 95 times in 100; null for a row without var (an older file).
  function luckRange(r, z) {
    return isNull(z) || isNull(r.var) || !r.fga ? null : z * Math.sqrt(r.var) / r.fga;
  }

  // What the Beyond chance marks mean for one list: a season's qualifiers, or (career) the ranked careers.
  function chanceSentence(rows, z, career) {
    const tested = rows.filter(r => luckRange(r, z) !== null);
    const all = tested.length;
    if (!all) return '';
    const out = tested.filter(r => Math.abs(r.pts - r.xpts) > z * Math.sqrt(r.var)).length;
    const marked = tested.filter(r => r.beyond).length;
    const noOne = ', so no one is marked Beyond chance.';
    const where = out ? 'outside' : 'within';
    const who = all === 1 ? 'the only player listed is ' + where
      : (out ? out + ' of ' + all : 'all ' + all) + ' players ' + (out === 1 ? 'is ' : 'are ') + where;
    let text = (career ? 'Over whole careers, ' : '') + who + ' their luck range';
    text = text.charAt(0).toUpperCase() + text.slice(1);
    if (!out) return text + noOne;
    const byLuck = Math.round(all / 20);
    // "about 6 would be by luck alone" cannot be said of 4 players
    text += '. ' + (!byLuck ? 'Luck alone would put about 1 player in 20 there'
      : byLuck > out ? 'Luck alone would put about ' + byLuck + ' there' : 'About ' + byLuck + ' would be by luck alone');
    if (!marked) return text + noOne;
    if (marked === out) return text + '. ' + (out === 1 ? 'This one is' : 'All ' + out + ' are') + ' clear enough to be marked Beyond chance.';
    return text + ', so only the ' + (marked === 1 ? 'clearest case, 1 player, is' : marked + ' clearest cases are') + ' marked Beyond chance.';
  }

  // How much of a hot season lasted, from index.chance.fade.
  function fadeSentence(fade) {
    if (!fade || !fade.n || !(fade.now > 0)) return '';
    const kept = fade.next / fade.now;
    const words = [[0.1, 'almost none'], [0.29, 'about a quarter'], [0.41, 'about a third'], [0.59, 'about half'],
      [0.71, 'about two thirds'], [0.9, 'about three quarters'], [1, 'almost all'], [Infinity, 'all']];
    const share = kept <= 0 ? 'none' : words.find(w => kept < w[0])[1];
    return 'After a season above their range, players kept ' + share + ' of that shot-making in the next one.';
  }

  // The shot line of a Careers page, from a players.json entry.
  function careerShotLine(s) {
    const rank = s.rank ? ' (#' + s.rank + ' since 2007-08)' : '';
    return 'Shot-making ' + fmtSigned(s.making, 2) + ' pts/shot · ' + fmtSigned(s.pae, 0) + ' points above expected' + rank
      + (s.beyond ? ' · beyond chance' : '') + ' · shot quality ' + s.quality.toFixed(2) + ' xPTS/shot';
  }

  const api = { ZONES, ZONE_SORTS, zoneSort, zoneRows, zoneCareerRows, zoneFade, luckRange, chanceSentence, fadeSentence, careerShotLine, clockRows, luckRows, luckReason, standingsRows, stealRows, phaseLabel, defaultSort, tickSeasons, TABS, SORTS, fmtSigned, fmtFixed, sortRows, parseParams, playerRows, careerFile, teamRows, trendSeries };
  if (typeof window !== 'undefined') window.ShotQualityCore = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
