/* ============================================================================
   praisonai-motion core isometric SVG rendering engine (src/engine.js)
   Clean-room orthographic 3D-to-2D vector engine: camera projection, geometry
   builders, 3-band smooth shading, SVG primitive emission, and stage hosting.
   Copyright (c) 2026 PraisonAI (praisonai-motion). Private / All rights reserved.
   ============================================================================ */

/* ---------- Default Studio Palettes & Materials ---------- */
const PALS = {
  mustard: { l: '#f4b829', m: '#d49c1f', d: '#4e4a18' },
  tomato:  { l: '#ef6a4c', m: '#cf5038', d: '#4a2219' },
  mint:    { l: '#93d3b0', m: '#71b693', d: '#1f4034' },
  cobalt:  { l: '#76a0e2', m: '#5a82c6', d: '#1c2948' },
  blush:   { l: '#f3a6bb', m: '#d8869c', d: '#4b2430' },
};
const METAL   = { l: '#eef0f0', m: '#c6ccce', d: '#8f989b' };
const CLEAR   = { l: '#e4f2f4', m: '#c4dfe4', d: '#97b9c0' };
const CERAMIC = { l: '#fbfaf3', m: '#e3e0d2', d: '#bdb8a6' };
const DARK    = { l: '#55504a', m: '#3d3935', d: '#272421' };
const BOARD   = { l: '#e6e1d4', m: '#cfc8b8', d: '#aaa293' };
const WOOD    = { l: '#d9a86c', m: '#bf8a4f', d: '#8e6236' };
const INK     = '#231e16';
const SHADOW  = '#41538f';

/* ---------- Orthographic Camera & Projection ---------- */
const C = Math.cos(Math.PI / 6);
const S = Math.sin(Math.PI / 6);
const YAW0 = 45;
const PITCH0 = Math.atan(1 / Math.SQRT2) * (180 / Math.PI);
const CAM_K = Math.sqrt(1.5);
const VIEW_NAMES = ['front', 'left side', 'back', 'right side'];
const TURNS = [0, 2];

let OX = 0;
let OY = 0;
let VIEW = 0;
let RC = [0, 0];
let RCZ = 0;
let CAM_LIM = null;
let YAW = YAW0;
let PITCH = PITCH0;
let CAM_R = [0, 0, 0];
let CAM_U = [0, 0, 0];
let CAM_V = [0, 0, 0];
let CAM_D = [0, 0, 0];

function camBasis(yawDeg, pitchDeg) {
  const radYaw = yawDeg * (Math.PI / 180);
  const radPitch = pitchDeg * (Math.PI / 180);
  const cy = Math.cos(radYaw), sy = Math.sin(radYaw);
  const cp = Math.cos(radPitch), sp2 = Math.sin(radPitch);
  return {
    R: [sy, -cy, 0],
    U: [-sp2 * cy, -sp2 * sy, cp],
    V: [cp * cy, cp * sy, sp2],
  };
}

const CAM_B0 = camBasis(YAW0, PITCH0);

function setCam(yawDeg, pitchDeg) {
  if (CAM_LIM == null) {
    YAW = yawDeg;
    PITCH = Math.max(6, Math.min(78, pitchDeg));
  } else {
    YAW = Math.max(YAW0 - CAM_LIM, Math.min(YAW0 + CAM_LIM, yawDeg));
    PITCH = Math.max(15, Math.min(62, pitchDeg));
  }
  const basis = camBasis(YAW, PITCH);
  CAM_R = basis.R;
  CAM_U = basis.U;
  CAM_V = basis.V;
  CAM_D = [-basis.U[0], -basis.U[1], -basis.U[2]];
}
setCam(YAW0, PITCH0);

const camDot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

function rotV(vec) {
  const r = camDot(vec, CAM_R);
  const u = camDot(vec, CAM_U);
  const v = camDot(vec, CAM_V);
  return [
    CAM_B0.R[0] * r + CAM_B0.U[0] * u + CAM_B0.V[0] * v,
    CAM_B0.R[1] * r + CAM_B0.U[1] * u + CAM_B0.V[1] * v,
    CAM_B0.R[2] * r + CAM_B0.U[2] * u + CAM_B0.V[2] * v,
  ];
}

