'use strict';

/* Scouting Report page. What each part shows comes from ScoutingCore (scouting-core.js), shared page pieces from ClubUI
   (club-ui.js); data from build_scouting.py: the index at once, a player's file when he is picked. */

const SC_DIR = 'data/scouting/';
const SC_HITS = 8;

const sc = { index: null, player: null, team: null, season: null, history: null, files: new Map(), dots: [], width: 0, hits: [], active: -1 };

const S = ScoutingCore;
const { $, esc, teamName, logo, card } = ClubUI;

const playerOf = code => sc.index.players.find(p => p.c === code) || null;
const option = (value, text, selected) => '<option value="' + esc(value) + '"' + (value === selected ? ' selected' : '') + '>' + esc(text) + '</option>';
const percent = share => (share === null || share === undefined ? S.DASH : (share * 100).toFixed(1) + '%');
const surname = p => PlayerNames.surname(p.n);
const games = n => n + (n === 1 ? ' game' : ' games');
const career = code => PlayerLinks.url(null, { code });

/* The season a player's numbers come from, in words: last season's, or this one. */
const seasonWords = s => S.seasonLabel(s) + (s < sc.index.season || sc.index.over ? '' : ' so far');
const numbersLabel = s => seasonWords(s) + (s < sc.index.season ? ' numbers' : '');
/* "Now" and "this season" are words for the season being played; any other is called by its name. */
const isNow = s => s === sc.index.season && !sc.index.over;

/* ── Who ──────────────────────────────────────────────────────── */

function identHtml(p) {
  const name = PlayerNames.full(p.n);
  const href = career(p.c);
  const fig = (value, what) => '<span><b>' + value + '</b> ' + what + '</span>';
  const club = ClubLinks.link(p.t, sc.index.season, esc(teamName(p.t)), 'cl-link');
  const names = (p.tm || []).map(t => esc(teamName(t)));
  const both = names.length < 2 ? '' : '<p class="cl-note sc-both">These numbers cover ' + (names.length === 2 ? 'both' : 'all ' + names.length) + ' clubs: '
    + names.slice(0, -1).join(', ') + ' and ' + names[names.length - 1] + '.</p>';
  return '<section class="cl-card sc-ident" id="sc-ident" aria-label="The player"><div class="sc-who">' + logo(p.t, 44) + '<div><h2>'
    + (href ? '<a class="player-link" href="' + esc(href) + '">' + esc(name) + '</a>' : esc(name)) + '</h2><p>'
    + (p.age === null || p.age === undefined ? '' : esc(String(p.age)) + ', ') + club + '</p></div></div>'
    + '<div class="sc-figs"><span class="sc-tag">' + numbersLabel(p.s) + '</span>' + fig(S.one(p.pts), 'points')
    + fig(p.mpg === null ? S.DASH : String(Math.round(p.mpg)), 'minutes') + fig(String(p.gp), p.gp === 1 ? 'game' : 'games') + '</div>' + both + '</section>';
}

/* ── 1 How he plays ───────────────────────────────────────────── */

/* Half a court in cm, the basket at 0,0 and the far end upwards (svg y = -y). */
function courtSvg(season, shots) {
  const { radius, corner } = S.court(season);
  const base = 157.5, join = Math.sqrt(radius * radius - corner * corner);
  const marks = shots.map(([x, y, made]) => '<circle class="' + (made ? 'sc-made' : 'sc-missed') + '" cx="' + x + '" cy="' + (-y) + '" r="' + (made ? 17 : 15) + '"/>').join('');
  return '<svg class="sc-court" viewBox="-760 -1253 1520 1420" role="img" aria-label="Where his shots of ' + S.seasonLabel(season) + ' were taken">'
    + '<path class="sc-line" d="M-750 ' + base + 'H750V-1242.5H-750Z"/>'
    + '<path class="sc-line" d="M-245 ' + base + 'V-422.5H245V' + base + '"/><circle class="sc-line" cx="0" cy="-422.5" r="180"/>'
    + '<path class="sc-line" d="M-' + corner + ' ' + base + 'V' + (-join).toFixed(1) + 'A' + radius + ' ' + radius + ' 0 0 1 ' + corner + ' ' + (-join).toFixed(1) + 'V' + base + '"/>'
    + '<path class="sc-line" d="M-125 0A125 125 0 0 1 125 0"/><path class="sc-line" d="M-90 37.5H90"/><circle class="sc-line" cx="0" cy="0" r="22.5"/>'
    + '<path class="sc-line" d="M-180 -1242.5A180 180 0 0 0 180 -1242.5"/>' + marks + '</svg>';
}

