'use strict';

/* Page pieces shared by the Clubs and Seasons pages (styles: club-ui.css): elements, links, tables, finish marks, the story list, tiles,
   award winners, the back and previous/next row, tabs. Needs ClubsCore,
   PlayerNames and TeamLogos. One browser global, ClubUI. */
(function () {
  const C = ClubsCore;
  const $ = id => document.getElementById(id);
  const esc = s => PlayerNames.escape(s);
  const teamName = t => TEAM_NAMES[t] || t;
  const logo = (t, size) => TeamLogos.html(t, { size: size || 22 });
  const card = (id, title, body) => '<section class="cl-card" aria-labelledby="' + id + '"><h2 id="' + id + '">' + title + '</h2>' + body + '</section>';
  const cellLink = (href, label) => '<a class="cl-link" href="' + esc(href) + '">' + label + '</a>';

  /* head = [label, left-aligned?]; the first `sticky` columns stay in place when the table scrolls sideways. */
  const table = (head, body, cls, sticky) => '<div class="scroll-x"><table class="cl-table' + (cls ? ' ' + cls : '') + '" data-sticky-cols="' + (sticky || 1) + '"><thead><tr>'
    + head.map(([label, left]) => '<th scope="col"' + (left ? ' class="l"' : '') + '>' + label + '</th>').join('')
    + '</tr></thead><tbody>' + body + '</tbody></table></div>';

  /* ── Finish marks: one shape per finish, the same wherever a finish is shown ── */

  const SHAPES = {   // drawn around 0,0 in a 14 x 14 box
    star: '<path d="M0.00 -6.20L1.70 -1.95L6.28 -1.64L2.76 1.30L3.88 5.74L0.00 3.30L-3.88 5.74L-2.76 1.30L-6.28 -1.64L-1.70 -1.95Z" fill="var(--accent-gold)"/>',
    diamond: '<path d="M0-6 6 0 0 6-6 0Z" fill="var(--text-primary)"/>',
    dot: '<circle r="4.5" fill="var(--text-primary)"/>',
    ring: '<circle r="3.8" fill="none" stroke="var(--text-secondary)" stroke-width="1.8"/>',
    dash: '<path d="M-5 0H5" stroke="var(--text-secondary)" stroke-width="2.4"/>',
    cross: '<path d="M-4-4 4 4M4-4-4 4" stroke="var(--text-red)" stroke-width="2.2"/>',
  };
  const markSvg = finish => (C.mark(finish) ? '<svg class="cl-mark" viewBox="-7 -7 14 14" aria-hidden="true">' + SHAPES[C.mark(finish)] + '</svg>' : '');
  function finishHtml(row) {
    return '<span class="cl-finish' + (row.finish === 'title' ? ' cl-champ' : row.finish === 'expelled' ? ' long' : '') + '">' + markSvg(row.finish)
      + esc(C.finishText(row.finish, row.reached, row.season, row.comp)) + '</span>';
  }

  /* facts = [{kind, text}], text with tokens; deps as for ClubsCore.storyHtml. */
  const storyList = (facts, deps) => '<ol class="cl-story">' + facts.map(s => '<li>' + (markSvg(s.kind) || '<i></i>') + C.storyHtml(s.text, deps) + '</li>').join('') + '</ol>';

  /* ── Award winners ── */

  /* A winner of Honours.club/season: a link to the career or coach page, plain text without a code; "one source" in words.
     playerLink(w) = the page's link to a career, so that this file needs no player list. */
  function winnerHtml(w, playerLink) {
    const name = w.code === null ? esc(w.name)
      : w.coach ? cellLink('coaches.html?code=' + encodeURIComponent(w.code), esc(w.name)) : playerLink(w);
    return name + (w.one ? ' <small class="cl-one">one source</small>' : '');
  }
  const oneSourceNote = winners => (winners.some(w => w.one)
    ? '<p class="cl-note">&ldquo;One source&rdquo;: only Wikipedia&rsquo;s list names this winner; we found no second source for it.</p>' : '');

  /* Focus for a table row that a button has just added: on its link, else on the row itself (style: club-ui.css). */
  function focusRow(row) {
    if (!row) return;
    const link = row.querySelector('a');
    if (!link) row.setAttribute('tabindex', '-1');
    (link || row).focus();
  }

  /* ── Tiles and the rating ── */

  /* tiles = [{value, label, small, words}]: value = ready HTML; words = it is text, not a number. */
  function tilesHtml(tiles) {
    return '<div class="cl-tiles' + (tiles.length < 4 ? ' few' : '') + '" style="--n:' + tiles.length + '">' + tiles.map(t => '<div class="cl-tile"><b'
      + (t.words ? ' class="words"' : '') + '>' + t.value + '</b><span>' + t.label + '</span>' + (t.small ? '<small>' + t.small + '</small>' : '') + '</div>').join('') + '</div>';
  }

  const RATING_NOTE = 'Rating = points a game better (+) or worse (−) than an average team of that season, adjusted for opponents and home court. '
    + '<a href="about.html#clubs">How it works</a>';

  /* ── Back link, previous and next season ── */

  const topRow = (back, label, button) => '<div class="cl-top"><a class="cl-back" href="' + esc(back) + '">&larr; ' + esc(label) + '</a>' + (button || '') + '</div>';

  /* prev, next = start years or null; href(season) = its address. */
  function steps(prev, next, href) {
    const step = (s, label, text) => (s == null ? '' : '<a class="cl-btn" href="' + esc(href(s)) + '" aria-label="' + label + ' ' + esc(C.season(s)) + '">' + text + '</a>');
    return '<div class="cl-steps">' + step(prev, 'Previous season', prev == null ? '' : '‹ ' + esc(C.season(prev)))
      + step(next, 'Next season', next == null ? '' : esc(C.season(next)) + ' ›') + '</div>';
  }

  /* ── Tabs: one panel, filled with the selected tab's content ── */

  /* list = [[key, label]]; a tab's id is prefix + key. */
  const tabs = (panel, prefix, list, name) => '<div class="cl-tabs" id="' + panel + '-tabs" role="tablist" aria-label="' + name + '">'
    + list.map(([k, label]) => '<button type="button" class="cl-tab" role="tab" id="' + prefix + k + '" data-key="' + k + '" aria-controls="' + panel + '">' + label + '</button>').join('')
    + '</div><div id="' + panel + '" role="tabpanel"></div>';

  /* After tabs() is in the document: opens the tab `open`, or the first one; arrows move along the tabs. render(key) = the panel's content. */
  function bindTabs(panel, prefix, keys, render, open) {
    const bar = $(panel + '-tabs');
    if (!bar) return;
    let key = keys.includes(open) ? open : keys[0];
    const show = k => {
      key = k;
      keys.forEach(x => {
        const b = $(prefix + x);
        b.setAttribute('aria-selected', String(x === key));
        b.tabIndex = x === key ? 0 : -1;
      });
      $(panel).setAttribute('aria-labelledby', prefix + key);
      $(panel).innerHTML = render(key);
    };
    bar.addEventListener('click', e => {
      const b = e.target.closest('.cl-tab');
      if (b) show(b.dataset.key);
    });
    bar.addEventListener('keydown', e => {
      if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
      e.preventDefault();
      show(keys[(keys.indexOf(key) + (e.key === 'ArrowRight' ? 1 : keys.length - 1)) % keys.length]);
      $(prefix + key).focus();
    });
    show(key);
  }

  window.ClubUI = { $, esc, teamName, logo, card, cellLink, table, markSvg, finishHtml, SHAPES, storyList, winnerHtml, oneSourceNote, tilesHtml, RATING_NOTE, topRow, steps, tabs, bindTabs, focusRow };
})();
