/* network.js — Assist / Playmaking Network
   One season at a time from data/assists/ (build_assists.py); rows and sentences come from AssistsCore (assists-core.js). */

const ASSISTS_DIR = 'data/assists/';
const A = AssistsCore;
const LAND_TOP = 20;    // players shown before "Show all"

/* wanted = the club asked for, kept over seasons it did not play. urlSeason = the season in the address, null = none.
   files = season -> its file, null when it did not load. */
const net = { index: null, leader: null, season: null, urlSeason: null, wanted: null, files: new Map(), pending: new Map(),
    tab: 'players', sort: { key: 'exp', asc: false }, all: false };

let _data = null;       // the season file shown
let _club = null;       // { players, edges } of the club shown
let _selected = null;   // current team code
let _pinned = null;     // pinned player id

const $ = id => document.getElementById(id);
const esc = s => PlayerNames.escape(s);
const teamName = code => TEAM_NAMES[code] || code;
const seasonText = () => seasonLabel(net.season) + (isOpen() ? ' so far' : '');
const isOpen = () => net.index.open && net.season === net.index.season;

// ── Boot ─────────────────────────────────────────────────────────────────────
Promise.all([
    fetchJSON(ASSISTS_DIR + 'index.json'),
    fetchJSON('data/current/highlights.json').catch(() => null),
    PlayerLinks.ready,
])
    .then(([index, highlights]) => {
        net.index = index;
        net.leader = highlights && highlights.standings_leader;
        const asked = A.parseQuery(location.search, index);
        net.wanted = Object.hasOwn(TEAM_NAMES, asked.team) ? asked.team : null;   // no such club: the usual default
        net.urlSeason = new URLSearchParams(location.search).has('season') ? asked.season : null;
        bind();
        return showSeason(asked.season);
    })
    .catch(err => {
        console.error('Failed to load assist network:', err);
        ['season-pick', 'team-card'].forEach(id => { $(id).hidden = true; });
        $('load-error').classList.remove('hidden');
        $('load-error').innerHTML = ErrorState.loadFailed();
    });

// ── Season ───────────────────────────────────────────────────────────────────

/* Fetches a season, never twice at once; a failure is remembered as null until the season is picked again. */
function load(season) {
    if (net.files.has(season)) return Promise.resolve();
    if (!net.pending.has(season)) {
        net.pending.set(season, fetchJSON(ASSISTS_DIR + season + '.json').catch(err => {
            console.warn('Assist network: season ' + season + ' failed to load:', err);
            return null;
        }).then(file => {
            net.files.set(season, file);
            net.pending.delete(season);
        }));
    }
    return net.pending.get(season);
}

async function showSeason(season) {
    net.season = season;
    net.all = false;
    if (net.files.get(season) === null) net.files.delete(season);   // try a failed one again
    drawSeason();
    if (net.files.has(season)) return;
    await load(season);
    if (net.season === season) drawSeason();   // unless another season was picked meanwhile
}

function pickSeason(season) {
    if (!net.wanted) net.wanted = _selected;   // keep the club that is on screen
    net.urlSeason = season;
    updateURL();
    return showSeason(season);
}

function updateURL() {
    history.replaceState(null, '', A.url(net.urlSeason, net.wanted));
}

function drawSeason() {
    $('season-select').innerHTML = [...net.index.seasons].reverse().map(s => `<option value="${s}"${s === net.season ? ' selected' : ''}>`
        + seasonLabel(s) + (net.index.open && s === net.index.season ? ' so far' : '') + '</option>').join('');
    hideTooltip();
    _pinned = null;
    const file = net.files.get(net.season);
    _data = file || null;
    const state = $('season-state');
    state.hidden = !!file;
    state.textContent = file ? '' : file === null ? 'This season couldn’t be loaded.' : 'Loading…';
    ['team-card', 'land-card', 'league-tables'].forEach(id => { $(id).hidden = !file; });
    if (!file) {
        $('chord-card').hidden = true;
        _selected = null;
        return;
    }
    const codes = renderTeamGrid();
    $('chord-card').hidden = !codes.length;
    if (codes.length) {
        // The club asked for; else the standings leader on the latest season; else the first one.
        const asked = codes.includes(net.wanted) ? net.wanted : null;
        const leader = !net.wanted && net.season === net.index.season && codes.includes(net.leader) ? net.leader : null;
        selectTeam(asked || leader || codes[0], { explicit: false });
        $('topical-label').hidden = !leader;
    }
    drawLand();
    $('combos-title').textContent = 'Top 20 Assist Combos · ' + seasonText();
    $('playmakers-title').textContent = 'Top 20 Playmakers · ' + seasonText();
    renderCombosTable();
    renderPlaymakersTable();
}

