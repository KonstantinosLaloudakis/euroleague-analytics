/* Shared scatter logos: team logos centered on the points of a Plotly scatter.
   Defines one browser global, ChartLogos; also exported for Node. */

(function () {
  'use strict';

  function dataSize(px, range, lengthPx) {
    if (!lengthPx) return 0;
    return px * Math.abs(range[1] - range[0]) / lengthPx;
  }

  function logoPx(widthPx) {
    return widthPx < 500 ? 18 : 24;
  }

  function images(codes, xs, ys, px, xaxis, yaxis) {
    const sx = dataSize(px, xaxis.range, xaxis._length);
    const sy = dataSize(px, yaxis.range, yaxis._length);
    return codes.map((code, i) => ({
      source: 'logos/64/' + code + '.png',
      xref: 'x', yref: 'y', x: xs[i], y: ys[i],
      sizex: sx, sizey: sy,
      xanchor: 'center', yanchor: 'middle',
      sizing: 'contain', layer: 'above',
    }));
  }

  function rangeKey(fl) {
    return [fl.xaxis.range, fl.yaxis.range, fl.xaxis._length, fl.yaxis._length].join('|');
  }

  function run(gd, retry) {
    const fl = gd._fullLayout;
    const tr = gd.data && gd.data[0];
    const o = gd._clOpts;
    if (!fl || !fl.xaxis || !fl.yaxis || !tr || !o) return Promise.resolve();
    const key = rangeKey(fl);
    const imgs = images(o.codes, tr.x, tr.y, logoPx(gd.offsetWidth), fl.xaxis, fl.yaxis);
    return Plotly.relayout(gd, { images: imgs }).then(() => {
      // Axis ranges can shift once the images are set; size once more to match.
      if (retry && gd._fullLayout && rangeKey(gd._fullLayout) !== key) return run(gd, false);
    });
  }

  function schedule(gd) {
    if (gd._clBusy) return;
    gd._clBusy = true;
    const done = () => { gd._clBusy = false; };
    let p;
    try { p = run(gd, true); } catch (e) { done(); return; }
    Promise.resolve(p).then(done, done);
  }

  function apply(gd, opts) {
    if (!gd || !gd._fullLayout) return;
    gd._clOpts = { codes: opts.codes };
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

  const api = { dataSize, logoPx, images, apply };
  if (typeof window !== 'undefined') window.ChartLogos = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
