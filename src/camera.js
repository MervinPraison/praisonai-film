/* praisonai-motion camera: keyframed cameras, framing, an unclamped view, and world-fixed light.
   A camera is a list of keys [{t, yaw, pitch, c: [x,y,z] | 'follow', e, lift}] (or {keys, hide: [part ids]}).
   `e` is the half-size of the box to frame around `c` (raised by `lift`); 'follow' uses the film's follow(t) point.
   Between keys, everything eases (in-out). */

function camKeys(cam){ return Array.isArray(cam) ? cam : cam.keys; }

function camAtKeys(keys, t, follow){
  let i = 0; while (i < keys.length - 2 && t > keys[i+1].t) i++;
  const a = keys[i], b = keys[Math.min(i + 1, keys.length - 1)], k = b === a ? 0 : ease(seg(t, a.t, b.t));
  const ca = add3(a.c === 'follow' ? follow(t) : a.c, [0, 0, a.lift || 0]), cb = add3(b.c === 'follow' ? follow(t) : b.c, [0, 0, b.lift || 0]);
  return { yaw: lerp(a.yaw, b.yaw, k), pitch: lerp(a.pitch, b.pitch, k), c: lerp3(ca, cb, k), e: lerp(a.e, b.e, k) };
}

// the screen rectangle (viewBox) that frames a box of half-size e around c, at aspect VW:VH
function frameBox(c, e, VW, VH){
  const pts = []; for (const dx of [-e, e]) for (const dy of [-e, e]) for (const dz of [-e*.45, e*.45]) pts.push(P(c[0] + dx, c[1] + dy, c[2] + dz));
  const xs = pts.map(p => p[0]), ys = pts.map(p => p[1]), cx = (Math.min(...xs) + Math.max(...xs))/2, cy = (Math.min(...ys) + Math.max(...ys))/2;
  let w = (Math.max(...xs) - Math.min(...xs)) * .78, h = (Math.max(...ys) - Math.min(...ys)) * .78;
  if (w / h < VW / VH) w = h * VW / VH; else h = w * VH / VW;
  return [cx - w/2, cy - h/2, w, h];
}

// core's setCam() clamps the tilt to 6-78 deg; a film needs eye level (≈1-5 deg) and straight down too
function setView(yaw, pitch){
  YAW = yaw; PITCH = Math.max(.5, Math.min(89.5, pitch));
  const b = camBasis(YAW, PITCH); CAM_R = b.R; CAM_U = b.U; CAM_V = b.V; CAM_D = CAM_U.map(v => -v);
}

/* core's light is fixed to the VIEWER (it turns with the camera, so shadows always fall to the screen's lower left).
   In a film that cuts between angles that makes the sun jump. worldLight(az) pins it to the WORLD instead:
   shading uses L = the world light seen from the current camera, and SH is counter-turned so castShadow's own
   yaw turn lands it back on the same world direction. az = the azimuth core uses at the default view. */
function worldLight(az){
  const a = az*Math.PI/180, s0 = [SHADOW_K*Math.cos(a), SHADOW_K*Math.sin(a)];
  L = rotV(norm([-s0[0], -s0[1], 1]));
  const t = -(YAW - YAW0)*Math.PI/180, c = Math.cos(t), s = Math.sin(t);
  SH = [s0[0]*c - s0[1]*s, s0[0]*s + s0[1]*c];
}
