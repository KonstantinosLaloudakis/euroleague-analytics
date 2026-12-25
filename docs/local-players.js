'use strict';

/* Local Players page. Shares, places and the words about the trend come from LocalPlayersCore (local-players-core.js), shared page
   pieces from ClubUI (club-ui.js); data from build_local_players.py. */

const LP_DIR = 'data/local_players/';
const LP_MOST = 10;

/* files = season -> the clubs' player lists, null when the file did not load. */
const lp = { data: null, season: null, team: null, files: new Map(), pending: new Map(), widths: {} };

const C = ClubsCore;
const L = LocalPlayersCore;
const { $, esc, teamName, logo, card, table } = ClubUI;

const pc = x => L.percent(x);
const option = (value, text, selected) => '<option value="' + esc(value) + '"' + (value === selected ? ' selected' : '') + '>' + esc(text) + '</option>';
const seasonText = s => C.season(s) + (s === lp.data.open ? ' so far' : '');
const seasonCell = s => SeasonLinks.link(s, esc(C.season(s)), 'cl-link') + (s === lp.data.open ? ' <small>so far</small>' : '');
/* A club in a season: logo and name, linked to its page where there is one. */
const club = (team, season) => ClubLinks.link(team, season, logo(team) + '<span>' + esc(teamName(team)) + '</span>', 'cl-link');
const player = (p, label) => PlayerLinks.link(p.n, label, { code: p.p });
const clubRow = (team, season) => L.clubRows(lp.data, season).find(r => r.t === team);
const nb = s => '<span class="cl-nb">' + esc(s) + '</span>';
const note = text => '<p class="cl-note">' + text + '</p>';

/* A country as it reads after "born in". */
const country = c => {
  const name = lp.data.countries[c] || c;
  return (['USA', 'Netherlands', 'Dominican Republic', 'Bahamas', 'Central African Republic', 'Seychelles'].includes(name) ? 'the ' : '') + name;
};

/* The season's list of one club: `l` = born in the club's country. */
const squad = (file, row) => file.clubs[row.t] || [];

/* ── Charts: shares by season ─────────────────────────────────── */

/* series = [{cls, name, values}], one value a season, null = no line there. Drawn at the box's width. */
function drawChart(plot, svgId, series, label, tip) {
  const seasons = lp.data.seasons;
  const w = lp.widths[plot] = $(plot).clientWidth || 860;
  const h = Math.round(Math.min(360, Math.max(230, w * 0.42)));
  const x0 = 40, x1 = w - 80, y0 = 10, y1 = h - 24;
  const step = (x1 - x0) / Math.max(1, seasons.length - 1);
  const max = Math.max(0.1, ...series.flatMap(s => s.values.filter(v => v !== null)));
  const gap = max > 0.5 ? 0.2 : 0.1;
  const marks = Math.ceil(max / gap - 1e-9);
  const x = i => +(x0 + i * step).toFixed(1);
  const y = v => +(y1 - v / (marks * gap) * (y1 - y0)).toFixed(1);
  const text = (tx, ty, s, more) => '<text x="' + tx + '" y="' + ty + '"' + (more || ' text-anchor="middle"') + '>' + s + '</text>';

  const grid = Array.from({ length: marks + 1 }, (_, i) => i * gap).map(v => '<line class="lp-grid" x1="' + x0 + '" y1="' + y(v) + '" x2="' + x1 + '" y2="' + y(v) + '"/>'
    + text(x0 - 6, y(v) + 4, Math.round(100 * v) + '%', ' text-anchor="end"')).join('');
  const every = Math.ceil(56 / step);   // room for "2007-08"; the latest season is always named
  const ticks = seasons.map((s, i) => ((seasons.length - 1 - i) % every ? '' : text(x(i), h - 6, C.season(s)))).join('');

  /* Names at the line ends, at least a line apart. A line that stops early is named above its last point. */
  const ends = series.map(s => ({ s, i: s.values.reduce((last, v, i) => (v === null ? last : i), -1) }));
  const right = ends.filter(e => e.i === seasons.length - 1).map(e => ({ e, at: y(e.s.values[e.i]) })).sort((a, b) => a.at - b.at);
  if (right.length === 2) {
    const push = Math.max(0, 15 - (right[1].at - right[0].at)) / 2;
    right[0].at -= push;
    right[1].at += push;
  }
  right.forEach(r => { r.e.at = r.at; });

  const lines = ends.map(({ s, i: end, at }) => {
    const parts = [];
    s.values.forEach((v, i) => {
      if (v === null) return;
      if (i && s.values[i - 1] !== null) parts[parts.length - 1].push(x(i) + ',' + y(v));
      else parts.push([x(i) + ',' + y(v)]);
    });
    /* A club's line has a dot for every season: one played between two missed ones is no line. The others only end in one. */
    const dots = s.values.map((v, i) => (v === null || (s.cls !== 'lp-club' && i !== end) ? '' : '<circle class="lp-dot ' + s.cls + '" cx="' + x(i) + '" cy="' + y(v) + '" r="' + (i === end ? 5 : 3) + '"/>')).join('');
    const name = end < 0 ? '' : at === undefined ? text(x(end), y(s.values[end]) - 9, s.name, ' class="lp-end" text-anchor="middle"')
      : text(x1 + 9, +(at + 4).toFixed(1), s.name, ' class="lp-end"');
    return parts.map(p => '<polyline class="lp-line ' + s.cls + '" points="' + p.join(' ') + '"/>').join('') + dots + name;
  }).reverse().join('');   // the first series on top

  const hits = seasons.map((s, i) => '<rect class="lp-hit" x="' + (x(i) - step / 2).toFixed(1) + '" y="' + y0 + '" width="' + step.toFixed(1) + '" height="' + (y1 - y0) + '">'
    + '<title>' + esc(seasonText(s) + ': ' + tip(i)) + '</title></rect>').join('');

  const svg = $(svgId);
  svg.setAttribute('viewBox', '0 0 ' + w + ' ' + h);
  svg.setAttribute('height', h);
  svg.setAttribute('aria-label', label);
  svg.innerHTML = grid + ticks + lines + hits;
}

