'use strict';

/* Coaches page: the list without ?code=, one coach with it. Numbers and wording come from CoachesCore (coaches-core.js). */

const CO_DIR = 'data/coaches/';
const CO_DECISIONS = 'data/coach_decisions.json';
const CO_FIRST_ROWS = 25;
const CO_EXTREMES = 5;
const CO_FEW_RUNS = 40;   // the Timeouts page lists a coach from this many runs

const co = { index: null, rows: [], minGames: 50, currentOnly: false, sort: { col: 'w', dir: 'desc' }, allRows: false, allChanges: false,
  decisions: null, decAll: false, decCurrent: false };

const C = CoachesCore;
const D = window.CoachDecisionsCore;   // an old cached coaches.html may not load it: the cards are then left out
const $ = id => document.getElementById(id);
const esc = s => PlayerNames.escape(s);
const teamName = t => TEAM_NAMES[t] || t;
const logo = (t, size) => TeamLogos.html(t, { size: size || 22 });
const logos = teams => '<span class="co-logos">' + teams.map(t => logo(t)).join('') + '</span>';
const link = (code, name) => '<a class="co-link" href="' + esc(C.url(code)) + '">' + esc(name) + '</a>';
const toneOf = x => (x == null || Math.abs(x) < 0.05 ? '' : x > 0 ? 'co-pos' : 'co-neg');
const signedCell = x => '<td class="' + toneOf(x) + '">' + C.signed(x) + '</td>';
const card = (id, title, body) => '<section class="co-card" aria-labelledby="' + id + '"><h2 id="' + id + '">' + title + '</h2>' + body + '</section>';
const tile = (value, label, small) => '<div class="co-tile"><b>' + value + '</b><span>' + label + '</span>' + (small ? '<small>' + small + '</small>' : '') + '</div>';
const plainTable = (head, body, sticky) => '<div class="scroll-x"><table class="co-table"' + (sticky ? ' data-sticky-cols="1"' : '') + '><thead><tr>'
  + head.map((h, i) => '<th scope="col"' + (i ? '' : ' class="l"') + '>' + h + '</th>').join('') + '</tr></thead><tbody>' + body + '</tbody></table></div>';

/* ── List ─────────────────────────────────────────────────────── */

const COLS = [
  { col: 'name', label: 'Coach' },
  { col: 'w', label: 'W–L' },
  { col: 'pct', label: 'Win %' },
  { col: 'gp', label: 'Games' },
  { col: 'margin', label: 'Avg margin' },
  { col: 'pw', label: 'Playoffs W–L' },
  { col: 'ff', label: 'Final Fours' },
  { col: 'titles', label: 'Titles' },
  { col: 'first', label: 'Seasons' },
];

function renderTable() {
  const found = C.filterRows(co.rows, co.minGames, co.currentOnly);
  const all = C.sortRows(found, co.sort.col, co.sort.dir);
  const shown = co.allRows ? all : all.slice(0, CO_FIRST_ROWS);
  if (!all.length) {
    $('co-list').innerHTML = '<p class="co-lead">No coaches match. Try a lower number of games.</p>';
    return;
  }
  const head = COLS.map((c, i) => {
    const on = co.sort.col === c.col;
    return '<th scope="col" class="sortable' + (i ? '' : ' l') + '"' + (on ? ' aria-sort="' + (co.sort.dir === 'asc' ? 'ascending' : 'descending') + '"' : '')
      + '><button type="button" data-col="' + c.col + '">' + c.label + (on ? (co.sort.dir === 'asc' ? ' ▲' : ' ▼') : '') + '</button></th>';
  }).join('');
  const body = shown.map(r => '<tr><td class="l"><div class="co-who">' + link(r.code, r.name) + logos(r.teams) + '</div></td>'
    + '<td>' + r.w + '–' + r.l + '</td><td>' + C.pctTxt(r.pct) + '</td><td>' + r.gp + '</td>'
    + signedCell(r.margin) + '<td>' + (r.pw + r.pl ? r.pw + '–' + r.pl : '–') + '</td><td>' + (r.ff || '–') + '</td><td>' + (r.titles || '–') + '</td><td>' + C.span(r.first, r.last) + '</td></tr>').join('');
  $('co-list').innerHTML = '<div class="scroll-x"><table class="co-table co-list" data-sticky-cols="1"><thead><tr>' + head + '</tr></thead><tbody>'
    + body + '</tbody></table></div>'
    + (all.length > CO_FIRST_ROWS ? '<button type="button" class="co-btn co-more" id="co-allrows">'
      + (co.allRows ? 'Show the first ' + CO_FIRST_ROWS : 'Show all ' + all.length + ' coaches') + '</button>' : '')
    + '<p class="co-note">Avg margin = average points won or lost by. Playoffs W–L includes the Final Four. Only EuroLeague games since ' + C.season(FIRST_BOX_SEASON) + ' count. '
    + 'Each game goes to the head coach the league lists for it, who was sometimes missing on the night. ' + NO_FINAL_FOUR_NOTE + '</p>';
}