// ── Team grid ────────────────────────────────────────────────────────────────
function renderTeamGrid() {
    const codes = Object.keys(_data.teams).sort((a, b) => teamName(a).localeCompare(teamName(b)));
    $('team-grid').innerHTML = codes.map(code => {
        const color = teamInk(code);
        return `<div class="team-chip" id="chip-${esc(code)}" data-team="${esc(code)}" role="button" tabindex="0" aria-pressed="false"
                     style="border-top:3px solid ${color}99">
            ${TeamLogos.html(code, { size: 28 })}
            <span class="team-chip-name">${esc(teamName(code))}</span>
        </div>`;
    }).join('') || '<p class="help-text">No assists yet.</p>';
    return codes;
}

function selectTeam(code, { explicit = true } = {}) {
    if (!_data || !_data.teams[code]) return;
    if (explicit) {
        $('topical-label').hidden = true;
        net.wanted = code;
    }
    _selected = code;
    _pinned = null;
    _club = A.clubData(_data, code);

    // Highlight chip
    document.querySelectorAll('.team-chip').forEach(c => { c.classList.remove('selected'); c.setAttribute('aria-pressed', 'false'); });
    const chip = $('chip-' + code);
    if (chip) {
        chip.classList.add('selected');
        chip.setAttribute('aria-pressed', 'true');
    }
    // Phones: centre the chip along its row (clamped; never scrolls the page vertically)
    ChipRow.centreChipOnPhone(chip);

    $('chord-title').textContent = teamName(code) + ' — Assist Network · ' + seasonText();

    // Hide player detail
    $('player-detail').classList.remove('visible');

    if (explicit) updateURL();
    renderChord(_club, code);
}

// ── Chord diagram rendering ──────────────────────────────────────────────────

