'use strict';

/* Projections page. Order, numbers and reasons come from ProjectionsCore (projections-core.js), shared page pieces from ClubUI
   (club-ui.js); data from build_projections.py. */

const PJ_FILE = 'data/projections.json';
const PJ_SHOWN = 25;

const pj = { data: null, state: null, all: false };

const P = ProjectionsCore;
const { $, esc, teamName, logo, card, table } = ClubUI;

const option = (value, text, selected) => '<option value="' + esc(value) + '"' + (value === selected ? ' selected' : '') + '>' + esc(text) + '</option>';
const pct = share => Math.round(share * 100) + '%';

/* A season in a column head, kept on one line. */
const seasonHead = year => '<span class="pj-range">' + P.seasonLabel(year) + '</span>';

/* The season whose numbers are shown, and the one they are compared with in the next season's view. */
const season = view => pj.data[view || pj.state.view].season;
const isOver = () => Boolean(pj.data.now && pj.data.now.over);

/* ── A player's cell ──────────────────────────────────────────── */

/* The club's logo leads to its season, the name to the career page. `clubSeason` = the season the player was there. */
function who(r, clubSeason, more) {
  const mark = ClubLinks.link(r.t, clubSeason, logo(r.t, 24), 'cl-link');
  return '<td class="l pj-who"><div class="pj-head">' + (mark.startsWith('<a ') ? mark : '<span class="pj-logo">' + mark + '</span>')
    + '<span class="pj-name">' + PlayerLinks.link(r.n, undefined, { code: r.c }) + '</span></div>' + (more || '') + '</td>';
}

const clubSeason = () => (pj.state.view === 'next' ? season() - 1 : season());
const ageText = r => (r.age === null || r.age === undefined ? '\u2013' : String(r.age));
const ranged = (value, lo, hi) => {
  const range = P.rangeText({ lo, hi }, pj.state.stat);
  return '<b>' + P.fmt(value, pj.state.stat) + '</b>' + (range ? '<small class="pj-range">' + range + '</small>' : '');
};

/* ── Surprises ────────────────────────────────────────────────── */

function surpriseCards() {
  const { stat, view, team } = pj.state;
  if (P.noDiff(pj.data, stat, view)) {
    return '<p class="cl-lead">Impact starts near average and spreads out as games are played, so it is compared with the projection only after the season.</p>';
  }
  const next = view === 'next';
  const got = P.surprises(pj.data, stat, view, team);
  const early = !next && !P.playersOf(pj.data, view).some(p => p.gp >= P.MIN_GAMES);
  const head = [['Player', 1]].concat(next ? [[seasonHead(season() - 1)], ['Projection'], ['Change']]
    : [['Expected'], [isOver() ? 'Actual' : 'Now'], ['Difference']]);
  const one = (id, title, list) => {
    const body = list.map(r => '<tr>' + who(r, clubSeason()) + (next
      ? '<td>' + P.fmt(r.last, stat) + '</td><td><b>' + P.fmt(r.exp, stat) + '</b></td>'
      : '<td>' + P.fmt(r.exp, stat) + '</td><td><b>' + P.fmt(r.now, stat) + '</b></td>')
      + '<td><b>' + P.fmtDiff(r.diff, stat) + '</b></td></tr>').join('');
    const empty = early ? 'This list starts once players have played ' + P.MIN_GAMES + ' games.' : 'No player fits here at the moment.';
    return card(id, title, list.length ? table(head, body, 'pj pj-sur') : '<p class="cl-lead">' + empty + '</p>');
  };
  const lead = next ? '' : '<p class="cl-lead">Only players with ' + REGULAR + '.</p>';
  return lead + '<div class="pj-two">' + one('pj-up-h', next ? 'Expected to rise' : 'Beating expectations', got.up)
    + one('pj-down-h', next ? 'Expected to decline' : 'Below expectations', got.down) + '</div>';
}

/* ── All players ──────────────────────────────────────────────── */

