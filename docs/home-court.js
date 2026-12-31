'use strict';

/* "Home Court" page. Tiles, rows, charts and pictures come from HomeCourtCore (home-court-core.js); titles and sentences from
   data/home_court.json (build_home_court.py). Text, rows and tables are drawn first; the two charts by season follow
   when Plotly is there, and stay away when it is blocked. */

const H = HomeCourtCore;
const esc = s => PlayerNames.escape(s);
const byId = id => document.getElementById(id);

/* A season's name is kept whole: a phone would break it at its hyphen. Takes text or HTML, but no attribute. */
const whole = html => html.replace(/\b\d{4}-\d{2,4}\b/g, '<span class="hc-nowrap">$&</span>');
const said = text => whole(esc(text));

const commas = n => esc(H.crowdText(n));
const note = text => (text ? '<p class="hc-note">' + said(text) + '</p>' : '');
const caption = text => '<p class="hc-caption">' + said(text) + '</p>';
const LUCK = '± = how far luck could have moved the figure.';
const sub = text => '<span class="hc-sub">' + text + '</span>';
const sofar = (season, data) => (season === data.current ? ' <span class="hc-sofar">so far</span>' : '');

const clubLink = (team, season, name) => ClubLinks.link(team, season, TeamLogos.html(team, { decorative: true }) + ' ' + name);
const clubCell = (team, season) => clubLink(team, season, TeamLogos.name(team));
/* The name in one span: a link that is a flex box would take its parts apart. */
const seasonCell = (season, comp, name) => SeasonLinks.link(season, '<span>' + said(name || seasonName(season, comp)) + '</span>',
  'season-link', comp) + (isFiba(season) ? ' ' + FIBA_MARK : '');

/* The first cell of each row heads it. */
function table(cls, head, rows) {
  return '<div class="scroll-x"><table class="standings-tbl hc-table ' + cls + '" data-sticky-cols="1"><thead><tr>'
    + head.map(h => '<th scope="col">' + h + '</th>').join('') + '</tr></thead><tbody>'
    + rows.map(cells => '<tr><th scope="row" class="sticky-col">' + cells[0] + '</th>'
      + cells.slice(1).map(c => '<td>' + c + '</td>').join('') + '</tr>').join('') + '</tbody></table></div>';
}

/* A finding: its title and sentence from the file, then what the page draws for it and the button of its picture. No
   finding, no part. */
function partHtml(part, id, inner, button) {
  if (!part) return '';
  return '<section class="stat-card hc-card" id="' + id + '" aria-labelledby="h-' + id + '"><h2 class="hc-title" id="h-' + id + '">'
    + said(part.title) + '</h2><p class="hc-text">' + said(part.text) + '</p>' + inner + note(part.note) + button + '</section>';
}

function tilesHtml(data) {
  return '<div class="hc-tiles">' + H.headTiles(data).map(t => '<div class="hc-tile"><div class="hc-tile-label">' + esc(t.label) + '</div>'
    + '<div class="hc-tile-value">' + esc(t.value) + '</div><div class="hc-tile-sub">'
    + (t.club ? esc(TEAM_NAMES[t.club] || t.club) + ', ' : '') + said(t.sub) + '</div></div>').join('') + '</div>';
}

/* ── Rows ── */

const pct = x => (100 * x).toFixed(1) + '%';
const row = (label, track, text) => '<li class="hc-row"><span class="hc-label">' + label + '</span><span class="hc-track" aria-hidden="true">'
  + track + '</span><span class="hc-value">' + esc(text) + '</span></li>';
const list = (cls, rows) => '<ul class="hc-rows ' + cls + '">' + rows.join('') + '</ul>';
const bar = share => '<span class="hc-bar" style="width:' + pct(share) + '"></span>';
/* A dot with the range that luck gives, on a line at zero. */
const dot = p => (p.dot === null ? '' : '<span class="hc-zero" style="left:' + pct(p.zero) + '"></span><span class="hc-range" style="left:'
  + pct(p.from) + ';width:' + pct(p.to - p.from) + '"></span><span class="hc-dot" style="left:' + pct(p.dot) + '"></span>');

const column = (title, inner, cls) => '<div class="hc-column' + (cls ? ' ' + cls : '') + '"><h3 class="hc-h3">' + said(title) + '</h3>' + inner + '</div>';
const duo = (...columns) => '<div class="hc-duo">' + columns.join('') + '</div>';

