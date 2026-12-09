/* Shared horizontal-scroll helper: edge-fade classes on scrolling containers and
   pinned (sticky) leading columns on tables. Defines one browser global, ScrollHint;
   also exported for Node. Markup contract: a scroller is `.scroll-x` or `.tab-bar`;
   a table inside it opts in to pinning with data-sticky-cols="N". */

(function () {
  'use strict';

  const TOLERANCE = 2;

  function edges(scrollLeft, clientWidth, scrollWidth) {
    const max = scrollWidth - clientWidth;
    if (max <= TOLERANCE) return { left: false, right: false };
    return { left: scrollLeft > TOLERANCE, right: scrollLeft < max - TOLERANCE };
  }

  function stickyLefts(widths, n) {
    const out = [];
    let x = 0;
    for (let i = 0; i < n && i < widths.length; i++) {
      out.push(x);
      x += widths[i];
    }
    return out;
  }

  // Which cells of a row to pin: a cell pins only when it lies entirely within the
  // first n columns; `last` marks the one ending exactly at column n.
  function pinPlan(colSpans, n) {
    let col = 0;
    return colSpans.map(span => {
      const start = col;
      const end = col + span;
      col = end;
      return { pin: end <= n, col: start, last: end === n };
    });
  }

  let rescan = null;

  function startBrowser() {
    const SELECTOR = '.scroll-x, .tab-bar';
    const seen = new WeakSet();       // scrollers already wired
    const observed = new WeakSet();   // elements already given to the ResizeObserver
    const tables = new WeakMap();     // scroller -> tables to remeasure
    let pending = false;

    const ro = typeof ResizeObserver !== 'undefined'
      ? new ResizeObserver(entries => {
        entries.forEach(en => {
          const el = en.target;
          if (!el.isConnected) { ro.unobserve(el); return; }
          const sc = el.matches && el.matches(SELECTOR) ? el : el.closest(SELECTOR);
          if (!sc) return;
          if (el.tagName === 'TABLE') applySticky(sc, el);
          update(sc);
        });
      })
      : null;

    function observe(el) {
      if (ro && !observed.has(el)) { observed.add(el); ro.observe(el); }
    }

    function update(sc) {
      const ox = getComputedStyle(sc).overflowX;
      const e = (ox === 'auto' || ox === 'scroll')
        ? edges(sc.scrollLeft, sc.clientWidth, sc.scrollWidth)
        : { left: false, right: false };
      sc.classList.toggle('can-scroll-left', e.left);
      sc.classList.toggle('can-scroll-right', e.right);
    }

    function columnWidths(table) {
      const row = table.querySelector('thead tr') || table.querySelector('tbody tr');
      if (!row) return [];
      const widths = [];
      Array.prototype.forEach.call(row.cells, c => {
        const span = c.colSpan || 1;
        const w = c.getBoundingClientRect().width / span;
        for (let i = 0; i < span; i++) widths.push(w);
      });
      return widths;
    }

    function applySticky(sc, table) {
      const n = parseInt(table.getAttribute('data-sticky-cols'), 10);
      if (!(n > 0)) return;
      sc.classList.add('has-sticky');
      const widths = columnWidths(table);
      const lefts = stickyLefts(widths, n);
      if (!lefts.length) return;
      const limit = lefts.length;
      const rows = table.querySelectorAll('thead tr, tbody tr, tfoot tr');
      Array.prototype.forEach.call(rows, tr => {
        const cells = tr.cells;
        const plan = pinPlan(Array.prototype.map.call(cells, c => c.colSpan || 1), limit);
        plan.forEach((p, i) => {
          if (!p.pin) return;
          const c = cells[i];
          c.classList.add('sticky-col');
          c.style.left = lefts[p.col] + 'px';
          c.classList.toggle('sticky-col-last', p.last);
        });
      });
    }

    function scan() {
      pending = false;
      Array.prototype.forEach.call(document.querySelectorAll(SELECTOR), sc => {
        if (!seen.has(sc)) {
          seen.add(sc);
          sc.addEventListener('scroll', () => update(sc), { passive: true });
          observe(sc);
        }
        const table = sc.querySelector('table');
        if (table) observe(table);
        Array.prototype.forEach.call(sc.querySelectorAll('table[data-sticky-cols]'), t => applySticky(sc, t));
        update(sc);
      });
    }

    function schedule() {
      if (pending) return;
      pending = true;
      requestAnimationFrame(scan);
    }

    // Only churn that can affect a scroller matters; when in doubt, schedule.
    function relevant(rec) {
      const t = rec.target;
      if (!t || t.nodeType !== 1) return true;
      if (t.closest && t.closest('.js-plotly-plot, #site-nav')) return false;
      if (t.closest && t.closest(SELECTOR)) return true;
      if (t.matches && t.matches(SELECTOR)) return true;
      if (t.querySelector && t.querySelector(SELECTOR)) return true;
      return Array.prototype.some.call(rec.addedNodes, n =>
        n.nodeType === 1 && ((n.matches && n.matches(SELECTOR)) || (n.querySelector && n.querySelector(SELECTOR))));
    }
    new MutationObserver(recs => { if (recs.some(relevant)) schedule(); })
      .observe(document.body, { childList: true, subtree: true });
    window.addEventListener('resize', schedule);
    if (document.fonts) {
      document.fonts.ready.then(schedule);
      if (document.fonts.addEventListener) document.fonts.addEventListener('loadingdone', schedule);
    }
    rescan = scan;
    scan();
  }

  function refresh() {
    if (rescan) rescan();
  }

  if (typeof document !== 'undefined') {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', startBrowser);
    else startBrowser();
  }

  const api = { edges, stickyLefts, pinPlan, refresh };
  if (typeof window !== 'undefined') window.ScrollHint = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
