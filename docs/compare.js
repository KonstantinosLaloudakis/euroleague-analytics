'use strict';


const TOT_STATS = [
  { key: 'ppg',     label: 'PPG',  pct: false },
  { key: 'rpg',     label: 'RPG',  pct: false },
  { key: 'apg',     label: 'APG',  pct: false },
  { key: 'spg',     label: 'SPG',  pct: false },
  { key: 'bpg',     label: 'BPG',  pct: false },
  { key: 'pir',     label: 'PIR',  pct: false },
  { key: 'fg2_pct', label: 'FG2%', pct: true  },
  { key: 'fg3_pct', label: '3P%',  pct: true  },
  { key: 'ft_pct',  label: 'FT%',  pct: true  },
];

const TABLE_COLS = [
  { key: 'ppg',     label: 'PPG',  dec: 1 },
  { key: 'rpg',     label: 'RPG',  dec: 1 },
  { key: 'apg',     label: 'APG',  dec: 1 },
  { key: 'spg',     label: 'SPG',  dec: 1 },
  { key: 'pir',     label: 'PIR',  dec: 1 },
  { key: 'fg2_pct', label: 'FG2%', dec: 1 },
  { key: 'fg3_pct', label: '3P%',  dec: 1 },
];

let _index  = [];   // [{code, name, current_team, seasons}], from search_index.json via career-data.js
let _slotA  = null; // enriched player object (with _code) or null
let _slotB  = null; // enriched player object (with _code) or null

// Players load one at a time (data/careers/{code}.json); null when the code has no career file.
async function loadSlotPlayer(code) {
  const player = await CareerData.player(code);
  return player ? Object.assign({ _code: code }, player) : null;
}

function getParams() {
  const p = new URLSearchParams(window.location.search);
  return { a: p.get('a'), b: p.get('b') };
}

function removeTopicalLabel() {
  document.getElementById('topical-label')?.remove();
}

function updateURL() {
  removeTopicalLabel();   // every visitor-driven slot change comes through here
  const p = new URLSearchParams();
  if (_slotA) p.set('a', _slotA._code);
  if (_slotB) p.set('b', _slotB._code);
  const qs = p.toString();
  history.replaceState(null, '', qs ? `?${qs}` : window.location.pathname);
}

function lastTeamCode(player) {
  const raw = player.seasons && player.seasons[0] && player.seasons[0].team_code;
  return raw ? String(raw).split(';')[0] : raw;
}

// Raw brand colour: solid fills that carry text (pair with lastTeamOn)
function lastTeamColor(player) {
  const code = lastTeamCode(player);
  return (code && typeof TEAM_COLORS !== 'undefined' && TEAM_COLORS[code]) || '#1d4ed8';
}

// Readable-on-dark colour for text, accent stripes and small bars
function lastTeamInk(player) {
  const code = lastTeamCode(player);
  return teamInk((code || '').split(';')[0]);
}

// Text colour for use on a solid lastTeamColor background
function lastTeamOn(player) {
  const code = lastTeamCode(player);
  return (code && typeof TEAM_COLORS !== 'undefined' && TEAM_COLORS[code]) ? teamOnColor(code) : '#ffffff';
}

function playerInitials(player) {
  return PlayerNames.full(player.name).split(/[\s,]+/).filter(Boolean).map(w => w[0]).slice(0, 2).join('');
}

function fmt(v, dec = 1) {
  return (v != null && !isNaN(v)) ? Number(v).toFixed(dec) : '—';
}

function syncInputs() {
  document.getElementById('input-a').value = _slotA ? PlayerNames.full(_slotA.name) : '';
  document.getElementById('input-b').value = _slotB ? PlayerNames.full(_slotB.name) : '';
}

function renderAll() {
  renderHeroCards();
  renderToT();
  renderPercentiles();
  renderSeasonTables();
}

