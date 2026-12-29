/* "Opponents' shots with him on court" on the On/Off page: the model and sentences of one player in
   data/shots_allowed.json (build_teammate_shots.py). No DOM here; onoff.js draws it. One browser global,
   ShotsAllowedCore; in Node the same object is module.exports. */
(function () {
  'use strict';

  const SEASON_MIN = 150;   // teammate_shots.MIN_SHOTS: a season at a club counts only with this many on each side
  const NOTE = 'Each opposing shooter is compared with himself, in the same season, with this player on court and without him. '
    + 'Free throws, turnovers and rebounds are not counted. A player cannot be fully told apart from the teammates he defends with. '
    + 'This is what happened, not a forecast.';
  /* One line per measure. size = the difference as printed, without a sign: fewer and more are said in words. `level` is
     the line of a difference that prints as 0.0 (it names the other side, and no sentence or mark
     goes with it), `heads` the two lists of marked players (fewer, more). */
  const MEASURES = [
    { key: 'pts', heads: ['Opponents scored less', 'Opponents scored more'],
      level: ['Opponents score ', 'as many points', ' per 50 shots as without him'],
      line: (size, fewer) => ['Opponents score ', `${size} points ${fewer ? 'fewer' : 'more'}`, ' per 50 shots'] },
    { key: 'q', heads: ['Shots worth less', 'Shots worth more'],
      level: ['Their shots are worth ', 'the same', ' as without him, from where they are taken'],
      line: (size, fewer) => ['Their shots are worth ', `${size} expected points ${fewer ? 'less' : 'more'}`,
        ' per 50 shots, from where they are taken'] },
    { key: 'rim', heads: ['Fewer shots at the rim', 'More shots at the rim'],
      level: ['', 'As many', ' of every 100 shots are at the rim as without him'],
      line: (size, fewer) => ['', `${size} ${fewer ? 'fewer' : 'more'}`, ' of every 100 shots are at the rim'] },
  ];

  const fits = file => !!(file && file.players && typeof file.listed === 'number' && file.min > 0 && typeof file.min === 'number'
    && file.marked && MEASURES.every(m => Array.isArray(file.marked[m.key])));
  const thousands = n => n.toLocaleString('en-US');
  const measured = v => Array.isArray(v) && typeof v[0] === 'number' && typeof v[1] === 'number';

  /* [difference, luck range, 1 if marked], compared as printed (one decimal), so a line never contradicts its numbers. */
  function line(measure, value) {
    const [d, r, mark] = value;
    const size = Math.abs(d).toFixed(1);
    const level = +size === 0;
    const [before, strong, after] = level ? measure.level : measure.line(size, d < 0);
    const beyond = !level && !!mark;
    const inside = Math.round(10 * Math.abs(d)) <= Math.round(10 * r);
    return { before, strong, after, luck: `luck alone: about \u00B1${r.toFixed(1)}`, beyond,
      say: !level && !beyond && inside ? 'This could be luck.' : null,
      unmarked: !level && !beyond && !inside };   // outside its range without a mark: the sentence below the lines
  }

  /* null for a file that is missing or of another shape; {listed: false, line} for a player the file does not list. */
  function model(file, code) {
    if (!fits(file)) return null;
    if (!Object.prototype.hasOwnProperty.call(file.players, code)) {
      const min = thousands(file.min);
      return { listed: false, line: `No number for this player: it takes ${min} opponent shots with him on court and ${min} without, `
        + `counting only seasons at a club with ${SEASON_MIN} of each.` };
    }
    const e = file.players[code];
    if (!e || typeof e.on !== 'number' || typeof e.off !== 'number' || !MEASURES.every(m => measured(e[m.key]))) return null;
    const lines = MEASURES.map(m => line(m, e[m.key]));
    return {
      listed: true,
      sub: 'With him on court against without him. Career, all seasons since 2007-08. Garbage time is always left out.',
      lines,
      outside: lines.some(l => l.unmarked) ? 'A difference outside its luck range is not always marked "Beyond chance": '
        + `among ${file.listed} players about 1 in 20 land outside by luck alone, so only the clearest cases are.` : null,
      based: `Based on ${thousands(e.on)} opponent shots with him on court and ${thousands(e.off)} without.`,
      note: NOTE,
    };
  }

  /* The fold-out: [{head, players: [{code, name}]}] in the file's order (by name), empty lists left out; null without marks. */
  function markedLists(file) {
    if (!fits(file)) return null;
    const lists = [];
    MEASURES.forEach(m => [-1, 1].forEach((side, i) => {
      const players = file.marked[m.key].filter(r => r[2] === side).map(r => ({ code: r[0], name: r[1] }));
      if (players.length) lists.push({ head: m.heads[i], players });
    }));
    return lists.length ? lists : null;
  }

  const core = { model, markedLists };
  if (typeof window !== 'undefined') window.ShotsAllowedCore = core;
  if (typeof module === 'object' && module.exports) module.exports = core;
})();
