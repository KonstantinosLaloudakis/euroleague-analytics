/* Timeouts: pure helpers (verdict sums, sentence, coach rows, sort, filter). No DOM. Browser global TimeoutsCore; also exported for Node. */
(function () {
  'use strict';

  const BUCKETS = ['8-9', '10-11', '12-13', '14+'];
  const NOT_RECORDED = 'Coach not recorded';

  function cell(arr) {
    const n = arr ? arr[0] : 0;
    return { n, stop: n ? arr[1] / n : null, net: n ? arr[2] / n : null };
  }

  function sumCells(league, side) {
    const t = [0, 0, 0];
    BUCKETS.forEach(k => {
      const a = league[k] && league[k][side];
      if (a) for (let i = 0; i < 3; i++) t[i] += a[i];
    });
    return cell(t);
  }

  function verdict(league) {
    league = league || {};
    return {
      buckets: BUCKETS.map(key => ({
        key,
        to: cell(league[key] && league[key].to),
        no: cell(league[key] && league[key].no),
      })),
      all: { to: sumCells(league, 'to'), no: sumCells(league, 'no') },
    };
  }

  const pct = x => (x * 100).toFixed(1) + '%';

  function sentence(all) {
    if (!all.to.n || !all.no.n) return 'Not enough runs yet to compare timeouts with no timeout.';
    return 'After an opponent run of 8+, teams that called timeout scored next ' + pct(all.to.stop)
      + ' of the time; teams that didn\u2019t, ' + pct(all.no.stop) + '.';
  }

  /* Timeout edge: net points after each of the row's timeouts minus what the same coach's team got without one
     at the same run size (its own no-timeout mean per bucket, shrunk toward the league's all-seasons mean with
     weight noPriorK), per timeout, shrunk toward zero by n / (n + priorK). */
  function coachRows(rows, leagueAll, priorK, noPriorK, ato) {
    const k0 = noPriorK || 0;
    const noMean = BUCKETS.map(k => {
      const a = leagueAll[k] && leagueAll[k].no;
      return a && a[0] ? a[2] / a[0] : 0;
    });
    return rows.map(r => {
      const n = r.to_n.reduce((s, x) => s + x, 0);
      const own = r.no_b || BUCKETS.map(() => [0, 0, 0]);
      const expected = r.to_n.reduce((s, x, i) => {
        const b = own[i] || [0, 0, 0];
        const den = b[0] + k0;
        return s + x * (den ? (b[2] + k0 * noMean[i]) / den : noMean[i]);
      }, 0);
      const an = r.ato_n || 0;
      let atoEdge = null;
      if (an && ato) {
        const dn = r.dead_n || 0;
        const ownDead = ((r.dead_pts || 0) + ato.deadPrior * ato.leagueDeadPpp) / (dn + ato.deadPrior);
        atoEdge = ((r.ato_pts - an * ownDead) / an) * (an / (an + ato.atoPriorK));
      }
      return {
        key: r.coach || null,
        name: r.coach ? (r.name || r.coach) : NOT_RECORDED,
        teams: r.teams || (r.team ? [r.team] : []),
        games: r.games,
        runs: r.runs,
        calledPct: r.runs ? r.runs_to / r.runs : null,
        trigger: r.runs_to ? r.trig_sum / r.runs_to : null,
        stopPct: n ? r.to_stop / n : null,
        edge: n ? ((r.to_net - expected) / n) * (n / (n + priorK)) : null,
        n,
        atoN: an,
        atoPpp: an ? r.ato_pts / an : null,
        atoEdge,
      };
    });
  }

  function sortRows(rows, col, dir) {
    const sign = dir === 'asc' ? 1 : -1;
    return rows.slice().sort((a, b) => {
      const x = a[col], y = b[col];
      if (x == null && y == null) return 0;
      if (x == null) return 1;
      if (y == null) return -1;
      if (typeof x === 'string') return sign * x.localeCompare(y);
      return sign * (x - y);
    });
  }

  function filterRows(rows, minRuns, showAll) {
    return showAll ? rows.slice() : rows.filter(r => r.runs >= minRuns);
  }

  const ppp = a => ({ n: a ? a[0] : 0, ppp: a && a[0] ? a[1] / a[0] : null });
  const f2 = x => x.toFixed(2);

  function atoSummary(ato) {
    ato = ato || {};
    return { ato: ppp(ato.ato), dead: ppp(ato.dead), live: ppp(ato.live) };
  }

  function atoSentence(sum) {
    if (!sum.ato.n || !sum.dead.n) return 'Not enough after-timeout plays yet to compare with other dead-ball possessions.';
    return 'After its own timeout a team scored ' + f2(sum.ato.ppp) + ' points per possession; on other dead-ball possessions, '
      + f2(sum.dead.ppp) + '.';
  }

  function iceCell(a) {
    const n = a ? a[0] : 0;
    if (!n) return { n: 0, pct: null, exp: null, gap: null };
    return { n, pct: a[1] / n, exp: a[2] / n, gap: (a[1] - a[2]) / n * 100 };
  }

  function iceSummary(ice) {
    ice = ice || {};
    const g = k => ({ iced: iceCell(ice[k] && ice[k].iced), not: iceCell(ice[k] && ice[k].not) });
    return { all: g('all'), late: g('late') };
  }

  const gapTxt = x => {
    const r = Math.round(Math.abs(x) * 10) / 10;
    return (r === 0 ? '' : x > 0 ? '+' : '\u2212') + r.toFixed(1);
  };

  function iceSentence(sum) {
    const i = sum.all.iced, o = sum.all.not;
    if (!i.n || !o.n) return 'Not enough iced free throws yet to compare.';
    return 'Shooters who had a timeout called just before made ' + pct(i.pct) + ' of their first free throw, against ' + pct(i.exp)
      + ' expected from their own record (' + gapTxt(i.gap) + ' points); with no timeout, ' + pct(o.pct) + ' against ' + pct(o.exp)
      + ' (' + gapTxt(o.gap) + ').';
  }

  const api = { atoSummary, atoSentence, iceSummary, iceSentence, gapTxt, BUCKETS, NOT_RECORDED, verdict, sentence, coachRows, sortRows, filterRows };
  if (typeof window !== 'undefined') window.TimeoutsCore = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
