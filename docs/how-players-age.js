'use strict';

/* "How Players Age" page. Tiles, curves, bars and lists come from PlayersAgeCore (how-players-age-core.js), the trend charts
   from GameChangedCore; titles and sentences from data/aging.json (build_aging.py). Text and tables are drawn first; the
   charts follow when Plotly is there, and stay away when it is blocked. */

const A = PlayersAgeCore;
const esc = s => PlayerNames.escape(s);
const byId = id => document.getElementById(id);
const narrow = () => window.innerWidth < 640;

let state = A.parseQuery(location.search);

const seasonCell = (season, comp, cls) => SeasonLinks.link(season, esc(seasonName(season, comp)), cls || 'season-link', comp);
const clubCell = (team, season) => ClubLinks.link(team, season, TeamLogos.name(team));
const player = (name, code) => PlayerLinks.link(name, null, { code });
const note = text => (text ? '<p class="pa-note">' + esc(text) + '</p>' : '');

function table(cls, head, rows) {
  return '<div class="scroll-x"><table class="standings-tbl pa-table ' + cls + '" data-sticky-cols="1"><thead><tr>'
    + head.map(h => '<th scope="col">' + h + '</th>').join('') + '</tr></thead><tbody>' + rows + '</tbody></table></div>';
}

const card = (id, title, inner) => '<section class="stat-card pa-card" id="' + id + '"' + (title ? ' aria-labelledby="pa-h-' + id + '"' : '') + '>'
  + (title ? '<h2 class="pa-title" id="pa-h-' + id + '">' + esc(title) + '</h2>' : '') + inner + '</section>';

function tilesHtml(data) {
  return '<div class="pa-tiles">' + A.headTiles(data).map(t => '<div class="pa-tile"><div class="pa-tile-label">' + esc(t.label) + '</div>'
    + '<div class="pa-tile-value"><span>' + esc(t.from) + ' &rarr;</span> ' + esc(t.to) + '</div>'
    + '<div class="pa-tile-seasons">' + esc(t.fromSeason) + ' &rarr; ' + esc(t.toSeason) + '</div></div>').join('') + '</div>';
}

/* ── Charts ── */

/* The charts of each part. A trend chart is drawn from the rows that have its field, a curve from data.curves. */
function chartsOf(data) {
  const trend = (field, label, unit) => {
    const rows = data.rows.filter(r => r[field] !== undefined);
    return rows.length ? { id: field, label, unit: unit || '', rows } : null;
  };
  const ten = data.rows.find(r => r.ten !== undefined);
  const curve = (key, label) => ({ id: key, label, curve: true });
  return {
    older: [trend('avg', 'Average age, all clubs'), ten && trend('ten', 'Average age of the ' + data.ten.length
      + ' clubs that played every season since ' + seasonLabel(ten.s))].filter(Boolean),
    shares: [trend('u24', 'Minutes of players up to 24, %', '%'), trend('o30', 'Minutes of players 30 and over, %', '%')].filter(Boolean),
    peak: [curve('min', 'Minutes a game, since ' + seasonLabel(data.first)),
      curve('pts', 'Points per minute, % of the league’s, since ' + seasonLabel(data.first)),
      curve('impact', 'Impact per 100 possessions, since ' + seasonLabel(FIRST_PBP_SEASON))],
  };
}

const figureHtml = c => '<figure class="pa-figure" id="pa-fig-' + c.id + '" hidden><figcaption>' + esc(c.label) + '</figcaption>'
  + '<div class="pa-chart" id="pa-chart-' + c.id + '" role="img" aria-label="' + esc(c.alt) + '"></div></figure>';

/* A finding: its title and sentence from the file, then what the page draws for it. */
function partHtml(data, key, inner) {
  const part = data.parts[key] || {};
  return card('pa-' + key, part.title, (part.text ? '<p class="pa-text">' + esc(part.text) + '</p>' : '') + inner + note(part.note));
}

