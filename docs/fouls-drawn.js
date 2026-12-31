'use strict';

/* "Fouls Drawn" page: wiring only. Figures, order, search and address come from FoulsDrawnCore (fouls-drawn-core.js); the
   findings from data/fouls_drawn/index.json. Only the season on show is loaded. */

const F = FoulsDrawnCore;
const DIR = 'data/fouls_drawn/';
const FAILED = 'This season couldn’t be loaded.';
const PAGE_SIZE = 50;
const MIN_GAMES = 5;   // a season also asks for this many games (fouls_drawn.py)
const DASH = '–';
const esc = s => PlayerNames.escape(s);
const byId = id => document.getElementById(id);

/* files: season or 'career' -> its file; loading: the requests; failed: those that did not load. */
const fd = { index: null, state: null, files: new Map(), loading: new Map(), failed: new Set(), all: false, more: false };

const isOpen = s => fd.index.open && s === fd.index.all[0];
const seasonText = s => (s === 'career' ? 'Careers' : seasonLabel(s) + (isOpen(s) ? ' so far' : ''));
const count = v => Math.round(v).toLocaleString('en-US');

const one = v => (v === null ? DASH : v.toFixed(1));
function signed(v) {
  if (v === null) return DASH;
  const s = Math.abs(v).toFixed(1);
  return (Number(s) === 0 ? '' : v > 0 ? '+' : '−') + s;
}

/* ── The table ── */

const NUMBERS = [
  { key: 'per40', label: 'Per 40 min', cls: 'fd-per40', cell: r => '<b>' + one(r.per40) + '</b>'
    + (r.luck === null ? '' : ' <small class="fd-range">±' + r.luck.toFixed(1) + '</small>') },
  { key: 'diff', label: 'Difference', cls: 'fd-diff', cell: r => signed(r.diff) },
  { key: 'exp', label: 'Expected from role', cls: 'fd-extra', cell: r => one(r.exp) },
  { key: 'fd', label: 'Fouls drawn', cls: 'fd-extra', cell: r => count(r.fd) },
  { key: 'm', label: 'Minutes', cls: 'fd-extra', cell: r => count(r.m) },
  { key: 'ft', label: 'Led to free throws', cls: 'fd-extra', kind: true, cell: r => one(r.ft) },
  { key: 'off', label: 'Offensive fouls', cls: 'fd-extra', kind: true, cell: r => one(r.off) },
  { key: 'other', label: 'Neither', cls: 'fd-extra', kind: true, cell: r => one(r.other) },
];

/* Phones leave the extra columns out until "More columns" is on. */
const hiddenOnPhones = key => NUMBERS.some(c => c.key === key && c.cls === 'fd-extra');

/* Club logos, then the name. In a season they open the club's page of that season; a career's clubs belong to no one
   season, so there they are pictures only (the player's page lists them). */
function who(r) {
  const season = fd.state.season, career = season === 'career';
  const logo = c => TeamLogos.html(c, { size: 18 });
  const clubs = r.clubs.map(c => (career ? logo(c) : ClubLinks.link(c, season, logo(c)))).join('');
  const cls = career ? ' fd-career' : r.clubs.length > 1 ? ' fd-many' : '';
  return '<span class="fd-who' + cls + '"><span class="fd-clubs">' + clubs + '</span><span class="fd-name">'
    + PlayerLinks.link(r.name, null, { code: r.code }) + '</span></span>';
}

function headHtml(cols) {
  const { sort, asc } = fd.state;
  return '<thead><tr><th scope="col" class="rk" aria-label="Rank">#</th><th scope="col" class="l">Player</th>' + cols.map(c => {
    const on = c.key === sort;
    return '<th scope="col" class="' + c.cls + '"' + (on ? ' aria-sort="' + (asc ? 'ascending' : 'descending') + '"' : '')
      + '><button type="button" data-sort="' + c.key + '">' + c.label + (on ? (asc ? ' ▲' : ' ▼') : '') + '</button></th>';
  }).join('') + '</tr></thead>';
}

const rowHtml = (cols, r, rank) => '<tr class="fd-row"><td class="rk">' + rank + '</td><th scope="row" class="l">' + who(r) + '</th>'
  + cols.map(c => '<td class="' + c.cls + (c.key === fd.state.sort ? ' sorted' : '') + '">' + c.cell(r) + '</td>').join('') + '</tr>';

/* The rows on show: the listed players first, then those below the minimum that a search finds. */
function onShow(ranked, under) {
  const shown = fd.all ? ranked.length + under.length : PAGE_SIZE;
  const top = ranked.slice(0, shown);
  return { top, rest: under.slice(0, shown - top.length), total: ranked.length + under.length };
}

