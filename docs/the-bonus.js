'use strict';

/* "The Bonus" page. Rows and pictures come from BonusCore (the-bonus-core.js); titles and sentences from
   data/team_fouls/index.json, the season table from data/team_fouls/{season}.json (build_team_fouls.py). */

const B = BonusCore;
const DIR = 'data/team_fouls/';
const FAILED = 'This season couldn’t be loaded.';
const esc = s => PlayerNames.escape(s);
const byId = id => document.getElementById(id);

/* files = season -> its file, null when it did not load. */
const tb = { data: null, season: null, files: new Map() };

const RULE = 'Each team can commit four fouls in a quarter. From the fifth on, a foul by the defence on a player who is not shooting brings two free throws.';
const WORDS = 'An attack is one team’s turn with the ball; an offensive rebound keeps it going. A team is “at the limit” when it '
  + 'already has four or more fouls in the quarter as the other team’s attack starts.';

const whole = html => html.replace(/\b\d{4}-\d{2,4}\b/g, '<span class="tb-nowrap">$&</span>');
const said = text => whole(esc(text));
const caption = text => '<p class="tb-caption">' + said(text) + '</p>';
const pct = x => (100 * x).toFixed(2) + '%';
const at = (cls, left) => '<span class="' + cls + '" style="left:' + pct(left) + '"></span>';
const yearSpan = () => seasonLabel(tb.data.span.from) + ' to ' + seasonLabel(tb.data.span.to);
/* An index without the finished seasons' figures (no --all yet) has a team table and nothing about points. */
const hasWorth = () => !!(tb.data.span && tb.data.limit && tb.data.limit.v !== null);

/* Text for a screen reader only: what the eye reads from the drawing. */
const hidden = text => '<span class="tb-hidden">' + text + '</span>';
const row = (cls, label, track, text, more) => '<li class="tb-row' + cls + '"><span class="tb-label">' + label + '</span>'
  + '<span class="tb-track" aria-hidden="true">' + track + '</span><span class="tb-value">' + esc(text) + (more ? hidden(' ' + esc(more)) : '')
  + '</span></li>';
const bar = share => '<span class="tb-bar" style="width:' + pct(share) + '"></span>';
const list = (cls, rows) => '<ul class="tb-rows ' + cls + '">' + rows.join('') + '</ul>';
/* A line across a list, in words: what is under it is at the limit. */
const divider = text => '<li class="tb-divider">' + said(text) + '</li>';
const rangeMark = p => '<span class="tb-range" style="left:' + pct(p.from) + ';width:' + pct(p.to - p.from) + '"></span>' + at('tb-dot', p.dot);

/* ── The findings ── */

function priceHtml(data) {
  const rows = B.priceRows(data).map(r => (r.fifth ? divider('The limit is passed: from here on, two free throws') : '')
    + row(r.bonus ? ' tb-bonus' : '', esc(r.label), bar(r.share), r.text));
  return caption('Share of a team’s personal fouls that bring two or more free throws, by the foul’s number in the quarter. ' + yearSpan() + '.')
    + list('tb-price', rows);
}

function valueHtml(data) {
  const { min, max, step } = B.valueScale(data);
  const rows = B.valueRows(data).map(r => (r.marked ? divider('At the limit' + (step ? ': ' + step + ' points from three fouls to four' : '')) : '')
    + row(r.k >= 4 ? ' tb-bonus' : '', esc(r.label), rangeMark(r), r.text, r.range));
  return caption('Points an attack, by the fouls the defence has in the quarter when the attack starts. The line through a dot shows '
    + 'how far luck could have moved it. Late and one-sided stretches are left out. ' + yearSpan() + '.')
    + list('tb-value-rows', rows)
    + '<div class="tb-axis"><span></span><span class="tb-ends"><span>' + min.toFixed(2) + ' points</span><span>' + max.toFixed(2)
    + '</span></span><span></span></div>' + '<p class="tb-caption">The scale starts at ' + min.toFixed(2) + ', not at 0.</p>';
}

function targetHtml(data) {
  return caption('Share of a team’s fouls on attacking players, by who is fouled, when the team has three fouls in the quarter and '
    + 'when it has four. Offensive fouls and the last 2 minutes of the 4th quarter are left out. ' + yearSpan() + '.')
    + B.targetGroups(data).map(g => '<h3 class="tb-h3">' + esc(g.label) + '</h3>'
      + list('tb-price', g.rows.map(r => row(r.bonus ? ' tb-bonus' : '', esc(r.label), bar(r.share), r.text)))).join('');
}