const range = () => C.season(lp.data.seasons[0]) + ' to ' + C.season(lp.data.seasons[lp.data.seasons.length - 1]);

function drawTrend() {
  const t = lp.data.trend;
  drawChart('lp-plot', 'lp-svg', [{ cls: 'lp-birth', name: 'Birth', values: t.map(r => r.b) }, { cls: 'lp-nat', name: 'Nationality', values: t.map(r => r.n) }],
    'Share of minutes by local players in each season from ' + range() + ', by birth and by nationality',
    i => 'by birth ' + pc(t[i].b) + ', by nationality ' + pc(t[i].n));
}

function drawClubChart() {
  const points = L.clubLine(lp.data, lp.team), name = teamName(lp.team);
  drawChart('lp-plot2', 'lp-svg2', [{ cls: 'lp-club', name: 'Club', values: points.map(p => p.b) }, { cls: 'lp-league', name: 'League', values: points.map(p => p.league) }],
    'Share of minutes by local players at ' + name + ' and in the whole league, season by season from ' + range(),
    i => (points[i].b === null ? name + ' did not play' : name + ' ' + pc(points[i].b)) + ', league ' + pc(points[i].league));
}

const legend = (list) => '<div class="lp-legend" aria-hidden="true">' + list.map(([cls, name, thin]) => '<span class="' + cls + (thin ? ' lp-thin' : '') + '"><i></i>' + esc(name) + '</span>').join('') + '</div>';
const plot = (id, svg) => '<div id="' + id + '"><svg id="' + svg + '" class="lp-svg" role="img"></svg></div>';

/* ── Clubs, season by season ──────────────────────────────────── */

function drawClubs() {
  const season = lp.season, file = lp.files.get(season);
  const body = L.clubRows(lp.data, season).map(r => {
    const names = file ? squad(file, r).filter(p => p.l).slice(0, 3).map(p => player(p, PlayerNames.short(p.n))).join('') || 'none'
      : file === null ? '\u2013' : '\u2026';
    const list = '<span class="lp-names' + (names === 'none' ? ' lp-none' : '') + '">' + names + '</span>';
    const see = '<a class="lp-see" data-club="' + esc(r.t) + '" href="' + esc(L.url(season, r.t) + '#club') + '" aria-label="' + esc(teamName(r.t) + ': ' + pc(r.b) + ', show the club') + '">' + pc(r.b) + '</a>';
    return '<tr><td class="rk">' + r.k + '</td><td class="l team">' + club(r.t, season) + '</td><td><b>' + see + '</b></td><td>' + pc(r.p) + '</td><td>' + pc(r.n) + '</td>'
      + '<td class="l lp-top">' + list + '</td></tr>'
      + '<tr class="lp-sub"><td></td><td class="l" colspan="4">' + list + '</td></tr>';
  }).join('');
  $('lp-clubs').innerHTML = '<h3>' + esc(seasonText(season)) + '</h3>'
    + table([['#'], ['Club', 1], ['Share of minutes'], ['Share of points'], ['Share of minutes, by nationality'], ['Local players with most minutes', 1]], body, 'lp-clubs', 2)
    + (file === null ? note('The players of this season couldn\u2019t be loaded.') : '')
    + note('Open a share to see the club&rsquo;s local players and its earlier seasons.');
}