function setupSearch(slot) {
  const input    = document.getElementById(`input-${slot}`);
  const dropdown = document.getElementById(`dropdown-${slot}`);
  let activeIdx  = -1;

  function hideDropdown() {
    dropdown.style.display = 'none';
    dropdown.innerHTML = '';
    activeIdx = -1;
  }

  let pending = 0;   // only the latest pick for this slot lands
  async function selectItem(code) {
    hideDropdown();
    const ticket = ++pending;
    let player;
    try { player = await loadSlotPlayer(code); } catch (e) { console.error('compare player load failed', e); return; }
    if (!player || ticket !== pending) return;
    if (slot === 'a') _slotA = player;
    else              _slotB = player;
    updateURL();
    syncInputs();
    hideDropdown();
    renderAll();
  }

  input.addEventListener('input', () => {
    const q = input.value.trim();
    if (q.length < 1) { hideDropdown(); return; }

    const matches = _index
      .filter(p => PlayerNames.matches(p.name, q))
      .slice(0, 12);

    if (matches.length === 0) { hideDropdown(); return; }

    dropdown.innerHTML = matches.map((p, i) => `
      <div class="autocomplete-item" data-code="${p.code}" data-idx="${i}">
        <span>${PlayerNames.responsiveHtml(p.name)}</span>
        <span class="autocomplete-item-meta">${p.current_team || ''} · ${p.seasons} szn${p.seasons !== 1 ? 's' : ''}</span>
      </div>
    `).join('');
    dropdown.style.display = 'block';
    activeIdx = -1;
  });

  dropdown.addEventListener('mousedown', e => {
    const item = e.target.closest('.autocomplete-item');
    if (item) selectItem(item.dataset.code);
  });

  input.addEventListener('keydown', e => {
    const items = dropdown.querySelectorAll('.autocomplete-item');
    if (!items.length) return;
    if (e.key === 'ArrowDown') {
      e.preventDefault();
      activeIdx = Math.min(activeIdx + 1, items.length - 1);
      items.forEach((el, i) => el.classList.toggle('active', i === activeIdx));
    } else if (e.key === 'ArrowUp') {
      e.preventDefault();
      activeIdx = Math.max(activeIdx - 1, 0);
      items.forEach((el, i) => el.classList.toggle('active', i === activeIdx));
    } else if (e.key === 'Enter') {
      e.preventDefault();
      const active = dropdown.querySelector('.autocomplete-item.active');
      if (active) selectItem(active.dataset.code);
      else if (items.length === 1) selectItem(items[0].dataset.code);
    } else if (e.key === 'Escape') {
      hideDropdown();
    }
  });

  input.addEventListener('blur', () => setTimeout(hideDropdown, 150));
}

function renderHeroCard(player) {
  const color    = lastTeamColor(player);
  const ink      = lastTeamInk(player);
  const onColor  = lastTeamOn(player);
  const initials = playerInitials(player);
  const current  = player.seasons && player.seasons[0];
  const first    = player.seasons && player.seasons[player.seasons.length - 1];
  const span = (first && current && first !== current)
    ? `${first.season.slice(0, 4)}–${current.season.slice(5)}`
    : (current ? current.season : '');

  const teams = [];
  const seen  = new Set();
  (player.seasons || []).forEach(s => {
    if (s.team_name && !seen.has(s.team_code)) {
      seen.add(s.team_code);
      teams.push(s.team_name);
    }
  });

  const avatarHtml = player.image
    ? `<img class="compare-avatar" src="${player.image}" alt="${PlayerNames.full(player.name)}"
           style="--team-color:${color}"
           onerror="this.outerHTML='<div class=\\'compare-avatar\\' style=\\'--team-color:${color};color:${onColor}\\'>${initials}</div>'">`
    : `<div class="compare-avatar" style="--team-color:${color};color:${onColor}">${initials}</div>`;

  const careerUrl = PlayerLinks.url(player.name, { code: player._code });

  return `
    <div class="compare-hero-card" style="--team-color:${ink}">
      ${avatarHtml}
      <div>
        <div class="compare-hero-name">${PlayerNames.responsiveHtml(player.name)}</div>
        <div class="compare-hero-meta">${[player.position, player.nationality].filter(Boolean).join(' · ')}</div>
        <div class="compare-hero-tags">
          ${current ? `<span class="tag tag-team">${current.team_name || current.team_code}</span>` : ''}
          <span class="tag tag-span">${seasonCount(player.seasons)} season${seasonCount(player.seasons) !== 1 ? 's' : ''}${span ? ' · ' + span : ''}</span>
        </div>
        ${careerUrl ? `<div class="compare-hero-meta compare-hero-cta">${PlayerLinks.link(player.name, 'View career', { code: player._code }, 'player-link--cta')}</div>` : ''}
      </div>
    </div>`;
}