function yawTurn(xy) {
  const rad = (YAW - YAW0) * (Math.PI / 180);
  const cs = Math.cos(rad), sn = Math.sin(rad);
  return [xy[0] * cs - xy[1] * sn, xy[0] * sn + xy[1] * cs];
}

const rotXY = (x, y) => [x, y];
const P0 = (x, y, z) => [(x - y) * C + OX, (x + y) * S - z + OY];

function P(x, y, z) {
  const q = [x - RC[0], y - RC[1], z - RCZ];
  return [
    CAM_K * camDot(q, CAM_R) + (RC[0] - RC[1]) * C + OX,
    CAM_K * camDot(q, CAM_D) + (RC[0] + RC[1]) * S - RCZ + OY,
  ];
}

const Dv = (x, y, z) => [CAM_K * camDot([x, y, z], CAM_R), CAM_K * camDot([x, y, z], CAM_D)];
const depthOf = pt => camDot(pt, CAM_V);
const boxMid = b => [(b[0][0] + b[1][0]) * 0.5, (b[0][1] + b[1][1]) * 0.5, (b[0][2] + b[1][2]) * 0.5];

function sepOrder(p, q) {
  if (!p.box || !q.box) return 0;
  for (let axis = 0; axis < 3; axis++) {
    if (p.box[1][axis] <= q.box[0][axis] + 1e-6) return CAM_V[axis] >= 0 ? -1 : 1;
    if (q.box[1][axis] <= p.box[0][axis] + 1e-6) return CAM_V[axis] >= 0 ? 1 : -1;
  }
  return 0;
}

function byDepth(parts) {
  return parts
    .filter(Boolean)
    .sort((p, q) => sepOrder(p, q) || (depthOf(p.at || boxMid(p.box)) - depthOf(q.at || boxMid(q.box))))
    .map(p => p.svg)
    .join('');
}

const nearHalf = () => [YAW - 90, YAW + 90];
const farHalf = () => [YAW + 90, YAW + 270];

/* ---------- Formatting & Path Helpers ---------- */
const f = v => v.toFixed(1);

function pd(pts, close = true) {
  let out = 'M';
  for (let i = 0; i < pts.length; i++) {
    const q = P(pts[i][0], pts[i][1], pts[i][2]);
    if (i) out += 'L';
    out += f(q[0]) + ' ' + f(q[1]);
  }
  return close ? out + 'Z' : out;
}

function sp(pts2) {
  let out = 'M';
  for (let i = 0; i < pts2.length; i++) {
    if (i) out += 'L';
    out += f(pts2[i][0]) + ' ' + f(pts2[i][1]);
  }
  return out + 'Z';
}

/* ---------- 2D Curves & Plane Embeddings ---------- */
function arcUV(cu, cv, r, a0, a1, n = 7) {
  const out = [];
  for (let i = 0; i <= n; i++) {
    const rad = (a0 + (a1 - a0) * (i / n)) * (Math.PI / 180);
    out.push([cu + r * Math.cos(rad), cv + r * Math.sin(rad)]);
  }
  return out;
}

const rectUV = (u0, v0, u1, v1) => [[u0, v0], [u1, v0], [u1, v1], [u0, v1]];

function rrUV(u0, v0, u1, v1, r, n = 7) {
  if (r <= 0) return rectUV(u0, v0, u1, v1);
  return [
    ...arcUV(u1 - r, v0 + r, r, -90, 0, n),
    ...arcUV(u1 - r, v1 - r, r, 0, 90, n),
    ...arcUV(u0 + r, v1 - r, r, 90, 180, n),
    ...arcUV(u0 + r, v0 + r, r, 180, 270, n),
  ];
}