/* ── One club ─────────────────────────────────────────────────── */

/* The chart in words: the club's highest and lowest share. */
function clubWords() {
  const rows = L.clubLine(lp.data, lp.team).filter(p => p.row);
  const name = teamName(lp.team);
  const at = p => pc(p.b) + ' in ' + seasonText(p.s);
  if (rows.length < 2) return name + ' has one season here: local players had ' + pc(rows[0].b) + ' of minutes in ' + seasonText(rows[0].s) + ' (league ' + pc(rows[0].league) + ').';
  const high = rows.reduce((a, b) => (b.b > a.b ? b : a)), low = rows.reduce((a, b) => (b.b < a.b ? b : a));
  const span = name + ', ' + rows.length + ' seasons: ';
  if (high.b === low.b) return span + pc(high.b) + ' of minutes by local players in each.';
  return span + 'the highest share of minutes by local players was ' + at(high) + ', the lowest ' + at(low) + '.';
}

function drawPlayers() {
  const season = lp.season, name = teamName(lp.team), row = clubRow(lp.team, season), file = lp.files.get(season);
  if (!row) {
    $('lp-players').innerHTML = '<p class="lp-say">' + esc(name + ' did not play in the EuroLeague in ' + C.season(season) + '.') + '</p>';
    return;
  }
  const league = lp.data.trend.find(r => r.s === season);
  const home = L.home(lp.team);
  const say = '<h3>Local players in ' + esc(seasonText(season)) + '</h3><p class="lp-say">' + esc('Born in ' + home.born + ': ' + pc(row.b) + ' of minutes, '
    + C.ordinal(row.k) + ' of ' + row.of + ' clubs (league ' + pc(league.b) + '). By nationality: ' + pc(row.n) + '.') + '</p>';
  if (!file) {
    $('lp-players').innerHTML = say + note(file === null ? 'The players of this season couldn\u2019t be loaded.' : 'Loading the players\u2026');
    return;
  }
  const list = squad(file, row);
  const mark = p => (p.l ? '' : '<span class="lp-mark">' + esc(p.b ? 'born in ' + country(p.b) : 'birth country unknown') + '</span>');
  const body = list.map(p => '<tr><td class="l name">' + player(p) + mark(p) + '</td><td>' + p.m + '</td><td>' + pc(p.s) + '</td><td>' + p.pts + '</td></tr>').join('');
  $('lp-players').innerHTML = say + (list.length
    ? table([['Player', 1], ['Minutes'], ['Share of minutes'], ['Points']], body)
      + note(esc('Listed: players born in ' + home.born + ' or holding ' + home.holding + '.') + ' Those born elsewhere are marked; they are not in the share by birth.')
    : '<p class="lp-say">' + esc(name + ' had no local players, by birth or by nationality.') + '</p>');
}

function drawClub() {
  $('lp-team').innerHTML = [...new Set(lp.data.clubs.map(r => r.t))].sort((a, b) => teamName(a).localeCompare(teamName(b)))
    .map(t => option(t, teamName(t), lp.team)).join('');
  $('lp-club').innerHTML = esc(clubWords());
  $('lp-legend').innerHTML = legend([['lp-club', teamName(lp.team)], ['lp-league', 'League', true]]);
  drawClubChart();
  drawPlayers();
}

/* ── Where the minutes come from ──────────────────────────────── */

