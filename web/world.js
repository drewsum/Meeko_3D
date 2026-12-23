// The room: geometry with baked light, live sun, reflections, collision, and the things he can knock about.
import * as THREE from 'three';
import { light, LIGHT, get, getPack, retry, VER } from './cat.js';
export const SUN = new THREE.Vector3(-.80, .62, .30).normalize(), SUNCOL = new THREE.Color(4.1, 3.4, 2.4), clamp = THREE.MathUtils.clamp;
const cuts = { value: Array.from({ length: 10 }, () => new THREE.Vector4(0, -9, 0, 0)) };       // spheres standing in for the cat's body, for contact shading
const env = { value: null }, bounds = [{ value: new THREE.Vector3() }, { value: new THREE.Vector3() }], envPos = { value: new THREE.Vector3(.2, 1.15, .5) }; export { cuts, env };
const vert = /* glsl */`in vec4 nor, col; in vec2 lm; centroid out vec3 vW, vN, vC; centroid out vec2 vU, vL; void main() { vec4 w = modelMatrix * vec4(position, 1.); vW = w.xyz; vN = mat3(modelMatrix) * nor.xyz; vC = col.rgb; vU = uv; vL = lm; gl_Position = projectionMatrix * viewMatrix * w; }`;
const frag = /* glsl */`${LIGHT} centroid in vec3 vW, vN, vC; centroid in vec2 vU, vL; out vec4 o; uniform sampler2D map, nmap, lmap; uniform float rough, nscale, spec, lmRange, glow, through; uniform samplerCube env; uniform vec3 bmin, bmax, envPos; uniform vec4 cuts[10];
void main() {
  vec3 N = normalize(vN), G, V = normalize(cameraPosition - vW); if (dot(N, V) < 0. && through > 0.) N = -N; G = N; vec3 c = vC;
  #ifdef MAP
  c *= texture(map, vU).rgb;
  #endif
  if (glow > 0.) { o = vec4(c * glow, 1.); return; }
  #ifdef NMAP
  vec3 dp1 = dFdx(vW), dp2 = dFdy(vW); vec2 d1 = dFdx(vU), d2 = dFdy(vU); vec3 a = cross(dp2, N), b = cross(N, dp1), T = a * d1.x + b * d2.x, B = a * d1.y + b * d2.y; float k = 1. / sqrt(max(dot(T, T), dot(B, B)) + 1e-20); vec3 m = texture(nmap, vU).xyz * 2. - 1.; m.xy *= nscale; N = normalize(T * k * m.x + B * k * m.y + N * m.z);
  #endif
  #ifdef BAKED
  vec3 E = texture(lmap, vL).rgb * lmRange; float bend = 1. + dot(N - G, normalize(vec3(-.55, .8, .1))) * .9; E *= bend;
  #else
  vec3 E = irr(N);
  #endif
  float occ = 1.; for (int i = 0; i < 10; i++) { vec3 d = cuts[i].xyz - vW; float l = length(d), r = cuts[i].w; if (r > 0.) occ *= 1. - clamp(max(dot(G, d / l) * .8 + .2, 0.) * r * r / (l * l), 0., .86); }
  E *= occ; float nl = dot(N, sunDir), v = 0.; if (through > 0.) v = sunVis(vW + G * .004); else if (dot(G, sunDir) > 0.) v = sunVis(vW + G * .008);
  vec3 col = c * (E + sunCol * .3183 * v * (max(nl, 0.) + through * max(-nl, 0.) * .55 + through * .12));
  float nv = max(dot(N, V), 1e-3), F = (.04 + (1. - rough) * .96 * pow(1. - nv, 5.) * .55) * spec; vec3 R = reflect(-V, N), inv = 1. / R, t1 = (bmin - vW) * inv, t2 = (bmax - vW) * inv, tm = max(t1, t2); float t = min(tm.x, min(tm.y, tm.z)); vec3 dir = vW + R * t - envPos; dir.x = -dir.x;
  col += textureLod(env, dir, rough * 6.2).rgb * F * mix(occ, 1., .15) * clamp(dot(E, vec3(.5)) * 3., .15, 1.);
  vec3 H = normalize(V + sunDir); float al = rough * rough, nh = max(dot(N, H), 0.), q = nh * nh * (al * al - 1.) + 1.; col += sunCol * v * max(nl, 0.) * spec * .04 * al * al / (3.14 * q * q) * .25;
  o = vec4(col, 1.);
}`;
const uni = u => ({ map: { value: null }, nmap: { value: null }, lmap: { value: null }, rough: { value: 1 }, nscale: { value: 1 }, spec: { value: 1 }, lmRange: { value: 1 }, glow: { value: 0 }, through: { value: 0 }, env, bmin: bounds[0], bmax: bounds[1], envPos, cuts, ...light, ...u });

