/* Clubs: pure helpers (addresses, list rows, wording, story links, chart data). No DOM. Browser global ClubsCore; also exported for Node.
   Data shapes: docs/data/clubs/index.json, {CODE}.json and {CODE}/{S}.json, written by build_clubs.py; lineups/{S}.json by calculate_lineups.py. */
(function () {
  'use strict';

  const DASH = '\u2013';
  const MINUS = '\u2212';
  const K = typeof module !== 'undefined' && module.exports ? require('./constants.js')
    : { FIRST_BOX_SEASON, FIRST_PBP_SEASON, SERIES_FINAL, SERIES_FINAL_FINISH, SUPRO, seasonId, isSupro, SIENA_NOTE, isFiba, FIBA_MARK };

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
  /* The season cell of a row: the competition in words where the table is wide, "S" where it is narrow, and FIBA's mark on
     FIBA's seasons. Ready HTML. */
  // FIBA's mark goes below the year (beside it, it pushes the table's last column out), in one span as the link is a flex box
  const seasonCellText = row => (K.isFiba(row.season) ? '<span>' + season(row.season) + '<br>' + K.FIBA_MARK + '</span>' : season(row.season))
    + (row.comp ? ' <span class="supro-word cl-wide">' + K.SUPRO.name + '</span><abbr class="supro-mark cl-narrow" title="' + K.SUPRO.name + '">S</abbr>' : '');
  const since = first => 'since ' + season(first ?? K.FIRST_BOX_SEASON);   // `first` = the first season of the data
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

  /* `reached` = the stage so far, for a season still being played. `year` = the season, when the finish is of one season.
     `comp` = the SuproLeague's, whose stage before the quarterfinals was a round of 16, not a Top 16. */
  function finishText(finish, reached, year, comp) {
    if (finish === 'ts' && (comp || (year != null && K.isFiba(year)))) return 'Round of 16';
    if (finish === 'playing' && reached && reached !== 'rs' && FINISH[reached]) return FINISH[reached] + ', in progress';
    // the SuproLeague of that year did have a Final Four
    return (year === K.SERIES_FINAL && !(comp && finish === 'ff') && K.SERIES_FINAL_FINISH[finish]) || FINISH[finish] || finish;
  }

  /* The word for the finish `finish` of all these season rows. Their "ts" is a round of 16, not a Top 16, when every one
     is FIBA's, the SuproLeague's or the 2000-01 EuroLeague's. */
  function stageWord(finish, rows) {
    if (finish === 'ts' && rows.every(r => r.comp || K.isFiba(r.season) || r.season === K.SERIES_FINAL)) return 'Round of 16';
    return finishText(finish, null, onlySeriesFinal(rows) ? K.SERIES_FINAL : null, rows.every(r => r.comp) ? K.SUPRO.comp : undefined);
  }

  /* The season a coach of a club file reached the best finish in, when its words are that season's (clubs.coaches_at). */
  const coachFinishSeason = coach => coach.finish_season || null;

  /* Are these rows all of the season with a final series? Then a word for them is that season's. */
  const onlySeriesFinal = rows => rows.length > 0 && rows.every(r => r.season === K.SERIES_FINAL && !r.comp);
  const FOUR = ['ff', 'final', 'title'];   // reached the last four

  const headline = (t, first) => [count(t.seasons, 'season'), count(t.gp, 'game')].concat(t.titles ? count(t.titles, 'title') : []).join(' \u00b7 ')
    + ' ' + since(first);

  const joinAnd = list => (list.length < 2 ? list.join('') : list.slice(0, -1).join(', ') + ' and ' + list[list.length - 1]);

  /* list = [{year, note}], titles = how many the data counts ("Also" only when there is one). A title with a note
     (SuproLeague) is not from before the data, so it stands apart. */
  function earlierText(list, titles, first) {
    if (!list || !list.length) return '';
    const before = list.filter(e => !e.note).map(e => e.year), noted = list.filter(e => e.note).map(e => e.year + ' (' + e.note + ')');
    const parts = [];
    if (before.length) parts.push(joinAnd(before) + ' (before ' + season(first ?? K.FIRST_BOX_SEASON) + ')');
    if (noted.length) parts.push(joinAnd(noted));
    return (titles === 0 ? 'Champions in ' : 'Also champions in ') + parts.join(', and in ');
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

  /* The coaches of a season row. Before the play-by-play many games have no coach: they get an entry of their own (code and
     name null), so that the one known coach does not look like the season's. */
  function coachList(row) {
    if (row.comp || K.isFiba(row.season)) return row.coaches;   // their data names no coaches
    const sum = key => row.coaches.reduce((n, c) => n + c[key], 0);
    const gp = row.gp - sum('gp');
    if (!(row.season < K.FIRST_PBP_SEASON && gp > 0)) return row.coaches;
    return row.coaches.concat({ code: null, name: null, gp, w: row.w - sum('w') });
  }

  /* The coach with the most games of a season, and what else there was ('' when nothing). */
  function coachSplit(coaches) {
    const coach = coaches.reduce((a, b) => (b.gp > a.gp ? b : a));
    const others = coaches.filter(c => c !== coach);
    const unknown = others.find(c => c.code === null), named = others.length - (unknown ? 1 : 0);
    return {
      coach,
      more: [named ? 'and ' + named + '\u00a0more' : '', unknown ? '(' + count(unknown.gp, 'game') + ' unknown)' : ''].filter(Boolean).join(' '),
    };
  }

  function mainCoach(coaches) {
    const { coach, more } = coachSplit(coaches);
    return (coach.name || 'Unknown') + (more && ' ' + more);
  }

  /* '' unless the coaches have fewer games than the club. A coach is unknown when the league names nobody, or the same person for
     both teams (coaches.py), so the text does not say why. */
  function uncoachedText(gp, coaches) {
    const missing = gp - coaches.reduce((n, c) => n + c.gp, 0);
    if (!(missing > 0)) return '';
    if (!coaches.length) return 'The coach of the club\u2019s games is not known.';
    return 'The coach of ' + missing + ' of the club\u2019s ' + gp + ' games is not known, so the '
      + (coaches.length === 1 ? 'coach\u2019s record has fewer games than' : 'coaches\u2019 records add up to less than') + ' the club\u2019s.';
  }

  /* ── Story ──────────────────────────────────────────────────── */

  /* Fills {t:CODE} club, {p:code} player, {c:code} coach and {s:2012} season with links; everything else is escaped.
     deps: self (this club's code, never linked), escape, teamName(code), teamUrl(code) -> address or null (default: the club's page), playerLink(code) -> ready HTML, coachName(code). */
  function storyHtml(text, deps) {
    const esc = deps.escape;
    const a = (href, label) => '<a href="' + esc(href) + '">' + esc(label) + '</a>';
    const fill = {
      t: id => {
        const name = deps.teamName(id);
        const href = name && id !== deps.self ? (deps.teamUrl ? deps.teamUrl(id) : url(id)) : null;
        return href ? a(href, name) : esc(name || id);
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

  function tiles(club, first) {
    const t = club.totals, out = [];
    const four = !onlySeriesFinal(club.seasons.filter(r => FOUR.includes(r.reached)));
    out.push({ value: wl(t.w, t.l), label: 'Wins' + DASH + 'losses', small: t.gp ? pctTxt(t.w / t.gp) + ' won' : '' });
    if (t.po[0] + t.po[1]) out.push({ value: wl(t.po[0], t.po[1]), label: 'Playoffs W' + DASH + 'L', small: t.ff && four ? 'Final Four included' : '' });
    if (t.ff) {
      out.push({ value: t.ff, label: t.ff === 1 ? 'Final Four' : 'Final Fours', small: '' },
        { value: t.finals, label: t.finals === 1 ? 'Final' : 'Finals', small: '' },
        { value: t.titles, label: t.titles === 1 ? 'Title' : 'Titles', small: since(first) });
    } else {
      const best = bestFinish(club.seasons);
      if (best) out.push({ value: stageWord(best, club.seasons.filter(r => r.reached === best)), label: 'Best finish', small: '', words: true });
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
    ['fewest_allowed', 'Fewest points allowed', g => String(g.score[1]), true],
  ];
  const PLAYER_RECORDS = [['pts', 'Points'], ['reb', 'Rebounds'], ['ast', 'Assists'], ['fg3m', 'Three-pointers'], ['pir', 'PIR']];
  // `records.team_games` of a club file (team_highs.club_bests); the keys are also the Game Finder's sort keys
  const TEAM_GAMES = [['pts', 'Points'], ['reb', 'Rebounds'], ['ast', 'Assists'], ['fg3m', 'Three-pointers'], ['stl', 'Steals'],
    ['blk', 'Blocks'], ['pir', 'PIR']];

  /* The club's best games of one venue ('all', 'home', 'away'); `more` = how many other games had as many. */
  function teamGameRows(teamGames, venue) {
    const bests = (teamGames && teamGames[venue]) || {};
    return TEAM_GAMES.filter(([k]) => bests[k]).map(([key, label]) => ({ key, label, value: bests[key].v, more: bests[key].n - 1, game: bests[key] }));
  }

  /* The Game Finder's list behind such a row. */
  const finderUrl = (team, key, venue) => 'finder.html?who=team&team=' + encodeURIComponent(team)
    + (venue === 'all' ? '' : '&ha=' + venue) + '&sort=' + key + ':desc';

  /* score = [club, opponent]. Final Four games have only a listed home side, so nothing here says home or away. */
  function recordRows(rec) {
    // A run wholly in the SuproLeague keeps its first game in `from`, so that the page can mark it; a run that only
    // begins or ends there says so.
    const part = r => {
      const [begins, ends] = [r.from, r.to].map(g => K.isSupro(g.season, g.gamecode));
      return begins && ends ? { from: r.from } : begins ? { note: 'begins in the ' + K.SUPRO.name }
        : ends ? { note: 'ends in the ' + K.SUPRO.name } : {};
    };
    const run = (r, label) => (r && r.n >= MIN_RUN
      ? [{ label, value: r.n + ' games', detail: date(r.from.date) + ' to ' + date(r.to.date), ...part(r) }] : []);
    return {
      team: TEAM_RECORDS.filter(([k]) => rec[k]).map(([k, label, value, showScore]) => ({ label, value: value(rec[k]), showScore, game: rec[k] })),
      runs: run(rec.win_run, 'Longest winning run').concat(run(rec.loss_run, 'Longest losing run')),
      players: PLAYER_RECORDS.filter(([k]) => rec.players[k])
        .map(([k, label]) => ({ label, value: rec.players[k].v, code: rec.players[k].code, name: rec.players[k].name, game: rec.players[k] })),
    };
  }

  /* ── Team-season page ───────────────────────────────────────── */

  /* The Final Four is neither home nor away: its record is what is left. */
  function splitText(row) {
    const ff = [row.w - row.home[0] - row.away[0], row.l - row.home[1] - row.away[1]];
    return 'home ' + wl(row.home[0], row.home[1]) + ', away ' + wl(row.away[0], row.away[1]) + (ff[0] + ff[1] ? ', Final Four ' + wl(ff[0], ff[1]) : '');
  }

  function seasonTiles(row) {
    const out = [{ value: wl(row.w, row.l), label: 'Wins' + DASH + 'losses', small: splitText(row) }];
    if (row.place != null) {
      const [place, group] = placeText(row).split(', ');
      out.push({ value: place, label: 'Regular season', small: group || (row.finish === 'playing' ? 'so far' : '') });
    }
    if (row.rating != null) out.push({ value: signed(row.rating), label: 'Rating', small: rankText(row) });
    if (row.po[0] + row.po[1]) {
      out.push({ value: wl(row.po[0], row.po[1]), label: 'Playoffs W' + DASH + 'L', small: FOUR.includes(row.reached) && (row.comp || row.season !== K.SERIES_FINAL) ? 'Final Four included' : '' });
    }
    return out;
  }


  /* What a visitor must know to read the season's record; plain text. */
  function seasonNotes(row, name) {
    const out = [];
    if (row.finish === 'expelled') {
      out.push('The league expelled ' + name + ' during the season and annulled all its results. The numbers on this page are from the games it had played, so they have no league ranks.');
    }
    if (row.finish === 'stopped') out.push('The season was stopped early and never finished: no playoffs and no champion.');
    if (row.penalty) out.push(penaltyText(row, name));
    if (row.comp) out.push('The ' + K.SUPRO.name + '\u2019s statistics have no PIR, starters or coaches.');
    if (K.isFiba(row.season)) out.push('FIBA\u2019s statistics have no PIR, starters or coaches.');
    return out;
  }

  /* [column, heading]; the columns up to PIR except the shares are per game. */
  const ROSTER = [['gp', 'GP'], ['gs', 'GS'], ['min', 'MIN'], ['pts', 'PTS'], ['reb', 'REB'], ['ast', 'AST'], ['stl', 'STL'], ['tov', 'TOV'], ['blk', 'BLK'],
    ['fg2', 'FG2%'], ['fg3', 'FG3%'], ['ft', 'FT%'], ['pir', 'PIR'], ['impact', 'Impact'], ['wins', 'Wins']];
  const PER_GAME = ['min', 'pts', 'reb', 'ast', 'stl', 'tov', 'blk', 'pir'];

  const fixed = x => (x == null ? DASH : x.toFixed(1).replace(/^-(0\.0)$/, '$1').replace('-', MINUS));

  /* Season totals -> texts. `shared`: impact and wins added also cover games for another club. */
  function rosterRows(roster) {
    return roster.map(p => {
      const r = { code: p.code, name: p.name, gp: p.gp, gs: p.gs == null ? DASH : p.gs, shared: p.shared && p.impact != null, impact: signed(p.impact), wins: signed(p.wins) };
      // a figure nobody has stays a dash; `min_gp` = the games whose minutes are known, where not all are
      PER_GAME.forEach(k => {
        // `have` = the games that have the figure, where not all the player's games do
        const games = p.have?.[k] ?? (k === 'min' && p.min_gp != null ? p.min_gp : p.gp);
        r[k] = fixed(games && p[k] != null ? p[k] / games : null);
      });
      ['fg2', 'fg3', 'ft'].forEach(k => { r[k] = fixed(p[k]); });
      return r;
    });
  }

  /* [key, label, percent?, word for rank 1 where first is not best]. The five of each end stand side by side. */
  const OFFENCE = [['ortg', 'Points per 100 possessions'], ['efg', 'Effective shooting', true], ['tov_rate', 'Turnovers', true], ['oreb_rate', 'Offensive rebounds', true],
    ['fta_rate', 'Free throws', true], ['fg3_rate', 'Three-point share', true, 'most']];
  const DEFENCE = [['drtg', 'Points allowed per 100'], ['opp_efg', 'Opponents\u2019 shooting', true], ['opp_tov_rate', 'Turnovers forced', true], ['dreb_rate', 'Defensive rebounds', true],
    ['opp_fta_rate', 'Free throws allowed', true], ['pace', 'Pace', false, 'fastest']];

  function statRows(stats) {
    const rows = list => list.map(([key, label, share, first]) => {
      const s = stats[key];
      return { key, label, value: fixed(s.v) + (share && s.v != null ? '%' : ''), rank: s.rank === 1 && first ? first + ' of ' + s.teams : rankText(s) };
    });
    return { offence: rows(OFFENCE), defence: rows(DEFENCE) };
  }

  const PHASES = { RS: 'Regular season', TS: 'Top 16', PI: 'Play-in', PO: 'Playoffs', FF: 'Final Four' };

  /* The club's score first. A Final Four game has only a listed home side, so it is neither home nor away. */
  function gameRows(games, s) {
    return games.map(g => ({
      round: g.round == null ? DASH : g.round, date: date(g.date), opp: g.opp, venue: g.phase === 'FF' ? DASH : g.home ? 'Home' : 'Away',
      score: wl(g.pf, g.pa), ot: !g.ot ? '' : g.ot === 1 ? 'OT' : g.ot + ' OT', result: g.won ? 'Won' : 'Lost', phase: PHASES[g.phase] || g.phase,
      annulled: g.void, replay: g.replay ? replayUrl({ season: s, gamecode: g.gc }) : null,
    }));
  }

  /* Games against or by the expelled clubs: true for every club of that season, which is what the notes need. */
  const hasAnnulled = games => games.some(g => g.void);

  const MAX_LINEUPS = 5;

  /* `file` = data/lineups/{S}.json: the club's five-man lineups with most possessions. */
  function lineupRows(file, team) {
    return ((file && file.fiveman) || []).filter(l => l.team === team).sort((a, b) => b.poss - a.poss).slice(0, MAX_LINEUPS)
      .map(l => ({ players: l.players, gp: l.gp, poss: Math.round(l.poss), ortg: fixed(l.ortg), drtg: fixed(l.drtg), net: signed(l.netrtg) }));
  }

  const nameKey = s => String(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').trim().toUpperCase();

  /* Lineup files have names only, and not always the roster's: name -> {code, name} of the roster, or null when nobody or more than
     one player fits. `rotation` = the club's players in the rotation file (or null): it spells names as the lineups do and has codes. */
  function playerFinder(roster, rotation) {
    const names = new Map(roster.map(p => [p.code, p.name])), codes = new Map();
    for (const p of roster.concat(rotation || [])) {
      const key = nameKey(p.name);
      if (!codes.has(key)) codes.set(key, new Set());
      codes.get(key).add(p.code);
    }
    return name => {
      const found = [...(codes.get(nameKey(name)) || [])];
      return found.length === 1 && names.has(found[0]) ? { code: found[0], name: names.get(found[0]) } : null;
    };
  }

  const SERIES = { r: 'Round of 16', qf: 'Quarterfinal', sf: 'Semifinal', final: 'Final', third: 'Third-place game' };
  /* The season with a round of 16 (ids r1 to r8) had a series in every round, all in phase PO: the round tells which is which
     (season_formats.FINAL_SERIES_ROUNDS). */
  const SERIES_ROUNDS = { r: [11, 13], qf: [14, 16], sf: [17, 21], final: [22, 26] };
  const SUPRO_ROUNDS = { r: [19, 21], qf: [22, 24] };     // season_formats.SUPRO_ROUNDS; it had a Final Four
  const FIBA_ROUNDS = { r: [17, 19], qf: [20, 22] };      // season_formats.FIBA_ROUNDS_WITH_16; a Final Four too

  /* ids = the club's playoff series in playing order. A quarterfinal is all its playoff games, then come its Final Four games.
     comp: the season's competition, for the SuproLeague. */
  function seriesRows(s, ids, games, comp) {
    const po = games.filter(g => g.phase === 'PO'), ff = games.filter(g => g.phase === 'FF');
    const byRound = ids.some(id => /^r\d$/.test(id));
    return ids.map(id => {
      const kind = id.replace(/\d$/, '');
      const rounds = comp ? SUPRO_ROUNDS : !byRound ? null : K.isFiba(s) ? FIBA_ROUNDS : SERIES_ROUNDS;
      const series = rounds && rounds[kind] ? po.filter(x => x.round >= rounds[kind][0] && x.round <= rounds[kind][1])
        : !rounds && kind === 'qf' ? po : null;        // null: one game of the Final Four
      const g = series ? series[0] : ff[kind === 'sf' ? 0 : 1];
      const score = !g ? '' : series ? wl(series.filter(x => x.won).length, series.filter(x => !x.won).length) : wl(g.pf, g.pa);
      return { title: SERIES[kind], opp: g ? g.opp : null, score, url: 'series.html?season=' + K.seasonId(s, comp) + '&id=' + id };
    });
  }

  const api = {
    since, stageWord, DEFAULT_SORT, LEADERS, SIENA_NOTE: K.SIENA_NOTE, parseQuery, url, replayUrl, season, seasonCellText, span, count, wl, pctTxt, signed, ordinal, date, listRows, filterRows, sortRows,
    FOUR, finishText, coachFinishSeason, onlySeriesFinal, headline, earlierText, penaltyText, placeText, rankText, coachList, coachSplit, mainCoach, uncoachedText, storyHtml, mark, chart, bestFinish, tiles, bestRows,
    leaderRows, recordRows, teamGameRows, finderUrl, ROSTER, seasonTiles, seasonNotes, rosterRows, statRows, gameRows, hasAnnulled, lineupRows, playerFinder, seriesRows,
  };
  if (typeof window !== 'undefined') window.ClubsCore = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})();
