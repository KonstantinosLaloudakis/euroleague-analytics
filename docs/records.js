// records.js
// Top-25 lists precomputed by build_player_pages.py for each career minimum (player_pages.records_rankings).
const DATA_URL      = 'data/current/records.json';
const MIN_GP_SEASON = 15;
const TOP_INITIAL   = 10;
const TOP_EXTENDED  = 25;
const LAZY_URLS     = {
    comebacks: 'data/current/comebacks.json',
    highs:     'data/current/game_highs.json',
    winners:   'data/current/game_winners.json',
};
// Game Highs has two files: the players' (LAZY_URLS.highs) and, on the first click on Teams, the teams'.
const TEAM_HIGHS_URL = 'data/current/team_highs.json';
const VENUES         = [['all', 'All'], ['home', 'Home'], ['away', 'Away']];
const PHASE_LABEL   = { RS: 'RS', TS: 'Top 16', PO: 'Playoffs', PI: 'Play-In', FF: 'Final Four' };

let _data        = null; // records.json — reused on filter changes, no re-fetch
let _activeTab   = 'scoring';
let _minGpCareer = 100;
let _lazy        = {};   // tab key -> JSON (or {error:true}), loaded on first tab click
let _highsWho    = 'players';   // Game Highs: 'players' or 'teams', and the teams' venue
let _venue       = 'all';
let _teamHighs   = null;        // team_highs.json (or {error:true})
let _teamLoad    = null;

const TABS = [
    { key: 'scoring',    label: 'Scoring',    careerLabel: 'Career Points',   careerSub: 'Accumulated total',   avgLabel: 'Career Avg PPG', avgSub: 'GP-weighted average', avgStat: 'ppg',     avgFmt: v => v.toFixed(1), seasonLabel: 'Best Season PPG', seasonSub: 'Per-game average',   fmtC: v => Math.round(v).toLocaleString(), fmtS: v => v.toFixed(1) },
    { key: 'playmaking', label: 'Playmaking', careerLabel: 'Career Assists',  careerSub: 'Accumulated total',   avgLabel: 'Career Avg APG', avgSub: 'GP-weighted average', avgStat: 'apg',     avgFmt: v => v.toFixed(1), seasonLabel: 'Best Season APG', seasonSub: 'Per-game average',   fmtC: v => Math.round(v).toLocaleString(), fmtS: v => v.toFixed(1) },
    { key: 'rebounding', label: 'Rebounding', careerLabel: 'Career Rebounds', careerSub: 'Accumulated total',   avgLabel: 'Career Avg RPG', avgSub: 'GP-weighted average', avgStat: 'rpg',     avgFmt: v => v.toFixed(1), seasonLabel: 'Best Season RPG', seasonSub: 'Per-game average',   fmtC: v => Math.round(v).toLocaleString(), fmtS: v => v.toFixed(1) },
    { key: 'defense',    label: 'Defense',    careerLabel: 'Career Steals',   careerSub: 'Accumulated total',   avgLabel: 'Career Avg SPG', avgSub: 'GP-weighted average', avgStat: 'spg',     avgFmt: v => v.toFixed(1), seasonLabel: 'Best Season SPG', seasonSub: 'Per-game average',   fmtC: v => Math.round(v).toLocaleString(), fmtS: v => v.toFixed(1) },
    { key: 'efficiency', label: 'Efficiency', careerLabel: 'Career Avg PIR',  careerSub: 'GP-weighted average', avgLabel: 'Career Avg 2P%', avgSub: 'All makes ÷ all attempts', avgStat: 'fg2_pct', avgFmt: v => v.toFixed(1) + '%', seasonLabel: 'Best Season PIR', seasonSub: 'Per-game average',   fmtC: v => v.toFixed(1),                   fmtS: v => v.toFixed(1) },
    { key: 'comebacks',  label: 'Comebacks' },
    { key: 'highs',      label: 'Game Highs' },
    { key: 'winners',    label: 'Game-Winners' },
];

// ── Entry point ────────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', async () => {
    try {
        [_data] = await Promise.all([fetch(DATA_URL).then(r => r.json()), SeasonLinks.ready]);
    } catch (e) {
        console.error('records data load failed', e);
        document.getElementById('records-content').innerHTML = ErrorState.loadFailed();
        return;
    }
    document.title = 'All-Time Records — EuroLeague Analytics';
    renderPage();
});