function shotsHtml(seasons) {
  const shot = seasons.filter(x => x.shots.length);
  if (!shot.length) return '<p class="cl-lead">No shot locations for him.</p>';
  const on = shot.find(x => x.s === sc.season) || shot[shot.length - 1];
  sc.season = on.s;
  const made = on.shots.filter(x => x[2]).length;
  const buttons = shot.map(x => '<button type="button" class="cl-btn" data-season="' + x.s + '" aria-pressed="' + (x === on) + '">' + S.seasonLabel(x.s) + '</button>').join('');
  const menu = shot.slice().reverse().map(x => option(String(x.s), S.seasonLabel(x.s), String(on.s))).join('');
  return '<div class="sc-seasons" role="group" aria-label="Season of the shot map">' + buttons + '</div>'
    + '<select class="sc-pick" id="sc-season" aria-label="Season of the shot map">' + menu + '</select>'
    + courtSvg(on.s, on.shots)
    + '<ul class="sc-key"><li><b>' + S.seasonLabel(on.s) + ': ' + on.shots.length + (on.shots.length === 1 ? ' shot' : ' shots') + ', ' + made + ' made</b></li>'
    + '<li><i class="made"></i>made</li><li><i class="missed"></i>missed</li></ul>';
}

const MIN_SHARE_BASKETS = 20;

function sharesHtml(seasons) {
  const rows = seasons.map(x => {
    const [assisted, baskets] = x.asd;
    const year = '<span class="sc-year">' + S.seasonLabel(x.s) + '<small>' + x.t.map(t => esc(teamName(t))).join(', ') + '</small></span>';
    if (baskets < MIN_SHARE_BASKETS) return '<li>' + year + '<span class="sc-few">too few (' + baskets + (baskets === 1 ? ' basket' : ' baskets') + ')</span></li>';
    const share = assisted / baskets;
    return '<li>' + year + '<span class="sc-track" aria-hidden="true"><i style="left:0;width:' + (share * 100).toFixed(1) + '%"></i>'
      + (x.lg === null ? '' : '<em style="left:' + (x.lg * 100).toFixed(1) + '%"></em>') + '</span><b>' + S.pct(share) + '</b>'
      + '<span class="sc-count">' + assisted + ' of ' + baskets + ' baskets' + (x.lg === null ? '' : ' \u00b7 league ' + S.pct(x.lg)) + '</span></li>';
  }).join('');
  return '<ul class="sc-shares">' + rows + '</ul><ul class="sc-key"><li><i class="tick"></i>the league\u2019s share that season</li></ul>';
}

function howHtml() {
  const seasons = sc.history.seasons;
  return '<div class="sc-how"><div><h3>Where he shoots from</h3>' + shotsHtml(seasons) + '</div>'
    + '<div><h3>Baskets set up by a teammate</h3><p class="cl-lead">The share of his baskets that were assisted, season by season.</p>' + sharesHtml(seasons) + '</div></div>';
}

