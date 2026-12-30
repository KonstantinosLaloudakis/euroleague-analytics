'use strict';

/* Awards page. Order and wording come from AwardsCore (awards-core.js), shared page pieces from ClubUI (club-ui.js); data from
   build_awards.py. */

const AW_DIR = 'data/awards/';
const MOST_SHOWN = 25;

const aw = { index: null, details: null, all: false, rows: {} };

const A = AwardsCore;
const C = ClubsCore;
const { $, esc, teamName, logo, table, tabs, bindTabs, focusRow, RATING_NOTE } = ClubUI;

const isClub = t => Object.prototype.hasOwnProperty.call(TEAM_NAMES, t);   // else a club's name, from before our data

/* ── Names ────────────────────────────────────────────────────── */

/* A player ("LAST, FIRST", or "First Last" without a code) or, for coach awards, a coach. `tight`: the short form on phones. */
function person(code, name, coach, tight) {
  if (code === null) return esc(name);
  if (coach) {   // "First Last", as on the coach pages
    const short = name.replace(/^(\S)\S*\s+/, '$1. ');
    return '<a class="aw-link" href="coaches.html?code=' + encodeURIComponent(code) + '"><span class="pn-full">' + esc(name)
      + '</span><span class="pn-short">' + esc(short) + '</span></a>';
  }
  return PlayerLinks.link(name, tight ? null : PlayerNames.full(name), { code }, 'aw-link');
}

/* The club's name, its code on phones; a link where the club has a page for that season. */
function club(t, season) {
  if (!isClub(t)) return esc(t);
  return ClubLinks.link(t, season, '<span class="aw-long">' + esc(teamName(t)) + '</span><span class="aw-short">' + esc(t) + '</span>', 'aw-link');
}

const badge = t => (isClub(t) ? logo(t, 24) : '');

function who(row) {
  return '<div class="aw-name"><span class="aw-person">' + person(row.c, row.n, row.a === 'coach', true)
    + (row.one ? ' <small class="aw-one">one source</small>' : '') + '</span><span class="aw-club">' + club(row.t, row.s) + '</span></div>';
}

/* The numbers beside a winner. Under the first line: impact for MVP and All-EuroLeague winners, a coach's rating. */
function numbersHtml(row, x) {
  if (row.s < aw.index.numbers_from) return '<div class="aw-nums"><span class="aw-none">before our data</span></div>';
  const [main, second] = A.lines(row.a, x, row.s);
  return '<div class="aw-nums">' + (main ? '<span>' + esc(main) + '</span>' : '<span class="aw-none">&ndash;</span>')
    + (second ? '<span class="aw-second">' + esc(second) + '</span>' : '') + '</div>';
}

/* ── Seasons ──────────────────────────────────────────────────── */

const LISTS = {
  mvp: [['By PIR', 'pir'], ['By impact', 'impact']], all: [['By PIR', 'pir'], ['By impact', 'impact']],
  f4mvp: [['By PIR in the Final Four', 'f4']], defender: [['By defensive impact', 'def']], rising: [['Under 22, by PIR', 'young']],
  scorer: [['By points a game', 'pts']], coach: [['Clubs by rating', 'clubs']],
};

const listsOf = (entry, key) => LISTS[key].filter(([, list]) => entry.lists && entry.lists[list] && entry.lists[list].top.length);

const seasonCell = s => '<div class="aw-season">' + SeasonLinks.link(s, C.season(s), 'aw-link') + '</div>';

function button(entry, key) {
  if (!listsOf(entry, key).length) return '';
  const s = entry.season;
  return '<button type="button" class="aw-btn" id="aw-btn-' + s + '" data-open="' + s + '" aria-expanded="false" aria-controls="aw-top-' + s + '"'
    + ' aria-label="Top five, ' + C.season(s) + '"><span class="aw-long">Top five</span><i aria-hidden="true"></i></button>';
}

const more = s => '<div class="aw-more" id="aw-top-' + s + '" hidden></div>';

function topValue(list, e) {
  if (list === 'clubs') return C.wl(e.w, e.l) + ' &middot; ' + C.signed(e.v);
  if (list === 'impact' || list === 'def') return A.impact(e.v);
  return e.v.toFixed(1);
}