function sizeHtml(data) {
  const bars = rows => list('tb-size', rows.map(r => row('', esc(r.label), bar(r.share), r.text)));
  const extremes = B.sizeExtremes(data, TEAM_NAMES);
  return caption('Points a team a game, ' + yearSpan() + '. A team’s balance is the attacks it gets against a team at the limit, less those '
    + 'it defends at the limit. Nine in ten teams end a season with a balance worth between the two ends below.')
    + bars(B.sizeRows(data))
    + (extremes.length ? '<h3 class="tb-h3">' + esc(B.EXTREMES) + '</h3>' + bars(extremes) : '');
}

/* One link over the code and its figure, so that the two stay together and are easy to hit. A screen reader gets the club's
   name, not its code. */
function clubChip(c) {
  const name = esc(TEAM_NAMES[c.c] || c.c);
  return '<li>' + ClubLinks.link(c.c, undefined, '<abbr title="' + name + '" aria-hidden="true">' + esc(c.c) + '</abbr>' + hidden(name)
    + ' <span>' + esc(c.text) + '</span>', 'tb-club') + '</li>';
}

function habitHtml(data) {
  const most = B.coachScale(data);
  const rows = B.coachRows(data).map(r => '<li class="tb-coach"><a class="tb-name" href="coaches.html?code=' + encodeURIComponent(r.key) + '">'
    + esc(r.name) + '</a><span class="tb-track" aria-hidden="true">' + at('tb-zero', 0.5)
    + r.clubs.map(c => at('tb-club-dot', c.at)).join('') + rangeMark(r) + '</span><span class="tb-value">' + esc(r.text) + '</span>'
    + '<ul class="tb-clubs">' + r.clubs.map(clubChip).join('') + '</ul></li>');
  return caption('Attacks a game a team defended at the limit, against the league’s average that season, for teams coached by each one. '
    + 'Listed: 100 or more games at two or more clubs, counting seasons with at least 10 games at a club; finished seasons from '
    + yearSpan() + '. By family name, not a ranking.')
    + '<p class="tb-legend" aria-hidden="true"><span><i class="tb-key-dot"></i>all clubs</span><span><i class="tb-key-range"></i>luck range</span>'
    + '<span><i class="tb-key-club"></i>one club</span><span><i class="tb-key-zero"></i>league average</span></p>'
    + '<div class="tb-axis tb-habit-axis" aria-hidden="true"><span></span><span class="tb-ends"><span>&minus;' + most + ' fewer</span><span>0</span><span>more +'
    + most + '</span></span><span></span></div>'
    + list('tb-coaches', rows);
}

function partHtml(part, id, inner, button) {
  if (!part) return '';
  return '<section class="stat-card tb-card" id="' + id + '" aria-labelledby="h-' + id + '"><h2 class="tb-title" id="h-' + id + '">'
    + said(part.title) + '</h2><p class="tb-text">' + said(part.text) + '</p>' + inner
    + (part.note ? '<p class="tb-note">' + said(part.note) + '</p>' : '') + button + '</section>';
}

/* ── The teams ── */

const seasonText = s => seasonLabel(s) + (tb.data.open && s === tb.data.seasons[0] ? ' so far' : '');
const chip = '<a class="tb-chip" href="about.html#the-bonus"><span>Beyond chance</span></a>';
const clubName = (code, season) => ClubLinks.link(code, season, TeamLogos.html(code, { decorative: true }) + ' ' + TeamLogos.name(code));

const POINTS = 'About points a game';
const HEAD = ['Team', 'Balance, ± luck range', POINTS, 'Attacks against a team at the limit, a game',
  'Attacks defended at the limit, a game', 'Fouls a game', 'Games'];

function tableHtml(file) {
  const worth = hasWorth(), head = HEAD.filter(h => worth || h !== POINTS);
  const rows = B.teamRows(file, tb.data.limit, TEAM_NAMES).map(r => '<tr><th scope="row" class="sticky-col">' + clubName(r.code, tb.season)
    + (r.beyond ? chip : '') + '</th><td><b>' + r.balance + '</b><span class="tb-sub">' + r.range + '</span></td>'
    + (worth ? '<td>' + r.about + '</td>' : '') + '<td>' + r.e + '</td><td>' + r.d + '</td><td>' + r.fouls + '</td><td>' + r.g + '</td></tr>').join('');
  return '<h3 class="tb-h3">' + said(seasonText(tb.season)) + '</h3><p class="tb-caption">Sorted by balance, highest first.</p>'
    + '<div class="scroll-x" tabindex="0" role="region" aria-label="Teams, ' + esc(seasonText(tb.season)) + '"><table class="standings-tbl tb-table" data-sticky-cols="1"><thead><tr>'
    + head.map(h => '<th scope="col">' + h + '</th>').join('') + '</tr></thead><tbody>' + rows + '</tbody></table></div>'
    + '<p class="tb-note">Balance = attacks against a team at the limit less attacks defended at it. Above 0, a team’s opponents reached '
    + 'the limit more than it did.' + (worth ? ' Points are the balance times ' + tb.data.limit.v.toFixed(2)
      + ', the league’s average worth of such an attack, not something measured for the team.' : '') + '</p>'
    + '<p class="tb-note">“Beyond chance” can go to fewer teams than have a range clear of 0, because it allows for looking at all teams at once.</p>';
}

