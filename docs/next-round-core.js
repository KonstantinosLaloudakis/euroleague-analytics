/* "Next Round": the words and the HTML of the page. No DOM. Browser global NextRoundCore; also exported for Node.
   Data: docs/data/current/next_round.json, written by build_next_round.py (shape in its docstring).
   ctx = { season, round, league, name(code), club(code) = ready HTML, player(out entry) = ready HTML }. */
(function () {
  'use strict';

  const LINES = { 1: ['First place', 'meets the last play-in team'], 4: ['Top 4', 'home advantage in the playoffs'],
    6: ['Top 6', 'straight to the playoffs'], 8: ['Top 8', 'a second chance in the play-in'], 10: ['Top 10', 'at least the play-in'] };
  const ALL_LINES = '<span class="nr-nb">first place</span> or the <span class="nr-nb">top 4, 6, 8 or 10</span>';
  const LITTLE = 'no clear change for ' + ALL_LINES;

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
  }

  /* Whole percentages. exact: 0 and 100 are none or all of the simulated seasons (after a win, after a loss). The published
     chance "now" may be a rounded figure, so it is never shown as certain. */
  function pct(v, exact) {
    if (exact && (v === 0 || v === 100)) return v + '%';
    return v < 0.5 ? '<1%' : v >= 99.5 ? '>99%' : Math.round(v) + '%';
  }

  /* The favourite, its chance as on the Season Hub's card, and the margin in whole points. */
  function forecast(g, name) {
    const home = g.p >= 50;
    const points = Math.round(Math.abs(g.m));
    const margin = Math.abs(g.m) < 0.5 ? 'less than a point' : 'about ' + points + (points === 1 ? ' point' : ' points');
    return name(home ? g.h : g.a) + ' ' + (home ? g.p : 100 - g.p).toFixed(0) + '% · by ' + margin;
  }

  const lineName = k => LINES[k][0] + ' (' + LINES[k][1] + ')';

  /* The two clubs' chances of the place they play for. One shared line is named once, in the table's corner; else each
     row names its own and the note below says what the lines mean. */
  function stakesHtml(g, ctx) {
    const clubs = [g.h, g.a].map(t => ({ t, s: g.stakes[t === g.h ? 'h' : 'a'] }));
    const ks = [...new Set(clubs.filter(c => c.s).map(c => c.s.k))].sort((a, b) => a - b);
    if (!ks.length) return '<p class="nr-none">The result makes no clear difference to either club’s chance of ' + ALL_LINES + '.</p>';
    const shared = ks.length === 1;
    const row = ({ t, s }) => {
      const head = '<th scope="row" class="l">' + esc(ctx.name(t)) + (s && !shared ? '<small>' + LINES[s.k][0] + '</small>' : '') + '</th>';
      return '<tr>' + head + (s ? '<td class="nr-now">' + esc(pct(s.now)) + '</td><td>' + esc(pct(s.win, true)) + '</td><td>' + esc(pct(s.loss, true)) + '</td>'
        : '<td colspan="3" class="nr-little">' + LITTLE + '</td>') + '</tr>';
    };
    return '<table class="cl-table nr-stakes"><thead><tr><th scope="col" class="l">' + (shared ? lineName(ks[0]) : 'Chance of finishing')
      + '</th><th scope="col">now</th><th scope="col">after a win</th><th scope="col">after a loss</th></tr></thead><tbody>'
      + clubs.map(row).join('') + '</tbody></table>'
      + (shared ? '' : '<p class="nr-lines">' + ks.map(lineName).join('. ') + '.</p>');
  }

  /* style = {threes: [expected % of shots, 1 or -1], pace: [possessions, 1 or -1]}, clear cases only. */
  function expectText(style, league) {
    const usual = (v, unit) => (v == null ? '' : ' (league ' + Math.round(v) + unit + ')');
    const out = [];
    if (style.threes) out.push((style.threes[1] > 0 ? 'More' : 'Fewer') + ' threes than usual: about ' + Math.round(style.threes[0]) + '% of shots' + usual(league.threes, '%') + '.');
    if (style.pace) out.push((style.pace[1] > 0 ? 'Faster' : 'Slower') + ' than usual: about ' + Math.round(style.pace[0]) + ' possessions a team' + usual(league.pace, '') + '.');
    return out.join(' ');
  }

  const missedText = k => (k === 1 ? 'last game' : 'last ' + k + ' games');

  /* "Tue 29 Dec · 20:45", written as on the Season Hub's forecast cards. */
  function whenText(date, time) {
    const [y, m, d] = String(date).split('-').map(Number);
    const day = new Date(y, m - 1, d).toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' });
    return day + (time ? ' · ' + String(time).substring(0, 5) : '');
  }

  const dayNumber = (y, m, d) => Date.UTC(y, m, d) / 864e5;

  const MOVED = 3;   // days from the round's middle game; a game further away was moved

  /* The day of every unplayed game has passed: an update failed. A moved game says nothing either way. */
  function stale(data, now) {
    const today = dayNumber(now.getFullYear(), now.getMonth(), now.getDate());
    const day = g => { const [y, m, d] = g.date.split('-').map(Number); return dayNumber(y, m - 1, d); };
    const days = data.games.map(day).sort((a, b) => a - b);
    const middle = days[Math.floor((days.length - 1) / 2)];
    const open = data.games.filter(g => !g.score && Math.abs(day(g) - middle) <= MOVED);
    return open.length > 0 && open.every(g => today > day(g));
  }

  const gameId = g => g.h + '-' + g.a;

  const part = (label, body) => '<div class="nr-part"><h3>' + label + '</h3>' + body + '</div>';

  function cardHtml(g, ctx) {
    const id = esc(gameId(g));
    let body = '';
    if (g.score) {
      body = '<p class="nr-score">Final score <b>' + esc(g.score[0]) + '–' + esc(g.score[1]) + '</b></p>';
    } else {
      const expect = expectText(g.style || {}, ctx.league);
      body = '<p class="nr-forecast"><span>Forecast</span> <b>' + esc(forecast(g, ctx.name)).replace(/by .*$/, '<span class="nr-nb">$&</span>') + '</b></p>'
        + part('What’s at stake', stakesHtml(g, ctx))
        + (expect ? part('What to expect', '<p>' + esc(expect) + '</p>') : '')
        + (g.out && g.out.length ? part('Missed the last game', '<ul class="nr-out">' + g.out.map(o => '<li>' + ctx.player(o) + ' (' + esc(ctx.name(o.t)) + '): ' + missedText(o.k) + '</li>').join('') + '</ul>') : '');
    }
    const both = esc(ctx.name(g.h)) + ' and ' + esc(ctx.name(g.a));
    const link = (href, words) => '<a href="' + href + '" aria-label="' + words + ': ' + both + '">' + words + ' →</a>';
    const recap = g.score ? link('recap.html?round=' + encodeURIComponent(ctx.round) + '&amp;game=' + encodeURIComponent(g.gc), 'Game Recap') : '';
    return '<section class="cl-card nr-card" id="' + id + '" aria-labelledby="nr-' + id + '">'
      + '<p class="nr-when">' + esc(whenText(g.date, g.time)) + '</p>'
      + '<h2 id="nr-' + id + '">' + ctx.club(g.h) + '<span class="nr-away"><span class="nr-dash">–</span>' + ctx.club(g.a) + '</span></h2>'
      + body
      + '<div class="nr-part" id="nr-history-' + id + '" hidden></div>'
      + '<p class="nr-links">' + recap + link('h2h.html?a=' + encodeURIComponent(g.h) + '&amp;b=' + encodeURIComponent(g.a), 'Compare the teams') + '</p>'
      + '</section>';
  }

  const HOW = '<details class="nr-how"><summary>How to read this</summary>'
    + '<p>The chances under “What’s at stake” come from 10,000 simulated seasons, split by the result of this game. A win also says something about how good a club is, so part of the difference comes from that.</p>'
    + '<p>Other places, such as second against third, are not counted.</p>'
    + '<p>The forecast and the simulation are two different models. On a close game they can disagree about who is more likely to win.</p>'
    + '<p>The page does not know why a player was out, or who plays next.</p>'
    + '<p><a href="about.html#next-round">How it works</a></p></details>';

  const message = html => '<p class="cl-card nr-message">' + html + '</p>';

  function pageHtml(data, ctx, now) {
    if (data.status === 'over') return message('The regular season is over. <a href="playoffs.html">Playoffs →</a>');
    if (data.status !== 'open' || !data.games.length) return message('The next round’s games will show here once there is a forecast for them.');
    return (stale(data, now) ? '<p class="nr-stale" role="status">These games are being played or over; the next update brings the results.</p>' : '')
      + data.games.map(g => cardHtml(g, ctx)).join('') + HOW;
  }

  const api = { pct, forecast, stakesHtml, expectText, missedText, whenText, stale, gameId, cardHtml, pageHtml };
  if (typeof window !== 'undefined') window.NextRoundCore = api;
  if (typeof module === 'object' && module.exports) module.exports = api;
})();