export async function loadWorld(maxAniso) {
  const BYTES = { pos: 4, nor: 1, uv: 4, lm: 2, col: 1, idx: 4 }, [j, buf] = await getPack('room', m => Math.max(...m.groups.flatMap(g => Object.entries(BYTES).map(([k, n]) => g[k][0] + g[k][1] * n)))), TL = new THREE.TextureLoader();
  const tex = async (n, srgb, rep = true) => { const t = await retry(() => TL.loadAsync('assets/' + n + VER)); t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; if (rep) t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = maxAniso; return t; };
  const lmap = await tex('lightmap.webp', true, false); lmap.flipY = false; lmap.generateMipmaps = false; lmap.minFilter = THREE.LinearFilter; lmap.anisotropy = 1; const lmRange = (await get('assets/lightmap.json' + VER, r => r.json())).range;
  bounds[0].value.set(...j.bounds[0]); bounds[1].value.set(...j.bounds[1]); light.winX.value = j.bounds[0][0] - .11; j.windows.forEach((w, i) => light.win.value[i].set(w[0] - .05, w[1] + .05, w[2] - .05, w[3] + .05)); const group = new THREE.Group(), depth = new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, side: THREE.DoubleSide, vertexShader: 'void main(){gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: 'out vec4 o;void main(){o=vec4(1.);}' });
  await Promise.all(j.groups.map(async g => {
    const ge = new THREE.BufferGeometry(), at = (T, k, n, norm) => new THREE.BufferAttribute(new T(buf, g[k][0], g[k][1]), n, norm); ge.setAttribute('position', at(Float32Array, 'pos', 3)); ge.setAttribute('nor', at(Int8Array, 'nor', 4, true)); ge.setAttribute('uv', at(Float32Array, 'uv', 2)); ge.setAttribute('lm', at(Uint16Array, 'lm', 2, true)); ge.setAttribute('col', at(Uint8Array, 'col', 4, true)); ge.setIndex(at(Uint32Array, 'idx', 1));
    const def = { BAKED: 1 }, u = uni({ lmap: { value: lmap }, lmRange: { value: lmRange }, rough: { value: g.rough }, nscale: { value: g.nscale }, spec: { value: g.spec }, glow: { value: g.mat === 'glow' ? 1.6 : 0 }, through: { value: g.mat === 'curtain' ? .9 : g.mat === 'leaf' ? .7 : 0 } });
    if (g.tex) { u.map = { value: await tex('tex/' + g.tex + '.jpg', true) }; def.MAP = 1; } if (g.nscale > 0) { u.nmap = { value: await tex('tex/' + g.tex + '_n.jpg', false) }; def.NMAP = 1; }
    const m = new THREE.Mesh(ge, new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: vert, fragmentShader: frag, uniforms: u, defines: def })); m.castShadow = g.mat !== 'glow'; m.customDepthMaterial = depth; m.name = g.mat; m.matrixAutoUpdate = false; group.add(m);
  }));
  const gt = await tex('tex/garden.jpg', true); const out = new THREE.Mesh(new THREE.PlaneGeometry(44, 22), new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, uniforms: { t: { value: gt } }, vertexShader: 'out vec2 u;void main(){u=uv;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: 'in vec2 u;uniform sampler2D t;out vec4 o;void main(){o=vec4(textureLod(t,u,1.5).rgb*.85,1.);}' })); out.position.set(-24, 5.2, 4); out.rotation.y = Math.PI / 2; group.add(out);
  return new World(j, group);
}

