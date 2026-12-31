/* How the Game Changed: the charts, head tiles, table rows and pictures of docs/data/league_history.json
   (build_league_history.py). No DOM, and no number worked out. Browser global GameChangedCore, after constants.js (and
   share-card.js for the pictures); also exported for Node. */
(function () {
  'use strict';

  const K = typeof module !== 'undefined' && module.exports ? require('./constants.js') : { seasonLabel, PLOTLY_THEME, SUPRO };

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

  /* ── Labels: placed in pixels, so that each reads as its own point's ── */

  const TEXT_HEIGHT = 14;
  const CLEAR = 2;   // pixels by which every other point has to be further from a label than its own
  const textWidth = text => [...text].reduce((w, ch) => w + (ch === '.' ? 3.3 : ch === '%' ? 10.5 : ch === '1' ? 5 : 7.2), 1);
  const rect = (cx, cy, w, h) => ({ cx, cy, l: cx - w / 2, r: cx + w / 2, t: cy - h / 2, b: cy + h / 2 });
  const away = (box, p) => Math.hypot(Math.max(box.l - p.x, 0, p.x - box.r), Math.max(box.t - p.y, 0, p.y - box.b));
  const overlap = (a, b) => a.l < b.r + 2 && b.l < a.r + 2 && a.t < b.b + 2 && b.t < a.b + 2;

  /* Whether the segment a-b enters the box, 1.5px around it included (the width of the line). */
  function enters(box, a, b) {
    let from = 0, to = 1;
    for (const [start, step, low, high] of [[a.x, b.x - a.x, box.l - 1.5, box.r + 1.5], [a.y, b.y - a.y, box.t - 1.5, box.b + 1.5]]) {
      if (!step) {
        if (start <= low || start >= high) return false;
        continue;
      }
      const ends = [(low - start) / step, (high - start) / step].sort((m, n) => m - n);
      from = Math.max(from, ends[0]);
      to = Math.min(to, ends[1]);
    }
    return from < to;
  }

  /* The places to try for a label of point p, best first: touching it, then further out on a leader line.
     side = -1 above, 1 below. */
  function places(p, w, side) {
    const h = TEXT_HEIGHT, out = [];
    const touching = s => [0, w / 2 - 6, 6 - w / 2, w / 2 - 2, 2 - w / 2, w / 2, -w / 2].map(dx => rect(p.x + dx, p.y + s * (6 + h / 2), w, h));
    for (const box of [...touching(side), ...touching(-side), rect(p.x - 8 - w / 2, p.y, w, h), rect(p.x + 8 + w / 2, p.y, w, h)]) out.push({ box });
    for (const d of [16, 24, 32, 42]) {
      for (const [ux, uy] of [[0, side], [-1, side], [1, side], [-1, 0], [1, 0], [0, -side], [-1, -side], [1, -side]]) {
        const unit = Math.hypot(ux, uy), x = p.x + d * ux / unit, y = p.y + d * uy / unit;
        out.push({ box: rect(x + ux * w / 2, y + uy * h / 2, w, h),
          leader: [{ x: p.x + 6 * ux / unit, y: p.y + 6 * uy / unit }, { x, y }] });
      }
    }
    return out;
  }

  /* The first place for point i's label inside `area` that no line runs through, that is nearer to its own point than to
     any other and that covers no earlier label; null where there is none. led = a label on a leader line may be nearer to
     another point: the line says whose it is. */
  function place(points, i, text, side, area, taken, lines, led) {
    const p = points[i];
    return places(p, textWidth(text), side).find(({ box, leader }) => {
      if (box.l < area.l || box.r > area.r || box.t < area.t || box.b > area.b) return false;
      if (taken.some(other => overlap(box, other)) || lines.some(([a, b]) => enters(box, a, b))) return false;
      const own = away(box, p);
      if (!(led && leader) && points.some((q, j) => j !== i && away(box, q) <= own + CLEAR)) return false;
      /* a leader passes no other point and no label */
      return !leader || !(taken.some(other => enters(other, ...leader))
        || points.some((q, j) => j !== i && away(rect(q.x, q.y, 8, 8), { x: (leader[0].x + leader[1].x) / 2, y: (leader[0].y + leader[1].y) / 2 }) < 1));
    }) || null;
  }

  /* The seasons to label, most wanted first: the first, the last, and the marked or lowest one; only the first two with
     labels = 'ends', none with 'none'. */
  function wanted(values, moved, labels) {
    if (!values.length || labels === 'none') return [];
    const ends = [0, values.length - 1];
    return [...new Set(labels === 'ends' ? ends : ends.concat(moved > 0 ? moved : values.indexOf(Math.min(...values))))];
  }

  /* The layout of a chart and the seasons it labels. points = every season's value, the one being played last; room =
     seasons of space left of the first one. */
  function arrange(c, { values, now, all, moved, width, height, small, room, labels }) {
    const margin = { t: 24, r: now ? 48 : 14, b: 34, l: 40 };
    const xRange = [-room, all.length - 0.5];
    const range = yRange(now ? values.concat(now) : values);
    const every = small ? 8 : 5;
    const ticks = all.slice(0, values.length).filter((_, i) => i % every === 0);
    const theme = JSON.parse(JSON.stringify(K.PLOTLY_THEME));
    const layout = Object.assign(theme, {
      margin, showlegend: false, hovermode: 'closest', dragmode: false, annotations: [],
      xaxis: Object.assign(theme.xaxis, { type: 'category', categoryorder: 'array', categoryarray: all, range: xRange,
        tickvals: ticks, ticktext: ticks, tickangle: 0, showgrid: false, fixedrange: true,
        ticks: 'outside', ticklen: 7, tickcolor: 'transparent' }),   // clear of the lowest y label
      yaxis: Object.assign(theme.yaxis, { range, nticks: 5, ticksuffix: c.unit, zeroline: false, fixedrange: true }),
    });

    /* The season points and the lines between them, in the pixels of the plot area. */
    const plotWidth = width - margin.l - margin.r, plotHeight = height - margin.t - margin.b;
    const px = i => (i - xRange[0]) / (xRange[1] - xRange[0]) * plotWidth;
    const py = v => (range[1] - v) / (range[1] - range[0]) * plotHeight;
    const points = (now ? values.concat(now) : values).map((v, i) => ({ x: px(i), y: py(v) }));
    const lines = points.slice(1).map((p, i) => [points[i], p]);
    const taken = [];
    if (now) {
      const p = points[points.length - 1];
      taken.push(rect(p.x + 8 + textWidth(SO_FAR) / 2, p.y, textWidth(SO_FAR), TEXT_HEIGHT));
    }
    if (moved > 0) {
      /* down to the height of the first season after the move, so that its label has room below */
      const at = moved - 0.5, foot = py(values[moved]) + 3;
      lines.push([{ x: px(at), y: 0 }, { x: px(at), y: foot }]);
      layout.shapes = [{ type: 'line', xref: 'x', yref: 'paper', x0: at, x1: at, y0: 1 - foot / plotHeight, y1: 1,
        line: { color: MUTED, width: 1, dash: 'dot' } }];
      layout.annotations.push({ xref: 'x', yref: 'paper', x: at, y: 1, xanchor: 'left', yanchor: 'bottom', showarrow: false,
        font: { size: 12, color: MUTED }, text: 'Line moves to 6.75 m' });
    }

    const mid = moved > 0 ? moved : values.indexOf(Math.min(...values));
    const area = { l: 0, r: plotWidth + margin.r, t: -margin.t, b: plotHeight };
    const labelled = new Set();
    for (const i of wanted(values, moved, labels)) {
      const near = values.slice(Math.max(0, i - 3), i + 4);
      const side = i !== mid && values[i] >= near.reduce((a, b) => a + b, 0) / near.length ? -1 : 1;
      const text = one(values[i], c.unit), found = place(points, i, text, side, area, taken, lines, labels === 'ends');
      if (!found) continue;
      const { box, leader } = found, dx = box.cx - points[i].x, dy = box.cy - points[i].y;
      taken.push(box);
      labelled.add(i);
      layout.annotations.push(Object.assign({ xref: 'x', yref: 'y', x: i, y: values[i], xanchor: 'center', yanchor: 'middle',
        font: { size: 12, color: TEXT }, text, showarrow: !!leader },
      leader ? { ax: dx, ay: dy, arrowhead: 0, arrowwidth: 1, arrowcolor: MUTED, standoff: 5 } : { xshift: dx, yshift: -dy }));
    }
    return { layout, labelled };
  }

  /* small = a narrow chart: a phone, or one of three side by side. width and height = its box in pixels, for the labels.
     labels = 'ends' or 'none' for charts stacked in one picture: they label their first and last season or nothing, and
     all keep the same room on the left, so that a season is at the same place in each. */
  function chartSpec(data, c, { small = false, width = small ? 296 : 1102, height = small ? 240 : 280, labels } = {}) {
    const rows = completed(data), now = playing(data);
    const x = rows.map(r => K.seasonLabel(r.s));
    const all = (now ? rows.concat(now) : rows).map(r => K.seasonLabel(r.s));
    const values = rows.map(r => r[c.field]);
    const moved = c.field === 'sh3' ? rows.findIndex(r => r.s === data.line_moved) : -1;

    /* A narrow chart with no place for a label tries more room left of its first season, and keeps it only if that
       places one more: the room is blank otherwise. */
    const arranged = room => arrange(c, { values, now: now && now[c.field], all, moved, width, height, small, room, labels });
    let drawn = arranged(0.7);
    if (!labels && drawn.labelled.size < wanted(values, moved).length) {
      const wider = arranged(4);
      if (wider.labelled.size > drawn.labelled.size) drawn = wider;
    }

    const size = small ? 4 : 6;
    const line = {
      name: 'completed', x, y: values, type: 'scatter', mode: 'lines+markers',
      line: { color: COLOR, width: 2.5 }, marker: { size: values.map((_, i) => (drawn.labelled.has(i) ? size + 4 : size)), color: COLOR },
      cliponaxis: false,
      customdata: values.map(v => one(v, c.unit)), hovertemplate: '<b>%{x}</b><br>%{customdata}<extra></extra>',
    };
    const traces = [line];
    if (now && rows.length) {
      const season = K.seasonLabel(now.s);
      traces.unshift({ name: 'join', x: [x[x.length - 1], season], y: [values[values.length - 1], now[c.field]], type: 'scatter',
        mode: 'lines', line: { color: COLOR, width: 2, dash: 'dot' }, hoverinfo: 'skip' });
      traces.push({ name: 'current', x: [season], y: [now[c.field]], type: 'scatter', mode: 'markers+text',
        marker: { symbol: 'circle-open', size: 9, color: COLOR, line: { width: 2, color: COLOR } },
        text: [SO_FAR], textposition: 'middle right', textfont: { color: MUTED, size: 12 }, cliponaxis: false,
        customdata: [one(now[c.field], c.unit)], hovertemplate: '<b>%{x} ' + SO_FAR + '</b><br>%{customdata}<extra></extra>' });
    }
    return { data: traces, layout: drawn.layout };
  }

  /* Newest first; cells follow COLUMNS. */
  function tableRows(data) {
    return data.rows.slice().reverse().map(r => ({ season: r.s, soFar: r.s === data.current,
      cells: COLUMNS.map(c => (c.field === 'gp' ? String(r.gp) : one(r[c.field]))) }));
  }

  /* The specs of charts drawn one above the other: the first and last value of each labelled, or, when one of them has no
     room for a label, none of any. */
  function stackedSpecs(data, charts, width, height) {
    const specs = labels => charts.map(c => chartSpec(data, c, { small: true, width, height, labels }));
    const ends = specs('ends');
    const placed = s => s.layout.annotations.filter(a => a.yref === 'y').length;
    return ends.every(s => placed(s) === 2) ? ends : specs('none');
  }

  /* The games every figure of the page counts, for a picture seen without the page. */
  function counted(data) {
    const first = data.rows[0].s;
    return 'Regular season and Top 16' +
      (first === K.SUPRO.season ? '; in ' + K.seasonLabel(first) + ' without the clubs of the SuproLeague.' : '.');
  }

  /* The picture of each finding (share-card.js), by its key: its charts, each as narrow as a phone's. */
  function cards(data) {
    const share = typeof module !== 'undefined' && module.exports ? require('./share-card.js') : window.ShareCard;
    const spec = (charts, i) => (width, height) => (charts.length > 1 ? stackedSpecs(data, charts, width, height)[i]
      : chartSpec(data, charts[i], { small: true, width, height }));
    return share.findingCards('How the Game Changed', data.parts, PARTS.map(({ key, charts }) => [key, false, () => ({
      lead: counted(data),
      plots: charts.map((c, i) => ({ label: c.label, spec: spec(charts, i) })),
    })]));
  }

  const api = { PARTS, COLUMNS, headTiles, chartSpec, tableRows, textWidth, cards };
  if (typeof window !== 'undefined') window.GameChangedCore = api;
  if (typeof module === 'object' && module.exports) module.exports = api;
})();
