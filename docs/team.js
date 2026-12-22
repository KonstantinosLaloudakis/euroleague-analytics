/* ── team.js — Team Deep-Dive ─────────────────────────────────────────── */

let _data        = null;
let _playerStats = [];
let _selected    = null;

// ── Boot ──────────────────────────────────────────────────────────────────
Promise.all([
    fetchJSON('data/current/dashboard.json'),
    fetchJSON('data/current/highlights.json').catch(() => null),
])
    .then(([data, highlights]) => {
        _data        = data;
        _playerStats = data.player_stats || [];

        renderSelector(data.teams || []);

        // Restore from URL param
        const params = new URLSearchParams(location.search);
        const team   = params.get('team');
        if (team) selectTeam(team);
        else {
            // Topical default: standings leader, opened quietly (no URL write, no scroll)
            const leader = highlights && highlights.standings_leader;
            if (leader && selectTeam(leader, { explicit: false })) {
                const label = document.createElement('p');
                label.className = 'topical-label';
                label.id = 'topical-label';
                label.textContent = 'Standings leader · pick any team';
                const dd = document.getElementById('deep-dive');
                dd.insertBefore(label, dd.firstChild);
            }
        }
    })
    .catch(err => {
        console.error('Failed to load data:', err);
        document.getElementById('team-selector-grid').innerHTML = ErrorState.loadFailed();
    });

// ── Selector grid ─────────────────────────────────────────────────────────
function renderSelector(teams) {
    const grid = document.getElementById('team-selector-grid');
    grid.innerHTML = teams.map(t => {
        const name  = TEAM_NAMES[t.team]  || t.team;
        return `<div class="team-chip" id="chip-${t.team}"
                    onclick="selectTeam('${t.team}')"
                    style="border-top: 3px solid ${teamInk(t.team)}99">
            ${TeamLogos.html(t.team, { size: 28 })}
            <span class="team-chip-code">${name}</span>
            <span class="team-chip-record">${t.wins}–${t.losses}</span>
        </div>`;
    }).join('');
}

// ── Select team ───────────────────────────────────────────────────────────
// Returns true when a team was opened. { explicit: false } = quiet default
// (no ?team= write, no scroll); a visitor's pick also drops the topical label.
function selectTeam(code, { explicit = true } = {}) {
    const team = (_data.teams || []).find(t => t.team === code);
    if (!team) return false;
    if (explicit) document.getElementById('topical-label')?.remove();

    // Update chip highlight
    document.querySelectorAll('.team-chip').forEach(c => c.classList.remove('selected'));
    document.getElementById('chip-' + code)?.classList.add('selected');
    // Phones: centre the chip along its row (clamped; never scrolls the page vertically)
    ChipRow.centreChipOnPhone(document.getElementById('chip-' + code));

    _selected = code;
    if (explicit) history.replaceState(null, '', '?team=' + code);

    // Show before rendering: Plotly sizes to the container, and a hidden one measures wide
    document.getElementById('deep-dive').style.display = 'block';
    renderDeepDive(team);
    if (explicit) document.getElementById('deep-dive').scrollIntoView({ behavior: 'smooth', block: 'start' });
    return true;
}