const figureHtml = (id, label, alt) => '<figure class="hc-figure" id="hc-fig-' + id + '" hidden><figcaption>' + said(label) + '</figcaption>'
  + '<div class="hc-chart" id="hc-chart-' + id + '" role="img" aria-label="' + esc(label + ' ' + alt) + '"></div></figure>';

function sourcesHtml(data) {
  const s = H.sourceRows(data);
  const bars = rows => list('hc-bars', rows.map(r => row(esc(r.label), bar(r.share), r.text)));
  return duo(column(H.SOURCE_LABELS.points, bars(s.points)),
    s.quarters.length ? column(H.SOURCE_LABELS.quarters, bars(s.quarters)) : '') + caption(LUCK);
}

function closedHtml(data) {
  const pairs = H.closedRows(data);
  return duo(...pairs.map(p => column(p.label, list('hc-pairs', p.rows.map(r => row(said(r.label), dot(r), r.text))))))
    + (pairs.length ? caption(LUCK + (pairs.every(p => p.fromZero) ? ' The scale starts at 0.' : '')) : '');
}

/* Two charts of the same groups. The first is what one sees; the second is the comparison that counts. */
function crowdsHtml(data) {
  const rows = H.groupRows(data);
  return caption('Games by their crowd, as a share of the home club’s usual crowd that season.')
    + duo(column('1. As it looks: home wins', caption('Games as they ended, not allowing for the opponent.')
      + list('hc-groups hc-raw', rows.map(r => row(esc(r.label), bar(r.winShare), r.winText)))),
    column('2. Allowing for the opponent', caption('Points a game more or fewer than in front of the usual crowd. ' + LUCK)
      + list('hc-groups', rows.map(r => row(esc(r.label), dot(r), r.edgeText))), 'hc-after'));
}

function abroadHtml(data) {
  return table('hc-abroad-table', ['Club', 'Season', 'City', 'Games', 'Won'], data.abroad.rows.map(r => [clubCell(r.c, r.s),
    seasonCell(r.s) + sofar(r.s, data), esc(r.city) + sub(esc(r.country)), esc(r.n), esc(r.w)]));
}

function clubsHtml(data) {
  /* Named in full at every width: codes would not show that the list is by name. */
  const full = code => clubLink(code, undefined, '<span>' + esc(TEAM_NAMES[code] || code) + '</span>');
  return caption('How many more points a game home is worth to each club than to the league in the same seasons. The middle '
    + 'line is the league; to the right of it home is worth more. ' + LUCK)
    + list('hc-clubs', H.clubRows(data).map(r => row(full(r.code) + '<span class="hc-sub">' + esc(r.n) + ' home games</span>',
      dot(r), r.text)));
}

function attendanceHtml(data) {
  let html = figureHtml('crowd', H.CROWD_LABEL, data.parts.attendance.text);
  if (data.crowds) {
    const now = data.crowds.s === data.current;
    html += '<h3 class="hc-h3">' + (now ? 'This season’s clubs' : 'Clubs in ' + said(seasonLabel(data.crowds.s))) + '</h3>'
      + caption('Average home crowd, largest first.' + (now ? ' So far.' : ''))
      + table('hc-crowd-table', ['Club', 'Home games', 'Average crowd'],
        data.crowds.rows.map(r => [clubCell(r.c, data.crowds.s), esc(r.n), commas(r.avg)]));
  }
  if (data.largest.length) {
    html += '<h3 class="hc-h3">The largest crowds</h3>' + caption('One game a club.')
      + table('hc-largest', ['Game', 'Crowd', 'Season', 'Replay'], data.largest.map(g => [
        clubCell(g.c, g.s) + ' <span class="hc-v">v</span> ' + clubCell(g.o, g.s)
          + sub(esc(g.hs) + '–' + esc(g.as) + ', ' + esc(ClubsCore.date(g.dt))),
        commas(g.crowd), seasonCell(g.s, g.comp) + sofar(g.s, data),
        g.r ? '<a class="hc-replay" href="replay.html?season=' + Number(g.s) + '&amp;game=' + Number(g.g) + '">Replay</a>' : '–']));
  }
  return html;
}

