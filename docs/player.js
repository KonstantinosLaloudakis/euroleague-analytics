// player.js — one player's career from data/careers/{code}.json (via career-data.js)
let CURRENT_SEASON_CODE = null;  // set from dashboard.json season

// Season of the live dashboard.
async function loadCurrentSeasonCode() {
    try {
        const dash = await fetch('data/current/dashboard.json').then(r => r.json());
        if (dash.season) CURRENT_SEASON_CODE = 'E' + dash.season;
    } catch { /* keep default */ }
}

document.addEventListener('DOMContentLoaded', async () => {
    const code = new URLSearchParams(window.location.search).get('code');
    if (!code) { await showWelcome(); return; }

    await loadCurrentSeasonCode();
    let player;
    try {
        [player] = await Promise.all([CareerData.player(code), ClubLinks.ready]);
    } catch (e) {
        console.error('player data load failed', e);
        showError(ErrorState.loadFailed()); return;
    }

    if (!player) { showError(ErrorState.html({
        title: "We don't have a page for this player",
        text: `The link may be old, or we have no games of the player since ${seasonLabel(FIRST_FIBA_SEASON)}.`,
        actions: [{ label: 'Search players', action: 'search' }, { label: 'Player Stats', href: 'players.html' }],
    })); return; }

    document.title = `${PlayerNames.full(player.name)} — EuroLeague Analytics`;

    const el = document.getElementById('player-content');
    el.innerHTML = renderHero(player) + CareerJumps.rowHtml() + '<div id="pct-card"></div><div id="projection-card" hidden></div><div id="impact-card" hidden></div><div id="twins-card" hidden></div>' + renderChart(player.seasons) + renderTableSection(player) + renderEurocupCard(player) + '<div class="card" id="moves-card" hidden></div>';
    setupTabs(player);
    setupSort(player);
    setupCareerImage(player, code);
    Honours.ready.then(() => fillHonours(code));   // not awaited
    const moves = Moves.ready.then(() => fillMoves(code));   // not awaited
    const percentiles = loadPercentileCard(player);   // not awaited
    loadOnOffLink(code);   // not awaited
    loadMomentsLine(code);   // not awaited
    loadShotsLine(code);   // not awaited
    loadFoulsLine(code);   // not awaited
    loadScoutingLink(code);   // not awaited
    const projection = loadProjectionCard(code);   // not awaited
    const impact = loadImpactCard(code);   // not awaited
    // not awaited; without a season since play-by-play there is no file to ask for
    const twins = player.seasons.some(s => Number(String(s.season_code).slice(1)) >= FIRST_PBP_SEASON) ? loadTwinsCard(code) : Promise.resolve();
    const gameCards = loadGameCards(code, el);   // not awaited: hero, chart and season table never wait for it
    const clock = loadClockCard(code, el, gameCards);   // not awaited
    CareerJumps.start(document, window, [[percentiles, ['pct-card']], [projection, ['projection-card']], [impact, ['impact-card']], [twins, ['twins-card']],
        [moves, ['moves-card']], [gameCards, ['highs-card', 'gc-log-card', 'gc-splits-card']], [clock, ['clock-card']]]);   // not awaited
});

// ── Hero card ──────────────────────────────────────────────────────────────────
function renderHero(player) {
    const initials = PlayerNames.full(player.name).split(/\s+/).map(w => w[0]).filter(Boolean).slice(0, 2).join('');
    const current  = player.seasons[0];
    const first    = player.seasons[player.seasons.length - 1];
    const span     = (first && current && first !== current)
        ? `${first.season.slice(0, 4)}–${current.season.slice(5)}`
        : (current ? current.season : '');
    const seasonLbl = !current ? '—' : current.comp ? seasonName(Number(current.season_code.slice(1)), current.comp) : current.season;
    const count = seasonCount(player.seasons);
    const fmt = (v) => (v != null ? v.toFixed(1) : '—');

    const avatarHtml = player.image
        ? `<img class="hero-avatar" src="${player.image}" alt="${PlayerNames.full(player.name)}" onerror="this.outerHTML='<div class=\\'hero-avatar\\'>${initials}</div>'">`
        : `<div class="hero-avatar">${initials}</div>`;

    return `
    <div class="hero-card">
      ${avatarHtml}
      <div>
        <div class="hero-id">
        <div class="hero-name">${PlayerNames.responsiveHtml(player.name)}</div>
        <div class="hero-meta">${[player.position, player.nationality].filter(Boolean).join(' · ')}</div>
        <div class="hero-tags">
          ${current ? `<span class="tag tag-team">${current.team_name || current.team_code}</span>` : ''}
          <span class="tag tag-span">${count} season${count !== 1 ? 's' : ''}${span ? ' · ' + span : ''}</span>
        </div>
        </div>
        <ul class="hon-chips hero-honours" id="hero-honours" aria-label="Honours" hidden></ul>
        <p class="hero-since" id="hero-since" hidden></p>
        <a class="hero-onoff" id="hero-onoff" hidden>On/off</a>
        <a class="hero-moments" id="hero-moments" hidden></a>
        <a class="hero-shots" id="hero-shots" hidden></a>
        <a class="hero-fouls" id="hero-fouls" hidden></a>
        <a class="hero-scouting" id="hero-scouting" hidden>What would he bring to another club?</a>
      </div>
      <div class="hero-card-stats">
        <div class="season-label">${seasonLbl}</div>
        <div class="hero-stats-grid">
          <div class="hero-stat"><div class="val gold">${fmt(current?.ppg)}</div><div class="lbl">PPG</div></div>
          <div class="hero-stat"><div class="val">${fmt(current?.rpg)}</div><div class="lbl">RPG</div></div>
          <div class="hero-stat"><div class="val">${fmt(current?.apg)}</div><div class="lbl">APG</div></div>
          <div class="hero-stat"><div class="val green">${fmt(current?.pir)}</div><div class="lbl">PIR</div></div>
        </div>
      </div>
      ${ShareCard.buttonHtml('hero-card-image', PlayerNames.full(player.name) + ', career')}
    </div>`;
}

// The picture of the career (share-card.js). The awards are waited for; without their file the picture has none. Not the
// dashboard's season: it stays the same from the final to the next season, so the season list says whether one is open.
function setupCareerImage(player, code) {
    ShareCard.wire(document.getElementById('hero-card-image'), () => Honours.ready.then(async () => {
        const honours = Honours.player(code);
        const [current, updated] = await Promise.all([ShareCard.openSeason(), ShareCard.updatedDay()]);
        const model = ShareCard.careerModel(player, {
            name: PlayerNames.full(player.name), honours, current,
            early: honours.length ? Honours.early(code) : '',   // as the line under the chips
        });
        const canvas = document.createElement('canvas');
        await ShareCard.drawCareer(canvas, model, { updated });
        return canvas;
    }), ShareCard.fileName(PlayerNames.surname(player.name), 'career'));
}

