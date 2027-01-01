/* Shortcuts on a career page: a row of links under the hero, one per card.
   The cards load one by one. A link keeps its place, unseen, until its card is there and goes when there is no such card.
   While the page loads, a reader sent to a card stays on it whatever grows above it (cards, lines in the hero, the web font), until they
   do anything else.
   Defines one browser global, CareerJumps; also exported for Node. */
(function () {
  'use strict';

  const ROW = 'shortcuts';
  const CALM = 5000;   // ms after the last card: lines in the hero and the web font can still come
  // The cards in page order: element id, name on the link.
  const CARDS = [['pct-card', 'Percentiles'], ['projection-card', 'Projection'], ['impact-card', 'Impact'], ['twins-card', 'Twins'],
    ['trend-card', 'PIR trend'], ['seasons-card', 'Seasons'], ['eurocup-card', 'EuroCup'],
    ['moves-card', 'Moves'], ['highs-card', 'Career highs'],
    ['gc-log-card', 'Game log'], ['gc-splits-card', 'Splits'], ['clock-card', 'When he scores']];
  const BACK = `<p class="pj-back"><a href="#${ROW}">Back to shortcuts &uarr;</a></p>`;

  const rowHtml = () => `<nav class="pj-row" id="${ROW}" aria-label="Jump to a card">`
    + CARDS.map(([id, name]) => `<a class="pj-wait" id="to-${id}" href="#${id}">${name}</a>`).join('') + '</nav>';

  const there = el => !!el && !el.hidden && el.innerHTML.trim() !== '';

  /* After the row and the first cards are drawn. loads = [[promise, [card ids]], ...]: when a promise is done, so are its cards.
     Returns a promise for the moment every card is settled. */
  function start(doc, win, loads) {
    let live = true;     // until the page has settled; from then on the browser's own jumps are enough
    let target = null;   // the card the reader was sent to
    let held = null;     // where the last hold left the page: {y, height}
    let focus = false;   // sent there by the address: the keyboard goes too, as after a tap
    const known = hash => { const id = hash.slice(1); return id === ROW || CARDS.some(c => c[0] === id) ? id : null; };
    const hold = () => {
      const el = target && doc.getElementById(target);
      if (!el || !(target === ROW || there(el))) return;
      if (focus) { el.setAttribute('tabindex', '-1'); el.focus({ preventScroll: true }); focus = false; }
      el.scrollIntoView();
      held = { y: win.scrollY, height: doc.documentElement.scrollHeight };
    };
    const settle = ids => {
      for (const id of ids) {
        const link = doc.getElementById('to-' + id);
        if (!link) continue;
        if (there(doc.getElementById(id))) link.classList.remove('pj-wait'); else link.hidden = true;
      }
      hold();
    };
    const letGo = () => { target = null; held = null; focus = false; };
    const tap = e => {
      if (!live || e.ctrlKey || e.metaKey || e.shiftKey) return;   // the last three open another tab or window
      letGo();
      const a = e.target.closest('a[href^="#"]');
      if (!a) return;
      target = known(a.hash);
      if (a.hash === win.location.hash) hold();   // else on hashchange: before it, the browser would note the new place as the one to go Back to
    };
    // Find in page, a screen reader or a tap on the status bar scroll without any of the events below. A page of another height is still loading.
    const scrolled = () => { if (held && doc.documentElement.scrollHeight === held.height && Math.abs(win.scrollY - held.y) > 2) letGo(); };
    ['wheel', 'touchmove', 'keydown', 'pointerdown'].forEach(t => win.addEventListener(t, letGo, { passive: true }));
    win.addEventListener('scroll', scrolled, { passive: true });
    win.addEventListener('hashchange', () => { if (known(win.location.hash) === target) hold(); else letGo(); });   // else = Back: the browser puts the page where it was
    win.addEventListener('click', tap);
    const growth = win.ResizeObserver ? new win.ResizeObserver(hold) : null;
    if (growth) growth.observe(doc.getElementById('player-content'));
    const stop = () => { live = false; letGo(); if (growth) growth.disconnect(); };

    target = known(win.location.hash);
    focus = target !== null;
    const listed = new Set(loads.flatMap(l => l[1]));
    settle(CARDS.map(c => c[0]).filter(id => !listed.has(id)));
    return Promise.all(loads.map(([p, ids]) => Promise.resolve(p).catch(() => {}).then(() => settle(ids)))).then(() => { win.setTimeout(stop, CALM); });
  }

  const api = { CARDS, BACK, CALM, rowHtml, start };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else window.CareerJumps = api;
})();
