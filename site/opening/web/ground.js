// The cut edge of the land: the border walked in even steps, each step a column that goes down, breaks inwards and
// ends at its own depth. The picture on it (earth.webp) was drawn beforehand on exactly this shape by bake.js.
const h3 = (x, y, z) => { let a = Math.imul(x | 0, 374761393) ^ Math.imul(y | 0, 668265263) ^ Math.imul(z | 0, 1274126177); a = Math.imul(a ^ (a >>> 13), 1103515245); return ((a ^ (a >>> 16)) >>> 0) / 4294967296; };
const m = (a, b, t) => a + (b - a) * t, f = t => t * t * (3 - 2 * t);
export const n3 = (x, y, z) => {
  const i = Math.floor(x), j = Math.floor(y), k = Math.floor(z), u = f(x - i), v = f(y - j), w = f(z - k);
  return m(m(m(h3(i, j, k), h3(i + 1, j, k), u), m(h3(i, j + 1, k), h3(i + 1, j + 1, k), u), v), m(m(h3(i, j, k + 1), h3(i + 1, j, k + 1), u), m(h3(i, j + 1, k + 1), h3(i + 1, j + 1, k + 1), u), v), w);
};
export const STRIPS = 4, ROWS = 12;
export function ground(ring, step = 0.2) {              // ring = [[x, z]…], not closed
  const walk = [], dist = (a, b) => Math.hypot(b[0] - a[0], b[1] - a[1]);
  ring.forEach((a, i) => { const b = ring[(i + 1) % ring.length], n = Math.max(1, Math.round(dist(a, b) / step)); for (let k = 0; k < n; k++) walk.push([m(a[0], b[0], k / n), m(a[1], b[1], k / n)]); });
  const N = walk.length, C = Math.ceil(N / STRIPS), pos = [], uv = [], idx = [], out = [];
  for (let s = 0; s < STRIPS; s++) {
    const first = pos.length / 3;
    for (let c = 0; c <= C; c++) {
      const i = (s * C + c) % N, p = walk[i], a = walk[(i - 6 + N) % N], b = walk[(i + 6) % N], d = dist(a, b) || 1, ox = (b[1] - a[1]) / d, oz = -(b[0] - a[0]) / d;
      const D = 1.5 + 3.4 * n3(p[0] * 0.13 + 40, 1, p[1] * 0.13) ** 1.5 + 1.1 * n3(p[0] * 0.55, 5, p[1] * 0.55 + 9) + 0.6 * n3(p[0] * 1.9, 9, p[1] * 1.9);
      for (let r = 0; r <= ROWS; r++) {
        const t = r / ROWS, y = -D * t ** 1.1;
        const ledge = Math.abs(n3(p[0] * 0.5, y * 2.4 + 50, p[1] * 0.5) - 0.5), rough = n3(p[0] * 1.6, y * 2.4 + 90, p[1] * 1.6) - 0.5, fine = n3(p[0] * 3.8, y * 5 + 30, p[1] * 3.8) - 0.5;
        const inn = Math.min(1, t * 6) * (0.06 + 0.8 * t ** 1.7 + ledge * 0.35 + rough * 0.5 + fine * 0.2);
        pos.push(p[0] - ox * inn, y, p[1] - oz * inn);
        out.push(ox, oz); uv.push(c / C, 1 - (s + 0.03 + 0.94 * t) / STRIPS);
        if (r < ROWS && c < C) { const q = first + c * (ROWS + 1) + r, e = q + ROWS + 1; idx.push(q, q + 1, e, e, q + 1, e + 1); }
      }
    }
  }
  return { out, pos: new Float32Array(pos), uv: new Float32Array(uv), idx: pos.length / 3 > 65535 ? new Uint32Array(idx) : new Uint16Array(idx), columns: N };
}
export function ringOf(o) { const r = []; for (let i = 0; i < o.length; i += 2) r.push([o[i], o[i + 1]]); if (Math.hypot(r[0][0] - r.at(-1)[0], r[0][1] - r.at(-1)[1]) < 1e-6) r.pop(); let a = 0; r.forEach((p, i) => { const q = r[(i + 1) % r.length]; a += p[0] * q[1] - q[0] * p[1]; }); return a < 0 ? r.reverse() : r; }