/* The player's own file; what arrives for a player who is no longer the one shown is only kept. */
function showHow(code) {
  const box = $('sc-one');
  box.innerHTML = '<p class="cl-lead">Loading\u2026</p>';
  if (!sc.files.has(code)) sc.files.set(code, fetchJSON(SC_DIR + encodeURIComponent(code) + '.json'));
  sc.files.get(code).then(data => {
    if (sc.player !== code) return;
    sc.history = data;
    box.innerHTML = howHtml();
  }).catch(e => {
    sc.files.delete(code);
    console.warn('Scouting Report: no file for ' + code, e);
    if (sc.player === code) box.innerHTML = ErrorState.loadFailed();
  });
}

/* ── 2 Where he'd fit ─────────────────────────────────────────── */

const onMap = p => p.v.asd !== null && p.v.used !== null;

/* The ends of an axis: the whole league's values, out to the next step. */
function ends(values, step) {
  const lo = Math.floor(Math.min(...values) / step + 1e-9) * step, hi = Math.ceil(Math.max(...values) / step - 1e-9) * step;
  return [lo, hi > lo ? hi : lo + step];
}
const ticks = ([lo, hi], step) => Array.from({ length: Math.round((hi - lo) / step) + 1 }, (_, i) => lo + i * step);

const dotTitle = p => PlayerNames.full(p.n) + ', ' + teamName(p.t) + ': ' + S.pct(p.v.asd) + ' assisted, ' + S.pct(p.v.used) + ' of plays'
  + (p.s < sc.index.season ? ' (' + numbersLabel(p.s) + ')' : '');

/* Drawn at the width it is shown at, so that the letters keep their size. */
function drawMap() {
  const box = $('sc-map');
  if (!box) return;
  const all = sc.index.players.filter(onMap);
  const W = Math.max(280, box.clientWidth || 720), H = W < 500 ? 420 : 460;
  sc.width = box.clientWidth;
  const L = 56, R = 10, T = 10, B = 40;
  const xs = ends(all.map(p => p.v.asd), 0.2), ys = ends(all.map(p => p.v.used), 0.05);
  const x = v => L + (v - xs[0]) / (xs[1] - xs[0]) * (W - L - R), y = v => H - B - (v - ys[0]) / (ys[1] - ys[0]) * (H - T - B);
  const at = p => ({ c: p.c, x: x(p.v.asd), y: y(p.v.used) });
  sc.dots = all.map(at);

  const grid = ticks(xs, 0.2).map(v => '<line class="sc-grid" x1="' + x(v).toFixed(1) + '" x2="' + x(v).toFixed(1) + '" y1="' + T + '" y2="' + (H - B) + '"/>'
    + '<text x="' + x(v).toFixed(1) + '" y="' + (H - B + 16) + '" text-anchor="' + (v >= xs[1] - 1e-9 ? 'end' : 'middle') + '">' + S.pct(v) + '</text>').join('')
    + ticks(ys, 0.05).map(v => '<line class="sc-grid" x1="' + L + '" x2="' + (W - R) + '" y1="' + y(v).toFixed(1) + '" y2="' + y(v).toFixed(1) + '"/>'
      + '<text x="' + (L - 6) + '" y="' + (y(v) + 4).toFixed(1) + '" text-anchor="end">' + S.pct(v) + '</text>').join('');
  const axes = '<text x="' + (L + (W - L - R) / 2) + '" y="' + (H - 6) + '" text-anchor="middle">Baskets assisted by a teammate \u2192</text>'
    + '<text transform="translate(12 ' + (T + (H - T - B) / 2) + ') rotate(-90)" text-anchor="middle">Team\u2019s plays he uses on court \u2192</text>';

  const him = sc.player ? playerOf(sc.player) : null;
  const area = { width: W - L - R, height: H - T - B };
  const point = (p, text) => ({ p, x: x(p.v.asd) - L, y: y(p.v.used) - T, text, first: p === him });
  const points = list => {
    const labels = PlayerNames.chartLabels(list.map(p => p.n));
    return list.map((p, i) => point(p, labels[i]));
  };
  let named;
  if (him || sc.team) {
    const mates = sc.team ? all.filter(p => p.t === sc.team && p.c !== sc.player) : [];
    named = points((him && onMap(him) ? [him] : []).concat(mates));
  } else {
    named = S.roomy(points(S.landmarks(sc.index)), area);   // as many as have room
  }
  const marked = named.map(n => n.p);
  const isNamed = new Set(marked.map(p => p.c));
  sc.dots.forEach(d => { d.named = isNamed.has(d.c); });
  const dot = (p, cls, r) => '<circle class="sc-dot' + (cls ? ' ' + cls : '') + '" data-c="' + esc(p.c) + '" cx="' + x(p.v.asd).toFixed(1) + '" cy="' + y(p.v.used).toFixed(1) + '" r="' + r + '"><title>'
    + esc(dotTitle(p)) + '</title></circle>';
  const rest = all.filter(p => !isNamed.has(p.c)).map(p => dot(p, '', 3.5)).join('');

  const placed = S.placeLabels(named, area);
  const marks = marked.slice().sort((a, b) => Number(a === him) - Number(b === him)).map(p => dot(p, p === him ? 'him' : 'mate', p === him ? 7 : 5)
    /* a finger's worth around a named dot */
    + '<circle class="sc-hit" data-c="' + esc(p.c) + '" cx="' + x(p.v.asd).toFixed(1) + '" cy="' + y(p.v.used).toFixed(1) + '" r="12"><title>' + esc(dotTitle(p)) + '</title></circle>').join('');
  const names = placed.map((s, i) => {
    const tx = s.tx + L, ty = s.ty + T;
    return (s.far ? '<line class="sc-lead" x1="' + (s.x + L).toFixed(1) + '" y1="' + (s.y + T).toFixed(1) + '" x2="' + tx.toFixed(1) + '" y2="' + ty.toFixed(1) + '"/>' : '')
      + '<text class="sc-name' + (marked[i] === him ? ' sc-him' : '') + '" x="' + tx.toFixed(1) + '" y="' + (ty + 4).toFixed(1) + '" text-anchor="' + s.anchor + '">' + esc(s.text) + '</text>';
  }).join('');

  box.innerHTML = '<svg class="sc-role" viewBox="0 0 ' + W + ' ' + H + '" role="group" aria-label="Listed players by the share of their baskets that were assisted and the share of plays they use">'
    + grid + axes + rest + marks + names + '</svg>';
}

