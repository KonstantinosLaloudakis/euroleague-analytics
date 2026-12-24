/* The honours of a player, coach, club or season, from data/awards/index.json (build_awards.py), for the Careers, Coaches, Clubs and
   Seasons pages. Needs AwardsCore and ClubsCore. Works like season-links.js: one browser global, Honours; until the file loads, or if
   it fails, every list is empty. In Node only createHonours is exported. */

(function () {
  'use strict';

  const A = typeof window !== 'undefined' ? window.AwardsCore : require('./awards-core.js');
  const C = typeof window !== 'undefined' ? window.ClubsCore : require('./clubs-core.js');

  const INDEX_URL = 'data/awards/index.json';
  const LABELS = new Map(A.AWARDS);

  function createHonours(index) {
    const data = index || {};
    const rows = (data.rows || []).map(r => ({
      season: r.s, key: r.a, label: LABELS.get(r.a), code: r.c, name: r.n, club: r.t, coach: r.a === 'coach', one: !!r.one,
    }));
    const titles = data.titles || {};

    /* One entry per award won, in the order of the awards; `one` = the seasons named by one source only. Player codes and coach
       codes are apart: the same code can be both. */
    function held(code, coach) {
      if (!code) return [];
      const won = rows.filter(r => r.code === code && r.coach === coach).sort((a, b) => a.season - b.season);
      return A.AWARDS.map(([key, label]) => {
        const mine = won.filter(r => r.key === key);
        return { key, label, seasons: mine.map(r => r.season), one: mine.filter(r => r.one).map(r => r.season), url: A.url(key) };
      }).filter(h => h.seasons.length);
    }

    /* A player's awards, then titles. */
    function player(code) {
      const list = held(code, false);
      if (Object.prototype.hasOwnProperty.call(titles, code)) {
        const seasons = titles[code].map(t => t[0]).sort((a, b) => a - b);
        list.push({ key: 'title', label: 'Champion', seasons, one: [], url: 'seasons.html' + (seasons.length === 1 ? '?season=' + seasons[0] : '') });
      }
      return list;
    }

    /* The list items of an entry's chips: "MVP 2010-11", "5× Best Defender" with the seasons in small text. */
    const chips = list => list.map(h => '<li><a class="hon-chip" href="' + h.url + '"><b>' + (h.seasons.length > 1 ? h.seasons.length + '\u00d7 ' : '')
      + h.label + '</b> <small>' + h.seasons.map(s => '<span>' + C.season(s) + (h.one.includes(s) ? ' (one source)' : '') + '</span>').join(', ')
      + '</small></a></li>').join('');

    return {
      player, chips,
      coach: code => held(code, true),
      club: code => rows.filter(r => r.club === code),                                       // newest season first
      clubSeason: (code, season) => rows.filter(r => r.club === code && r.season === season),
      season: season => rows.filter(r => r.season === season),
      notAwarded: season => (data.not_awarded || []).includes(season),
      first: () => data.first,
    };
  }

  if (typeof window !== 'undefined' && typeof fetch === 'function') {
    let current = createHonours(null);
    window.Honours = {
      // Resolves after the file loads, fails, or 3 s pass. Never rejects. The pages fill their honours in then; nothing else waits.
      ready: Promise.race([
        fetch(INDEX_URL)
          .then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
          .then(data => { current = createHonours(data); })
          .catch(() => {}),
        new Promise(resolve => setTimeout(resolve, 3000)),
      ]),
      ...Object.fromEntries(Object.keys(current).map(k => [k, (...args) => current[k](...args)])),
    };
  }

  if (typeof module === 'object' && module.exports) module.exports = { createHonours };
})();