function renderChord(teamData, teamCode) {
    const svg = document.getElementById('chord-svg');
    svg.innerHTML = '';
    svg.setAttribute('viewBox', '0 0 540 540');
    _lastChord = { teamData, teamCode };

    // Phones: a smaller circle with larger, horizontal names, then the viewBox is fitted to the
    // drawing, so names render at a readable size instead of ~6.6px.
    const phone = chordPhoneMq.matches;
    svg.classList.toggle('chord-phone', phone);
    const cx = 270, cy = 270;
    const outerR = phone ? 130 : 240, innerR = phone ? 117 : 220;
    const teamColor = getTeamColor(teamCode);

    // Top 8 by assist involvement
    const players = teamData.players
        .slice(0, 8)      // already most involved first
        .map(p => ({ ...p, involvement: p.ast_given + p.ast_received }));

    const playerIds = new Set(players.map(p => p.id));

    // Filter edges to only include top-8 players on both sides
    const edges = teamData.edges.filter(e => playerIds.has(e.from) && playerIds.has(e.to));

    const totalInvolvement = players.reduce((s, p) => s + p.involvement, 0);
    if (totalInvolvement === 0) {
        svg.innerHTML = '<text x="270" y="270" text-anchor="middle" fill="#8b93a1" font-size="14">No assist data</text>';
        return;
    }

    // ── Compute arc angles ───────────────────────────────────────────────────
    const GAP_DEG = 3;
    const totalGap = GAP_DEG * players.length;
    const availableDeg = 360 - totalGap;

    let angle = 0;
    const arcs = players.map(p => {
        const span = (p.involvement / totalInvolvement) * availableDeg;
        const start = angle;
        const end = angle + span;
        angle = end + GAP_DEG;
        return { ...p, startDeg: start, endDeg: end, midDeg: (start + end) / 2 };
    });

    // Player color: HSL rotation from team base hue
    const baseHue = getHue(teamColor);
    arcs.forEach((a, i) => {
        const hueOffset = (i * 37) % 360; // golden-angle-ish spread
        a.color = `hsl(${(baseHue + hueOffset) % 360}, 65%, 55%)`;
    });

    const arcById = {};
    arcs.forEach(a => { arcById[a.id] = a; });

    // ── Draw outer arcs ──────────────────────────────────────────────────────
    const arcGroup = svgEl('g', { class: 'chord-arcs' });
    arcs.forEach(a => {
        const path = describeArc(cx, cy, outerR, innerR, a.startDeg, a.endDeg);
        const el = svgEl('path', {
            d: path,
            fill: a.color,
            class: 'chord-arc',
            'data-player': a.id,
        });
        el.addEventListener('mouseenter', () => highlightPlayer(a.id, false));
        el.addEventListener('mouseleave', () => { if (_pinned !== a.id) clearHighlight(); });
        el.addEventListener('click', () => pinPlayer(a.id));
        arcGroup.appendChild(el);
    });
    svg.appendChild(arcGroup);

    // ── Draw ribbons ─────────────────────────────────────────────────────────
    const ribbonGroup = svgEl('g', { class: 'chord-ribbons' });

    // Pre-compute sub-arc positions: each edge eats a portion of the player's arc
    const arcUsed = {};
    arcs.forEach(a => { arcUsed[a.id] = a.startDeg; });

    // Sort edges by count descending so larger ribbons draw first (behind)
    const sortedEdges = [...edges].sort((a, b) => b.count - a.count);

    sortedEdges.forEach(e => {
        const fromArc = arcById[e.from];
        const toArc = arcById[e.to];
        if (!fromArc || !toArc) return;

        // Width on passer side: proportional to count / passer involvement
        const fromSpan = ((e.count / fromArc.involvement) * (fromArc.endDeg - fromArc.startDeg));
        const fromStart = arcUsed[e.from];
        const fromEnd = fromStart + fromSpan;
        arcUsed[e.from] = fromEnd;

        // Width on scorer side
        const toSpan = ((e.count / toArc.involvement) * (toArc.endDeg - toArc.startDeg));
        const toStart = arcUsed[e.to];
        const toEnd = toStart + toSpan;
        arcUsed[e.to] = toEnd;

        const d = describeRibbon(cx, cy, innerR, fromStart, fromEnd, toStart, toEnd);
        const ribbon = svgEl('path', {
            d: d,
            fill: fromArc.color,
            'fill-opacity': '0.35',
            stroke: fromArc.color,
            'stroke-width': '0.5',
            class: 'chord-ribbon',
            'data-from': e.from,
            'data-to': e.to,
        });
        ribbon.addEventListener('mouseenter', (evt) => showTooltip(e, fromArc, toArc, evt));
        ribbon.addEventListener('mousemove', (evt) => moveTooltip(evt));
        ribbon.addEventListener('mouseleave', hideTooltip);
        ribbonGroup.appendChild(ribbon);
    });
    svg.appendChild(ribbonGroup);

    // ── Draw labels ──────────────────────────────────────────────────────────
    const labelGroup = svgEl('g', { class: 'chord-labels' });
    const chordLabels = PlayerNames.chartLabels(arcs.map(a => a.name));
    arcs.forEach((a, idx) => {
        const labelR = outerR + (phone ? 8 : 14);
        const midRad = degToRad(a.midDeg);
        const x = cx + labelR * Math.cos(midRad);
        const y = cy + labelR * Math.sin(midRad);

        // Surname, or short form when two of the 8 share a surname
        const display = chordLabels[idx];

        const attrs = { x: x, y: y, 'dominant-baseline': 'central', class: 'chord-label', 'data-player': a.id, fill: a.color };
        if (phone) {
            // Horizontal: left half anchors at the end, right half at the start, top and bottom centred
            const d = ((a.midDeg % 360) + 360) % 360;
            attrs['text-anchor'] = (d < 20 || d > 340 || (d > 160 && d < 200)) ? 'middle' : (d > 180 ? 'end' : 'start');
            if (d < 20 || d > 340) attrs['dominant-baseline'] = 'auto';
            if (d > 160 && d < 200) attrs['dominant-baseline'] = 'hanging';
        } else {
            attrs['text-anchor'] = (a.midDeg > 90 && a.midDeg < 270) ? 'end' : 'start';
            const rot = (a.midDeg > 90 && a.midDeg < 270) ? a.midDeg + 180 : a.midDeg;
            attrs.transform = `rotate(${rot},${x},${y})`;
        }
        const label = svgEl('text', attrs);
        label.textContent = display;
        label.addEventListener('mouseenter', () => highlightPlayer(a.id, false));
        label.addEventListener('mouseleave', () => { if (_pinned !== a.id) clearHighlight(); });
        label.addEventListener('click', () => pinPlayer(a.id));
        labelGroup.appendChild(label);
    });
    svg.appendChild(labelGroup);

    if (phone) {
        const b = svg.getBBox();
        const pad = 6;
        if (b.width > 0) svg.setAttribute('viewBox', [b.x - pad, b.y - pad, b.width + 2 * pad, b.height + 2 * pad].join(' '));
    }
}