/* Newest first; in the season of two competitions each row says which it is, the EuroLeague first. */
function seasonsHtml(data) {
  const two = data.rows.some(r => r.comp);
  const rows = data.rows.slice().sort((a, b) => b.s - a.s || (a.comp ? 1 : 0) - (b.comp ? 1 : 0));
  return '<section class="stat-card hc-card" id="hc-seasons" aria-labelledby="h-hc-seasons"><h2 class="hc-title" id="h-hc-seasons">Every season</h2>'
    + caption('Games, home wins and points: regular season and group stages, without the games abroad. Crowds: all games but the Final '
      + 'Four. ' + LUCK)
    + table('hc-season-table', ['Season', 'Games', 'Home wins, %', 'Points a game', 'Average crowd', 'Crowds known, %'], rows.map(r => [
      seasonCell(r.s, r.comp, competitionName(r.s, r.comp, two)) + sofar(r.s, data), esc(r.n), esc(Math.round(r.win)),
      esc(H.rangeText(r.v, r.e)),
      commas(r.crowd) + (r.s === data.no_crowds && r.crowd !== null ? sub('mostly without spectators') : ''),
      esc(Math.floor(r.known))]))   // never "100" for a season with a crowd missing
    + '</section>';
}

function creditHtml(data) {
  const supro = data.rows.concat(data.largest).some(r => r.comp === SUPRO.comp);
  return whole((isFiba(data.first) ? fibaCredit(data.first) : '') + (supro ? SUPRO_CREDIT : ''));
}

/* ── The page ── */

function pageHtml(data, cards) {
  const p = data.parts;
  const part = (key, inner, id = 'hc-' + key) => partHtml(p[key], id, p[key] ? inner() : '', ShareCard.findingButton(cards, key));
  return (data.lede ? '<p class="hc-lede">' + said(data.lede) + '</p>' : '') + tilesHtml(data)
    + part('worth', () => figureHtml('edge', H.EDGE_LABEL + '. The thin line through a dot shows how far luck could have moved the figure.', p.worth.text))
    + part('sources', () => sourcesHtml(data))
    + part('closed', () => closedHtml(data))
    + part('crowds', () => crowdsHtml(data))
    + part('abroad', () => abroadHtml(data))
    + part('clubs', () => clubsHtml(data))
    + part('attendance', () => attendanceHtml(data), 'attendance')
    + seasonsHtml(data)
    + '<p class="hc-more"><a href="about.html#home-court">How it works</a></p>' + creditHtml(data);
}

const CHARTS = { edge: H.edgeSpec, crowd: H.crowdSpec };
let drawnAt = '';

/* The charts on the page: a part without its figures has none. */
const charts = () => Object.keys(CHARTS).filter(id => byId('hc-fig-' + id));
const boxes = () => charts().map(id => byId('hc-chart-' + id).clientWidth).join();

function drawCharts(data, plot) {
  for (const id of charts()) byId('hc-fig-' + id).hidden = false;   // shown first: a hidden box has no size
  drawnAt = boxes();
  for (const id of charts()) {
    const el = byId('hc-chart-' + id);
    const spec = CHARTS[id](data, { width: el.clientWidth || undefined });
    plot(el, spec.data, spec.layout, PLOTLY_CONFIG);
  }
}

async function init() {
  const body = byId('hc-body');
  let data, cards;
  try {
    [data] = await Promise.all([fetchJSON('data/home_court.json'), SeasonLinks.ready, ClubLinks.ready]);
    cards = H.cards(data);
    body.innerHTML = pageHtml(data, cards);
  } catch (e) {
    console.error('Home Court failed to load:', e);
    body.innerHTML = ErrorState.loadFailed();
    body.removeAttribute('aria-busy');
    return;
  }
  body.removeAttribute('aria-busy');
  ShareCard.wireFindings(cards, 'home-court');
  byId('hc-since').innerHTML = ' since ' + said(seasonLabel(data.first));
  /* The parts are drawn after the browser looked for the address's #attendance. */
  const target = location.hash ? byId(location.hash.slice(1)) : null;
  if (target) target.scrollIntoView();
  const at = window.scrollY;
  plotlyReady().then(Plotly => {
    if (!Plotly) return;
    drawCharts(data, Plotly.newPlot);
    ShareCard.showFindings(cards);
    if (target && window.scrollY === at) target.scrollIntoView();   // the chart above took room
    let wait;
    window.addEventListener('resize', () => {
      clearTimeout(wait);
      wait = setTimeout(() => { if (boxes() !== drawnAt) drawCharts(data, Plotly.react); }, 150);
    });
  });
}

init();