function drawOrigins() {
  const out = L.originRows(lp.data, lp.season), then = lp.season !== out.first;
  const all = out.rows.concat(out.other ? [Object.assign({ name: C.count(out.other.n, 'other country', 'other countries') }, out.other)] : []);
  const max = Math.max(0.01, ...all.map(r => Math.max(r.share, then ? r.first : 0)));
  const bar = (share, cls) => '<span class="lp-bar' + cls + '" style="width:' + (100 * share / max).toFixed(1) + '%" aria-hidden="true"></span>';
  const body = all.map(r => '<tr><td class="l">' + esc(r.name) + bar(r.share, '') + (then ? bar(r.first, ' first') : '') + '</td><td><b>' + pc(r.share) + '</b></td>'
    + (then ? '<td>' + pc(r.first) + '</td>' : '') + '</tr>').join('');
  $('lp-origins').innerHTML = (then ? legend([['lp-birth', seasonText(lp.season)], ['lp-nat', C.season(out.first), true]]) : '')
    + table([['Born in', 1], [nb(C.season(lp.season)) + (lp.season === lp.data.open ? ' so far' : '')]].concat(then ? [[nb(C.season(out.first))]] : []), body, 'lp-bars');
}

/* ── The whole history ────────────────────────────────────────── */

function mostHtml() {
  const body = L.mostLocal(lp.data, LP_MOST).map((r, i) => '<tr><td class="rk">' + (i + 1) + '</td><td class="l">' + seasonCell(r.s) + '</td><td class="l team">' + club(r.t, r.s)
    + '</td><td><b>' + pc(r.b) + '</b></td></tr>').join('');
  return table([['#'], ['Season', 1], ['Club', 1], ['Share of minutes']], body, '', 3);
}

function champsHtml() {
  const rows = L.champions(lp.data);
  const body = rows.map(r => '<tr><td class="l">' + seasonCell(r.s) + '</td><td class="l team">' + club(r.t, r.s) + '</td><td><b>' + pc(r.b) + '</b></td><td>'
    + C.ordinal(r.k) + ' of ' + r.of + '</td></tr>').join('');
  const none = lp.data.seasons.filter(s => s !== lp.data.open && !rows.some(r => r.s === s)).map(C.season);
  return table([['Season', 1], ['Champion', 1], ['Share of minutes'], ['Place']], body, '', 2)
    + note('Place = the champion&rsquo;s place among that season&rsquo;s clubs by share of minutes.' + (none.length ? ' No champion: ' + esc(none.join(', ')) + '.' : ''));
}

function unknownHtml() {
  const list = lp.data.unknown;
  if (!list.length) return '';
  const body = list.map(p => '<tr><td class="l name">' + player(p) + '</td><td class="l team">' + club(p.t, p.s) + '</td><td class="l">' + esc(C.season(p.s)) + '</td><td>' + p.m + '</td></tr>').join('');
  const n = new Set(list.map(p => p.p)).size;   // a player with two clubs has two rows
  return '<details class="lp-unknown"><summary>' + (n === 1 ? 'Player' : 'Players') + ' without a known birth country (' + n + ')</summary>'
    + table([['Player', 1], ['Club', 1], ['Season', 1], ['Minutes']], body) + '</details>';
}

function notesHtml() {
  const steady = lp.data.steady.map(teamName).sort((a, b) => a.localeCompare(b));
  return '<div class="lp-notes">'
    + '<p>A local player was born in the club&rsquo;s country. It says nothing about where a player grew up or was trained. Share of minutes = local players&rsquo; minutes out of the minutes of players whose birth country is known, over all games of a season, playoffs included.</p>'
    + '<p>Birth countries come from the league&rsquo;s player list. Where it had none or a wrong one, often the player&rsquo;s nationality, we filled it in or corrected it from Wikidata and Wikipedia.</p>'
    + '<p>By nationality = the same with the player&rsquo;s nationality. It is today&rsquo;s nationality, and the league keeps only one per player.</p>'
    + '<p>Monaco counts players from France as local too, because it plays in the French league.</p>'
    + '<p>Birth countries are today&rsquo;s countries. Someone born in Sarajevo counts as born in Bosnia and Herzegovina, so a Serbian player born there is not local at a Serbian club. Kosovo counts as a country, as it does in the league&rsquo;s own list.</p>'
    + (steady.length ? '<p>The ' + esc(L.steadyText(lp.data) + ': ' + steady.join(', ')) + '.</p>' : '')
    + '<p>Players without a known birth country are left out of the shares. <a href="about.html#local-players">How it works</a></p></div>'
    + unknownHtml();
}

/* ── The page ─────────────────────────────────────────────────── */