// Redraw when crossing the phone breakpoint (rotation, resizing a desktop window)
const chordPhoneMq = window.matchMedia('(max-width: 600px)');
let _lastChord = null;
chordPhoneMq.addEventListener('change', () => {
    if (_lastChord) renderChord(_lastChord.teamData, _lastChord.teamCode);
});

// ── SVG geometry helpers ─────────────────────────────────────────────────────

function degToRad(deg) { return (deg - 90) * Math.PI / 180; }

function polarToCart(cx, cy, r, deg) {
    const rad = degToRad(deg);
    return { x: cx + r * Math.cos(rad), y: cy + r * Math.sin(rad) };
}

function describeArc(cx, cy, outerR, innerR, startDeg, endDeg) {
    const s1 = polarToCart(cx, cy, outerR, startDeg);
    const e1 = polarToCart(cx, cy, outerR, endDeg);
    const s2 = polarToCart(cx, cy, innerR, endDeg);
    const e2 = polarToCart(cx, cy, innerR, startDeg);
    const large = (endDeg - startDeg) > 180 ? 1 : 0;
    return [
        `M ${s1.x} ${s1.y}`,
        `A ${outerR} ${outerR} 0 ${large} 1 ${e1.x} ${e1.y}`,
        `L ${s2.x} ${s2.y}`,
        `A ${innerR} ${innerR} 0 ${large} 0 ${e2.x} ${e2.y}`,
        'Z',
    ].join(' ');
}

function describeRibbon(cx, cy, r, fromStart, fromEnd, toStart, toEnd) {
    const p1 = polarToCart(cx, cy, r, fromStart);
    const p2 = polarToCart(cx, cy, r, fromEnd);
    const p3 = polarToCart(cx, cy, r, toStart);
    const p4 = polarToCart(cx, cy, r, toEnd);
    return [
        `M ${p1.x} ${p1.y}`,
        `Q ${cx} ${cy} ${p3.x} ${p3.y}`,
        `A ${r} ${r} 0 0 1 ${p4.x} ${p4.y}`,
        `Q ${cx} ${cy} ${p2.x} ${p2.y}`,
        `A ${r} ${r} 0 0 1 ${p1.x} ${p1.y}`,
        'Z',
    ].join(' ');
}

function svgEl(tag, attrs) {
    const el = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
    return el;
}

function getHue(hex) {
    const r = parseInt(hex.slice(1, 3), 16) / 255;
    const g = parseInt(hex.slice(3, 5), 16) / 255;
    const b = parseInt(hex.slice(5, 7), 16) / 255;
    const max = Math.max(r, g, b), min = Math.min(r, g, b);
    let h = 0;
    if (max !== min) {
        const d = max - min;
        if (max === r) h = ((g - b) / d + (g < b ? 6 : 0)) / 6;
        else if (max === g) h = ((b - r) / d + 2) / 6;
        else h = ((r - g) / d + 4) / 6;
    }
    return Math.round(h * 360);
}

