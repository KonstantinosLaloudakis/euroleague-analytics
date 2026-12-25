/* "Better shots for teammates" on the On/Off page: the model and sentences of one player in data/teammate_shots.json
   (build_teammate_shots.py). No DOM here; onoff.js draws it. One browser global, TeammateShotsCore; in Node the same
   object is module.exports. */
(function () {
  'use strict';

  const NUMBERS = ['d', 'r', 'on', 'off', 'rim', 'three', 'mid'];
  const SEASON_MIN = 150;   // teammate_shots.MIN_SHOTS: a season at a club counts only with this many on each side
  const ZONES = [['At the rim', 'rim'], ['Threes', 'three'], ['Mid-range', 'mid']];
  const NOTE = 'Each teammate is compared with himself, in the same season and club, with this player on court and without him. '
    + 'Expected points come from where a shot was taken: how open it was, turnovers, free throws won and who else was on court '
    + 'are not seen. This is what happened, not a forecast.';

  const fits = file => !!(file && file.players && file.listed >= 0 && file.min > 0 && Array.isArray(file.marked));
  const thousands = n => n.toLocaleString('en-US');

  /* '+2.0', '\u22121.6', '0.0': a minus sign, and no sign on zero (also on one that rounds to it). */
  function signed(v, digits) {
    const size = Math.abs(v).toFixed(digits);
    return +size === 0 ? size : (v > 0 ? '+' : '\u2212') + size;
  }

  /* For an unmarked player. Compared as printed (the file has one decimal), so the line never contradicts the numbers. */
  function caveat(file, e) {
    if (e.beyond) return null;
    if (Math.round(10 * Math.abs(e.d)) <= Math.round(10 * e.r)) return 'This could be luck.';
    return `That is outside the luck range, but among ${file.listed} players about 1 in 20 land outside by luck alone, so only the clearest cases are marked.`;
  }

  /* null for a file that is missing or of another shape; {listed: false, line} for a player the file does not list. */
  function model(file, code) {
    if (!fits(file)) return null;
    if (!Object.prototype.hasOwnProperty.call(file.players, code)) {
      const min = thousands(file.min);
      return { listed: false, line: `No number for this player: it takes ${min} teammate shots with him on court and ${min} without, `
        + `counting only seasons at a club with ${SEASON_MIN} of each.` };
    }
    const e = file.players[code];
    if (!e || !NUMBERS.every(k => typeof e[k] === 'number')) return null;
    return {
      listed: true,
      sub: 'Career, all seasons since 2007-08. Garbage time is always left out.',
      lift: signed(e.d, 1),
      unit: 'expected points per 50 teammate shots, with him on court against without him',
      luck: `luck alone: about \u00B1${e.r.toFixed(1)}`,
      beyond: !!e.beyond,
      forty: 'Fifty shots is roughly what his teammates take in 40 minutes with him.',
      caveat: caveat(file, e),
      zones: ZONES.map(([label, key]) => ({ label, value: signed(e[key], 0) })),
      based: `Based on ${thousands(e.on)} teammate shots with him on court and ${thousands(e.off)} without.`,
      note: NOTE,
    };
  }

  /* The fold-out: {summary, better, worse} with players {code, name} in the file's order (by name); null without marks. */
  function markedLists(file) {
    if (!fits(file) || !file.marked.length || !file.listed) return null;
    const side = s => file.marked.filter(r => r[2] === s).map(r => ({ code: r[0], name: r[1] }));
    const n = file.marked.length;
    return { summary: `${n} of ${file.listed} players ${n === 1 ? 'is' : 'are'} marked Beyond chance`, better: side(1), worse: side(-1) };
  }

  const core = { model, markedLists };
  if (typeof window !== 'undefined') window.TeammateShotsCore = core;
  if (typeof module === 'object' && module.exports) module.exports = core;
})();