// ── Rankings for one career minimum, from the precomputed lists ─────────────────
function computeRankings(data, minGpCareer) {
    const career = data.career[String(minGpCareer)];
    const player = code => { const [name, seasons, gp] = data.players[code]; return { code, name, seasons, gp }; };
    // a third value: the games that count, where the list counts fewer than the career has
    const careerRows = rows => rows.map(([code, value, gp]) => ({ ...player(code), value, ...(gp != null && { gp }) }));
    const seasonRows = rows => rows.map(([code, season, team_code, team_name, gp, value, comp]) =>
        ({ code, name: data.players[code][0], season, team_code, team_name, gp, value, comp }));
    const out = {};
    for (const cat of Object.keys(career)) {
        out[cat] = { career: careerRows(career[cat].career), avg: careerRows(career[cat].avg), season: seasonRows(data.season[cat]) };
    }
    return out;
}

// ── Render full page ───────────────────────────────────────────────────────────
function renderPage() {
    const tabButtons = TABS.map(t =>
        `<button class="cat-tab${t.key === _activeTab ? ' active' : ''}" data-tab="${t.key}">${t.label}</button>`
    ).join('');
    const content = document.getElementById('records-content');

    const lazyRender = { comebacks: renderComebacks, highs: highsTab, winners: renderWinners }[_activeTab];
    if (lazyRender) {
        content.innerHTML = `<div class="cat-tabs">${tabButtons}</div>${lazyRender(_lazy[_activeTab])}`;
    } else {
        content.innerHTML = `<div class="cat-tabs">${tabButtons}</div>${tabHtml(_data, _activeTab, _minGpCareer)}`;

        document.getElementById('min-gp-select').addEventListener('change', e => {
            _minGpCareer = Number(e.target.value);
            renderPage();
        });
    }

    if (_activeTab === 'highs') bindHighsSwitches();

    document.querySelectorAll('.cat-tab').forEach(btn => {
        btn.addEventListener('click', async () => {
            const key = btn.dataset.tab;
            // Player links in these tabs need the link index (PlayerLinks), so wait for it too.
            if (LAZY_URLS[key] && !_lazy[key]) [_lazy[key]] = await Promise.all([loadJson(LAZY_URLS[key]), PlayerLinks.ready]);
            _activeTab = key;
            renderPage();
        });
    });

    document.querySelectorAll('.show-more-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            btn.closest('.record-card').querySelectorAll('tr.hidden').forEach(tr => tr.classList.remove('hidden'));
            btn.remove();
        });
    });
}

// ── One category tab: the filter line and its three cards ─────────────────────
function tabHtml(data, tabKey, minGp) {
    const tab   = TABS.find(t => t.key === tabKey);
    const lists = computeRankings(data, minGp)[tabKey];
    const supro = data.suproleague || [];
    // The SuproLeague and FIBA's seasons have no PIR: the PIR lists carry neither the mark nor the note and say since
    // when they count; the 2P% card beside them has both.
    const pir   = tabKey === 'efficiency';
    // the career cards' note goes by what the lists cover
    const note  = totalsNote([{ season: data.first_season },
        ...(supro.length ? [{ season: SUPRO.season, comp: SUPRO.comp }] : [])]);
    const pirNote = pir ? sinceNote('PIR', data.first_season) : '';
    const option = (value, text) => `<option value="${value}"${minGp === value ? ' selected' : ''}>${text}</option>`;
    return `
    <div class="filter-row">
      <span>Career minimum:</span>
      <select id="min-gp-select" aria-label="Career minimum">
        ${option(50, '50 GP')}
        ${option(100, '100 GP')}
        ${option(200, '200 GP')}
        ${option(0, 'No minimum')}
      </select>
      <span class="filter-legend">· Seasons since ${seasonLbl(data.first_season)} &nbsp;·&nbsp; Career totals = sums of the games &nbsp;·&nbsp; Career averages = GP-weighted (2P% = makes ÷ attempts) &nbsp;·&nbsp; Season min: ${MIN_GP_SEASON} GP</span>
    </div>
    <div class="records-grid">
      ${renderCard(lists.career, tab.careerLabel, tab.careerSub, 'career', tab.fmtC, pir ? [] : supro, pir ? pirNote : note)}
      ${renderCard(lists.avg,    tab.avgLabel,    tab.avgSub,    'avg',    tab.avgFmt, supro, note)}
      ${renderCard(lists.season, tab.seasonLabel, tab.seasonSub, 'season', tab.fmtS, [], pirNote)}
    </div>`;
}