const MESH = { };
function lathe(pts, seg = 36) { const g = new THREE.LatheGeometry(pts.map(p => new THREE.Vector2(...p)), seg); return g; }
MESH.mug = () => { const a = lathe([[0, -.045], [.034, -.045], [.038, -.040], [.040, .045], [.0375, .046], [.0355, .043], [.034, -.036], [0, -.038]]), h = new THREE.TorusGeometry(.024, .005, 10, 20, Math.PI); h.rotateZ(-Math.PI / 2); h.translate(.038, 0, 0); return [a, h]; };
MESH.vase = () => [lathe([[0, -.095], [.035, -.095], [.052, -.06], [.058, -.02], [.045, .03], [.024, .062], [.022, .08], [.030, .095], [.027, .095], [.019, .08], [.020, .06], [0, .05]])];
MESH.ball = r => [new THREE.SphereGeometry(r, 32, 24)]; MESH.yarn = r => { const o = [new THREE.SphereGeometry(r * .95, 24, 16)]; for (let i = 0; i < 26; i++) { const t = new THREE.TorusGeometry(r * .97, r * .045, 6, 36); t.applyQuaternion(new THREE.Quaternion().random()); o.push(t); } return o; };
MESH.mouse = r => { const b = new THREE.SphereGeometry(r, 20, 14); b.scale(.85, .75, 1.5); const o = [b]; for (const s of [-1, 1]) { const e = new THREE.SphereGeometry(r * .36, 12, 8); e.scale(1, 1, .4); e.translate(s * r * .5, r * .6, r * .7); o.push(e); } const t = new THREE.TubeGeometry(new THREE.CatmullRomCurve3([[0, 0, -r * 1.4], [r * .5, 0, -r * 2.3], [-r * .3, 0, -r * 3.2], [r * .3, 0, -r * 4]].map(p => new THREE.Vector3(...p))), 20, .0022, 6); o.push(t); return o; };
function merge(list) { const P = [], N = [], U = [], I = []; let n = 0; for (const g of list) { P.push(...g.attributes.position.array); N.push(...g.attributes.normal.array); U.push(...g.attributes.uv.array); for (const i of g.index.array) I.push(i + n); n += g.attributes.position.count; } const o = new THREE.BufferGeometry(); o.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); const a = new Float32Array(n * 4); for (let i = 0; i < n; i++) a.set([N[i * 3], N[i * 3 + 1], N[i * 3 + 2], 0], i * 4); o.setAttribute('nor', new THREE.BufferAttribute(a, 4)); o.setAttribute('uv', new THREE.Float32BufferAttribute(U, 2)); o.setIndex(I); return o; }

