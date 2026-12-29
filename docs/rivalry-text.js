/* rivalry-text.js — token filling and wording for the Rivalry Notes card (h2h.html). */
(function () {
  'use strict';

  function pairKey(a, b) {
    return [a, b].sort().join('-');
  }

  // {t:CODE} -> team name, {p:ID} -> player name (linked in html mode, plain in copy mode).
  // html mode escapes literal text and team names; deps.link returns ready HTML.
  function fill(text, mode, deps) {
    const html = mode === 'html';
    const esc = html ? deps.escape : s => s;
    const re = /\{([tp]):([^}]*)\}/g;
    let out = '';
    let last = 0;
    let m;
    while ((m = re.exec(text)) !== null) {
      out += esc(text.slice(last, m.index));
      last = re.lastIndex;
      const id = m[2];
      if (m[1] === 't') {
        out += esc(deps.teamName(id) || id);
      } else {
        const raw = deps.players && deps.players[id];
        if (!raw) out += esc(id);
        else if (html) out += deps.link(raw, deps.fullName(raw), id);
        else out += deps.fullName(raw);
      }
    }
    return out + esc(text.slice(last));
  }

  function summary(pair, a, b, since, teamName) {
    if (!pair || !pair.meetings) return 'No EuroLeague meetings since ' + since + '.';
    // `supro` = how many of the meetings were in the SuproLeague
    const league = !pair.supro ? 'EuroLeague' : pair.supro === pair.meetings ? 'SuproLeague' : 'EuroLeague and SuproLeague';
    const wa = (pair.wins && pair.wins[a]) || 0;
    const wb = (pair.wins && pair.wins[b]) || 0;
    const n = pair.meetings;
    const meetings = n + ' ' + league + ' meeting' + (n === 1 ? '' : 's') + ' since ' + since;
    const lead = wa === wb
      ? 'Series tied ' + wa + '-' + wb
      : teamName(wa > wb ? a : b) + ' lead ' + Math.max(wa, wb) + '-' + Math.min(wa, wb);
    return lead + ' · ' + meetings;
  }

  // false when the pair has no entry at all (a club missing from the notes); meetings: 0 still shows
  function hasPair(pair) {
    return !!pair;
  }

  function shareUrl(loc, a, b) {
    return loc.origin + loc.pathname + '?a=' + a + '&b=' + b;
  }

  const api = { pairKey, fill, summary, shareUrl, hasPair };
  if (typeof window !== 'undefined') window.RivalryText = api;
  if (typeof module === 'object' && module.exports) module.exports = api;
})();