// ── PIR trend chart ────────────────────────────────────────────────────────────
function renderChart(all) {
    const seasons = all.filter(s => s.pir != null);   // the SuproLeague has no PIR
    if (!seasons.length) return '';
    const pirs   = seasons.map(s => s.pir || 0);
    const maxPIR = Math.max(...pirs, 1);
    const peak   = Math.max(...pirs);
    const peakSzn = seasons.find(s => s.pir === peak);
    const H = 64, W_BAR = 26, GAP = 10;
    const totalW = seasons.length * (W_BAR + GAP);

    const bars = [...seasons].reverse().map((s, i) => {
        const h    = Math.max(2, Math.round((s.pir || 0) / maxPIR * H));
        const x    = i * (W_BAR + GAP);
        const y    = H - h;
        const isCurrent = s.season_code === CURRENT_SEASON_CODE;
        const isPeak    = s.pir === peak && peak > 0;
        const fill  = isCurrent ? '#38bdf8' : isPeak ? '#818cf8' : '#2563eb';
        const lbl   = s.season.slice(2, 4) + '-' + s.season.slice(5, 7);
        return `<rect x="${x}" y="${y}" width="${W_BAR}" height="${h}" fill="${fill}" rx="2"/>
                <text x="${x + W_BAR / 2}" y="${H + 14}" text-anchor="middle" fill="#475569" font-size="11">${lbl}</text>`;
    }).join('');

    return `
    <div class="card" id="trend-card">
      <div class="chart-header">
        <div>
          <div class="card-title">Career PIR Trend</div>
          <div class="card-sub">Performance Index Rating per game · ${!hasFibaSeason(all) ? 'all EuroLeague seasons' + (hasSuproSeason(all) ? ' · the SuproLeague has no PIR' : '')
                : hasSuproSeason(all) ? `PIR since the ${seasonLabel(FIRST_BOX_SEASON)} EuroLeague` : `PIR since ${seasonLabel(FIRST_BOX_SEASON)}`}</div>
        </div>
        ${peakSzn ? `<div class="chart-peak">Peak: ${peak.toFixed(1)} (${peakSzn.season})</div>` : ''}
      </div>
      <div class="pir-chart scroll-x">
        <svg viewBox="0 0 ${totalW} ${H + 20}" style="width:100%;min-width:${totalW}px;height:90px">
          ${bars}
        </svg>
      </div>
      <div class="chart-legend">
        <div class="legend-item"><div class="legend-dot" style="background:#2563eb"></div>Past</div>
        <div class="legend-item"><div class="legend-dot" style="background:#818cf8"></div>Career peak</div>
        <div class="legend-item"><div class="legend-dot" style="background:#38bdf8"></div>Current season</div>
      </div>
    </div>`;
}

// ── Stat table ─────────────────────────────────────────────────────────────────
const TABS = {
    scoring:    { label: 'Scoring',    cols: ['ppg','rpg','apg','spg','bpg','tpg','pir'] },
    shooting:   { label: 'Shooting',   cols: ['ppg','fg2_pct','fg3_pct','ft_pct'] },
    rebounding: { label: 'Rebounding', cols: ['rpg','oreb','dreb','bpg'] },
    all:        { label: 'All Stats',  cols: ['ppg','rpg','oreb','dreb','apg','spg','bpg','tpg','fg2_pct','fg3_pct','ft_pct','pir'] },
};
const COL_LABELS = {
    ppg:'PPG', rpg:'RPG', oreb:'OREB', dreb:'DREB',
    apg:'APG', spg:'SPG', bpg:'BPG', tpg:'TPG',
    fg2_pct:'2P%', fg3_pct:'3P%', ft_pct:'FT%', pir:'PIR',
};

// The dagger marks a season missing from the official season stats. Those start where play-by-play does, so no earlier one.
function hasDagger(s) { return s.source === 'box' && Number(String(s.season_code).slice(1)) >= FIRST_PBP_SEASON; }

function renderTableSection(player) {
    const tabs = Object.entries(TABS).map(([k, t]) =>
        `<button class="tab-btn${k === 'scoring' ? ' active' : ''}" data-tab="${k}">${t.label}</button>`
    ).join('');
    return `
    <div class="card" id="seasons-card" style="padding:0;margin-bottom:0">
      <div class="tab-bar" id="season-tabs">${tabs}</div>
      <div style="padding:12px 0 0"><div id="table-wrap" class="scroll-x">${buildTable(player, 'scoring')}</div></div>
      ${player.seasons.some(hasDagger)
        ? '<div class="dagger-note">\u2020 From box scores; not in the official season stats</div>' : ''}
      ${totalsNote(player.seasons) ? `<p class="supro-note supro-inset">${totalsNote(player.seasons)}</p>` : ''}
    </div>`;
}

// A season's club, linked to its page of that season. A player with two clubs has "BAS;MIL" and "Baskonia;Milan"
// (" / " between the names in rows from box scores): one link each.
function clubCell(s) {
    const codes = String(s.team_code || '').split(/[;/]/).filter(Boolean);
    let names = String(s.team_name || '').split(/;| \/ /).filter(Boolean);
    if (codes.length && names.length !== codes.length) names = codes.map(c => TEAM_NAMES[c] || c);
    if (!names.length) return '\u2014';
    const year = Number(String(s.season_code).slice(1));
    const cells = names.map((n, i) => ClubLinks.link(codes[i], year, gcEsc(n)));
    return cells.length === 1 ? cells[0] : `<span class="szn-clubs">${cells.map(c => `<span>${c}</span>`).join('')}</span>`;
}

// A table of seasons, `rows` newest first and `total` in the last row, named `totalName`. `name` and `club` give a row's
// first two cells. Only a `sortable` table has headers to sort by (setupSort); `label` names one for screen readers.
function statTable(tabKey, rows, total, { totalName, name, club, sortable, label }) {
    const cols = TABS[tabKey].cols;
    const fmt  = (v) => (v != null ? v.toFixed(1) : '<span style="color:var(--text-muted)">—</span>');
    const hl   = c => c === 'ppg' ? 'val-gold' : c === 'pir' ? 'val-green' : '';

    const head = `<tr><th>Season</th><th>Team</th><th style="text-align:right">GP</th>${
        cols.map(c => `<th${sortable ? ` data-col="${c}"` : ''}>${COL_LABELS[c]}</th>`).join('')}</tr>`;

    const body = rows.map(s => {
        const isCur = s.season_code === CURRENT_SEASON_CODE;
        const cells = cols.map(c => `<td class="${hl(c)}">${fmt(s[c])}</td>`).join('');
        return `<tr class="${isCur ? 'current-szn' : ''}">
          <td><span class="szn-link">${name(s)}</span></td>
          <td>${club(s)}</td>
          <td style="text-align:right">${s.gp ?? '—'}</td>${cells}</tr>`;
    }).join('');

    const totalCells = cols.map(c => `<td class="${hl(c)}">${fmt(total[c])}</td>`).join('');
    const totalRow = `<tr class="career-row">
      <td>${totalName}</td><td style="color:var(--text-muted)">—</td>
      <td style="text-align:right">${total.gp}</td>${totalCells}</tr>`;

    return `<table class="stat-table"${label ? ` aria-label="${label}"` : ''}><thead>${head}</thead><tbody>${body}${totalRow}</tbody></table>`;
}