function chartsHtml(data, key, charts) {
  const part = data.parts[key] || {};
  for (const c of charts) {
    c.alt = c.curve ? A.curveSpec(data, c.id, { label: c.label }).text : c.label + '. ' + (part.text || part.title || '');
  }
  return '<div class="' + (charts.length === 3 ? 'pa-trio' : 'pa-duo') + '">' + charts.map(figureHtml).join('') + '</div>';
}

const bars = (data, kind) => '<ul class="pa-changes">'
  + A.changeRows(data, kind).map(r => '<li class="pa-change"><span class="pa-change-label">' + esc(r.label) + '</span>'
    + '<span class="pa-track" aria-hidden="true"><span class="pa-bar' + (r.gain ? ' pa-gain' : '') + '" style="width:'
    + (100 * r.share).toFixed(1) + '%"></span></span><span class="pa-change-text">' + esc(r.text) + '</span></li>').join('') + '</ul>';

const changesCaption = caption => '<p class="pa-caption">' + esc(caption) + ' &plusmn; = the range that luck alone gives.'
  + ' As in the charts above, the falls are probably too large.</p>';

/* The periods: two groups of bars, each with its own scale. */
const erasHtml = data => changesCaption('From 27 to 33, period by period.')
  + [['eraMin', 'Change in minutes a game'], ['eras', 'Change in points per minute']]
    .map(([kind, label]) => '<p class="pa-group">' + label + '</p>' + bars(data, kind)).join('');

/* ── Youngest and oldest ── */

function listHtml(data) {
  const spec = A.LISTS.find(l => l.key === state.list);
  const rows = A.listRows(data, state.list, state.end);
  if (!rows.length) return '<p class="pa-note">Nobody yet.</p>';
  const head = ['Player', 'Age'].concat(spec.head ? [spec.head] : [], 'Club', 'Game');
  return table('pa-list-table', head, rows.map(r => '<tr><th scope="row" class="sticky-col"><span class="pa-rank">' + r.rank + '.</span> '
    + player(r.name, r.code) + '</th><td class="pa-nowrap">' + esc(r.age) + '</td>'
    + (spec.head ? '<td>' + esc(r.value) + '</td>' : '')
    + '<td>' + clubCell(r.team, r.season) + '</td><td><span class="pa-nowrap">v ' + TeamLogos.name(r.opp) + ', ' + esc(r.date)
    + '</span><span class="pa-sub">' + seasonCell(r.season, r.comp) + (r.current ? ' &middot; this season' : '') + '</span></td></tr>').join(''));
}

const leftOut = n => (n ? ' ' + esc(n) + (n === 1 ? ' player without a known birth date is' : ' players without a known birth date are')
  + ' left out.' : '');

function recordsHtml(data) {
  const options = A.LISTS.map(l => '<option value="' + l.key + '"' + (l.key === state.list ? ' selected' : '') + '>' + esc(l.label) + '</option>').join('');
  const end = (id, label) => '<button type="button" class="pa-btn" id="pa-' + id + '" aria-pressed="'
    + (state.end === id) + '">' + label + '</button>';
  return card('records', 'Youngest and oldest', '<div class="pa-pick"><select id="pa-list" aria-label="List">' + options + '</select>'
    + '<div class="pa-ends" role="group" aria-label="Youngest or oldest">' + end('young', 'Youngest') + end('old', 'Oldest') + '</div></div>'
    + '<div id="pa-rows">' + listHtml(data) + '</div>'
    + '<p class="pa-note">Since ' + seasonLabel(data.first) + '. Qualifying rounds are not counted.' + leftOut(data.unknown.players) + '</p>');
}

