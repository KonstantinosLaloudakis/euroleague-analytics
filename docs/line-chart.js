'use strict';

/* A line chart by season as inline SVG, for Local Players and How Possessions Start. Needs PlayerNames.escape.
   One browser global, LineChart. */
(function () {
  /* From zero, a mark every 10 points, every 20 above one half. */
  function shares(values) {
    const max = Math.max(0.1, ...values);
    const gap = max > 0.5 ? 0.2 : 0.1;
    return { min: 0, gap, marks: Math.ceil(max / gap - 1e-9) };
  }

  /* Names at the line ends at least `room` apart: each pair too close moves half the overlap each way. */
  function spread(at, room) {
    for (let round = 0, moved = true; moved && round < 100; round++) {
      moved = false;
      for (let i = 1; i < at.length; i++) {
        const push = (room - (at[i].at - at[i - 1].at)) / 2;
        if (push <= 0.01) continue;
        at[i - 1].at -= push;
        at[i].at += push;
        moved = true;
      }
    }
  }

  /* `plot` = the box the chart takes its width from, `svg` = the element drawn into. options:
     seasons  the years along the bottom; season(s) = a year as text, title(s) = as the tooltip starts
     series   [{cls, name, values, dots, mark}]: one value a season, null = no line there; the first is drawn on top.
              dots = a dot for every season, mark(x, y) = SVG for the last point instead of a dot
     label    what the chart shows, for screen readers; tip(i) = the tooltip of season i
     prefix   of the class names (-grid, -line, -dot, -end, -hit)
     format(v) = a value on the left; axis(values) = {min, gap, marks}; right = room for the names at the line ends
   Returns the width it was drawn at. */
  function draw(plot, svg, options) {
    const { seasons, series, label, tip, prefix, format, season, title, axis = shares, right: room = 80 } = options;
    const w = plot.clientWidth || 860;
    const h = Math.round(Math.min(360, Math.max(230, w * 0.42)));
    const x0 = 40, x1 = w - room, y0 = 10, y1 = h - 24;
    const step = (x1 - x0) / Math.max(1, seasons.length - 1);
    const { min, gap, marks } = axis(series.flatMap(s => s.values.filter(v => v !== null)));
    const x = i => +(x0 + i * step).toFixed(1);
    const y = v => +(y1 - (v - min) / (marks * gap) * (y1 - y0)).toFixed(1);
    const text = (tx, ty, s, more) => '<text x="' + tx + '" y="' + ty + '"' + (more || ' text-anchor="middle"') + '>' + s + '</text>';
    const cls = (part, s) => 'class="' + prefix + '-' + part + (s ? ' ' + s.cls : '') + '"';

    const grid = Array.from({ length: marks + 1 }, (_, i) => min + i * gap).map(v => '<line ' + cls('grid') + ' x1="' + x0 + '" y1="' + y(v) + '" x2="' + x1 + '" y2="' + y(v) + '"/>'
      + text(x0 - 6, y(v) + 4, format(v), ' text-anchor="end"')).join('');
    const every = Math.ceil(56 / step);   // room for "2007-08"; the latest season is always named
    const ticks = seasons.map((s, i) => ((seasons.length - 1 - i) % every ? '' : text(x(i), h - 6, season(s)))).join('');

    /* Names at the line ends, at least a line apart. A line that stops early is named above its last point. */
    const ends = series.map(s => ({ s, i: s.values.reduce((last, v, i) => (v === null ? last : i), -1) }));
    const last = ends.filter(e => e.i === seasons.length - 1).map(e => ({ e, at: y(e.s.values[e.i]) })).sort((a, b) => a.at - b.at);
    spread(last, 15);
    last.forEach(r => { r.e.at = r.at; });

    const lines = ends.map(({ s, i: end, at }) => {
      const parts = [];
      s.values.forEach((v, i) => {
        if (v === null) return;
        if (i && s.values[i - 1] !== null) parts[parts.length - 1].push(x(i) + ',' + y(v));
        else parts.push([x(i) + ',' + y(v)]);
      });
      /* With dots, one a season: one played between two missed ones is no line. The others only end in one. */
      const dots = s.values.map((v, i) => {
        if (v === null || (!s.dots && i !== end)) return '';
        if (s.mark && i === end) return s.mark(x(i), y(v));
        return '<circle ' + cls('dot', s) + ' cx="' + x(i) + '" cy="' + y(v) + '" r="' + (i === end ? 5 : 3) + '"/>';
      }).join('');
      const name = end < 0 ? '' : at === undefined ? text(x(end), y(s.values[end]) - 9, s.name, ' class="' + prefix + '-end" text-anchor="middle"')
        : text(x1 + 9, +(at + 4).toFixed(1), s.name, ' class="' + prefix + '-end"');
      return parts.map(p => '<polyline ' + cls('line', s) + ' points="' + p.join(' ') + '"/>').join('') + dots + name;
    }).reverse().join('');

    const hits = seasons.map((s, i) => '<rect ' + cls('hit') + ' x="' + (x(i) - step / 2).toFixed(1) + '" y="' + y0 + '" width="' + step.toFixed(1) + '" height="' + (y1 - y0) + '">'
      + '<title>' + PlayerNames.escape(title(s) + ': ' + tip(i)) + '</title></rect>').join('');

    svg.setAttribute('viewBox', '0 0 ' + w + ' ' + h);
    svg.setAttribute('height', h);
    svg.setAttribute('aria-label', label);
    svg.innerHTML = grid + ticks + lines + hits;
    return w;
  }

  window.LineChart = { draw };
})();