/* The listed players, ranked among all of them; under a line of its own, those below the minimum. */
function tableHtml(cols, { top, rest, total }, min) {
  return '<div class="scroll-x" tabindex="0" role="region" aria-label="Players, ' + esc(seasonText(fd.state.season)) + '">'
    + '<table class="standings-tbl fd-table' + (fd.more ? ' show-more' : '') + '" data-sticky-cols="2">' + headHtml(cols)
    + (top.length ? '<tbody>' + top.map(x => rowHtml(cols, x.r, x.rank)).join('') + '</tbody>' : '')
    + (rest.length ? '<tbody><tr class="fd-under"><th colspan="' + (cols.length + 2) + '" scope="colgroup"><span>Below the minimum of '
      + count(min) + ' minutes</span></th></tr>' + rest.map(r => rowHtml(cols, r, '')).join('') + '</tbody>' : '')
    + '</table></div>'
    + (total > top.length + rest.length ? '<button type="button" class="fd-button" data-act="all">Show all ' + count(total) + '</button>' : '');
}

function noteHtml(file, cols, rows) {
  const career = fd.state.season === 'career';
  const kinds = cols.some(c => c.kind);
  const gap = kinds && !career && rows.some(r => r.ft === null);
  return '<p class="fd-note">Listed: at least ' + count(file.min) + ' minutes. Expected from role: what players with similar shots, assists, '
    + 'turnovers and offensive rebounds draw on average. This says how often he is fouled, not why. His style, his strength and how '
    + 'referees see him all play a part, and the numbers cannot separate them.</p>'
    + '<p class="fd-note">± is how far luck could have moved the figure per 40 minutes. Figures are rounded, so a difference can look 0.1 off.'
    + (kinds ? ' The three kinds split the fouls drawn, per 40 minutes: those that led to his free throws, offensive fouls by an '
      + 'opponent, and the rest.' : ' Fouls drawn can be split by kind only with play-by-play, which starts in '
      + seasonLabel(FIRST_PBP_SEASON) + '.')
    + (career ? ' A career’s three kinds are counted since ' + seasonLabel(FIRST_PBP_SEASON) + '; a dash means fewer than '
      + count(file.min) + ' minutes in seasons with complete play-by-play.' : '')
    + (gap ? ' A dash means that the play-by-play of one of his games is missing.' : '') + '</p>';
}

function nobodyText(file) {
  const { season, q } = fd.state;
  if (season !== 'career') return 'No player of ' + seasonLabel(season) + ' by that name.';
  return q.trim() ? 'No career of ' + count(file.min) + ' minutes or more by that name since '
    + seasonLabel(fd.index.all[fd.index.all.length - 1]) + '.' : 'No career is listed yet.';
}

/* What is on show, and what a screen reader hears of it. */
function view() {
  const { season, sort, asc, q } = fd.state;
  const file = fd.files.get(season);
  if (fd.failed.has(season)) {
    return { said: FAILED, html: '<p class="fd-state">' + FAILED + '</p><button type="button" class="fd-button" data-act="retry">Try again</button>' };
  }
  if (!file) return { said: '', html: '<p class="fd-state">Loading…</p>' };
  const cols = NUMBERS.filter(c => !c.kind || F.hasKinds(season));
  const all = F.sortRows(F.listRows(file), sort, asc).map((r, i) => ({ r, rank: i + 1 }));
  const searching = !!q.trim();
  const found = searching ? new Set(F.findPlayers(all.map(x => x.r), q)) : null;
  const ranked = searching ? all.filter(x => found.has(x.r)) : all;
  const under = searching ? F.sortRows(F.findPlayers(F.belowRows(file), q), sort, asc) : [];
  const n = ranked.length + under.length;
  // a search that finds nobody is answered by its own sentence alone
  const empty = !all.length && season !== 'career' && !(searching && !n)
    ? 'Nobody has reached the minimum of ' + count(file.min) + ' minutes yet (and ' + MIN_GAMES + ' games).' : '';
  const rows = onShow(ranked, under);
  const said = empty && !n ? empty : !n ? nobodyText(file)
    : seasonText(season) + ': ' + count(n) + (n === 1 ? ' player' : ' players') + ' shown.';
  const state = text => '<p class="fd-state">' + esc(text) + '</p>';
  return { said, html: (empty ? state(empty) : '')
    + (n ? tableHtml(cols, rows, file.min) : empty ? '' : state(nobodyText(file)))
    + noteHtml(file, cols, rows.top.map(x => x.r).concat(rows.rest)) };
}

/* say: tell a screen reader what is on show. */
function draw(say) {
  const v = view();
  byId('fd-list').innerHTML = v.html;
  if (say) byId('fd-status').textContent = v.said;
}