const change = c => '<div class="co-change"><span>' + link(c.old, c.old_name) + '</span> <span>&rarr;&nbsp;' + link(c.new, c.new_name)
  + '</span></div><small class="co-team">' + logo(c.team, 18) + esc(teamName(c.team)) + ', ' + C.season(c.season) + '</small>';
const changeRow = c => '<tr><td class="l">' + change(c) + '</td>' + signedCell(c.gain) + '<td>' + C.signed(c.pre) + '</td><td>' + C.signed(c.post)
  + '</td><td>' + C.signed(c.expected) + '</td></tr>';
const CHANGE_HEAD = ['Change', 'Gain', 'Before', 'After', 'Similar teams'];
const groupRow = t => '<tr class="grp"><td colspan="' + CHANGE_HEAD.length + '">' + t + '</td></tr>';

function renderChanges() {
  const b = co.index.bounce;
  const rows = C.changeRows(b.changes);
  const few = rows.length <= 2 * CO_EXTREMES;
  const ends = C.extremes(rows, CO_EXTREMES);
  const body = few || co.allChanges ? rows.map(changeRow).join('')
    : groupRow('Did better than similar teams') + ends.up.map(changeRow).join('')
      + groupRow('Did worse than similar teams') + ends.down.map(changeRow).join('');
  $('co-changes').innerHTML = plainTable(CHANGE_HEAD, body, true)
    + (few ? '' : '<button type="button" class="co-btn co-more" id="co-allchanges">'
      + (co.allChanges ? 'Show the largest only' : 'Show all ' + rows.length + ' changes') + '</button>');
}

function bounceCard(b) {
  if (C.bounceVerdict(b) === 'nodata') return card('co-bounce-h', 'Does changing coach help?', '<p class="co-sentence">' + esc(C.bounceSentence(b)) + '</p>');
  const wins = w => (w == null ? '' : 'won ' + Math.round(w * 100) + '% of games');
  const n = b.window;
  return card('co-bounce-h', 'Does changing coach help?',
    '<p class="co-sentence">' + esc(C.bounceSentence(b)) + '</p><div class="co-tiles">'
    + tile(C.signed(b.pre), 'Before the change', 'last ' + n + ' games, ' + wins(b.w_pre))
    + tile(C.signed(b.post), 'After the change', 'first ' + n + ' games, ' + wins(b.w_post))
    + tile(C.signed(b.expected), 'Similar teams, no change', 'their next ' + n + ' games, ' + wins(b.w_expected)) + '</div>'
    + '<p class="co-note">Points per game, adjusted for the opponent and home court. Average of ' + b.n + ' changes during a season with at least ' + n
    + ' games on each side. Similar teams were playing about as well at the same point of their season and didn&rsquo;t change coach then; some did later. '
    + 'After minus similar teams: ' + C.signed(b.diff) + ' points a game' + (b.se == null ? '' : ', give or take ' + (2 * b.se).toFixed(1)) + '.</p>'
    + '<h3>Change by change</h3><p class="co-lead">Gain = after the change minus what similar teams did. ' + n
    + ' games can swing a lot by luck, so one change proves little about a coach.</p><div id="co-changes"></div>');
}

/* ── Coaching decisions ───────────────────────────────────────── */

const HOW = '<a class="co-back" href="about.html#coaching-decisions">How it works</a>';
const CHIP = '<a class="co-chip" href="about.html#coaching-decisions"><span>Beyond chance</span></a>';
const lead = text => '<p class="co-lead">' + esc(text) + '</p>';

