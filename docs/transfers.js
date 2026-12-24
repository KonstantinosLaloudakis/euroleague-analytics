'use strict';

/* Transfers page. Order and wording come from TransfersCore (transfers-core.js), shared page pieces from ClubUI (club-ui.js);
   data from build_transfers.py. */

const TR_DIR = 'data/transfers/';
const TABS = [['moves', 'Moves'], ['results', 'How they turned out']];
const WIKI_LICENCE = 'https://creativecommons.org/licenses/by-sa/4.0/';

/* seasons: season -> its file, null if the request failed; played: code -> the years of a club that is not in the season;
   open: the clubs unfolded on a phone, where all clubs are listed folded */
const tr = { index: null, seasons: new Map(), results: undefined, played: new Map(), open: new Set(), season: null, team: null, view: 'moves' };

const T = TransfersCore;
const { $, esc, teamName, logo, tabs, bindTabs, table } = ClubUI;

const loading = '<p class="cl-lead">Loading&hellip;</p>';
const known = t => Object.prototype.hasOwnProperty.call(TEAM_NAMES, t);
const byName = (a, b) => teamName(a).localeCompare(teamName(b));

/* ── One player ───────────────────────────────────────────────── */

const player = r => PlayerLinks.link(r.n, null, { code: r.c }, 'tr-player');
const mute = html => '<span aria-hidden="true">' + html + '</span>';   // the name is in words beside it
const has = x => x !== null && x !== undefined;
const one = x => (has(x) ? x.toFixed(1).replace('-', '\u2212') : '\u2013');
const count = n => n.toLocaleString('en-US');
const games = n => count(n) + (n === 1 ? ' game' : ' games');

function inRow(r, compared) {
  const numbers = !has(r.p)
    ? '<span class="tr-stats">' + one(r.pts) + ' PTS &middot; ' + one(r.reb) + ' REB &middot; ' + one(r.pir) + ' PIR &middot; ' + games(r.gp) + '</span>'
      + (compared && r.w === null && r.k !== 'own' ? '<span class="tr-none">no comparison</span>' : '')
    : '<span class="tr-stats">projected ' + one(r.p) + ' PIR &middot; got <b>' + one(r.pir) + '</b> &middot; ' + games(r.gp) + '</span>'
      + (has(r.d) ? '<b class="tr-diff" title="Got minus projected, PIR a game">' + T.diffText(r.d) + '</b>' : '');
  const when = T.whenText(r.w);
  return '<li class="tr-row"><span class="tr-name">' + player(r) + '</span><span class="tr-from' + (r.k === 'unknown' ? ' tr-unknown' : '') + '">'
    + esc(T.fromText(r)) + (when ? ' <small>' + when + '</small>' : '') + '</span><span class="tr-nums">' + numbers + '</span></li>';
}

const outItem = club => r => {
  const when = T.whenText(r.w);
  return '<li>' + player(r) + ' <span class="tr-to' + (r.k === 'unknown' ? ' tr-unknown' : '') + '">' + esc(T.toText(r, undefined, club))
    + (when ? ' <small>' + when + '</small>' : '') + '</span></li>';
};

/* A list with its short stays folded away. `item(row)` = one <li>. */
function folded(rows, keepAll, cls, item) {
  const { shown, more } = T.fold(rows, keepAll);
  const list = items => '<ul class="' + cls + '">' + items.map(item).join('') + '</ul>';
  return (shown.length ? list(shown) : '') + (more.length
    ? '<details class="tr-more"><summary>' + (shown.length ? 'and ' : '') + count(more.length) + ' more'
      + ' <small>under ' + T.FOLD_UNDER + ' games</small></summary>' + list(more) + '</details>' : '');
}

/* ── One club ─────────────────────────────────────────────────── */

/* Players of a new club who are not arrivals, on one line. */
function stayedLine(label, rows, keepAll) {
  if (!rows.length) return '';
  const { shown, more } = T.fold(rows, keepAll);
  const names = list => list.map(player).join(', ');
  return '<p class="tr-already"><b>' + label + ':</b> ' + names(shown)
    + (more.length ? (shown.length ? ' ' : '') + '<details class="tr-inline"><summary>' + (shown.length ? 'and ' : '') + count(more.length) + ' more</summary> '
      + names(more) + '</details>' : '') + '</p>';
}