// ── Render one record card ─────────────────────────────────────────────────────
// supro: the codes of the players whose career includes the SuproLeague
function renderCard(rows, title, sub, type, fmt, supro = [], note = '') {
    const rankCls  = i => i === 0 ? 'rank-1' : i === 1 ? 'rank-2' : i === 2 ? 'rank-3' : '';
    const valCls   = type === 'season' ? 'val-season' : type === 'avg' ? 'val-avg' : 'val-career';
    const titleCls = type; // 'career' | 'avg' | 'season'
    const isCareer = type !== 'season';
    const statWord = title.split(' ').pop();

    const thead = isCareer
        ? `<tr><th>#</th><th>Player</th><th>Seasons</th><th>GP</th><th>${statWord}</th></tr>`
        : `<tr><th>#</th><th>Player · Season</th><th>Team</th><th>GP</th><th>${statWord}</th></tr>`;

    const trows = rows.map((r, i) => {
        const cls = [rankCls(i), i >= TOP_INITIAL ? 'hidden' : ''].filter(Boolean).join(' ');
        const year   = parseInt(r.season, 10);
        const meta   = !isCareer ? seasonLink(year, r.comp ? seasonName(year, r.comp) : r.season, r.comp) + fibaTag(year)
            : metaParts([`${r.seasons} season${r.seasons !== 1 ? 's' : ''}`, supro.includes(r.code) ? SUPRO.name : '']);
        const col3   = isCareer ? r.seasons : (r.team_name || r.team_code || '—');
        return `<tr class="${cls}">
          <td class="${rankCls(i)}">${i + 1}</td>
          <td>
            <span class="p-name"><a class="player-link" href="player.html?code=${r.code}">${PlayerNames.responsiveHtml(r.name)}</a></span>
            <span class="p-meta${isCareer ? ' meta-line' : ''}">${meta}</span>
          </td>
          <td>${col3}</td>
          <td>${r.gp}</td>
          <td class="${valCls}">${fmt(r.value)}</td>
        </tr>`;
    }).join('');

    const showMore = rows.length > TOP_INITIAL
        ? `<button class="show-more-btn">Show top ${Math.min(rows.length, TOP_EXTENDED)} ↓</button>`
        : '';

    return `
    <div class="record-card">
      <div class="record-card-header">
        <span class="rch-title ${titleCls}">${title}</span>
        <span class="rch-sub">${sub}</span>
      </div>${note ? `
      <p class="supro-note supro-inset">${note}</p>` : ''}
      <table class="lb-table pl-table">
        <thead>${thead}</thead>
        <tbody>${trows}</tbody>
      </table>
      ${showMore}
    </div>`;
}


// ── Lazy-loaded game-record tabs ───────────────────────────────────────────────
async function loadJson(url) {
    try {
        const r = await fetch(url);
        if (!r.ok) throw new Error(r.status);
        return await r.json();
    } catch {
        return { error: true };
    }
}

function errorMsg(what)     { console.error(`records: could not load ${what} data`); return ErrorState.loadFailed(); }
function legend(html)       { return `<div class="filter-row"><span class="filter-legend">${html}</span></div>`; }
function sinceLabel(d)      { return d.seasons && d.seasons.length ? seasonLbl(d.seasons[0]) : ''; }
function rankCls(r)         { return r.rank === 1 ? 'rank-1' : r.rank === 2 ? 'rank-2' : r.rank === 3 ? 'rank-3' : ''; }
function rowCls(r, i)       { return [r.rank ? rankCls(r) : '', i >= TOP_INITIAL ? 'hidden' : ''].filter(Boolean).join(' '); }
function rankCell(r)        { return `<td class="${rankCls(r)}">${r.tied ? 'T-' : ''}${r.rank}</td>`; }
function newTag(season, cur){ return season === cur ? '<span class="cb-new">NEW</span>' : ''; }
function emptyRow(cols)     { return `<tr><td colspan="${cols}" class="p-meta">No qualifying games yet</td></tr>`; }