function ellUV(cu, cv, ru, rv, n = 24) {
  const out = new Array(n);
  for (let i = 0; i < n; i++) {
    const ang = (i / n) * Math.PI * 2;
    out[i] = [cu + ru * Math.cos(ang), cv + rv * Math.sin(ang)];
  }
  return out;
}

const PX = x => ([u, v]) => [x, u, v];
const PY = y => ([u, v]) => [u, y, v];
const PZ = z => ([u, v]) => [u, v, z];
const on = (plane, uv) => uv.map(plane);

/* ---------- 3D Vector Math & Lighting ---------- */
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [
  a[1] * b[2] - a[2] * b[1],
  a[2] * b[0] - a[0] * b[2],
  a[0] * b[1] - a[1] * b[0],
];

function norm(v) {
  const len = Math.hypot(v[0], v[1], v[2]) || 1;
  return [v[0] / len, v[1] / len, v[2] / len];
}

function avg(pts) {
  const inv = 1 / pts.length;
  let sx = 0, sy = 0, sz = 0;
  for (let i = 0; i < pts.length; i++) {
    sx += pts[i][0]; sy += pts[i][1]; sz += pts[i][2];
  }
  return [sx * inv, sy * inv, sz * inv];
}

function vis(n) {
  const r = rotV(n);
  return r[0] + r[1] + r[2] > 1e-6;
}
const facing = vis;

const SHADOW_K = 0.85;
const SHADOW_LEN = 0.45;
const AZ_MIN = 20;
const AZ_MAX = 160;
const LIN = norm([0.6, 0.2, 1]);
let L = [0, 0, 1];
let SH = [0, 0];

function setLight(deg) {
  const rad = deg * (Math.PI / 180);
  SH = [SHADOW_K * Math.cos(rad), SHADOW_K * Math.sin(rad)];
  L = norm([-SH[0], -SH[1], 1]);
}

function mix(hexA, hexB, t) {
  const c = offset => {
    const a = parseInt(hexA.slice(offset, offset + 2), 16);
    const b = parseInt(hexB.slice(offset, offset + 2), 16);
    return Math.round(a + (b - a) * t).toString(16).padStart(2, '0');
  };
  return '#' + c(1) + c(3) + c(5);
}

const matOf = hex => ({ l: hex, m: mix(hex, '#000000', 0.16), d: mix(hex, '#000000', 0.42) });
const ease = t => (t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) * 0.5);

const SOFT = 0.18;
function _smooth(edge0, edge1, x) {
  const k = Math.max(0, Math.min(1, (x - edge0) / (edge1 - edge0)));
  return k * k * (3 - 2 * k);
}

function step3(d, hi, lo, mat) {
  const a = _smooth(hi - SOFT, hi + SOFT, d);
  const b = _smooth(lo - SOFT, lo + SOFT, d);
  if (a >= 1) return mat.l;
  if (b <= 0) return mat.d;
  if (a > 0) return mix(mat.m, mat.l, a);
  if (b < 1) return mix(mat.d, mat.m, b);
  return mat.m;
}

const tone = (n, m) => step3(dot(rotV(n), L), -0.15, -0.45, m);
const toneI = (n, m) => step3(dot(rotV(n), LIN), 0.6, 0.05, m);

/* ---------- SVG Drawing Primitives ---------- */
const INK_REF_VB = 585;
let INK_K = 1;
let _clipN = 0;

const ink = (d, w = 1.0) =>
  `<path d="${d}" fill="none" stroke="${INK}" stroke-width="${w}" stroke-linejoin="round" stroke-linecap="round"/>`;
const fill = (d, c, extra = '') =>
  `<path d="${d}" fill="${c}" ${extra}/>`;
const face = (d, c) =>
  `<path d="${d}" fill="${c}" stroke="${c}" stroke-width=".7" stroke-linejoin="round"/>`;
const shape = (pts, c, w = 0.9) => fill(pd(pts), c) + (w ? ink(pd(pts), w) : '');
const line = (pts, w = 0.9) => ink(pd(pts, false), w);

