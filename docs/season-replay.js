'use strict';

/* The season replay card of a season page: every club on an offence / defence map, game by game. Numbers from SeasonReplayCore
   (season-replay-core.js), shared pieces from ClubUI, styles in seasons.html. One browser global, SeasonReplay. */
(function () {
  const R = SeasonReplayCore;
  const { $, esc, teamName } = ClubUI;
  const STEP_MS = 700;
  const LEFT = 46, BOTTOM = 40;   // room for the axis titles and ticks

  /* About `count` round values inside [lo, hi]. */
  function ticks([lo, hi], count) {
    const step = [1, 2, 5, 10, 20, 50].find(s => (hi - lo) / s <= count) || 100, out = [];
    for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) out.push(v);
    return out;
  }

  /* data = {teams} of data/starts/{S}.json; box is filled and shown. A season without a rating leaves it as it is. */
  function mount(box, data, { champion, playing, top16 }) {
    const teams = data.teams;
    const byName = teams.slice().sort((a, b) => teamName(a.t).localeCompare(teamName(b.t)));
    const last = R.games(data);
    const ends = teams.map(t => R.at(t, last)).filter(Boolean);
    if (!ends.length) return;
    const axes = R.ranges(data);
    const mean = key => ends.reduce((s, p) => s + p[key], 0) / ends.length;
    let n = last, followed = R.follow(data, champion), timer = null, width = 0, xy;   // xy(point) = its pixels

    const controls = (last > 1 ? '<button type="button" class="cl-btn" id="rp-play">Play</button>'
      + '<span class="rp-slider"><label for="rp-range">Game</label><input type="range" id="rp-range" min="1" max="' + last + '" step="1"><span id="rp-of" aria-hidden="true"></span></span>' : '')
      + '<span class="rp-pick"><label for="rp-follow">Follow</label><select id="rp-follow">'
      + byName.map(t => '<option value="' + esc(t.t) + '">' + esc(teamName(t.t)) + '</option>').join('') + '</select></span>';
    box.innerHTML = '<h2 id="sn-replay-h">The season, game by game' + (playing ? ' so far' : '') + '</h2>'
      + '<p class="cl-lead">Each logo is a club: further right = better offence, higher = better defence, in points per 100 possessions. '
      + 'Not adjusted for opponents.</p><div class="rp-controls">' + controls + '</div>'
      + '<div id="rp-plot"><svg id="rp-svg" class="rp-svg" role="img"></svg></div>'
      + '<p class="rp-say" id="rp-say"></p><p class="sr-only" id="rp-live" aria-live="polite"></p>'
      + '<p class="rp-early" id="rp-early">The first games swing a lot: treat these positions with care.</p>'
      + '<p class="cl-note">' + (top16 ? 'Regular season and Top 16 only' : 'Regular season only') + '. Step = each club’s own games. <a href="about.html#starts">How it works</a></p>';
    box.hidden = false;

    /* The chart at the box's width: axes, the trail and one group per club, the followed one last so that it lies on top. */
    function draw() {
      width = $('rp-plot').clientWidth || 860;
      const h = Math.round(Math.min(520, Math.max(320, width * 0.6)));
      const size = width < 500 ? 20 : 28, rad = size / 2 + 4;
      const x0 = LEFT, x1 = width - 4, y0 = 4, y1 = h - BOTTOM;
      xy = point => {
        const p = R.place(point, axes);
        return { x: +(x0 + rad + p.x * (x1 - x0 - 2 * rad)).toFixed(1), y: +(y0 + rad + p.y * (y1 - y0 - 2 * rad)).toFixed(1) };
      };
      const text = (x, y, s, more) => '<text x="' + x + '" y="' + y + '"' + (more || ' text-anchor="middle"') + '>' + s + '</text>';
      const line = (cls, ax, ay, bx, by) => '<line class="' + cls + '" x1="' + ax + '" y1="' + ay + '" x2="' + bx + '" y2="' + by + '"/>';
      const mid = xy({ o: mean('o'), d: mean('d') });
      const xTicks = ticks(axes.o, width < 500 ? 4 : 8).map(v => text(xy({ o: v, d: axes.d[0] }).x, y1 + 16, v)).join('');
      const yTicks = ticks(axes.d, 6).map(v => text(x0 - 4, xy({ o: axes.o[0], d: v }).y + 4, v, ' text-anchor="end"')).join('');
      const club = i => {
        const t = teams[i], c = esc(t.t);
        return '<g class="rp-club" id="rp-c-' + i + '" data-i="' + i + '"><title>' + esc(teamName(t.t)) + '</title><circle r="' + rad + '"/>'
          + '<text y="4" text-anchor="middle">' + c + '</text>' + (TeamLogos.has(t.t) ? '<image href="logos/64/' + c + '.png" x="' + -size / 2 + '" y="' + -size / 2
          + '" width="' + size + '" height="' + size + '" onerror="this.parentNode.classList.add(\'no-logo\')"/>' : '') + '</g>';
      };
      const order = teams.map((t, i) => i).sort((a, b) => (teams[a].t === followed) - (teams[b].t === followed));
      const svg = $('rp-svg');
      svg.setAttribute('viewBox', '0 0 ' + width + ' ' + h);
      svg.setAttribute('height', h);
      svg.innerHTML = '<rect class="rp-bg" x="' + x0 + '" y="' + y0 + '" width="' + (x1 - x0) + '" height="' + (y1 - y0) + '"/>'
        + line('rp-mean', mid.x, y0, mid.x, y1) + line('rp-mean', x0, mid.y, x1, mid.y) + xTicks + yTicks
        + text((x0 + x1) / 2, h - 6, 'Offence (better →)')
        + text(12, (y0 + y1) / 2, 'Defence (better →)', ' text-anchor="middle" transform="rotate(-90 12 ' + (y0 + y1) / 2 + ')"')
        + '<polyline class="rp-trail" id="rp-trail"/>' + order.map(club).join('');
      show();
    }

    /* Everything that changes with the game shown. */
    function show() {
      teams.forEach((t, i) => {
        const g = $('rp-c-' + i), p = R.at(t, n);
        g.style.display = p ? '' : 'none';
        g.setAttribute('class', 'rp-club' + (TeamLogos.has(t.t) ? '' : ' no-logo') + (t.t === followed ? ' followed' : '') + (n < R.EARLY || (p && p.over && !playing) ? ' faded' : ''));
        if (!p) return;
        const at = xy(p);
        g.style.transform = 'translate(' + at.x + 'px, ' + at.y + 'px)';
      });
      const team = teams.find(t => t.t === followed);
      $('rp-trail').setAttribute('points', R.trail(data, team, n).map(xy).map(p => p.x + ',' + p.y).join(' '));
      $('rp-svg').setAttribute('aria-label', 'Clubs by offence and defence after game ' + n + ' of ' + last);
      $('rp-say').textContent = R.sentence(teamName(followed), team, n);
      $('rp-live').textContent = '';
      $('rp-early').style.visibility = n < R.EARLY ? 'visible' : 'hidden';
      $('rp-follow').value = followed;
      if (last > 1) {
        $('rp-range').value = String(n);
        $('rp-range').setAttribute('aria-valuetext', 'Game ' + n + ' of ' + last);
        $('rp-of').textContent = n + ' of ' + last;
      }
    }

    /* Read the sentence out: only for a new followed club and when playback pauses or ends (the slider speaks for itself). */
    const announce = () => { $('rp-live').textContent = $('rp-say').textContent; };

    function setPlaying(on) {
      if (timer !== null) clearInterval(timer);
      timer = on ? setInterval(step, STEP_MS) : null;
      $('rp-play').textContent = on ? 'Pause' : 'Play';
    }

    function step() {
      n += 1;
      show();
      if (n >= last) {
        setPlaying(false);
        announce();
      }
    }

    function followClub(code) {
      followed = code;
      $('rp-svg').appendChild($('rp-c-' + teams.findIndex(t => t.t === code)));   // on top, without stopping the other glides
      show();
      announce();
    }

    draw();
    $('rp-follow').addEventListener('change', () => followClub($('rp-follow').value));
    $('rp-svg').addEventListener('click', e => {
      const g = e.target.closest('.rp-club');
      if (g) followClub(teams[+g.getAttribute('data-i')].t);
    });
    if (last > 1) {
      $('rp-play').addEventListener('click', () => {
        if (timer !== null) {
          setPlaying(false);
          return announce();
        }
        if (n === last) n = 1;
        show();
        setPlaying(true);
      });
      $('rp-range').addEventListener('input', () => {
        if (timer !== null) setPlaying(false);
        n = +$('rp-range').value;
        show();
      });
      document.addEventListener('visibilitychange', () => {
        if (document.hidden && timer !== null) {
          setPlaying(false);
          announce();
        }
      });
    }
    if (typeof ResizeObserver !== 'undefined') {
      new ResizeObserver(() => {
        const w = $('rp-plot').clientWidth;
        if (w && w !== width) draw();
      }).observe($('rp-plot'));
    }
  }

  window.SeasonReplay = { mount };
})();