function listCard() {
  const { stat, view } = pj.state;
  const next = view === 'next';
  const rows = P.rows(pj.data, pj.state);
  const rest = !next && rows.some(r => r.rest !== null);
  const diff = !P.noDiff(pj.data, stat, view);
  const head = '<tr><th scope="col" class="l pj-who">Player</th><th scope="col" class="pj-age">Age</th>'
    + (next ? '<th scope="col">' + seasonHead(season() - 1) + '</th><th scope="col">Projection</th><th scope="col">Change</th>'
      : '<th scope="col">Expected</th><th scope="col">' + (isOver() ? 'Actual' : 'Now') + '</th>' + (diff ? '<th scope="col" class="pj-diff">Difference</th>' : '')
        + (rest ? '<th scope="col">Rest of season</th>' : ''))
    + '</tr>';
  const body = (pj.all ? rows : rows.slice(0, PJ_SHOWN)).map(r => {
    const why = P.whyText(r, stat, season());
    const under = '<small class="pj-meta"><span class="pj-club">' + esc(teamName(r.t)) + '</span>'
      + '<span class="pj-agein">Age ' + ageText(r) + '</span></small>'
      + (why ? '<small class="pj-why">' + esc(why.charAt(0).toUpperCase() + why.slice(1)) + '</small>' : '');
    return '<tr>' + who(r, clubSeason(), under) + '<td class="pj-age">' + ageText(r) + '</td>' + (next
      ? '<td>' + P.fmt(r.last, stat) + '</td><td>' + ranged(r.exp, r.lo, r.hi) + '</td><td>' + P.fmtDiff(r.diff, stat) + '</td>'
      : '<td>' + ranged(r.exp, r.lo, r.hi) + '</td><td>' + P.fmt(r.now, stat) + '<small class="pj-under">' + (r.diff === null ? '' : P.fmtDiff(r.diff, stat)) + '</small></td>'
        + (diff ? '<td class="pj-diff">' + P.fmtDiff(r.diff, stat) + '</td>' : '') + (rest ? '<td>' + ranged(r.rest, r.restLo, r.restHi) + '</td>' : ''))
      + '</tr>';
  }).join('');
  const count = rows.length + (rows.length === 1 ? ' player' : ' players');
  return card('pj-all-h', 'All players', '<p class="cl-lead">' + count + '. The small numbers under a projection are its range: about 8 in 10 players who stay regulars land inside it.</p>'
    + '<div class="scroll-x"><table class="cl-table pj pj-list"><thead>' + head + '</thead><tbody>' + body + '</tbody></table></div>'
    + (!pj.all && rows.length > PJ_SHOWN ? '<button type="button" class="cl-btn pj-all" data-all="1">Show all ' + rows.length + '</button>' : ''));
}

/* ── The view: what it shows, the controls, the two lists ─────── */

/* A regular season, in words. */
const REGULAR = P.MIN_GAMES + ' games or more and ' + P.MIN_MINUTES + ' minutes or more a game';

function note() {
  const s = season(), label = P.seasonLabel(s);
  if (pj.state.view === 'next') {
    return 'What to expect in ' + label + '. Only players with ' + REGULAR + ' in ' + P.seasonLabel(s - 1) + ' are listed. '
      + 'Transfers and retirements are not known, so each player is shown with the club of that season.';
  }
  if (isOver()) return 'What was expected of each player before ' + label + ' began, against what happened.';
  const rest = P.restState(pj.data) === 'late' ? 'The rest of the season is only projected while a club has ' + P.REST_LEFT + ' or more games left. '
    : 'Rest of season is the average to expect in any games still to play, shown from ' + P.REST_FROM + ' games, until the club has fewer than ' + P.REST_LEFT + ' left. ';
  return 'Expected is what earlier seasons and age pointed to before ' + label + ' began. Now is the average so far. '
    + rest + 'Projections for ' + P.seasonLabel(s + 1) + ' open after the final.';
}

function orderOptions() {
  const { stat, order, view } = pj.state;
  const orders = view === 'next' ? [['exp', 'Projection'], ['diff', 'Change'], ['now', 'Last season']]
    : [['exp', 'Expected'], ['diff', 'Difference'], ['now', isOver() ? 'Actual' : 'Now']];
  return orders.filter(([k]) => k !== 'diff' || !P.noDiff(pj.data, stat, view)).map(([k, label]) => option(k, label, order)).join('');
}

function controls() {
  const { stat, team, view } = pj.state;
  const clubs = [...new Set(P.playersOf(pj.data, view).map(p => p.t))].sort((a, b) => teamName(a).localeCompare(teamName(b)));
  const field = (id, label, options) => '<div><label for="' + id + '">' + label + '</label><select id="' + id + '">' + options + '</select></div>';
  return '<div class="pj-controls">'
    + field('pj-stat', 'Stat (per game, except Impact)', P.STATS.map(s => option(s.key, s.label, stat)).join(''))
    + field('pj-team', 'Club', option('', 'All clubs', team || '') + clubs.map(c => option(c, teamName(c), team)).join(''))
    + field('pj-order', 'Order by', orderOptions()) + '</div>';
}

