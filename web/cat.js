// Meeko: loads the model, builds the skeleton, and draws skin, fur and eyes.
import * as THREE from 'three';

export const light = {   // shared by every custom material; main.js keeps it up to date
  sunDir: { value: new THREE.Vector3(.5, .7, .5).normalize() }, sunCol: { value: new THREE.Color(3, 2.7, 2.2) },
  shadowTex: { value: null }, shadowMat: { value: new THREE.Matrix4() }, win: { value: [new THREE.Vector4(-99, 99, -99, 99), new THREE.Vector4(-99, 99, -99, 99)] }, winX: { value: -99 }, /* window openings: z0, z1, y0, y1 */ sh: { value: Array.from({ length: 9 }, () => new THREE.Vector3()) },
};
export const LIGHT = /* glsl */`
uniform vec3 sunDir, sunCol, sh[9]; uniform highp sampler2DShadow shadowTex; uniform mat4 shadowMat; uniform vec4 win[2]; uniform float winX;
vec3 irr(vec3 n) {
  return max(vec3(0.), .886227 * sh[0] + 1.023328 * (sh[1] * n.y + sh[2] * n.z + sh[3] * n.x)
    + .858086 * (sh[4] * n.x * n.y + sh[5] * n.y * n.z + sh[7] * n.x * n.z) + sh[6] * (.743125 * n.z * n.z - .247708) + .429043 * sh[8] * (n.x * n.x - n.y * n.y));
}
float hash(vec2 p) { return fract(52.9829189 * fract(dot(p, vec2(.06711056, .00583715)))); }
float sunVis(vec3 w) {
  if (w.x > winX + .15) { vec3 h = w + sunDir * ((winX - w.x) / sunDir.x); if (!((h.z > win[0].x && h.z < win[0].y || h.z > win[1].x && h.z < win[1].y) && h.y > win[0].z && h.y < win[0].w)) return 0.; }   // sun only comes in through the glass
  vec3 c = (shadowMat * vec4(w, 1.)).xyz; if (any(lessThan(c, vec3(0.))) || any(greaterThan(c, vec3(1.)))) return 1.;
  float s = 0., a = hash(gl_FragCoord.xy) * 6.283; vec2 t = 2.2 / vec2(textureSize(shadowTex, 0));
  for (int i = 0; i < 5; i++) { float r = sqrt((float(i) + .5) / 5.), h = float(i) * 2.4 + a; s += texture(shadowTex, vec3(c.xy + vec2(cos(h), sin(h)) * r * t, c.z - .0004)); }
  return s * .2;
}`;
// Meeko is small. The model, skeleton and poses are built at average-cat size and shrunk by this much in the room.
export const SIZE = .80;
const BONES = /* glsl */`
uniform highp sampler2D boneTex; in vec4 bi, bw;
mat4 bone(float i) { int s = textureSize(boneTex, 0).x, j = int(i + .5) * 4, x = j % s, y = j / s;
  return mat4(texelFetch(boneTex, ivec2(x, y), 0), texelFetch(boneTex, ivec2(x + 1, y), 0), texelFetch(boneTex, ivec2(x + 2, y), 0), texelFetch(boneTex, ivec2(x + 3, y), 0)); }
mat4 skin() { return bone(bi.x) * bw.x + bone(bi.y) * bw.y + bone(bi.z) * bw.z + bone(bi.w) * bw.w; }`;

// One strand: a bent ribbon that always faces the camera. t runs root to tip.
const STRAND = /* glsl */`
in vec4 sPos, sNor, sDir, sClv; uniform vec3 sway; uniform float size, gravity, widthMul; uniform float floorY;
vec3 strand(mat4 B, float t, out vec3 root, out vec3 n) {
  mat3 R = mat3(B); root = (B * vec4(sPos.xyz, 1.)).xyz; n = normalize(R * sNor.xyz); vec3 d = normalize(R * sDir.xyz); float L = sPos.w * size, soft = max(sNor.w, 0.);
  float r = sClv.w; vec3 b = cross(n, d);
  vec3 o = L * (normalize(d + n * .55) * (t - .5 * t * t) + normalize(d - n * .18 + b * r * .22) * .5 * t * t);
  o += (vec3(0., -gravity * soft, 0.) + sway * soft) * L * t * t;
  float h = dot(o, n), lim = L * t * .10; o += n * max(0., lim - h);
  o += R * sClv.xyz * .02 * sDir.w * smoothstep(.0, 1., t);
  o += (b * sin(t * 5. + r * 9.) + n * cos(t * 4. + r * 17.)) * L * (.018 + .030 * soft) * t;
  o.y = max(o.y, floorY + .001 - root.y);
  return root + o;
}`;