/* `gone` = a club that was not in the season: only where its players went. With all clubs listed, phones show a button
   with the counts and the block folded under it; `level` = the heading level of the club's name. */
function clubBlock(entry, season, keepAll, gone) {
  const c = entry.c, { ins, outs, already, unsure } = T.clubLists(entry);
  const compared = season >= tr.index.first_projection && !isOpen(season);
  const name = esc(teamName(c)), id = esc(c);
  const folds = !tr.team, open = tr.open.has(c);
  const level = gone && folds ? 3 : 2;
  const h = (n, body, attrs) => '<h' + n + (attrs || '') + '>' + body + '</h' + n + '>';
  const link = ClubLinks.url(c, season);
  const only = () => '<a class="tr-only" href="' + esc(T.url({ season, team: c })) + '" aria-label="Only this club: ' + name + '">Only this club</a>';
  const title = '<span class="tr-title">' + mute(logo(c, 32)) + (gone ? '<span>' + name + '</span>' : ClubLinks.link(c, season, name, 'tr-clublink')) + '</span>'
    + (folds ? '<button type="button" class="tr-toggle" id="tr-b-' + id + '" data-club="' + id + '" aria-expanded="' + open + '" aria-controls="tr-f-' + id + '">'
      + mute(logo(c, 32)) + '<span class="tr-tname">' + name + '</span><span class="tr-counts">' + (gone ? '' : count(ins.length) + ' in &middot; ')
      + count(outs.length) + ' out</span></button>' : '');
  const head = '<div class="tr-head">' + h(level, title, ' id="tr-h-' + id + '"') + (folds && !gone ? only() : '') + '</div>';
  const part = (label, body) => '<div class="tr-part">' + h(level + 1, label) + '<div>' + body + '</div></div>';
  const none = text => '<p class="tr-empty">' + text + '</p>';
  const links = folds ? '<p class="tr-links">' + (link && !gone ? '<a href="' + esc(link) + '">Club page</a>' : '') + (gone ? '' : only())
    + '<a class="tr-up" href="#tr-jump">&uarr; All clubs</a></p>' : '';
  return '<section class="cl-card tr-club" id="tr-c-' + id + '" aria-labelledby="tr-h-' + id + '"'
    + (folds ? ' data-open="' + open + '"' : '') + '>' + head + '<div class="tr-fold" id="tr-f-' + id + '">'
    + (gone ? '' : part('In', ins.length ? folded(ins, keepAll, 'tr-ins', r => inRow(r, compared)) : none(T.noArrivals(isOpen(season)))))
    + part('Out', outs.length ? folded(outs, keepAll, 'tr-outs', outItem(c)) : none(T.noDepartures(entry.new, isOpen(season))))
    + stayedLine('Already at the club', already, keepAll) + stayedLine('Not known whether they were already at the club', unsure, keepAll)
    + links + '</div></section>';
}

/* ── The moves of a season ────────────────────────────────────── */

const isOpen = season => season === tr.index.season && !tr.index.over;
const notStarted = season => isOpen(season) && tr.index.started === false;
const hasMoves = data => data.clubs.some(c => c.in.length || c.out.length || c.there.length) || data.left.length > 0;

function creditHtml(season) {
  const link = tr.index.wiki && season !== null && tr.index.wiki[season];
  const href = link && /^https:\/\/en\.wikipedia\.org\//.test(link) ? link : '';
  return '<p class="cl-note tr-credit">Sources: EuroLeague box scores and rosters, the league&rsquo;s player bios, and '
    + (href ? '<a href="' + esc(href) + '">Wikipedia&rsquo;s list of ' + T.season(season) + ' transactions</a>' : 'Wikipedia&rsquo;s transaction lists (from 2016-17)')
    + ' <span class="tr-licence">(<a href="' + WIKI_LICENCE + '">CC BY-SA</a>).</span> &ldquo;Not known&rdquo; means that none of them names a club. '
    + '<a href="about.html#transfers">How it works</a></p>';
}