const resultsHtml = () => surpriseCards() + listCard();
const draw = () => { $('pj-results').innerHTML = resultsHtml(); };

function viewHtml() {
  return '<p class="cl-lead">' + esc(note()) + '</p>' + controls() + '<div id="pj-results">' + resultsHtml() + '</div>';
}

/* ── How good are these? ──────────────────────────────────────── */

function testCard() {
  const t = pj.data.test;
  const stats = P.STATS.filter(s => t.stats[s.key]);
  const rest = P.STATS.filter(s => t.rest[s.key]);
  const line = (label, cells) => '<tr><td>' + label + '</td>' + cells.map(c => '<td>' + c + '</td>').join('') + '</tr>';
  const compare = (list, from, a, b) => list.map(s => {
    const x = from[s.key];
    return line(s.label, [x[a].toFixed(2), '<b>' + x[b].toFixed(2) + '</b>', x.won + ' of ' + x.of, pct(x.inside)]);
  }).join('');
  const gain = s => 1 - t.stats[s.key].proj / t.stats[s.key].same;
  const ranked = stats.slice().sort((a, b) => gain(a) - gain(b));
  const worst = ranked[0], best = ranked[ranked.length - 1];
  const named = s => (s.label === s.label.toUpperCase() ? s.label : s.label.toLowerCase());   // PIR stays in capitals
  const names = (t.misses.rows || []).map(([c, n, club, projected, actual]) => '<tr>' + who({ c, n, t: club }, t.misses.season)
    + '<td>' + P.fmt(projected, 'impact') + '</td><td><b>' + P.fmt(actual, 'impact') + '</b></td></tr>').join('');
  return '<section class="cl-card pj-test" aria-labelledby="pj-test-h"><h2 id="pj-test-h">How good are these?</h2>'
    + '<p class="cl-lead">Each season from ' + P.seasonLabel(t.first) + ' to ' + P.seasonLabel(t.last) + ' was projected using only the seasons before it. '
    + 'The average miss is how far a guess was from what happened, so smaller is better. The simple guess to beat is &ldquo;same as last year&rdquo;.</p>'
    + table([['Stat', 1], ['Same as last year'], ['Projection'], ['Better in (seasons)'], ['Inside the range']], compare(stats, t.stats, 'same', 'proj'), 'pj')
    + '<p class="cl-note">The smallest gain is in ' + named(worst) + ': the average miss is only ' + pct(gain(worst)) + ' smaller than with &ldquo;same as last year&rdquo;, '
    + 'and it was smaller in ' + t.stats[worst.key].won + ' of ' + t.stats[worst.key].of + ' seasons. The largest is in ' + named(best) + ': ' + pct(gain(best)) + ' smaller. '
    + 'These misses are only known for players who stayed regulars (' + REGULAR + '). A player who loses that place misses by more.</p>'
    + '<p class="cl-note">The weights inside Impact are learned from all completed seasons, later ones included, so its test is a little kinder than a true forecast.</p>'
    + '<h3>The rest of the season</h3><p class="cl-lead">Tested partway through past seasons, against simply keeping the average so far. '
    + 'Only players who stayed regulars are counted; others miss by more.</p>'
    + table([['Stat', 1], ['Average so far'], ['Projection'], ['Better in (seasons)'], ['Inside the range']], compare(rest, t.rest, 'now', 'mix'), 'pj')
    + '<h3>Up or down?</h3><p class="cl-lead">How often a player moved the way the projection said, compared with last season. '
    + 'Biggest changes means the third of players with the largest projected change.</p>'
    + table([['Stat', 1], ['All players'], ['Biggest changes']], stats.filter(s => t.right[s.key]).map(s => line(s.label, t.right[s.key].map(pct))).join(''), 'pj')
    + (names ? '<h3 id="pj-misses-h">The biggest misses of ' + P.seasonLabel(t.misses.season) + '</h3><p class="cl-lead">In Impact, where a projection was furthest off.</p>'
      + table([['Player', 1], ['Expected'], ['Actual']], names, 'pj') : '')
    + '</section>';
}

/* ── No projection ────────────────────────────────────────────── */

