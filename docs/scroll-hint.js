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
      const e = edges(sc.scrollLeft, sc.clientWidth, sc.scrollWidth);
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
      const lefts = stickyLefts(columnWidths(table), n);
      if (!lefts.length) return;
      const rows = table.querySelectorAll('thead tr, tbody tr, tfoot tr');
      Array.prototype.forEach.call(rows, tr => {
        let col = 0;
        Array.prototype.forEach.call(tr.cells, c => {
          const span = c.colSpan || 1;
          const end = col + span;
          if (end <= lefts.length) {
            c.classList.add('sticky-col');
            c.style.left = lefts[col] + 'px';
            c.classList.toggle('sticky-col-last', end === lefts.length);
          }
          col = end;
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

    new MutationObserver(schedule).observe(document.body, { childList: true, subtree: true });
    window.addEventListener('resize', schedule);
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

  const api = { edges, stickyLefts, refresh };
  if (typeof window !== 'undefined') window.ScrollHint = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