function renderHeroCards() {
  const el = document.getElementById('compare-heroes');
  if (!_slotA && !_slotB) { el.innerHTML = ''; return; }

  if (_slotA && _slotB) {
    el.innerHTML = `
      <div class="compare-heroes">
        ${renderHeroCard(_slotA)}
        <div class="compare-vs">VS</div>
        ${renderHeroCard(_slotB)}
      </div>`;
  } else {
    const player = _slotA || _slotB;
    el.innerHTML = `
      <div class="compare-heroes" style="grid-template-columns:1fr">
        ${renderHeroCard(player)}
        <p class="compare-hero-prompt">Search a second player to compare</p>
      </div>`;
  }
}

function renderToT() {
  const el = document.getElementById('compare-tot');
  if (!_slotA || !_slotB) { el.innerHTML = ''; return; }

  const careerA = _slotA.career || {};
  const careerB = _slotB.career || {};
  const colorA  = lastTeamInk(_slotA);
  const colorB  = lastTeamInk(_slotB);

  const bothSeasons = [..._slotA.seasons, ..._slotB.seasons];
  const note = totalsNote(bothSeasons);

  const rowsHtml = TOT_STATS.map(({ key, label, pct }) => {
    const vA = careerA[key];
    const vB = careerB[key];
    // PIR keeps its row, and with a season of FIBA's every row stays: two dashes
    if (vA == null && vB == null && key !== 'pir' && !hasFibaSeason(bothSeasons)) return '';
    // A player without the figure (PIR: the SuproLeague or FIBA's seasons alone) gets a dash, and neither side wins or
    // has a bar.
    const both = vA != null && vB != null;

    const numA   = Number(vA) || 0;
    const numB   = Number(vB) || 0;
    const aWins  = !both || numA >= numB;
    const aDim   = both && !aWins, bDim = both && aWins;
    let pctA, pctB;
    if (pct) {
      // percentage stats: scale bars relative to 100% max so 52% vs 48% shows nearly equal bars
      pctA = Math.max(15, Math.min(85, Math.round(numA)));
      pctB = Math.max(15, Math.min(85, Math.round(numB)));
      const sumAB = pctA + pctB;
      pctA = Math.round((pctA / sumAB) * 100);
      pctB = 100 - pctA;
    } else {
      const total = numA + numB || 1;
      pctA = Math.max(15, Math.min(85, Math.round((numA / total) * 100)));
      pctB = 100 - pctA;
    }
    const suffix = pct ? '%' : '';

    return `
      <div class="tot-row-block">
        <div class="tot-row-label">${label}</div>
        <div class="tot-row">
          <div class="tot-value high ${aDim ? 'dim' : ''}">${fmt(vA)}${vA == null ? '' : suffix}</div>
          <div class="tot-bar-wrap">${both ? `
            <div class="tot-bar-half high ${aDim ? 'dim' : ''}"
                 style="width:${pctA}%;background:${colorA}"></div>
            <div class="tot-bar-half low ${bDim ? 'dim' : ''}"
                 style="width:${pctB}%;background:${colorB}"></div>` : ''}
          </div>
          <div class="tot-value low ${bDim ? 'dim' : ''}">${fmt(vB)}${vB == null ? '' : suffix}</div>
        </div>
      </div>`;
  }).join('');

  el.innerHTML = `
    <div class="stat-card">
      <h3>Career Averages</h3>
      <div style="display:flex;justify-content:space-between;font-size:11px;margin-bottom:4px">
        <span style="color:${colorA};font-weight:700">${PlayerNames.responsiveHtml(_slotA.name)}</span>
        <span style="color:${colorB};font-weight:700">${PlayerNames.responsiveHtml(_slotB.name)}</span>
      </div>
      <div class="tot-rows">${rowsHtml}</div>${note ? `<p class="supro-note">${note}</p>` : ''}
    </div>`;
}

