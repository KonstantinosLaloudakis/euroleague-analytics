'use strict';

/* Greatest Teams page. Order, odds and wording come from GreatestTeamsCore (greatest-teams-core.js) and ClubsCore, shared page
   pieces from ClubUI (club-ui.js); data from build_greatest_teams.py. */

const GT_FILE = 'data/greatest_teams.json';
const SHOWN = 25;
const NOW_SHOWN = 5;
const SETTLE = 4000;   // ms in which late fonts and logos may still move a shared match-up
const INPUT = ['wheel', 'touchstart', 'pointerdown', 'keydown', 'click', 'change'];

const gt = { data: null, state: null, all: false };

const C = ClubsCore;
const G = GreatestTeamsCore;
const { $, esc, teamName, logo, card, table, finishHtml } = ClubUI;

/* Logo, name and season, linked to the team-season page where there is one. */
const teamSeason = r => ClubLinks.link(r.t, r.s, logo(r.t) + '<span>' + esc(teamName(r.t)) + '<small>' + esc(C.season(r.s)) + '</small></span>', 'cl-link');
const finish = r => finishHtml({ finish: r.f });

/* ── Number one and the list ──────────────────────────────────── */

function topCard(rows) {
  const r = rows[0];
  if (!r) return '';
  const filtered = gt.state.team || gt.state.era;
  return '<section class="cl-card gt-top" aria-labelledby="gt-top-h">' + logo(r.t, 64) + '<div><h2 id="gt-top-h">' + (filtered ? 'Number one in this list' : 'Number one') + '</h2>'
    + '<div class="gt-name">' + ClubLinks.link(r.t, r.s, esc(teamName(r.t) + ' ' + C.season(r.s)), 'cl-link') + '</div>'
    + '<p>' + esc(G.sentence(r, gt.state, gt.data)) + '</p>'
    + '<p class="gt-facts">' + C.ordinal(r.place) + ' of ' + gt.data.teams.length + ' &middot; strength ' + C.signed(r.st)
    + (gt.state.by === 'score' ? ' &middot; score ' + C.signed(r.sc) : '') + '</p></div></section>';
}

function emptyText() {
  const { team, era } = gt.state;
  const when = era === 'old' ? ' from ' + C.season(gt.data.seasons[0]) + ' to ' + C.season(G.LAST_OLD) : ' since ' + C.season(G.LAST_OLD + 1);
  return 'No ' + teamName(team) + ' team-season' + when + ' is in this list. Choose another club or era.';
}

function listHtml(rows) {
  if (!rows.length) return '<p class="cl-lead">' + esc(emptyText()) + '</p>';
  const score = gt.state.by === 'score';
  const body = (gt.all ? rows : rows.slice(0, SHOWN)).map(r => '<tr><td class="rk">' + r.place + '</td><td class="l team">' + teamSeason(r)
    + '<small class="gt-under">' + finish(r) + '</small></td><td>' + C.wl(r.w, r.l) + '</td><td class="l fin">' + finish(r) + '</td>'
    + '<td>' + (score ? C.signed(r.st) : '<b>' + C.signed(r.st) + '</b>') + '</td>' + (score ? '<td><b>' + C.signed(r.sc) + '</b></td>' : '') + '</tr>').join('');
  const head = [['#'], ['Team', 1], ['W–L'], ['<span class="gt-fin-h">Finish</span>', 1], ['Strength']].concat(score ? [['Score']] : []);
  return table(head, body, 'gt-list', 2) + (!gt.all && rows.length > SHOWN
    ? '<button type="button" class="cl-btn gt-all" data-all="1">Show all ' + rows.length + '</button>' : '');
}

/* The five weakest champions; their places follow the chosen order, like the list's. */
function surprisesCard() {
  const body = G.surprises(gt.data).map(r => '<tr><td class="l team">' + teamSeason(r) + '</td><td><b>' + C.signed(r.st) + '</b></td>'
    + '<td>' + C.ordinal(r.r) + ' of ' + r.n + '</td><td>' + C.ordinal(gt.state.by === 'score' ? r.a : r.b) + '</td></tr>').join('');
  return card('gt-surprise-h', 'Greatest surprises', '<p class="cl-lead">The five champions with the lowest strength. A low number is no criticism: they won it anyway.</p>'
    + table([['Champions', 1], ['Strength'], ['Rating that season'], ['Place in the list']], body, 'gt-surprise'));
}

function draw() {
  const rows = G.list(gt.data, gt.state);
  $('gt-top').innerHTML = topCard(rows);
  $('gt-list').innerHTML = listHtml(rows);
  $('gt-surprises').innerHTML = surprisesCard();
}