const furVert = /* glsl */`
${BONES} ${STRAND}
in vec4 sC0, sC1; uniform float px, fine, spread; out vec3 vW, vN, vT, vC; out float vt, vR, vSoft;
vec3 lin(vec3 c) { return pow(c, vec3(2.2)); }
void main() {
  mat4 B = skin(); float kid = position.z; vec3 h = fract(sin(vec3(dot(sPos.xyz, vec3(419.2, 371.9, 213.7)) + kid * 17.31) + vec3(0., 2.1, 4.2)) * 43758.5453);
  float t = position.y, tl = t * mix(1., .72 + .36 * h.z, step(.5, kid)); vec3 root, n; vec3 p = strand(B, tl, root, n), q = strand(B, tl + .06, root, n); vec3 T = normalize(q - p);
  // one stored strand is drawn as several fine hairs: each gets its own root beside the first and fans out a little
  if (fine < 1.) { vec3 a = normalize(cross(n, T)), b = cross(T, a); p += (a * (h.x - .5) + b * (h.y - .5) * .6) * spread * (.45 + 1.1 * t); }
  vec4 v = viewMatrix * vec4(p, 1.); vec3 Tv = mat3(viewMatrix) * T; vec2 s = normalize(vec2(-Tv.y, Tv.x) + 1e-5);
  float w = sC0.w * .0005 * mix(size, 1., .5) * widthMul * fine * (1. - .85 * t * t), m = -v.z * px * mix(.30, .42, smoothstep(.55, 1., fine)); w = max(w, m * (1. - .4 * t));
  v.xy += s * position.x * w * .5; gl_Position = projectionMatrix * v;
  vW = p; vN = n; vT = T; vt = t; vR = sC1.w; vSoft = max(sNor.w, 0.); vC = mix(lin(sC0.rgb), lin(sC1.rgb), smoothstep(.15, .85, t));
}`;
const furFrag = /* glsl */`
${LIGHT}
in vec3 vW, vN, vT, vC; in float vt, vR, vSoft; out vec4 o;
void main() {
  float ft = clamp(vt, 0., 1.); vec3 T = normalize(vT), V = normalize(cameraPosition - vW), N = normalize(vN), L = sunDir;
  vec3 Nf = normalize(N * .8 + (V - T * dot(V, T)) * .35);
  float tl = dot(T, L), tv = dot(T, V), sl = sqrt(max(0., 1. - tl * tl)), sv = sqrt(max(0., 1. - tv * tv));
  float occ = mix(mix(.62, .34, clamp(vSoft * 1.6, 0., 1.)), 1., pow(ft, .8));
  occ = mix(occ, 1., .6 * dot(vC, vec3(.333)));   // light bounces around inside white fur, so it hardly darkens toward the skin
  float vis = sunVis(vW + N * .010 + L * .012) * occ;
  float dif = mix(clamp(dot(Nf, L) * .75 + .25, 0., 1.), sl * clamp(dot(N, L) * .5 + .5, 0., 1.), .35);
  float sh1 = (vR - .5) * .16, c1 = sl * sv - tl * tv;
  float s1 = pow(clamp(cos(acos(clamp(c1, -1., 1.)) - .10 + sh1), 0., 1.), 70.), s2 = pow(clamp(cos(acos(clamp(c1, -1., 1.)) + .16 + sh1), 0., 1.), 16.);
  float back = pow(clamp(dot(-V, L), 0., 1.), 5.) * ft;
  vec3 c = max(vC, vec3(0.)), amb = irr(normalize(Nf + vec3(0., .15, 0.))) * occ;
  vec3 col = c * amb * (1. + .35 * dot(c, vec3(.333))) + c * sunCol * vis * dif * .3183 * 1.15;
  col += sunCol * vis * clamp(dot(N, L) + .35, 0., 1.) * (s1 * .003 + s2 * .07 * c) + c * sunCol * vis * back * .5;
  float a1 = pow(sv, 12.) * ft; col += amb * .012 * a1;
  o = vec4(col, 1.);
}`;
const skinVert = /* glsl */`${BONES} in vec4 mNor, mCol; uniform float inflate; out vec3 vW, vN; out vec4 vC;
void main() { mat4 B = skin(); vN = normalize(mat3(B) * mNor.xyz); vec4 p = B * vec4(position, 1.); p.xyz += vN * inflate; vW = p.xyz; vC = vec4(pow(mCol.rgb, vec3(2.2)), mCol.a); gl_Position = projectionMatrix * viewMatrix * p; }`;
const skinFrag = /* glsl */`${LIGHT} in vec3 vW, vN; in vec4 vC; out vec4 o;
void main() { vec3 N = normalize(vN), V = normalize(cameraPosition - vW); if (!gl_FrontFacing) N = -N; float nose = vC.a, v = sunVis(vW + N * .01 + sunDir * .01);
  vec3 b = N + nose * .25 * (vec3(hash(floor(vW.xy * 3500.)), hash(floor(vW.yz * 3500.) + 7.), hash(floor(vW.xz * 3500.) + 3.)) - .5); b = normalize(b); vec3 H = normalize(V + sunDir), R = reflect(-V, b);
  vec3 col = vC.rgb * (irr(N) * mix(.5, .7, nose) + sunCol * v * max(dot(N, sunDir), 0.) * .3183 * mix(.6, 1., nose));
  col += nose * (pow(max(dot(b, H), 0.), 28.) * sunCol * v * .07 + irr(R) * (.018 + .10 * pow(1. - max(dot(b, V), 0.), 4.)));
  o = vec4(col, 1.); }`;
