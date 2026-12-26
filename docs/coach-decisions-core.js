/* "Coaching decisions" on the Coaches page: the models and sentences of data/coach_decisions.json
   (build_coach_decisions.py). No DOM here; coaches.js draws it. One browser global, CoachDecisionsCore; in Node the same
   object is module.exports. */
(function () {
  'use strict';

  const EXTREMES = 5;       // most and least often: this many each
  const ONE_LIST = 10;      // this many or fewer are one list
  const Z = 1.96;
  const TREND = 0.1;        // fouling: said from this change of the share

  const fits = f => !!(f && f.early && f.two && f.three && f.coaches && f.min > 0);
  const pct = x => Math.round(100 * x) + '%';
  const season = s => s + '-' + String(s + 1).slice(-2);
  const cases = n => n.toLocaleString('en-US') + (n === 1 ? ' case' : ' cases');

  /* '+0.3', '\u22120.3', '0.0': a minus sign, and no sign on zero (also on one that rounds to it). */
  function signed(v) {
    const size = Math.abs(v).toFixed(1);
    return +size === 0 ? size : (v > 0 ? '+' : '\u2212') + size;
  }

  function restSentence(e) {
    if (e.diff == null || e.pm == null) return null;
    const lead = 'From a minute after the foul to half-time, ';
    const clear = Math.abs(e.diff) > e.pm;
    const body = clear
      ? lead + 'teams did ' + (e.diff > 0 ? 'better' : 'worse') + ' when they took him off, by ' + Math.abs(e.diff).toFixed(1)
        + ' points (give or take ' + e.pm.toFixed(1) + ').'
      : 'We can\u2019t see that it does. ' + lead + 'teams did about the same either way (' + signed(e.diff) + ' points, give or take ' + e.pm.toFixed(1) + ').';
    const out = e.rested.out == null || e.stayed.out == null ? ''
      : ' ' + pct(e.rested.out) + ' of those taken off and ' + pct(e.stayed.out) + ' of the others ended up fouling out.';
    return body + ' Coaches choose whom to take off, so this is not proof.' + out;
  }

  function twoSentence(t) {
    if (t.gain == null || t.pm == null) return null;
    const range = ' (give or take ' + t.pm.toFixed(1) + ')';
    const worth = Math.abs(t.gain) > t.pm
      ? 'was worth about ' + Math.abs(t.gain).toFixed(1) + ' points ' + (t.gain > 0 ? 'more' : 'less') + ' than waiting' + range
      : 'was worth about the same as waiting (' + signed(t.gain) + ' points, give or take ' + t.pm.toFixed(1) + ')';
    return 'Shoot early enough near the end of a quarter and you usually get the ball back. From 32 to 43 seconds left, going early (with 28 or more to go) '
      + worth + '. Teams did it ' + pct(t.early) + ' of the time.';
  }

  function twoNote(t) {
    const often = t.per == null ? '' : ' The chance comes about ' + (Math.round(t.per) === 1 ? 'once' : Math.round(t.per) + ' times') + ' a game for each team.';
    return 'Quick shots are often good looks, so the same comparison in ordinary minutes is taken off first. Quarters one to three.' + often;
  }

  /* Whether fouling and not fouling differ by more than 1.96 standard errors. */
  function threeVerdict(t) {
    const [n1, w1] = t.foul, [n2, w2] = t.none;
    const few = 'There are too few cases to tell the two apart.';
    if (!n1 || !n2) return few;
    const p = w1 / n1, q = w2 / n2;
    if (Math.abs(p - q) <= Z * Math.sqrt(p * (1 - p) / n1 + q * (1 - q) / n2)) return few;
    return 'Teams won more often when they ' + (p > q ? 'fouled.' : 'did not foul.');
  }

  function trend(years) {
    if (years.length < 2) return '';
    const [a, b] = [years[0], years[years.length - 1]];
    if (Math.round(100 * Math.abs(b[3] - a[3])) < 100 * TREND) return '';
    return ' Teams foul ' + (b[3] < a[3] ? 'less' : 'more') + ' than before: ' + pct(a[3]) + ' of the time in ' + a[0] + '\u2013'
      + String(a[1] + 1).slice(-2) + ', ' + pct(b[3]) + ' since ' + season(b[0]) + '.';
  }

  /* Everything written on the list card; a part without numbers is null. */
  function sentences(file) {
    if (!fits(file)) return null;
    const e = file.early, t = file.three;
    const tile = ([n, won], label) => ({ value: n ? pct(won / n) : '\u2013', label, small: cases(n) });
    const any = t.foul[0] + t.none[0] > 0;
    return {
      lead: 'Every season since ' + season(file.from) + ', when the play-by-play clock starts to show seconds.',
      early: e.share == null || e.one == null ? null
        : 'When a starter picks up a second foul in the first quarter, coaches take him off within a minute ' + pct(e.share)
          + ' of the time. After a first foul it is ' + pct(e.one) + '.',
      rest: restSentence(e),
      note: 'Coaches with ' + file.min + ' or more cases. Beyond chance: further from the league, in the seasons that coach worked, than luck usually gives. It is a habit, not a grade.',
      two: twoSentence(file.two),
      twoNote: twoNote(file.two),
      tiles: any ? [tile(t.foul, 'Won after fouling'), tile(t.none, 'Won without fouling')] : null,
      three: any ? 'With 4 to 24 seconds left and the other team on the ball. ' + threeVerdict(t) + trend(t.years) : null,
    };
  }

  const own = (file, code) => (Object.prototype.hasOwnProperty.call(file.coaches, code) ? file.coaches[code] : null);

  /* The coaches of the card: {groups: [{title, rows}], more: the button's words or null, league: share of all cases}.
     `rows` = the page's coaches ({code, name, active}); options {all, currentOnly}. */
  function list(file, rows, options) {
    if (!fits(file)) return null;
    const listed = [];
    for (const r of rows) {
      const c = own(file, r.code);
      if (!c || c.n < file.min || (options.currentOnly && !r.active)) continue;
      listed.push({ code: r.code, name: r.name, share: c.k / c.n, n: c.n, pct: pct(c.k / c.n), cases: cases(c.n), beyond: !!c.beyond });
    }
    const order = sign => (a, b) => sign * (b.share - a.share) || b.n - a.n || a.name.localeCompare(b.name);
    listed.sort(order(1));
    const short = listed.length <= ONE_LIST;
    let groups;
    if (!listed.length) groups = [];
    else if (short || options.all) groups = [{ title: null, rows: listed }];
    else {
      groups = [
        { title: 'Take the starter off most often', rows: listed.slice(0, EXTREMES) },
        { title: 'Take the starter off least often', rows: listed.slice().sort(order(-1)).slice(0, EXTREMES) },
      ];
    }
    const more = short ? null : options.all ? 'Show the most and least only' : 'Show all ' + listed.length + ' coaches';
    return { groups, more, league: file.early.share };
  }

  /* One coach's card: a tile from `min` cases, a line under it, null without a case. */
  function coach(file, code) {
    if (!fits(file)) return null;
    const c = own(file, code);
    if (!c || !c.n) return null;
    if (c.n < file.min) {
      return { line: 'Took the starter off within a minute ' + c.k + ' of ' + c.n + (c.n === 1 ? ' time' : ' times')
        + ' after a second foul in the first quarter. A percentage is shown from ' + file.min + ' cases.' };
    }
    return {
      value: pct(c.k / c.n), label: 'Starter taken off', small: cases(c.n) + ', league ' + pct(c.lg) + ' in the same seasons', beyond: !!c.beyond,
      note: 'Within a minute of a second foul in the first quarter. A habit, not a grade.',
    };
  }

  const core = { sentences, list, coach };
  if (typeof window !== 'undefined') window.CoachDecisionsCore = core;
  if (typeof module === 'object' && module.exports) module.exports = core;
})();