function renderDecRows() {
  const found = D.list(co.decisions, co.rows, { all: co.decAll, currentOnly: co.decCurrent });
  const line = '<b style="left:' + (100 * found.league).toFixed(1) + '%"></b>';
  const row = r => '<li><div class="co-dec-who">' + link(r.code, r.name) + (r.beyond ? CHIP : '') + '</div>'
    + '<div class="co-dec-bar" aria-hidden="true"><i style="width:' + (100 * r.share).toFixed(1) + '%"></i>' + line + '</div>'
    + '<b class="co-dec-pct">' + r.pct + '</b><span class="co-dec-n">' + r.cases + '</span></li>';
  $('co-dec-rows').innerHTML = (found.groups.length ? found.groups.map(g => (g.title ? '<h4>' + g.title + '</h4>' : '')
    + '<ul class="co-dec">' + g.rows.map(row).join('') + '</ul>').join('') : '<p class="co-lead">No coach has enough cases.</p>')
    + (found.more ? '<button type="button" class="co-btn co-more" id="co-dec-all">' + found.more + '</button>' : '');
}

function decisionsCard(s) {
  let body = lead(s.lead);
  if (s.early) {
    body += '<div class="co-head co-dec-head"><h3>Early foul trouble</h3><button type="button" class="co-btn" id="co-dec-current" aria-pressed="false">Coached in '
      + C.season(co.index.season) + '</button></div><p class="co-sentence">' + esc(s.early) + '</p>'
      + '<div id="co-dec-rows" aria-live="polite"></div><p class="co-note">' + esc(s.note) + ' The line on each bar is the league&rsquo;s share.</p>'
      + (s.rest ? '<h3>Does taking him off help?</h3><p class="co-text">' + esc(s.rest) + '</p>' : '');
  }
  if (s.two) body += '<h3>Two-for-one</h3><p class="co-text">' + esc(s.two) + '</p><p class="co-note">' + esc(s.twoNote) + '</p>';
  if (s.tiles) {
    body += '<h3>Fouling when up three</h3><div class="co-tiles co-tiles-2">' + s.tiles.map(t => tile(t.value, t.label, t.small)).join('')
      + '</div><p class="co-note">' + esc(s.three) + '</p>';
  }
  body += '<p class="co-note">Whose teams reach the team foul limit more often: <a class="co-back" href="the-bonus.html#habit">The Bonus</a></p>';
  return card('co-dec-h', 'Coaching decisions', body + HOW);
}

/* Drawn after the page, which reads the same without the file. */
async function fillDecisions(draw) {
  if (!D) return;
  try {
    co.decisions = await fetchJSON(CO_DECISIONS);
    draw();
  } catch (e) {
    console.warn('coaching decisions unavailable:', e);
    $(draw === drawDecisions ? 'co-decisions' : 'co-decisions-coach').innerHTML = '';
  }
}

function drawDecisions() {
  const s = D.sentences(co.decisions);
  if (!s) return;
  $('co-decisions').innerHTML = decisionsCard(s);
  if (s.early) renderDecRows();
  if (location.hash === '#co-decisions') $('co-decisions').scrollIntoView();
}

function drawCoachDecisions(code) {
  const m = D.coach(co.decisions, code);
  if (!m) return;
  const body = m.line ? '<p class="co-text">' + esc(m.line) + '</p>'
    : '<div class="co-tiles">' + tile(m.value, m.label, m.small) + '</div>' + (m.beyond ? CHIP : '') + '<p class="co-note">' + esc(m.note) + '</p>';
  $('co-decisions-coach').innerHTML = card('co-dec-h', 'Early foul trouble', body + '<a class="co-back" href="coaches.html#co-decisions">Compare all coaches</a>');
}

