/* Season Hub "what's new" section: the latest round's results strip plus the game of the round
   (data-written headline, win-probability sparkline, replay link, top performer).
   Renders from data/current/highlights.json only. Defines one browser global, HubLatest.
   In Node only the pure functions are exported. */

(function () {
  'use strict';

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, c =>
      ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  }

  const SHOTS = { '3PT': 'a three', '2PT': 'a two', 'Layup': 'a layup' };

  function storyText(story, { names, short }) {
    if (!story) return null;
    const team = c => (names && names[story.team]) || story.team || c;
    if (story.type === 'winner') {
      const clock = String(story.clock || '').replace(/^0(?=\d:)/, '');
      const shot = SHOTS[story.shot] || 'a shot';
      return short(story.player_name) + ' wins it with ' + shot + ' with ' + clock + ' left';
    }
    if (story.type === 'comeback') return team() + ' came back from a ' + story.min_wp + '% chance to win';
    if (story.type === 'margin') {
      return team() + (story.margin <= 3 ? ' hold on by ' : ' win by ') + story.margin;
    }
    return null;
  }

  // SVG path of the winner's win probability: x from t in [0,1], y with 1.0 at the top.
  function sparklinePath(wp, { width, height, winnerIsHome }) {
    return wp.map((p, i) => {
      const w = winnerIsHome ? p[1] : 1 - p[1];
      const x = +(p[0] * width).toFixed(1), y = +((1 - w) * height).toFixed(1);
      return (i ? 'L' : 'M') + x + ',' + y;
    }).join(' ');
  }

  function resultsHtml(lr, deps) {
    if (!lr || !Array.isArray(lr.games) || !lr.games.length) return '';
    const R = encodeURIComponent(lr.round);
    const cards = lr.games.map(g => {
      const hw = g.home_score > g.away_score;
      const row = (code, score, win) =>
        '<div class="hub-res-row' + (win ? ' win' : '') + '">' + deps.logo(code, 20) +
        '<span class="hub-res-code">' + escapeHtml(code) + '</span><span class="hub-res-score">' + escapeHtml(score) + '</span></div>';
      return '<a class="hub-res" href="recap.html?round=' + R + '&amp;game=' + encodeURIComponent(g.gamecode) + '">' +
        row(g.home, g.home_score, hw) + row(g.away, g.away_score, !hw) + '</a>';
    }).join('');
    return '<div class="hub-results"><div class="hub-section-head"><h2>Round ' + escapeHtml(lr.round) + ' results</h2>' +
      '<a href="recap.html?round=' + R + '">Full recap &rarr;</a></div><div class="hub-res-strip scroll-x">' + cards + '</div></div>';
  }

  function gameHtml(g, tp, deps) {
    if (!g) return '';
    const name = c => escapeHtml((deps.names && deps.names[c]) || c);
    const homeWon = g.home_score > g.away_score;
    const team = (c, s, win) => '<div class="hub-team' + (win ? ' win' : '') + '">' + deps.logo(c, 28) +
      '<span class="hub-team-name">' + name(c) + '</span><span class="hub-team-score">' + escapeHtml(s) + '</span></div>';
    const text = storyText(g.story, deps);
    const headline = text ? '<p class="hub-headline">' + escapeHtml(text) + '</p>' : '';
    let spark = '';
    if (Array.isArray(g.wp) && g.wp.length > 1) {
      const W = 160, H = 40;
      spark = '<svg class="hub-spark" viewBox="0 0 ' + W + ' ' + H + '" width="' + W + '" height="' + H +
        '" role="img" aria-label="Win probability of the winner"><line x1="0" y1="' + H / 2 + '" x2="' + W + '" y2="' + H / 2 +
        '" class="hub-spark-mid"/><path d="' + sparklinePath(g.wp, { width: W, height: H, winnerIsHome: homeWon }) + '" class="hub-spark-line"/></svg>';
    }
    const p = tp && Array.isArray(tp.players) && tp.players[0];
    const top = p ? '<p class="hub-top">Round\'s top performer: ' + deps.playerLink(p.name) + ' (' + escapeHtml(p.team) + '), ' +
      escapeHtml(p.pts) + ' pts, ' + escapeHtml(p.reb) + ' reb, ' + escapeHtml(p.ast) + ' ast, ' + escapeHtml(p.pir) + ' PIR</p>' : '';
    return '<div class="hub-game card"><div class="hub-game-label">Game of the round</div><div class="hub-game-body">' +
      '<div class="hub-game-main"><div class="hub-teams">' + team(g.home, g.home_score, homeWon) + team(g.away, g.away_score, !homeWon) +
      '</div>' + headline + top + '<a class="hub-replay" href="replay.html?season=' + encodeURIComponent(g.season) + '&amp;game=' +
      encodeURIComponent(g.gamecode) + '">Replay it &rarr;</a></div>' + spark + '</div></div>';
  }

  function renderHubLatest(h, deps) {
    if (!h) return '';
    return resultsHtml(h.latest_round, deps) + gameHtml(h.game_of_round, h.top_performers, deps);
  }

  if (typeof window !== 'undefined' && typeof document !== 'undefined') {
    window.HubLatest = { storyText, sparklinePath, renderHubLatest };
    document.addEventListener('DOMContentLoaded', () => {
      const el = document.getElementById('hub-latest');
      if (!el) return;
      const run = h => {
        const deps = {
          names: typeof TEAM_NAMES !== 'undefined' ? TEAM_NAMES : {},
          short: n => (typeof PlayerNames !== 'undefined' ? PlayerNames.short(n) : n),
          logo: (c, size) => (typeof TeamLogos !== 'undefined' ? TeamLogos.html(c, { size }) : escapeHtml(c)),
          playerLink: n => (typeof PlayerLinks !== 'undefined' ? PlayerLinks.link(n) : escapeHtml(n)),
        };
        const html = renderHubLatest(h, deps);
        if (html) el.innerHTML = html; else el.hidden = true;
      };
      fetch('data/current/highlights.json')
        .then(r => { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
        .then(h => (typeof PlayerLinks !== 'undefined' && PlayerLinks.ready ? PlayerLinks.ready : Promise.resolve()).then(() => run(h)))
        .catch(() => { el.hidden = true; });
    });
  }

  if (typeof module === 'object' && module.exports) module.exports = { storyText, sparklinePath, renderHubLatest };
})();
