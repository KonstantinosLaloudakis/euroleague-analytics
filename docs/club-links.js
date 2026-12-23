/* Shared helper that turns a club, or a club in one season, into a link to its page (clubs.html?team=OLY&season=2012).
   Links only where the page exists: the club is in data/clubs/index.json and the season lies between its first and last one.
   The index does not list seasons missed in between, so pass seasons from data that shows the club played.
   Works like player-links.js: one browser global, ClubLinks; until the index loads, or if it fails, url() is null and link() gives the
   content back without a link. In Node only createClubLinks is exported. */

(function () {
  'use strict';

  const INDEX_URL = 'data/clubs/index.json';

  function createClubLinks(index) {
    const clubs = new Map(((index && index.clubs) || []).map(c => [c.c, c]));

    /* season = start year; leave it out for the club's own page. */
    function url(team, season) {
      const club = clubs.get(team);
      if (!club) return null;
      const page = 'clubs.html?team=' + encodeURIComponent(team);
      if (season === undefined || season === null) return page;
      return Number(season) >= club.f && Number(season) <= club.l ? page + '&season=' + Number(season) : null;
    }

    /* html = the content, already escaped. */
    function link(team, season, html, cls) {
      const href = url(team, season);
      return href ? '<a class="' + (cls || 'club-link') + '" href="' + href.replace(/&/g, '&amp;') + '">' + html + '</a>' : html;
    }

    return { url, link };
  }

  if (typeof window !== 'undefined' && typeof fetch === 'function') {
    let current = createClubLinks(null);
    window.ClubLinks = {
      // Resolves after the index loads, fails, or 3 s pass, so a page can wait for it. Never rejects.
      ready: Promise.race([
        fetch(INDEX_URL)
          .then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
          .then(data => { current = createClubLinks(data); })
          .catch(() => {}),
        new Promise(resolve => setTimeout(resolve, 3000)),
      ]),
      url: (team, season) => current.url(team, season),
      link: (team, season, html, cls) => current.link(team, season, html, cls),
    };
  }

  if (typeof module === 'object' && module.exports) module.exports = { createClubLinks };
})();