/* ── Loading ── */

function load(season) {
  if (!fd.loading.has(season)) {
    fd.loading.set(season, fetchJSON(DIR + season + '.json').then(file => {
      if (!Array.isArray(file.players)) throw new Error('no list of players');
      fd.files.set(season, file);
    }).catch(e => {
      console.error('Fouls Drawn: ' + season + ' failed to load:', e);
      fd.loading.delete(season);   // asked for again when it is chosen again
      fd.failed.add(season);
    }));
  }
  return fd.loading.get(season);
}

async function show(say) {
  const season = fd.state.season;
  fd.failed.delete(season);
  draw();
  if (fd.files.has(season)) {
    if (say) draw(true);
    return;
  }
  await load(season);
  if (fd.state.season === season) draw(say);   // else another one was chosen meanwhile
}

/* ── The page ── */

const address = () => history.replaceState(null, '', 'fouls-drawn.html' + F.buildQuery(fd.state) + location.hash);

function pageHtml() {
  const f = fd.index.findings || {};
  const option = (v, text) => '<option value="' + v + '"' + (v === fd.state.season ? ' selected' : '') + '>' + esc(text) + '</option>';
  return ['lasts', 'role', 'kinds'].filter(k => f[k]).map(k => '<p class="fd-finding">' + esc(f[k]) + '</p>').join('')
    + '<div class="fd-controls">'
    + '<div class="fd-pick"><label for="fd-season">Season</label><select id="fd-season">' + option('career', 'Careers')
    + fd.index.all.map(s => option(s, seasonText(s))).join('') + '</select></div>'
    + '<div class="fd-pick fd-find"><label for="fd-search">Player</label>'
    + '<input type="text" id="fd-search" placeholder="Search by name" autocomplete="off" spellcheck="false"></div>'
    + '<button type="button" class="fd-button" id="fd-more" aria-pressed="false">More columns</button></div>'
    + '<p class="fd-hidden" id="fd-status" role="status"></p><div id="fd-list"></div>'
    + '<p class="fd-links"><a href="the-bonus.html">The Bonus: what a team’s fifth foul changes</a>'
    + '<a href="about.html#fouls-drawn">How it works</a></p>';
}

function onClick(e) {
  const button = e.target.closest('button');
  if (!button) return;
  const { sort, act } = button.dataset;
  if (sort) {
    fd.state.asc = fd.state.sort === sort ? !fd.state.asc : false;
    fd.state.sort = sort;
    address();
    draw();
    const again = byId('fd-list').querySelector('[data-sort="' + sort + '"]');   // the header was drawn anew
    if (again) again.focus();
  } else if (act === 'all') {
    fd.all = true;
    draw(true);
    const table = byId('fd-list').querySelector('.scroll-x');   // the button is gone: the keyboard stays on the table
    if (table) table.focus({ preventScroll: true });
  } else if (act === 'retry') {
    show(true);
    byId('fd-season').focus();   // the button is gone
  }
}

function wire() {
  const select = byId('fd-season'), search = byId('fd-search'), more = byId('fd-more');
  select.value = String(fd.state.season);
  search.value = fd.state.q;
  fd.more = hiddenOnPhones(fd.state.sort);   // an address can ask for a column that phones hide
  more.setAttribute('aria-pressed', String(fd.more));
  select.addEventListener('change', () => {
    fd.state.season = select.value === 'career' ? 'career' : Number(select.value);
    fd.state.sort = F.sortFor(fd.state.sort, fd.state.season);
    fd.all = false;
    address();
    show(true);
  });
  search.addEventListener('input', () => {
    fd.state.q = search.value;
    fd.all = false;
    address();
    draw(true);
  });
  more.addEventListener('click', () => {
    fd.more = !fd.more;
    more.setAttribute('aria-pressed', String(fd.more));
    if (!fd.more && hiddenOnPhones(fd.state.sort)) {   // no table sorted by what it does not show
      fd.state.sort = 'per40';
      fd.state.asc = false;
      address();
    }
    draw();
  });
  byId('fd-list').addEventListener('click', onClick);
}

async function init() {
  const body = byId('fd-body');
  try {
    [fd.index] = await Promise.all([fetchJSON(DIR + 'index.json'), ClubLinks.ready, PlayerLinks.ready]);
    fd.state = F.parseParams(location.search, fd.index);
    body.innerHTML = pageHtml();
  } catch (e) {
    console.error('Fouls Drawn failed to load:', e);
    body.innerHTML = ErrorState.loadFailed();
    body.removeAttribute('aria-busy');
    return;
  }
  wire();
  await show();
  body.removeAttribute('aria-busy');
}

init();
