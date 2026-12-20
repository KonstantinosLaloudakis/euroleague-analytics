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
  function coachRows(rows, leagueAll, priorK, noPriorK) {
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

  const api = { BUCKETS, NOT_RECORDED, verdict, sentence, coachRows, sortRows, filterRows };
  if (typeof window !== 'undefined') window.TimeoutsCore = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