function buildTable(player, tabKey) {
    return statTable(tabKey, player.seasons, player.career, {
        totalName: 'Career', sortable: true, club: clubCell,
        name: s => `${s.season}${hasDagger(s) ? '\u2020' : ''}${s.comp ? ` <span class="supro-word">${SUPRO.name}</span>` : ''}${hasFibaSeason([s]) ? ` ${FIBA_MARK}` : ''}`,
    });
}

// ── EuroCup ────────────────────────────────────────────────────────────────────
// A table of its own: its seasons count in nothing else on the page. The clubs are text, their pages have no EuroCup.
function buildCupTable(cup, tabKey) {
    return statTable(tabKey, cup.seasons, cup.career, {
        totalName: 'EuroCup', label: 'EuroCup seasons', name: s => s.season,
        club: s => (s.team_name ? gcEsc(s.team_name) : '\u2014'),
    });
}

// The tabs of the season table change its columns too (setupTabs). No card for a player without EuroCup games.
function renderEurocupCard(player) {
    const cup = player.eurocup;
    if (!cup) return '';
    const uleb = cup.seasons.some(s => Number(String(s.season_code).slice(1)) <= LAST_ULEB_SEASON);
    return `
    <div class="card" id="eurocup-card">
      <div class="card-title">EuroCup</div>
      <p class="card-sub">Europe\u2019s second competition. Not part of the career totals above or of any record on this site.</p>
      <div id="eurocup-wrap" class="scroll-x">${buildCupTable(cup, 'scoring')}</div>
      ${uleb ? `<p class="supro-note supro-inset">Called the ULEB Cup until ${seasonLabel(LAST_ULEB_SEASON)}. Our data starts in ${seasonLabel(FIRST_EUROCUP_SEASON)}.</p>` : ''}
    </div>`;
}

function setupTabs(player) {
    const bar = document.getElementById('season-tabs');
    bar.querySelectorAll('.tab-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            bar.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            _sortCol = null; _sortAsc = false; // reset sort state on tab switch
            document.getElementById('table-wrap').innerHTML =
                '<div style="padding:0">' + buildTable(player, btn.dataset.tab) + '</div>';
            if (player.eurocup) document.getElementById('eurocup-wrap').innerHTML = buildCupTable(player.eurocup, btn.dataset.tab);
            setupSort(player);
        });
    });
}

// ── Column sort ────────────────────────────────────────────────────────────────
let _sortCol = null, _sortAsc = false;

function setupSort(player) {
    document.querySelectorAll('.stat-table thead th[data-col]').forEach(th => {
        th.addEventListener('click', () => {
            const col = th.dataset.col;
            _sortAsc = _sortCol === col ? !_sortAsc : false;
            _sortCol = col;
            const sorted = [...player.seasons].sort((a, b) => CareerGames.compareValues(a[col], b[col], _sortAsc));
            const activeTab = document.querySelector('#season-tabs .tab-btn.active')?.dataset.tab || 'scoring';
            document.getElementById('table-wrap').innerHTML =
                '<div style="padding:0">' + buildTable({...player, seasons: sorted}, activeTab) + '</div>';
            setupSort(player);
        });
    });
}

async function showWelcome() {
    document.title = 'Player Careers — EuroLeague Analytics';
    const el = document.getElementById('player-content');
    el.innerHTML = `
    <div style="max-width:480px;margin:60px auto;text-align:center">
      <div style="font-size:36px;margin-bottom:12px">🏀</div>
      <h2 style="font-size:20px;font-weight:700;color:var(--text-primary);margin-bottom:6px">Find a player</h2>
      <p id="player-count" style="font-size:13px;color:var(--text-muted);margin-bottom:24px">
        Loading…
      </p>
      <div style="position:relative">
        <input id="welcome-search" type="text" placeholder="Type a player name…" aria-label="Player name"
          autocomplete="off"
          style="width:100%;padding:12px 16px;font-size:15px;font-family:inherit;
                 background:var(--bg-secondary);border:1px solid var(--border);
                 border-radius:10px;color:var(--text-primary);outline:none;box-sizing:border-box">
        <div id="welcome-dropdown"
          style="display:none;position:absolute;top:calc(100% + 6px);left:0;right:0;
                 background:var(--bg-secondary);border:1px solid var(--border);
                 border-radius:10px;max-height:300px;overflow-y:auto;
                 box-shadow:0 8px 24px rgba(0,0,0,.5);z-index:10;text-align:left"></div>
      </div>
    </div>`;

    let index = [];
    try {
        const idx = await CareerData.index();
        index = idx.players;
        const lastYear = idx.seasons.length ? idx.seasons[idx.seasons.length - 1] : '';
        document.getElementById('player-count').textContent =
            `${index.length.toLocaleString()} players · ${idx.seasons.length} seasons · ${idx.seasons[0] ?? ''}–${lastYear}`;
    } catch (e) {
        console.error('player data load failed', e);
        showError(ErrorState.loadFailed());
        return;
    }

    const input = document.getElementById('welcome-search');
    const drop  = document.getElementById('welcome-dropdown');
    input.focus();

    input.addEventListener('input', () => {
        const q = input.value.trim();
        drop.innerHTML = '';
        if (q.length < 2) { drop.style.display = 'none'; return; }
        const matches = index.filter(p => PlayerNames.matches(p.name, q)).slice(0, 12);
        if (!matches.length) { drop.style.display = 'none'; return; }
        matches.forEach(p => {
            const item = document.createElement('div');
            item.style.cssText = 'padding:10px 14px;cursor:pointer;border-bottom:1px solid var(--border);display:flex;justify-content:space-between;align-items:center;font-size:13px';
            item.innerHTML = `<span style="color:var(--text-primary)">${PlayerNames.responsiveHtml(p.name)}</span><span style="font-size:11px;color:var(--text-muted)">${p.current_team || ''} · ${p.seasons}s</span>`;
            item.addEventListener('mouseover', () => item.style.background = 'var(--bg-primary)');
            item.addEventListener('mouseout',  () => item.style.background = '');
            item.addEventListener('click', () => { window.location.href = `player.html?code=${encodeURIComponent(p.code)}`; });
            drop.appendChild(item);
        });
        drop.style.display = 'block';
    });
    input.addEventListener('keydown', e => {
        if (e.key === 'Enter') { const first = drop.querySelector('div'); if (first) first.click(); }
    });
    document.addEventListener('click', e => {
        if (!input.contains(e.target) && !drop.contains(e.target)) drop.style.display = 'none';
    });

    addTopPerformers(el);
}