function fitHtml() {
  const him = sc.player ? playerOf(sc.player) : null;
  const count = sc.index.players.filter(onMap).length;
  const lead = 'Across: how many of his baskets a teammate set up. Up: how many of his team\u2019s plays end with him while he is on court. '
    + (him ? (sc.team ? '' : 'Pick a club to see its players named.') : 'Tap or click a dot to pick a player, or use the search field.'
      + (sc.team || !S.landmarks(sc.index).length ? '' : ' Named: some of ' + (sc.index.over ? 'the top scorers of ' + S.seasonLabel(sc.index.season) : 'this season\u2019s top scorers') + '.'));
  const key = '<ul class="sc-key">' + (him && onMap(him) ? '<li><i class="him"></i>' + logo(him.t, 18) + esc(PlayerNames.full(him.n)) + ', ' + esc(teamName(him.t)) + '</li>' : '')
    + (sc.team ? '<li><i class="mate"></i>' + logo(sc.team, 18) + esc(teamName(sc.team)) + ' players</li>' : '')
    + '<li><i class="rest"></i>' + (him || sc.team ? 'other listed players' : count + ' listed players') + '</li></ul>';
  let say = '';
  if (him && !onMap(him)) say = '<p class="cl-note">He has no place on this map: one of its two numbers is missing.</p>';
  else if (him && sc.team) {
    const near = S.nearest(sc.index, him.c, sc.team);
    const all = sc.index.players.filter(p => p.t === sc.team && p.c !== him.c);
    const labels = PlayerNames.chartLabels([him.n].concat(all.map(p => p.n)));
    const short = p => labels[all.indexOf(p) + 1];
    if (near.length) {
      say = '<p class="sc-say">By assisted baskets, plays used and threes, his role is most like <b>'
        + near.map(p => esc(short(p)) + '</b>\u2019s').join(' and <b>') + '.</p>';
    }
  }
  const old = sc.team ? sc.index.players.filter(p => p.t === sc.team && p.c !== sc.player && onMap(p) && p.s < sc.index.season) : [];
  const short = sc.index.over ? 'Not enough in ' + S.seasonLabel(sc.index.season) : 'Not enough yet this season';
  const older = old.length ? '<p class="cl-note">' + short + ', so shown with ' + numbersLabel(sc.index.season - 1) + ': ' + old.map(p => esc(surname(p))).join(', ') + '.</p>' : '';
  return card('sc-fit-h', him ? 'Where he\u2019d fit' : 'Every player\u2019s role', '<p class="cl-lead">' + lead + '</p><div class="sc-map" id="sc-map"></div>' + key + say + older);
}