function loft(ringA, ringB, colorFn, flip = false) {
  const n = ringA.length;
  const center = avg(ringA.concat(ringB));
  let svg = '';
  for (let i = 0; i < n; i++) {
    const a0 = ringA[i], a1 = ringA[(i + 1) % n];
    const b1 = ringB[(i + 1) % n], b0 = ringB[i];
    let normal = norm(cross(sub(a1, a0), sub(b0, a0)));
    if (!Number.isFinite(normal[0])) continue;
    if (dot(normal, sub(avg([a0, a1, b1, b0]), center)) < 0) normal = [-normal[0], -normal[1], -normal[2]];
    if (flip) normal = [-normal[0], -normal[1], -normal[2]];
    if (vis(normal)) svg += face(pd([a0, a1, b1, b0]), colorFn(normal));
  }
  return svg;
}

const openShell = (ringA, ringB, colorFn, contents = '') =>
  loft(ringA, ringB, colorFn, true) + contents + loft(ringA, ringB, colorFn, false);

/* Andrew's monotone chain 2D convex hull */
function hull(pts2) {
  const sorted = pts2.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const cross2 = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
  const lower = [], upper = [];
  for (let i = 0; i < sorted.length; i++) {
    const pt = sorted[i];
    while (lower.length >= 2 && cross2(lower[lower.length - 2], lower[lower.length - 1], pt) <= 0) lower.pop();
    lower.push(pt);
  }
  for (let i = sorted.length - 1; i >= 0; i--) {
    const pt = sorted[i];
    while (upper.length >= 2 && cross2(upper[upper.length - 2], upper[upper.length - 1], pt) <= 0) upper.pop();
    upper.push(pt);
  }
  lower.pop();
  upper.pop();
  return lower.concat(upper);
}

function hullInk(pts3, maxW = 1.4) {
  const h = hull(pts3.map(pt => P(pt[0], pt[1], pt[2])));
  let area2 = 0, perim = 0;
  for (let i = 0; i < h.length; i++) {
    const p = h[i], q = h[(i + 1) % h.length];
    area2 += p[0] * q[1] - q[0] * p[1];
    perim += Math.hypot(q[0] - p[0], q[1] - p[1]);
  }
  const thickness = perim ? Math.abs(area2) / perim / (INK_K * INK_REF_VB) : 0;
  return ink(sp(h), Math.min(maxW, 0.9 + 20 * thickness));
}

function box(x0, y0, z0, x1, y1, z1, mat, shadeFn = toneI, w = 0.9) {
  const faces = [
    [[0, 1, 0],  [[x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]]],
    [[1, 0, 0],  [[x1, y0, z0], [x1, y1, z0], [x1, y1, z1], [x1, y0, z1]]],
    [[0, -1, 0], [[x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1]]],
    [[-1, 0, 0], [[x0, y0, z0], [x0, y1, z0], [x0, y1, z1], [x0, y0, z1]]],
    [[0, 0, 1],  [[x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]]],
  ];
  let out = '';
  for (const [n, quad] of faces) {
    if (vis(n)) out += shape(quad, shadeFn(n, mat), w);
  }
  return out;
}

const extrude = (profileUV, x0, x1, mat, shadeFn = tone) =>
  loft(on(PX(x0), profileUV), on(PX(x1), profileUV), n => shadeFn(n, mat));

function cyl(x, y, z0, z1, r, mat, shadeFn = toneI, w = 1.2, n = 24) {
  const A = on(PZ(z0), ellUV(x, y, r, r, n));
  const B = on(PZ(z1), ellUV(x, y, r, r, n));
  return loft(A, B, nr => shadeFn(nr, mat))
    + fill(pd(B), shadeFn([0, 0, 1], mat))
    + hullInk(A.concat(B), w)
    + ink(pd(B), w * 0.8);
}