// Round's top performers under the search box; silently absent on any failure.
async function addTopPerformers(el) {
    try {
        const [hl] = await Promise.all([
            fetch('data/current/highlights.json').then(r => r.ok ? r.json() : null),
            PlayerLinks.ready,
        ]);
        const tp = hl && hl.top_performers;
        if (!tp || !Array.isArray(tp.players) || !tp.players.length) return;
        const esc = v => String(v).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
        const rows = tp.players.map(p => {
            const g = p.game;
            const score = g ? `${esc(g.home)} ${esc(g.home_score)}–${esc(g.away_score)} ${esc(g.away)}` : '';
            return `<div style="display:flex;flex-wrap:wrap;justify-content:space-between;gap:4px 12px;padding:10px 14px;border-bottom:1px solid var(--border);font-size:13px">
              <span><span style="color:var(--text-primary);font-weight:600">${PlayerLinks.link(p.name)}</span>
                <span style="font-size:11px;color:var(--text-muted)"> ${esc(p.team)}</span></span>
              <span style="color:var(--text-muted);font-size:12px">${esc(p.pir)} PIR · ${esc(p.pts)} pts · ${esc(p.reb)} reb · ${esc(p.ast)} ast
                ${score ? ' · ' + score : ''}</span></div>`;
        }).join('');
        const box = document.createElement('div');
        box.id = 'top-performers';
        box.style.cssText = 'max-width:560px;margin:0 auto 60px;text-align:left';
        box.innerHTML = `<h3 style="font-size:14px;font-weight:700;color:var(--text-primary);margin:0 0 8px">Round ${esc(tp.round)}'s top performers</h3>
          <div style="background:var(--bg-secondary);border:1px solid var(--border);border-radius:10px;overflow:hidden">${rows}</div>`;
        el.appendChild(box);
    } catch { /* section stays absent */ }
}

function showError(html) {
    const el = document.getElementById('player-content');
    if (el) el.innerHTML = html;
}

// ── Game-log cards (career highs, game log, splits) ───────────────────────────
const gcEsc = v => String(v).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const gcDash = '<span style="color:var(--text-muted)">\u2014</span>';

function gcMinutes(min) {
    if (min == null) return '\u2014';
    const t = Math.round(min * 60);
    return Math.floor(t / 60) + ':' + String(t % 60).padStart(2, '0');
}
const GC_MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
function gcDate(iso) {
    const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso ?? ''));
    return m ? `${Number(m[3])} ${GC_MONTHS[Number(m[2]) - 1]} ${m[1]}` : gcEsc(iso ?? '');
}
function gcReplayUrl(g) { return `replay.html?season=${g.season}&game=${g.gc}`; }
// Replay needs play-by-play, which the early seasons lack.
function gcDateLink(g) {
    const date = hasReplay(g.season) ? `<a href="${gcReplayUrl(g)}">${gcDate(g.date)}</a>` : gcDate(g.date);
    const mark = gcOrigin(g, SUPRO_MARK);
    return mark ? `${date} ${mark}` : date;
}
// What says where a game comes from that is not the league's: `supro` for one of the SuproLeague.
const gcOrigin = (g, supro) => isSupro(g.season, g.gc) ? supro : isFiba(g.season) ? FIBA_MARK : '';
// A made-attempted cell; null where the box score has no shots.
const gcShots = (made, att) => made == null ? null : `${made}-${att}`;
// The line under totals of `games`.
const gcTotalsNote = games => gameTotalsNote(games) ? `<p class="supro-note">${gameTotalsNote(games)}</p>` : '';
const gcSupro = games => games.some(g => isSupro(g.season, g.gc));
// A season of the SuproLeague alone is named for it in the season menus.
function gcSeasonLabel(file, k) {
    const games = CareerGames.decode(file, k);
    return seasonName(Number(k), games.every(g => isSupro(g.season, g.gc)) ? SUPRO.comp : undefined);
}
function gcOppCode(code, size) {
    return TeamLogos.html(code, { size }) + `<span class="gc-opp-code">${gcEsc(code)}</span>`;
}
function gcOpp(g) {
    return (g.home === 1 ? '' : '@ ') + gcOppCode(g.opp, 18);
}
function gcFixed(v, d) { return v == null ? gcDash : v.toFixed(d); }

// Sortable game-log columns: [header, cell html, sort value]
const GC_COLS = [
    ['Date', gcDateLink, g => g.date],
    ['Rd',   g => g.rd ?? '\u2014', g => g.rd ?? -1],
    ['Opp',  g => `<span class="gc-opp-cell">${gcOpp(g)}</span>`, g => g.opp],
    ['Res',  g => `<span class="${g.won === 1 ? 'gc-win' : 'gc-loss'}">${g.won === 1 ? 'W' : 'L'} ${g.tp}-${g.op}</span>`,
             g => (g.won === 1 ? 1000 : -1000) + (g.tp - g.op)],
    ['GS',   g => g.st == null ? UNKNOWN_STARTER : g.st === 1 ? '\u2713' : '', g => g.st ?? -1],
    ['MIN',  g => gcMinutes(g.min), g => g.min],
    ['PTS',  g => g.pts, g => g.pts],
    ['2P',   g => gcShots(g.fg2m, g.fg2a), g => g.fg2m],
    ['3P',   g => gcShots(g.fg3m, g.fg3a), g => g.fg3m],
    ['FT',   g => gcShots(g.ftm, g.fta), g => g.ftm],
    ['REB',  g => g.reb, g => g.reb],
    ['AST',  g => g.ast, g => g.ast],
    ['STL',  g => g.stl, g => g.stl],
    ['TOV',  g => g.tov, g => g.tov],
    ['BLK',  g => g.blk, g => g.blk],
    ['PF',   g => g.pf, g => g.pf],
    ['PIR',  g => g.pir, g => g.pir],
    ['+/-',  g => g.pm == null ? '\u2014' : (g.pm > 0 ? '+' + g.pm : g.pm), g => g.pm],
];
const GC_PHASES = [['rs', 'Regular season'], ['po', 'Playoffs'], ['ff', 'Final Four']];

// Awards and titles under the name; no box for a player without any.
function fillHonours(code) {
    const list = Honours.player(code), el = document.getElementById('hero-honours');
    if (!list.length || !el) return;
    el.innerHTML = Honours.chips(list);
    el.hidden = false;
    const since = Honours.early(code), note = document.getElementById('hero-since');
    if (!since || !note) return;
    note.textContent = since;
    note.hidden = false;
}

// Moves into, within and out of the EuroLeague, under the season table; no card for a player without any.
function fillMoves(code) {
    const html = Moves.careerHtml(code), box = document.getElementById('moves-card');
    if (!html || !box) return;
    box.innerHTML = html;
    box.hidden = false;
}

// "On/off" link in the hero when the on/off page covers him; silent if the index fails to load.
async function loadOnOffLink(code) {
    try {
        const r = await fetch('data/onoff/index.json');
        if (!r.ok) return;
        const seasons = (await r.json()).players[code];
        const a = document.getElementById('hero-onoff');
        if (!seasons || !seasons.length || !a) return;
        a.href = `onoff.html?code=${encodeURIComponent(code)}&season=${Math.max(...seasons)}`;
        a.hidden = false;
    } catch { /* no link */ }
}

// "Scoring WPA ... Biggest moment" line in the hero; hidden unless he has moments, silent on any failure.
async function loadMomentsLine(code) {
    try {
        const r = await fetch('data/moments/players.json');
        if (!r.ok) return;
        const m = (await r.json())[code];
        const a = document.getElementById('hero-moments');
        if (!m || !m.games || !m.best || !a) return;
        const b = m.best;
        const opp = (typeof TEAM_NAMES !== 'undefined' && TEAM_NAMES[b.opp]) || b.opp;
        a.textContent = `Career scoring WPA ${MomentsCore.wpaLabel(m.wpa)} \u00B7 clutch ${MomentsCore.wpaLabel(m.clutch)} \u00B7 `
            + `Biggest moment: ${MomentsCore.swingLabel(b.swing)} ${MomentsCore.shotLabel(b)} vs ${opp}, ${seasonLabel(b.season)}`;
        a.href = `moments.html?tab=shots&season=${encodeURIComponent(b.season)}`;
        a.hidden = false;
    } catch { /* no line */ }
}