/* ── 3 Beside the club ────────────────────────────────────────── */

function besideHtml() {
  const him = playerOf(sc.player);
  const club = teamName(sc.team);
  const body = S.beside(sc.index, him.c, sc.team).map(r => {
    const theirs = r.club === null ? S.DASH : r.club.toFixed(1) + '%';
    const place = r.rank === null ? '' : '<small>' + ClubsCore.ordinal(r.rank) + ' of ' + r.teams + '</small>';
    const his = 'own' in r ? '<b>' + percent(r.own) + '</b>' : r.place ? '<small>ahead of ' + r.place + '</small>' : S.DASH;
    return '<tr><td>' + r.label + (r.key === 'tov_rate' ? '<small>fewer is better</small>' : '') + '</td><td><b>' + theirs + '</b>' + place + '</td><td>' + his + '</td></tr>';
  }).join('');
  return card('sc-beside-h', 'Beside the club', '<p class="cl-lead">' + esc(club) + '\u2019s numbers in ' + S.seasonLabel(sc.index.season) + (sc.index.over ? '' : ' so far')
    + ', weakest place first. 1st is the better end; for threes it is the most threes.</p>'
    + '<table class="cl-table sc-beside"><thead><tr><th scope="col">Number</th><th scope="col">' + esc(club)
    + '<small>' + seasonWords(sc.index.season) + ', ' + games(sc.index.clubs[sc.team].gp) + '</small></th><th scope="col">' + esc(surname(him))
    + '<small>' + numbersLabel(him.s) + ', ' + games(him.gp) + '</small></th></tr></thead><tbody>' + body + '</tbody></table>'
    + '<p class="cl-note">Turnovers and rebounds are not measured the same way for one player and a whole club, so for those only his place among the '
    + sc.index.players.length + ' listed players is shown, from his rate while on court.</p>');
}

/* ── 4 What usually lasts ─────────────────────────────────────── */

const BAR = 'A range needs 12 games, 240 minutes and 40 baskets in one season';

/* A number of `season`: "now" in words only while it is being played, else with the season's name. */
const valueOf = (season, html) => (isNow(season) ? 'Now <b>' + html + '</b>' : S.seasonLabel(season) + ': <b>' + html + '</b>');