const eyeVert = /* glsl */`out vec3 vP, vW, vN, vCam; uniform mat4 invW; void main() { vP = normalize(position); vec4 w = modelMatrix * vec4(position, 1.); vW = w.xyz; vN = normalize(mat3(modelMatrix) * position); vCam = (inverse(modelMatrix) * vec4(cameraPosition, 1.)).xyz; gl_Position = projectionMatrix * viewMatrix * w; }`;
const eyeFrag = /* glsl */`${LIGHT} in vec3 vP, vW, vN, vCam; out vec4 o; uniform vec2 gaze; uniform float blink, pupil, side; uniform samplerCube env;
float n1(float x) { float i = floor(x), f = fract(x); f = f * f * (3. - 2. * f); return mix(fract(sin(i * 127.1) * 43758.5), fract(sin((i + 1.) * 127.1) * 43758.5), f); }
void main() {
  vec3 P = normalize(vP), V = normalize(vCam - vP), W = normalize(cameraPosition - vW), N = normalize(vN); float v = sunVis(vW + N * .012 + sunDir * .01);
  vec2 q = vec2(P.x / .93, (P.y + .055) / .62); float open = 1. - blink;
  float up = .62 * sqrt(max(0., 1. - q.x * q.x)), lo = -up; float top = mix(lo + .02, up * .80 - .10 * q.x * side, open), y = P.y + .055;      // eyelids: the almond closes from above
  float e = min(top - y, y - lo) ; e = min(e, .12 * (1. - abs(q.x)) * 9.); float aa = fwidth(e) + .004;
  vec3 R = refract(-V, P, 1. / 1.33), I = P + R * (.36 / max(.2, -R.z)); I.xy -= gaze * .8;                                // iris sits behind the cornea
  float r = length(I.xy) / .80, a = atan(I.y, I.x); float fib = n1(a * 26. + 40.) * .5 + n1(a * 61. + 90.) * .3 + n1(a * 13. + r * 5. + 20.) * .4;
  vec3 iris = 1.45 * mix(vec3(.30, .40, .12), vec3(.50, .60, .23), smoothstep(.35, .80, r)) * (.62 + .60 * fib); iris = mix(iris, vec3(.035, .045, .018), smoothstep(.80, 1.0, r));
  iris *= 1. - .35 * smoothstep(-.1, .6, I.y);
  float pw = mix(.10, .62, pupil), ph = mix(.52, .64, pupil); float pd = length(I.xy / vec2(pw, ph)) - 1.; vec3 c = mix(vec3(.002), iris, smoothstep(-.03, .05, pd));
  float lidShade = smoothstep(-.02, .34, top - y); vec3 E = irr(N);
  c = c * (E * 1.05 + .008 + sunCol * v * max(dot(N, sunDir) * .7 + .3, 0.) * .3) * mix(.30, 1., lidShade);
  vec3 rf = reflect(-W, N); float F = .025 + .975 * pow(1. - max(dot(W, N), 0.), 5.); vec3 H = normalize(W + sunDir);
  c += textureLod(env, vec3(-rf.x, rf.yz), 0.).rgb * F * mix(.4, 1., lidShade) * .6 + sunCol * v * pow(max(dot(N, H), 0.), 900.) * 2.;
  vec3 lid = mix(vec3(.020, .013, .011), vec3(.075, .040, .036), smoothstep(-.05, 0., e)); float wet = pow(max(dot(N, H), 0.), 60.);
  vec3 lc = lid * (E + sunCol * v * max(dot(N, sunDir), 0.) * .3) + wet * v * sunCol * .01;
  o = vec4(mix(lc, c, smoothstep(0., aa * 1.5, e)), 1.);
}`;
const depthFrag = `out vec4 o; void main() { o = vec4(1.); }`;

