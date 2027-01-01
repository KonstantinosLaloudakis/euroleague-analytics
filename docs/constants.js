/**
 * constants.js — Shared constants and utilities for EuroLeague Analytics
 * Single source of truth: include via <script src="constants.js"> before page JS.
 */
'use strict';

// ── Team lookup tables ───────────────────────────────────────────────────
const TEAM_COLORS = {
    // Current season
    IST:'#E30613', BAS:'#B50031',
    RED:'#CC0000', MIL:'#C8102E', BAR:'#004D98', MUN:'#0066B2',
    ULK:'#003366', ASV:'#222222', TEL:'#F6C300', OLY:'#E2001A',
    PAN:'#007F3D', PAR:'#333333', PRS:'#1a1a2e', MAD:'#6d4c94',
    PAM:'#EB7622', VIR:'#1a1a1a', ZAL:'#006233', DUB:'#555555',
    HTA:'#cc0000', BES:'#d9d9d9',
    // Historical
    BER:'#005CA9', MCO:'#D4AF37',
    BAM:'#8B0000', CED:'#F47B20', CIB:'#003DA5', CSK:'#CC0000',
    DAR:'#00843D', DYR:'#0047AB', GAL:'#FF6600', KHI:'#FFCC00',
    LIE:'#1A5C2A', LJU:'#00843D', MAL:'#007848', ROM:'#FFD700',
    SIE:'#003399', SOP:'#004F9E', UNK:'#00573F',
    BIL:'#1B1B1B', TIV:'#006847',
    // Seasons before 2007-08 only
    AEK:'#FFD100', COL:'#D2001E', DYN:'#0057B8', EST:'#1E4FA3', FOR:'#1D4289', FRA:'#00A3E0', JER:'#D71920',
    LON:'#5B2A86', LUG:'#8C8C8C', MES:'#00965E', NAP:'#12A0D7', OOS:'#FFD200', OVA:'#00A19A', PAO:'#4D4D4D',
    PAU:'#00954C', PEM:'#7A1FA2', PER:'#0A67B1', PES:'#C8102E', PET:'#B08D57', TRE:'#00A651', UKS:'#6A1B9A',
    VER:'#FFCD00', WRO:'#00843D', ZAD:'#0072CE',
    IRA:'#1565C0', LEV:'#E32219', LUL:'#F28C00', RAA:'#00838F', SPL:'#F2C500',
    ARI:'#C9A100', BUD:'#1E3A8A', CHA:'#00796B', CHO:'#9C1B30', CTU:'#1976D2', JOV:'#007A33', LMG:'#00693E', NIO:'#B22222',
    ANB:'#0B5FA5', ANT:'#B71C1C', BEN:'#E83030', BUR:'#00695C', CAS:'#1A237E', DHE:'#EF6C00', FCP:'#00428C',
    GKI:'#4A148C', KAL:'#0277BD', LAS:'#2E7D32', MAN:'#D32F2F', PBR:'#283593', SAR:'#AD1457', SEV:'#388E3C',
    SMR:'#5D4037', TTK:'#00838F', VAR:'#C62828',
};

