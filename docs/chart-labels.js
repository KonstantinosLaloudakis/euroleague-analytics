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

  // Plotly adapter: filled in by the chart wiring task.
  function apply() {}

  const api = { place, notability, apply };
  if (typeof window !== 'undefined') window.ChartLabels = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