function lastsHtml() {
  const him = playerOf(sc.player);
  const rows = S.lasting(sc.index, him.c);
  const head = 'How he plays lasts better than how much he plays and how well he shoots.';
  const noThrees = S.noThrees(sc.index, him.c) ? '<p class="cl-note">No three-point %: under 50 three-point tries.</p>' : '';
  if (!rows) {
    const items = S.bare(sc.index, him.c).map(r => '<li><h3>' + r.label + '</h3><p>' + valueOf(him.s, S.fmtRow(r.key, r.now)) + '</p></li>').join('');
    return card('sc-lasts-h', 'What usually lasts', '<p class="cl-lead">' + head + ' ' + BAR + ', and he has no such season in '
      + S.seasonLabel(sc.index.season - 1) + ' or ' + S.seasonLabel(sc.index.season) + ', so his numbers stand without ranges.</p><ul class="sc-lasts">' + items + '</ul>' + noThrees);
  }
  const items = rows.map(r => {
    const at = v => (v / r.top * 100).toFixed(1);
    return '<li><h3>' + r.label + '<small>from ' + S.count(r.n) + ' moves</small></h3>'
      + '<div class="sc-range" aria-hidden="true"><i style="left:' + at(r.lo) + '%;width:' + at(r.hi - r.lo) + '%"></i><em style="left:' + at(r.now) + '%"></em></div>'
      + '<p>' + valueOf(him.l.s, S.fmtRow(r.key, r.now)) + ' \u00b7 after a move <b>' + S.fmtRow(r.key, r.lo) + ' to ' + S.fmtRow(r.key, r.hi) + '</b></p></li>';
  }).join('');
  const moves = Math.max(0, ...rows.map(r => r.n));
  return card('sc-lasts-h', 'What usually lasts', '<p class="cl-lead">' + head + ' Each range is where about 8 in 10 players landed a season after changing clubs, worked out from '
    + S.count(moves) + ' moves since 2007-08. It starts from his numbers of ' + seasonWords(him.l.s)
    + (him.l.s < sc.index.season ? ', the latest season with enough games' : '') + '.</p><ul class="sc-lasts">' + items + '</ul>'
    + '<ul class="sc-key"><li><i class="him"></i>' + (isNow(him.l.s) ? 'now' : S.seasonLabel(him.l.s)) + '</li><li><i style="background:var(--accent-blue)"></i>8 in 10 after a move</li></ul>' + noThrees);
}

/* ── 5 After such moves ───────────────────────────────────────── */

const between = v => '(8 in 10 between ' + S.signed(v[1]) + ' and ' + S.signed(v[2]) + ')';

/* A mover counts once a move; a player who stayed once a season. */
function caseHtml(r, title, sub) {
  const head = '<h3>' + title + '</h3>' + (sub ? '<p class="sc-sub">' + sub + '</p>' : '');
  if (!r.n) return '<div>' + head + '<p class="sc-sub">no cases</p></div>';
  const what = r.kind === 'moved' ? (r.n === 1 ? ' move' : ' moves') : r.n === 1 ? ' player season' : ' player seasons';
  return '<div>' + head + '<p class="sc-sub">' + S.count(r.n) + what + (r.few ? ' <em>few cases</em>' : '') + '</p>'
    + '<p><b>' + S.count(r.less) + ' of ' + S.count(r.n) + '</b> scored less. Typical change <b>' + S.signed(r.pts[0]) + '</b> points a game ' + between(r.pts) + '.</p>'
    + '<p class="sc-minutes">Minutes a game: typical change ' + S.signed(r.min[0]) + ' ' + between(r.min) + '.</p></div>';
}

function afterHtml() {
  const him = playerOf(sc.player);
  const rows = S.after(sc.index, him.c);
  const find = (when, kind) => rows.find(r => r.when === when && r.kind === kind);
  const pair = (when, title, stayed) => {
    const moved = find(when, 'moved'), kept = find(when, 'stayed');
    return moved && kept ? '<div class="sc-pair">' + caseHtml(moved, title) + caseHtml(kept, 'Stayed', stayed) + '</div>' : '';
  };
  const who = S.group(him) === 'high' ? S.REGULAR + ' minutes or more' : 'under ' + S.REGULAR + ' minutes';
  return card('sc-after-h', 'After such moves', '<p class="cl-lead">Players who averaged ' + who + ' a game before the change, as he does (' + S.one(him.mpg)
    + (him.s < sc.index.season ? ' in ' + S.seasonLabel(him.s) : '') + '). Completed seasons since 2007-08. Players who stayed are beside them, because numbers also move without a change of club.</p>'
    + pair('during', 'Moved during a season', 'second half of a season against the first')
    + pair('between', 'Moved between seasons', 'one season against the next'));
}

