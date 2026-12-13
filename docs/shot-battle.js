/* Shot battle: expected points per game (field-goal xPTS + actual free throws), from data/shots/games/{S}.json.
   Shared by the Shot Quality Games tab and Replay. Browser global ShotBattle; also exported for Node. */
(function () {
  'use strict';

  const EVEN = 2;   // expected-point gap under which a shot battle counts as even
  const cache = {};

  const esc = s => String(s === null || s === undefined ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  const ident = c => c;
  // Signed with a real minus; a value that rounds to zero carries no sign.
  function signed(v, d) {
    const s = Math.abs(v).toFixed(d === undefined ? 2 : d);
    if (Number(s) === 0) return (0).toFixed(d === undefined ? 2 : d);
    return (v > 0 ? '+' : '\u2212') + s;
  }

  // "{Leader} won the shot battle by X expected points" (+ " · {Winner} won anyway"), or "Even shot battle".
  function verdict(row, nameOf) {
    if (!row) return '';
    const name = nameOf || ident;
    const gap = row.hx - row.ax;
    if (Math.abs(gap) < EVEN) return 'Even shot battle';
    const homeLeads = gap > 0;
    const leader = homeLeads ? row.home : row.away;
    let s = name(leader) + ' won the shot battle by ' + Math.abs(gap).toFixed(1) + ' expected points';
    const homeWon = row.hp > row.ap;
    if (row.hp !== row.ap && homeWon !== homeLeads) s += ' · ' + name(homeWon ? row.home : row.away) + ' won anyway';
    return s;
  }

  function cardHtml(row, nameOf) {
    if (!row) return '';
    const name = nameOf || ident;
    return '<div class="shot-battle"><b>' + esc(verdict(row, nameOf)) + '</b>'
      + '<span>' + esc(name(row.home)) + ' ' + row.hp + ' points, ' + Number(row.hx).toFixed(1) + ' expected · '
      + esc(name(row.away)) + ' ' + row.ap + ' points, ' + Number(row.ax).toFixed(1) + ' expected</span></div>';
  }

  // Map keyed by game code, or null on any failure. One fetch per season; a failure is not remembered, so a later call retries.
  function load(season) {
    if (!cache[season]) {
      const p = fetch('data/shots/games/' + season + '.json')
        .then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
        .then(f => {
          const m = {};
          ((f && f.games) || []).forEach(g => { m[g.gc] = g; });
          return m;
        })
        .catch(() => { if (cache[season] === p) delete cache[season]; return null; });
      cache[season] = p;
    }
    return cache[season];
  }

  const api = { EVEN, esc, signed, verdict, cardHtml, load };
  if (typeof window !== 'undefined') window.ShotBattle = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