// Downloads get a few tries: one dropped request on weak Wi-Fi shouldn't stop the game.
export async function retry(f, n = 4) { for (let i = 1; ; i++) try { return await f(); } catch (e) { if (i >= n) throw new Error(e?.message || 'a file did not download'); await new Promise(r => setTimeout(r, 400 * i * i)); } }
export const get = (u, as) => retry(async () => { const r = await fetch(u); if (!r.ok) throw new Error(u + ' gave ' + r.status); return as(r); });

// A data file and its index must belong together. A short or stale copy of either is fetched again, skipping the cache.
// The build stamps every script address with a version (see Dockerfile); data files carry the same one,
// so a browser or CDN that holds on to old files can never mix two releases.
export const VER = new URL(import.meta.url).search;
export function getPack(name, size, onProgress = () => {}) {
  let tries = 0;
  return retry(async () => {
    const opt = tries++ ? { cache: 'reload' } : {}, open = async u => { const r = await fetch(u, opt); if (!r.ok) throw new Error(u + ' gave ' + r.status); return r; };
    const meta = await (await open(`assets/${name}.json${VER}`)).json(), want = size(meta), res = await open(`assets/${name}.bin${VER}`), parts = []; let got = 0;
    for (const rd = res.body.getReader(); ;) { const { done, value } = await rd.read(); if (done) break; parts.push(value); got += value.length; onProgress(Math.min(1, got / want)); }
    if (got !== want) throw new Error(`${name}.bin arrived as ${got} bytes, expected ${want}. Try a hard reload (Ctrl+F5).`);
    return [meta, await new Blob(parts).arrayBuffer()];
  });
}