function scorersHtml(data) {
  const rows = data.by_age.map(r => '<tr><th scope="row" class="sticky-col">' + esc(r.age) + '</th><td class="pa-left">' + player(r.n, r.c)
    + '</td><td>' + esc(r.ppg.toFixed(1)) + '</td><td>' + esc(r.gp) + '</td><td class="pa-left">' + clubCell(r.t, r.s)
    + '</td><td class="pa-left pa-nowrap">' + seasonCell(r.s, r.comp) + '</td></tr>').join('');
  return card('pa-scorers', 'The best scorer at every age', '<p class="pa-caption">The most points a game in a finished season since '
    + seasonLabel(data.first) + ', at least ' + esc(data.min_games) + ' games. Age on 1 October. Qualifying rounds are not counted.</p>'
    + table('pa-scorer-table', ['Age', 'Player', 'Points a game', 'Games', 'Club', 'Season'], rows));
}

function clubsHtml(data) {
  const playing = data.clubs.s === data.current;
  const rows = data.clubs.rows.map(r => '<tr><th scope="row" class="sticky-col">' + clubCell(r.t, data.clubs.s) + '</th><td>'
    + esc(r.a.toFixed(1)) + '</td></tr>').join('');
  return card('pa-clubs', playing ? 'This season’s clubs by age' : 'Clubs by age in ' + seasonLabel(data.clubs.s),
    '<p class="pa-caption">Average age on 1 October, weighted by minutes, youngest first.' + (playing ? ' So far.' : '') + '</p>'
    + table('pa-club-table', ['Club', 'Average age'], rows));
}

function seasonsHtml(data) {
  const champion = (c, season) => c.a.toFixed(1) + ' ' + ClubLinks.link(c.c, season, TeamLogos.name(c.c))
    + (c.comp === SUPRO.comp ? ' ' + SUPRO_MARK : '');
  const rows = data.rows.slice().reverse().map(r => '<tr><th scope="row" class="sticky-col">' + SeasonLinks.link(r.s, esc(seasonLabel(r.s)))
    + (r.s === data.current ? ' <span class="pa-sofar">so far</span>' : '') + '</th>'
    + [r.avg.toFixed(1), r.u24.toFixed(1), r.mid.toFixed(1), r.o30.toFixed(1), String(r.n35)].map(v => '<td>' + esc(v) + '</td>').join('')
    + '<td>' + (r.ch.length ? r.ch.map(c => '<span class="pa-champ">' + champion(c, r.s) + '</span>').join(' ') : '&ndash;') + '</td></tr>').join('');
  const supro = data.rows.some(r => r.ch.some(c => c.comp === SUPRO.comp));
  return card('pa-seasons', 'Every season', '<p class="pa-caption">Age on 1 October. The average and the shares of minutes are weighted by '
    + 'minutes; games without minutes are left out.</p>'
    + table('pa-season-table', ['Season', 'Average age', 'Up to 24, %', '25 to 29, %', '30 and over, %', 'Players 35+', 'Champion’s age'], rows)
    + (supro ? '<p class="pa-note">' + SUPRO_MARK + ' = SuproLeague.</p>' : ''));
}

function creditHtml(data) {
  const supro = data.by_age.concat(...Object.values(data.lists).flatMap(l => Object.values(l))).some(r => r.comp === SUPRO.comp);
  return (isFiba(data.first) ? fibaCredit(data.first) : '') + (supro ? SUPRO_CREDIT : '');
}

/* ── The page ── */

function pageHtml(data, charts) {
  return (data.lede ? '<p class="pa-lede">' + esc(data.lede) + '</p>' : '') + tilesHtml(data)
    + partHtml(data, 'older', chartsHtml(data, 'older', charts.older))
    + partHtml(data, 'shares', chartsHtml(data, 'shares', charts.shares))
    + partHtml(data, 'peak', chartsHtml(data, 'peak', charts.peak)
      + '<p class="pa-note" id="pa-curve-note" hidden>Each line is the difference from age 27. The band is the range that luck alone gives. How big the rise at the youngest ages is depends on the method.</p>')
    + partHtml(data, 'skills', changesCaption('Change per minute from 27 to 33, against the league of each season.') + bars(data, 'skills'))
    + (data.parts.eras ? partHtml(data, 'eras', erasHtml(data)) : '')
    + recordsHtml(data) + scorersHtml(data) + clubsHtml(data) + seasonsHtml(data)
    + '<p class="pa-more"><a href="about.html#how-players-age">How it works</a></p>' + creditHtml(data);
}