// ── Deep-dive ─────────────────────────────────────────────────────────────
function renderDeepDive(team) {
    const color    = getTeamColor(team.team);
    const allTeams = _data.teams || [];
    const rank     = allTeams.findIndex(t => t.team === team.team) + 1;

    // Pre-compute league ranks
    const offRank    = allTeams.slice().sort((a,b) => b.adj_off  - a.adj_off).findIndex(t => t.team === team.team) + 1;
    const defRank    = allTeams.slice().sort((a,b) => a.adj_def  - b.adj_def).findIndex(t => t.team === team.team) + 1;
    const eloRank    = allTeams.slice().sort((a,b) => b.elo      - a.elo    ).findIndex(t => t.team === team.team) + 1;
    const wpRank     = allTeams.slice().sort((a,b) => b.win_pct  - a.win_pct).findIndex(t => t.team === team.team) + 1;

    // Header — fix 3: add last5 form dots
    const formDots = (team.last5 || []).map(r =>
        `<span class="form-dot ${r === 'W' ? 'form-w' : 'form-l'}">${r}</span>`
    ).join('');
    document.getElementById('dd-color-bar').style.background = teamInk(team.team);
    document.getElementById('dd-name').textContent    = TEAM_NAMES[team.team] || team.team;
    document.getElementById('dd-name').style.color    = teamInk(team.team);
    document.getElementById('dd-record').innerHTML    = `${team.wins}W – ${team.losses}L &nbsp;${formDots}`;
    document.getElementById('dd-rank').textContent    = `#${rank} in standings`;
    const netSign = team.adj_net >= 0 ? '+' : '';
    document.getElementById('dd-net').textContent     = `Net Rtg ${netSign}${team.adj_net}`;
    document.getElementById('dd-net').style.color     = team.adj_net >= 0 ? 'var(--accent-green)' : 'var(--accent-red)';

    renderCoach(team.team);

    // KPIs — fix 1: add league rank sub-label
    document.getElementById('kpi-adjoff').textContent  = team.adj_off;
    document.getElementById('kpi-adjoff').style.color  = offRank <= 5 ? 'var(--accent-green)' : offRank >= 15 ? 'var(--accent-red)' : 'var(--text-primary)';
    document.getElementById('kpi-adjoff').nextElementSibling.innerHTML = `Adj Offensive Rating<br><span style="color:var(--text-blue);font-size:0.7rem">#${offRank} in league</span>`;

    document.getElementById('kpi-adjdef').textContent  = team.adj_def;
    document.getElementById('kpi-adjdef').style.color  = defRank <= 5 ? 'var(--accent-green)' : defRank >= 15 ? 'var(--accent-red)' : 'var(--text-primary)';
    document.getElementById('kpi-adjdef').nextElementSibling.innerHTML = `Adj Defensive Rating<br><span style="color:var(--text-blue);font-size:0.7rem">#${defRank} in league</span>`;

    document.getElementById('kpi-elo').textContent     = Math.round(team.elo);
    document.getElementById('kpi-elo').nextElementSibling.innerHTML = `Elo Rating<br><span style="color:var(--text-blue);font-size:0.7rem">#${eloRank} in league</span>`;

    document.getElementById('kpi-winpct').textContent  = `${team.win_pct}%`;
    document.getElementById('kpi-winpct').nextElementSibling.innerHTML = `Win %<br><span style="color:var(--text-blue);font-size:0.7rem">#${wpRank} in league</span>`;

    // Splits
    renderSplit('dd-home-rec', 'dd-home-bar', team.home_record || {W:0,L:0}, color);
    renderSplit('dd-away-rec', 'dd-away-bar', team.away_record || {W:0,L:0}, color);

    // Rolling form chart
    renderFormChart(team);

    // Pace card
    renderPaceCard(team.team);

    // Rotation heatmap
    renderRotationHeat(team.team);

    // Top contributors
    renderContributors(team.team);

    // Next fixtures
    renderFixtures(team, allTeams);

    // Playoff odds
    renderPlayoffOdds(team, color);
}

// ── Coach line in the header (coach of the team's latest game) ─────────────
let _coachesPromise = null;
function loadCoaches() {
    if (!_coachesPromise) {
        _coachesPromise = fetchJSON('data/coaches/index.json').catch(err => {
            console.warn('coaches/index.json unavailable:', err);
            return null;
        });
    }
    return _coachesPromise;
}

function renderCoach(teamCode) {
    const el = document.getElementById('dd-coach');
    el.hidden = true;
    loadCoaches().then(index => {
        const code = index && index.current && index.current[teamCode];
        const coach = code && index.coaches.find(c => c.c === code);
        if (!coach || _selected !== teamCode) return;   // unknown, or another team was picked meanwhile
        el.innerHTML = `Coach:&nbsp;<a href="coaches.html?code=${encodeURIComponent(code)}">${PlayerNames.escape(coach.n)}</a>`;
        el.hidden = false;
    });
}