/* The top five lists of a season, its winners in bold. */
function topHtml(entry, key) {
  const winners = new Set(entry.winners.map(w => (key === 'coach' ? w.row.t : w.row.c)));
  return listsOf(entry, key).map(([title, list]) => '<div><h3>' + title + '</h3><ol>' + entry.lists[list].top.map(e => {
    const clubs = list === 'clubs', won = winners.has(clubs ? e.t : e.c);
    const name = clubs ? club(e.t, entry.season) : person(e.c, e.n) + ' <small>' + esc(e.t || '') + '</small>';
    return '<li><span>' + (won ? '<b>' + name + '</b>' : name) + '</span><span class="aw-value">' + topValue(list, e) + '</span></li>';
  }).join('') + '</ol></div>').join('');
}

function winnerRow(entry, key) {
  return entry.winners.map(({ row, x }, i) => '<li class="aw-row">' + (i ? '<div class="aw-season"></div>' : seasonCell(entry.season))
    + '<div class="aw-logo">' + badge(row.t) + '</div>' + who(row) + numbersHtml(row, x)
    + '<div class="aw-act">' + (i ? '' : button(entry, key)) + '</div>'
    + (i === entry.winners.length - 1 ? more(entry.season) : '') + '</li>').join('');
}

/* Both All-EuroLeague teams of a season. */
function teamsBlock(entry) {
  const team = (award, title) => {
    const won = entry.winners.filter(w => w.row.a === award);
    return won.length ? '<div><h3>' + title + '</h3><ul>' + won.map(({ row, x }) => '<li class="aw-pick"><div class="aw-logo">' + badge(row.t) + '</div>'
      + who(row) + numbersHtml(row, x) + '</li>').join('') + '</ul></div>' : '';
  };
  return '<li class="aw-block"><div class="aw-block-head">' + seasonCell(entry.season) + button(entry, 'all') + '</div>' + more(entry.season)
    + '<div class="aw-teams">' + team('first', 'First Team') + team('second', 'Second Team') + '</div></li>';
}

function seasonList(key) {
  const items = aw.rows[key].map(entry => {
    if (entry.notAwarded) return '<li class="aw-row aw-skip">' + seasonCell(entry.season) + '<p>Not awarded: the season was stopped</p></li>';
    return key === 'all' ? teamsBlock(entry) : winnerRow(entry, key);
  }).join('');
  const one = aw.rows[key].some(e => (e.winners || []).some(w => w.row.one));
  return '<ol class="aw-list aw-' + key + '">' + items + '</ol>'
    + (one ? '<p class="cl-note">&ldquo;One source&rdquo;: only Wikipedia&rsquo;s list names this winner; we found no second source for it.</p>' : '');
}

/* ── What the numbers count ───────────────────────────────────── */

const VOTERS = 'Voters also weigh team success, defence and big moments, which PIR does not show.';
const PIR = 'PIR, the league&rsquo;s performance index, is averaged over the regular season and Top 16. Impact also counts the playoffs.';

const NOTES = {
  mvp: PIR, all: PIR,
  f4mvp: 'Points and PIR are a game in that Final Four. The place is by PIR, among everyone who played in it.',
  defender: 'Defensive impact estimates the points a player saves the team per 100 possessions. Impact includes the playoffs.',
  rising: 'PIR a game in the regular season and Top 16. The place is among players under 22 on 1 July before the season.',
  scorer: () => 'Points a game count the regular season, Top 16, play-in and playoffs, not the Final Four. From '
    + C.season(aw.index.rs_trophy) + ' the trophy is given after the regular season, so only the regular season counts.',
  coach: 'Record and finish are the club&rsquo;s whole season. ' + RATING_NOTE,
};

const WITH_IMPACT = ['mvp', 'all', 'defender'];   // the tabs that show impact, which starts with play-by-play

function awardTab(key) {
  const headline = key === 'mvp' ? A.headline(aw.rows.mvp) : '';
  const impactFrom = WITH_IMPACT.includes(key) && aw.index.numbers_from < FIRST_PBP_SEASON ? ' Impact starts in ' + C.season(FIRST_PBP_SEASON) + '.' : '';
  return (headline ? '<p class="aw-headline">' + esc(headline) + '</p>' : '')
    + (key === 'mvp' || key === 'all' ? '<p class="cl-lead aw-voters">' + VOTERS + '</p>' : '')
    + '<p class="cl-lead">' + (typeof NOTES[key] === 'function' ? NOTES[key]() : NOTES[key]) + impactFrom + '</p>' + seasonList(key);
}

