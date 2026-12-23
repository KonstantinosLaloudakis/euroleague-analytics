/* Clubs: pure helpers (addresses, list rows, wording, story links, chart data). No DOM. Browser global ClubsCore; also exported for Node.
   Data shapes: docs/data/clubs/index.json and {CODE}.json, written by build_clubs.py. */
(function () {
  'use strict';

  const DASH = '\u2013';
  const MINUS = '\u2212';
  const SINCE = 'since 2007-08';   // first season of the data

  /* ── Address ────────────────────────────────────────────────── */

  /* {team, season}: team upper-cased or null; season = start year, null when absent, NaN when given but not a 4-digit year. */
  function parseQuery(search) {
    const p = new URLSearchParams(search);
    const team = (p.get('team') || '').trim().toUpperCase();
    const s = (p.get('season') || '').trim();
    return { team: team || null, season: !s ? null : /^\d{4}$/.test(s) ? +s : NaN };
  }

  function url(team, season) {
    if (!team) return 'clubs.html';
    return 'clubs.html?team=' + encodeURIComponent(team) + (season == null ? '' : '&season=' + season);
  }

  const replayUrl = g => 'replay.html?season=' + g.season + '&game=' + encodeURIComponent(g.gamecode);

  /* ── Small formats ──────────────────────────────────────────── */

  const season = s => s + '-' + String(s + 1).slice(-2);
  const span = (f, l) => (f === l ? season(f) : season(f) + ' to ' + season(l));
  const count = (n, one, many) => n + ' ' + (n === 1 ? one : many || one + 's');
  const wl = (w, l) => w + DASH + l;
  const pctTxt = x => (x == null ? DASH : (x * 100).toFixed(1) + '%');

  /* +3.9, −4.1, 0.0: a rounded zero never carries a sign. */
  function signed(x) {
    if (x == null) return DASH;
    const s = Math.abs(x).toFixed(1);
    return (Number(s) === 0 ? '' : x > 0 ? '+' : MINUS) + s;
  }

  function ordinal(n) {
    const v = n % 100;
    return n + ((v >= 11 && v <= 13) ? 'th' : ({ 1: 'st', 2: 'nd', 3: 'rd' }[n % 10] || 'th'));
  }

  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  function date(iso) {
    const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || '');
    return m ? +m[3] + ' ' + MONTHS[m[2] - 1] + ' ' + m[1] : '';
  }

  /* ── List ───────────────────────────────────────────────────── */

  const DEFAULT_SORT = { col: 'titles', dir: 'desc' };   // = the order of the file: titles, finals, Final Fours, wins

  function listRows(clubs, names) {
    return clubs.map(c => ({
      code: c.c, name: names[c.c] || c.c, first: c.f, last: c.l, seasons: c.n, gp: c.gp, w: c.w, l: c.l_, pct: c.gp ? c.w / c.gp : null,
      ff: c.ff, finals: c.fi, titles: c.ti, earlier: c.et, active: c.a,
    }));
  }

  const filterRows = (rows, activeOnly) => rows.filter(r => !activeOnly || r.active);

  /* Ties keep the order of the file. */
  function sortRows(rows, col, dir) {
    const sign = dir === 'asc' ? 1 : -1;
    return rows.slice().sort((a, b) => {
      const x = a[col], y = b[col];
      if (x == null || y == null) return (x == null) - (y == null);
      return sign * (typeof x === 'string' ? x.localeCompare(y) : x - y);
    });
  }

  /* ── Wording ────────────────────────────────────────────────── */

  /* Best first, then the three that are not a stage. */
  const FINISH = {
    title: 'Champions', final: 'Lost the final', ff: 'Final Four', po: 'Playoffs', pi: 'Play-in', ts: 'Top 16', rs: 'Regular season',
    stopped: 'Season stopped', expelled: 'Expelled, results annulled', playing: 'In progress',
  };

  /* `reached` = the stage so far, for a season still being played. */
  function finishText(finish, reached) {
    if (finish === 'playing' && reached && reached !== 'rs' && FINISH[reached]) return FINISH[reached] + ', in progress';
    return FINISH[finish] || finish;
  }

  const headline = t => [count(t.seasons, 'season'), count(t.gp, 'game')].concat(t.titles ? count(t.titles, 'title') : []).join(' \u00b7 ') + ' ' + SINCE;

  const joinAnd = list => (list.length < 2 ? list.join('') : list.slice(0, -1).join(', ') + ' and ' + list[list.length - 1]);

  /* list = [{year, note}], titles = how many since 2007-08 ("Also" only when there is one). */
  function earlierText(list, titles) {
    if (!list || !list.length) return '';
    return (titles === 0 ? 'Champions in ' : 'Also champions in ')
      + joinAnd(list.map(e => e.year + (e.note ? ' (' + e.note + ')' : ''))) + ' (before our data starts)';
  }

  const NUMBERS = ['no', 'one', 'two', 'three', 'four', 'five'];
  function penaltyText(row, name) {
    if (!row.penalty) return '';
    return 'The league later took ' + (NUMBERS[row.penalty] || row.penalty) + (row.penalty === 1 ? ' win' : ' wins') + ' off ' + name
      + ' for breaching its financial rules: officially ' + wl(row.w - row.penalty, row.l) + '.';
  }

  /* Place in the regular season; the group only when there were groups (a single letter). */
  function placeText(row) {
    if (row.place == null) return DASH;
    return ordinal(row.place) + (/^[A-Z]$/.test(row.group || '') ? ', group ' + row.group : '');
  }

  const rankText = row => (row.rank == null ? '' : (row.rank === 1 ? 'best' : ordinal(row.rank)) + ' of ' + row.teams);

  /* The coach with the most games of a season, and how many others there were ('' when none). */
  function coachSplit(coaches) {
    return {
      coach: coaches.reduce((a, b) => (b.gp > a.gp ? b : a)),
      more: coaches.length > 1 ? 'and ' + (coaches.length - 1) + '\u00a0more' : '',
    };
  }

  function mainCoach(coaches) {
    const { coach, more } = coachSplit(coaches);
    return (coach.name || 'Unknown') + (more && ' ' + more);
  }

  /* ── Story ──────────────────────────────────────────────────── */

  /* Fills {t:CODE} club, {p:code} player, {c:code} coach and {s:2012} season with links; everything else is escaped.
     deps: self (this club's code, never linked), escape, teamName(code), playerLink(code) -> ready HTML, coachName(code). */
  function storyHtml(text, deps) {
    const esc = deps.escape;
    const a = (href, label) => '<a href="' + esc(href) + '">' + esc(label) + '</a>';
    const fill = {
      t: id => {
        const name = deps.teamName(id);
        return name && id !== deps.self ? a(url(id), name) : esc(name || id);
      },
      p: id => deps.playerLink(id) || esc(id),
      c: id => {
        const name = deps.coachName(id);
        return name ? a('coaches.html?code=' + encodeURIComponent(id), name) : esc(id);
      },
      s: id => (/^\d{4}$/.test(id) ? a(url(deps.self, +id), season(+id)) : esc(id)),
    };
    return text.split(/(\{[tpcs]:[^}]*\})/).map(part => {
      const m = /^\{([tpcs]):([^}]*)\}$/.exec(part);
      return m ? fill[m[1]](m[2]) : esc(part);
    }).join('');
  }

  /* ── Chart ──────────────────────────────────────────────────── */

  const MIN_CHART = 3;

  /* Shape that marks a finish in the chart, the story, the cards and the table; null = not marked. */
  const MARKS = { title: 'star', final: 'diamond', ff: 'dot', po: 'ring', stopped: 'dash', expelled: 'cross' };
  const mark = finish => MARKS[finish] || null;

  /* Round values from at or below the lowest rating to at or above the highest, zero included. */
  function ticks(values) {
    const lo = Math.min(0, ...values), hi = Math.max(0, ...values);
    const step = [1, 2, 5, 10, 20].find(s => Math.ceil(hi / s) - Math.floor(lo / s) <= 6) || 50;
    const out = [];
    for (let v = Math.floor(lo / step); v <= Math.max(Math.ceil(hi / step), Math.floor(lo / step) + 1); v++) out.push(v * step);
    return out;
  }

  /* One bar per season from the first to the last, oldest first; a season the club missed has row, rating and finish null.
     null when there are too few seasons for a chart. */
  function chart(seasons) {
    if (seasons.length < MIN_CHART) return null;
    const by = new Map(seasons.map(r => [r.season, r]));
    const years = [...by.keys()];
    const bars = [];
    for (let s = Math.min(...years); s <= Math.max(...years); s++) {
      const row = by.get(s) || null;
      bars.push({ season: s, rating: row ? row.rating : null, finish: row ? row.finish : null, row });
    }
    return { bars, ticks: ticks(bars.map(b => b.rating).filter(r => r != null)) };
  }

  /* ── Sections of the club page ──────────────────────────────── */

  const STAGES = ['title', 'final', 'ff', 'po', 'pi', 'ts', 'rs'];

  function bestFinish(seasons) {
    const done = seasons.filter(r => r.finish !== 'playing').map(r => r.reached);
    return STAGES.find(s => done.includes(s)) || null;
  }

  function tiles(club) {
    const t = club.totals, out = [];
    out.push({ value: wl(t.w, t.l), label: 'Wins' + DASH + 'losses', small: t.gp ? pctTxt(t.w / t.gp) + ' won' : '' });
    if (t.po[0] + t.po[1]) out.push({ value: wl(t.po[0], t.po[1]), label: 'Playoffs W' + DASH + 'L', small: t.ff ? 'Final Four included' : '' });
    if (t.ff) {
      out.push({ value: t.ff, label: t.ff === 1 ? 'Final Four' : 'Final Fours', small: '' },
        { value: t.finals, label: t.finals === 1 ? 'Final' : 'Finals', small: '' },
        { value: t.titles, label: t.titles === 1 ? 'Title' : 'Titles', small: SINCE });
    } else {
      const best = bestFinish(club.seasons);
      if (best) out.push({ value: finishText(best), label: 'Best finish', small: '', words: true });
    }
    return out;
  }

  function bestRows(club) {
    return club.best.map(s => club.seasons.find(r => r.season === s)).filter(Boolean);
  }

  const LEADERS = [['gp', 'Games'], ['pts', 'Points'], ['reb', 'Rebounds'], ['ast', 'Assists'], ['pir', 'PIR']];

  /* `now`: played for this club in the season being played. */
  function leaderRows(club, key, index) {
    const here = index.current.includes(club.code);
    return club.leaders[key].map(p => Object.assign({}, p, { now: here && p.l === index.season }));
  }

  const MIN_RUN = 3;
  const TEAM_RECORDS = [   // the last one: is the value only part of the score, so that the page prints the score too?
    ['biggest_win', 'Biggest win', g => wl(g.score[0], g.score[1]), false],
    ['biggest_loss', 'Biggest loss', g => wl(g.score[0], g.score[1]), false],
    ['most_points', 'Most points', g => String(g.score[0]), true],
    ['fewest_allowed', 'Fewest points allowed', g => String(g.score[1]), true],
  ];
  const PLAYER_RECORDS = [['pts', 'Points'], ['reb', 'Rebounds'], ['ast', 'Assists'], ['fg3m', 'Three-pointers'], ['pir', 'PIR']];

  /* score = [club, opponent]. Final Four games have only a listed home side, so nothing here says home or away. */
  function recordRows(rec) {
    const run = (r, label) => (r && r.n >= MIN_RUN
      ? [{ label, value: r.n + ' games', detail: date(r.from.date) + ' to ' + date(r.to.date) }] : []);
    return {
      team: TEAM_RECORDS.filter(([k]) => rec[k]).map(([k, label, value, showScore]) => ({ label, value: value(rec[k]), showScore, game: rec[k] })),
      runs: run(rec.win_run, 'Longest winning run').concat(run(rec.loss_run, 'Longest losing run')),
      players: PLAYER_RECORDS.filter(([k]) => rec.players[k])
        .map(([k, label]) => ({ label, value: rec.players[k].v, code: rec.players[k].code, name: rec.players[k].name, game: rec.players[k] })),
    };
  }

  const api = {
    SINCE, DEFAULT_SORT, LEADERS, parseQuery, url, replayUrl, season, span, count, wl, pctTxt, signed, ordinal, date, listRows, filterRows, sortRows,
    finishText, headline, earlierText, penaltyText, placeText, rankText, coachSplit, mainCoach, storyHtml, mark, chart, bestFinish, tiles, bestRows,
    leaderRows, recordRows,
  };
  if (typeof window !== 'undefined') window.ClubsCore = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
