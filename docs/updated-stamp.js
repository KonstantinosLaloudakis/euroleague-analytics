// One shared "last updated" line for every data page.
// Reads data/current/updated.json and fills #last-updated in the page header.
(function () {
  'use strict';

  function format(info) {
    const raw = info && info.updated;
    if (!raw) return '';
    const d = new Date(raw);
    if (Number.isNaN(d.getTime())) return '';
    const date = d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
    const time = d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', hour12: false, timeZone: 'UTC' });
    const round = Number(info.round);
    const prefix = round > 0 ? 'Round ' + round + ' · ' : '';
    return prefix + 'Updated ' + date + ', ' + time + ' UTC';
  }

  function show() {
    const el = document.getElementById('last-updated');
    if (!el) return Promise.resolve();
    return fetch('data/current/updated.json')
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (info) {
        const text = format(info);
        if (!text) return;
        el.textContent = text;
        el.hidden = false;
      })
      .catch(function () {});
  }

  const api = { format: format, show: show };
  if (typeof window !== 'undefined') {
    window.UpdatedStamp = api;
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', show);
    else show();
  }
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