function noneCard() {
  const none = pj.data.now && pj.data.now.none;
  if (!none || !none.length) return '';
  const items = none.slice().sort((a, b) => PlayerNames.surname(a[1]).localeCompare(PlayerNames.surname(b[1])))
    .map(([c, n, t]) => '<li>' + logo(t, 20) + PlayerLinks.link(n, PlayerNames.full(n), { code: c }) + '</li>').join('');
  return '<div id="pj-none" class="cl-card pj-none"><details><summary>No projection (' + none.length + ')</summary>'
    + '<p class="cl-lead">Players of ' + P.seasonLabel(pj.data.now.season) + ' with ' + P.REST_FROM + ' games or more who get no guess: none of the three '
    + 'seasons before has ' + REGULAR + ' in the EuroLeague.</p><ul>' + items + '</ul></details></div>';
}

/* ── The page ─────────────────────────────────────────────────── */

const intro = () => '<p class="pj-intro">What to expect of each player, worked out from earlier seasons and age. Every projection has a range that about '
  + '8 in 10 players who stay regulars land in. <b>PIR</b> is the EuroLeague\'s own index rating. <b>Impact</b> means points per 100 possessions better than an average player. <a href="about.html#projections">How it works</a> &middot; Ages in the whole league: <a href="how-players-age.html">How Players Age</a></p>';

/* Saves the choice in the address, so that what is on screen can be shared. */
function remember() {
  history.replaceState(null, '', P.query(pj.state) || location.pathname);
}

/* The chosen view; a club that is not in it is dropped. */
function openView(view) {
  if (view !== pj.state.view) {
    pj.state.view = view;
    pj.all = false;
    if (!P.playersOf(pj.data, view).some(p => p.t === pj.state.team)) pj.state.team = null;
    remember();
  }
  const none = $('pj-none');
  if (none) none.hidden = view !== 'now';
  $('pj-sub').textContent = 'What to expect from each player in ' + P.seasonLabel(season(view)) + ', and how often that is wrong';
  return viewHtml();
}

function bind() {
  const panel = $('pj-panel');
  panel.addEventListener('change', e => {
    const key = { 'pj-stat': 'stat', 'pj-team': 'team', 'pj-order': 'order' }[e.target.id];
    if (!key) return;
    pj.state[key] = e.target.value || null;
    if (key === 'stat') {   // the order menu depends on the stat
      pj.state.order = P.orderFor(pj.data, pj.state.stat, pj.state.view, pj.state.order);
      $('pj-order').innerHTML = orderOptions();
    }
    remember();
    draw();
  });
  panel.addEventListener('click', e => {
    if (!e.target.closest('button[data-all]')) return;
    pj.all = true;
    draw();
    const next = $('pj-results').querySelectorAll('.pj-list tbody tr')[PJ_SHOWN];   // the button is gone: go on from the first new row
    const link = next && next.querySelector('.pj-name a');
    if (link) link.focus();
  });
}

function render() {
  const views = P.views(pj.data);
  const tabbed = views.length > 1;
  const panel = !views.length ? '<p class="cl-lead">No projections yet. They appear once there is a season to project.</p>'
    : tabbed ? ClubUI.tabs('pj-panel', 'pj-tab-', views.map(v => [v, v === 'next' ? 'Next season' : 'This season']), 'Season')
      : '<div id="pj-panel"></div>';
  $('pj-body').innerHTML = intro() + '<p class="pj-moves" id="pj-moves" hidden></p>' + panel + testCard() + noneCard();
  if (!views.length) return;
  if (tabbed) ClubUI.bindTabs('pj-panel', 'pj-tab-', views, openView, pj.state.view);
  else $('pj-panel').innerHTML = openView(views[0]);
  bind();
}

/* The one link to the Transfers page, when that page has data. */
function fillMoves(there) {
  const box = $('pj-moves');
  if (!there || !box) return;
  box.innerHTML = '<a class="cl-link" href="' + esc(TransfersCore.url({})) + '">Who changed clubs: the Transfers page &rarr;</a>';
  box.hidden = false;
}

async function init() {
  try {
    [pj.data] = await Promise.all([fetchJSON(PJ_FILE), PlayerLinks.ready, ClubLinks.ready]);
    pj.state = P.parseQuery(location.search, pj.data);
    render();
    Moves.has().then(fillMoves);
  } catch (e) {
    console.error('Projections failed to load:', e);
    $('pj-body').innerHTML = ErrorState.loadFailed();
  }
  $('pj-body').removeAttribute('aria-busy');
}

init();