// "Shot-making ... shot quality" line in the hero; hidden under 100 career attempts, silent on any failure.
async function loadShotsLine(code) {
    try {
        const r = await fetch('data/shots/players.json');
        if (!r.ok) return;
        const s = (await r.json())[code];
        const a = document.getElementById('hero-shots');
        if (!s || !(s.fga >= 100) || !a) return;
        a.textContent = ShotQualityCore.careerShotLine(s);
        a.href = 'shotquality.html?season=career';
        a.hidden = false;
    } catch { /* no line */ }
}

// "Fouled 8.2 times per 40 minutes, career" in the hero, for the careers Fouls Drawn lists; silent on any failure.
async function loadFoulsLine(code) {
    try {
        const r = await fetch('data/fouls_drawn/career.json');
        if (!r.ok) return;
        const p = (await r.json()).players.find(x => x.c === code);
        const a = document.getElementById('hero-fouls');
        if (!p || !a) return;
        a.textContent = FoulsDrawnCore.careerLine(p);
        a.href = FoulsDrawnCore.careerHref(p);
        a.hidden = false;
    } catch { /* no line */ }
}

// Link to the Scouting Report in the hero, for the players it lists; silent if the index fails to load.
async function loadScoutingLink(code) {
    try {
        const r = await fetch('data/scouting/index.json');
        if (!r.ok) return;
        const listed = (await r.json()).players.some(p => p.c === code);
        const a = document.getElementById('hero-scouting');
        if (!listed || !a) return;
        a.href = `scouting.html?player=${encodeURIComponent(code)}`;
        a.hidden = false;
    } catch { /* no link */ }
}

// ── Impact card (RAPM bars + wins added), hidden unless he has impact rows ─────
function impactBarsSvg(model) {
    const W = 360, H = 130, top = 14, bottom = 22, mid = top + (H - top - bottom) / 2;
    const { bars, min, max } = model;
    const span = Math.max(Math.abs(min), Math.abs(max), 0.5);
    const half = (H - top - bottom) / 2, slot = W / bars.length, bw = Math.min(slot * 0.7, 28);
    const step = bars.length > 10 ? 2 : 1;
    let out = '';
    bars.forEach((b, i) => {
        const h = Math.max(Math.abs(b.v) / span * half, 1), x = i * slot + (slot - bw) / 2;
        const y = b.v >= 0 ? mid - h : mid;
        const col = b.v >= 0 ? 'var(--accent-green)' : 'var(--accent-red)';
        out += `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${bw.toFixed(1)}" height="${h.toFixed(1)}" rx="2" `
            + `style="fill:${col}" opacity="${b.low ? 0.35 : 1}"><title>${seasonLabel(b.s)}: ${GreatestCore.fmtSigned(b.v, 2)}</title></rect>`;
        if (i % step === 0) {
            out += `<text x="${(i * slot + slot / 2).toFixed(1)}" y="${H - 6}" text-anchor="middle" font-size="11" `
                + `style="fill:var(--text-secondary)">${String(b.s).slice(-2)}-${String(b.s + 1).slice(-2)}</text>`;
        }
    });
    return `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="RAPM by season">`
        + `<line x1="0" x2="${W}" y1="${mid}" y2="${mid}" style="stroke:var(--border-hover)" stroke-width="1"/>${out}</svg>`;
}

async function loadProjectionCard(code) {
    try {
        const host = document.getElementById('projection-card');
        if (!host) return;
        const r = await fetch('data/projections.json');
        if (!r.ok) return;
        const model = ProjectionsCore.cardModel(await r.json(), code);
        if (!model) return;
        const cell = c => `<td>${c.value}${c.range ? `<small>${c.range}</small>` : ''}</td>`;
        const ends = `from ${ProjectionsCore.REST_FROM} games, until the club has fewer than ${ProjectionsCore.REST_LEFT} left`;
        const rest = !model.open ? ''
            : model.early || model.columns.includes('Rest of season') ? ` The rest of the season is shown ${ends}.`
            : ` The rest of the season is only projected while a club has ${ProjectionsCore.REST_LEFT} or more games left.`;
        const wait = model.open && model.rows.some(r => r.stat === 'impact')
            ? ' Impact starts near average, so compare it with the projection only after the season.' : '';
        host.innerHTML = `<div class="imp-head"><div class="imp-title">${model.title}</div></div>`
            + `<table class="proj-table"><thead><tr><th scope="col">Stat</th>${model.columns.map(c => `<th scope="col">${c}</th>`).join('')}</tr></thead>`
            + `<tbody>${model.rows.map(row => `<tr><th scope="row">${row.label}</th>${row.cells.map(cell).join('')}</tr>`).join('')}</tbody></table>`
            + (model.why ? `<div class="proj-why">${model.why}</div>` : '')
            + `<div class="proj-note">` + (model.view === 'now' ? 'Expected was set before the season. ' : '')
            + `The small numbers are ranges: about 8 in 10 players who stay regulars land inside. PIR is the EuroLeague\u2019s own index rating. Impact is points per 100 possessions better than an average player; the other stats are per game.`
            + wait + rest + `</div>`
            + `<a class="proj-more" href="projections.html">All projections, and how often they miss &rarr;</a>`;
        host.hidden = false;
    } catch (e) { console.warn('projection card failed', e); }   // a missing file returns above, quietly
}

async function loadImpactCard(code) {
    try {
        const host = document.getElementById('impact-card');
        if (!host) return;
        const r = await fetch('data/impact/players.json');
        if (!r.ok) return;
        const p = (await r.json())[code];
        if (!p || !p.series || !GreatestCore.impactBars(p.series, 'single')) return;
        const parts = [];
        if (p.wins !== null && p.wins !== undefined) {
            parts.push(`Wins added ${GreatestCore.fmtSigned(p.wins, 1)}` + (p.rank != null ? ` <a href="greatest.html">(#${p.rank} all-time)</a>` : ''));
        }
        if (p.peak3) {
            parts.push(`peak 3-season ${GreatestCore.fmtSigned(p.peak3.rapm3, 2)} (${seasonLabel(p.peak3.start)} \u2013 ${seasonLabel(p.peak3.s)})`);
        }
        let view = 'single';
        const draw = () => {
            const model = GreatestCore.impactBars(p.series, view);
            const faded = model && model.bars.some(b => b.low);
            host.innerHTML = `<div class="imp-head"><div class="imp-title"><a href="greatest.html">Impact</a></div>`
                + `<div class="pct-seg">`
                + `<button type="button" data-v="single" class="${view === 'single' ? 'active' : ''}">Single</button>`
                + `<button type="button" data-v="3" class="${view === '3' ? 'active' : ''}">3-season</button></div></div>`
                + (parts.length ? `<div class="imp-line">${parts.join(' \u00B7 ')}</div>` : '')
                + (model ? impactBarsSvg(model) : '<div class="pct-note">No qualifying 3-season windows.</div>')
                + `<div class="imp-note">RAPM per 100 team possessions${faded ? ' \u00B7 Faded: under the season\'s possession minimum' : ''}</div>`;
            host.querySelectorAll('button[data-v]').forEach(btn => btn.addEventListener('click', () => { view = btn.dataset.v; draw(); }));
        };
        draw();
        host.hidden = false;
    } catch { /* no card */ }
}

