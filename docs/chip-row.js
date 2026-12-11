// Phone team pickers: centre the selected chip along its scrolling row.
// Sets the row's scrollLeft only (clamped to the scrollable range), so the page never moves vertically
// and the last chip is not pulled back by scroll-snap.
(function () {
  function centreTarget(row, chip) {
    const max = Math.max(0, row.scrollWidth - row.clientWidth);
    const rowRect = row.getBoundingClientRect();
    const r = chip.getBoundingClientRect();
    const target = row.scrollLeft + (r.left + r.width / 2) - (rowRect.left + row.clientWidth / 2);
    return Math.min(max, Math.max(0, target));
  }

  function centreChip(chip, opts) {
    if (!chip || !chip.parentElement) return;
    const row = chip.parentElement;
    const left = centreTarget(row, chip);
    if (opts && opts.smooth && typeof row.scrollTo === 'function') row.scrollTo({ left, behavior: 'smooth' });
    else row.scrollLeft = left;
  }

  // Only on phones, where the picker is a one-line scrolling row.
  // Chip widths can still shift while logos/fonts load, so re-centre (instantly) as each pending image
  // arrives, but only until the user touches the row: a manual swipe always wins.
  function centreChipOnPhone(chip) {
    if (!chip || !window.matchMedia('(max-width: 640px)').matches) return;
    centreChip(chip, { smooth: true });
    const row = chip.parentElement;
    if (!row) return;
    if (row._chipRowStop) row._chipRowStop();   // a newer selection supersedes the previous one
    let active = true;
    const events = ['pointerdown', 'touchstart', 'wheel', 'keydown'];
    const imgs = [];
    const onImg = () => { if (active && chip.classList.contains('selected')) centreChip(chip); };
    function stop() {
      active = false;
      events.forEach(e => row.removeEventListener(e, stop));
      imgs.forEach(i => i.removeEventListener('load', onImg));
      row._chipRowStop = null;
    }
    row._chipRowStop = stop;
    events.forEach(e => row.addEventListener(e, stop, { passive: true }));
    row.querySelectorAll('img').forEach(img => {
      if (img.complete) return;
      imgs.push(img);
      img.addEventListener('load', onImg, { once: true });
    });
    if (!imgs.length) stop();
  }

  const api = { centreTarget, centreChip, centreChipOnPhone };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else window.ChipRow = api;
})();