/* A club that is not in the season: says so, links to its nearest season, and shows who left it if it had just dropped out. */
function absentHtml(team, season, left, keepAll) {
  const near = T.nearest(tr.played.get(team) || [], season, tr.index.seasons);
  return '<div class="cl-card"><p class="tr-absent">' + esc(teamName(team)) + ' was not in the EuroLeague in ' + T.season(season) + '.'
    + (near === null ? '' : ' <a href="' + esc(T.url({ season: near, team })) + '">See its ' + T.season(near) + ' moves</a>') + '</p></div>'
    + (left ? clubBlock(left, season, keepAll, true) : '');
}

function movesHtml() {
  const season = tr.season;
  if (!tr.seasons.has(season)) return loading;
  const data = tr.seasons.get(season);
  if (!data) return ErrorState.loadFailed();
  const title = '<p class="tr-season">' + T.season(season) + (isOpen(season) && !notStarted(season) ? ' so far' : '') + '</p>';
  if (!hasMoves(data)) return title + '<p class="cl-lead">No moves to show for ' + T.season(season) + ' yet.</p>';

  const keepAll = isOpen(season) && T.tooYoung(data.clubs);
  const clubs = data.clubs.slice().sort((a, b) => byName(a.c, b.c));
  const left = data.left.slice().sort((a, b) => byName(a.c, b.c));
  const open = !isOpen(season) ? '' : '<p class="cl-lead">' + (notStarted(season)
    ? 'The season has not started yet: departures are listed where they are known, and arrivals show once they have played.'
    : 'The season is still being played: numbers are so far, and a signing is set beside its projection once the player has 10 games for the club, at 10 minutes a game or more.') + '</p>';

  if (tr.team) {
    const entry = clubs.find(c => c.c === tr.team);
    return title + open + '<a class="tr-all" href="' + esc(T.url({ season })) + '">&larr; All clubs</a>'
      + (entry ? clubBlock(entry, season, keepAll) : absentHtml(tr.team, season, left.find(c => c.c === tr.team), keepAll))
      + creditHtml(season);
  }
  const jump = '<nav class="tr-jump" id="tr-jump" aria-label="Jump to a club">' + clubs.map(c => '<a href="#tr-c-' + esc(c.c) + '" aria-label="' + esc(c.c) + ', ' + esc(teamName(c.c)) + '">'
    + logo(c.c, 22) + '<span>' + esc(c.c) + '</span></a>').join('') + '</nav>';
  return title + open + jump + clubs.map(c => clubBlock(c, season, keepAll)).join('')
    + (left.length ? '<h2 class="tr-left">Clubs that left the EuroLeague</h2><p class="cl-lead">They played the season before but not this one. Here is where their players went.</p>'
      + left.map(c => clubBlock(c, season, keepAll, true)).join('') : '')
    + creditHtml(season);
}

/* ── How they turned out ──────────────────────────────────────── */

const GROUPS = [['move', 'Changed EuroLeague club'], ['stay', 'Stayed at the club'], ['back', 'Came back from outside']];

function groupTable(groups) {
  const rows = GROUPS.filter(([k]) => groups[k] && groups[k].n).map(([k, label]) => {
    const g = groups[k];
    return '<tr><td class="l tr-who">' + label + '</td><td>' + count(g.n) + '</td><td><b>' + T.signed(g.mean) + '</b>'
      + (g.low === null ? '' : '<small>' + T.signed(g.low) + ' to ' + T.signed(g.high) + '</small>') + '</td><td>' + g.miss.toFixed(1) + '</td></tr>';
  }).join('');
  return table([['Players', 1], ['Player seasons'], ['Got minus projected'], ['Typical miss']], rows, 'tr-groups');
}

