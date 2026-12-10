/* Shared one-hue shading for heat cells: the same purple at varying strength.
   Defines one browser global, HeatShade; also exported for Node. */

(function () {
  'use strict';

  function clamp01(t) {
    return t < 0 ? 0 : t > 1 ? 1 : t;
  }

  function style(t) {
    const a = clamp01(Number(t) || 0) * 0.6;
    return {
      background: 'rgba(168,85,247,' + a.toFixed(3) + ')',
      color: a > 0.3 ? '#fff' : 'var(--text-primary)',
    };
  }

  function scale(v, lo, hi) {
    if (v === null || v === undefined || Number.isNaN(Number(v))) return 0;
    return clamp01((v - lo) / (hi - lo));
  }

  const api = { style: style, scale: scale };
  if (typeof window !== 'undefined') window.HeatShade = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