/* ── Most honours ─────────────────────────────────────────────── */

const COLUMNS = [['mvp', 'MVP'], ['f4mvp', 'F4 MVP'], ['first', '1st Team'], ['second', '2nd Team'], ['defender', 'Defender'],
  ['rising', 'Rising Star'], ['scorer', 'Top Scorer']];

function mostTab() {
  const players = A.mostHonours(aw.index);
  const num = n => '<td>' + (n || '<span class="aw-none">&ndash;</span>') + '</td>';
  const body = (aw.all ? players : players.slice(0, MOST_SHOWN)).map(p => '<tr><td class="rk">' + p.place + '</td><td class="l">' + person(p.code, p.name, false, true)
    + '</td><td><b>' + p.total + '</b></td>' + num(p.titles) + COLUMNS.map(([k]) => num(p.counts[k])).join('') + '</tr>').join('');
  const head = [['#'], ['Player', 1], ['Total'], ['Titles']].concat(COLUMNS.map(([, label]) => [label]));
  const two = Object.values(aw.index.titles).some(won => won.some(t => t[2]));     // two champions in one season
  return '<p class="cl-lead">Awards since ' + C.season(aw.index.first) + ', titles since ' + C.season(aw.index.numbers_from)
    + '. Total counts both. A title counts for a player whose last ' + (two ? 'EuroLeague or SuproLeague' : 'EuroLeague') + ' club that season was the champion and who played for it.'
    + (aw.index.numbers_from < FIRST_BOX_SEASON ? ' ' + FIBA_TOTALS_NOTE : '')
    + (two ? ' In ' + C.season(SUPRO.season) + ' Virtus Bologna won the EuroLeague and Maccabi the SuproLeague, and both titles count.' : '') + '</p>'
    + table(head, body, 'aw-most', 2)
    + (!aw.all && players.length > MOST_SHOWN ? '<button type="button" class="cl-btn aw-showall" data-all="1">Show all ' + players.length + '</button>' : '');
}

/* ── The page ─────────────────────────────────────────────────── */

const render = key => (key === 'most' ? mostTab() : awardTab(key));

/* A top five opens or closes; "Show all" lists every player. */
function onClick(e) {
  const b = e.target.closest('button[data-open], button[data-all]');
  if (!b) return;
  if (b.dataset.all) {
    aw.all = true;
    $('aw-panel').innerHTML = mostTab();
    focusRow($('aw-panel').querySelectorAll('tbody tr')[MOST_SHOWN]);   // the button is gone: go on from the first new row
    return;
  }
  const season = Number(b.dataset.open), box = $('aw-top-' + season), open = box.hidden;
  const key = $('aw-panel').dataset.key;
  box.innerHTML = open ? topHtml(aw.rows[key].find(r => r.season === season), key) : '';
  box.hidden = !open;
  $('aw-btn-' + season).setAttribute('aria-expanded', String(open));
}

async function init() {
  try {
    [aw.index, aw.details] = await Promise.all([fetchJSON(AW_DIR + 'index.json'), fetchJSON(AW_DIR + 'details.json'),
      ClubLinks.ready, PlayerLinks.ready, SeasonLinks.ready]);
    A.TABS.forEach(([key]) => { if (key !== 'most') aw.rows[key] = A.rows(aw.index, aw.details, key); });
    $('aw-body').innerHTML = '<p class="aw-intro">Who won the EuroLeague&rsquo;s awards since ' + C.season(aw.index.first)
      + ', and where each winner stood by our numbers. <a href="about.html#awards">How it works</a></p>' + tabs('aw-panel', 'aw-tab-', A.TABS, 'Award');
    let started = false;
    bindTabs('aw-panel', 'aw-tab-', A.TABS.map(t => t[0]), key => {
      if (started) history.replaceState(null, '', A.url(key));
      $('aw-panel').dataset.key = key;
      return render(key);
    }, A.parseAward(location.search));
    started = true;
    $('aw-panel').addEventListener('click', onClick);
  } catch (e) {
    console.error('Awards failed to load:', e);
    $('aw-body').innerHTML = ErrorState.loadFailed();
  }
  $('aw-body').removeAttribute('aria-busy');
}

init();
