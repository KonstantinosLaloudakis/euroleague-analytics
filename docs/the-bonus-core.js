/* The Bonus: the rows and pictures of docs/data/team_fouls (build_team_fouls.py). No DOM, and no finding worked out.
   Browser global BonusCore, after constants.js, clubs-core.js and share-card.js; also exported for Node. */
(function () {
  'use strict';

  const node = typeof module !== 'undefined' && module.exports;
  const K = node ? require('./constants.js') : { TEAM_NAMES, seasonLabel };
  const C = node ? require('./clubs-core.js') : window.ClubsCore;

  const DASH = '–';
  const ORDINALS = ['1st', '2nd', '3rd', '4th', '5th', '6th'];
  const STEP = 0.05;            // the scale of the points an attack starts and ends on a multiple of this
  const PICTURE_ROWS = 26;      // coaches that fit a picture: two columns of 13

  const signed = C.signed;   // one decimal
  const hundredths = v => {
    const s = Math.abs(v).toFixed(2);
    return (Number(s) === 0 ? '' : v > 0 ? '+' : '−') + s;
  };
  /* A balance and how far luck could have moved it. */
  const rangeText = (v, e) => (v === null ? DASH : signed(v) + (e === null ? '' : ' ±' + e.toFixed(1)));
  /* A balance as points a game, at the league's average worth of an attack at the limit. */
  const aboutPoints = (net, limit) => signed(net * limit.v);

  /* Where a figure and its range lie on a scale, 0 to 1. */
  function place(v, e, min, max) {
    const at = x => Math.min(1, Math.max(0, (x - min) / (max - min)));
    return { dot: at(v), from: at(v - e), to: at(v + e), zero: at(0) };
  }

  /* ── The fifth foul ── */

  const priceRows = data => data.fts.map(f => ({ k: f.k, label: f.k > ORDINALS.length ? '7th or later' : ORDINALS[f.k - 1] + ' foul',
    share: f.share / 100, text: Math.round(f.share) + '%', fifth: f.k === 5, bonus: f.k >= 5 }));

  /* ── Points an attack ── */

  function valueScale(data) {
    const low = Math.min(...data.value.map(v => v.pts - v.e)), high = Math.max(...data.value.map(v => v.pts + v.e));
    const step = data.steps.find(s => s.a === 3 && s.b === 4);
    return { min: Math.floor(low / STEP) * STEP, max: Math.ceil(high / STEP) * STEP, step: step ? hundredths(step.v) : null };
  }

  function valueRows(data) {
    const { min, max } = valueScale(data);
    return data.value.map((v, i) => Object.assign({ k: v.k, marked: v.k === 4,
      label: i === data.value.length - 1 ? v.k + ' or more' : v.k + (v.k === 1 ? ' foul' : ' fouls'),
      text: v.pts.toFixed(2) }, place(v.pts, v.e, min, max)));
  }

  /* ── What it is worth, in points a game ── */

  function sizeRows(data) {
    const { line, spread, limit } = data;
    const rows = [['Free throws made after these fouls', line, line.toFixed(1)],
      ['Points gained, high end', spread.hi * limit.v, aboutPoints(spread.hi, limit)],
      ['Points lost, low end', spread.lo * limit.v, aboutPoints(spread.lo, limit)]];
    const most = Math.max(...rows.map(([, v]) => Math.abs(v))) || 1;
    return rows.map(([label, v, text]) => ({ label, v, text, share: Math.abs(v) / most }));
  }

  /* ── Coaches ── */

  /* The middle of the scale is the league's average; this is what each end is. */
  const coachScale = data => Math.ceil(Math.max(1, ...data.coaches.map(c =>
    Math.max(Math.abs(c.v) + c.e, ...c.clubs.map(x => Math.abs(x.v))))));

  /* In the file's order, which is by family name. */
  function coachRows(data) {
    const most = coachScale(data);
    return data.coaches.map(c => Object.assign({ key: c.k, name: c.name, n: c.n, text: rangeText(c.v, c.e),
      clubs: c.clubs.map(x => ({ c: x.c, n: x.n, text: signed(x.v), at: place(x.v, 0, -most, most).dot })) },
    place(c.v, c.e, -most, most)));
  }

  /* ── A season's teams ── */

  const teamRows = (file, limit, names) => Object.entries(file.teams)
    .map(([code, t]) => ({ code, g: t.g, fouls: t.fouls.toFixed(1), d: t.d.toFixed(1), e: t.e.toFixed(1), net: t.net,
      balance: signed(t.net), range: t.ci === null ? DASH : '±' + t.ci.toFixed(1), about: aboutPoints(t.net, limit),
      beyond: !!t.beyond }))
    .sort((a, b) => b.net - a.net || (names[a.code] || a.code).localeCompare(names[b.code] || b.code));

  /* ── Pictures ── */

  /* The coaches that fit: all of them, else those with more clubs, with the words that say so. */
  function fitted(coaches) {
    let shown = coaches, clubs = 2;
    while (shown.length > PICTURE_ROWS) {
      clubs += 1;
      shown = coaches.filter(c => c.clubs.length >= clubs);
    }
    return { shown, lead: clubs > 2 ? 'Coaches with ' + clubs + ' clubs or more.' : '' };
  }

  /* The picture of each finding (share-card.js), by its key. */
  function cards(data) {
    const share = node ? require('./share-card.js') : window.ShareCard;
    return share.findingCards('The Bonus', data.parts, [
      ['price', false, () => {
        const rows = priceRows(data).map(r => Object.assign({ gain: r.bonus }, r));
        return { groups: [{ label: 'Fouls 1 to 4 of a quarter', rows: rows.filter(r => !r.bonus) },
          { label: 'From the fifth: the limit is passed', rows: rows.filter(r => r.bonus) }] };
      }],
      ['value', false, () => {
        const rows = valueRows(data).map(r => Object.assign({}, r, { zero: 0 })), { min, max, step } = valueScale(data);
        return { groups: [
          { label: 'Under the limit (scale from ' + min.toFixed(2) + ' to ' + max.toFixed(2) + ')', rows: rows.filter(r => r.k < 4) },
          { label: 'At the limit' + (step ? ': ' + step + ' from three fouls to four' : ''), rows: rows.filter(r => r.k >= 4) }] };
      }],
      ['size', false, () => ({ groups: [{ label: 'Points a team a game', rows: sizeRows(data) }] })],
      ['habit', false, () => {
        const { shown, lead } = fitted(data.coaches);
        return { lead, groups: [{ label: 'Left of the line: fewer than the league. Right: more.',
          rows: coachRows(Object.assign({}, data, { coaches: shown })).map(r => Object.assign({ label: r.name }, r)) }] };
      }],
    ]);
  }

  const api = { priceRows, valueScale, valueRows, sizeRows, coachScale, coachRows, teamRows, rangeText, aboutPoints, cards };
  if (typeof window !== 'undefined') window.BonusCore = api;
  if (node) module.exports = api;
})();