function cylX(x0, x1, y, z, r, mat, shadeFn = toneI, w = 1.1, n = 20) {
  const A = on(PX(x0), ellUV(y, z, r, r, n));
  const B = on(PX(x1), ellUV(y, z, r, r, n));
  const showB = vis([1, 0, 0]);
  const cap = showB ? B : A;
  const cn = showB ? [1, 0, 0] : [-1, 0, 0];
  return loft(A, B, nr => shadeFn(nr, mat))
    + (vis(cn) ? fill(pd(cap), shadeFn(cn, mat)) : '')
    + hullInk(A.concat(B), w)
    + (vis(cn) ? ink(pd(cap), w * 0.8) : '');
}

function rod(a, b, r0, mat, shadeFn = toneI, w = 1, r1 = r0, n = 16) {
  const axis = norm(sub(b, a));
  const ref = Math.abs(axis[2]) < 0.9 ? [0, 0, 1] : [1, 0, 0];
  const u = norm(cross(axis, ref));
  const v = cross(axis, u);
  const makeRing = (center, rad) => {
    const ring = new Array(n);
    for (let i = 0; i < n; i++) {
      const ang = (i / n) * Math.PI * 2;
      const ca = Math.cos(ang) * rad, sa = Math.sin(ang) * rad;
      ring[i] = [
        center[0] + u[0] * ca + v[0] * sa,
        center[1] + u[1] * ca + v[1] * sa,
        center[2] + u[2] * ca + v[2] * sa,
      ];
    }
    return ring;
  };
  const A = makeRing(a, r0);
  const B = makeRing(b, r1);
  const showB = vis(axis);
  const cap = showB ? B : A;
  const cn = showB ? axis : [-axis[0], -axis[1], -axis[2]];
  const capSvg = Math.max(r0, r1) > 0 ? fill(pd(cap), shadeFn(cn, mat)) + ink(pd(cap), w * 0.8) : '';
  return loft(A, B, nr => shadeFn(nr, mat)) + capSvg + hullInk(A.concat(B), w);
}

/* ---------- Projected Text, Shadows, Boards, Clipping ---------- */
function txM(origin, vecU, vecV) {
  const det = vecU[0] * vecV[1] - vecU[1] * vecV[0];
  const mag = Math.hypot(vecU[0], vecU[1]) * Math.hypot(vecV[0], vecV[1]);
  if (det <= 0.02 * mag) return `matrix(0 0 0 0 ${f(origin[0])} ${f(origin[1])})`;
  return `matrix(${vecU[0].toFixed(4)} ${vecU[1].toFixed(4)} ${vecV[0].toFixed(4)} ${vecV[1].toFixed(4)} ${f(origin[0])} ${f(origin[1])})`;
}

function tx(x, y, z, str, size, col = INK, weight = 700) {
  const o = P(x, y, z);
  return `<text transform="${txM(o, Dv(0, -1, 0), Dv(0, 0, -1))}" font-size="${size}" fill="${col}" text-anchor="middle" font-family="ui-monospace,Menlo,monospace" font-weight="${weight}" letter-spacing=".04em">${str}</text>`;
}

function txY(x, y, z, str, size, col = INK, weight = 700) {
  const o = P(x, y, z);
  return `<text transform="${txM(o, Dv(1, 0, 0), Dv(0, 0, -1))}" font-size="${size}" fill="${col}" text-anchor="middle" font-family="ui-monospace,Menlo,monospace" font-weight="${weight}" letter-spacing=".04em">${str}</text>`;
}

function clipTo(pts3, inner) {
  const id = 'k' + (++_clipN);
  return `<clipPath id="${id}"><path d="${pd(pts3)}"/></clipPath><g clip-path="url(#${id})">${inner}</g>`;
}

function castShadow(pts3, z0 = 0, clip = null) {
  const k = SHADOW_LEN / SHADOW_K;
  const [sx, sy] = yawTurn(SH);
  const projected = pts3.map(([x, y, z]) => P(x + (z - z0) * sx * k, y + (z - z0) * sy * k, z0));
  const svg = fill(sp(hull(projected)), SHADOW);
  return clip ? clipTo(clip, svg) : svg;
}

const boardTop = (x0, y0, x1, y1, h = 3, r = 5) => on(PZ(h), rrUV(x0, y0, x1, y1, r));