function showList() {
  const mins = [0, 10, 50, 100, 200];
  $('co-body').innerHTML = '<section class="co-card" aria-labelledby="co-list-h"><div class="co-head"><h2 id="co-list-h">Career records</h2>'
    + '<div class="co-controls"><label class="co-field"><span>Games coached</span><select id="co-min">'
    + mins.map(m => '<option value="' + m + '"' + (m === co.minGames ? ' selected' : '') + '>' + (m ? m + ' or more' : 'Any number') + '</option>').join('') + '</select></label>'
    + '<button type="button" class="co-btn" id="co-current" aria-pressed="false">Coached in ' + C.season(co.index.season) + '</button></div></div>'
    + '<div id="co-list" aria-live="polite"></div></section>' + bounceCard(co.index.bounce) + '<div id="co-decisions"></div>';
  renderTable();
  if ($('co-changes')) renderChanges();
  $('co-min').addEventListener('change', e => { co.minGames = +e.target.value; co.allRows = false; renderTable(); });
  $('co-current').addEventListener('click', e => {
    co.currentOnly = !co.currentOnly;
    e.currentTarget.setAttribute('aria-pressed', String(co.currentOnly));
    renderTable();
  });
  $('co-body').addEventListener('click', e => {
    const b = e.target.closest('button');
    if (!b) return;
    if (b.dataset.col) {
      const col = b.dataset.col;
      co.sort = { col, dir: co.sort.col === col ? (co.sort.dir === 'asc' ? 'desc' : 'asc') : (col === 'name' ? 'asc' : 'desc') };
      renderTable();
      $('co-list').querySelector('button[data-col="' + col + '"]').focus();
    } else if (b.id === 'co-allrows') {
      co.allRows = !co.allRows;
      renderTable();
      $('co-allrows').focus({ preventScroll: co.allRows });
    } else if (b.id === 'co-dec-all') {
      co.decAll = !co.decAll;
      renderDecRows();
      $('co-dec-all').focus({ preventScroll: co.decAll });
    } else if (b.id === 'co-dec-current') {
      co.decCurrent = !co.decCurrent;
      b.setAttribute('aria-pressed', String(co.decCurrent));
      renderDecRows();
    } else if (b.id === 'co-allchanges') {
      co.allChanges = !co.allChanges;
      renderChanges();
      $('co-allchanges').focus({ preventScroll: co.allChanges });
    }
  });
}

/* ── One coach ────────────────────────────────────────────────── */

function headerCard(p) {
  const c = p.career;
  const atLeast = n => co.rows.filter(r => r.gp >= n).length;
  const ranked = atLeast(co.index.min_rank);
  const fourThen = p.seasons.some(s => s.season === SERIES_FINAL && ClubsCore.FOUR.includes(s.finish));
  return '<section class="co-card" aria-label="Career record"><ul class="co-teams">'
    + p.teams.map(t => '<li>' + logo(t, 28) + esc(teamName(t)) + '</li>').join('') + '</ul>'
    + '<ul class="hon-chips co-honours" id="co-honours" aria-label="Honours" hidden></ul><div class="co-tiles">'
    + tile(c.w + '–' + c.l, 'Wins–losses', C.games(c.gp))
    + tile(C.pctTxt(C.pct(c.w, c.gp)), 'Win %', c.rank_pct ? C.ordinal(c.rank_pct) + ' of ' + ranked + ' with ' + co.index.min_rank + '+ games' : 'ranked from ' + co.index.min_rank + ' games')
    + tile(C.ordinal(c.rank_w), 'Rank in wins', 'of ' + co.rows.length + ' coaches')
    + tile(c.po_w + c.po_l ? c.po_w + '–' + c.po_l : '–', 'Playoffs', C.playoffsNote(p))
    + tile(c.ff, c.ff === 1 ? 'Final Four' : 'Final Fours', c.finals ? c.finals + (c.finals === 1 ? ' final' : ' finals') : '')
    + tile(c.titles, c.titles === 1 ? 'Title' : 'Titles', '') + '</div>'
    + '<p class="co-note">Only EuroLeague games since ' + C.season(FIRST_BOX_SEASON) + ' count; earlier seasons and other competitions are not here. '
    + 'Each game goes to the head coach the league lists for it, who was sometimes missing on the night.'
    + (fourThen ? ' ' + C.season(SERIES_FINAL) + ' had no Final Four: a semifinal of that season counts as one.' : '') + '</p></section>';
}

function fillHonours(code) {
  const list = Honours.coach(code);
  if (!list.length) return;
  $('co-honours').innerHTML = Honours.chips(list);
  $('co-honours').hidden = false;
}