function replayLink(r, label, title) {
    return r.has_replay
        ? `<a href="replay.html?season=${r.season}&game=${r.gamecode}" title="${title} · open replay">${label}</a>`
        : `<span title="${title}">${label}</span>`;
}

function playerLink(r) {
    const name = r.player_name ? PlayerNames.responsiveHtml(r.player_name) : esc(r.player || '—');
    return r.player && PlayerLinks.url(null, { code: r.player }) ? `<a class="player-link" href="player.html?code=${encodeURIComponent(r.player)}">${name}</a>` : name;
}

/* The season's label, linked to its page where it has one. */
function seasonLink(season, label, comp) {
    return label ? SeasonLinks.link(season, esc(label), undefined, comp) : '';
}

/* Beside the season of a game or a season row of FIBA's. */
function fibaTag(season) { return isFiba(season) ? ` ${FIBA_MARK}` : ''; }

/* On a list that leaves out the seasons without `what`, where the data goes back further. */
function sinceNote(what, first) { return isFiba(first) ? `${what} since ${seasonLabel(FIRST_BOX_SEASON)}` : ''; }

/* The line under a name, one span for each part: the separators come from records.html, and a phone has none. */
function metaParts(parts) {
    return parts.filter(Boolean).map(p => `<span>${p}</span>`).join('');
}

function showMoreBtn(n, all) {
    if (n <= TOP_INITIAL) return '';
    return `<button class="show-more-btn">${all ? `Show all ${n}` : `Show top ${Math.min(n, TOP_EXTENDED)}`} ↓</button>`;
}

function cardShell(title, sub, titleCls, tableCls, thead, trows, showMore) {
    return `
    <div class="record-card">
      <div class="record-card-header">
        <span class="rch-title ${titleCls}">${title}</span>
        <span class="rch-sub">${sub}</span>
      </div>
      <table class="lb-table ${tableCls}">
        <thead>${thead}</thead>
        <tbody>${trows}</tbody>
      </table>
      ${showMore}
    </div>`;
}

// ── Comebacks tab ──────────────────────────────────────────────────────────────
function renderComebacks(d) {
    if (d.error) return errorMsg('comeback');
    return legend(`Largest deficit the eventual winner faced &nbsp;·&nbsp; ${d.games_scanned.toLocaleString()} games since ${sinceLabel(d)} &nbsp;·&nbsp; click a game for its replay`) + `
    <div class="records-grid game-grid">
      ${renderComebackCard(d.overall,        'Biggest Comebacks',     'Any point in the game',         'comeback', d.current_season)}
      ${renderComebackCard(d.fourth_quarter, '4th-Quarter Comebacks', 'Deficit faced in Q4 or OT',     'q4',       d.current_season)}
      ${renderComebackCard(d.postseason,     'Playoffs & Final Four', 'Playoffs, Play-In, Final Four', 'post',     d.current_season)}
    </div>`;
}

function renderComebackCard(rows, title, sub, titleCls, current) {
    const trows = rows.length ? rows.map((r, i) => {
        const sep  = r.home ? 'vs' : '@';
        const game = replayLink(r, `${esc(teamName(r.winner, r.winner_name))} ${sep} ${esc(teamName(r.loser, r.loser_name))}`, esc(`${r.winner_name} ${sep} ${r.loser_name}`));
        const meta = metaParts([seasonLink(r.season, r.season_label), stageLabel(r)]);
        return `<tr class="${rowCls(r, i)}">
          ${rankCell(r)}
          <td>
            <span class="p-name">${game}${newTag(r.season, current)}</span>
            <span class="p-meta meta-line">${meta}</span>
          </td>
          <td class="val-deficit">${r.deficit}
            <span class="p-meta">trailed <span>${r.trailing} ·</span> <span>${periodLabel(r.quarter)} ${clockLabel(r.clock)}</span></span>
          </td>
          <td>${r.final}${r.ot ? ' OT' : ''}</td>
        </tr>`;
    }).join('') : emptyRow(4);
    return cardShell(title, sub, titleCls, 'cb-table',
        '<tr><th>#</th><th>Game</th><th>Deficit</th><th>Final</th></tr>', trows, showMoreBtn(rows.length, false));
}