async function loadTwinsCard(code) {
    try {
        const host = document.getElementById('twins-card');
        if (!host) return;
        const r = await fetch(`data/twins/${encodeURIComponent(code)}.json`);
        if (!r.ok) return;
        const file = await r.json();
        const years = TwinsCore.seasonsWithTwins(file);
        if (!years.length) return;
        await PlayerLinks.ready;
        let season = TwinsCore.defaultSeason(file);
        const esc = v => String(v).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
        const f1 = v => Number(v).toFixed(1);
        const draw = () => {
            const own = file.seasons[String(season)];
            const body = TwinsCore.rows(file, season).map(t => {
                const name = PlayerLinks.link(t.name, undefined, { code: t.code });
                return `<div class="tw-row"><div class="tw-who"><div class="tw-name">${name}</div>`
                    + `<div class="tw-sub">${esc(t.label)} \u00B7 ${TeamLogos.html(String(t.team).split('/')[0], { size: 16 })} ${esc(t.team)}</div></div>`
                    + `<div class="tw-line">${f1(t.line.ppg)} / ${f1(t.line.rpg)} / ${f1(t.line.apg)}</div>`
                    + `<div class="tw-score" title="Similarity, 0\u2013100">${t.score}</div></div>`;
            }).join('');
            host.innerHTML = `<div class="imp-head"><div class="imp-title">Historical twins</div>`
                + `<select class="pct-select" id="twins-season" aria-label="Season">`
                + years.map(y => `<option value="${y}"${y === season ? ' selected' : ''}>${TwinsCore.seasonLabel(y)}</option>`).join('')
                + `</select></div>`
                + `<div class="imp-line">The five most similar player-seasons from completed seasons, by per-40 stats, shooting and minutes. `
                + `${TwinsCore.seasonLabel(season)}: ${f1(own.line.ppg)} / ${f1(own.line.rpg)} / ${f1(own.line.apg)} (PPG / RPG / APG). 100 = identical profile.</div>`
                + `<div class="tw-head"><span>Player</span><span>PPG / RPG / APG</span><span>Match</span></div>` + body;
            host.querySelector('#twins-season').addEventListener('change', e => { season = Number(e.target.value); draw(); host.querySelector('#twins-season').focus(); });
        };
        draw();
        host.hidden = false;
    } catch { /* no card */ }
}

// ── When he scores (scoring clock), under the game cards; only for the players the file lists ─
async function loadClockCard(code, el, after) {
    try {
        const r = await fetch('data/scoring_clock.json');
        if (!r.ok) return;
        const file = await r.json();
        if (!ScoringClockCore.model(file, code, 'all')) return;
        await Promise.all([PlayerLinks.ready, after]);
        const host = document.createElement('div');
        host.id = 'clock-card';
        host.className = 'card';
        let view = 'all';
        const draw = () => {
            const folded = host.querySelector('.sc-fold');
            const open = !!(folded && folded.open);
            host.innerHTML = clockCardHtml(file, code, view, open);
            host.querySelectorAll('button[data-v]').forEach(btn => btn.addEventListener('click', () => {
                view = btn.dataset.v;
                draw();
                host.querySelector(`button[data-v="${view}"]`).focus();
            }));
        };
        draw();
        el.appendChild(host);
    } catch (e) { console.warn('scoring clock card failed', e); }   // a missing file returns above, quietly
}

function clockCardHtml(file, code, view, open) {
    const model = ScoringClockCore.model(file, code, view);
    const one = v => (v === null ? '\u2013' : v.toFixed(1));
    const pct = (v, max, room) => (v === null ? 0 : room * v / max);   // % of the plot; the rest is for the number
    const cell = html => `<td role="cell">${html}</td>`;
    const plot = (value, max, line, small) => {
        const room = small ? 64 : 84;   // the small plot is lower, so the number needs a bigger part of it
        const h = pct(value, max, room), l = line === null || line === undefined ? null : pct(line, max, room);
        return `<span class="sc-plot${small ? ' sc-small' : ''}">`
            + (value === null ? '' : `<span class="sc-bar" style="height:${h.toFixed(1)}%"></span>`)
            + (l === null ? '' : `<span class="sc-line" aria-hidden="true" style="bottom:${l.toFixed(1)}%"></span>`)
            // the number sits above whichever is higher, the bar or the league line
            + `<span class="sc-num" style="bottom:calc(${Math.max(h, l || 0).toFixed(1)}% + 2px)">${one(value)}</span></span>`;
    };
    const row = (label, cells) => `<tr role="row"><th scope="row" role="rowheader">${label}</th>${cells.join('')}</tr>`;
    const tabs = [['all', 'All points'], ['field', 'Without free throws']].map(([v, label]) =>
        `<button type="button" data-v="${v}" aria-pressed="${v === view}" class="${v === view ? 'active' : ''}">${label}</button>`).join('');
    const chip = model.beyond ? ' <a class="sc-chip" href="about.html#scoring-clock">Beyond chance</a>' : '';
    const lists = ScoringClockCore.markedLists(file);
    const list = (title, players) => (players.length ? `<div><h4>${title}</h4><ul>`
        + players.map(p => `<li>${PlayerLinks.link(p.name, undefined, { code: p.code })}</li>`).join('') + '</ul></div>' : '');
    return `<div class="imp-head"><div class="imp-title">When he scores</div><div class="pct-seg">${tabs}</div></div>`
        + `<div class="card-sub">Points per 40 minutes on court, all seasons since 2007-08</div>`
        + `<div class="sc-key">League average (the line across each bar)</div>`
        + `<table class="sc-table" role="table"><thead role="rowgroup"><tr role="row"><td role="cell" class="sc-unit">Minute of the game</td>`
        + model.blocks.map(b => `<th scope="col" role="columnheader">${b.label.replace(/\u2013(.*)/, '\u2013<span class="sc-to">$1</span>')}</th>`).join('') + `</tr></thead><tbody role="rowgroup">`
        + row('Points per 40 minutes', model.blocks.map(b => cell(plot(b.value, model.max, b.league))))
        + row('League average', model.blocks.map(b => cell(one(b.league))))
        + row('His minutes a game', model.blocks.map(b => cell(plot(b.minutes, model.maxMinutes, null, true))))
        + `</tbody></table>`
        + (model.sentence ? `<p class="sc-say">${model.sentence}${chip}</p>` : '')
        + (model.outside ? `<p class="sc-ot">${model.outside}</p>` : '')
        + (model.overtime ? `<p class="sc-ot">${model.overtime}</p>` : '')
        + (lists ? `<details class="sc-fold"${open ? ' open' : ''}><summary>${lists.summary}</summary>`
            + (lists.freeThrows ? `<p class="sc-note">${lists.freeThrows}</p>` : '') + `<div class="sc-lists">`
            + list('Score more late than the rest of their game suggests', lists.more)
            + list('Score less late than the rest of their game suggests', lists.less) + '</div></details>' : '')
        + `<p class="sc-note">${model.notes.join(' ')} <a href="about.html#scoring-clock">How it works</a></p>` + CareerJumps.BACK;
}

