/* Shared helper that renders a team logo (64px thumbnail from logos/64/) with a
   colored code badge fallback if the image fails to load.
   Defines one browser global, TeamLogos, built from constants.js (load it first).
   In Node only createTeamLogos is exported. */

(function () {
  'use strict';

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, c =>
      ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  }

  function createTeamLogos({ names, colorOf, onColorOf }) {
    const nameMap = names || {};

    function html(code, { size = 20 } = {}) {
      const c = escapeHtml(code);
      const name = escapeHtml(Object.prototype.hasOwnProperty.call(nameMap, code) ? nameMap[code] : code);
      return '<span class="team-logo-wrap" title="' + name + '">' +
        '<img class="team-logo" src="logos/64/' + c + '.png" width="' + size + '" height="' + size +
        '" alt="' + name + '" loading="lazy" onerror="this.parentNode.classList.add(\'no-logo\')">' +
        '<span class="team-badge" style="background:' + escapeHtml(colorOf(code)) + ';color:' + escapeHtml(onColorOf(code)) + '">' + c + '</span></span>';
    }

    return { html };
  }

  if (typeof window !== 'undefined' && typeof TEAM_NAMES !== 'undefined') {
    window.TeamLogos = createTeamLogos({ names: TEAM_NAMES, colorOf: getTeamColor, onColorOf: teamOnColor });
  }

  if (typeof module === 'object' && module.exports) module.exports = { createTeamLogos };
})();