// ── Game Highs tab ─────────────────────────────────────────────────────────────
// own: the card's stat is added to the small line under the value; finder: the Game Finder's name for the stat
const HIGH_CARDS = [
    { key: 'points',   title: 'Points',   unit: 'PTS', finder: 'pts',  cls: 'career' },
    { key: 'rebounds', title: 'Rebounds', unit: 'REB', finder: 'reb',  cls: 'avg' },
    { key: 'assists',  title: 'Assists',  unit: 'AST', finder: 'ast',  cls: 'season' },
    { key: 'threes',   title: 'Threes',   unit: '3PM', finder: 'fg3m', cls: 'q4', own: true },
    { key: 'steals',   title: 'Steals',   unit: 'STL', finder: 'stl',  cls: 'career', own: true },
    { key: 'blocks',   title: 'Blocks',   unit: 'BLK', finder: 'blk',  cls: 'avg', own: true, since: 'Blocks' },
    { key: 'pir',      title: 'PIR',      unit: 'PIR', finder: 'pir',  cls: 'post', since: 'PIR' },
];

// The Players / Teams switch above the cards, and All / Home / Away under Teams.
function highsTab(players) {
    const group = (label, name, options, chosen) =>
        `<div class="view-toggle" role="group" aria-label="${label}">${options.map(([key, text]) =>
            `<button type="button" id="hi-${name}-${key}" aria-pressed="${key === chosen}">${text}</button>`).join('')}</div>`;
    const teams = _highsWho === 'teams';
    const switches = group('Whose games', 'who', [['players', 'Players'], ['teams', 'Teams']], _highsWho)
        + (teams ? group('Venue', 'venue', VENUES, _venue) : '');
    const body = !teams ? renderHighs(players)
        : _teamHighs ? teamHighsBody() : '<p class="hi-loading" role="status">Loading…</p>';
    return `<div class="hi-switches">${switches}</div>${body}`;
}

// A list that cannot be drawn (a file or a script of an older visit) ends in the error box.
function teamHighsBody() {
    try {
        return renderTeamHighs(_teamHighs, _venue);
    } catch (e) {
        console.error(e);
        _teamHighs = { error: true };
        return renderTeamHighs(_teamHighs, _venue);
    }
}

function bindHighsSwitches() {
    const bind = (id, choose) => document.getElementById(id).addEventListener('click', () => {
        choose();
        redraw({ id });
        if (_highsWho === 'teams') return loadTeamHighs();
    });
    for (const who of ['players', 'teams']) bind(`hi-who-${who}`, () => { _highsWho = who; });
    if (_highsWho === 'teams') for (const [venue] of VENUES) bind(`hi-venue-${venue}`, () => { _venue = venue; });
}

// Draws the page again; the focus goes back to the switch or category tab that had it.
function redraw(focused) {
    const { id, dataset } = focused || {};
    renderPage();
    const el = id ? document.getElementById(id)
        : dataset && dataset.tab && document.querySelector(`.cat-tab[data-tab="${dataset.tab}"]`);
    if (el) el.focus();
}

function loadTeamHighs() {
    // ClubLinks is read inside the chain: without that script the error box, not "Loading…" for ever
    return _teamLoad || (_teamLoad = new Promise(done => done(Promise.all([loadJson(TEAM_HIGHS_URL), ClubLinks.ready])))
        .then(([d]) => d, e => { console.error(e); return { error: true }; })
        .then(d => {
            _teamHighs = d;
            if (_activeTab === 'highs' && _highsWho === 'teams') redraw(document.activeElement);
        }));
}

function highsLegend(d, notes = '') {
    return legend(`Single-game bests from the box scores &nbsp;·&nbsp; ${d.games_scanned.toLocaleString()} games since ${sinceLabel(d)} &nbsp;·&nbsp; click a game for its replay (from ${seasonLabel(FIRST_PBP_SEASON)})${notes}`);
}

function cardNote(c, d) { return c.since ? sinceNote(c.since, d.seasons && d.seasons[0]) : ''; }
function cardSub(note)  { return note ? `Single game · ${note}` : 'Single game'; }
function highSeason(r)  { return seasonLink(r.season, r.comp ? seasonName(r.season, r.comp) : r.season_label, r.comp) + fibaTag(r.season); }
function highValue(r, c) {
    return `<td class="val-deficit">${r.value}
            <span class="p-meta stat-line">${lineSummary(r.line, c)}</span>
          </td>`;
}

