/* "When he scores" on Careers: the model and sentences of one player in data/scoring_clock.json (build_scoring_clock.py).
   No DOM here; player.js draws it. One browser global, ScoringClockCore; in Node the same object is module.exports. */
(function () {
  'use strict';

  const LABELS = ['0\u20135', '5\u201310', '10\u201315', '15\u201320', '20\u201325', '25\u201330', '30\u201335', '35\u201340'];
  const LAST = LABELS.length - 1;
  const NINE = ['m', 'p', 'f'], EIGHT = ['l', 'lf'];

  /* His entry, null when he is not listed or the file is not of this shape. */
  function entry(file, code) {
    const players = file && file.players;
    const e = players && Object.prototype.hasOwnProperty.call(players, code) ? players[code] : null;
    const has = (keys, n) => keys.every(k => Array.isArray(e[k]) && e[k].length === n);
    return e && e.g > 0 && has(NINE, LABELS.length + 1) && has(EIGHT, LABELS.length) ? e : null;
  }

  const per40 = (points, minutes) => (minutes > 0 ? 40 * points / minutes : null);
  const count = (n, word) => n + ' ' + word + (n === 1 ? '' : 's');

  function lastSentence(p) {
    if (!p || !p.last) return null;
    const [actual, expected, range] = p.last.map(v => v.toFixed(1));
    return `Last five minutes: ${actual}, where his scoring in the rest of the game points to ${expected} (luck alone: about \u00B1${range}).`;
  }

  /* For an unmarked player whose last five minutes are outside the range: why he is not marked. Compared as printed (the
     file has one decimal), so the line never contradicts the sentence's numbers. */
  function outsideLine(file, p) {
    if (!p.last || p.beyond) return null;
    const [actual, expected, range] = p.last.map(v => Math.round(10 * v));
    if (Math.abs(actual - expected) <= range) return null;
    return `That is outside the luck range, but among ${file.listed} players about 1 in 20 land outside by luck alone, so only the clearest cases are marked.`;
  }

  /* How many marks stand in the same test without free throws; null for a file without the number. */
  function freeThrowLine(marked, kept) {
    if (!(kept >= 0)) return null;
    const rest = marked === 1 ? (kept ? 'this one would still be marked' : 'this one would not be marked')
      : kept ? `${kept} of these ${marked} would still be marked` : `none of these ${marked} would be marked`;
    return `Late free throws count here: without them, ${rest}.`;
  }

  function overtime(minutes, points) {
    if (!(minutes > 0)) return null;
    const n = Math.round(minutes);
    return `Overtime: ${count(points, 'point')} in ${n ? count(n, 'minute') : 'under a minute'}.`;
  }

  function notes(file, e) {
    const out = ['The league line is the average of all players in his seasons, weighted by his own minutes in each.'];
    const role = file.check && file.check.role;
    if (role && role.ast > 0.1 && role.reb < -0.1) out.push('Ball-handlers tend to score more late and big men less.');
    out.push('This is what happened, not a forecast.');
    if (e.out > 0) {
      out.push(e.out === 1 ? '1 of his games lacks reliable court times and is left out.'
        : `${e.out} of his games lack reliable court times and are left out.`);
    }
    if (e.early) out.push('Before 2011-12 the clock shows only minutes, so points and court time near a border can fall in the block next door.');
    return out;
  }

  /* view = 'all' (all points) or 'field' (without free throws); null when not listed. */
  function model(file, code, view) {
    const e = entry(file, code);
    if (!e) return null;
    const field = view === 'field';
    const points = field ? e.f : e.p, league = field ? e.lf : e.l;
    // the sentence's own figure for the last block, so the bar never differs from it by a rounding
    const value = i => (!field && i === LAST && e.last ? e.last[0] : per40(points[i], e.m[i]));
    const blocks = LABELS.map((label, i) => ({ label, value: value(i), league: league[i], minutes: e.m[i] / e.g }));
    // one scale for both views
    const rates = LABELS.flatMap((_, i) => [per40(e.p[i], e.m[i]), per40(e.f[i], e.m[i]), e.l[i], e.lf[i]]);
    return {
      blocks,
      max: Math.max(1, ...rates.filter(v => v !== null)),
      maxMinutes: Math.max(1, ...blocks.map(b => b.minutes)),
      overtime: overtime(e.m[LABELS.length], points[LABELS.length]),
      beyond: !field && !!e.beyond,
      sentence: field ? 'The last-five-minutes check counts all points.' : lastSentence(e),
      outside: field ? null : outsideLine(file, e),
      notes: notes(file, e),
    };
  }

  /* The fold-out: {summary, freeThrows, more, less} with players {code, name} in the file's order (by name); null without marks. */
  function markedLists(file) {
    const marked = file && file.marked;
    if (!Array.isArray(marked) || !marked.length || !file.listed) return null;
    const side = s => marked.filter(r => r[2] === s).map(r => ({ code: r[0], name: r[1] }));
    return {
      summary: `${marked.length} of ${file.listed} players ${marked.length === 1 ? 'is' : 'are'} marked Beyond chance`,
      freeThrows: freeThrowLine(marked.length, file.kept),
      more: side(1),
      less: side(-1),
    };
  }

  const core = { model, lastSentence, markedLists };
  if (typeof window !== 'undefined') window.ScoringClockCore = core;
  if (typeof module === 'object' && module.exports) module.exports = core;
})();
