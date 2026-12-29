/* Streaks for the Game Finder: the longest runs of games in a row that all fit a search. No DOM, no fetch.
   Defines one browser global, FinderStreaks; also exported for Node. */

(function () {
  'use strict';

  const FC = typeof module !== 'undefined' && module.exports ? require('./finder-core.js') : window.FinderCore;
  const K = typeof module !== 'undefined' && module.exports ? require('./constants.js') : window;

  // Conditions, milestones and the result must hold in every game of a run; the other filters only choose
  // which games count. Without something to hold there is nothing to search.
  function hasKeep(s) {
    return s.conds.length > 0 || s.dd || s.td || !!s.res;
  }

  function cmp(a, b) { return a < b ? -1 : a > b ? 1 : 0; }
  const inOrder = (a, b) => cmp(a.date, b.date) || cmp(a.gc, b.gc);

  function bySubject(rows, who) {
    const out = new Map();
    rows.forEach(r => {
      // A player without minutes did not play; in a few SuproLeague games the minutes of those who did are unknown.
      if (who !== 'team' && !(r.sec > 0) && !(r.sec == null && K.isSupro(r.season, r.gc))) return;
      const list = out.get(r.p);
      if (list) list.push(r);
      else out.set(r.p, [r]);
    });
    return out;
  }

  // The seasons that count as "now" for an Active run, or null when nothing in this search can still go on.
  // Until the latest season is past round 1, the season before is "now" too. `rows` are all loaded rows.
  function nowSeasons(rows, s, latestSeason) {
    if (s.to < latestSeason) return null;
    const before = rows.reduce((y, r) => (r.season < latestSeason && r.season > y ? r.season : y), 0);
    const underWay = rows.some(r => r.season === latestSeason && r.rd > 1);
    const now = underWay ? [latestSeason] : [latestSeason, before];
    // An opponent that left, or a phase no longer played, ends every run against it or in it.
    if (s.opp && !rows.some(r => r.team === s.opp && now.indexOf(r.season) >= 0)) return null;
    if (s.phases.length && !rows.some(r => (r.season === latestSeason || r.season === before)
      && s.phases.indexOf(r.ph) >= 0)) return null;
    return now;
  }

  // Runs of 2 or more, longest first, then the later one. `rows` are all rows of the loaded seasons.
  function findStreaks(rows, s, latestSeason) {
    if (!hasKeep(s)) return [];
    const choosers = Object.assign({}, s, { conds: [], dd: false, td: false, res: '' });
    const now = nowSeasons(rows, s, latestSeason);
    const out = [];
    bySubject(rows, s.who).forEach((all, p) => {
      all.sort(inOrder);
      const latest = all[all.length - 1];
      const playsNow = !!now && all.some(r => now.indexOf(r.season) >= 0);
      // A search on what no SuproLeague game has leaves those games out: they neither extend a run nor end it.
      const skip = FC.asksWhatSuproLacks(s);
      const counting = all.filter(r => !(skip && K.isSupro(r.season, r.gc)) && FC.matchRow(r, choosers));
      const last = counting[counting.length - 1];
      let run = [];
      const close = () => {
        if (run.length > 1) {
          const end = run[run.length - 1];
          const active = end === last && playsNow
            && (!s.one || end.season === latestSeason)                    // an earlier season's run was cut
            && (s.who === 'team' || !s.team || latest.team === s.team);   // nor can a run at a former club go on
          if (active || !s.active) {
            out.push({
              p, team: end.team, teams: Array.from(new Set(run.map(r => r.team))), len: run.length,
              from: run[0].date, to: end.date, active, games: run,
            });
          }
        }
        run = [];
      };
      counting.forEach(r => {
        if (s.one && run.length && r.season !== run[run.length - 1].season) close();
        if (FC.matchRow(r, s)) run.push(r);
        else close();
      });
      close();
    });
    return out.sort((a, b) => (b.len - a.len) || cmp(b.to, a.to) || cmp(a.p, b.p));
  }

  const KINDS = { W: 'winning runs', L: 'losing runs' };
  const HA_GAMES = { home: 'home games', away: 'away games' };
  const ROLES = { starter: 'as a starter', bench: 'off the bench' };

  // What was searched, in words. `names` supplies display text as for FinderCore.summarizeSearch, plus `first`
  // and `last`, the seasons there are: the chosen seasons are named only when they leave some out.
  function describe(s, names) {
    const n = names || {};
    const season = n.season || String;
    const team = n.team || String;
    const player = n.player || String;

    const keep = s.conds.map(c => FC.condText(c, s.who));
    if (s.td) keep.push('a triple-double');
    else if (s.dd) keep.push('a double-double');
    let text = 'Longest ' + (KINDS[s.res] || 'runs of games');
    if (keep.length) text += ' with ' + keep.join(' and ');

    const parts = [text];
    if (s.player) parts.push(player(s.player));
    if (s.team) parts.push((s.who === 'team' ? '' : 'for ') + team(s.team));
    if (s.opp) parts.push('vs ' + team(s.opp));
    if (s.ha) parts.push(HA_GAMES[s.ha]);
    if (s.role) parts.push(ROLES[s.role]);
    if (s.phases.length) parts.push(s.phases.map(p => FC.PHASE_LABELS[p] || p).join(', '));
    if (s.from > n.first || s.to < n.last) {
      parts.push(s.from === s.to ? season(s.from) : season(s.from) + ' to ' + season(s.to));
    }
    if (s.comp) parts.push(FC.COMP_LABELS[s.comp]);
    if (s.one) parts.push('within one season');
    if (s.active) parts.push('active only');
    return parts.join(', ');
  }

  const api = { hasKeep, findStreaks, describe };
  if (typeof window !== 'undefined') window.FinderStreaks = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