const TEAM_NAMES = {
    // Current season
    IST:'Anadolu Efes', BAS:'Baskonia',
    RED:'Crvena Zvezda', MIL:'EA7 Milan', BAR:'FC Barcelona', MUN:'Bayern Munich',
    ULK:'Fenerbahce', ASV:'ASVEL', TEL:'Maccabi Tel Aviv', OLY:'Olympiacos',
    PAN:'Panathinaikos', PAR:'Partizan', PRS:'Paris Basketball', MAD:'Real Madrid',
    PAM:'Valencia Basket', VIR:'Virtus Bologna', ZAL:'Zalgiris', DUB:'Dubai Basketball',
    HTA:'Hapoel Tel Aviv', BES:'Besiktas Istanbul',
    // Historical
    BER:'ALBA Berlin', MCO:'AS Monaco',
    BAM:'Brose Bamberg', CED:'Cedevita Zagreb', CIB:'Cibona Zagreb', CSK:'CSKA Moscow',
    DAR:'Darussafaka', DYR:'Zenit St Petersburg', GAL:'Galatasaray', KHI:'Khimki',
    LIE:'Lietuvos Rytas', LJU:'Olimpija Ljubljana', MAL:'Unicaja Malaga', ROM:'Virtus Roma',
    SIE:'Montepaschi Siena', SOP:'Asseco Prokom', UNK:'UNICS Kazan',
    BIL:'Bilbao Basket', CHL:'Elan Chalon', ZGO:'Turow Zgorzelec', BUD:'Buducnost', CAN:'Gran Canaria', GSS:'Zielona Gora',
    KLA:'Neptunas Klaipeda', LEM:'Le Mans', LMG:'Limoges', NAN:'SLUC Nancy',
    NIK:'Budivelnik Kyiv', NOV:'Nizhny Novgorod', NTR:'Nanterre', ROA:'Roanne',
    STR:'Strasbourg', TIV:'Lokomotiv Kuban',
    ARI:'Aris', AVE:'Avellino', CHA:'Charleroi', CHO:'Cholet', CTU:'Cantu',
    JOV:'Joventut', KSK:'Karsiyaka', MAR:'Maroussi', NIO:'Panionios', OLD:'Oldenburg',
    ORL:'Orleans', SAS:'Dinamo Sassari', ZAG:'KK Zagreb',
    // Seasons before 2007-08 only; as player_games.CLUB_NAMES
    AEK:'AEK Athens', COL:'Cologne', DYN:'Dynamo Moscow', EST:'Estudiantes', FOR:'Fortitudo Bologna',
    FRA:'Skyliners Frankfurt', JER:'Hapoel Jerusalem', LON:'London Towers', LUG:'Lugano', MES:'Krka Novo Mesto',
    NAP:'Napoli', OOS:'Oostende', OVA:'Ovarense', PAO:'PAOK', PAU:'Pau-Orthez', PEM:'Ural Great Perm',
    PER:'Peristeri', PES:'Pesaro', PET:'St. Petersburg Lions', TRE:'Treviso', UKS:'Ulker', VER:'Verona',
    WRO:'Slask Wroclaw', ZAD:'Zadar',
    IRA:'Iraklis', LEV:'Bayer Leverkusen', LUL:'Plannja Lulea', RAA:'Maccabi Raanana', SPL:'Split',
    // In FIBA's seasons only (before 2000-01)
    ANB:'Antibes', ANT:'Antwerp', BEN:'Benfica', BUR:'Tofas Bursa', CAS:'Caserta', DHE:'Den Helder',
    FCP:'Porto', GKI:'Guildford Kings', KAL:'Kalev Tallinn', LAS:'Pivovarna Lasko', MAN:'Manresa',
    PBR:'Paris Basket Racing', SAR:'Avtodor Saratov', SEV:'Caja San Fernando Sevilla', SMR:'Samara',
    TTK:'Turk Telekom', VAR:'Varese',
};

// ── Team home-arena timezones (IANA) ────────────────────────────────────
// Used to convert Schedule API tip-off times (CET/CEST) into arena-local
// time on the Playoff Series page. HTA is mapped to Europe/Sofia for the 2025
// season because their home games are being played in Botevgrad, Bulgaria.
const TEAM_TIMEZONES = {
    BER:'Europe/Berlin', IST:'Europe/Istanbul', MCO:'Europe/Monaco', BAS:'Europe/Madrid',
    RED:'Europe/Belgrade', MIL:'Europe/Rome', BAR:'Europe/Madrid', MUN:'Europe/Berlin',
    ULK:'Europe/Istanbul', ASV:'Europe/Paris', TEL:'Asia/Jerusalem', OLY:'Europe/Athens',
    PAN:'Europe/Athens', PAR:'Europe/Belgrade', PRS:'Europe/Paris', MAD:'Europe/Madrid',
    PAM:'Europe/Madrid', VIR:'Europe/Rome', ZAL:'Europe/Vilnius', DUB:'Asia/Dubai',
    HTA:'Europe/Sofia',
};

// ── Win probability added ───────────────────────────────────────────────
// The files hold percentage points; the site shows 1.0 = 100 of them, as Scoring WPA does (percentile-card.js too).
function wpaText(points) {
    const s = ((points || 0) / 100).toFixed(1);
    return Number(s) === 0 ? '0.0' : (Number(s) > 0 ? '+' : '') + s;
}