/* ── Notes ────────────────────────────────────────────────────── */

function notesHtml() {
  const him = sc.player ? playerOf(sc.player) : null;
  const club = sc.team || (him && him.t);
  const link = (href, text) => (href ? '<a class="cl-btn" href="' + esc(href) + '">' + esc(text) + '</a>' : '');
  const links = (him ? link(career(him.c), surname(him) + '\u2019s career') : '')
    + (club ? link(ClubLinks.url(club), teamName(club)) : '')
    + (him ? link('onoff.html?code=' + encodeURIComponent(him.c), 'On/Off') : link('onoff.html', 'On/Off'))
    + link('projections.html', 'Projections') + link('transfers.html', 'Transfers') + link('about.html#scouting', 'How it works');
  const when = sc.index.over ? 'in ' + S.seasonLabel(sc.index.season) + ' or, failing that, ' + S.seasonLabel(sc.index.season - 1) : 'this season or, until then, the last';
  return card('sc-notes-h', 'Notes', '<ul><li>Listed: players with 150 minutes and 20 baskets or more in the EuroLeague ' + when + '.</li>'
    + '<li>Domestic leagues are not included.</li><li>A player who left the EuroLeague is not in the numbers on what lasts or on earlier moves.</li>'
    + '<li>Assists that can\u2019t be matched to a basket make the assisted share slightly low.</li>'
    + '<li>Who a player defends is not in public data.</li></ul>'
    + '<div class="sc-links">' + links + '</div>');
}

/* ── The page ─────────────────────────────────────────────────── */

function render() {
  const him = sc.player ? playerOf(sc.player) : null;
  $('sc-team').innerHTML = option('', 'No club', sc.team || '') + S.clubsFor(sc.index, sc.player)
    .sort((a, b) => teamName(a).localeCompare(teamName(b))).map(t => option(t, teamName(t), sc.team)).join('');
  $('sc-team').value = sc.team || '';
  const over = sc.index.over ? '<p class="sc-over">The ' + S.seasonLabel(sc.index.season) + ' season is over: clubs and numbers are as it ended.</p>' : '';
  $('sc-body').innerHTML = over + (him ? identHtml(him) + card('sc-how-h', 'How he plays', '<div id="sc-one"></div>') : '')
    + fitHtml() + (him && sc.team ? besideHtml() : '') + (him ? lastsHtml() + afterHtml() : '') + notesHtml();
  drawMap();
  if (him) showHow(him.c);
  document.title = (him ? PlayerNames.full(him.n) + ' \u2014 ' : '') + 'Scouting Report \u2014 EuroLeague Analytics';
}

/* A choice: the page and the address follow it. A player's own club is not a choice. */
function choose(player, team) {
  if (player !== sc.player) sc.season = null;
  sc.player = player;
  sc.team = team && !(player && playerOf(player).t === team) ? team : null;
  history.replaceState(null, '', S.url(sc) || location.pathname);
  render();
}

function pick(code, fromMap) {
  if (!playerOf(code)) return;
  closeSearch();
  $('sc-search').value = '';
  if (!fromMap) $('sc-search').blur();   // or a phone keeps its keyboard over the page
  choose(code, sc.team);
  const top = $('sc-ident');
  if (fromMap && top) top.scrollIntoView({ block: 'start' });
}

/* ── Search ───────────────────────────────────────────────────── */

function closeSearch() {
  sc.hits = [];
  sc.active = -1;
  $('sc-results').innerHTML = '';
  $('sc-search').setAttribute('aria-expanded', 'false');
  $('sc-search').removeAttribute('aria-activedescendant');
}

