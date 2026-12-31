'use strict';

/* "How the Game Changed" page. Charts, tiles and table rows come from GameChangedCore (how-the-game-changed-core.js),
   titles and sentences from data/league_history.json (build_league_history.py). The text and the table are drawn first;
   the charts follow when Plotly is there, and stay away when it is blocked. */

const G = GameChangedCore;
const esc = s => PlayerNames.escape(s);
const byId = id => document.getElementById(id);
const narrow = () => window.innerWidth < 640;

function tilesHtml(data) {
  return '<div class="gc-tiles">' + G.headTiles(data).map(t => '<div class="gc-tile"><div class="gc-tile-label">' + esc(t.label) + '</div>'
    + '<div class="gc-tile-value"><span>' + esc(t.from) + ' &rarr;</span> ' + esc(t.to) + '</div>'
    + '<div class="gc-tile-seasons">' + esc(t.fromSeason) + ' &rarr; ' + esc(t.toSeason) + '</div></div>').join('') + '</div>';
}

const figureHtml = (c, text) => '<figure class="gc-figure" id="gc-fig-' + c.field + '" hidden><figcaption>' + esc(c.label) + '</figcaption>'
  + '<div class="gc-chart" id="gc-chart-' + c.field + '" role="img" aria-label="' + esc(c.label + '. ' + text) + '"></div></figure>';

function partHtml({ key, charts }, part, cards) {
  const figures = charts.map(c => figureHtml(c, part.text)).join('');
  const more = key === 'pace' ? '<p class="gc-note">Teams and playoffs: <a href="pace.html">Pace</a></p>' : '';
  return '<section class="stat-card gc-card" aria-labelledby="gc-h-' + key + '"><h2 class="gc-title" id="gc-h-' + key + '">' + esc(part.title) + '</h2>'
    + '<p class="gc-text">' + esc(part.text) + '</p>'
    + (charts.length > 1 ? '<div class="gc-trio">' + figures + '</div>' : figures)
    + (part.note ? '<p class="gc-note">' + esc(part.note) + '</p>' : '') + more + ShareCard.findingButton(cards, key) + '</section>';
}

function tableHtml(data) {
  const head = '<th scope="col" class="sticky-col">Season</th>' + G.COLUMNS.map(c => '<th scope="col">' + esc(c.head) + '</th>').join('');
  const body = G.tableRows(data).map(r => '<tr><th scope="row" class="sticky-col">' + SeasonLinks.link(r.season, esc(seasonLabel(r.season)))
    + (r.soFar ? ' <span class="gc-sofar">so far</span>' : '') + '</th>' + r.cells.map(c => '<td>' + esc(c) + '</td>').join('') + '</tr>').join('');
  return '<section class="stat-card gc-card" aria-labelledby="gc-h-table"><h2 class="gc-title" id="gc-h-table">League averages by season</h2>'
    + '<p class="gc-note">Regular season and Top 16. Per team a game unless the column says otherwise.</p>'
    + '<div class="scroll-x"><table class="standings-tbl gc-table" data-sticky-cols="1"><thead><tr>' + head + '</tr></thead><tbody>' + body + '</tbody></table></div>'
    + '<div class="gc-notes">'
    + '<p>2000-01: many of Europe&rsquo;s top clubs played in another competition that season, the '
    + SeasonLinks.link(SUPRO.season, SUPRO.name, 'season-link', SUPRO.comp) + ', so part of the change to 2001-02 is a change of teams.</p>'
    + '<p>2019-20 was stopped in March 2020; its numbers cover the games played.</p>'
    + '<p>The play-in, playoffs and Final Four are left out: they are usually slower, and not every team plays them.</p>'
    + '<p>How old the players are: <a href="how-players-age.html">How Players Age</a></p>'
    + '<p>What playing at home is worth: <a href="home-court.html">Home Court</a></p>'
    + '<p><a href="about.html#how-the-game-changed">How it works</a></p></div></section>';
}

let drawnAt = '';

/* The parts on the page: a finding that the file does not have has none. */
const partsOf = data => G.PARTS.filter(p => data.parts[p.key]);

/* What a redraw depends on: the screen class and the boxes the labels were placed in. */
const boxes = data => String(narrow()) + partsOf(data).flatMap(p => p.charts).map(c => byId('gc-chart-' + c.field).clientWidth).join();

/* One of three charts side by side is as narrow as a phone's. */
function drawCharts(data, plot) {
  for (const part of partsOf(data)) {
    for (const c of part.charts) byId('gc-fig-' + c.field).hidden = false;   // shown first: a hidden box has no size
  }
  drawnAt = boxes(data);
  for (const part of partsOf(data)) {
    for (const c of part.charts) {
      const el = byId('gc-chart-' + c.field);
      const spec = G.chartSpec(data, c, { small: narrow() || part.charts.length > 1,
        width: el.clientWidth || undefined, height: el.clientHeight || undefined });
      plot(el, spec.data, spec.layout, PLOTLY_CONFIG);
    }
  }
}

async function init() {
  const body = byId('gc-body');
  let data, cards;
  try {
    [data] = await Promise.all([fetchJSON('data/league_history.json'), SeasonLinks.ready]);
    cards = G.cards(data);
    body.innerHTML = '<p class="gc-lede">' + esc(data.lede) + '</p>' + tilesHtml(data)
      + partsOf(data).map(p => partHtml(p, data.parts[p.key], cards)).join('') + tableHtml(data);
  } catch (e) {
    console.error('How the Game Changed failed to load:', e);
    body.innerHTML = ErrorState.loadFailed();
    body.removeAttribute('aria-busy');
    return;
  }
  body.removeAttribute('aria-busy');
  ShareCard.wireFindings(cards, 'how-the-game-changed');
  plotlyReady().then(Plotly => {
    if (!Plotly) return;
    drawCharts(data, Plotly.newPlot);
    ShareCard.showFindings(cards);
    let wait;
    window.addEventListener('resize', () => {
      clearTimeout(wait);
      wait = setTimeout(() => {
        if (boxes(data) !== drawnAt) drawCharts(data, Plotly.react);
      }, 150);
    });
  });
}

init();