/* ── This season ──────────────────────────────────────────────── */

function nowCard() {
  const now = gt.data.now;
  if (!now) return '';
  const body = now.teams.slice(0, NOW_SHOWN).map(r => '<tr><td class="l team">' + teamSeason(r) + '</td><td>' + C.wl(r.w, r.l) + '</td>'
    + '<td><b>' + C.signed(r.st) + '</b></td><td>' + C.ordinal(r.b) + '</td></tr>').join('');
  return card('gt-now-h', 'Where this season&rsquo;s teams stand', '<p class="cl-lead">The strongest teams of ' + esc(C.season(now.season))
    + ', and the place each would take in the list by strength alone: so far, before any bonus.</p>'
    + table([['Team', 1], ['W–L'], ['Strength'], ['Place now']], body, 'gt-now'));
}

/* ── Who wins? ────────────────────────────────────────────────── */

const option = (value, text, selected) => '<option value="' + esc(value) + '"' + (value === selected ? ' selected' : '') + '>' + esc(text) + '</option>';
const clubOptions = selected => G.clubs(gt.data).map(c => option(c.code, c.name, selected)).join('');

function seasonOptions(k) {
  const [team, season] = k.split('-');
  return G.seasonsOf(gt.data, team).map(s => option(String(s), C.season(s) + (gt.data.now && s === gt.data.now.season ? ' (so far)' : ''), season)).join('');
}

function picker(side, legend) {
  const k = gt.state[side], field = (part, label, options) => '<label for="gt-' + side + '-' + part + '">' + label + '</label>'
    + '<select id="gt-' + side + '-' + part + '">' + options + '</select>';
  return '<fieldset class="gt-pick"><legend>' + legend + '</legend>' + field('team', 'Club', clubOptions(k.split('-')[0])) + field('season', 'Season', seasonOptions(k)) + '</fieldset>';
}

function resultHtml() {
  const a = G.find(gt.data, gt.state.a), b = G.find(gt.data, gt.state.b);
  const text = '<p class="gt-verdict">' + esc(G.matchText(a, b, gt.data.sd)) + '</p>';
  if (gt.state.a === gt.state.b) return text;
  const [pa, pb] = G.odds(a.st, b.st, gt.data.sd);
  const side = (r, p, cls) => '<div class="' + cls + '"><b>' + p + '%</b><span>' + esc(G.label(r)) + '</span></div>';
  return '<div class="gt-odds">' + side(a, pa, 'one') + side(b, pb, 'two') + '</div>'
    + '<div class="gt-bar" aria-hidden="true"><i style="width:' + pa + '%"></i><i></i></div>' + text;
}

function matchCard() {
  return card('gt-match-h', 'Who wins?', '<p class="cl-lead">Pick any two team-seasons. The chances compare how far each team stood above the best teams of its own season, '
    + 'on a neutral court. It is a fun estimate, since nobody can know how good two seasons were against each other.</p>'
    + '<div class="gt-picks">' + picker('a', 'First team') + picker('b', 'Second team') + '</div>'
    + '<div id="gt-result" aria-live="polite">' + resultHtml() + '</div>');
}

/* ── The page ─────────────────────────────────────────────────── */

const byButton = (value, text) => '<button type="button" class="cl-btn" id="gt-by-' + value + '" data-by="' + value + '" aria-pressed="' + (gt.state.by === value) + '">' + text + '</button>';

function controls() {
  const { team, era } = gt.state;
  const ranked = G.clubs(gt.data).filter(c => gt.data.teams.some(r => r.t === c.code));
  const eras = [['', 'All seasons'], ['old', C.season(gt.data.seasons[0]) + ' to ' + C.season(G.LAST_OLD)], ['new', 'Since ' + C.season(G.LAST_OLD + 1)]];
  return '<div class="gt-controls"><div id="gt-by" role="group" aria-label="Order by">' + byButton('score', 'Strength + results') + byButton('strength', 'Strength only') + '</div>'
    + '<div><label for="gt-team">Club</label><select id="gt-team">' + option('', 'All clubs', team || '') + ranked.map(c => option(c.code, c.name, team)).join('') + '</select></div>'
    + '<div><label for="gt-era">Era</label><select id="gt-era">' + eras.map(([v, text]) => option(v, text, era || '')).join('') + '</select></div></div>';
}