// ── Highlight / pin ──────────────────────────────────────────────────────────

function highlightPlayer(playerId, isPinned) {
    const svg = document.getElementById('chord-svg');

    // Fade all ribbons, then highlight connected ones
    svg.querySelectorAll('.chord-ribbon').forEach(r => {
        const from = r.getAttribute('data-from');
        const to = r.getAttribute('data-to');
        if (from === playerId || to === playerId) {
            r.style.opacity = '1';
            r.setAttribute('fill-opacity', '0.55');
        } else {
            r.style.opacity = '0.08';
        }
    });

    // Fade arcs not connected to this player
    const connectedIds = new Set([playerId]);
    svg.querySelectorAll('.chord-ribbon').forEach(r => {
        const from = r.getAttribute('data-from');
        const to = r.getAttribute('data-to');
        if (from === playerId) connectedIds.add(to);
        if (to === playerId) connectedIds.add(from);
    });

    svg.querySelectorAll('.chord-arc').forEach(a => {
        a.style.opacity = connectedIds.has(a.getAttribute('data-player')) ? '1' : '0.2';
    });

    svg.querySelectorAll('.chord-label').forEach(l => {
        l.style.opacity = connectedIds.has(l.getAttribute('data-player')) ? '1' : '0.2';
    });
}

function clearHighlight() {
    if (_pinned) return; // don't clear if a player is pinned
    const svg = document.getElementById('chord-svg');
    svg.querySelectorAll('.chord-ribbon').forEach(r => {
        r.style.opacity = '';
        r.setAttribute('fill-opacity', '0.35');
    });
    svg.querySelectorAll('.chord-arc').forEach(a => { a.style.opacity = ''; });
    svg.querySelectorAll('.chord-label').forEach(l => { l.style.opacity = ''; });
}

function pinPlayer(playerId) {
    if (_pinned === playerId) {
        // Unpin
        _pinned = null;
        clearHighlight();
        document.getElementById('player-detail').classList.remove('visible');
        return;
    }
    _pinned = playerId;
    highlightPlayer(playerId, true);
    showPlayerDetail(playerId);
}

// ── Tooltip ──────────────────────────────────────────────────────────────────

function showTooltip(edge, fromArc, toArc, evt) {
    const tip = document.getElementById('chord-tooltip');
    const passer = PlayerNames.escape(PlayerNames.full(fromArc.name));
    const scorer = PlayerNames.escape(PlayerNames.full(toArc.name));

    // Compute percentages
    const passerPct = fromArc.ast_given > 0 ? (edge.count / fromArc.ast_given * 100).toFixed(1) : '0.0';
    const scorerPct = toArc.ast_received > 0 ? (edge.count / toArc.ast_received * 100).toFixed(1) : '0.0';
    const passerGP = fromArc.gp || 1;
    const perGame = (edge.count / passerGP).toFixed(1);

    tip.innerHTML = `
        <div class="tt-title">${passer} → ${scorer}</div>
        <div class="tt-row"><span class="tt-label">Assists</span><span class="tt-value">${edge.count}</span></div>
        <div class="tt-spots">${A.breakdown(edge.zones)}</div>
        <div class="tt-row"><span class="tt-label">Per game</span><span class="tt-value">${perGame}</span></div>
        <div class="tt-row"><span class="tt-label">% of ${passer}'s AST</span><span class="tt-value">${passerPct}%</span></div>
        <div class="tt-row"><span class="tt-label">% of ${scorer}'s assisted FG</span><span class="tt-value">${scorerPct}%</span></div>
    `;
    tip.style.display = 'block';
    moveTooltip(evt);
}

