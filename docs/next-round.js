'use strict';

/* "Next Round" page. The words and the HTML come from NextRoundCore (next-round-core.js); data from build_next_round.py.
   The history lines are Head-to-Head's rivalry notes, filled in after the cards: the page reads the same without them. */

const NR_FILE = 'data/current/next_round.json';
const NOTES_FILE = 'data/current/rivalry_notes.json';
const FACTS = 3;

const nrById = id => document.getElementById(id);
const nrTeam = t => TEAM_NAMES[t] || t;

function nrContext(data) {
  return {
    season: data.season, round: data.round, league: data.league || {},
    name: nrTeam,
    club(t) {
      const html = TeamLogos.html(t, { size: 24, decorative: true }) + '<span>' + PlayerNames.escape(nrTeam(t)) + '</span>';
      // this season's page; a club that has not played yet gets its club page
      const season = ClubLinks.url(t, data.season) ? data.season : undefined;
      return ClubLinks.url(t, season) ? ClubLinks.link(t, season, html, 'nr-club') : '<span class="nr-club">' + html + '</span>';
    },
    player: o => PlayerLinks.link(o.n, PlayerNames.full(o.n), { code: o.c }),
  };
}

/* The card named in the address: it was not there when the page opened. It gets the focus too, so that the keyboard and a
   screen reader start there. */
function nrShow(data) {
  const id = location.hash.slice(1);
  const card = data.games.some(g => NextRoundCore.gameId(g) === id) && nrById(id);
  if (!card) return;
  card.scrollIntoView({ block: 'start', behavior: 'instant' });
  card.setAttribute('tabindex', '-1');
  card.focus({ preventScroll: true });
}

async function nrHistory(data) {
  const notes = await fetchJSON(NOTES_FILE);
  const deps = {
    players: notes.players || {}, teamName: nrTeam, fullName: PlayerNames.full, escape: PlayerNames.escape,
    link: (raw, label, id) => PlayerLinks.link(raw, label, { code: id }),
  };
  for (const g of data.games) {
    const box = nrById('nr-history-' + NextRoundCore.gameId(g));
    const facts = ((notes.pairs || {})[RivalryText.pairKey(g.h, g.a)] || {}).facts || [];
    if (!box || !facts.length) continue;
    box.innerHTML = '<div class="nr-history"><h3>History</h3><ul>'
      + facts.slice(0, FACTS).map(f => '<li>' + RivalryText.fill(f.text, 'html', deps) + '</li>').join('') + '</ul></div>';
    box.hidden = false;
  }
}

async function nrInit() {
  const body = nrById('nr-body');
  let data = null;
  let moved = false;   // the reader has started to scroll or type: leave the page where it is
  ['wheel', 'touchstart', 'keydown', 'mousedown'].forEach(type => addEventListener(type, () => { moved = true; }, { once: true, passive: true }));
  try {
    [data] = await Promise.all([fetchJSON(NR_FILE), PlayerLinks.ready, ClubLinks.ready]);
    if (data.status === 'open') nrById('nr-sub').textContent = 'What each game of round ' + data.round + ' is worth, and what to expect.';
    body.innerHTML = NextRoundCore.pageHtml(data, nrContext(data), new Date());
    if (!moved) nrShow(data);
  } catch (e) {
    console.error('Next Round failed to load:', e);
    body.innerHTML = ErrorState.loadFailed();
    data = null;
  }
  body.removeAttribute('aria-busy');
  if (!data || data.status !== 'open') return;
  try {
    await nrHistory(data);
    if (!moved) nrShow(data);   // the lines filled in above the card have pushed it down
  } catch (e) {
    console.warn('No rivalry notes:', e);
  }
}

nrInit();