function surprise(r, i) {
  const from = T.clubName(r.f, r.fn);
  const season = T.season(r.s), team = esc(teamName(r.t));
  return '<li><span class="tr-rank">' + (i + 1) + '</span><span class="tr-main"><span class="tr-name">' + player(r) + '</span>'
    + '<span class="tr-move"><a href="' + esc(T.url({ season: r.s, team: r.t })) + '" aria-label="' + season + ' moves of ' + team + '">' + season + '</a> ' + team
    + (from ? ', from ' + esc(from) : '') + '</span><span class="tr-stats">projected ' + one(r.p) + ' PIR &middot; got ' + one(r.a) + '</span></span>'
    + '<b class="tr-diff">' + T.diffText(r.d) + '</b></li>';
}

function surpriseCard(id, title, rows) {
  return '<section class="cl-card" aria-labelledby="' + id + '"><h2 id="' + id + '">' + title + '</h2>'
    + (rows.length ? '<ol class="tr-surprises">' + rows.map(surprise).join('') + '</ol>' : '<p class="cl-lead">None yet.</p>') + '</section>';
}

function resultsHtml() {
  if (tr.results === undefined) return loading;
  const r = tr.results;
  if (!r) return ErrorState.loadFailed();
  const sentences = T.findings(r.groups);
  if (!sentences.length) return '<p class="cl-lead">No finished season to compare yet.</p>';
  return '<section class="cl-card" aria-labelledby="tr-after"><h2 id="tr-after">What happens after a move</h2>'
    + '<p class="cl-lead">Finished seasons ' + T.season(r.first) + ' to ' + T.season(r.last) + '. For each season we work out what our projection of a player&rsquo;s PIR '
    + 'would have been, from earlier seasons only, for players with a recent regular season. Here is how that compares with what they then did, '
    + 'for players with one club and enough playing time.</p>'
    + groupTable(r.groups) + '<p class="tr-finding">' + esc(sentences.join(' ')) + '</p>'
    + '<p class="cl-note">All in PIR a game. The two numbers under each average are its 95% interval: the range the average itself could '
    + 'reasonably be, allowing for luck. It is not a range for one player: that is the typical miss, how far off one player&rsquo;s projection '
    + 'usually is, in either direction.</p></section>'
    + '<div class="tr-two">' + surpriseCard('tr-above', 'Furthest above their projection', r.above)
    + surpriseCard('tr-below', 'Furthest below their projection', r.below) + '</div>'
    + '<p class="cl-note">Both lists are summer signings only. More on how far off projections can be: <a href="projections.html">Projections</a>.</p>'
    + creditHtml(null);
}

/* ── The page ─────────────────────────────────────────────────── */

const panelHtml = () => (tr.view === 'results' ? resultsHtml() : movesHtml());

/* The club list of the chosen season; hidden on the results tab, which covers every season and club. */
function drawPickers() {
  $('tr-pickers').hidden = tr.view === 'results';
  const data = tr.seasons.get(tr.season);
  const inSeason = data ? data.clubs.map(c => c.c).sort(byName) : [];
  const left = data ? data.left.map(c => c.c).sort(byName) : [];
  const option = t => '<option value="' + esc(t) + '">' + esc(teamName(t)) + '</option>';
  $('tr-club').innerHTML = '<option value="">All clubs</option>' + inSeason.map(option).join('')
    + (left.length ? '<optgroup label="Left the EuroLeague">' + left.map(option).join('') + '</optgroup>' : '')
    + (tr.team && !inSeason.includes(tr.team) && !left.includes(tr.team) ? option(tr.team) : '');
  $('tr-club').value = tr.team || '';
  $('tr-season').value = String(tr.season);
  document.title = 'Transfers' + (tr.view === 'results' ? ': how they turned out' : ' ' + T.season(tr.season) + (tr.team ? ': ' + teamName(tr.team) : ''))
    + ' \u2014 EuroLeague Analytics';
}

const file = name => fetchJSON(TR_DIR + name).catch(e => { console.error('Transfers: ' + name + ' failed to load', e); return null; });

/* Gets what the current view needs and does not have yet. */
async function load() {
  if (tr.view === 'results') {
    if (tr.results === undefined) tr.results = await file('results.json');
    return;
  }
  const season = tr.season, team = tr.team;
  if (!tr.seasons.get(season)) tr.seasons.set(season, await file(season + '.json'));
  const data = tr.seasons.get(season);
  if (team && data && !data.clubs.some(c => c.c === team) && !tr.played.has(team)) {   // which seasons did the club play?
    const club = await fetchJSON('data/clubs/' + team + '.json').catch(() => null);
    tr.played.set(team, club ? club.seasons.map(s => s.season) : []);
  }
}