function buildSeasonTable(player) {
  const color  = lastTeamColor(player);
  const career = player.career || {};

  const headerCols = TABLE_COLS.map(c => `<th>${c.label}</th>`).join('');
  const careerCols = TABLE_COLS.map(c => `<td>${fmt(career[c.key], c.dec)}</td>`).join('');

  const seasonRows = (player.seasons || []).map(s => {
    const cols = TABLE_COLS.map(c => `<td>${fmt(s[c.key], c.dec)}</td>`).join('');
    return `<tr>
      <td>${s.comp ? `${s.season} <span class="supro-word">${SUPRO.name}</span>` : s.season}${hasFibaSeason([s]) ? ` ${FIBA_MARK}` : ''}</td>
      <td>${s.team_name || s.team_code}</td>
      <td>${s.gp != null ? Math.round(s.gp) : '—'}</td>
      ${cols}
    </tr>`;
  }).join('');

  return `
    <div class="compare-table-wrap scroll-x">
      <div class="compare-table-header" style="background:${color};color:${lastTeamOn(player)}">${PlayerNames.responsiveHtml(player.name)}</div>
      <table class="stat-table">
        <thead>
          <tr>
            <th style="text-align:left">Season</th>
            <th style="text-align:left">Team</th>
            <th>GP</th>
            ${headerCols}
          </tr>
        </thead>
        <tbody>
          <tr class="career-row">
            <td>Career</td>
            <td></td>
            <td>${career.gp != null ? Math.round(career.gp) : '—'}</td>
            ${careerCols}
          </tr>
          ${seasonRows}
        </tbody>
      </table>${totalsNote(player.seasons) ? `<p class="supro-note supro-inset">${totalsNote(player.seasons)}</p>` : ''}
    </div>`;
}

function renderSeasonTables() {
  const el = document.getElementById('compare-tables');
  if (!_slotA && !_slotB) { el.innerHTML = ''; return; }

  if (_slotA && _slotB) {
    el.innerHTML = `<div class="compare-tables-row">${buildSeasonTable(_slotA)}${buildSeasonTable(_slotB)}</div>`;
  } else {
    const player = _slotA || _slotB;
    el.innerHTML = `<div>${buildSeasonTable(player)}</div>`;
  }
}

// ── Percentile cards ───────────────────────────────────────────────────────────
const _pctFiles = new Map();   // season int → Promise<file>
let _pctMode = 'season';
let _pctFocus = null;          // selector to refocus after a re-render
let _pctToken = 0;             // guards against out-of-order async renders

function pctSeasonFile(season) {
  if (!_pctFiles.has(season)) {
    _pctFiles.set(season, fetch(`data/percentiles/${season}.json`)
      .then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }));
  }
  return _pctFiles.get(season);
}

function pctSeasons(player) {
  const seen = new Set();
  return (player.seasons || []).filter(s => {
    const ok = s.season_code && Number(s.season_code.slice(1)) >= FIRST_PBP_SEASON && !seen.has(s.season_code);
    if (ok) seen.add(s.season_code);
    return ok;
  });
}

function pctSeasonOf(player) {
  return player._pctSeason || (pctSeasons(player)[0] || {}).season_code;
}