// ── Shared tab switching ─────────────────────────────────────────────────
/**
 * switchTab(tabId, tabIds, opts)
 *   tabId  — id of the tab panel to show
 *   tabIds — ordered array of all tab panel ids in this group
 *   opts.scope    — CSS selector to scope .tab-btn search (default: document)
 *   opts.hash     — persist tabId in URL hash (default: true)
 *   opts.onSwitch — callback(tabId) after switching
 */
function switchTab(tabId, tabIds, opts = {}) {
    tabIds.forEach(id => {
        const el = document.getElementById(id);
        if (el) {
            el.classList.toggle('hidden', id !== tabId);
            el.setAttribute('role', 'tabpanel');
        }
    });
    const scope = opts.scope ? document.querySelector(opts.scope) : document;
    const buttons = scope ? scope.querySelectorAll('.tab-btn') : [];
    const idx = tabIds.indexOf(tabId);
    buttons.forEach((btn, i) => {
        const isActive = i === idx;
        btn.classList.toggle('active', isActive);
        btn.setAttribute('role', 'tab');
        btn.setAttribute('aria-selected', isActive);
        btn.setAttribute('tabindex', isActive ? '0' : '-1');
    });
    if (opts.hash !== false) {
        history.replaceState(null, '', '#' + tabId);
    }
    if (opts.onSwitch) opts.onSwitch(tabId);
}

// ── Keyboard navigation for tab bars ────────────────────────────────────
if (typeof document !== 'undefined') document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('.tab-bar, #paint-tabs').forEach(bar => {
        bar.setAttribute('role', 'tablist');
        bar.addEventListener('keydown', e => {
            const tabs = [...bar.querySelectorAll('.tab-btn')];
            const idx = tabs.indexOf(e.target);
            if (idx === -1) return;
            let next = -1;
            if (e.key === 'ArrowRight' || e.key === 'ArrowDown') next = (idx + 1) % tabs.length;
            else if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') next = (idx - 1 + tabs.length) % tabs.length;
            if (next !== -1) {
                e.preventDefault();
                tabs[next].focus();
                tabs[next].click();
            }
        });
    });
});

// ── Shared Plotly theme ──────────────────────────────────────────────────
const PLOTLY_THEME = {
    paper_bgcolor: 'transparent',
    plot_bgcolor: 'transparent',
    font: { family: 'Inter, sans-serif', color: '#9ca3af', size: 12 },
    margin: { t: 30, r: 20, b: 40, l: 50 },
    xaxis: { gridcolor: '#2d2e3a', zerolinecolor: '#2d2e3a', color: '#9ca3af' },
    yaxis: { gridcolor: '#2d2e3a', zerolinecolor: '#2d2e3a', color: '#9ca3af' },
};

const PLOTLY_CONFIG = { displayModeBar: false, responsive: true };

// Resolves with Plotly once its script has run. Pages that load Plotly with `async` (the Season Hub)
// render tables first and call this before drawing charts; it never rejects (a failed load just leaves charts out).
function plotlyReady() {
    if (typeof window === 'undefined') return Promise.resolve(undefined);
    if (window.Plotly) return Promise.resolve(window.Plotly);
    const tag = document.querySelector('script[src*="plotly"]');
    if (!tag) return Promise.resolve(undefined);
    return new Promise(resolve => {
        tag.addEventListener('load', () => resolve(window.Plotly));
        tag.addEventListener('error', () => resolve(undefined));
    });
}

// ── Team color helper ──────────────────────────────────────────────────
function getTeamColor(code) { return TEAM_COLORS[code] || '#6b7280'; }

