/* Pictures to save and post: a 1200x1350 canvas image of a finding (page name, title, sentence, charts or rows, note,
   footer), and what the images of the site share: logos on a light tile, the download and its button.
   Defines one browser global, ShareCard; also exported for Node. Needs constants.js and team-logos.js in the browser. */

(function () {
  'use strict';

  const W = 1200, H = 1350, M = 60, INNER = W - 2 * M;
  const BG = '#0f1117', TRACK = '#252630', TEXT = '#f0f0f5', MUTED = '#9ca3af', BORDER = '#2d2e3a', TILE = '#f0f0f5';
  const ACCENT = '#a855f7', LIGHT = '#c084fc';
  const TITLE = '"Outfit", "Inter", sans-serif', BODY = '"Inter", sans-serif';
  const FONTS = ['800 64px Outfit', '700 26px Outfit', '400 32px Inter', '600 24px Inter'];
  const SITE = 'EuroLeague Analytics';
  const SITE_URL = 'konstantinoslaloudakis.github.io/euroleague-analytics';
  const LABEL = 'Download image', FAILED = "Couldn't create image";
  const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
    'November', 'December'];

  const RULE = H - 100;            // the line above the footer
  const HEAD = 44;                 // the label above a chart or a group of rows
  const ROW_MAX = 96, ONE_COLUMN = 12, GUTTER = 40, TEXT_SHARE = 0.6;
  /* A row of one column or of two: font sizes, where its bar or dot sits (from the column's left) and how wide it is. */
  const ONE = { width: INNER, label: 28, sub: 22, text: 28, mark: 340, span: 520, dot: 10 };
  const TWO = { width: (INNER - GUTTER) / 2, label: 21, sub: 16, text: 20, mark: 225, span: 175, dot: 7 };

  // ---------- Words ----------

  /* The text in lines no wider than asked; a word wider than that has a line of its own. */
  function wrap(measure, text, width) {
    const lines = [];
    let line = '';
    for (const word of String(text).split(' ').filter(Boolean)) {
      const longer = line ? line + ' ' + word : word;
      if (line && measure(longer) > width) { lines.push(line); line = word; } else line = longer;
    }
    if (line) lines.push(line);
    return lines;
  }

  const dateOf = updated => {
    const d = new Date(updated || NaN);
    return Number.isNaN(d.getTime()) ? null : d;
  };

  function sourceText(fiba, updated) {
    const d = dateOf(updated);
    return 'Data: euroleague.net' + (fiba ? ' and FIBA' : '') +
      (d ? ', ' + d.getUTCDate() + ' ' + MONTHS[d.getUTCMonth()] + ' ' + d.getUTCFullYear() : '');
  }

  /* When the data was last updated; null when that is not known. */
  function updatedDay() {
    return Promise.resolve()
      .then(() => fetch('data/current/updated.json'))
      .then(r => (r.ok ? r.json() : null))
      .then(info => (info && dateOf(info.updated) ? info.updated : null))
      .catch(() => null);
  }

  function fileName(...parts) {
    const clean = s => String(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
      .replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
    return (parts.map(clean).filter(Boolean).join('-') || 'image') + '.png';
  }

  // ---------- Drawing ----------

  function roundRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  function write(ctx, text, x, y, font, color, { align = 'left', baseline = 'alphabetic', width } = {}) {
    ctx.font = font; ctx.fillStyle = color; ctx.textAlign = align; ctx.textBaseline = baseline;
    if (width === undefined) ctx.fillText(text, x, y); else ctx.fillText(text, x, y, width);
  }

  function lines(ctx, text, font, width) {
    ctx.font = font;
    return wrap(s => ctx.measureText(s).width, text, width);
  }

  // Loads logos/{CODE}.png for a canvas; resolves null when missing.
  function loadLogo(code) {
    return new Promise(resolve => {
      if (window.TeamLogos && !window.TeamLogos.has(code)) return resolve(null);
      const img = new Image();
      img.onload = () => resolve(img);
      img.onerror = () => resolve(null);
      img.src = 'logos/' + encodeURIComponent(code) + '.png';
    });
  }

  /* A square of `size`: the logo on a light tile, as some logos are nearly black; without one the badge with the code. */
  function drawLogo(ctx, img, code, x, y, size) {
    const known = typeof getTeamColor === 'function';   // constants.js
    ctx.save();
    ctx.fillStyle = img ? TILE : known ? getTeamColor(code) : '#6b7280';
    roundRect(ctx, x, y, size, size, size * 0.16);
    ctx.fill();
    if (img) {
      const room = size * 0.86, scale = Math.min(room / img.width, room / img.height);
      const w = img.width * scale, h = img.height * scale;
      ctx.drawImage(img, x + (size - w) / 2, y + (size - h) / 2, w, h);
    } else {
      write(ctx, code, x + size / 2, y + size / 2, '700 ' + Math.round(size * 0.32) + 'px ' + TITLE,
        known ? teamOnColor(code) : '#ffffff', { align: 'center', baseline: 'middle', width: size * 0.9 });
    }
    ctx.restore();
  }

  /* The site's fonts come in subsets: `text` = what will be written, so that the ones it needs are loaded. */
  async function loadFonts(text) {
    if (typeof document === 'undefined' || !document.fonts) return;
    try { await Promise.all(FONTS.map(f => document.fonts.load(f, text))); } catch (e) { /* draw with fallbacks */ }
  }

  function footer(ctx, fiba, updated) {
    ctx.fillStyle = BORDER; ctx.fillRect(M, RULE, INNER, 2);
    write(ctx, SITE, M, H - 56, '700 26px ' + TITLE, TEXT);
    write(ctx, SITE_URL, W - M, H - 56, '400 22px ' + BODY, MUTED, { align: 'right' });
    write(ctx, sourceText(fiba, updated), M, H - 20, '400 20px ' + BODY, MUTED);
  }

  /* Page name, title and sentence from the top down; returns where they end. */
  function heading(ctx, card) {
    write(ctx, String(card.page).toUpperCase(), M, 80, '600 24px ' + BODY, ACCENT, { width: INNER });

    let size = 64, title;
    const font = () => '800 ' + size + 'px ' + TITLE;
    for (;;) {
      title = lines(ctx, card.title, font(), INNER);
      if (title.length <= 2 || size <= 44) break;
      size -= 2;
    }
    let y = 96 + size;
    title.forEach((line, i) => {
      if (i) y += Math.round(size * 1.12);
      write(ctx, line, M, y, font(), TEXT, { width: INNER });
    });

    y += 72;
    const sentence = '400 32px ' + BODY;
    lines(ctx, card.text, sentence, INNER).forEach((line, i) => {
      if (i) y += 46;
      write(ctx, line, M, y, sentence, TEXT, { width: INNER });
    });
    return y + 34;
  }

  /* The note above the footer, by its real number of lines; returns where the room above it ends. */
  function noteAbove(ctx, note) {
    const font = '400 22px ' + BODY;
    const said = note ? lines(ctx, note, font, INNER) : [];
    const first = RULE - 24 - 30 * (said.length - 1);
    said.forEach((line, i) => write(ctx, line, M, first + 30 * i, font, MUTED, { width: INNER }));
    return said.length ? first - 36 : RULE - 20;
  }

  const groupLabel = (ctx, label, y) => write(ctx, label, M, y + 28, '600 24px ' + BODY, MUTED, { width: INNER });

  const loadImage = src => new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error('chart image'));
    img.src = src;
  });

  /* The page's charts, one above the other, each drawn at half its size in the picture and scaled up by 2. */
  async function drawPlots(ctx, plots, top, bottom, plotly) {
    const each = Math.floor((bottom - top) / plots.length);
    const boxes = plots.map((plot, i) => {
      const y = top + i * each, head = plot.label ? HEAD : 0;
      return { plot, y, head, height: Math.floor((each - head - 10) / 2) };
    });
    const images = await Promise.all(boxes.map(async ({ plot, height }) => {
      const width = INNER / 2;
      const { data, layout } = plot.spec(width, height);
      const figure = { data, layout: Object.assign({}, layout, { width, height, paper_bgcolor: BG, plot_bgcolor: BG }) };
      return loadImage(await plotly.toImage(figure, { format: 'png', width, height, scale: 2 }));
    }));
    boxes.forEach(({ plot, y, head, height }, i) => {
      if (plot.label) groupLabel(ctx, plot.label, y);
      ctx.drawImage(images[i], M, y + head, INNER, height * 2);
    });
  }

  const has = v => v !== null && v !== undefined;

  function drawRow(ctx, row, x, y, height, col, marks) {
    const mid = y + height / 2, fit = (size, share) => Math.min(size, Math.floor(height * share));
    const textFont = '600 ' + fit(col.text, 0.55) + 'px ' + BODY;
    ctx.font = textFont;
    // without a bar or a dot the text has at most this much of the row, and the label what is left
    const textWidth = marks ? col.width - col.mark - col.span - 8 : col.width * TEXT_SHARE;
    const labelWidth = marks ? col.mark - 20 : col.width - Math.min(ctx.measureText(row.text).width, textWidth) - 24;
    const size = fit(col.label, 0.55), labelFont = '400 ' + size + 'px ' + BODY;
    const put = (text, at) => write(ctx, text, x, at, labelFont, TEXT, { baseline: 'middle', width: labelWidth });
    // a long label takes two lines where there is no second line of its own and the row is high enough
    const said = !row.sub && height >= 2.4 * size ? lines(ctx, row.label, labelFont, labelWidth) : [row.label];
    if (said.length > 1) {
      put(said[0], mid - size * 0.6);
      put(said.slice(1).join(' '), mid + size * 0.6);
    } else put(row.label, row.sub ? mid - height * 0.17 : mid);
    if (row.sub) {
      write(ctx, row.sub, x, mid + height * 0.26, '400 ' + fit(col.sub, 0.36) + 'px ' + BODY, MUTED,
        { baseline: 'middle', width: labelWidth });
    }

    const at = s => x + col.mark + s * col.span;
    if (has(row.dot)) {
      ctx.fillStyle = MUTED; ctx.fillRect(at(row.zero) - 1, y, 2, height);
      ctx.fillStyle = LIGHT; ctx.fillRect(at(row.from), mid - 2, at(row.to) - at(row.from), 4);
      ctx.beginPath(); ctx.arc(at(row.dot), mid, Math.min(col.dot, height * 0.22), 0, 2 * Math.PI);
      ctx.fillStyle = ACCENT; ctx.fill();
      ctx.strokeStyle = TEXT; ctx.lineWidth = 2; ctx.stroke();
    } else if (has(row.share)) {
      const h = Math.min(26, height * 0.45);
      ctx.fillStyle = TRACK; roundRect(ctx, at(0), mid - h / 2, col.span, h, 4); ctx.fill();
      if (row.share > 0) {
        ctx.fillStyle = row.gain ? LIGHT : ACCENT;
        roundRect(ctx, at(0), mid - h / 2, Math.max(8, col.span * row.share), h, 4); ctx.fill();
      }
    }

    write(ctx, row.text, x + col.width, mid, textFont, TEXT, { align: 'right', baseline: 'middle', width: textWidth });
  }

  /* Each group has the same room. More than 12 rows on a card: two columns, read down the first and then the second. */
  function drawGroups(ctx, groups, top, bottom) {
    if (!groups.length) return;
    const columns = groups.reduce((n, g) => n + g.rows.length, 0) > ONE_COLUMN ? 2 : 1;
    const col = columns === 2 ? TWO : ONE;
    const each = Math.floor((bottom - top) / groups.length);
    const down = g => Math.ceil(g.rows.length / columns) || 1;
    const height = Math.min(ROW_MAX, ...groups.map(g => Math.floor((each - (g.label ? HEAD : 0)) / down(g))));
    groups.forEach((group, i) => {
      let y = top + i * each;
      if (group.label) { groupLabel(ctx, group.label, y); y += HEAD; }
      const marks = group.rows.some(r => has(r.dot) || has(r.share));
      group.rows.forEach((row, n) => {
        const x = M + Math.floor(n / down(group)) * (col.width + GUTTER);
        drawRow(ctx, row, x, y + (n % down(group)) * height, height, col, marks);
      });
    });
  }

  /* card = { page, title, text, note, fiba, plots | groups }:
       plots  [{ label, spec(width, height) -> { data, layout } }]
       groups [{ label, rows: [{ label, sub, text, share, gain | dot, from, to, zero }] }]
     updated = when the data was last updated (ISO), or null. */
  async function drawFinding(canvas, card, { plotly, updated } = {}) {
    await loadFonts(JSON.stringify(card) + SITE);   // every string of the card
    canvas.width = W; canvas.height = H;
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = BG; ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = ACCENT; ctx.fillRect(0, 0, W, 10);
    const top = heading(ctx, card);
    const bottom = noteAbove(ctx, card.note);
    if (card.plots) await drawPlots(ctx, card.plots, top, bottom, plotly || window.Plotly);
    else drawGroups(ctx, card.groups, top, bottom);
    footer(ctx, card.fiba, updated);
  }

  // ---------- The file and its button ----------

  /* Saves the canvas as a PNG. Resolves once the file has been handed to the browser; rejects when there is none. */
  function download(canvas, name) {
    return new Promise((resolve, reject) => {
      canvas.toBlob(blob => {
        if (!blob) return reject(new Error('no image'));
        try {
          const url = URL.createObjectURL(blob);
          const a = document.createElement('a');
          a.href = url; a.download = name;
          document.body.appendChild(a); a.click(); a.remove();
          setTimeout(() => URL.revokeObjectURL(url), 1000);
          resolve();
        } catch (e) { reject(e); }
      }, 'image/png');
    });
  }

  const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

  /* title = what the picture shows: it tells the buttons of a page apart for a screen reader. */
  function buttonHtml(id, title, hidden) {
    return '<button type="button" class="share-btn" id="' + esc(id) + '" aria-label="' + LABEL + ': ' + esc(title) + '"' +
      (hidden ? ' hidden' : '') + '>' + LABEL + '</button>';
  }

  /* A click makes the picture with make() -> Promise<canvas> and saves it; clicks while it is being made do nothing. */
  function wire(button, make, name) {
    let busy = false, timer;
    button.addEventListener('click', async () => {
      if (busy) return;
      busy = true;
      clearTimeout(timer);
      button.textContent = LABEL;
      try {
        await download(await make(), name);
      } catch (e) {
        button.textContent = FAILED;
        timer = setTimeout(() => { button.textContent = LABEL; }, 2000);
      } finally {
        busy = false;
      }
    });
  }

  const api = { wrap, sourceText, updatedDay, roundRect, loadLogo, drawLogo, drawFinding, fileName, download, buttonHtml, wire };
  if (typeof window !== 'undefined') window.ShareCard = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