function renderSplit(recId, barId, rec, color) {
    const w = rec.W || 0, l = rec.L || 0;
    const pct = (w + l) > 0 ? w / (w + l) : 0;
    document.getElementById(recId).textContent    = `${w}–${l}`;
    document.getElementById(recId).style.color    = w > l ? 'var(--accent-green)' : w < l ? 'var(--accent-red)' : 'var(--text-primary)';
    const bar = document.getElementById(barId);
    bar.style.width      = `${Math.round(pct * 100)}%`;
    bar.style.background = w > l ? 'var(--accent-green)' : w < l ? 'var(--accent-red)' : '#6b7280';
}

// ── Rolling form chart ────────────────────────────────────────────────────
function renderFormChart(team) {
    const results = team.round_results || [];
    if (!results.length) {
        document.getElementById('form-chart').innerHTML =
            '<p style="color:var(--text-muted);padding:1rem">No game data available.</p>';
        return;
    }

    const rounds  = results.map(r => r.round);
    const wins    = results.map(r => r.result === 'W' ? 1 : 0);
    const colors  = results.map(r => r.result === 'W' ? 'rgba(34,197,94,0.8)' : 'rgba(239,68,68,0.7)');

    // 5-game rolling win%
    const rolling = wins.map((_, i) => {
        const window = wins.slice(Math.max(0, i - 4), i + 1);
        return Math.round((window.reduce((a, b) => a + b, 0) / window.length) * 100);
    });

    const traces = [
        {
            type: 'bar',
            x: rounds,
            y: wins,
            marker: { color: colors },
            name: 'W / L',
            hovertemplate: rounds.map((r, i) => {
                const g = results[i];
                return `Round ${r}: ${g.result} vs ${g.opp}${g.home ? ' (H)' : ' (A)'}<extra></extra>`;
            }),
            yaxis: 'y',
        },
        {
            type: 'scatter',
            mode: 'lines+markers',
            x: rounds,
            y: rolling,
            name: '5-game win%',
            line: { color: '#a855f7', width: 2 },
            marker: { size: 5, color: '#a855f7' },
            text: rolling.map((v, i) => `Round ${rounds[i]}: ${v}% rolling win%`),
            hovertemplate: '%{text}<extra></extra>',
            yaxis: 'y2',
        },
    ];

    const layout = {
        paper_bgcolor: 'transparent',
        plot_bgcolor:  'transparent',
        height: 220,
        margin: { t: 10, r: 55, b: 35, l: 35 },
        bargap: 0.15,
        xaxis: {
            tickfont: { color: '#8b93a1', size: 11 },
            gridcolor: '#2d2e3a',
            tickmode: 'linear',
            tick0: 1,
            dtick: rounds.length > 20 ? 4 : 2,
            title: { text: 'Round', font: { color: '#8b93a1', size: 11 } },
        },
        yaxis: {
            tickvals: [0, 1], ticktext: ['L', 'W'],
            tickfont: { color: '#8b93a1', size: 11 },
            gridcolor: '#2d2e3a',
            range: [-0.2, 1.4],
        },
        yaxis2: {
            overlaying: 'y',
            side: 'right',
            range: [0, 110],
            tickfont: { color: '#a855f7', size: 11 },
            tickformat: '%',
            tickvals: [0, 25, 50, 75, 100],
            ticktext: ['0%','25%','50%','75%','100%'],
            showgrid: false,
        },
        legend: {
            font: { color: '#9ca3af', size: 11 },
            bgcolor: 'transparent',
            orientation: 'h',
            x: 0, y: 1.1,
        },
        font: { family: 'Inter, sans-serif' },
    };

    document.getElementById('form-chart').innerHTML = '';
    Plotly.newPlot('form-chart', traces, layout, { displayModeBar: false, responsive: true });
}