export class World {
  constructor(j, group) {
    this.solids = j.solids; this.camSolids = [...j.solids, ...j.camera]; this.group = group; this.json = j; this.probes = []; this.props = []; this.onHit = () => {};
    for (const p of j.props) {
      const s = p.s || 1, r = p.r || (p.kind === 'mug' ? .043 : .052) * s, h = p.kind === 'mug' ? .046 : p.kind === 'vase' ? .095 * s : r * (p.kind === 'mouse' ? .75 : 1), c = new THREE.Color('#' + p.col), g = merge(MESH[p.kind](r)); if (s !== 1) g.scale(s, s, s); const n = g.attributes.position.count, col = new Float32Array(n * 4); for (let i = 0; i < n; i++) col.set([c.r, c.g, c.b, 1], i * 4); g.setAttribute('col', new THREE.BufferAttribute(col, 4)); g.setAttribute('lm', new THREE.BufferAttribute(new Float32Array(n * 2), 2));
      const sh = { value: Array.from({ length: 9 }, () => new THREE.Vector3()) }, hard = p.kind === 'mug' || p.kind === 'vase', m = new THREE.Mesh(g, new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: vert, fragmentShader: frag, side: THREE.DoubleSide, uniforms: { ...uni({ rough: { value: hard ? .22 : .85 }, spec: { value: hard ? 1.2 : .2 }, through: { value: .001 } }), sh } })); m.castShadow = true; m.customDepthMaterial = new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, side: THREE.DoubleSide, vertexShader: 'void main(){gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: 'out vec4 o;void main(){o=vec4(1.);}' });
      m.position.set(p.pos[0], this.groundAt(p.pos[0], p.pos[2], p.pos[1] + .03, 0) + h, p.pos[2]); this.group.add(m); this.props.push({ m, r, h, hard, kind: p.kind, v: new THREE.Vector3(), w: new THREE.Vector3(), sleep: true, up: true, sh, home: m.position.clone(), out: 0 });
    }
  }
  groundAt(x, z, y, pad = 0) { let b = -1; for (const s of this.solids) if (s.top && s.max[1] <= y && s.max[1] > b && x >= s.min[0] - pad && x <= s.max[0] + pad && z >= s.min[2] - pad && z <= s.max[2] + pad) b = s.max[1]; return b; }
  solidAt(x, z, y, pad = 0) { let r = null; for (const s of this.solids) if (s.top && s.max[1] <= y && (!r || s.max[1] > r.max[1]) && x >= s.min[0] - pad && x <= s.max[0] + pad && z >= s.min[2] - pad && z <= s.max[2] + pad) r = s; return r; }
  // push a vertical pill out of anything solid; returns the correction
  resolve(x, z, r, y0, y1, out) { out.x = out.z = 0; for (const s of this.solids) { if (s.max[1] <= y0 || s.min[1] >= y1) continue; const cx = clamp(x + out.x, s.min[0], s.max[0]), cz = clamp(z + out.z, s.min[2], s.max[2]); let dx = x + out.x - cx, dz = z + out.z - cz, d = Math.hypot(dx, dz); if (d >= r) continue; if (d > 1e-5) { out.x += dx / d * (r - d); out.z += dz / d * (r - d); } else { const e = [[x + out.x - s.min[0], -1, 0], [s.max[0] - x - out.x, 1, 0], [z + out.z - s.min[2], 0, -1], [s.max[2] - z - out.z, 0, 1]].sort((a, b) => a[0] - b[0])[0]; out.x += e[1] * (e[0] + r); out.z += e[2] * (e[0] + r); } } return out; }
  blocked(x, y, z, r, ig) { for (const s of this.solids) { if (s === ig) continue; if (x > s.min[0] - r && x < s.max[0] + r && z > s.min[2] - r && z < s.max[2] + r && y > s.min[1] && y < s.max[1]) return true; } return false; }
  ray(o, d, max, pad) { let t = max; for (const s of this.camSolids) { let a = 0, b = t; for (let i = 0; i < 3 && a <= b; i++) { const k = i ? (i > 1 ? 'z' : 'y') : 'x', p = o[k], q = d[k], lo = s.min[i] - pad, hi = s.max[i] + pad; if (Math.abs(q) < 1e-6) { if (p < lo || p > hi) a = 1e9; } else { let u = (lo - p) / q, v = (hi - p) / q; if (u > v) [u, v] = [v, u]; a = Math.max(a, u); b = Math.min(b, v); } } if (a <= b && a > 0 && a < t) t = a; } return t; }
  // light probes: small cube captures turned into spherical harmonics
  captureProbes(renderer, scene) {
    const N = 16, rt = new THREE.WebGLCubeRenderTarget(N, { type: THREE.FloatType }), cc = new THREE.CubeCamera(.03, 40, rt), px = new Float32Array(N * N * 4), B = this.json.bounds; scene.add(cc);
    for (const y of [.22, .62, 1.1, 1.75, 2.2]) for (let i = 0; i < 6; i++) for (let k = 0; k < 5; k++) {
      const x = B[0][0] + .35 + (B[1][0] - B[0][0] - .7) * i / 5, z = B[0][2] + .30 + (B[1][2] - B[0][2] - .6) * k / 4; if (this.solids.some(s => x > s.min[0] - .06 && x < s.max[0] + .06 && y > s.min[1] - .03 && y < s.max[1] + .06 && z > s.min[2] - .06 && z < s.max[2] + .06)) continue;
      cc.position.set(x, y, z); cc.update(renderer, scene); const sh = Array.from({ length: 9 }, () => new THREE.Vector3()); let W = 0;
      for (let f = 0; f < 6; f++) { renderer.readRenderTargetPixels(rt, 0, 0, N, N, px, f); for (let a = 0; a < N * N; a++) { const u = (a % N + .5) / N * 2 - 1, v = 1 - ((a / N | 0) + .5) / N * 2, w = 4 / Math.pow(1 + u * u + v * v, 1.5), d = new THREE.Vector3(...[[-1, v, -u], [1, v, u], [-u, 1, -v], [-u, -1, v], [-u, v, 1], [u, v, -1]][f]).normalize(); const c = [px[a * 4], px[a * 4 + 1], px[a * 4 + 2]].map(q => Math.min(q, 12)), b = [.282095, .488603 * d.y, .488603 * d.z, .488603 * d.x, 1.092548 * d.x * d.y, 1.092548 * d.y * d.z, .315392 * (3 * d.z * d.z - 1), 1.092548 * d.x * d.z, .546274 * (d.x * d.x - d.y * d.y)]; for (let q = 0; q < 9; q++) { sh[q].x += c[0] * b[q] * w; sh[q].y += c[1] * b[q] * w; sh[q].z += c[2] * b[q] * w; } W += w; } }
      sh.forEach(q => q.multiplyScalar(4 * Math.PI / W / Math.PI)); this.probes.push({ p: new THREE.Vector3(x, y, z), sh });
    }
    scene.remove(cc); rt.dispose(); for (const o of this.props) this.probe(o.m.position, o.sh.value);
  }
  probe(p, out, k = 1) { let W = 0; const t = this._t ||= Array.from({ length: 9 }, () => new THREE.Vector3()); t.forEach(q => q.set(0, 0, 0)); for (const b of this.probes) { const dx = b.p.x - p.x, dy = (b.p.y - p.y) * 1.3, dz = b.p.z - p.z, w = Math.exp(-(dx * dx + dy * dy + dz * dz) / .38) + 1e-9; W += w; for (let i = 0; i < 9; i++) t[i].addScaledVector(b.sh[i], w); } for (let i = 0; i < 9; i++) out[i].lerp(t[i].divideScalar(W), k); }
  update(dt, cat) {                                            // loose objects: spheres with tumbling
    for (const o of this.props) {
      const p = o.m.position; for (const c of cat) { const dx = p.x - c.x, dy = p.y - c.y, dz = p.z - c.z, R = c.w + o.r, d = Math.hypot(dx, dz); if (d < R && Math.abs(dy) < c.w + o.h && d > 1e-4) { const push = R - d; p.x += dx / d * push * .6; p.z += dz / d * push * .6; const s = Math.min(1.6, push / Math.max(dt, .005) * .30); o.v.x += dx / d * s * .5; o.v.z += dz / d * s * .5; o.sleep = false; } }
      if (o.sleep) continue; const st = Math.ceil(dt / .008), h = dt / st;
      for (let i = 0; i < st; i++) {
        o.v.y -= 9.8 * h; p.addScaledVector(o.v, h); const rad = o.up ? o.h : o.r; const g = this.groundAt(p.x, p.z, p.y - rad + .035, 0); o.air = true;
        if (p.y - rad < g) { p.y = g + rad; if (o.v.y < -.5) { this.onHit(o, -o.v.y); o.v.y *= -(o.kind === 'ball' ? .55 : .22); if (o.hard && o.v.y > .12) { o.w.set(Math.random() - .5, Math.random() - .5, Math.random() - .5).multiplyScalar(9); } } else o.v.y = 0; o.air = false; const fr = Math.exp(-h * (o.kind === 'ball' ? .7 : o.up ? 7 : 2.4)); o.v.x *= fr; o.v.z *= fr; }
        const c = this.resolve(p.x, p.z, o.r, p.y - rad + .03, p.y + rad, this._c ||= {}); if (c.x || c.z) { p.x += c.x; p.z += c.z; const l = Math.hypot(c.x, c.z), nx = c.x / l, nz = c.z / l, vn = o.v.x * nx + o.v.z * nz; if (vn < 0) { if (vn < -.6) this.onHit(o, -vn); o.v.x -= nx * vn * 1.5; o.v.z -= nz * vn * 1.5; } }
        if (o.hard && o.up && o.air && o.v.y < -.6) { o.up = false; o.w.set(o.v.z, .4, -o.v.x).multiplyScalar(7).add(new THREE.Vector3(3, 0, 2)); }
      }
      const q = new THREE.Quaternion(), roll = !o.air && !(o.hard && o.up) && o.kind !== 'mouse'; if (roll) o.w.set(o.v.z, 0, -o.v.x).divideScalar(o.r); if (!(o.up && o.hard) && (roll || o.air)) { const a = o.w.length(); if (a > .01) o.m.quaternion.premultiply(q.setFromAxisAngle(o.w.clone().divideScalar(a), a * dt)); }
      if (o.hard && !o.up && !o.air) { const ax = new THREE.Vector3(0, 1, 0).applyQuaternion(o.m.quaternion), fl = ax.clone().setY(0); if (fl.lengthSq() < .01) fl.set(1, 0, 0); q.setFromUnitVectors(ax, fl.normalize()); o.m.quaternion.premultiply(new THREE.Quaternion().slerp(q, 1 - Math.exp(-dt * 14))); }
      if (o.v.lengthSq() < 4e-4 && !o.air) { o.sleep = true; o.v.set(0, 0, 0); } this.probe(p, o.sh.value, .3);
    }
  }
}
