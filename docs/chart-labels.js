/* Shared scatter label placement: greedy, collision-free labels for dots.
   Defines one browser global, ChartLabels; also exported for Node. */

(function () {
  'use strict';

  function overlaps(a, b) {
    return a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1;
  }

  function candidate(d, pos, r, gap) {
    let x = d.px, y = d.py;
    if (pos === 'top') y = d.py - r - gap - d.h / 2;
    else if (pos === 'bottom') y = d.py + r + gap + d.h / 2;
    else if (pos === 'right') x = d.px + r + gap + d.w / 2;
    else x = d.px - r - gap - d.w / 2;
    return { x, y, rect: { x0: x - d.w / 2, x1: x + d.w / 2, y0: y - d.h / 2, y1: y + d.h / 2 } };
  }

  function place(dots, box, opts) {
    const o = opts || {};
    const r = o.r || 0, gap = o.gap || 0, obstacles = o.obstacles || [];
    const order = dots.map((_, i) => i)
      .sort((a, b) => (dots[b].priority - dots[a].priority) || (a - b));
    const squares = dots.map(d => ({ x0: d.px - r, x1: d.px + r, y0: d.py - r, y1: d.py + r }));
    const placed = [];
    const out = [];
    for (const i of order) {
      for (const pos of ['top', 'bottom', 'right', 'left']) {
        const c = candidate(dots[i], pos, r, gap);
        const q = c.rect;
        if (q.x0 < box.x0 || q.x1 > box.x1 || q.y0 < box.y0 || q.y1 > box.y1) continue;
        if (placed.some(p => overlaps(q, p))) continue;
        if (obstacles.some(p => overlaps(q, p))) continue;
        if (squares.some((s, j) => j !== i && overlaps(q, s))) continue;
        placed.push(q);
        out.push({ i, x: c.x, y: c.y, pos });
        break;
      }
    }
    return out;
  }

  function notability(xs, ys) {
    const mid = a => (Math.min.apply(null, a) + Math.max.apply(null, a)) / 2;
    const rng = a => Math.max.apply(null, a) - Math.min.apply(null, a);
    const cx = mid(xs), cy = mid(ys), rx = rng(xs), ry = rng(ys);
    return xs.map((x, k) => {
      const dx = rx ? (x - cx) / rx : 0;
      const dy = ry ? (ys[k] - cy) / ry : 0;
      return Math.sqrt(dx * dx + dy * dy);
    });
  }

  // ── Plotly adapter ──────────────────────────────────────────────────────
  const GAP = 2;

  let _ctx = null;
  function measure(text, font) {
    if (!_ctx) _ctx = document.createElement('canvas').getContext('2d');
    _ctx.font = font.size + 'px ' + font.family;
    return _ctx.measureText(text).width + 2;
  }

  function labelAnnotation(pt, x, y, text, font, r) {
    const a = { xref: 'x', yref: 'y', x, y, text, showarrow: false, font,
      borderpad: 0, captureevents: false, xanchor: 'center', yanchor: 'middle' };
    // Plotly's yshift is positive UP.
    if (pt.pos === 'top') { a.yanchor = 'bottom'; a.yshift = r + GAP; }
    else if (pt.pos === 'bottom') { a.yanchor = 'top'; a.yshift = -(r + GAP); }
    else if (pt.pos === 'right') { a.xanchor = 'left'; a.xshift = r + GAP; }
    else { a.xanchor = 'right'; a.xshift = -(r + GAP); }
    return a;
  }

  function run(gd, o) {
    const fl = gd._fullLayout;
    const tr = gd.data && gd.data[0];
    if (!fl || !fl.xaxis || !fl.yaxis || !tr) return Promise.resolve();
    const xa = fl.xaxis, ya = fl.yaxis;
    const base = gd._clBase;
    const w = gd.offsetWidth;
    const texts = typeof o.texts === 'function' ? o.texts(w) : o.texts;
    const r = ((tr.marker && tr.marker.size) || 10) / 2;
    const pri = api.notability(tr.x, tr.y);
    const dots = tr.x.map((xv, i) => ({
      px: xa._offset + xa.l2p(xv),
      py: ya._offset + ya.l2p(tr.y[i]),
      w: measure(texts[i], o.font),
      h: o.font.size * 1.25,
      priority: pri[i],
    }));
    const box = { x0: xa._offset, y0: ya._offset,
      x1: xa._offset + xa._length, y1: ya._offset + ya._length };
    const origin = gd.getBoundingClientRect();
    const obstacles = [];
    gd.querySelectorAll('.annotation').forEach(el => {
      if (Number(el.getAttribute('data-index')) >= base.length) return;
      const b = el.getBoundingClientRect();
      obstacles.push({ x0: b.left - origin.left, y0: b.top - origin.top,
        x1: b.right - origin.left, y1: b.bottom - origin.top });
    });
    const placed = api.place(dots, box, { r, gap: GAP, obstacles });
    const labels = placed.map(p => labelAnnotation(p, tr.x[p.i], tr.y[p.i], texts[p.i], o.font, r));
    return Plotly.relayout(gd, { annotations: base.concat(labels) });
  }

  function schedule(gd) {
    if (gd._clBusy) return;
    gd._clBusy = true;
    const done = () => { gd._clBusy = false; };
    Promise.resolve(run(gd, gd._clOpts)).then(done, done);
  }

  function apply(gd, opts) {
    if (!gd || !gd._fullLayout) return;
    gd._clOpts = { texts: opts.texts, font: opts.font };
    // Only the first call remembers the page's own annotations.
    if (!gd._clBase) gd._clBase = (gd.layout && gd.layout.annotations || []).slice();
    schedule(gd);
    if (gd._clObserver || typeof ResizeObserver === 'undefined') return;
    let last = gd.offsetWidth + 'x' + gd.offsetHeight, timer = null;
    gd._clObserver = new ResizeObserver(() => {
      const now = gd.offsetWidth + 'x' + gd.offsetHeight;
      if (now === last) return;
      last = now;
      clearTimeout(timer);
      timer = setTimeout(() => { if (gd._fullLayout) schedule(gd); }, 150);
    });
    gd._clObserver.observe(gd);
  }

  const api = { place, notability, apply };
  if (typeof window !== 'undefined') window.ChartLabels = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