function draw() {
  drawPickers();
  $('tr-panel').innerHTML = panelHtml();
}

/* After a choice: draw what there is, then again with what had to be loaded. A later choice wins, since draw() reads the state. */
function show() {
  history.replaceState(null, '', T.url({ season: tr.season === tr.index.season ? null : tr.season, team: tr.team, view: tr.view }));
  draw();
  load().then(draw);
}

/* A club's block on a phone: folded or open. */
function setOpen(club, open) {
  if (open) tr.open.add(club);
  else tr.open.delete(club);
  const button = $('tr-b-' + club), block = $('tr-c-' + club);
  if (button) button.setAttribute('aria-expanded', String(open));
  if (block) block.setAttribute('data-open', String(open));
}

/* Goes to a part of the page; a club is unfolded on the way. */
function goTo(id) {
  const target = $(id);
  if (!target) return;
  if (id.startsWith('tr-c-')) setOpen(id.slice(5), true);
  target.setAttribute('tabindex', '-1');
  target.focus({ preventScroll: true });
  target.scrollIntoView();
}

/* A club's button folds and unfolds it. A jump inside the page adds no history, so Back cannot leave the address and
   the page out of step. A click that asks for a new tab or window is the browser's. */
function onClick(e) {
  const toggle = e.target.closest('.tr-toggle');
  if (toggle) return setOpen(toggle.dataset.club, !tr.open.has(toggle.dataset.club));
  const jump = e.target.closest('a[href^="#"]');
  if (!jump || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || e.button > 0) return;
  e.preventDefault();
  goTo(jump.getAttribute('href').slice(1));
}

async function init() {
  try {
    [tr.index] = await Promise.all([fetchJSON(TR_DIR + 'index.json'), ClubLinks.ready, PlayerLinks.ready]);
    if (!tr.index.seasons.length) {
      $('tr-body').innerHTML = '<p class="cl-lead">No transfer data yet.</p>';
    } else {
      const asked = T.parse(location.search);
      tr.season = T.pickSeason(asked.season, tr.index);
      tr.team = asked.team && known(asked.team) ? asked.team : null;
      tr.view = asked.view;
      await load();
      $('tr-body').innerHTML = '<p class="tr-intro">Who each club signed and who left, since ' + T.season(T.FIRST)
        + '. PIR is the league&rsquo;s all-round score for a player&rsquo;s game; all numbers are per game for that club. Where a projection can be worked out from earlier seasons, it stands beside what the player did.</p>'
        + '<div id="tr-pickers" class="tr-pickers"><label>Season <select id="tr-season">'
        + tr.index.seasons.map(s => '<option value="' + s + '">' + T.season(s) + '</option>').join('')
        + '</select></label><label>Club <select id="tr-club"></select></label></div>' + tabs('tr-panel', 'tr-tab-', TABS, 'View');
      let started = false;
      bindTabs('tr-panel', 'tr-tab-', TABS.map(t => t[0]), view => {
        tr.view = view;
        if (started) {
          history.replaceState(null, '', T.url({ season: tr.season === tr.index.season ? null : tr.season, team: tr.team, view }));
          load().then(draw);
        }
        drawPickers();
        return panelHtml();
      }, tr.view);
      started = true;
      $('tr-panel').addEventListener('click', onClick);
      $('tr-season').addEventListener('change', e => { tr.season = Number(e.target.value); tr.open.clear(); show(); });
      $('tr-club').addEventListener('change', e => { tr.team = e.target.value || null; show(); });
      if (location.hash.startsWith('#tr-c-')) goTo(location.hash.slice(1));
    }
  } catch (e) {
    console.error('Transfers failed to load:', e);
    $('tr-body').innerHTML = ErrorState.loadFailed();
  }
  $('tr-body').removeAttribute('aria-busy');
}

init();
