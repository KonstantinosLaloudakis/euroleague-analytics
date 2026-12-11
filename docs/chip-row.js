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
  // Chip widths can still change while logos load, so re-centre (instantly) as each pending image arrives,
  // as long as the chip is still the selected one.
  function centreChipOnPhone(chip) {
    if (!chip || !window.matchMedia('(max-width: 640px)').matches) return;
    centreChip(chip, { smooth: true });
    const row = chip.parentElement;
    if (!row) return;
    row.querySelectorAll('img').forEach(img => {
      if (img.complete) return;
      img.addEventListener('load', () => {
        if (chip.classList.contains('selected')) centreChip(chip);
      }, { once: true });
    });
  }

  const api = { centreTarget, centreChip, centreChipOnPhone };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else window.ChipRow = api;
})();