function renderHighs(d) {
    if (d.error) return errorMsg('game-high');
    const cards = HIGH_CARDS.filter(c => d[c.key]);   // a cached file may lack the newer lists
    return highsLegend(d) +
        `<div class="records-grid game-grid">${cards.map(c => renderHighCard(d[c.key], c, d.current_season, cardNote(c, d))).join('')}</div>`;
}

function renderTeamHighs(d, venue) {
    if (d.error) return errorMsg('team game-high');
    const lists = d[venue];
    const cards = HIGH_CARDS.filter(c => lists[c.key]);
    const notes = `<br>Team rebounds before ${seasonLabel(FIRST_BOX_SEASON)} and in the ${SUPRO.name} add up the players' figures, so they are slightly low.`
        + ` Some games before ${seasonLabel(FIRST_BOX_SEASON + 1)} have no team figures but the score, so they count only for points.`
        + (venue === 'all' ? '' : ` ${NEUTRAL_NOTE}`);
    return highsLegend(d, notes) +
        `<div class="records-grid game-grid">${cards.map(c => renderTeamCard(lists[c.key], c, venue, d.current_season, cardNote(c, d))).join('')}</div>`;
}

// The Game Finder's list of all team games, sorted by the card's stat (the club pages have the same for one club).
function teamFinderUrl(key, venue) {
    return `finder.html?who=team${venue === 'all' ? '' : `&ha=${venue}`}&sort=${key}:desc`;
}

function lineSummary(line, c) {
    const parts = [`${line.points} PTS`, `${line.rebounds ?? '–'} REB`, `${line.assists ?? '–'} AST`];
    if (c.own) parts.push(`${line[c.key] ?? '–'} ${c.unit}`);
    parts.push(`${line.pir ?? '–'} PIR`);
    return parts.map(p => `<span>${p}</span>`).join(' ');   // the dots come from records.html
}

function renderHighCard(rows, c, current, note) {
    const trows = rows.length ? rows.map((r, i) => {
        const sep  = r.home ? 'vs' : '@';
        const game = replayLink(r, `${sep} ${esc(teamName(r.opp))}`, esc(`${teamName(r.team)} ${sep} ${teamName(r.opp)}`));
        const meta = metaParts([esc(teamName(r.team)), highSeason(r), stageLabel(r)]);
        return `<tr class="${rowCls(r, i)}">
          ${rankCell(r)}
          <td>
            <span class="p-name">${playerLink(r)}${newTag(r.season, current)}</span>
            <span class="p-meta meta-line">${meta}</span>
          </td>
          <td>
            <span class="p-name">${game}</span>
            <span class="p-meta">${r.won ? 'W' : 'L'} ${r.final}${r.ot ? ' OT' : ''}</span>
          </td>
          ${highValue(r, c)}
        </tr>`;
    }).join('') : emptyRow(4);
    return cardShell(c.title, cardSub(note), c.cls, 'gr-table hi-table',
        `<tr><th>#</th><th>Player</th><th>Game</th><th>${c.unit}</th></tr>`, trows, showMoreBtn(rows.length, false));
}

function renderTeamCard(rows, c, venue, current, note) {
    const trows = rows.length ? rows.map((r, i) => {
        const sep  = r.home || r.phase === 'FF' ? 'vs' : '@';   // the Final Four is on neutral ground
        const game = replayLink(r, `${sep} ${esc(teamName(r.opp))}`, esc(`${teamName(r.team)} ${sep} ${teamName(r.opp)}`));
        const ot   = overtimeText(r.ot).replace(' ', '\u00a0');   // the score may wrap, "3 OT" may not
        return `<tr class="${rowCls(r, i)}">
          ${rankCell(r)}
          <td>
            <span class="p-name">${ClubLinks.link(r.team, r.season, esc(teamName(r.team)))}${newTag(r.season, current)}</span>
            <span class="p-meta meta-line">${metaParts([highSeason(r), stageLabel(r)])}</span>
          </td>
          <td>
            <span class="p-name">${game}</span>
            <span class="p-meta">${r.won ? 'W' : 'L'} ${r.final}${ot ? ` ${ot}` : ''}</span>
          </td>
          ${highValue(r, c)}
        </tr>`;
    }).join('') : emptyRow(4);
    const all = `<a class="finder-all" href="${teamFinderUrl(c.finder, venue).replace(/&/g, '&amp;')}" aria-label="All games sorted by ${c.title}">All games</a>`;
    return cardShell(c.title, cardSub(note), c.cls, 'gr-table hi-table th-table',
        `<tr><th>#</th><th>Team</th><th>Game</th><th>${c.unit}</th></tr>`, trows, showMoreBtn(rows.length, false) + all);
}

