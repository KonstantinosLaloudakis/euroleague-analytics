/* Season Hub: the list of every page under the content, from the menu's own groups (nav.js, loaded before it).
   No browser globals. */

(function () {
  'use strict';

  const esc = s => String(s).replace(/[&<>"']/g, c =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

  function groupsHtml(groups, here) {
    return groups.map(g => '<div class="hub-pages-group"><h3>' + esc(g.label) + '</h3><ul>'
      + g.links.filter(l => l.href !== here).map(l => '<li><a href="' + esc(l.href) + '"><span class="hub-pages-name">' + esc(l.text)
        + '</span> <span class="hub-pages-desc">' + esc(l.desc) + '</span></a></li>').join('')
      + '</ul></div>').join('');
  }

  if (typeof document !== 'undefined') {
    const el = document.getElementById('hub-pages');
    if (el && window.SiteNav) el.innerHTML = groupsHtml(window.SiteNav.groups, 'index.html');
  }
  if (typeof module === 'object' && module.exports) module.exports = { groupsHtml };
})();
