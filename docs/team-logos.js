/* Shared helper that renders a team logo (64px thumbnail from logos/64/) with a
   colored code badge fallback if the image fails to load.
   Defines one browser global, TeamLogos, built from constants.js (load it first).
   In Node only createTeamLogos is exported. */

(function () {
  'use strict';

  const NO_LOGO = ['UKS', 'IRA', 'LEV', 'LUL', 'RAA', 'ANB', 'DHE', 'GKI', 'PBR', 'FCP', 'SMR'];   // no image to ask for: the badge with the code

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, c =>
      ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  }

  function createTeamLogos({ names, colorOf, onColorOf }) {
    const nameMap = names || {};

    const has = code => NO_LOGO.indexOf(code) < 0;   // is there an image file to ask for?

    /* decorative: for a logo beside the club's written name, so that the name is not read twice. */
    function html(code, { size = 20, decorative = false } = {}) {
      const c = escapeHtml(code);
      const name = escapeHtml(Object.prototype.hasOwnProperty.call(nameMap, code) ? nameMap[code] : code);
      const bare = !has(code);
      return '<span class="team-logo-wrap' + (bare ? ' no-logo' : '') + '" ' + (decorative ? 'aria-hidden="true"' : 'title="' + name + '"') + '>' +
        (bare ? '' : '<img class="team-logo" src="logos/64/' + c + '.png" width="' + size + '" height="' + size +
        '" alt="' + (decorative ? '' : name) + '" loading="lazy" onerror="this.parentNode.classList.add(\'no-logo\')">') +
        '<span class="team-badge" style="background:' + escapeHtml(colorOf(code)) + ';color:' + escapeHtml(onColorOf(code)) + '">' + c + '</span></span>';
    }

    /* The club's name on wide screens; on phones its code, which reads out as the name. */
    function name(code) {
      const c = escapeHtml(code);
      const n = escapeHtml(Object.prototype.hasOwnProperty.call(nameMap, code) ? nameMap[code] : code);
      return '<span class="team-name-full">' + n + '</span>' +
        '<abbr class="team-name-code" title="' + n + '" aria-label="' + n + '">' + c + '</abbr>';
    }

    return { html, name, has };
  }

  if (typeof window !== 'undefined' && typeof TEAM_NAMES !== 'undefined') {
    window.TeamLogos = createTeamLogos({ names: TEAM_NAMES, colorOf: getTeamColor, onColorOf: teamOnColor });
  }

  if (typeof module === 'object' && module.exports) module.exports = { createTeamLogos };
})();