// ── Pace card ─────────────────────────────────────────────────────────────
let _pacePromise = null;
function loadPace() {
    if (!_pacePromise) {
        _pacePromise = fetchJSON('data/current/pace.json').catch(err => {
            console.warn('pace.json unavailable:', err);
            return null;
        });
    }
    return _pacePromise;
}

function ordinal(n) {
    const v = n % 100;
    const s = (v >= 11 && v <= 13) ? 'th' : ({ 1: 'st', 2: 'nd', 3: 'rd' }[n % 10] || 'th');
    return `${n}${s}`;
}

function renderPaceCard(teamCode) {
    const card = document.getElementById('pace-card');
    card.hidden = true;
    card.dataset.team = teamCode;   // guards against a stale async render after switching teams
    loadPace().then(pace => {
        if (!pace || !Array.isArray(pace.teams)) return;
        const history = PaceCore.teamHistory(pace.teams, pace.league, teamCode);
        if (!history.length) return;
        if (document.getElementById('pace-card').dataset.team !== teamCode) return;
        card.hidden = false;

        const latest = PaceCore.latestSeason(pace.teams);
        const row = pace.teams.find(r => r.team === teamCode && r.season === latest);
        const kpi = document.getElementById('pace-kpi');
        if (row) {
            const adj = row.adj_rel;
            const adjAbs = Math.abs(adj).toFixed(1);
            const adjTxt = adjAbs === '0.0' ? '0.0' : `${adj < 0 ? '−' : '+'}${adjAbs}`;
            kpi.innerHTML = `${row.pace.toFixed(1)} possessions per 40 · ${ordinal(row.rank)} of ${row.teams}`
                + ` · opponent-adjusted ${adjTxt} (${ordinal(row.adj_rank)}) · ${seasonLabel(latest)}`
                + ` · <a href="pace.html" style="color:var(--text-blue)">Pace page →</a>`;
        } else {
            kpi.innerHTML = `No games in ${seasonLabel(latest)}. `
                + `<a href="pace.html" style="color:var(--text-blue)">Pace page →</a>`;
        }

        const bySeason = new Map(history.map(h => [h.season, h]));
        const lo = history[0].season, hi = history[history.length - 1].season;
        const span = pace.league.map(r => r.season).filter(s => s >= lo && s <= hi).sort((a, b) => a - b);
        const x = span.map(seasonLabel);
        const ink = teamInk(teamCode);
        const traces = [
            { type: 'scatter', mode: 'lines+markers', name: TEAM_NAMES[teamCode] || teamCode, x, y: span.map(s => bySeason.has(s) ? bySeason.get(s).pace : null),
              connectgaps: false, line: { color: ink, width: 2.5 }, marker: { size: 6, color: ink },
              hovertemplate: '%{x}: %{y:.1f}<extra>' + (TEAM_NAMES[teamCode] || teamCode) + '</extra>' },
            { type: 'scatter', mode: 'lines+markers', name: 'League', x, y: span.map(s => { const lr = pace.league.find(r => r.season === s); return lr ? lr.pace : null; }),
              line: { color: '#6b7280', width: 1.5, dash: 'dot' }, marker: { size: 4, color: '#6b7280' },
              connectgaps: false, hovertemplate: '%{x}: %{y:.1f}<extra>League</extra>' },
        ];
        const layout = Object.assign({}, PLOTLY_THEME, {
            height: 220,
            margin: { t: 10, r: 20, b: 40, l: 40 },
            yaxis: Object.assign({}, PLOTLY_THEME.yaxis, { title: { text: 'Possessions / 40', font: { size: 11 } } }),
            legend: { orientation: 'h', x: 0, y: 1.15, font: { color: '#9ca3af', size: 11 }, bgcolor: 'transparent' },
        });
        document.getElementById('pace-chart').innerHTML = '';
        Plotly.newPlot('pace-chart', traces, layout, PLOTLY_CONFIG);
    }).catch(err => console.warn('pace card failed:', err));
}

