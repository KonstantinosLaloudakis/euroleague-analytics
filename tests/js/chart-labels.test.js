const test = require('node:test');
const assert = require('node:assert');
const CL = require('../../docs/chart-labels.js');

const box = {x0: 0, y0: 0, x1: 300, y1: 300};

function mulberry32(a) {
  return function () {
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const rectOf = (o, d) => ({x0: o.x - d.w / 2, x1: o.x + d.w / 2, y0: o.y - d.h / 2, y1: o.y + d.h / 2});
const overlap = (a, b) => a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1;

test('spread-out dots all get labels', () => {
  const dots = [{px: 50, py: 50, w: 30, h: 12, priority: 1}, {px: 250, py: 250, w: 30, h: 12, priority: 2}];
  assert.equal(CL.place(dots, box, {r: 6, gap: 2, obstacles: []}).length, 2);
});
test('higher priority wins a collision', () => {
  const dots = [{px: 150, py: 150, w: 60, h: 12, priority: 1}, {px: 152, py: 150, w: 60, h: 12, priority: 5}];
  const out = CL.place(dots, box, {r: 6, gap: 2, obstacles: []});
  assert.equal(out[0].i, 1);
});
test('falls back to another side at the top edge', () => {
  const out = CL.place([{px: 150, py: 5, w: 30, h: 12, priority: 1}], box, {r: 6, gap: 2, obstacles: []});
  assert.equal(out.length, 1); assert.notEqual(out[0].pos, 'top');
});
test('a label that fits nowhere is dropped', () => {
  const out = CL.place([{px: 150, py: 150, w: 400, h: 12, priority: 1}], box, {r: 6, gap: 2, obstacles: []});
  assert.equal(out.length, 0);
});
test('obstacles are avoided', () => {
  const ob = [{x0: 100, y0: 100, x1: 200, y1: 149}];
  const out = CL.place([{px: 150, py: 160, w: 30, h: 12, priority: 1}], box, {r: 6, gap: 2, obstacles: ob});
  assert.notEqual(out[0].pos, 'top');
});
test('labels never cover another dot', () => {
  const dots = [{px: 150, py: 150, w: 30, h: 12, priority: 2}, {px: 150, py: 132, w: 30, h: 12, priority: 1}];
  const out = CL.place(dots, box, {r: 6, gap: 2, obstacles: []});
  const first = out.find(o => o.i === 0);
  assert.notEqual(first.pos, 'top');
});
test('top position uses the documented geometry', () => {
  const out = CL.place([{px: 150, py: 150, w: 30, h: 12, priority: 1}], box, {r: 6, gap: 2, obstacles: []});
  assert.deepEqual(out, [{i: 0, x: 150, y: 150 - 6 - 2 - 6, pos: 'top'}]);
});
test('no two placed labels overlap', () => {
  const rnd = mulberry32(12345);
  const dots = [];
  for (let k = 0; k < 40; k++) {
    dots.push({px: 10 + rnd() * 280, py: 10 + rnd() * 280, w: 20 + rnd() * 40, h: 12, priority: rnd()});
  }
  const r = 6;
  const out = CL.place(dots, box, {r, gap: 2, obstacles: []});
  assert.ok(out.length > 0);
  const rects = out.map(o => rectOf(o, dots[o.i]));
  rects.forEach((a, m) => {
    assert.ok(a.x0 >= box.x0 && a.x1 <= box.x1 && a.y0 >= box.y0 && a.y1 <= box.y1);
    rects.forEach((b, n) => { if (m < n) assert.ok(!overlap(a, b)); });
    dots.forEach((d, j) => {
      if (j === out[m].i) return;
      assert.ok(!overlap(a, {x0: d.px - r, x1: d.px + r, y0: d.py - r, y1: d.py + r}));
    });
  });
});
test('notability: farthest from the middle is highest', () => {
  const n = CL.notability([0, 5, 10], [0, 5, 10]);
  assert.ok(n[0] > n[1] && n[2] > n[1]);
});
test('notability: zero range gives zeros on that axis', () => {
  assert.deepEqual(CL.notability([1, 1], [1, 1]), [0, 0]);
});