function moveTooltip(evt) {
    const tip = document.getElementById('chord-tooltip');
    const pad = 12;
    let x = evt.clientX + pad;
    let y = evt.clientY + pad;
    // Keep on screen
    const rect = tip.getBoundingClientRect();
    if (x + rect.width > window.innerWidth) x = Math.max(pad, evt.clientX - rect.width - pad);
    if (y + rect.height > window.innerHeight) y = evt.clientY - rect.height - pad;
    tip.style.left = x + 'px';
    tip.style.top = y + 'px';
}

function hideTooltip() {
    document.getElementById('chord-tooltip').style.display = 'none';
}

// ── Player detail card ───────────────────────────────────────────────────────

function statRow(label, value) {
    return `<div class="pd-stat-row"><span class="pd-stat-label">${label}</span><span class="pd-stat-value">${value}</span></div>`;
}

function showPlayerDetail(playerId) {
    if (!_data || !_selected) return;
    const player = _club.players.find(p => p.id === playerId);
    if (!player) return;
    const shortName = id => esc(PlayerNames.short(_data.names[id]));

    $('pd-name').textContent = PlayerNames.full(player.name);
    $('pd-badge').innerHTML = `${TeamLogos.html(_selected, { size: 16 })} ${esc(teamName(_selected))}`;

    // Assists given section
    const givenEdges = _club.edges.filter(e => e.from === playerId);
    const own = A.ownExp(_data, playerId);
    $('pd-given').innerHTML = statRow('Total', player.ast_given)
        + statRow('Per game', player.ast_per_game)
        + statRow('Unique targets', player.unique_targets)
        + (own ? statRow('Expected points per assisted basket' + (own.clubs > 1 ? ', all his clubs' : ''), own.exp.toFixed(2)) : '')
        + (player.ast_given ? `<div class="pd-spots total">Where they landed: ${A.breakdown(player.zones)}</div>` : '')
        + `<h4 style="margin-top:0.75rem;">Top Targets</h4>
        <ul class="pd-target-list">
            ${givenEdges.slice(0, 5).map(e => `<li class="pd-target"><div class="pd-line"><span>${shortName(e.to)}</span><span class="pd-stat-value">${e.count}</span></div>`
                + `<div class="pd-spots">${A.breakdown(e.zones)}</div></li>`).join('')}
        </ul>`;

    // Assists received section
    const receivedEdges = _club.edges.filter(e => e.to === playerId);
    $('pd-received').innerHTML = statRow('Assisted baskets', player.ast_received)
        + `<h4 style="margin-top:0.75rem;">Top Feeders</h4>
        <ul class="pd-target-list">
            ${receivedEdges.slice(0, 5).map(e => `<li><span>${shortName(e.from)}</span><span class="pd-stat-value">${e.count}</span></li>`).join('')}
        </ul>`;

    $('player-detail').classList.add('visible');
    $('player-detail').scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

// ── Where assists land ───────────────────────────────────────────────────────

/* Column heads; the second one is for phones. */
const LAND_HEADS = [['ast', 'AST'], ['rim', 'Rim'], ['corner', 'Corner 3'], ['above', 'Other 3'], ['mid', 'Mid-range', 'Mid'],
    ['exp', 'Expected points', 'Exp. pts']];

const both = (long, short) => (short ? `<span class="land-long">${long}</span><span class="land-short">${short}</span>` : long);
const share = x => (x === null ? '–' : Math.round(100 * x) + '%');
const landCells = r => `<td>${r.ast.toLocaleString('en-US')}</td>` + A.ZONES.map(z => `<td>${share(r[z.key])}</td>`).join('')
    + `<td class="land-exp">${r.exp === null ? '–' : r.exp.toFixed(2)}</td>`;
const playerCell = r => r.teams.map(t => TeamLogos.html(t, { size: 18 })).join('') + PlayerLinks.link(r.name, null, { code: r.id });
const teamCell = r => TeamLogos.html(r.id, { size: 18 }) + both(esc(teamName(r.id)), esc(r.id));

function landTable(rows, first, cell) {
    const head = LAND_HEADS.map(([key, long, short]) => {
        const on = net.sort.key === key;
        return `<th scope="col"${on ? ` aria-sort="${net.sort.asc ? 'ascending' : 'descending'}"` : ''}><button type="button" id="sort-${key}" data-sort="${key}">`
            + both(long, short) + (on ? (net.sort.asc ? ' ▲' : ' ▼') : '') + '</button></th>';
    }).join('');
    const body = rows.map((r, i) => `<tr class="land-row" id="land-row-${i}"><td>${cell(r)}</td>${landCells(r)}</tr>`).join('');
    return `<div class="scroll-x"><table class="land-tbl"><thead><tr><th scope="col">${first}</th>${head}</tr></thead><tbody>`
        + `<tr class="land-league"><td>League</td>${landCells(A.leagueRow(_data))}</tr>${body}</tbody></table></div>`;
}

function drawLand() {
    const open = isOpen(), players = net.tab === 'players';
    $('land-say').textContent = A.sentence(_data, seasonLabel(net.season), open);
    $('land-worth').textContent = A.worthText(_data);
    const all = A.sortRows(players ? A.playerRows(_data) : A.teamRows(_data), net.sort.key, net.sort.asc);
    const rows = players && !net.all ? all.slice(0, LAND_TOP) : all;
    let table;
    if (players && !all.length) table = `<p class="land-empty">No player has ${_data.min} or more assists${open ? ' yet' : ''}.</p>`;
    else table = landTable(rows, players ? 'Player' : 'Team', players ? playerCell : teamCell)
        + (rows.length < all.length ? `<button type="button" class="land-more" data-more>Show all ${all.length} players</button>` : '');
    $('land-table').innerHTML = table;
    $('land-note').innerHTML = '<p class="land-note">The percentages say where the assists ended up. Expected points = what an average player scores with a shot from where the basket was scored, averaged over the assisted baskets. '
        + 'AST counts the assists matched to a basket, so it can be lower than in box scores.' + (players ? ' ' + A.listedText(_data, open) : '') + '</p>'
        + '<p class="land-note">Only passes that led to a basket are counted here: a pass to a missed shot counts nowhere, so this does not measure how well a player passes. '
        + 'Teammates shape these numbers too. Older seasons recorded shot spots differently, so compare within a season. <a href="about.html#assists">How it works</a></p>';
}

function pickTab(tab) {
    net.tab = tab;
    ['players', 'teams'].forEach(t => {
        const button = $('land-tab-' + t);
        button.classList.toggle('active', t === tab);
        button.setAttribute('aria-selected', String(t === tab));
        button.setAttribute('tabindex', t === tab ? '0' : '-1');
    });
    drawLand();
}

function sortLand(key) {
    net.sort = { key, asc: net.sort.key === key ? !net.sort.asc : false };
    drawLand();
    $('sort-' + key)?.focus();
}

function showAll() {
    net.all = true;
    drawLand();
    $('land-row-' + LAND_TOP)?.querySelector('a')?.focus();   // the button is gone: go on from the first new row
}

// ── League-wide tables ───────────────────────────────────────────────────────

const COMBO_COLS = [
    { key: '#',        label: '#',       fmt: (_, i) => i + 1 },
    { key: 'passer',   label: 'Passer',  fmt: (v, i, row) => PlayerLinks.link(v, PlayerNames.short(v), {code: row.passer_id}) },
    { key: 'scorer',   label: 'Scorer',  fmt: (v, i, row) => PlayerLinks.link(v, PlayerNames.short(v), {code: row.scorer_id}) },
    { key: 'team',     label: 'Team',    fmt: v => TeamLogos.html(v, { size: 16 }) },
    { key: 'count',    label: 'AST',     fmt: v => v },
    { key: 'fg2',      label: '2PT',     fmt: v => v },
    { key: 'fg3',      label: '3PT',     fmt: v => v },
    { key: 'per_game', label: '/Game',   fmt: v => v.toFixed(2) },
];

const PLAYMAKER_COLS = [
    { key: '#',              label: '#',          fmt: (_, i) => i + 1 },
    { key: 'player',         label: 'Player',     fmt: (v, i, row) => PlayerLinks.link(v, PlayerNames.short(v), {code: row.player_id}) },
    { key: 'team',           label: 'Team',       fmt: v => TeamLogos.html(v, { size: 16 }) },
    { key: 'ast',            label: 'AST',        fmt: v => v },
    { key: 'per_game',       label: '/Game',      fmt: v => v.toFixed(1) },
    { key: 'unique_targets', label: 'Targets',    fmt: v => v },
    { key: 'top_target',     label: 'Top Target', fmt: (v, i, row) => PlayerLinks.link(v, PlayerNames.short(v), {code: row.top_target_id}) },
];

const TABLES = {
    'combos-table':     { rows: A.combos,     cols: COMBO_COLS,     sort: { key: 'count', asc: false }, pin: 'passer_id', shown: [] },
    'playmakers-table': { rows: A.playmakers, cols: PLAYMAKER_COLS, sort: { key: 'ast',   asc: false }, pin: 'player_id', shown: [] },
};

function renderCombosTable() { renderSortableTable('combos-table'); }

function renderPlaymakersTable() { renderSortableTable('playmakers-table'); }

function renderSortableTable(tableId) {
    const { rows, cols, sort } = TABLES[tableId];

    // Sort data
    const sorted = [...rows(_data)];
    const sk = sort.key;
    if (sk && sk !== '#') {
        sorted.sort((a, b) => {
            const va = a[sk], vb = b[sk];
            if (typeof va === 'number') return sort.asc ? va - vb : vb - va;
            return sort.asc ? String(va).localeCompare(String(vb)) : String(vb).localeCompare(String(va));
        });
    }
    TABLES[tableId].shown = sorted;

    const head = cols.map(c => {
        const active = sort.key === c.key ? ' sort-active' : '';
        const arrow = sort.key === c.key ? (sort.asc ? ' ▲' : ' ▼') : '';
        if (c.key === '#') return `<th>${c.label}</th>`;
        return `<th class="sortable-th${active}" data-key="${c.key}">${c.label}${arrow}</th>`;
    }).join('');
    const body = sorted.map((row, i) => `<tr data-row="${i}">` + cols.map(c => `<td>${c.fmt(row[c.key], i, row)}</td>`).join('') + '</tr>').join('');
    $(tableId).innerHTML = `<thead><tr>${head}</tr></thead><tbody>${body}</tbody>`;
}

/* A header sorts; a row opens its club with the passer pinned. */
function onTableClick(tableId, e) {
    const table = TABLES[tableId];
    const th = e.target.closest('[data-key]');
    if (th) {
        if (table.sort.key === th.dataset.key) table.sort.asc = !table.sort.asc;
        else table.sort = { key: th.dataset.key, asc: false };
        renderSortableTable(tableId);
        return;
    }
    const tr = e.target.closest('[data-row]');
    if (!tr || e.target.closest('a.player-link')) return;   // a link navigates; don't pin
    const row = table.shown[+tr.dataset.row];
    selectTeam(row.team);
    const data = _data;
    window.scrollTo({ top: 0, behavior: 'smooth' });
    setTimeout(() => { if (_data === data && _selected === row.team && _pinned === null) pinPlayer(row[table.pin]); }, 100);
}

// ── Events ───────────────────────────────────────────────────────────────────

function bind() {
    $('season-select').addEventListener('change', () => pickSeason(+$('season-select').value));
    const chip = e => e.target.closest('[data-team]');
    $('team-grid').addEventListener('click', e => { const c = chip(e); if (c) selectTeam(c.dataset.team); });
    $('team-grid').addEventListener('keydown', e => {
        const c = chip(e);
        if (!c || (e.key !== 'Enter' && e.key !== ' ')) return;
        e.preventDefault();
        selectTeam(c.dataset.team);
    });
    $('land-tabs').addEventListener('click', e => { const t = e.target.closest('[data-tab]'); if (t) pickTab(t.dataset.tab); });
    $('land-table').addEventListener('click', e => {
        const head = e.target.closest('[data-sort]');
        if (head) sortLand(head.dataset.sort);
        else if (e.target.closest('[data-more]')) showAll();
    });
    Object.keys(TABLES).forEach(id => $(id).addEventListener('click', e => onTableClick(id, e)));
}