// ── Top contributors ──────────────────────────────────────────────────────
function renderContributors(teamCode) {
    const players = _playerStats
        .filter(p => p.team === teamCode)
        .sort((a, b) => b.avg_pir - a.avg_pir)
        .slice(0, 5);

    const el = document.getElementById('dd-contributors');
    if (!players.length) {
        el.innerHTML = '<p style="color:var(--text-muted)">No player data.</p>';
        return;
    }

    el.innerHTML = players.map(p => `
        <div class="contributor-row">
            <div>
                <div class="contributor-name">${p.code ? `<a class="player-link" href="player.html?code=${p.code}">${PlayerNames.responsiveHtml(p.name)}</a>` : PlayerNames.responsiveHtml(p.name)}</div>
                <div class="contributor-pos">${p.position || ''} · ${p.gp} GP</div>
            </div>
            <div class="contributor-stats">
                <div class="contributor-stat">
                    <div class="contributor-stat-val">${p.avg_pir}</div>
                    <div class="contributor-stat-lbl">PIR</div>
                </div>
                <div class="contributor-stat">
                    <div class="contributor-stat-val">${p.avg_pts}</div>
                    <div class="contributor-stat-lbl">PTS</div>
                </div>
                <div class="contributor-stat">
                    <div class="contributor-stat-val">${p.avg_ast}</div>
                    <div class="contributor-stat-lbl">AST</div>
                </div>
                <div class="contributor-stat">
                    <div class="contributor-stat-val">${p.avg_reb}</div>
                    <div class="contributor-stat-lbl">REB</div>
                </div>
            </div>
        </div>`).join('');
}

// ── Next 5 fixtures ───────────────────────────────────────────────────────
function renderFixtures(team, allTeams) {
    const opps = (team.remaining_opponents || []).slice(0, 5);
    const teamLookup = {};
    allTeams.forEach(t => { teamLookup[t.team] = t; });

    const el = document.getElementById('dd-fixtures');
    if (!opps.length) {
        el.innerHTML = '<p style="color:var(--text-muted)">No remaining fixtures.</p>';
        return;
    }

    // Colour bars relative to league-average win%
    const allWinPcts = allTeams.map(t => t.win_pct);
    const mean = allWinPcts.reduce((a, b) => a + b, 0) / allWinPcts.length;
    const max  = Math.max(...allWinPcts);

    el.innerHTML = `<div style="font-size:0.72rem;color:var(--text-muted);margin-bottom:0.5rem">Opponent strength by season win%</div>` +
    opps.map(raw => {
        // Support both new {team, loc} format and legacy string format
        const oppCode  = typeof raw === 'object' ? raw.team : raw;
        const loc      = typeof raw === 'object' ? raw.loc : null;
        const t        = teamLookup[oppCode];
        const wp       = t ? t.win_pct : 50;
        const isHard   = wp >= mean + 10;
        const isEasy   = wp < mean - 10;
        const color    = isHard ? 'var(--accent-red)' : isEasy ? 'var(--accent-green)' : 'var(--accent-gold)';
        const diffLabel = isHard ? 'Hard' : isEasy ? 'Easy' : 'Average';
        const barW     = Math.round((wp / max) * 100);
        const oppColor = getTeamColor(oppCode);
        const locBadge = loc === 'home' ? '<span style="font-size:0.6875rem;color:var(--accent-green);margin-left:0.35rem;font-weight:600" title="Home game">H</span>'
                       : loc === 'away' ? '<span style="font-size:0.6875rem;color:var(--text-red);margin-left:0.35rem;font-weight:600" title="Away game">A</span>'
                       : '';
        return `<div class="fixture-row">
            <div>
                <div class="fixture-opp">
                    <span style="color:${teamInk(oppCode)};font-weight:700">${oppCode}</span>${locBadge}
                    <span style="font-size:0.72rem;color:${color};margin-left:0.4rem;font-weight:600">${diffLabel}</span>
                </div>
                <div class="fixture-opp-full">${TEAM_NAMES[oppCode] || oppCode}</div>
            </div>
            <div class="fixture-sos-bar-wrap">
                <div class="fixture-sos-bar" style="width:${barW}%;background:${color}"></div>
            </div>
            <div class="fixture-sos-val" style="color:${color}" title="Opponent season win%">${wp}%</div>
        </div>`;
    }).join('');
}