function intro() {
  const { bonus } = gt.data, note = G.leftOutNote(gt.data);
  return '<p class="gt-intro">Every finished team-season since ' + C.season(gt.data.seasons[0]) + '. <b>Strength</b> is how many points a game a team was better than the average of the '
    + 'seven best other teams of its season. A bonus for how far it got is added to make the score: ' + bonus.title + ' for the title, ' + bonus.final
    + ' for a lost final, ' + bonus.ff + ' for a Final Four. Gaps under about 2 points mean little. <a href="about.html#greatest-teams">How it works</a></p>'
    + (note ? '<p class="cl-note gt-left-out">' + esc(note).replace(SUPRO.name, SeasonLinks.link(SUPRO.season, SUPRO.name, 'sn-inline', SUPRO.comp)) + '</p>' : '')
    + '<p class="gt-jump"><a class="cl-btn" id="gt-jump" href="#gt-match-h">Who wins? Match any two teams <span aria-hidden="true">&darr;</span></a></p>';
}

/* ── Going to the match-up ────────────────────────────────────── */

/* The heading's scroll margin keeps it below the sticky menu. */
const showMatch = () => $('gt-match-h').scrollIntoView({ block: 'start', behavior: 'instant' });

function goToMatch() {
  $('gt-match-h').focus({ preventScroll: true });
  showMatch();
}

/* A shared match-up opens at the match-up, and stays there while the page above still changes its height, until the
   visitor does something or it has had time to settle. */
function openAtMatch() {
  goToMatch();
  if (typeof ResizeObserver === 'undefined') return;
  const watch = new ResizeObserver(showMatch);
  const stop = () => {
    watch.disconnect();
    INPUT.forEach(t => removeEventListener(t, stop, true));
  };
  INPUT.forEach(t => addEventListener(t, stop, true));
  watch.observe(document.body);
  setTimeout(stop, SETTLE);
}

/* Saves the change in the address, so that what is on screen can be shared. */
function change(patch) {
  Object.assign(gt.state, patch);
  history.replaceState(null, '', G.query(gt.state) || location.pathname);
}

function bind() {
  $('gt-jump').addEventListener('click', e => {
    e.preventDefault();
    goToMatch();
  });
  $('gt-by').addEventListener('click', e => {
    const b = e.target.closest('button[data-by]');
    if (!b) return;
    change({ by: b.dataset.by });
    ['score', 'strength'].forEach(v => $('gt-by-' + v).setAttribute('aria-pressed', String(v === gt.state.by)));
    draw();
  });
  $('gt-team').addEventListener('change', () => { change({ team: $('gt-team').value || null }); draw(); });
  $('gt-era').addEventListener('change', () => { change({ era: $('gt-era').value || null }); draw(); });
  $('gt-list').addEventListener('click', e => {
    if (!e.target.closest('button[data-all]')) return;
    gt.all = true;
    draw();
    const next = $('gt-list').querySelectorAll('tbody tr')[SHOWN];   // the button is gone: go on from the first new row
    const link = next && next.querySelector('a');
    if (link) link.focus();
  });
  ['a', 'b'].forEach(side => {
    const show = k => { change({ [side]: k, match: true }); $('gt-result').innerHTML = resultHtml(); };
    $('gt-' + side + '-team').addEventListener('change', () => {
      const k = G.switchClub(gt.data, gt.state[side], $('gt-' + side + '-team').value);
      $('gt-' + side + '-season').innerHTML = seasonOptions(k);
      show(k);
    });
    $('gt-' + side + '-season').addEventListener('change', () => show($('gt-' + side + '-team').value + '-' + $('gt-' + side + '-season').value));
  });
}

async function init() {
  try {
    [gt.data] = await Promise.all([fetchJSON(GT_FILE), ClubLinks.ready, SeasonLinks.ready]);
    gt.state = G.parseQuery(location.search, gt.data);
    $('gt-body').innerHTML = intro() + controls() + '<div id="gt-top"></div>'
      + '<section class="cl-card gt-card-list" aria-labelledby="gt-list-h"><h2 id="gt-list-h">The list</h2><div id="gt-list"></div></section>' + nowCard() + matchCard() + '<div id="gt-surprises"></div>';
    draw();
    bind();
    $('gt-match-h').setAttribute('tabindex', '-1');
    if (gt.state.match) change({});   // both sides into the address, also from a link with one
  } catch (e) {
    console.error('Greatest Teams failed to load:', e);
    $('gt-body').innerHTML = ErrorState.loadFailed();
  }
  $('gt-body').removeAttribute('aria-busy');
  if (gt.state && gt.state.match && $('gt-match-h')) openAtMatch();
}

init();