function seasonCard(p) {
  const cur = co.index.season;
  const body = p.seasons.map(s => {
    const note = C.seasonNote(s, cur), fin = C.finishTxt(s, co.index);
    return '<tr><td class="l">' + C.season(s.season) + '</td><td class="l"><div class="co-team">' + ClubLinks.link(s.team, s.season, logo(s.team) + '<span class="co-tname">' + esc(teamName(s.team)) + '</span><span class="co-tcode">' + esc(s.team) + '</span>', 'co-link co-team') + '</div></td>'
      + '<td>' + s.w + '–' + s.l + '</td><td class="l' + (note ? ' wrap' : '') + '">'
      + (s.finish === 'title' ? '<span class="co-champ">' + fin + '</span>' : fin) + (note ? '<small>' + note + '</small>' : '') + '</td><td>' + C.pctTxt(C.pct(s.w, s.gp)) + '</td>' + signedCell(s.margin)
      + '<td>' + (s.po_w + s.po_l ? s.po_w + '–' + s.po_l : '–') + '</td></tr>';
  }).join('');
  const head = ['Season', 'Team', 'W–L', 'Finish', 'Win %', 'Avg margin', 'Playoffs W–L'];
  const left = [0, 1, 3];
  return card('co-seasons-h', 'Season by season', '<div class="scroll-x"><table class="co-table" data-sticky-cols="1"><thead><tr>'
    + head.map((h, i) => '<th scope="col"' + (left.includes(i) ? ' class="l"' : '') + '>' + h + '</th>').join('') + '</tr></thead><tbody>' + body + '</tbody></table></div>'
    + '<p class="co-note">Finish = the furthest stage this coach was in charge for. Avg margin = average points won or lost by.</p>');
}

function splitsCard(p) {
  const body = C.splitRows(p.splits).map(r => '<tr><td class="l">' + r.label + '</td><td>' + r.w + '–' + r.l + '</td><td>' + C.pctTxt(r.pct) + '</td></tr>').join('');
  return card('co-splits-h', 'By situation', plainTable(['Games', 'W–L', 'Win %'], body)
    + '<p class="co-note">Close games: decided by 5 points or fewer, or in overtime. Home and away leave out the Final Four, which is treated as neutral ground.</p>');
}

function rivalsCard(p) {
  const body = p.rivals.map(r => '<tr><td class="l">' + link(r.code, r.name) + '</td><td>' + r.w + '–' + (r.gp - r.w) + '</td><td>'
    + C.pctTxt(C.pct(r.w, r.gp)) + '</td></tr>').join('');
  return card('co-rivals-h', 'Against other coaches', p.rivals.length
    ? plainTable(['Coach', 'W–L', 'Win %'], body) + '<p class="co-note">Coaches faced 4 or more times, most games first' + (p.rivals.length >= 15 ? ' (top 15)' : '') + '.</p>'
    : '<p class="co-lead">No coach faced 4 or more times yet.</p>');
}

function styleCard(p) {
  const min = co.index.min_style;
  if (!p.style) {
    return card('co-style-h', 'Style of play', '<p class="co-lead">Shown from ' + min + ' games. With fewer, a few odd games decide the numbers.</p>');
  }
  const rows = C.styleRows(p.style).map(r => '<div class="co-style"><div class="co-style-what"><b>' + r.title + '</b><small>' + r.what + '</small></div>'
    + '<div class="co-style-bar"><div class="co-track"><i class="' + r.tone + '" style="left:' + r.left.toFixed(1) + '%;width:' + r.width.toFixed(1) + '%"></i></div>'
    + '<div class="co-rank">' + r.rank + '</div></div>'
    + '<div class="co-style-val"><b>' + r.v + '</b><small>league ' + r.lg + '</small></div></div>').join('');
  return card('co-style-h', 'Style of play', '<p class="co-lead">How this coach&rsquo;s teams played, over ' + C.games(p.style.gp)
    + ', against the league average of the same seasons. The line in the middle is the league average; a longer bar means further from it.</p>'
    + '<div class="co-axis" aria-hidden="true"><div><span>&larr; lower</span><span>higher &rarr;</span></div></div>' + rows
    + '<p class="co-note">&ldquo;Coaches&rdquo; = the ' + co.rows.filter(r => r.gp >= min).length + ' with ' + min + '+ games, each compared with their own seasons, because the game has changed since ' + C.season(FIRST_BOX_SEASON) + '. '
    + 'Attack and defence are coloured green when better than average and red when worse. They depend heavily on the players a coach had; the other bars are style, not good or bad.</p>');
}

function changesCard(p) {
  if (!p.changes.length) return '';
  const n = co.index.bounce.window;
  return card('co-chg-h', 'Coaching changes', '<p class="co-lead">Changes during a season that this coach was part of, with at least ' + n + ' games on each side.</p>'
    + plainTable(CHANGE_HEAD, C.changeRows(p.changes).map(changeRow).join(''), true)
    + '<p class="co-note">Points per game, adjusted for the opponent and home court, in the last ' + n + ' games before and the first ' + n
    + ' after. Similar teams = teams playing about as well at that point of a season that didn&rsquo;t change coach then. Gain = after minus similar teams. ' + n
    + ' games can swing a lot by luck.</p><a class="co-back" href="coaches.html#co-bounce-h">Does changing coach help?</a>');
}