// ── Playoff odds ──────────────────────────────────────────────────────────
function renderPlayoffOdds(team, color) {
    const el = document.getElementById('dd-playoff-odds');
    const items = [
        { label: 'Top 4',  key: '4',  pct: team.top4_pct,  desc: 'Home-court advantage in the playoffs' },
        { label: 'Top 6',  key: '6',  pct: team.top6_pct,  desc: 'Direct playoff spot' },
        { label: 'Top 10', key: '10', pct: team.top10_pct, desc: 'Play-in spot (7–10) or better' },
    ];

    el.innerHTML = items.map(item => {
        const pct = Math.round(item.pct || 0);
        const clinched = (team.clinched || {})[item.key];
        const eliminated = (team.eliminated || {})[item.key];
        const barColor = 'var(--accent-purple)';
        return `<div class="odds-row">
            <span class="odds-label" title="${item.desc}">${item.label}</span>
            <div class="odds-bar-wrap">
                <div class="odds-bar" style="width:${pct}%;background:${barColor}"></div>
            </div>
            <span class="odds-pct">${fmtOdds(item.pct, clinched, eliminated, 0)}</span>
        </div>`;
    }).join('');

    // Projected wins
    if (team.avg_wins) {
        el.innerHTML += `<p style="font-size:0.8rem;color:var(--text-muted);margin-top:0.75rem">
            Projected final wins: <strong style="color:var(--text-primary)">${team.avg_wins}</strong>
            (currently ${team.current_wins || team.wins}, ${team.remaining || 0} games remaining)
        </p>`;
    }
}

// ── Rotation heatmap card ─────────────────────────────────────────────────
const _rotSeasonCache = new Map();   // season -> Promise<summary|null>
let _rotIndex = null;   // teams/index.json: {CODE: [seasons]}
let _rotState = { team: null, season: null, summary: null, all: false };

function loadRotSeason(s) {
    if (!_rotSeasonCache.has(s)) {
        _rotSeasonCache.set(s, fetchJSON(`data/rotations/teams/${s}.json`).catch(() => null));
    }
    return _rotSeasonCache.get(s);
}

async function renderRotationHeat(teamCode) {
    const card = document.getElementById('rotation-heat-card');
    card.hidden = true;
    card.dataset.team = teamCode;   // sequence guard: stale async results are dropped
    delete card.dataset.season;
    try {
        if (!_rotIndex) _rotIndex = await fetchJSON('data/rotations/teams/index.json');
        const seasons = RotationHeat.seasonsFor(_rotIndex, teamCode);
        if (!seasons.length) return;
        const first = seasons[0];
        const summary = await loadRotSeason(first);
        if (card.dataset.team !== teamCode) return;
        try { await PlayerLinks.ready; } catch (e) { /* plain names */ }
        if (card.dataset.team !== teamCode) return;
        const sel = document.getElementById('rh-season');
        sel.innerHTML = seasons.map(s => `<option value="${s}">${seasonLabel(s)}</option>`).join('');
        sel.value = String(first);
        card.hidden = false;
        drawRotationHeat(teamCode, first, summary);
    } catch (err) {
        console.warn('rotation card failed:', err);
    }
}

function drawRotationHeat(teamCode, season, summary) {
    const card = document.getElementById('rotation-heat-card');
    _rotState = { team: teamCode, season, summary, all: false };
    card.dataset.season = String(season);
    document.getElementById('rh-approx').hidden = !(summary && summary.approx);
    document.getElementById('rh-readout').textContent = 'Tap a cell to read it.';
    paintRotationGrid();
}

