/* Big Moments: pure helpers (URL state, labels). No DOM. Browser global MomentsCore; also exported for Node. */
(function () {
  'use strict';

  const TABS = ['shots', 'leaders'];
  const PHASES = ['ALL', 'RS', 'PI', 'PO', 'FF'];
  const SORTS = ['clutch', 'all'];
  const PHASE_LABELS = {
    ALL: 'All phases', RS: 'Regular season', PI: 'Play-in', PO: 'Playoffs', FF: 'Final Four',
  };

  function parseState(search, seasons) {
    const p = new URLSearchParams(String(search || '').replace(/^\?/, ''));
    const tab = p.get('tab');
    const phase = p.get('phase');
    const sort = p.get('sort');
    const sRaw = p.get('season');
    const s = /^\d{4}$/.test(sRaw || '') ? parseInt(sRaw, 10) : null;
    return {
      tab: TABS.includes(tab) ? tab : 'shots',
      season: s !== null && (seasons || []).includes(s) ? s : 'all',
      phase: PHASES.includes(phase) ? phase : 'ALL',
      sort: SORTS.includes(sort) ? sort : 'clutch',
    };
  }

  function stateQuery(st) {
    return 'tab=' + st.tab + '&season=' + st.season + '&phase=' + st.phase + '&sort=' + st.sort;
  }

  function clockLabel(period, clock, approx) {
    const m = /^(\d+):(\d{2})$/.exec(String(clock));
    const c = m ? parseInt(m[1], 10) + ':' + m[2] : String(clock);
    return (approx ? '\u2248' : '') + (period > 4 ? 'OT' + (period - 4) : 'Q' + period) + ' ' + c;
  }

  function swingLabel(x) {
    return '+' + Math.max(1, Math.round(x)) + '%';
  }

  // Wins (Σ swing / 100) with one decimal and a sign.
  function wpaLabel(x) {
    const r = Math.round(x * 10) / 10;
    if (r === 0) return '0.0';
    return (r > 0 ? '+' : '-') + Math.abs(r).toFixed(1);
  }

  function shotLabel(m) {
    if (m.shot === 'FT') return m.ft > 1 ? 'Free throws ×' + m.ft : 'Free throw';
    return m.shot;
  }

  function phaseLabel(p) { return PHASE_LABELS[p] || p; }

  const api = { PHASES, parseState, stateQuery, clockLabel, swingLabel, wpaLabel, shotLabel, phaseLabel };
  if (typeof window !== 'undefined') window.MomentsCore = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
