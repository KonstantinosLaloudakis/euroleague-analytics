/* Greatest Teams: pure helpers (address, list, odds, wording). No DOM. Browser global GreatestTeamsCore; also exported for Node.
   Data: docs/data/greatest_teams.json, written by build_greatest_teams.py. Needs ClubsCore; club names (TEAM_NAMES) only for the sentences. */
(function () {
  'use strict';

  const C = typeof window !== 'undefined' ? window.ClubsCore : require('./clubs-core.js');

  const K = typeof module !== 'undefined' && module.exports ? require('./constants.js') : { SERIES_FINAL };

  const PAGE = 'greatest-teams.html';
  const DEFAULTS = { by: 'score', team: null, era: null, a: 'OLY-2011', b: 'PAN-2023', match: false };
  const LAST_OLD = 2015;   // the last season with a Top 16 (clubs.LAST_TOP16)

  const name = t => (typeof TEAM_NAMES !== 'undefined' && TEAM_NAMES[t]) || t;
  const key = r => r.t + '-' + r.s;

  /* ── Team-seasons ───────────────────────────────────────────── */

  /* The ranked ones and those of the season being played. */
  const pool = data => data.teams.concat(data.now ? data.now.teams : []);

  const find = (data, k) => pool(data).find(r => key(r) === k) || null;

  const clubs = data => [...new Set(pool(data).map(r => r.t))].map(code => ({ code, name: name(code) })).sort((a, b) => a.name.localeCompare(b.name));

  /* Newest first. */
  const seasonsOf = (data, team) => pool(data).filter(r => r.t === team).map(r => r.s).sort((a, b) => b - a);

  /* A picker's new club: the same season when the club has it, else its best one (the ranked rows come in score order). */
  function switchClub(data, k, team) {
    const same = team + '-' + k.split('-')[1];
    return find(data, same) ? same : key(pool(data).find(r => r.t === team));
  }

  /* ── Address ────────────────────────────────────────────────── */

  function parseQuery(search, data) {
    const p = new URLSearchParams(search);
    const team = (p.get('team') || '').toUpperCase(), era = p.get('era');
    const pick = id => {
      const k = (p.get(id) || '').toUpperCase();
      return find(data, k) ? k : null;
    };
    const a = pick('a'), b = pick('b');
    return {
      by: p.get('by') === 'strength' ? 'strength' : DEFAULTS.by,
      team: data.teams.some(r => r.t === team) ? team : null,
      era: era === 'old' || era === 'new' ? era : null,
      a: a || DEFAULTS.a,
      b: b || DEFAULTS.b,
      match: Boolean(a || b),   // the address asks for a match-up
    };
  }

  /* Only what differs from the default, so the plain page has a clean address. A match-up that was asked for (`match`) is
     written with both sides, so that the link says which two teams. */
  function query(state) {
    const p = new URLSearchParams();
    ['by', 'team', 'era'].forEach(k => { if (state[k] !== DEFAULTS[k]) p.set(k, state[k]); });
    if (state.match) ['a', 'b'].forEach(k => p.set(k, state[k]));
    const s = p.toString();
    return s && '?' + s;
  }

  /* ── List ───────────────────────────────────────────────────── */

  const inEra = (s, era) => !era || (era === 'old' ? s <= LAST_OLD : s > LAST_OLD);

  /* `place` = the all-time place in the chosen order, so a filter keeps it. */
  function list(data, state) {
    return data.teams.map(r => Object.assign({ place: state.by === 'strength' ? r.b : r.a }, r))
      .filter(r => (!state.team || r.t === state.team) && inEra(r.s, state.era))
      .sort((a, b) => a.place - b.place);
  }

  /* The five champions of the lowest strength, weakest first. */
  const surprises = data => data.teams.filter(r => r.f === 'title').sort((a, b) => a.st - b.st || b.s - a.s).slice(0, 5);

  /* ── Who wins? ──────────────────────────────────────────────── */

  /* The normal distribution's cumulative probability (Abramowitz and Stegun 7.1.26, error below 0.000001). */
  function phi(x) {
    const z = Math.abs(x) / Math.SQRT2, t = 1 / (1 + 0.3275911 * z);
    const erf = 1 - ((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-z * z);
    return x < 0 ? (1 - erf) / 2 : (1 + erf) / 2;
  }

  /* Whole percentages from two strengths, on a neutral court: never 0 or 100, always 100 together. Only the gap's size is
     rounded, so that swapping the teams swaps the numbers. `sd` = the strength gap that makes one standard deviation of a
     game: real margins are smaller than strength gaps, and `sd` allows for it (greatest_teams.gap_sd). */
  function odds(a, b, sd) {
    const high = Math.min(99, Math.round(100 * phi(Math.abs(a - b) / sd)));
    return a >= b ? [high, 100 - high] : [100 - high, high];
  }

  /* "Olympiacos 2011-12", "... (so far)" for a team of the season being played, which has no finish yet. */
  const label = r => name(r.t) + ' ' + C.season(r.s) + (r.f ? '' : ' (so far)');

  function matchText(a, b, sd) {
    if (key(a) === key(b)) return 'That is the same team twice. Pick two different ones to compare them.';
    const [pa, pb] = odds(a.st, b.st, sd);
    if (pa === pb) return 'Too close to call: a strength of ' + C.signed(a.st) + ' for ' + label(a) + ' and ' + C.signed(b.st) + ' for ' + label(b) + '.';
    const [high, low] = pa > pb ? [a, b] : [b, a];
    return 'The edge goes to ' + label(high) + ', with a strength of ' + C.signed(high.st) + ' against ' + C.signed(low.st) + ' for ' + label(low) + '.';
  }

  /* ── The number one card ────────────────────────────────────── */

  const EXIT = { po: 'went out in the playoffs', pi: 'went out in the play-in', ts: 'went out in the Top 16', rs: 'did not get past the regular season' };
  const REACHED = { title: 'won the title', final: 'lost the final', ff: 'reached the Final Four' };

  function finishSentence(r) {
    const record = C.wl(r.w, r.l);
    if (REACHED[r.f]) return name(r.t) + ' went ' + record + ' and ' + REACHED[r.f] + '.';
    return name(r.t) + ' had a record of ' + record + ' ' + (r.f === 'stopped' ? 'when the season was stopped' : 'and ' + EXIT[r.f]) + '.';
  }

  /* Strength = points a game above the average of the seven best other teams of the season (greatest_teams.py). */
  function strengthSentence(r, since) {
    const points = Math.abs(r.st).toFixed(1);
    if (Number(points) === 0) return 'They were level with the average of the season\u2019s seven best other teams.';
    if (r.st < 0) {
      return 'Over the season they were ' + points + ' points a game behind the average of the seven best other teams'
        + (r.f === 'title' ? ', and won it anyway.' : '.');
    }
    return 'They were ' + points + ' points a game better than the average of the season\u2019s seven best other teams'
      + (r.b === 1 ? ', the most ' + since : '') + '.';
  }

  /* This list's first season is its own: build_greatest_teams.py. */
  const sinceOf = data => 'since ' + C.season(data.seasons[0]);

  /* Why the list starts a season after the others: build_greatest_teams.py leaves the season of the split out. */
  const leftOutNote = data => (data.seasons[0] === K.SERIES_FINAL + 1
    ? C.season(K.SERIES_FINAL) + ' is left out: Maccabi, Panathinaikos, CSKA and Efes played in a rival competition, the SuproLeague, '
      + 'so its teams did not face Europe\u2019s full field.'
    : '');

  /* What a filtered list's first team is the best of; '' without a filter. */
  function scopeSentence(state, data) {
    if (!state.team && !state.era) return '';
    const when = !state.era ? sinceOf(data)
      : state.era === 'old' ? 'from ' + C.season(data.seasons[0]) + ' to ' + C.season(LAST_OLD) : 'since ' + C.season(LAST_OLD + 1);
    return ' No ' + (state.team ? name(state.team) + ' ' : '') + 'team ' + when + ' ranks higher.';
  }

  const sentence = (row, state, data) => finishSentence(row) + ' ' + strengthSentence(row, sinceOf(data)) + scopeSentence(state, data);

  /* ── The line on a team-season page ─────────────────────────── */

  function placeLine(data, team, season) {
    const teams = (data && data.teams) || [];
    const r = teams.find(x => x.t === team && x.s === season);
    return r ? { text: C.ordinal(r.a) + ' of ' + teams.length + ' in Greatest Teams', href: PAGE + '?team=' + encodeURIComponent(team) } : null;
  }

  const api = { LAST_OLD, find, clubs, seasonsOf, switchClub, parseQuery, query, list, surprises, odds, label, matchText, sentence, leftOutNote, placeLine };
  if (typeof window !== 'undefined') window.GreatestTeamsCore = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
