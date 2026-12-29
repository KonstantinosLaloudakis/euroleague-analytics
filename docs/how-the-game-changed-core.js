/* How the Game Changed: the charts, head tiles and table rows of docs/data/league_history.json (build_league_history.py).
   No DOM, and no number worked out. Browser global GameChangedCore, after constants.js; also exported for Node. */
(function () {
  'use strict';

  const K = typeof module !== 'undefined' && module.exports ? require('./constants.js') : { seasonLabel, PLOTLY_THEME };

  const COLOR = '#a855f7';
  const TEXT = '#f0f0f5';
  const MUTED = '#9ca3af';
  const SO_FAR = 'so far';

  const chart = (field, label, unit) => ({ field, label, unit: unit || '' });
  const PARTS = [
    { key: 'threes', charts: [chart('sh3', 'Threes, % of all shots', '%')] },
    { key: 'scoring', charts: [chart('pts', 'Points a team a game')] },
    { key: 'pace', charts: [chart('pace', 'Possessions per team per 40 minutes')] },
    { key: 'shooting', charts: [chart('fg2', 'Two-pointers made, %', '%'), chart('ft', 'Free throws made, %', '%'),
      chart('tovp', 'Turnovers per 100 possessions')] },
    { key: 'line', charts: [chart('ftr', 'Free throws tried per 100 shots')] },
    { key: 'assists', charts: [chart('astp', 'Baskets with an assist, %', '%')] },
    { key: 'stars', charts: [chart('n30', 'Players with 30+ minutes, per team a game')] },
  ];

  const column = (field, head) => ({ field, head });
  const COLUMNS = [column('gp', 'Games'), column('pts', 'Points'), column('pace', 'Pace per 40 min'), column('ortg', 'Points per 100 poss.'),
    column('fg2', '2P%'), column('fg3', '3P%'), column('ft', 'FT%'), column('sh3', 'Threes, % of shots'), column('ftr', 'FTs per 100 shots'),
    column('reb', 'Reb.'), column('ast', 'Assists'), column('astp', 'Assisted baskets %'), column('tov', 'Turn\u00adovers'), column('stl', 'Steals'),
    column('blk', 'Blocks'), column('pf', 'Fouls'), column('n30', '30+ min players')];

  const completed = data => data.rows.filter(r => r.s !== data.current);
  const playing = data => data.rows.find(r => r.s === data.current) || null;
  const one = (v, unit) => v.toFixed(1) + (unit || '');

  function headTiles(data) {
    const rows = completed(data);
    if (!rows.length) return [];
    const first = rows[0], last = rows[rows.length - 1];
    return [['Points a team a game', 'pts', ''], ['Threes, % of shots', 'sh3', '%'], ['Baskets with an assist', 'astp', '%'],
      ['Players with 30+ minutes, per team a game', 'n30', '']]
      .map(([label, field, unit]) => ({ label, from: one(first[field], unit), to: one(last[field], unit),
        fromSeason: K.seasonLabel(first.s), toSeason: K.seasonLabel(last.s) }));
  }

  /* Around the data with room for the labels, never narrower than 15% of its level (so that a small wiggle looks
     small), and from zero where that room would reach it. */
  function yRange(values) {
    const low = Math.min(...values), high = Math.max(...values);
    const span = Math.max(1.4 * (high - low), 0.15 * high);
    const bottom = (low + high - span) / 2;
    return bottom < 0.15 * high ? [0, high + 0.2 * (high - low)] : [bottom, bottom + span];
  }

  /* Labels of the first, the last, and the marked or lowest season if it is clear of both. A label stands past every point
     it spans (`clear` = the seasons under a label), so that the line does not run through it. */
  function labels(rows, field, unit, marked, clear) {
    const n = rows.length, values = rows.map(r => r[field]);
    const at = (i, from, to, up, xanchor) => {
      const near = values.slice(Math.max(0, from), to + 1);
      return { xref: 'x', yref: 'y', x: i, y: up ? Math.max(...near) : Math.min(...near), xanchor, yanchor: up ? 'bottom' : 'top',
        yshift: up ? 4 : -4, showarrow: false, font: { size: 12, color: TEXT }, text: one(values[i], unit) };
    };
    /* An end goes above when it stands high among its neighbours, else below. */
    const end = (i, from, to, xanchor) => {
      const near = values.slice(from, to + 1);
      return at(i, from, to, values[i] >= near.reduce((a, b) => a + b, 0) / near.length, xanchor);
    };
    const out = [];
    const mid = marked > 0 ? marked : values.indexOf(Math.min(...values));
    if (mid >= clear && mid < n - clear) out.push(at(mid, mid - 1, mid + 1, false, marked > 0 ? 'left' : 'center'));
    if (n) out.push(end(0, 0, Math.min(n - 1, clear), 'left'));
    if (n > 1) out.push(end(n - 1, Math.max(0, n - 1 - clear), n - 1, 'right'));
    return out;
  }

  /* small = a narrow chart: a phone, or one of three side by side. */
  function chartSpec(data, c, { small = false } = {}) {
    const rows = completed(data), now = playing(data);
    const x = rows.map(r => K.seasonLabel(r.s));
    const all = (now ? rows.concat(now) : rows).map(r => K.seasonLabel(r.s));
    const moved = c.field === 'sh3' ? rows.findIndex(r => r.s === data.line_moved) : -1;
    const line = {
      name: 'completed', x, y: rows.map(r => r[c.field]), type: 'scatter', mode: 'lines+markers',
      line: { color: COLOR, width: 2.5 }, marker: { size: small ? 4 : 6, color: COLOR },
      cliponaxis: false,
      customdata: rows.map(r => one(r[c.field], c.unit)), hovertemplate: '<b>%{x}</b><br>%{customdata}<extra></extra>',
    };
    const traces = [line];
    if (now && rows.length) {
      const last = rows[rows.length - 1], season = K.seasonLabel(now.s);
      traces.unshift({ name: 'join', x: [x[x.length - 1], season], y: [last[c.field], now[c.field]], type: 'scatter', mode: 'lines',
        line: { color: COLOR, width: 2, dash: 'dot' }, hoverinfo: 'skip' });
      traces.push({ name: 'current', x: [season], y: [now[c.field]], type: 'scatter', mode: 'markers+text',
        marker: { symbol: 'circle-open', size: 9, color: COLOR, line: { width: 2, color: COLOR } },
        text: [SO_FAR], textposition: 'middle right', textfont: { color: MUTED, size: 12 }, cliponaxis: false,
        customdata: [one(now[c.field], c.unit)], hovertemplate: '<b>%{x} ' + SO_FAR + '</b><br>%{customdata}<extra></extra>' });
    }

    const every = small ? 8 : 5;
    const ticks = x.filter((_, i) => i % every === 0);
    const theme = JSON.parse(JSON.stringify(K.PLOTLY_THEME));
    const layout = Object.assign(theme, {
      margin: { t: moved > 0 ? 24 : 10, r: now ? 48 : 14, b: 34, l: 40 },
      showlegend: false, hovermode: 'closest', dragmode: false, annotations: labels(rows, c.field, c.unit, moved, small ? 6 : 3),
      xaxis: Object.assign(theme.xaxis, { type: 'category', categoryorder: 'array', categoryarray: all, tickvals: ticks,
        ticktext: ticks, tickangle: 0, showgrid: false, fixedrange: true,
        ticks: 'outside', ticklen: 7, tickcolor: 'transparent' }),   // clear of the lowest y label
      yaxis: Object.assign(theme.yaxis, { range: yRange(data.rows.map(r => r[c.field])), nticks: 5, ticksuffix: c.unit,
        zeroline: false, fixedrange: true }),
    });
    if (moved > 0) {
      const at = moved - 0.5;
      layout.shapes = [{ type: 'line', xref: 'x', yref: 'paper', x0: at, x1: at, y0: 0, y1: 1, line: { color: MUTED, width: 1, dash: 'dot' } }];
      layout.annotations.unshift({ xref: 'x', yref: 'paper', x: at, y: 1, xanchor: 'left', yanchor: 'bottom', showarrow: false,
        font: { size: 12, color: MUTED }, text: 'Line moves to 6.75 m' });
    }
    return { data: traces, layout };
  }

  /* Newest first; cells follow COLUMNS. */
  function tableRows(data) {
    return data.rows.slice().reverse().map(r => ({ season: r.s, soFar: r.s === data.current,
      cells: COLUMNS.map(c => (c.field === 'gp' ? String(r.gp) : one(r[c.field]))) }));
  }

  const api = { PARTS, COLUMNS, headTiles, chartSpec, tableRows };
  if (typeof window !== 'undefined') window.GameChangedCore = api;
  if (typeof module === 'object' && module.exports) module.exports = api;
})();
