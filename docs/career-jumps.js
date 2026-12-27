/* Shortcuts on a career page: a row of links under the hero, one per card.
   The cards load one by one. A link keeps its place, unseen, until its card is there and goes when there is no such card.
   A reader sent to a card stays on it whatever grows above it (cards, lines in the hero, the web font), until they scroll.
   Defines one browser global, CareerJumps; also exported for Node. */
(function () {
  'use strict';

  const ROW = 'shortcuts';
  // The cards in page order: element id, name on the link.
  const CARDS = [['pct-card', 'Percentiles'], ['projection-card', 'Projection'], ['impact-card', 'Impact'], ['twins-card', 'Twins'],
    ['trend-card', 'PIR trend'], ['seasons-card', 'Seasons'], ['moves-card', 'Moves'], ['highs-card', 'Career highs'],
    ['gc-log-card', 'Game log'], ['gc-splits-card', 'Splits'], ['clock-card', 'When he scores']];
  const BACK = `<p class="pj-back"><a href="#${ROW}">Back to shortcuts &uarr;</a></p>`;

  const rowHtml = () => `<nav class="pj-row" id="${ROW}" aria-label="Jump to a card">`
    + CARDS.map(([id, name]) => `<a class="pj-wait" id="to-${id}" href="#${id}">${name}</a>`).join('') + '</nav>';

  const there = el => !!el && !el.hidden && el.innerHTML.trim() !== '';

  /* After the row and the first cards are drawn. loads = [[promise, [card ids]], ...]: when a promise is done, so are its cards.
     Returns a promise for the moment every card is settled. */
  function start(doc, win, loads) {
    let target = null;   // the card the reader was sent to
    let focus = false;   // sent there by the address: the keyboard goes too, as after a tap
    const known = hash => { const id = hash.slice(1); return id === ROW || CARDS.some(c => c[0] === id) ? id : null; };
    const hold = () => {
      const el = target && doc.getElementById(target);
      if (!el || !(target === ROW || there(el))) return;
      if (focus) { el.setAttribute('tabindex', '-1'); el.focus({ preventScroll: true }); focus = false; }
      el.scrollIntoView();
    };
    const settle = ids => {
      for (const id of ids) {
        const link = doc.getElementById('to-' + id);
        if (!link) continue;
        if (there(doc.getElementById(id))) link.classList.remove('pj-wait'); else link.hidden = true;
      }
      hold();
    };
    const letGo = () => { target = null; focus = false; };
    const follow = () => { target = known(win.location.hash); };
    const tap = e => { const a = e.target.closest('a[href^="#"]'); if (a) target = known(a.hash); };   // also a second tap, when the address stays
    ['wheel', 'touchmove', 'keydown', 'pointerdown'].forEach(t => win.addEventListener(t, letGo, { passive: true }));
    win.addEventListener('hashchange', follow);
    win.addEventListener('click', tap);
    if (win.ResizeObserver) new win.ResizeObserver(hold).observe(doc.getElementById('player-content'));

    follow();
    focus = target !== null;
    const listed = new Set(loads.flatMap(l => l[1]));
    settle(CARDS.map(c => c[0]).filter(id => !listed.has(id)));
    return Promise.all(loads.map(([p, ids]) => Promise.resolve(p).catch(() => {}).then(() => settle(ids))));
  }

  const api = { CARDS, BACK, rowHtml, start };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else window.CareerJumps = api;
})();
