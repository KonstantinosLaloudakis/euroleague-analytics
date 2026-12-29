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
    })).filter((image, i) => typeof TeamLogos === 'undefined' || TeamLogos.has(codes[i]));
  }

  // Range [min, max] widened by padLowPx / padHighPx pixels at each end of a
  // lengthPx-long axis, so the data fills the remaining pixels.
  function paddedRange(lo, hi, lengthPx, padLowPx, padHighPx) {
    const avail = lengthPx - padLowPx - padHighPx;
    const span = (hi - lo) || 1;
    if (!(avail > 0)) return [lo, hi];
    const unit = span / avail;
    return [lo - padLowPx * unit, hi + padHighPx * unit];
  }

  // Everything that depends on the chart width: logo size, caption offset,
  // and axis ranges that leave room for logos and corner captions.
  // reversedY: the y axis is drawn high-to-low, so range comes back reversed.
  function plan(o) {
    const px = logoPx(o.width);
    const rad = (px + 4) / 2;
    const shift = rad + 4;
    const pad = shift + o.capH + 4;
    const plotW = o.width - o.margin.l - o.margin.r;
    const plotH = o.height - o.margin.t - o.margin.b;
    const xrange = paddedRange(Math.min(...o.xs), Math.max(...o.xs), plotW, rad + 2, rad + 2);
    const yr = paddedRange(Math.min(...o.ys), Math.max(...o.ys), plotH, pad, pad);
    return { px, markerSize: px + 4, shift, xrange, yrange: o.reversedY ? [yr[1], yr[0]] : yr };
  }

  function run(gd) {
    const fl = gd._fullLayout;
    const tr = gd.data && gd.data[0];
    const o = gd._clOpts;
    if (!fl || !fl.xaxis || !fl.yaxis || !tr || !o) return Promise.resolve();
    const w = gd.offsetWidth;
    const b = o.build(w, gd.offsetHeight);
    const imgs = images(o.codes, tr.x, tr.y, logoPx(w),
      { range: b.xrange, _length: fl.xaxis._length },
      { range: b.yrange, _length: fl.yaxis._length });
    return Promise.resolve(Plotly.restyle(gd, { 'marker.size': b.markerSize }, [0]))
      .then(() => Plotly.relayout(gd, {
        annotations: b.annotations,
        'xaxis.autorange': false, 'xaxis.range': b.xrange,
        'yaxis.autorange': false, 'yaxis.range': b.yrange,
        images: imgs,
      }));
  }

  function schedule(gd) {
    if (gd._clBusy) { gd._clPending = true; return; }
    gd._clBusy = true;
    const done = () => {
      gd._clBusy = false;
      if (gd._clPending) { gd._clPending = false; schedule(gd); }
    };
    let p;
    try { p = run(gd); } catch (e) { done(); return; }
    Promise.resolve(p).then(done, done);
  }

  function apply(gd, opts) {
    if (!gd || !gd._fullLayout) return;
    gd._clOpts = { codes: opts.codes, build: opts.build };
    schedule(gd);
    if (gd._clObserver || typeof ResizeObserver === 'undefined') return;
    let last = gd.offsetWidth + 'x' + gd.offsetHeight, timer = null;
    gd._clObserver = new ResizeObserver(() => {
      const now = gd.offsetWidth + 'x' + gd.offsetHeight;
      if (now === last) return;
      last = now;
      clearTimeout(timer);
      timer = setTimeout(() => { if (gd._fullLayout) schedule(gd); }, 250);
    });
    gd._clObserver.observe(gd);
  }

  const api = { dataSize, logoPx, images, paddedRange, plan, apply };
  if (typeof window !== 'undefined') window.ChartLogos = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
