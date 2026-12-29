/* Percentile card: turns a per-season percentile file (data/percentiles/{S}.json) into card HTML,
   a two-player Compare view and a downloadable 1200x1350 canvas image.
   Defines one browser global, PercentileCard; also exported for Node (deps are passed in there).
   deps = { heat: HeatShade, names: PlayerNames, logo: (code, size) => html }. */

(function () {
  'use strict';

  const LABELS = {
    min: 'Minutes', pts: 'Points', reb: 'Rebounds', ast: 'Assists', stl: 'Steals', blk: 'Blocks',
    tov: 'Turnovers', fg2_pct: '2P%', fg3_pct: '3P%', ft_pct: 'FT%', ts_pct: 'True shooting', pir: 'PIR',
    rapm: 'RAPM', wpa: 'WPA', tpm40: 'TPM per 40', mvp: 'MVP score',
  };
  const PLURAL = { Guard: 'guards', Forward: 'forwards', Center: 'centers' };
  const PLURAL_CAP = { Guard: 'Guards', Forward: 'Forwards', Center: 'Centers' };
  const SITE = 'EuroLeague Analytics · since 2007-08';
  const SITE_URL = 'konstantinoslaloudakis.github.io/euroleague-analytics';
  const DASH = '–';
  const NOTE_ATTEMPTS = 'Too few attempts to rank';

  const W = 1200, H = 1350;
  const BG = '#0f1117', TRACK = '#252630', TEXT = '#f0f0f5', MUTED = '#9ca3af', BORDER = '#2d2e3a';

  function esc(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
  const num = n => Number(n).toLocaleString('en-US');

  function formatValue(key, v) {
    if (v === null || v === undefined || Number.isNaN(Number(v))) return DASH;
    // WPA is stored in percentage points and shown as 1.0 = 100 of them (wpaText in constants.js)
    const s = (key === 'wpa' ? Number(v) / 100 : Number(v)).toFixed(1);
    return (key === 'rapm' || key === 'wpa') && Number(s) > 0 ? '+' + s : (Number(s) === 0 ? '0.0' : s);
  }

  function makeRows(keys, values, ranks, ok) {
    return keys.map((key, i) => {
      const value = values ? values[i] : null;
      const pct = ok && ranks && ranks[i] !== undefined ? ranks[i] : null;
      const note = ok && value !== null && value !== undefined && pct === null && !isImpact(key)
        ? NOTE_ATTEMPTS : null;
      return { key, label: LABELS[key] || key, value: formatValue(key, value), pct, note };
    });
  }
  const isImpact = key => key === 'rapm' || key === 'wpa' || key === 'tpm40' || key === 'mvp';

  function model(file, code, opts) {
    const pl = file && file.players && file.players[code];
    if (!pl) return null;
    opts = opts || {};
    const all = opts.mode === 'all';
    const canPosition = !all && !!(file.peers && file.peers.position && file.peers.position[pl.pos]);
    const byPos = canPosition && !!opts.byPosition;
    const ranks = all ? pl.a : byPos ? pl.p : pl.s;
    const peers = file.peers || {};
    let peerText;
    if (all) peerText = 'vs ' + num(peers.all) + ' seasons, ' + peers.all_range;
    else if (byPos) peerText = 'vs ' + num(peers.position[pl.pos]) + ' ' + (PLURAL[pl.pos] || String(pl.pos).toLowerCase() + 's') + ' with ' + file.min_gp + '+ games';
    else peerText = 'vs ' + num(peers.season) + ' players with ' + file.min_gp + '+ games';
    const showImpact = !all && !!file.impact && !!pl.iv;
    const impact = showImpact
      ? makeRows(file.impact, pl.iv, byPos ? pl.ip : pl.is, pl.ok) : null;
    return {
      code, name: pl.name, team: pl.team, label: file.label, gp: pl.gp, ok: !!pl.ok,
      minGp: file.min_gp, position: pl.pos || null, peerText,
      rows: makeRows(file.stats, pl.v, ranks, pl.ok), impact, canPosition,
    };
  }

  // Same-team players share an ink colour: give player B a neutral light one.
  function pairColors(a, b) {
    return String(a).toLowerCase() === String(b).toLowerCase() ? [a, '#cbd5e1'] : [a, b];
  }

  function fileName(surnames, label) {
    const clean = s => String(s).normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
      .replace(/[^a-z0-9-]+/g, '');
    const parts = surnames.map(x => clean(x) || 'player');
    return (parts.length > 1 ? parts.join('-vs-') : parts[0] + '-' + clean(label)) + '-percentiles.png';
  }

  // ---------- HTML ----------

  function resolve(deps) {
    deps = deps || {};
    const g = typeof window !== 'undefined' ? window : {};
    const heat = deps.heat || g.HeatShade;
    const names = deps.names || g.PlayerNames;
    const logo = deps.logo || (g.TeamLogos ? (c, size) => g.TeamLogos.html(c, { size }) : () => '');
    return { heat, names, logo };
  }

  function barFill(d, pct) {
    return d.heat.style(d.heat.scale(pct, 0, 100)).background;
  }

  function downloadButton() {
    return '<button type="button" class="pct-download" data-pct-download>Download image</button>';
  }

  function footer() {
    return '<div class="pct-foot"><span>' + esc(SITE) + '</span>' + downloadButton() + '</div>';
  }

  function notQualified(m, who) {
    const text = who ? esc(who) + ': too few games to rank: ' : 'Too few games to rank: ';
    return '<div class="pct-note">' + text + esc(m.gp) + ' of ' + esc(m.minGp) + ' needed</div>';
  }

  function rowHtml(r, d) {
    const bar = r.pct === null ? '' :
      '<span class="pct-bar" style="width:' + r.pct + '%;background:' + barFill(d, r.pct) + '"></span>';
    return '<div class="pct-row"><span class="pct-label">' + esc(r.label) + '</span>' +
      '<span class="pct-value">' + esc(r.value) + '</span>' +
      '<span class="pct-track">' + bar + '</span>' +
      '<span class="pct-num">' + (r.pct === null ? DASH : r.pct) + '</span>' +
      (r.note ? '<span class="pct-rownote">' + esc(r.note) + '</span>' : '') + '</div>';
  }

  function cardHtml(m, deps) {
    const d = resolve(deps);
    const impact = m.impact
      ? '<div class="pct-group"><div class="pct-group-title">Impact · this season only</div>' +
        m.impact.map(r => rowHtml(r, d)).join('') + '</div>' : '';
    return '<div class="pct-card">' +
      '<div class="pct-head">' + d.logo(m.team, 36) +
      '<div><div class="pct-name">' + esc(d.names.full(m.name)) + '</div>' +
      '<div class="pct-sub">' + esc(m.label) + '</div></div></div>' +
      '<div class="pct-peers">' + esc(m.peerText) + '</div>' +
      (m.ok ? '' : notQualified(m)) +
      '<div class="pct-rows">' + m.rows.map(r => rowHtml(r, d)).join('') + '</div>' +
      impact + footer() + '</div>';
  }

  function pairRowHtml(ra, rb, colors) {
    const one = (r, color) => '<span class="pct-pair-line"><span class="pct-pair-val" style="color:' + esc(color) + '">' +
      esc(r.value) + '</span><span class="pct-track">' +
      (r.pct === null ? '' : '<span class="pct-bar" style="width:' + r.pct + '%;background:' + esc(color) + '"></span>') +
      '</span><span class="pct-num">' + (r.pct === null ? DASH : r.pct) + '</span></span>';
    return '<div class="pct-row pct-pair"><span class="pct-label">' + esc(ra.label) + '</span>' +
      '<span class="pct-pair-bars">' + one(ra, colors[0]) + one(rb, colors[1]) + '</span></div>';
  }

  /* The card without percentiles, for one player or for both. */
  function unavailableHtml(both) {
    return '<div class="pct-card"><div class="pct-note">Percentiles are not available for ' +
      (both ? 'these players' : 'this player') + ' in the selected season.</div></div>';
  }

  function compareHtml(a, b, colors, deps) {
    const d = resolve(deps);
    if (!a || !b) return unavailableHtml(!a && !b);
    const head = (m, c) => '<div class="pct-head">' + d.logo(m.team, 32) + '<div><div class="pct-name" style="color:' +
      esc(c) + '">' + esc(d.names.full(m.name)) + '</div><div class="pct-sub">' + esc(m.label) +
      '</div><div class="pct-peers">' + esc(m.peerText) + '</div></div></div>';
    const warn = [a, b].filter(m => !m.ok).map(m => notQualified(m, d.names.surname(m.name))).join('');
    const pairs = (ra, rb) => ra.map((r, i) => pairRowHtml(r, rb[i], colors)).join('');
    const impact = a.impact && b.impact
      ? '<div class="pct-group"><div class="pct-group-title">Impact · this season only</div>' +
        pairs(a.impact, b.impact) + '</div>' : '';
    return '<div class="pct-card pct-compare"><div class="pct-heads">' + head(a, colors[0]) + head(b, colors[1]) +
      '</div>' + warn + '<div class="pct-rows">' + pairs(a.rows, b.rows) + '</div>' + impact + footer() + '</div>';
  }

  // ---------- Canvas ----------

  const purple = pct => 'rgba(168,85,247,' + ((Math.max(0, Math.min(100, pct)) / 100) * 0.6).toFixed(3) + ')';

  function roundRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  function surnameOf(name) {
    const g = typeof window !== 'undefined' ? window : {};
    return g.PlayerNames ? g.PlayerNames.surname(name) : String(name).split(',')[0];
  }

  function fullName(name) {
    const g = typeof window !== 'undefined' ? window : {};
    return g.PlayerNames ? g.PlayerNames.full(name) : name;
  }

  async function drawImage(canvas, models, opts) {
    opts = opts || {};
    if (typeof document !== 'undefined' && document.fonts && document.fonts.ready) {
      try { await document.fonts.ready; } catch (e) { /* draw with fallbacks */ }
    }
    const logoFn = opts.logo || (() => Promise.resolve(null));
    const logos = await Promise.all(models.map(m => Promise.resolve().then(() => logoFn(m.team)).catch(() => null)));
    const colors = opts.colors || ['#a855f7', '#f59e0b'];
    canvas.width = W; canvas.height = H;
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = BG; ctx.fillRect(0, 0, W, H);
    const TITLE = '"Outfit", "Inter", sans-serif', BODY = '"Inter", sans-serif';
    const pair = models.length > 1;
    const lead = models[0];

    // header
    const colW = pair ? 540 : 1080;
    models.forEach((m, i) => {
      const x = 60 + i * 600;
      let tx = x;
      if (logos[i]) {
        try { ctx.drawImage(logos[i], x, 56, 84, 84); tx = x + 104; } catch (e) { /* skip logo */ }
      }
      ctx.textAlign = 'left'; ctx.textBaseline = 'alphabetic';
      ctx.fillStyle = pair ? colors[i] : TEXT;
      ctx.font = '700 ' + (pair ? 38 : 56) + 'px ' + TITLE;
      ctx.fillText(fullName(m.name), tx, pair ? 92 : 100, colW - (tx - x));
      ctx.fillStyle = MUTED; ctx.font = '500 24px ' + BODY;
      ctx.fillText(m.label, tx, pair ? 126 : 138, colW - (tx - x));
      if (pair) ctx.fillText(m.peerText, tx, 160, colW - (tx - x));
    });
    ctx.textAlign = 'right';
    if (!pair) {
      ctx.fillStyle = MUTED; ctx.font = '500 24px ' + BODY;
      ctx.fillText(lead.peerText, W - 60, 138);
    }
    ctx.textAlign = 'left';
    let y = pair ? 190 : 176;
    ctx.fillStyle = BORDER; ctx.fillRect(60, y, W - 120, 2);
    y += 22;
    ctx.textBaseline = 'alphabetic'; ctx.textAlign = 'right';
    ctx.fillStyle = MUTED; ctx.font = '600 20px ' + TITLE;
    ctx.fillText('PERCENTILE', W - 60, y + 14);
    ctx.textAlign = 'left';
    y += 28;
    models.forEach((m, i) => {
      if (m.ok) return;
      ctx.fillStyle = MUTED; ctx.font = '500 22px ' + BODY;
      ctx.fillText((pair ? surnameOf(m.name) + ': too few games to rank: ' : 'Too few games to rank: ') + m.gp + ' of ' + m.minGp + ' needed', 60, y + 22);
      y += 32;
    });

    const showImpact = models.every(m => m.impact);
    const count = lead.rows.length + (showImpact ? lead.impact.length : 0);
    const bottom = H - 90;
    const rh = Math.min(pair ? 72 : 78, Math.floor((bottom - y - (showImpact ? 50 : 0)) / count));

    const drawRow = (rows, idx, ry) => {
      const r = rows[0][idx];
      const mid = ry + rh / 2;
      ctx.textBaseline = 'middle'; ctx.textAlign = 'left';
      ctx.fillStyle = TEXT; ctx.font = '500 24px ' + BODY;
      ctx.fillText(r.label, 60, mid);
      const bx = pair ? 290 : 380, bw = pair ? 580 : 640;
      const bh = pair ? 16 : 26;
      rows.forEach((rs, k) => {
        const rr = rs[idx];
        const by = pair ? mid - bh - 2 + k * (bh + 4) : mid - bh / 2;
        ctx.fillStyle = TRACK; roundRect(ctx, bx, by, bw, bh, 4); ctx.fill();
        if (rr.pct !== null) {
          ctx.fillStyle = pair ? colors[k] : purple(rr.pct);
          roundRect(ctx, bx, by, Math.max(6, bw * rr.pct / 100), bh, 4); ctx.fill();
        }
        ctx.textAlign = 'right';
        if (pair) {
          ctx.font = '600 20px ' + BODY; ctx.fillStyle = colors[k];
          ctx.fillText(rr.value, 1010, by + bh / 2);
          ctx.fillText(rr.pct === null ? DASH : String(rr.pct), W - 60, by + bh / 2);
        } else {
          ctx.font = '500 24px ' + BODY; ctx.fillStyle = MUTED;
          ctx.fillText(rr.value, 350, mid);
          ctx.font = '700 26px ' + TITLE; ctx.fillStyle = TEXT;
          ctx.fillText(rr.pct === null ? DASH : String(rr.pct), W - 60, mid);
          if (rr.note) {
            ctx.font = '500 16px ' + BODY; ctx.fillStyle = MUTED; ctx.textAlign = 'left';
            ctx.fillText(rr.note, bx + 12, mid);
          }
        }
      });
    };

    for (let i = 0; i < lead.rows.length; i++) { drawRow(models.map(m => m.rows), i, y); y += rh; }
    if (showImpact) {
      y += 14;
      ctx.textBaseline = 'alphabetic'; ctx.textAlign = 'left';
      ctx.fillStyle = MUTED; ctx.font = '600 20px ' + TITLE;
      ctx.fillText('IMPACT · THIS SEASON ONLY', 60, y + 14);
      y += 28;
      for (let i = 0; i < lead.impact.length; i++) { drawRow(models.map(m => m.impact), i, y); y += rh; }
    }

    ctx.textBaseline = 'alphabetic'; ctx.textAlign = 'left';
    ctx.fillStyle = MUTED; ctx.font = '500 22px ' + BODY;
    ctx.fillText(SITE, 60, H - 40);
    ctx.textAlign = 'right';
    ctx.fillText(SITE_URL, W - 60, H - 40);
    ctx.textAlign = 'left';
  }

  // Loads logos/{CODE}.png for the canvas; resolves null when missing.
  function loadLogo(code) {
    return new Promise(resolve => {
      if (window.TeamLogos && !window.TeamLogos.has(code)) return resolve(null);
      const img = new Image();
      img.onload = () => resolve(img);
      img.onerror = () => resolve(null);
      img.src = 'logos/' + encodeURIComponent(code) + '.png';
    });
  }

  function download(canvas, name) {
    canvas.toBlob(blob => {
      if (!blob) return;
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url; a.download = name;
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    }, 'image/png');
  }

  const api = { model, formatValue, pairColors, fileName, cardHtml, compareHtml, unavailableHtml, drawImage, download, loadLogo };
  if (typeof window !== 'undefined') window.PercentileCard = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
