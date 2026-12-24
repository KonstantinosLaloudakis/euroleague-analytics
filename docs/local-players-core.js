/* Local Players: pure helpers (address, club and country rows, the trend in words). No DOM. Browser global LocalPlayersCore, after
   clubs-core.js; also exported for Node. Data: docs/data/local_players/index.json and {S}.json, written by build_local_players.py. */
(function () {
  'use strict';

  const C = typeof window !== 'undefined' && window.ClubsCore ? window.ClubsCore : require('./clubs-core.js');

  const PAGE = 'local-players.html';
  const TOP = 10;

  const url = (season, team) => PAGE + '?season=' + season + '&team=' + encodeURIComponent(team);

  /* A share as a whole percentage; a small one is not shown as none. */
  const percent = x => (x > 0 && Math.round(100 * x) === 0 ? 'under 1%' : Math.round(100 * x) + '%');
  const fine = x => (x > 0 && x < 0.001 ? 'under 0.1%' : (100 * x).toFixed(1) + '%');   // the trend's sentences

  const placeText = row => percent(row.b) + ' of minutes, ' + C.ordinal(row.k) + ' of ' + row.of;

  const clubRows = (index, season) => index.clubs.filter(r => r.s === season).sort((a, b) => a.k - b.k || a.t.localeCompare(b.t));

  /* Wrong values fall back to the latest season and its most local club. A club that did not play the season is kept. */
  function parseQuery(search, index) {
    const p = new URLSearchParams(search);
    const asked = p.get('season') || '';
    const season = /^\d{4}$/.test(asked) && index.seasons.includes(+asked) ? +asked : index.seasons[index.seasons.length - 1];
    const team = (p.get('team') || '').toUpperCase();
    return { season, team: index.clubs.some(r => r.t === team) ? team : (clubRows(index, season)[0] || index.clubs[0]).t };
  }

  /* One point a season: the club's share (null when it did not play) and the league's. */
  function clubLine(index, team) {
    const league = new Map(index.trend.map(r => [r.s, r.b]));
    return index.seasons.map(s => {
      const row = index.clubs.find(r => r.s === s && r.t === team) || null;
      return { s, b: row ? row.b : null, league: league.get(s), row };
    });
  }

  /* The season's ten largest birth countries and the rest together, each with its share in the first season. */
  function originRows(index, season) {
    const first = index.seasons[0];
    const then = new Map(index.origins[first] || []);
    const all = index.origins[season] || [];
    const rows = all.slice(0, TOP).map(([c, share]) => ({ c, name: index.countries[c] || c, share, first: then.get(c) || 0 }));
    const rest = all.slice(TOP);
    if (!rest.length) return { first, rows, other: null };
    const top = new Set(rows.map(r => r.c));
    const sum = list => list.reduce((s, x) => s + x, 0);
    return {
      first, rows,
      other: { n: rest.length, share: sum(rest.map(r => r[1])), first: sum([...then].filter(([c]) => !top.has(c)).map(r => r[1])) },
    };
  }

  /* The most local team-seasons of finished seasons. */
  const mostLocal = (index, n) => index.clubs.filter(r => r.s !== index.open)
    .sort((a, b) => b.b - a.b || b.s - a.s || a.t.localeCompare(b.t)).slice(0, n);

  const champions = index => index.clubs.filter(r => r.f === 'title').sort((a, b) => b.s - a.s);

  /* A season's club list with where each was born: born = in the club's country; elsewhere = the birth country if not ('' unknown).
     The file does not name the club's country, but whoever is local by birth and nationality alike was born there. */
  function tagPlayers(list, noneBorn) {
    const home = new Set(noneBorn ? [] : list.filter(p => p.b && p.b === p.c).map(p => p.b));
    return list.map(p => {
      const born = !noneBorn && !!p.b && (p.b === p.c || home.has(p.b));
      return Object.assign({}, p, { born, elsewhere: born ? null : p.b || '' });
    });
  }

  /* What the trend chart shows, in words: the first season, the highest and the latest, then nationality, the steady clubs and the
     US-born players. Every word is computed, so it stays true as seasons are added. */
  function trendText(index) {
    const t = index.trend;
    const first = t[0], last = t[t.length - 1], top = t.reduce((a, b) => (b.b > a.b ? b : a));
    const open = last.s === index.open;
    const when = r => C.season(r.s) + (r.s === index.open ? ' so far' : '');
    const is = open ? 'is' : 'was';
    const out = ['In ' + when(first) + ', players born in their club\u2019s country played ' + fine(first.b) + ' of the minutes.'];
    if (t.length > 1) {
      if (top === first) out.push('That is the highest share of any season.');
      if (top === last) out.push('The highest share of any season is the latest: ' + fine(last.b) + ' in ' + when(last) + '.');
      else {
        if (top !== first) out.push('The highest share was ' + fine(top.b) + ', in ' + when(top) + '.');
        out.push('In ' + when(last) + ' it ' + is + ' ' + fine(last.b) + '.');
      }
      out.push('By nationality it was ' + fine(first.n) + ' in ' + when(first) + ' and ' + is + ' ' + fine(last.n) + ' in ' + when(last) + '.');
    } else out.push('By nationality it ' + is + ' ' + fine(first.n) + '.');

    if (t.length > 1 && index.steady.length && first.st !== null && last.st !== null) {
      out.push('Clubs come and go, so here are the ' + index.steady.length + ' clubs that missed one season at most: '
        + 'their share by birth was ' + fine(first.st) + ' in ' + when(first) + ' and ' + is + ' ' + fine(last.st) + ' in ' + when(last) + '.');
    }
    const usa = r => ((index.origins[r.s] || []).find(x => x[0] === 'USA') || [0, 0])[1];
    if (t.length > 1) out.push('Players born in the USA played ' + percent(usa(first)) + ' of the minutes in ' + when(first) + ' and ' + percent(usa(last)) + ' in ' + when(last) + '.');
    return out.join(' ');
  }

  const api = { parseQuery, url, percent, placeText, clubRows, clubLine, originRows, mostLocal, champions, tagPlayers, trendText };
  if (typeof window !== 'undefined') window.LocalPlayersCore = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