export async function loadCat(onProgress = () => {}) {
  const T = { float32: Float32Array, int8: Int8Array, uint8: Uint8Array, uint32: Uint32Array };
  const [meta, buf] = await getPack('meeko', m => Math.max(...Object.values(m.attrs).map(a => a.offset + a.count * T[a.type].BYTES_PER_ELEMENT)), onProgress);
  const arr = k => { const a = meta.attrs[k]; return new T[a.type](buf, a.offset, a.count); };

  // skeleton; bone matrices come out in world space, so skin and fur need no object transform
  const root = new THREE.Group(), bones = meta.bones.map(b => { const o = new THREE.Bone(); o.name = b.name; return o; }), B = {};
  meta.bones.forEach((b, i) => { const p = b.parent < 0 ? [0, 0, 0] : meta.bones[b.parent].pos; bones[i].position.set(b.pos[0] - p[0], b.pos[1] - p[1], b.pos[2] - p[2]); (b.parent < 0 ? root : bones[b.parent]).add(bones[i]); B[b.name] = bones[i]; bones[i].userData = { rest: bones[i].position.clone(), bind: new THREE.Vector3(...b.pos) }; });
  root.updateMatrixWorld(true); const skeleton = new THREE.Skeleton(bones); skeleton.computeBoneTexture(); root.scale.setScalar(SIZE); const boneTex = { value: skeleton.boneTexture };
  const mat = (v, f, u, o = {}) => new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: v, fragmentShader: f, uniforms: { boneTex, ...light, ...u }, ...o });

  // skin
  const sg = new THREE.BufferGeometry(), at = (k, n, norm = true) => new THREE.BufferAttribute(arr(k), n, norm);
  sg.setAttribute('position', at('m_pos', 3, false)); sg.setAttribute('mNor', at('m_nor', 4)); sg.setAttribute('mCol', at('m_col', 4)); sg.setAttribute('bi', at('m_bi', 4, false)); sg.setAttribute('bw', at('m_bw', 4)); sg.setIndex(at('m_idx', 1, false));
  const skin = new THREE.Mesh(sg, mat(skinVert, skinFrag, { inflate: { value: 0 } }, { side: THREE.DoubleSide })); skin.castShadow = true; skin.customDepthMaterial = mat(skinVert, depthFrag, { inflate: { value: .006 } }, { side: THREE.DoubleSide });

  // fur
  // phones keep one hair per strand; elsewhere each strand becomes two finer ones (with fewer bends, to pay for it)
  const FINE = .6, SPREAD = .0024;   // width of each fine hair, and how far apart the pair sits (metres)
  const HAIRS = matchMedia('(pointer: coarse)').matches ? 1 : 2, SEG = HAIRS > 1 ? 5 : 7, fg = new THREE.InstancedBufferGeometry(), vp = [], ix = [];
  for (let k = 0; k < HAIRS; k++) { const base = vp.length / 3; for (let i = 0; i <= SEG; i++) vp.push(-1, i / SEG, k, 1, i / SEG, k); for (let i = 0; i < SEG; i++) { const a = base + i * 2; ix.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); } }
  fg.setAttribute('position', new THREE.Float32BufferAttribute(vp, 3)); fg.setIndex(ix); const ia = (k, n, norm = true) => new THREE.InstancedBufferAttribute(arr(k), n, norm);
  for (const [k, n, u] of [['sPos', 's_pos', false], ['sNor', 's_nor'], ['sDir', 's_dir'], ['sClv', 's_clv'], ['sC0', 's_c0'], ['sC1', 's_c1'], ['bi', 's_bi', false], ['bw', 's_bw']]) fg.setAttribute(k, ia(n, 4, u !== false));
  const fu = { size: { value: SIZE }, sway: { value: new THREE.Vector3() }, gravity: { value: .26 }, widthMul: { value: 1 }, px: { value: .001 }, floorY: { value: -10 }, fine: { value: HAIRS > 1 ? FINE : 1 }, spread: { value: SPREAD } };
  const fur = new THREE.Mesh(fg, mat(furVert, furFrag, fu, { side: THREE.DoubleSide }));
  const depthFur = mat(furVert, depthFrag, { ...fu, widthMul: { value: 6 }, px: { value: 0 }, fine: { value: 1 } }, { side: THREE.DoubleSide }); fur.customDepthMaterial = depthFur; fur.castShadow = true; fur.receiveShadow = false;
  const fat = { count: meta.strands, max: meta.strands }; fg.instanceCount = fat.count;
  let hairs = HAIRS; fg.setDrawRange(0, SEG * 6 * hairs);
  fur.onBeforeShadow = () => { fg.instanceCount = Math.min(fat.count, 30000); fg.setDrawRange(0, SEG * 6); }; fur.onAfterShadow = () => { fg.instanceCount = fat.count; fg.setDrawRange(0, SEG * 6 * hairs); };   // shadows need only one hair per strand
  for (const m of [skin, fur]) m.frustumCulled = false;

  // eyes
  const H = new THREE.Vector3(...meta.headCentre).sub(B.head.userData.bind), eyes = [], env = { value: null }, eg = new THREE.SphereGeometry(1, 48, 32); eg.rotateX(Math.PI / 2);
  meta.eyeFrames.forEach(([f, r, u], i) => {
    const s = i ? -1 : 1, m = new THREE.Mesh(eg, mat(eyeVert, eyeFrag, { gaze: { value: new THREE.Vector2() }, blink: { value: 0 }, pupil: { value: .55 }, side: { value: s }, env }));
    m.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(new THREE.Vector3(...r), new THREE.Vector3(...u), new THREE.Vector3(...f))); m.position.set(meta.eye[0] * s, meta.eye[1], meta.eye[2]).add(H); m.scale.setScalar(meta.eyeRadius); B.head.add(m); eyes.push(m.material.uniforms);
  });
  const group = new THREE.Group(); group.add(root, skin, fur);
  return { group, root, bones: B, meta, skeleton, skin, fur, furU: fu, eyes, env, headOffset: H,
    setDensity(f) { fat.count = Math.round(fat.max * f); fu.widthMul.value = Math.min(2.6, Math.pow(1 / f, .8)); fg.instanceCount = fat.count; },
    // a machine that has had to lower its quality goes back to one hair per strand (the gap between the two limits stops it flickering)
    setQuality(q) { const n = HAIRS > 1 && q > (hairs > 1 ? .6 : .85) ? HAIRS : 1; if (n === hairs) return; hairs = n; fu.fine.value = n > 1 ? FINE : 1; fg.setDrawRange(0, SEG * 6 * n); },
    sync() { root.updateMatrixWorld(true); skeleton.update(); } };
}