function skeleton() {
  const pick = (id, label) => '<div class="lp-pick"><label for="' + id + '">' + label + '</label><select id="' + id + '"></select></div>';
  return card('lp-trend-h', 'Share of minutes by local players', legend([['lp-birth', 'Born in the club\u2019s country'], ['lp-nat', 'By nationality', true]])
      + plot('lp-plot', 'lp-svg') + '<div class="lp-words" id="lp-words"></div>')
    + pick('lp-season', 'Season')
    + card('lp-clubs-h', 'Clubs, season by season', '<div id="lp-clubs"></div>')
    + '<section class="cl-card" id="lp-one" aria-labelledby="lp-club-h"><h2 id="lp-club-h" tabindex="-1">One club</h2>' + pick('lp-team', 'Club')
    + '<div id="lp-legend"></div>' + plot('lp-plot2', 'lp-svg2') + '<p class="lp-words" id="lp-club" aria-live="polite"></p><div id="lp-players"></div></section>'
    + card('lp-origin-h', 'Where the minutes come from', '<p class="cl-lead">Birth countries of all players, as a share of the season&rsquo;s minutes.</p><div id="lp-origins"></div>')
    + card('lp-most-h', 'Most local teams', '<p class="cl-lead">The ten highest shares of minutes by local players in a finished season.</p><div id="lp-most"></div>')
    + card('lp-champs-h', 'Every champion', '<div id="lp-champs"></div>')
    + card('lp-notes-h', 'Notes', '<div id="lp-notes"></div>');
}

/* Fetches a season's players, never twice at once; a failure is remembered as null until the season is picked again. */
function load(season) {
  if (lp.files.has(season)) return Promise.resolve();
  if (!lp.pending.has(season)) {
    lp.pending.set(season, fetchJSON(LP_DIR + season + '.json').then(file => file, e => {
      console.error('Local Players: season ' + season + ' failed to load:', e);
      return null;
    }).then(file => {
      lp.files.set(season, file);
      lp.pending.delete(season);
    }));
  }
  return lp.pending.get(season);
}

/* The choice goes in the address too, so that what is on screen can be shared. */
const remember = () => history.replaceState(null, '', L.url(lp.season, lp.team));

async function pickSeason(season) {
  lp.season = season;
  if (lp.files.get(season) === null) lp.files.delete(season);   // try a failed one again
  remember();
  drawClubs();
  drawPlayers();
  drawOrigins();
  if (lp.files.has(season)) return;
  await load(season);
  if (lp.season !== season) return;   // another season was picked meanwhile
  drawClubs();
  drawPlayers();
}

function pickTeam(team) {
  lp.team = team;
  remember();
  drawClub();
}

function bind() {
  $('lp-season').addEventListener('change', () => pickSeason(+$('lp-season').value));
  $('lp-team').addEventListener('change', () => pickTeam($('lp-team').value));
  $('lp-clubs').addEventListener('click', e => {
    const a = e.target.closest('a[data-club]');
    if (!a || e.ctrlKey || e.metaKey || e.shiftKey) return;   // a new tab keeps working
    e.preventDefault();
    pickTeam(a.dataset.club);
    $('lp-one').scrollIntoView({ block: 'start' });
    $('lp-club-h').focus({ preventScroll: true });
  });
  if (typeof ResizeObserver === 'undefined') return;
  [['lp-plot', drawTrend], ['lp-plot2', drawClubChart]].forEach(([id, draw]) => new ResizeObserver(() => {
    const w = $(id).clientWidth;
    if (w && w !== lp.widths[id]) draw();
  }).observe($(id)));
}

async function init() {
  try {
    [lp.data] = await Promise.all([fetchJSON(LP_DIR + 'index.json'), ClubLinks.ready, SeasonLinks.ready, PlayerLinks.ready]);
    const start = L.parseQuery(location.search, lp.data);
    lp.season = start.season;
    lp.team = start.team;
    await load(lp.season);
    $('lp-body').innerHTML = skeleton();
    $('lp-season').innerHTML = lp.data.seasons.slice().reverse().map(s => option(s, seasonText(s), lp.season)).join('');
    $('lp-words').innerHTML = L.trendText(lp.data).map(p => '<p>' + esc(p) + '</p>').join('');
    drawTrend();
    drawClubs();
    drawClub();
    drawOrigins();
    $('lp-most').innerHTML = mostHtml();
    $('lp-champs').innerHTML = champsHtml();
    $('lp-notes').innerHTML = notesHtml();
    bind();
    if (location.hash === '#club') $('lp-one').scrollIntoView({ block: 'start', behavior: 'instant' });   // the card was not there when the page opened
  } catch (e) {
    console.error('Local Players failed to load:', e);
    $('lp-body').innerHTML = ErrorState.loadFailed();
  }
  $('lp-body').removeAttribute('aria-busy');
}

init();
