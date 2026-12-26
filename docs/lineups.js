'use strict';

const MIN_POSS_5    = 75;
const MIN_POSS_2    = 150;

let lineupData  = { fiveman: [], pairs: [] };
const seasonCache = new Map();
let seasonList  = [];
let activeTab   = 'fiveman';
let activeSeason = null;
let activeTeam  = 'ALL';
let sortCol     = 'netrtg';
let sortAsc     = false;

function showLoadFailed(e) {
  console.error('lineup data load failed', e);
  document.getElementById('lineups-table-container').innerHTML = ErrorState.loadFailed();
  document.getElementById('lineups-count').textContent = '';
}

// Load one season (cached) and render it, unless the user has since picked another.
async function loadSeason(s) {
  let data = seasonCache.get(s);
  if (!data) {
    try {
      data = await fetchJSON(`data/lineups/${s}.json`);
    } catch (e) {
      if (s === activeSeason) showLoadFailed(e);
      return;
    }
    seasonCache.set(s, data);
  }
  if (s !== activeSeason) return;
  lineupData = data;
  buildTeamFilter();
  renderTable();
}

document.addEventListener('DOMContentLoaded', async () => {
  let index;
  try {
    [index] = await Promise.all([fetchJSON('data/lineups/index.json'), PlayerLinks.ready]);
  } catch (e) {
    showLoadFailed(e);
    return;
  }

  seasonList = index.seasons;
  activeSeason = Math.max(...seasonList);
  buildSeasonSelector();
  document.getElementById('team-select').addEventListener('change', () => {
    activeTeam = document.getElementById('team-select').value;
    renderTable();
  });
  bindTabButtons();
  await loadSeason(activeSeason);
});

function buildSeasonSelector() {
  const sel = document.getElementById('season-select');
  sel.innerHTML = '';
  seasonList.slice().reverse().forEach(s => {
    const opt = document.createElement('option');
    opt.value = s;
    opt.textContent = seasonLabel(s);
    if (s === activeSeason) opt.selected = true;
    sel.appendChild(opt);
  });
  sel.addEventListener('change', () => {
    activeSeason = parseInt(sel.value, 10);
    activeTeam = 'ALL';
    loadSeason(activeSeason);
  });
}

function buildTeamFilter() {
  const sel = document.getElementById('team-select');
  sel.innerHTML = '<option value="ALL">All Teams</option>';
  const rows = lineupData[activeTab];
  const teams = [...new Set(rows.map(r => r.team))].sort();
  teams.forEach(t => {
    const opt = document.createElement('option');
    opt.value = t;
    opt.textContent = (typeof TEAM_NAMES !== 'undefined' && TEAM_NAMES[t]) || t;
    if (t === activeTeam) opt.selected = true;
    sel.appendChild(opt);
  });
}

function bindTabButtons() {
  document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      activeTab = btn.dataset.tab;
      document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      activeTeam = 'ALL';
      document.getElementById('team-select').value = 'ALL';
      buildTeamFilter();
      renderTable();
    });
  });
}

function renderTable() {
  let rows = lineupData[activeTab]
    .filter(r => activeTeam === 'ALL' || r.team === activeTeam);

  rows.sort((a, b) => {
    const av = a[sortCol], bv = b[sortCol];
    const aStr = Array.isArray(av) ? av.join(', ') : av;
    const bStr = Array.isArray(bv) ? bv.join(', ') : bv;
    if (typeof aStr === 'string') return sortAsc ? aStr.localeCompare(bStr) : bStr.localeCompare(aStr);
    return sortAsc ? aStr - bStr : bStr - aStr;
  });

  const minPoss = activeTab === 'fiveman' ? MIN_POSS_5 : MIN_POSS_2;
  const label   = activeTab === 'fiveman' ? 'lineups' : 'pairs';
  const container = document.getElementById('lineups-table-container');

  if (rows.length === 0) {
    container.innerHTML = `<p style="color:var(--text-muted);padding:40px;text-align:center">No ${label} meeting the minimum ${minPoss} possessions threshold.</p>`;
    document.getElementById('lineups-count').textContent = '';
    return;
  }

  const cols = [
    { key: 'players', label: 'Players',  align: 'left'  },
    { key: 'team',    label: 'Team',     align: 'left'  },
    { key: 'gp',      label: 'GP',       align: 'right' },
    { key: 'poss',    label: 'Poss',     align: 'right' },
    { key: 'ortg',    label: 'ORtg',     align: 'right' },
    { key: 'drtg',    label: 'DRtg',     align: 'right' },
    { key: 'netrtg',  label: 'Net',      align: 'right' },
  ];

  const thead = cols.map(c => {
    const arrow = c.key === sortCol ? (sortAsc ? ' ↑' : ' ↓') : '';
    return `<th class="sortable${c.align === 'right' ? ' text-right' : ''}" data-col="${c.key}">${c.label}${arrow}</th>`;
  }).join('');

  const tbody = rows.map(r => {
    const net      = r.netrtg;
    const netColor = net > 0 ? 'var(--accent-green)' : net < 0 ? 'var(--accent-red)' : 'var(--text-muted)';
    const netStr   = (net > 0 ? '+' : '') + net.toFixed(1);
    const names    = Array.isArray(r.players) ? r.players : [r.players];
    const players  = names.map(n => `<span class="lu-name-short">${PlayerLinks.link(n, PlayerNames.short(n))}</span><span class="lu-name-sur">${PlayerLinks.link(n, PlayerNames.surname(n))}</span>`).join(', ');
    return `<tr>
      <td class="text-left players-cell">${players}</td>
      <td class="text-left lu-team">${TeamLogos.html(r.team, { size: 16, decorative: true })} ${TeamLogos.name(r.team)}</td>
      <td class="text-right">${r.gp}</td>
      <td class="text-right">${r.poss}</td>
      <td class="text-right">${r.ortg.toFixed(1)}</td>
      <td class="text-right">${r.drtg.toFixed(1)}</td>
      <td class="text-right" style="color:${netColor};font-weight:700">${netStr}</td>
    </tr>`;
  }).join('');

  container.innerHTML = `
    <table class="lineups-table">
      <thead><tr>${thead}</tr></thead>
      <tbody>${tbody}</tbody>
    </table>`;

  container.querySelectorAll('th.sortable').forEach(th => {
    th.style.cursor = 'pointer';
    th.addEventListener('click', () => {
      if (sortCol === th.dataset.col) {
        sortAsc = !sortAsc;
      } else {
        sortCol = th.dataset.col;
        sortAsc = false;
      }
      renderTable();
    });
  });

  document.getElementById('lineups-count').textContent =
    `Showing ${rows.length} ${label} (min. ${minPoss} possessions)`;
}