function search() {
  const q = $('sc-search').value.trim();
  if (!q) { closeSearch(); return; }
  sc.hits = sc.index.players.filter(p => PlayerNames.matches(p.n, q)).slice(0, SC_HITS);
  sc.active = -1;
  $('sc-search').removeAttribute('aria-activedescendant');
  $('sc-results').innerHTML = sc.hits.map((p, i) => '<button type="button" class="sc-result" role="option" tabindex="-1" id="sc-opt-' + i + '" data-code="' + esc(p.c) + '"><span>'
    + esc(PlayerNames.full(p.n)) + '</span><small>' + esc(teamName(p.t)) + '</small></button>').join('')
    || '<p class="sc-none">No listed player matches. Listed players have 150 minutes and 20 baskets or more.</p>';
  $('sc-search').setAttribute('aria-expanded', 'true');
}

function bind() {
  const input = $('sc-search'), results = $('sc-results');
  input.addEventListener('input', search);
  input.addEventListener('keydown', e => {
    if (e.key === 'Escape') { closeSearch(); return; }
    if (!sc.hits.length) return;
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      sc.active = e.key === 'ArrowDown' ? Math.min(sc.active + 1, sc.hits.length - 1) : Math.max(sc.active - 1, 0);
      results.querySelectorAll('.sc-result').forEach((el, i) => {
        el.classList.toggle('active', i === sc.active);
        el.setAttribute('aria-selected', String(i === sc.active));
      });
      input.setAttribute('aria-activedescendant', 'sc-opt-' + sc.active);
    } else if (e.key === 'Enter') {
      e.preventDefault();
      pick(sc.hits[Math.max(0, sc.active)].c);
    }
  });
  input.addEventListener('blur', () => setTimeout(closeSearch, 150));
  results.addEventListener('mousedown', e => e.preventDefault());   // the field keeps the focus until the click lands
  results.addEventListener('click', e => {
    const b = e.target.closest('[data-code]');
    if (b) pick(b.dataset.code);
  });
  $('sc-team').addEventListener('change', () => choose(sc.player, $('sc-team').value || null));

  const body = $('sc-body');
  body.addEventListener('click', e => {
    const season = e.target.closest('[data-season]');
    if (season) {
      sc.season = Number(season.dataset.season);
      $('sc-one').innerHTML = howHtml();
      const on = $('sc-one').querySelector('[aria-pressed="true"]');
      if (on) on.focus();
      return;
    }
    const svg = e.target.closest('svg.sc-role');
    if (svg && e.clientX !== undefined) {
      /* Dots lie on each other, so the one nearest the tap counts, not the one on top. With a player shown, only the
         named dots can be picked. */
      const at = svg.getBoundingClientRect();
      const far = d => Math.hypot(d.x - (e.clientX - at.left), d.y - (e.clientY - at.top));
      const near = sc.dots.filter(d => !sc.player || d.named).reduce((best, d) => (!best || far(d) < far(best) ? d : best), null);
      if (near && far(near) <= (sc.player ? 12 : 22)) pick(near.c, true);
      return;
    }
    const dot = e.target.closest('[data-c]');
    if (dot) pick(dot.dataset.c, true);
  });
  body.addEventListener('change', e => {
    if (e.target.id !== 'sc-season') return;
    sc.season = Number(e.target.value);
    $('sc-one').innerHTML = howHtml();
  });
  addEventListener('resize', () => {
    const box = $('sc-map');
    if (box && box.clientWidth !== sc.width) drawMap();
  });
}

async function init() {
  try {
    [sc.index] = await Promise.all([fetchJSON(SC_DIR + 'index.json'), PlayerLinks.ready, ClubLinks.ready]);
    Object.assign(sc, S.parse(location.search, sc.index));
    if (location.search && S.url(sc) !== location.search) history.replaceState(null, '', S.url(sc) || location.pathname);
    bind();
    render();
  } catch (e) {
    console.error('Scouting Report failed to load:', e);
    $('sc-controls').hidden = true;
    $('sc-body').innerHTML = ErrorState.loadFailed();
  }
  $('sc-body').removeAttribute('aria-busy');
}

init();