async function loadGameCards(code, el) {
    let file;
    try {
        const r = await fetch(`data/players/${encodeURIComponent(code)}.json`);
        if (!r.ok) return;
        file = await r.json();
    } catch { return; }
    try {
        const games = CareerGames.decode(file);
        if (!games.length) return;
        const seasons = Object.keys(file.seasons).filter(k => file.seasons[k].length)
            .sort((a, b) => Number(b) - Number(a));
        const host = document.createElement('div');
        host.className = 'gc-stack';
        host.innerHTML = renderHighsCard(games) + '<div id="gc-log-card"></div><div id="gc-splits-card"></div>';
        el.appendChild(host);
        setupLogCard(file, seasons);
        setupSplitsCard(file, seasons, games);
    } catch (e) { console.error('game cards', e); }
}

function renderHighsCard(games) {
    const highs = CareerGames.careerHighs(games);
    const cnt = CareerGames.counters(games);
    const defs = [['pts','PTS'],['reb','REB'],['ast','AST'],['stl','STL'],['blk','BLK'],['fg3m','3PM'],['pir','PIR'],['min','MIN']];
    // PIR keeps its tile, and with a season of FIBA's every tile stays: a figure nobody counted is a dash
    const every = hasFibaSeason(games);
    const tiles = defs.filter(([k]) => highs[k] || k === 'pir' || every).map(([k, lbl]) => {
        const h = highs[k], g = h && h.game;
        if (!h || !h.value) {
            return `<div class="gc-high"><div class="lbl">${lbl}</div><div class="val">\u2014</div></div>`;
        }
        const v = k === 'min' ? gcMinutes(h.value) : (Number.isInteger(h.value) ? h.value : h.value.toFixed(1));
        const tag = hasReplay(g.season) ? 'a' : 'div';
        return `<${tag} class="gc-high"${tag === 'a' ? ` href="${gcReplayUrl(g)}"` : ''}>
          <div class="lbl">${lbl}</div><div class="val">${v}</div>
          <div class="ctx">${g.home === 1 ? 'vs' : '@'} ${gcOppCode(g.opp, 16)}</div>
          <div class="ctx">${gcDate(g.date)}</div>${gcOrigin(g, SUPRO.name) ? `<div class="ctx">${gcOrigin(g, SUPRO.name)}</div>` : ''}</${tag}>`;
    }).join('');
    return `<div class="card" id="highs-card">
      <div class="card-title">Career Highs</div>
      <div class="card-sub">Best single game in each category${tiles.includes('<a ') ? ' \u00b7 click for the game replay' : ''}</div>
      <div class="gc-highs">${tiles}</div>
      <div class="gc-counters">
        <span><b>${cnt.pts20}</b>20+ point games</span>
        <span><b>${cnt.doubleDoubles}</b>Double-doubles</span>
      </div>${gcTotalsNote(games)}</div>`;
}

function setupLogCard(file, seasons) {
    const host = document.getElementById('gc-log-card');
    const state = { season: seasons[0], phase: 'all', col: 0, asc: false };

    function draw() {
        const all = CareerGames.decode(file, state.season);
        const present = GC_PHASES.filter(([k]) => all.some(g => CareerGames.phaseBucket(g.ph) === k));
        if (state.phase !== 'all' && !present.some(([k]) => k === state.phase)) state.phase = 'all';
        const rows = all.filter(g => state.phase === 'all' || CareerGames.phaseBucket(g.ph) === state.phase);
        const sv = GC_COLS[state.col][2];
        rows.sort((a, b) => CareerGames.compareValues(sv(a), sv(b), state.asc) || (a.date < b.date ? -1 : 1));
        const opts = seasons.map(k =>
            `<option value="${k}"${k === state.season ? ' selected' : ''}>${gcSeasonLabel(file, k)}</option>`).join('');
        const btns = [...present, ['all', 'All']].map(([k, lbl]) =>
            `<button class="tab-btn${state.phase === k ? ' active' : ''}" data-phase="${k}">${lbl}</button>`).join('');
        const head = GC_COLS.map((c, i) => `<th data-gc="${i}">${c[0]}${i === state.col ? (state.asc ? ' \u25b2' : ' \u25bc') : ''}</th>`).join('');
        const body = rows.map(g => `<tr>${GC_COLS.map(c => `<td>${c[1](g) ?? gcDash}</td>`).join('')}</tr>`).join('');
        host.innerHTML = `<div class="card gc-log">
          <div class="gc-head"><div class="card-title">Game Log</div>
            <div class="gc-controls"><select class="gc-select" aria-label="Season">${opts}</select>
              <div class="tab-bar">${btns}</div></div></div>
          <div class="gc-scroll scroll-x">${rows.length
            ? `<table class="stat-table" data-sticky-cols="1"><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table>`
            : '<div class="gc-empty">No games.</div>'}</div>${gcSupro(rows) ? `<p class="supro-note">${SUPRO_KEY}</p>` : ''}${CareerJumps.BACK}</div>`;
        host.querySelector('select').addEventListener('change', e => { state.season = e.target.value; draw(); });
        host.querySelectorAll('[data-phase]').forEach(b => b.addEventListener('click', () => { state.phase = b.dataset.phase; draw(); }));
        host.querySelectorAll('th[data-gc]').forEach(th => th.addEventListener('click', () => {
            const i = Number(th.dataset.gc);
            state.asc = state.col === i ? !state.asc : false;
            state.col = i;
            draw();
        }));
    }
    draw();
}

