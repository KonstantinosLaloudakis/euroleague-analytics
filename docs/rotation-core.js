// Rotation card helpers for Replay (data/rotations/{S}/{gc}.json, written by build_rotations.py).
//   clock(sec, len)   -> {period, label}  period 1-4, then 5+ for OT; label = time REMAINING ("Q2 7:15", "OT1 3:02")
//   ticks(len)        -> [{sec, label}]   period starts: Q1..Q4, then OT1.. when len > 2400
//   groups(file)      -> [{team: 'a'|'b', code, players}] in file order
//   fmtMin(sec)       -> "34:12";  fmtPm(n) -> "+5" | "0" | "\u22123"
//   runText(iv, len)  -> "Q1 10:00 \u2013 Q2 6:45 \u00b7 +4"
(function () {
  const QLEN = 600, OTLEN = 300, REG = 2400;

  function mmss(s) { return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); }

  function periodOf(sec) {
    if (sec < REG) { const p = Math.floor(sec / QLEN) + 1; return { period: p, start: (p - 1) * QLEN, plen: QLEN }; }
    const k = Math.floor((sec - REG) / OTLEN);
    return { period: 5 + k, start: REG + k * OTLEN, plen: OTLEN };
  }
  function periodName(p) { return p <= 4 ? 'Q' + p : 'OT' + (p - 4); }

  function clock(sec, len) {
    const s = Math.max(0, Math.floor(sec));
    const p = periodOf(s);
    return { period: p.period, label: periodName(p.period) + ' ' + mmss(p.plen - (s - p.start)) };
  }

  function ticks(len) {
    const out = [];
    for (let s = 0; s < Math.min(len, REG); s += QLEN) out.push({ sec: s, label: periodName(periodOf(s).period) });
    for (let s = REG; s < len; s += OTLEN) out.push({ sec: s, label: periodName(periodOf(s).period) });
    return out;
  }

  function groups(file) {
    const players = (file && file.players) || [];
    return [
      { team: 'a', code: file.ta, players: players.filter(p => p.t === 'a') },
      { team: 'b', code: file.tb, players: players.filter(p => p.t === 'b') },
    ];
  }

  function fmtMin(sec) { return mmss(Math.round(sec)); }
  function fmtPm(n) { return n > 0 ? '+' + n : n < 0 ? '\u2212' + Math.abs(n) : '0'; }

  // A run that ends on a period boundary ends at 0:00 of the period just played, not at the next period's start.
  function endLabel(sec, len) {
    const s = Math.floor(sec);
    if (s > 0 && (s === REG || (s < REG && s % QLEN === 0) || (s > REG && (s - REG) % OTLEN === 0))) {
      const p = periodOf(s - 1);
      return periodName(p.period) + ' 0:00';
    }
    return clock(s, len).label;
  }

  function runText(iv, len) {
    return clock(iv[0], len).label + ' \u2013 ' + endLabel(iv[1], len) + ' \u00b7 ' + fmtPm(iv[2]);
  }

  const api = { clock, ticks, groups, fmtMin, fmtPm, runText };
  if (typeof window !== 'undefined') window.RotationCore = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