// ── Readable team colours on the dark theme ────────────────────────────
// teamInk: brand colour lifted toward white just enough for 4.5:1 contrast
// on --bg-card (the lightest dark surface). Use for text, lines, markers.
// teamOnColor: text colour for a solid team-colour background (badges).
const INK_BG = '#1f2029';
function _rgb(hex) {
    const n = parseInt(hex.slice(1), 16);
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
function _luminance(hex) {
    const [r, g, b] = _rgb(hex).map(v => {
        v /= 255;
        return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
function contrastRatio(a, b) {
    const [hi, lo] = [_luminance(a), _luminance(b)].sort((x, y) => y - x);
    return (hi + 0.05) / (lo + 0.05);
}
function _towardWhite(hex, t) {
    return '#' + _rgb(hex)
        .map(v => Math.round(v + (255 - v) * t).toString(16).padStart(2, '0'))
        .join('');
}
const _inkCache = {};
function teamInk(code) {
    if (_inkCache[code]) return _inkCache[code];
    const base = getTeamColor(code).toLowerCase();
    let ink = base;
    for (let t = 0.05; contrastRatio(ink, INK_BG) < 4.5 && t <= 1.0001; t += 0.05) {
        ink = _towardWhite(base, Math.min(t, 1));
    }
    return (_inkCache[code] = ink);
}
function teamOnColor(code) {
    const bg = getTeamColor(code);
    return contrastRatio('#ffffff', bg) >= contrastRatio('#111111', bg) ? '#ffffff' : '#111111';
}

// ── Safe fetch with resp.ok check ───────────────────────────────────────
function fetchJSON(url) {
    return fetch(url).then(r => {
        if (!r.ok) throw new Error(`HTTP ${r.status} loading ${url}`);
        return r.json();
    });
}

// ── Season helpers ──────────────────────────────────────────────────────
// Season of a dashboard.json payload (pre-2026 dashboards had no field → 2025).
function dashboardSeason(dash) { return (dash && dash.season) || 2025; }
function seasonLabel(s) { return `${s}-${String(s + 1).slice(-2)}`; }
// As season_config.py and season_formats.py: box scores go back further than play-by-play, so than replays.
const FIRST_BOX_SEASON = 2000;
const FIRST_PBP_SEASON = 2007;
const FIRST_FIBA_SEASON = 1991;     // the seasons before FIRST_BOX_SEASON, which FIBA ran and whose statistics are its
const FIRST_EUROCUP_SEASON = 2002;     // of our EuroCup data, as season_config.py
const LAST_ULEB_SEASON = 2007;         // the EuroCup was called the ULEB Cup up to this season
const SERIES_FINAL = 2000;      // a final series instead of a Final Four
// A game's number of overtimes, '' for none; and what a page says when only home or away games are chosen.
function overtimeText(n) { return !n ? '' : n === 1 ? 'OT' : n + ' OT'; }
const NEUTRAL_NOTE = 'Final Four games count only under All: they are played on neutral ground.';
function hasReplay(season) { return season >= FIRST_PBP_SEASON; }
function hasFinalFour(season) { return season !== SERIES_FINAL; }
// Where a team of the season with a final series finished, in the words of the table columns' other seasons.
const SERIES_FINAL_FINISH = { ts: 'Round of 16', po: 'Quarterfinals', ff: 'Semifinals' };
const NO_FINAL_FOUR_END = ' had no Final Four: its two losing semifinalists are counted in that column.';
const NO_FINAL_FOUR_NOTE = seasonLabel(SERIES_FINAL) + NO_FINAL_FOUR_END;
// Where the page also has the SuproLeague of that season, which had one, the sentence names the competition.
function noFinalFourNote(two) { return two ? 'The ' + seasonLabel(SERIES_FINAL) + ' EuroLeague' + NO_FINAL_FOUR_END : NO_FINAL_FOUR_NOTE; }
// In a table of games, where the box score does not say who started.
const UNKNOWN_STARTER = '<span title="Starters unknown">\u2013</span>';
// 2000-01 had two top competitions. The second one's games have codes above `after`; its rows and files carry `comp`.
const SUPRO = { season: 2000, id: '2000s', comp: 'S', name: 'SuproLeague', after: 1000 };
// Its statistics are FIBA's (fetch_suproleague.py): its season and series pages say so and link to FIBA's page of it.
const FIBA_HISTORY = 'https://www.fiba.basketball/en/history/112-fiba-mens-european-club-competitions-tier-1/';
const SUPRO_SOURCE = FIBA_HISTORY + '2177';
const SUPRO_CREDIT = '<p class="supro-note">SuproLeague statistics: <a href="' + SUPRO_SOURCE + '" target="_blank" rel="noopener">FIBA</a></p>';
function isSupro(season, gamecode) { return Number(season) === SUPRO.season && Number(gamecode) > SUPRO.after; }
function seasonId(season, comp) { return comp === SUPRO.comp ? SUPRO.id : season; }
function seasonName(season, comp) { return seasonLabel(season) + (comp === SUPRO.comp ? ' ' + SUPRO.name : ''); }
// The SuproLeague's club without team figures (clubs, seasons and the Game Finder say why).
const SIENA_NOTE = 'The game logs of Ron Rowan of Siena are missing, so Siena\u2019s team figures are left out.';
const SUPRO_TOTALS_NOTE = 'Includes the SuproLeague, ' + seasonLabel(SUPRO.season) + '.';
// The mark beside a game where the word has no room; the page explains it in a line (SUPRO_KEY).
const SUPRO_MARK = '<abbr class="supro-mark" title="SuproLeague">S</abbr>';
const SUPRO_KEY = 'S = SuproLeague.';
function hasSuproSeason(seasons) { return (seasons || []).some(s => s.comp === SUPRO.comp); }
// FIBA's seasons: a season's origin is told by its year, they carry no `comp`.
function isFiba(season) { return season != null && Number(season) < FIRST_BOX_SEASON; }
// No PIR, plus-minus or starters: every game of FIBA's seasons and of the SuproLeague.
function lacksPir(season, gamecode) { return isFiba(season) || isSupro(season, gamecode); }
const FIBA_MARK = '<abbr class="supro-mark" title="Statistics by FIBA">FIBA</abbr>';
// The nine seasons in running text ("1999-2000", where a season label is "1999-00").
const FIBA_SPAN = seasonLabel(FIRST_FIBA_SEASON) + ' to ' + (FIRST_BOX_SEASON - 1) + '-' + FIRST_BOX_SEASON;
const FIBA_TOTALS_NOTE = 'Includes FIBA\u2019s seasons, ' + FIBA_SPAN + '.';
// `seasons`: rows with `season` (a year or "1995-96") or `season_code` ("E1995").
function hasFibaSeason(seasons) {
    return (seasons || []).some(s => isFiba(s.season_code ? s.season_code.slice(1) : parseInt(s.season, 10)));
}
// The line under totals of `seasons` (rows as for hasFibaSeason, with `comp`): which of them are not the league's.
function totalsNote(seasons) {
    return [hasFibaSeason(seasons) ? FIBA_TOTALS_NOTE : '', hasSuproSeason(seasons) ? SUPRO_TOTALS_NOTE : ''].filter(Boolean).join(' ');
}
// The same for totals of games ({season, gc}).
function gameTotalsNote(games) {
    return totalsNote(games.map(g => ({ season: g.season, comp: isSupro(g.season, g.gc) ? SUPRO.comp : undefined })));
}
// FIBA's season pages are numbered in a row, as fiba_seasons.FIRST_EDITION.
const FIBA_FIRST_EDITION = 2159;
// The first season of a page's own rows (years): without FIBA's data it is the first one with box scores.
function firstDataSeason(years) { return years && years.length ? Math.min(...years) : FIRST_BOX_SEASON; }
function fibaCredit(season) {
    return '<p class="supro-note">' + FIBA_SPAN + ': statistics by <a href="' + FIBA_HISTORY
        + (FIBA_FIRST_EDITION + Number(season) - FIRST_FIBA_SEASON) + '" target="_blank" rel="noopener">FIBA</a></p>';
}
// Lists and pickers of seasons: `rows` newest first, with the second competition's row (`supro`, the `suproleague` key of
// an index file) after its season's. Without it `rows` as they are.
function withSuproRow(rows, supro) {
    if (!supro) return rows;
    return rows.concat(supro).sort((a, b) => b.season - a.season || (a.comp ? 1 : 0) - (b.comp ? 1 : 0));
}
// A season's name in such a list: with `two` rows for the season of two competitions, each says which it is.
function competitionName(season, comp, two) {
    return two && season === SUPRO.season ? seasonLabel(season) + ' ' + (comp === SUPRO.comp ? SUPRO.name : 'EuroLeague')
        : seasonName(season, comp);
}
// A season played in both competitions has two rows and is one season (as fetch_player_career_stats.season_count).
function seasonCount(seasons) {
    const plain = new Set(seasons.filter(s => !s.comp).map(s => s.season_code));
    return seasons.filter(s => !s.comp || !plain.has(s.season_code)).length;
}
function isEmptyData(v) {
    if (v == null) return true;
    if (Array.isArray(v)) return v.length === 0;
    if (typeof v === 'object') return Object.keys(v).length === 0;
    return false;
}
/* The Next Round card of an Oracle prediction. null once the game is played (dashboard `teams[].round_results`), for a club
   the site does not know, and once the regular season is over: the Oracle then forecasts play-in games under a round number
   of their own. Older dashboards have no `regular_season_complete`; there every club has no game `remaining`. */
function previewHref(dash, p) {
    const teams = (dash && dash.teams) || [];
    if ((dash && dash.regular_season_complete) || (teams.length && teams.every(t => t.remaining === 0))) return null;
    if (!TEAM_NAMES[p.Local] || !TEAM_NAMES[p.Road]) return null;
    const round = p.Round || ((dash && dash.oracle) || {}).round;
    const home = teams.find(t => t.team === p.Local);
    const played = home && (home.round_results || []).some(r => r.round === round && r.home && r.opp === p.Road);
    return played ? null : 'next-round.html#' + p.Local + '-' + p.Road;
}

// Playoffs have started once any series has games played. Pre-playoff
// projections export every slot as 'awaiting_teams' or 'not_started'.
function playoffsStarted(dash) {
    return Object.values((dash && dash.series) || {}).some(
        s => s && s.status !== 'awaiting_teams' && s.status !== 'not_started');
}
// Playoff-only pages show last season's final playoffs until the new ones start.
async function loadPlayoffDashboard() {
    const cur = await fetchJSON('data/current/dashboard.json');
    if (playoffsStarted(cur)) return { dash: cur, archived: false };
    const prev = dashboardSeason(cur) - 1;
    try {
        const old = await fetchJSON(`data/archive/${prev}/dashboard.json`);
        return { dash: old, archived: true, archivedSeason: prev, currentSeason: dashboardSeason(cur) };
    } catch (e) {
        return { dash: cur, archived: false };
    }
}
// `more`: a page's own sentence after it (HTML).
function seasonBannerHTML(r, more = '') {
    if (!r.archived) return '';
    return `<div class="season-banner">Showing the ${seasonLabel(r.archivedSeason)} playoffs (final). The ${seasonLabel(r.currentSeason)} playoffs start in April.${more}</div>`;
}

// MVP scores need MVP_MIN_GP games (calculate_mvp_scores.py); before that
// the MVP list is empty and pages show this message instead.
const MVP_MIN_GP = 5;
function mvpPendingHTML(round) {
    if (round >= MVP_MIN_GP) {
        return `<p class="empty-state" style="color:var(--text-muted);text-align:center;padding:2rem 1rem">` +
            `MVP rankings are temporarily unavailable — check back after the next update.</p>`;
    }
    const now = round ? ` We're at Round ${round}.` : '';
    return `<p class="empty-state" style="color:var(--text-muted);text-align:center;padding:2rem 1rem">` +
        `The MVP race opens once players have ${MVP_MIN_GP} games — after Round ${MVP_MIN_GP}.${now}</p>`;
}
// The export lists players with at least min(5, round) games; the
// leaderboard's default filter uses the same threshold.
function defaultMinGP(round) {
    return Math.min(5, Math.max(1, round || 0));
}

// Probability text that never claims certainty the maths doesn't support:
// "100%"/"0%" only when clinched/eliminated, otherwise capped at >99.9% / <0.1%.
function fmtOdds(pct, clinched, eliminated, decimals) {
    const d = decimals == null ? 1 : decimals;
    if (clinched) return '100%';
    if (eliminated) return '0%';
    const step = Math.pow(10, -d);
    const v = Number(pct) || 0;
    if (v >= 100 - step / 2) return '>' + (100 - step).toFixed(d) + '%';
    if (v <= step / 2) return '<' + step.toFixed(d) + '%';
    return v.toFixed(d) + '%';
}

// For the pure helpers of the pages, run in Node.
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { FIRST_FIBA_SEASON, isFiba, lacksPir, FIBA_MARK, hasFibaSeason, totalsNote, gameTotalsNote, fibaCredit, firstDataSeason, FIBA_TOTALS_NOTE,
        FIRST_BOX_SEASON, FIRST_PBP_SEASON, FIRST_EUROCUP_SEASON, LAST_ULEB_SEASON, SERIES_FINAL, SERIES_FINAL_FINISH, seasonLabel, hasReplay, PLOTLY_THEME,
        SUPRO, isSupro, seasonId, seasonName, SIENA_NOTE, SUPRO_TOTALS_NOTE, SUPRO_MARK, SUPRO_KEY, hasSuproSeason, seasonCount,
        withSuproRow, competitionName, noFinalFourNote, SUPRO_CREDIT, overtimeText, NEUTRAL_NOTE, TEAM_NAMES };
}