function drawTable() {
  const file = tb.files.get(tb.season);
  byId('tb-table').innerHTML = file ? tableHtml(file)
    : '<p class="tb-state">' + (file === null ? FAILED : 'Loading…') + '</p>';
}

/* What a screen reader hears after a change of season, instead of the whole table. */
const announce = () => {
  byId('tb-status').textContent = tb.files.get(tb.season) ? 'Teams of ' + seasonText(tb.season) + ' shown.' : FAILED;
};

/* A failed season is asked for again when it is picked again. */
async function showSeason(season, say) {
  tb.season = season;
  if (tb.files.get(season) === null) tb.files.delete(season);
  drawTable();
  if (tb.files.has(season)) {
    if (say) announce();
    return;
  }
  let file = null;
  try {
    file = await fetchJSON(DIR + season + '.json');
  } catch (e) {
    console.error('The Bonus: season ' + season + ' failed to load:', e);
  }
  tb.files.set(season, file);
  if (tb.season !== season) return;   // another season was picked meanwhile
  drawTable();
  if (say) announce();
}

function extremes(title, rows) {
  return '<div class="tb-extreme"><h3 class="tb-h3">' + said(title) + '</h3><ol class="tb-list">' + rows.map(r => '<li><span>'
    + clubName(r.c, r.s) + '</span><span>' + SeasonLinks.link(r.s, said(seasonLabel(r.s)), 'season-link')
    + '</span><b>' + esc(B.rangeText(r.net, null)) + '</b></li>').join('') + '</ol></div>';
}

function extremesHtml(data) {
  const since = ' since ' + seasonLabel(data.span.from);
  return '<div class="tb-duo">' + extremes('Five highest balances' + since, data.high) + extremes('Five lowest balances' + since, data.low)
    + '</div>' + caption('Finished seasons only.');
}

function teamsHtml(data) {
  const options = data.seasons.map(s => '<option value="' + s + '"' + (s === tb.season ? ' selected' : '') + '>' + esc(seasonText(s)) + '</option>').join('');
  return '<section class="stat-card tb-card" id="teams" aria-labelledby="h-teams"><h2 class="tb-title" id="h-teams">The teams</h2>'
    + '<div class="tb-pick"><label for="tb-season">Season</label><select id="tb-season">' + options + '</select></div>'
    + '<p class="tb-hidden" id="tb-status" role="status"></p><div id="tb-table"></div>'
    + (hasWorth() ? extremesHtml(data) : '') + '</section>';
}

/* ── The page ── */

function pageHtml(data, cards) {
  const p = data.parts;
  const part = (key, inner) => partHtml(p[key], key, p[key] ? inner(data) : '', ShareCard.findingButton(cards, key));
  return (data.lede ? '<p class="tb-lede">' + said(data.lede) + '</p>' : '')
    + '<p class="tb-text">' + esc(RULE) + '</p><p class="tb-text">' + esc(WORDS) + '</p>'
    + part('price', priceHtml) + part('value', valueHtml) + part('target', targetHtml) + part('size', sizeHtml) + part('habit', habitHtml)
    + teamsHtml(data)
    + '<p class="tb-more"><a href="about.html#the-bonus">How it works</a></p>'
    + '<p class="tb-more">Who draws the most fouls: <a href="fouls-drawn.html">Fouls Drawn</a></p>';
}

async function init() {
  const body = byId('tb-body');
  let cards;
  try {
    [tb.data] = await Promise.all([fetchJSON(DIR + 'index.json'), SeasonLinks.ready, ClubLinks.ready]);
    const asked = Number(new URLSearchParams(location.search).get('season'));
    tb.season = tb.data.seasons.includes(asked) ? asked : tb.data.seasons[0];
    cards = B.cards(tb.data);
    body.innerHTML = pageHtml(tb.data, cards);
  } catch (e) {
    console.error('The Bonus failed to load:', e);
    body.innerHTML = ErrorState.loadFailed();
    body.removeAttribute('aria-busy');
    return;
  }
  ShareCard.wireFindings(cards, 'the-bonus');
  byId('tb-season').addEventListener('change', () => {
    const season = Number(byId('tb-season').value);
    history.replaceState(null, '', 'the-bonus.html?season=' + season + location.hash);
    showSeason(season, true);
  });
  await showSeason(tb.season);
  body.removeAttribute('aria-busy');
  /* The parts are drawn after the browser looked for the address's #teams. */
  const target = location.hash ? byId(location.hash.slice(1)) : null;
  if (target) target.scrollIntoView();
}

init();