function board(x0, y0, x1, y1, h = 3, r = 5, mat = BOARD) {
  const A = on(PZ(0), rrUV(x0, y0, x1, y1, r));
  const B = boardTop(x0, y0, x1, y1, h, r);
  return loft(A, B, n => toneI(n, mat)) + fill(pd(B), mat.l) + ink(pd(B), 1) + hullInk(A.concat(B), 1.8);
}

const act = (name, inner, data = '') => `<g data-act="${name}" ${data}>${inner}</g>`;

/* Cutaway ghost helper (used by interactive machine scenes such as sorter) */
function xrGhost(body, mech, k, profileUV, x0, x1, mat) {
  const fF = facing([1, 0, 0]);
  const fB = facing([-1, 0, 0]);
  const r0 = on(PX(x0), profileUV);
  const r1 = on(PX(x1), profileUV);
  const far = `<g opacity="${f(0.5 * k)}">`
    + loft(r0, r1, n => mix(toneI([-n[0], -n[1], -n[2]], mat), '#f2efe7', 0.55), true)
    + (fF ? fill(pd(r0), mix(mat.d, '#f2efe7', 0.5)) : '')
    + (fB ? fill(pd(r1), mix(mat.d, '#f2efe7', 0.5)) : '')
    + '</g>';
  return far + mech + `<g opacity="${f(1 - 0.8 * k)}">${body}</g>`
    + `<g opacity="${f(0.6 * k)}">${hullInk(r0.concat(r1), 2.8)}</g>`;
}

const inkScale = svg =>
  INK_K === 1 ? svg : svg.replace(/stroke-width="([\d.]+)"/g, (_, w) => `stroke-width="${(+w * INK_K).toFixed(2)}"`);

/* ---------- Default Studio Ink & Paper Grain SVG Filter ---------- */
function filterFor(k) {
  return `<filter id="hand" x="-3%" y="-3%" width="106%" height="106%" color-interpolation-filters="sRGB">` +
    `<feTurbulence type="fractalNoise" baseFrequency="${(0.045 / k).toFixed(4)}" numOctaves="2" seed="4" result="warp"/>` +
    `<feDisplacementMap id="wob" in="SourceGraphic" in2="warp" scale="${(2.4 * k).toFixed(2)}" xChannelSelector="R" yChannelSelector="G" result="wob"/>` +
    `<feTurbulence type="fractalNoise" baseFrequency="${(0.9 / k).toFixed(4)}" numOctaves="3" seed="11" result="n1"/>` +
    `<feColorMatrix in="n1" type="matrix" values=".3 0 0 0 .84  .3 0 0 0 .84  .3 0 0 0 .84  0 0 0 0 1" result="grain"/>` +
    `<feTurbulence type="fractalNoise" baseFrequency="${(0.012 / k).toFixed(4)}" numOctaves="2" seed="7" result="n2"/>` +
    `<feColorMatrix in="n2" type="matrix" values=".3 0 0 0 .85  .3 0 0 0 .85  .3 0 0 0 .85  0 0 0 0 1" result="blot"/>` +
    `<feBlend in="wob" in2="grain" mode="multiply" result="g1"/>` +
    `<feBlend in="g1" in2="blot" mode="multiply" result="g2"/>` +
    `<feComposite in="g2" in2="wob" operator="in"/>` +
    `</filter>`;
}

/* ---------- Minimal Stage Host (`mountFigure`) ---------- */
const ENGINE_CSS = `
  :root{--paper:#f2efe7;--ink:#231e16;--muted:#857d6e;--rule:#ddd6c8}
  *{box-sizing:border-box}
  html,body{margin:0;height:100%}
  body{background-color:var(--paper);color:var(--ink);font:13px/1.4 "PM Mono",ui-monospace,Menlo,monospace;
       display:flex;flex-direction:column;align-items:center;overflow-x:hidden}
  .stage{position:relative;width:100%;max-width:760px}
  #fig{width:100%;height:auto;display:block;user-select:none;overflow:visible}
`;

