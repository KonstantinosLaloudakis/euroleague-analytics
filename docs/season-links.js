/* Shared helper that turns a season (start year) into a link to its page, seasons.html?season=2012, and writes the Season Hub's
   line about the current season into #hub-season where a page has it. Links only to seasons in data/season_pages/index.json.
   Works like club-links.js: one browser global, SeasonLinks; until the list loads, or if it fails, url() is null and link() gives
   the content back without a link. In Node only createSeasonLinks is exported. */

(function () {
  'use strict';

  const INDEX_URL = 'data/season_pages/index.json';

  function createSeasonLinks(index) {
    const rows = (index && index.seasons) || [];
    const seasons = new Map(rows.map(r => [r.season, r]));

    /* The second competition of a season has its own row in the index (`suproleague`) and its own page. */
    const supro = (index && index.suproleague) || null;

    function url(season, comp) {
      if (comp) {
        return supro && supro.comp === comp && supro.season === Number(season)
          ? 'seasons.html?season=' + Number(season) + comp.toLowerCase() : null;
      }
      return seasons.has(Number(season)) ? 'seasons.html?season=' + Number(season) : null;
    }

    /* html = the content, already escaped. */
    function link(season, html, cls, comp) {
      const href = url(season, comp);
      return href ? '<a class="' + (cls || 'season-link') + '" href="' + href + '">' + html + '</a>' : html;
    }

    /* The Season Hub's line; '' before the current season's first game. */
    function hub() {
      const row = index && seasons.get(index.current);
      return row ? link(row.season, (row.status === 'playing' ? 'The season so far' : 'The season in full') + ' &rarr;', 'hub-season-link') : '';
    }

    return { url, link, hub };
  }

  if (typeof window !== 'undefined' && typeof fetch === 'function') {
    let current = createSeasonLinks(null);
    window.SeasonLinks = {
      // Resolves after the list loads, fails, or 3 s pass, so a page can wait for it. Never rejects.
      ready: Promise.race([
        fetch(INDEX_URL)
          .then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
          .then(data => {
            current = createSeasonLinks(data);
            const slot = document.getElementById('hub-season'), html = current.hub();
            if (slot && html) {
              slot.innerHTML = html;
              slot.hidden = false;
            }
          })
          .catch(() => {}),
        new Promise(resolve => setTimeout(resolve, 3000)),
      ]),
      url: (season, comp) => current.url(season, comp),
      link: (season, html, cls, comp) => current.link(season, html, cls, comp),
    };
  }

  if (typeof module === 'object' && module.exports) module.exports = { createSeasonLinks };
})();
