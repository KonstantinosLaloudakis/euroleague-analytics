/* Shared error box: one markup and one click handler for every page.
   Defines one browser global, ErrorState; also exported for Node. */

(function () {
  'use strict';

  const ACTIONS = ['reload', 'search'];

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function actionHtml(a) {
    if (!a) return '';
    if (a.action !== undefined) {
      if (ACTIONS.indexOf(a.action) < 0) return '';
      return '<button type="button" data-error-action="' + a.action + '">' + esc(a.label) + '</button>';
    }
    if (a.href === undefined || a.href === null) return '';
    return '<a href="' + esc(a.href) + '">' + esc(a.label) + '</a>';
  }

  function html(o) {
    const actions = (o.actions || []).map(actionHtml).filter(Boolean).join('');
    return '<div class="error-state" role="alert"><h2>' + esc(o.title) + '</h2><p>' + esc(o.text) + '</p>'
      + (actions ? '<div class="error-state-actions">' + actions + '</div>' : '') + '</div>';
  }

  function loadFailed() {
    return html({
      title: "Couldn't load the data",
      text: 'Try reloading. If it keeps happening, the site may be mid-update.',
      actions: [{ label: 'Reload', action: 'reload' }],
    });
  }

  if (typeof document !== 'undefined') {
    document.addEventListener('click', e => {
      const btn = e.target && e.target.closest && e.target.closest('[data-error-action]');
      if (!btn) return;
      const act = btn.getAttribute('data-error-action');
      if (act === 'reload') window.location.reload();
      else if (act === 'search') { if (window.SiteNav) window.SiteNav.openSearch(); }
    });
  }

  const api = { html, loadFailed };
  if (typeof window !== 'undefined') window.ErrorState = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