if (typeof addEventListener === 'function') {
  addEventListener('error', e => {
    if (document && document.documentElement) {
      document.documentElement.dataset.errors = (document.documentElement.dataset.errors || '') + ' ' + e.message + ';';
    }
  });
}

function mountFigure(cfg) {
  document.title = cfg.title || 'praisonai-motion';
  const styleEl = document.createElement('style');
  styleEl.textContent = ENGINE_CSS;
  document.head.appendChild(styleEl);

  document.body.innerHTML =
    `<div class="stage">` +
    `<svg id="fig" role="img" aria-label="${cfg.title || 'scene'}">` +
    `<defs id="fdefs"></defs><g id="art" filter="url(#hand)"></g></svg></div>`;

  const st = cfg.state || {};
  if (!st.pal) st.pal = cfg.palette || 'cobalt';
  if (st.az == null) st.az = 105;

  const q = new URLSearchParams(location.search);
  CAM_LIM = (cfg.turn === 'full' || q.get('free') === '1') ? null : 60;
  if (PALS[q.get('pal')]) st.pal = q.get('pal');
  if (cfg.params) cfg.params(st, q);

  const [W, D, H] = cfg.size || [200, 200, 80];
  OX = 0; OY = 0;
  RC = cfg.center || [W * 0.5, D * 0.5];
  RCZ = H * 0.5;
  VIEW = 0;
  setCam(YAW0, PITCH0);

  const corners = [];
  for (const x of [0, W]) for (const y of [0, D]) for (const z of [0, H]) corners.push(P(x, y, z));
  const xs = corners.map(pt => pt[0]);
  const ys = corners.map(pt => pt[1]);
  const bw = Math.max(...xs) - Math.min(...xs);
  const bh = Math.max(...ys) - Math.min(...ys);
  const aspect = 0.75;
  const vbW = Math.max(bw / 0.74, bh / 0.88 / aspect);
  const vbH = vbW * aspect;
  OX = (vbW - bw) * 0.5 + vbW * 0.06 - Math.min(...xs);
  OY = vbH * 0.04 - Math.min(...ys);

  const svg = document.getElementById('fig');
  svg.setAttribute('viewBox', `0 0 ${f(vbW)} ${f(vbH)}`);
  INK_K = vbW / INK_REF_VB;
  document.getElementById('fdefs').innerHTML = filterFor(INK_K);

  const art = document.getElementById('art');
  const ui = { st };
  ui.render = () => {
    _clipN = 0;
    const pal = PALS[st.pal] || PALS.cobalt;
    document.documentElement.style.setProperty('--accent', pal.l);
    art.innerHTML = inkScale(cfg.scene(st, pal));
  };

  const activeSteps = new Set();
  let scheduled = false;
  let lastNow = 0;
  let fallbackTimer = 0;
  function tick() {
    if (!scheduled) return;
    scheduled = false;
    clearTimeout(fallbackTimer);
    const now = performance.now();
    const dt = Math.max(0, Math.min(0.05, (now - lastNow) / 1000));
    lastNow = now;
    for (const fn of [...activeSteps]) {
      if (fn(dt) === false) activeSteps.delete(fn);
    }
    ui.render();
    if (activeSteps.size) schedule();
  }
  function schedule() {
    if (scheduled) return;
    scheduled = true;
    requestAnimationFrame(tick);
    fallbackTimer = setTimeout(tick, 60);
  }
  ui.animate = stepFn => {
    if (!activeSteps.size && !scheduled) lastNow = performance.now();
    activeSteps.add(stepFn);
    schedule();
  };
  ui.invalidate = () => schedule();
  ui.flash = () => {};
  ui.camTo = (y, p) => { setCam(y, p); ui.render(); };

  if (q.has('yaw') || q.has('pitch')) {
    setCam(+(q.get('yaw') ?? YAW0), +(q.get('pitch') ?? PITCH0));
  }
  window.__st = st;
  setLight(st.az);
  ui.render();
  return ui;
}