function setupSplitsCard(file, seasons, allGames) {
    const host = document.getElementById('gc-splits-card');
    const fmtPct = v => (v == null ? gcDash : v.toFixed(1));
    const SPLIT_COLS = [['', 'label'], ['GP', 'gp'], ['MIN', 'min'], ['PTS', 'pts'], ['REB', 'reb'], ['AST', 'ast'],
        ['PIR', 'pir'], ['2P%', 'fg2_pct'], ['3P%', 'fg3_pct'], ['FT%', 'ft_pct']];
    const oppSort = { key: null, asc: false };
    const OPP_SHOWN = 10, OPP_FOLD = 12;   // rows before "Show all"; no fold for up to 12
    let allOpps = false;
    function draw(scope) {
        const games = scope === 'career' ? allGames : CareerGames.decode(file, scope);
        const tables = CareerGames.splits(games).map(grp => {
            const rows = grp.rows.filter(r => r.gp > 0);
            if (!rows.length) return '';
            const sortable = grp.group === 'Opponent';
            if (sortable && oppSort.key) {
                const k = oppSort.key === 'label' ? 'key' : oppSort.key;
                rows.sort((a, b) => CareerGames.compareValues(a[k], b[k], oppSort.asc) || (a.key < b.key ? -1 : 1));
            }
            const head = SPLIT_COLS.map(([lbl, k]) => sortable
                ? `<th data-split-sort="${k}" style="cursor:pointer">${lbl}${oppSort.key === k ? (oppSort.asc ? ' \u25b2' : ' \u25bc') : ''}</th>`
                : `<th>${lbl}</th>`).join('');
            const fold = grp.group === 'Opponent' && rows.length > OPP_FOLD;
            const body = (fold && !allOpps ? rows.slice(0, OPP_SHOWN) : rows).map(r => {
                const label = grp.group === 'Opponent'
                    ? `<span class="gc-opp-cell">${gcOppCode(r.key, 18)}</span>` : gcEsc(r.label);
                return `<tr><td>${label}</td><td>${r.gp}</td><td>${gcMinutes(r.min)}</td><td>${gcFixed(r.pts, 1)}</td>
                  <td>${gcFixed(r.reb, 1)}</td><td>${gcFixed(r.ast, 1)}</td><td>${gcFixed(r.pir, 1)}</td>
                  <td>${fmtPct(r.fg2_pct)}</td><td>${fmtPct(r.fg3_pct)}</td><td>${fmtPct(r.ft_pct)}</td></tr>`;
            }).join('');
            return `<div class="gc-split-title">${gcEsc(grp.group)}</div><div class="gc-scroll scroll-x">
              <table class="stat-table"><thead><tr>${head}</tr></thead><tbody>${body}</tbody></table></div>`
              + (fold ? `<button type="button" class="gc-all">${allOpps ? `Show ${OPP_SHOWN}` : `Show all ${rows.length}`}</button>` : '');
        }).join('');
        const opts = `<option value="career"${scope === 'career' ? ' selected' : ''}>Career</option>` + seasons.map(k =>
            `<option value="${k}"${k === scope ? ' selected' : ''}>${gcSeasonLabel(file, k)}</option>`).join('');
        // not under a season that its name already gives to the SuproLeague
        const named = scope !== 'career' && games.every(g => isSupro(g.season, g.gc));
        host.innerHTML = `<div class="card">
          <div class="gc-head"><div class="card-title">Splits</div>
            <div class="gc-controls"><select class="gc-select" aria-label="Splits scope">${opts}</select></div></div>
          ${tables}${named ? '' : gcTotalsNote(games)}${CareerJumps.BACK}</div>`;
        host.querySelector('select').addEventListener('change', e => draw(e.target.value));
        host.querySelectorAll('th[data-split-sort]').forEach(th => th.addEventListener('click', () => {
            const k = th.dataset.splitSort;
            oppSort.asc = oppSort.key === k ? !oppSort.asc : (k === 'label');
            oppSort.key = k;
            draw(scope);
        }));
        const more = host.querySelector('.gc-all');
        if (more) more.addEventListener('click', () => {
            allOpps = !allOpps;
            draw(scope);
            const again = host.querySelector('.gc-all');
            again.focus({ preventScroll: allOpps });   // folding moves the button up: follow it
        });
    }
    draw('career');
}


// ── Percentile card ────────────────────────────────────────────────────────────
const _pctFiles = new Map();   // season int → Promise<file>

function pctSeasonFile(season) {
    if (!_pctFiles.has(season)) {
        _pctFiles.set(season, fetch(`data/percentiles/${season}.json`)
            .then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }));
    }
    return _pctFiles.get(season);
}

function loadPercentileCard(player) {
    const host = document.getElementById('pct-card');
    if (!host || !player.seasons.length) return;
    const code = new URLSearchParams(window.location.search).get('code');
    const seen = new Set();
    const seasons = player.seasons.filter(s => {   // percentiles start with play-by-play
        const ok = s.season_code && Number(s.season_code.slice(1)) >= FIRST_PBP_SEASON && !seen.has(s.season_code);
        if (ok) seen.add(s.season_code);
        return ok;
    });
    if (!seasons.length) return;
    const state = { season: seasons[0].season_code, mode: 'season', byPosition: false, model: null };
    let token = 0, first = true, focusSel = null;

    async function draw() {
        const my = ++token;
        const S = parseInt(String(state.season).slice(1), 10);
        let file;
        try { file = await pctSeasonFile(S); }
        catch (e) {
            _pctFiles.delete(S);
            if (my !== token) return;
            host.innerHTML = `<div class="pct-wrap">${ErrorState.loadFailed()}</div>`;
            return;
        }
        if (my !== token) return;
        const m = PercentileCard.model(file, code, { mode: state.mode, byPosition: state.byPosition });
        state.model = m;
        const wasFirst = first; first = false;
        if (!m && wasFirst) { host.innerHTML = ''; return; }
        if (m && !m.canPosition) state.byPosition = false;
        const opts = seasons.map(s =>
            `<option value="${s.season_code}"${s.season_code === state.season ? ' selected' : ''}>${s.season}</option>`).join('');
        const seg = (attr, cur, items) => `<div class="pct-seg">${items.map(([k, lbl]) =>
            `<button type="button" data-${attr}="${k}" class="${cur === k ? 'active' : ''}">${lbl}</button>`).join('')}</div>`;
        const modeSeg = seg('mode', state.mode, [['season', 'This season'], ['all', 'All seasons since 2007-08']]);
        const posSeg = m && m.canPosition
            ? seg('pos', state.byPosition ? 'pos' : 'all', [['all', 'All'], ['pos', m.position + 's']]) : '';
        host.innerHTML = `<div class="pct-wrap"><div class="pct-controls">
            <div class="card-title">Percentiles</div>
            <select class="pct-select" aria-label="Season">${opts}</select>${modeSeg}${posSeg}</div>
            ${m ? PercentileCard.cardHtml(m) : '<div class="pct-card"><div class="pct-note">No percentiles for this season.</div></div>'}</div>`;
        host.querySelector('select').addEventListener('change', e => { state.season = e.target.value; focusSel = 'select'; draw(); });
        host.querySelectorAll('[data-mode]').forEach(b => b.addEventListener('click', () => { state.mode = b.dataset.mode; focusSel = `[data-mode="${state.mode}"]`; draw(); }));
        host.querySelectorAll('[data-pos]').forEach(b => b.addEventListener('click', () => { state.byPosition = b.dataset.pos === 'pos'; focusSel = `[data-pos="${b.dataset.pos}"]`; draw(); }));
        if (focusSel) { const f = host.querySelector(focusSel); if (f) f.focus(); focusSel = null; }
        const dl = host.querySelector('[data-pct-download]');
        if (dl) dl.addEventListener('click', async () => {
            try {
                const canvas = document.createElement('canvas');
                await PercentileCard.drawImage(canvas, [state.model], { logo: PercentileCard.loadLogo });
                await PercentileCard.download(canvas, PercentileCard.fileName([PlayerNames.surname(state.model.name)], state.model.label));
            } catch (e) {
                console.error('percentile image', e);
                const txt = dl.textContent;
                dl.textContent = "Couldn't create image";
                setTimeout(() => { dl.textContent = txt; }, 2000);
            }
        });
    }
    return draw();
}