async function renderPercentiles() {
  const el = document.getElementById('compare-pct');
  const token = ++_pctToken;
  if (!_slotA || !_slotB) { el.innerHTML = ''; return; }
  const slots = [_slotA, _slotB];
  const codes = slots.map(pctSeasonOf);
  let files;   // null for a player without a season since play-by-play
  try {
    files = await Promise.all(codes.map(c => (c ? pctSeasonFile(parseInt(String(c).slice(1), 10)) : null)));
  } catch (e) {
    codes.forEach(c => c && _pctFiles.delete(parseInt(String(c).slice(1), 10)));
    if (token === _pctToken) el.innerHTML = `<div class="pct-wrap">${ErrorState.loadFailed()}</div>`;
    return;
  }
  if (token !== _pctToken) return;
  const opts = { mode: _pctMode };
  const models = slots.map((p, i) => PercentileCard.model(files[i], p._code, opts));
  const have = slots.map((p, i) => i).filter(i => codes[i]);
  const without = [...new Set(slots.filter((p, i) => !codes[i]).map(p => PlayerNames.full(p.name)))];
  const note = without.length ? `<p class="pct-note">Percentiles start in ${seasonLabel(FIRST_PBP_SEASON)}, so there are none for ${
    PlayerNames.escape(without.join(' and '))}.</p>` : '';
  if (!have.length) { el.innerHTML = `<div class="pct-wrap">${note}</div>`; return; }
  const colors = PercentileCard.pairColors(lastTeamInk(_slotA), lastTeamInk(_slotB));
  const picker = (p, slot, ink) => `<select class="pct-select" style="border-left:3px solid ${ink}" data-pct-slot="${slot}" aria-label="Season for ${PlayerNames.full(p.name).replace(/"/g, '')}">${
    pctSeasons(p).map(s => `<option value="${s.season_code}"${s.season_code === pctSeasonOf(p) ? ' selected' : ''}>${s.season}</option>`).join('')}</select>`;
  const seg = [['season', 'This season'], ['all', 'All seasons since 2007-08']].map(([k, l]) =>
    `<button type="button" data-pct-mode="${k}" class="${_pctMode === k ? 'active' : ''}">${l}</button>`).join('');
  const alone = have.length === 1 && models[have[0]];   // the other player has no such season
  el.innerHTML = `<div class="pct-wrap"><div class="pct-controls">
      <div class="card-title">Percentiles</div>
      ${have.map(i => picker(slots[i], 'ab'[i], colors[i])).join('')}<div class="pct-seg">${seg}</div></div>
    ${note}${alone ? PercentileCard.cardHtml(alone) : have.length === 2 ? PercentileCard.compareHtml(models[0], models[1], colors)
      : PercentileCard.unavailableHtml(false)}</div>`;
  el.querySelectorAll('[data-pct-slot]').forEach(s => s.addEventListener('change', e => {
    (s.dataset.pctSlot === 'a' ? _slotA : _slotB)._pctSeason = e.target.value;
    _pctFocus = `[data-pct-slot="${s.dataset.pctSlot}"]`;
    renderPercentiles();
  }));
  el.querySelectorAll('[data-pct-mode]').forEach(b => b.addEventListener('click', () => {
    _pctMode = b.dataset.pctMode; _pctFocus = `[data-pct-mode="${_pctMode}"]`; renderPercentiles();
  }));
  if (_pctFocus) { const f = el.querySelector(_pctFocus); if (f) f.focus(); _pctFocus = null; }
  const dl = el.querySelector('[data-pct-download]');
  if (dl) dl.addEventListener('click', async () => {
    const shown = models.filter(Boolean);
    if (shown.length !== have.length) return;
    try {
      const canvas = document.createElement('canvas');
      await PercentileCard.drawImage(canvas, shown, { colors: shown.length > 1 ? colors : undefined, logo: PercentileCard.loadLogo });
      await PercentileCard.download(canvas, PercentileCard.fileName(
        shown.map(m => PlayerNames.surname(m.name)), shown[0].label));
    } catch (e) {
      console.error('percentile image', e);
      const txt = dl.textContent;
      dl.textContent = "Couldn't create image";
      setTimeout(() => { dl.textContent = txt; }, 2000);
    }
  });
}

document.addEventListener('DOMContentLoaded', async () => {
  try {
    const { a, b } = getParams();
    let index;
    [index, _slotA, _slotB] = await Promise.all([
      CareerData.index(), loadSlotPlayer(a), loadSlotPlayer(b), PlayerLinks.ready]);
    _index = index.players;
  } catch (e) {
    console.error('compare data load failed', e);
    document.getElementById('compare-heroes').innerHTML = ErrorState.loadFailed();
    return;
  }
  const { a, b } = getParams();

  setupSearch('a');
  setupSearch('b');

  document.getElementById('swap-btn').addEventListener('click', () => {
    [_slotA, _slotB] = [_slotB, _slotA];
    updateURL();
    syncInputs();
    renderAll();
  });

  syncInputs();
  renderAll();

  // Topical default: not awaited, so the page renders as today first.
  if (!a && !b) applyTopicalDefault();
});

// With neither ?a nor ?b, fill both slots with the MVP race's top two.
// Quiet: no URL write; skipped if the visitor picked a player before highlights arrived.
async function applyTopicalDefault() {
  let highlights = null;
  try { highlights = await fetchJSON('data/current/highlights.json'); } catch { return; }
  const top = highlights && highlights.mvp_top2;
  if (!Array.isArray(top) || top.length < 2) return;
  const [ca, cb] = [top[0] && top[0].code, top[1] && top[1].code];
  if (!ca || !cb || ca === cb) return;
  let pa, pb;
  try { [pa, pb] = await Promise.all([loadSlotPlayer(ca), loadSlotPlayer(cb)]); } catch { return; }
  if (!pa || !pb || _slotA || _slotB) return;
  _slotA = pa;
  _slotB = pb;
  syncInputs();
  renderAll();
  const label = document.createElement('p');
  label.className = 'topical-label';
  label.id = 'topical-label';
  label.textContent = 'MVP race #1 vs #2 · pick any two players';
  document.querySelector('.compare-search-row').insertAdjacentElement('afterend', label);
}