async function fillTimeouts(code) {
  let t;
  try {
    t = await fetchJSON('data/timeouts/index.json');
  } catch (e) {
    console.warn('timeouts unavailable:', e);
    return;
  }
  const row = t.coaches.find(r => r.coach === code);
  if (!row || !row.runs) return;
  const k = t.constants, dead = t.ato_all.dead;
  const [r] = TimeoutsCore.coachRows([row], t.league_all, k.prior_k, k.no_prior_k,
    { leagueDeadPpp: dead[0] ? dead[1] / dead[0] : 0, atoPriorK: k.ato_prior_k, deadPrior: k.dead_prior });
  $('co-timeouts').innerHTML = card('co-to-h', 'Timeouts', '<div class="co-tiles">'
    + tile(r.calledPct == null ? '–' : Math.round(r.calledPct * 100) + '%', 'Called timeout', 'in ' + row.runs_to + ' of ' + r.runs + ' opponent runs of 8+ points')
    + tile(C.signed(r.edge, 2), 'Timeout edge', r.n + (r.n === 1 ? ' timeout' : ' timeouts'))
    + tile(C.signed(r.atoEdge, 2), 'After-timeout edge', r.atoN + (r.atoN === 1 ? ' possession' : ' possessions')) + '</div>'
    + '<p class="co-note">Timeout edge: how many more points than the opponent the team scored in the 2 minutes after a timeout against a run, compared with the same team when no timeout was called. '
    + 'After-timeout edge: points per possession straight after a timeout, compared with the same team&rsquo;s other possessions from a dead ball. '
    + 'Both are pulled toward zero when there are few of them.' + (r.runs < CO_FEW_RUNS ? ' This is a small sample.' : '') + '</p>'
    + '<a class="co-back" href="timeouts.html">Compare all coaches on Timeouts</a>');
}

function setTitle(title, sub) {
  $('co-title').textContent = title;
  $('co-sub').textContent = sub;
  document.title = title + ' — EuroLeague Analytics';
}

const BACK = '<a class="co-back" href="coaches.html">&larr; All coaches</a>';

function showUnknown() {
  setTitle('Coach not found', 'Every EuroLeague head coach since ' + C.season(FIRST_BOX_SEASON));
  $('co-body').innerHTML = ErrorState.html({
    title: 'We don’t have this coach',
    text: 'The link may be old or mistyped. The list has every head coach with a EuroLeague game since ' + C.season(FIRST_BOX_SEASON) + '.',
    actions: [{ label: 'See all coaches', href: 'coaches.html' }],
  });
}

function showCoach(p) {
  const now = Object.keys(co.index.current).find(t => co.index.current[t] === p.code);
  setTitle(p.name, [now ? teamName(now) + ' coach' : null, C.country(p.country), C.bornTxt(p, new Date()), C.span(p.first, p.last)].filter(Boolean).join(' · '));
  $('co-body').innerHTML = BACK + headerCard(p) + seasonCard(p) + '<div class="co-two">' + splitsCard(p) + rivalsCard(p) + '</div>' + styleCard(p)
    + '<div id="co-timeouts"></div><div id="co-decisions-coach"></div>' + changesCard(p);
  fillTimeouts(p.code);
  fillDecisions(() => drawCoachDecisions(p.code));
  Honours.ready.then(() => fillHonours(p.code));
}

async function init() {
  const raw = new URLSearchParams(location.search).get('code');
  try {
    co.index = await fetchJSON(CO_DIR + 'index.json');
    co.rows = C.listRows(co.index.coaches);
    const code = C.cleanCode(raw);
    if (!raw) {
      showList();
      if (location.hash === '#co-bounce-h') $('co-bounce-h').scrollIntoView();
      fillDecisions(drawDecisions);
    } else if (!co.rows.some(r => r.code === code)) showUnknown();
    else {
      const [coach] = await Promise.all([fetchJSON(CO_DIR + code + '.json'), ClubLinks.ready]);
      showCoach(coach);
    }
  } catch (e) {
    console.error('Coaches failed to load:', e);
    $('co-body').innerHTML = ErrorState.loadFailed();
  }
  $('co-body').removeAttribute('aria-busy');
}

init();