/* The choice goes into the address, so that what is on screen can be shared. */
function choose(data, next) {
  state = next;
  byId('pa-rows').innerHTML = listHtml(data);
  for (const end of ['young', 'old']) byId('pa-' + end).setAttribute('aria-pressed', String(end === state.end));
  history.replaceState(null, '', location.pathname + A.query(location.search, state) + '#records');
}

function listen(data) {
  byId('pa-list').addEventListener('change', () => choose(data, { list: byId('pa-list').value, end: state.end }));
  for (const end of ['young', 'old']) byId('pa-' + end).addEventListener('click', () => choose(data, { list: state.list, end }));
}

let drawnAt = '';

const PHONE_BOX = 296;   // the width of a chart on a phone
const TICK_ROOM = 64;    // pixels a season's name needs under a chart

/* GameChangedCore's ticks are made for fewer seasons than go back to FIBA's: on a narrow box every second one. */
function thinTicks(axis, width) {
  if (width / axis.tickvals.length >= TICK_ROOM) return;
  axis.tickvals = axis.tickvals.filter((_, i) => i % 2 === 0);
  axis.ticktext = axis.tickvals;
}

/* What a redraw depends on: the screen class and the boxes of the charts. */
const boxes = all => String(narrow()) + all.map(c => byId('pa-chart-' + c.id).clientWidth).join();

function drawCharts(data, charts, plot) {
  const all = Object.values(charts).flat();
  for (const c of all) byId('pa-fig-' + c.id).hidden = false;   // shown first: a hidden box has no size
  byId('pa-curve-note').hidden = false;                        // it speaks of the lines just shown
  drawnAt = boxes(all);
  for (const group of Object.values(charts)) {
    for (const c of group) {
      const el = byId('pa-chart-' + c.id);
      const small = narrow() || group.length > 1;
      const spec = c.curve ? A.curveSpec(data, c.id, { small })
        : GameChangedCore.chartSpec({ rows: c.rows, current: data.current }, { field: c.id, label: c.label, unit: c.unit },
          { small, width: el.clientWidth || undefined, height: el.clientHeight || undefined });
      if (!c.curve) thinTicks(spec.layout.xaxis, el.clientWidth || PHONE_BOX);
      plot(el, spec.data, spec.layout, PLOTLY_CONFIG);
    }
  }
}

async function init() {
  const body = byId('pa-body');
  let data, charts;
  try {
    [data] = await Promise.all([fetchJSON('data/aging.json'), SeasonLinks.ready, ClubLinks.ready, PlayerLinks.ready]);
    charts = chartsOf(data);
    body.innerHTML = pageHtml(data, charts);
  } catch (e) {
    console.error('How Players Age failed to load:', e);
    body.innerHTML = ErrorState.loadFailed();
    body.removeAttribute('aria-busy');
    return;
  }
  body.removeAttribute('aria-busy');
  byId('pa-since').textContent = ' since ' + seasonLabel(data.first);
  listen(data);
  /* The lists are drawn after the browser looked for the address's #records. */
  const toRecords = location.hash === '#records';
  if (toRecords) byId('records').scrollIntoView();
  const at = window.scrollY;
  plotlyReady().then(Plotly => {
    if (!Plotly) return;
    drawCharts(data, charts, Plotly.newPlot);
    if (toRecords && window.scrollY === at) byId('records').scrollIntoView();   // the charts above took room
    let wait;
    window.addEventListener('resize', () => {
      clearTimeout(wait);
      wait = setTimeout(() => {
        if (boxes(Object.values(charts).flat()) !== drawnAt) drawCharts(data, charts, Plotly.react);
      }, 150);
    });
  });
}

init();