// ── Game-Winners tab ───────────────────────────────────────────────────────────
function renderWinners(d) {
    if (d.error) return errorMsg('game-winner');
    return legend(`Made field goals in the last ${d.window_seconds} seconds of the 4th quarter or OT that gave the winner the lead for good &nbsp;·&nbsp; ${d.all.length} since ${sinceLabel(d)}`) + `
    <div class="records-grid game-grid">
      ${renderShotCard(d.all,            'All Game-Winners', 'Newest first',  'comeback', d.current_season)}
      ${renderShotCard(d.buzzer_beaters, 'Buzzer-Beaters',   '0:01 or less',  'q4',       d.current_season)}
      ${renderLeadersCard(d.leaders, `Since ${sinceLabel(d)}`)}
    </div>`;
}

function renderShotCard(rows, title, sub, titleCls, current) {
    const trows = rows.length ? rows.map((r, i) => {
        const sep    = r.home ? 'vs' : '@';
        const game   = replayLink(r, esc(`${teamName(r.team)} ${sep} ${teamName(r.opp)}`), esc(`${teamName(r.team)} ${sep} ${teamName(r.opp)}`));
        const meta   = metaParts([game, seasonLink(r.season, r.season_label), stageLabel(r)]);
        const buzzer = r.buzzer ? '<span class="gw-buzzer">BUZZER</span>' : '';
        return `<tr class="${rowCls(r, i)}">
          <td>
            <span class="p-name">${playerLink(r)}${newTag(r.season, current)}</span>
            <span class="p-meta meta-line">${meta}</span>
          </td>
          <td>
            <span class="p-name">${r.shot} · ${periodLabel(r.quarter)} ${clockLabel(r.clock)}${buzzer}</span>
            <span class="p-meta">go-ahead ${r.after} · final ${r.final}${r.ot ? ' OT' : ''}</span>
          </td>
        </tr>`;
    }).join('') : emptyRow(2);
    return cardShell(title, sub, titleCls, 'gw-table',
        '<tr><th>Shooter</th><th>Shot</th></tr>', trows, showMoreBtn(rows.length, true));
}

function renderLeadersCard(rows, sub) {
    const trows = rows.length ? rows.map((r, i) => `<tr class="${rowCls(r, i)}">
          ${rankCell(r)}
          <td>
            <span class="p-name">${playerLink(r)}</span>
            <span class="p-meta">last ${r.last_season_label}</span>
          </td>
          <td class="val-deficit">${r.count}</td>
          <td>${r.buzzer_count}</td>
        </tr>`).join('') : emptyRow(4);
    return cardShell('Most Game-Winners', sub, 'post', 'gr-table',
        '<tr><th>#</th><th>Player</th><th>GW</th><th>Buzzer</th></tr>', trows, showMoreBtn(rows.length, false));
}

function seasonLbl(s)   { return `${s}-${String(s + 1).slice(-2)}`; }
function periodLabel(q) { return q == null ? '' : q <= 4 ? `Q${q}` : `OT${q - 4}`; }
function clockLabel(c)  { return c ? String(c).replace(/^0(?=\d:)/, '') : ''; }
function teamName(code, fallback) {
    return (typeof TEAM_NAMES !== 'undefined' && TEAM_NAMES[code]) || fallback || code || '—';
}
function esc(s)         { return String(s).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;'); }
function stageLabel(r) {
    const name = PHASE_LABEL[r.phase] || r.phase || '';
    return (r.phase === 'RS' || r.phase === 'TS') && r.round != null ? `${name} R${r.round}` : name;
}