function paintRotationGrid() {
    const { team, season, summary, all } = _rotState;
    const grid = document.getElementById('rh-grid');
    const toggle = document.getElementById('rh-toggle');
    const list = RotationHeat.rows(summary, team, { all });
    if (!list.length) {
        grid.innerHTML = `<p class="rh-note">Rotation data for ${escapeHtmlRH(TEAM_NAMES[team] || team)} in ${seasonLabel(season)} is unavailable right now.</p>`;
        toggle.hidden = true;
        return;
    }
    const ink = teamInk(team);
    const hidden = RotationHeat.hiddenCount(summary, team);
    let html = '<div class="rh-row rh-hdr"><span></span><div class="rh-q"><span>Q1</span><span>Q2</span><span>Q3</span><span>Q4</span></div>'
        + '<div class="rh-stats"><span>GP</span><span>GS</span><span>MPG</span></div></div>';
    list.forEach((p, i) => {
        let cells = '';
        for (let m = 0; m < 40; m++) {
            const v = p.heat[m] || 0;
            const title = RotationHeat.cellText(PlayerNames.short(p.name), m + 1, v);
            cells += v > 0
                ? `<rect data-m="${m}" x="${m * 10}" y="0" width="10" height="12" fill="${ink}" fill-opacity="${(0.08 + 0.92 * v / 100).toFixed(2)}"><title>${escapeHtmlRH(title)}</title></rect>`
                : `<rect data-m="${m}" x="${m * 10}" y="0" width="10" height="12" fill="var(--border)" fill-opacity="0.25"><title>${escapeHtmlRH(title)}</title></rect>`;
        }
        const seps = [100, 200, 300].map(x => `<line x1="${x}" y1="0" x2="${x}" y2="12" stroke="var(--bg-card)" stroke-width="1.5" pointer-events="none"/>`).join('');
        const name = PlayerLinks.link(p.name, undefined, { code: p.code });
        html += `<div class="rh-row" data-i="${i}"><span class="rh-name">${name}</span>`
            + `<svg viewBox="0 0 400 12" preserveAspectRatio="none" role="img" aria-label="${escapeHtmlRH(PlayerNames.full(p.name))} minutes on court">${cells}${seps}</svg>`
            + `<div class="rh-stats"><span>${p.gp}</span><span>${p.gs}</span><span>${p.mpg.toFixed(1)}</span></div></div>`;
    });
    grid.innerHTML = html;
    if (hidden > 0) {
        toggle.hidden = false;
        toggle.textContent = all ? 'Hide players under 3 games' : `Show all (${hidden} more)`;
    } else {
        toggle.hidden = true;
    }
}

function escapeHtmlRH(s) {
    return String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
}

(function bindRotationHeat() {
    const card = document.getElementById('rotation-heat-card');
    if (!card) return;
    const readout = document.getElementById('rh-readout');
    function show(e, live) {
        const rect = e.target.closest && e.target.closest('rect[data-m]');
        if (!rect) return;
        const row = rect.closest('.rh-row');
        const list = RotationHeat.rows(_rotState.summary, _rotState.team, { all: _rotState.all });
        const p = list[Number(row.dataset.i)];
        if (!p) return;
        const m = Number(rect.dataset.m);
        readout.setAttribute('aria-live', live ? 'polite' : 'off');
        readout.textContent = RotationHeat.cellText(PlayerNames.short(p.name), m + 1, p.heat[m] || 0);
    }
    const grid = document.getElementById('rh-grid');
    grid.addEventListener('click', e => show(e, true));
    grid.addEventListener('mouseover', e => show(e, false));
    document.getElementById('rh-toggle').addEventListener('click', () => {
        _rotState.all = !_rotState.all;
        paintRotationGrid();
    });
    document.getElementById('rh-season').addEventListener('change', async e => {
        const team = card.dataset.team, season = Number(e.target.value);
        const sum = await loadRotSeason(season);
        if (card.dataset.team !== team || document.getElementById('rh-season').value !== String(season)) return;   // stale
        drawRotationHeat(team, season, sum || { teams: {} });
    });
})();
