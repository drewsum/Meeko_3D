// Meeko: walk around as the cat. Controls and camera follow the third-person cat-game convention.
import * as THREE from 'three';
import { loadCat, light, SIZE } from './cat.js';
import { Rig, scratchReach } from './rig.js';
import { loadWorld, SUN, SUNCOL, cuts, env, clamp } from './world.js';
import { Sound } from './sound.js';
const $ = s => document.querySelector(s), lerp = THREE.MathUtils.lerp, params = new URLSearchParams(location.search), test = params.has('test'), phone = matchMedia('(pointer: coarse)').matches;
const renderer = new THREE.WebGLRenderer({ canvas: $('#view'), antialias: false, powerPreference: 'high-performance', preserveDrawingBuffer: test }); renderer.toneMapping = THREE.NoToneMapping; renderer.outputColorSpace = THREE.LinearSRGBColorSpace; renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap; renderer.info.autoReset = false;
const scene = new THREE.Scene(); scene.background = new THREE.Color(.03, .026, .022); const cam = new THREE.PerspectiveCamera(40, 1, .04, 60);
const say = t => { $('#status').textContent = t; };
const [cat, world] = await Promise.all([loadCat(f => { $('#bar').style.transform = `scaleX(${f})`; }), loadWorld(renderer.capabilities.getMaxAnisotropy())]).catch(e => { say('Meeko could not load: ' + e.message); throw e; });
scene.add(world.group); say('Letting the light in'); await new Promise(r => setTimeout(r, 30));

// sun and its shadow
const sun = new THREE.DirectionalLight(0xffffff, 1), S = test || phone ? 2048 : 4096; sun.position.copy(SUN).multiplyScalar(9).add(new THREE.Vector3(0, 1, 0)); sun.target.position.set(0, 1, 0); sun.castShadow = true; sun.shadow.mapSize.set(S, S); Object.assign(sun.shadow.camera, { left: -4.6, right: 4.6, top: 4.2, bottom: -4.2, near: 1, far: 18 }); scene.add(sun, sun.target); light.sunDir.value.copy(SUN); light.sunCol.value.copy(SUNCOL);
const target = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: 4, depthTexture: new THREE.DepthTexture(4, 4, THREE.UnsignedIntType) }), linkShadow = () => { light.shadowTex.value = sun.shadow.map.depthTexture; light.shadowMat.value.copy(sun.shadow.matrix); };
{ // reflections, then light probes, both captured from the lit room
  const pre = new THREE.WebGLCubeRenderTarget(256, { type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter }), blank = new THREE.WebGLCubeRenderTarget(4), cc = new THREE.CubeCamera(.05, 40, pre); renderer.setRenderTarget(target); env.value = blank.texture; cam.position.set(0, 1, 2); renderer.render(scene, cam); linkShadow(); renderer.setRenderTarget(null);
  cc.position.set(.2, 1.15, .5); scene.add(cc); cc.update(renderer, scene); env.value = pre.texture; cat.env.value = pre.texture; world.captureProbes(renderer, scene); scene.remove(cc);
}
scene.add(cat.group);

// screen passes: soft focus behind the cat, a little bloom, film curve
const full = (f, u) => { const s = new THREE.Scene(), m = new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, depthTest: false, depthWrite: false, uniforms: u, vertexShader: 'out vec2 u;void main(){u=uv;gl_Position=vec4(position.xy,0.,1.);}', fragmentShader: 'precision highp float;in vec2 u;out vec4 o;' + f }); const q = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), m); q.frustumCulled = false; s.add(q); return { s, u }; };
const small = [0, 1, 2, 3].map(() => new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType })), down = full('uniform sampler2D t;uniform vec2 px;uniform float cut;void main(){vec3 c=vec3(0.);for(int y=-2;y<=2;y++)for(int x=-2;x<=2;x++){vec2 d=vec2(x,y);vec3 s=min(texture(t,u+d*px).rgb,vec3(6.));c+=max(s-cut,0.)*exp(-dot(d,d)*.28);}o=vec4(c/10.8,1.);}', { t: { value: null }, px: { value: new THREE.Vector2() }, cut: { value: 0 } });
const comp = full(`uniform sampler2D t,d,b0,b1,b2,b3;uniform vec2 px;uniform float focus,near,far,ap,time,expo,fade;
float dist(vec2 p){float z=texture(d,p).r;return near*far/(far-z*(far-near));}float coc(float z){return clamp((z-focus-.22)/z*ap,0.,1.)+clamp((focus-.35-z)/z*ap*.5,0.,.6);}
vec3 film(vec3 x){x*=expo;const mat3 A=mat3(.842479,.0423282,.0423756,.0784336,.878469,.0784336,.0792237,.0791661,.879142),B=mat3(1.19688,-.0528969,-.0529716,-.0980209,1.1519,-.0980435,-.0990297,-.0989612,1.15107);x=A*max(x,vec3(1e-6));x=clamp((log2(x)+12.47393)/16.5,0.,1.);vec3 x2=x*x,x4=x2*x2;x=15.5*x4*x2-40.14*x4*x+31.96*x4-6.868*x2*x+.4298*x2+.1191*x-.00232;float l=dot(x,vec3(.2126,.7152,.0722));x=pow(max(x,vec3(0.)),vec3(1.22));x=mix(vec3(dot(x,vec3(.2126,.7152,.0722))),x,1.24);return clamp(B*x,0.,1.);}
void main(){float z=dist(u),c=coc(z);vec3 s=texture(t,u).rgb;float r=c*9.;if(r>.7){float W=1.;float a=fract(52.98*fract(dot(gl_FragCoord.xy,vec2(.0671,.00584))))*6.28;s=min(s,vec3(3.));for(int i=0;i<26;i++){float q=sqrt((float(i)+.5)/26.)*r,h=float(i)*2.39996+a;vec2 p=u+vec2(cos(h),sin(h))*q*px;float k=coc(dist(p))*9.;float w=smoothstep(q-1.5,q+.5,k);s+=min(texture(t,p).rgb,vec3(3.))*w;W+=w;}s/=W;}
s+=(texture(b0,u).rgb*.35+texture(b1,u).rgb*.3+texture(b2,u).rgb*.2+texture(b3,u).rgb*.15)*.16;vec2 e=u-.5;s*=1.-dot(e,e)*.55;s=film(s);s+=(fract(sin(dot(gl_FragCoord.xy+time,vec2(12.9898,78.233)))*43758.5)-.5)*.012;o=vec4(s*fade,1.);}`,
  { t: { value: target.texture }, d: { value: target.depthTexture }, b0: { value: small[0].texture }, b1: { value: small[1].texture }, b2: { value: small[2].texture }, b3: { value: small[3].texture }, px: { value: new THREE.Vector2() }, focus: { value: 1 }, near: { value: cam.near }, far: { value: cam.far }, ap: { value: .38 }, time: { value: 0 }, expo: { value: 7.6 }, fade: { value: 1 } });
let ratio = Math.min(devicePixelRatio, 1.5);
function resize() { const w = innerWidth, h = innerHeight; renderer.setPixelRatio(ratio); renderer.setSize(w, h, false); const W = Math.round(w * ratio), H = Math.round(h * ratio); target.setSize(W, H); small.forEach((s, i) => s.setSize(Math.max(2, W >> (i + 2)), Math.max(2, H >> (i + 2)))); comp.u.px.value.set(1 / W, 1 / H); cam.aspect = w / h; cam.fov = 2 * Math.atan(Math.tan(20 * Math.PI / 180) / clamp(cam.aspect * 1.25, .62, 1)) * 180 / Math.PI; /* taller view when held upright */ cam.updateProjectionMatrix(); cat.furU.px.value = 2 * Math.tan(cam.fov * Math.PI / 360) / H; } addEventListener('resize', resize); resize();
function draw() { renderer.info.reset(); renderer.setRenderTarget(target); renderer.render(scene, cam); linkShadow(); let src = target; small.forEach((s, i) => { down.u.t.value = src.texture; down.u.px.value.set(1 / src.width, 1 / src.height).multiplyScalar(i ? 1 : 1.6); down.u.cut.value = i ? 0 : .55; renderer.setRenderTarget(s); renderer.render(down.s, cam); src = s; }); renderer.setRenderTarget(null); renderer.render(comp.s, cam); }

// ------------------------------------------------------------------ the player
const rig = new Rig(cat), sound = new Sound(), key = {}, me = { pos: new THREE.Vector3(...world.json.spawn), yaw: 2.6, speed: 0, turn: 0, pose: 'stand', rest: 0, idle: 0, jump: null, vel: new THREE.Vector3(), act: null }, view = { yaw: 2.6 + Math.PI + .5, pitch: .20, dist: 1.05, cur: 1.05, tgt: new THREE.Vector3() }; me.pos.y = world.groundAt(me.pos.x, me.pos.z, .2);
let playing = false, aim = null; const RESTS = ['sit', 'loaf', 'flop'], REST_LABELS = ['Sit', 'Loaf', 'Lie down', 'Stand up']; // the button names what the next tap does
const wrap = a => Math.atan2(Math.sin(a), Math.cos(a)), dirOf = a => new THREE.Vector3(Math.sin(a), 0, Math.cos(a));
const ring = new THREE.Mesh(new THREE.RingGeometry(.055, .068, 48).rotateX(-Math.PI / 2), new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, transparent: true, depthWrite: false, uniforms: { a: { value: 0 } }, vertexShader: 'void main(){gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: 'out vec4 o;uniform float a;void main(){o=vec4(vec3(1.5,1.35,1.05),a);}' })); ring.renderOrder = 5; scene.add(ring);

function findJump(dir) {                       // best place to land in the direction he is heading
  const p = me.pos; let best = null, bc = 1e9;
  for (const s of world.solids) {
    if (!s.top || s.kind === 'wall' || s.kind === 'glass') continue; const top = s.max[1], dy = top - p.y; if (dy > 1.32 || dy < -2.3 || (Math.abs(dy) < .10 && s.max[0] - s.min[0] > 3)) continue; const floor = s.kind === 'floor', wx = (s.max[0] - s.min[0]) / 2, wz = (s.max[2] - s.min[2]) / 2; if (wx < .05 || wz < .05 || (Math.min(wx, wz) < .06)) continue; const ix = Math.min(.13, wx * .98), iz = Math.min(.13, wz * .98);
    for (const d of floor ? [.42, .6, .85] : [.25, .45, .7, 1, 1.35]) {
      const qx = p.x + dir.x * d, qz = p.z + dir.z * d, x = clamp(qx, s.min[0] + ix, s.max[0] - ix), z = clamp(qz, s.min[2] + iz, s.max[2] - iz), hx = x - p.x, hz = z - p.z, h = Math.hypot(hx, hz); if (h < .16 || h > 1.65) continue; if (Math.abs(dy) < .10 && h < .3) continue; const an = Math.acos(clamp((hx * dir.x + hz * dir.z) / h, -1, 1)); if (an > .75) continue;
      if (world.groundAt(x, z, top + .02) !== top && Math.abs(world.groundAt(x, z, top + .3) - top) > .03) continue; let ok = true; for (const yy of [.07, .16, .25]) if (world.blocked(x, top + yy, z, .035)) ok = false; if (!ok) continue; const c = an * 1.3 + h * .55 + Math.abs(dy) * .22 + (floor ? .45 : 0) + (Math.abs(dy) < .10 ? .25 : 0); if (c >= bc) continue;
      const apex = Math.max(p.y, top) + .10 + h * .05; for (let i = 1; i < 12 && ok; i++) { const t = i / 12, a = arc(p.y, top, apex, t); if (world.blocked(p.x + hx * t, a + .10, p.z + hz * t, .01, t > .7 || t < .3 ? null : null)) ok = t > .85 || t < .12; } if (!ok) continue; bc = c; best = { x, y: top, z, apex, h, solid: s };
    }
  }
  return best;
}
const arc = (a, b, c, t) => { const u = Math.sqrt(Math.max(0, c - a)), v = Math.sqrt(Math.max(0, c - b)), k = u / Math.max(1e-6, u + v), s = (t - k) / (t < k ? k : 1 - k || 1); return c - s * s * (t < k ? c - a : c - b); };
function jump() { if (me.jump) return; if (me.pose !== 'stand') { me.rest = -1; me.pose = 'stand'; } const t = aim, d = dirOf(me.yaw); let to = t; if (!to) { const h = .30 + me.speed * .10; for (const k of [1, .6, .3]) { const x = me.pos.x + d.x * h * k, z = me.pos.z + d.z * h * k, y = world.groundAt(x, z, me.pos.y + .05); if (Math.abs(y - me.pos.y) < .1 && !world.blocked(x, y + .12, z, .09)) { to = { x, y, z, apex: me.pos.y + .20, h: h * k }; break; } } to ||= { x: me.pos.x, y: me.pos.y, z: me.pos.z, apex: me.pos.y + .2, h: 0 }; } me.jump = { from: me.pos.clone(), to, t: -.17 - Math.max(0, to.y - me.pos.y) * .07, dur: .30 + .16 * to.h + .20 * (Math.sqrt(Math.max(.02, to.apex - me.pos.y)) + Math.sqrt(Math.max(.02, to.apex - to.y))) / 1.2, yaw: to.h > .05 ? Math.atan2(to.x - me.pos.x, to.z - me.pos.z) : me.yaw }; me.act = null; rig.scr = 0; }
function context() { const p = me.pos, f = dirOf(me.yaw); let best = null, bd = 1e9; const tryIt = (x, y, z, r, o) => { const d = Math.hypot(x - p.x - f.x * .13, z - p.z - f.z * .13); if (d < r && y > p.y - .08 && y < p.y + .42 && d < bd) { bd = d; best = { ...o, x, z }; } }; for (const o of world.props) tryIt(o.m.position.x, o.m.position.y, o.m.position.z, .26, { type: 'bat', o, label: 'Bat it' }); for (const s of world.solids) { const x = clamp(p.x + f.x * .13, s.min[0], s.max[0]), z = clamp(p.z + f.z * .13, s.min[2], s.max[2]); if (s.kind === 'sisal' && s.max[1] - s.min[1] > .28 && s.min[1] < p.y + .12) tryIt(x, p.y + .1, z, .24, { type: 'scratch', label: 'Scratch', s }); if (s.name === 'food' || s.name === 'water') tryIt((s.min[0] + s.max[0]) / 2, .02, (s.min[2] + s.max[2]) / 2, .22, { type: 'eat', label: s.name === 'food' ? 'Eat' : 'Drink' }); if (s.name === 'arm' && p.y < .1) tryIt(x, p.y + .1, z, .17, { type: 'scratch', label: 'Scratch the sofa', s }); } return best; }
function act() { const c = context(); if (!c || me.jump) return; me.rest = -1; me.act = { ...c, t: 0, yaw: Math.atan2(c.x - me.pos.x, c.z - me.pos.z) }; if (c.type === 'scratch') { // face the post, and work out how far off to stand for a good stretch
    const A = me.act, s = c.s, round = s.kind === 'sisal'; if (round) { A.yaw = Math.atan2((s.min[0] + s.max[0]) / 2 - me.pos.x, (s.min[2] + s.max[2]) / 2 - me.pos.z); const d = dirOf(A.yaw), r = (s.max[0] - s.min[0]) / 2; A.x = (s.min[0] + s.max[0]) / 2 - d.x * r; A.z = (s.min[2] + s.max[2]) / 2 - d.z * r; } else { A.x = clamp(me.pos.x, s.min[0], s.max[0]); A.z = clamp(me.pos.z, s.min[2], s.max[2]); A.yaw = Math.atan2(A.x - me.pos.x, A.z - me.pos.z); } A.reach = scratchReach((s.max[1] - me.pos.y) / SIZE); }
  if (c.type === 'bat') { rig.swat = 1; me.act.hit = false; } }
function rest() { if (me.jump) return; me.act = null; me.rest = me.rest + 1 >= RESTS.length ? -1 : me.rest + 1; me.idle = 0; } me.rest = -1;
function meow() { if (rig.meowing) return; rig.meowing = { t: 0, d: sound.meow() }; }

const c0 = {}, c1 = {}, stick = { x: 0, y: 0, m: 0, run: false };
function step(dt) {
  // input, relative to the camera
  const fx = (key.KeyD || key.ArrowRight ? 1 : 0) - (key.KeyA || key.ArrowLeft ? 1 : 0) + stick.x, fz = (key.KeyW || key.ArrowUp ? 1 : 0) - (key.KeyS || key.ArrowDown ? 1 : 0) + stick.y, moving = fx || fz, camF = view.yaw + Math.PI, want = Math.atan2(-fx, fz) + camF; let turn = 0;
  if (moving && !me.jump) { if (me.rest >= 0) me.rest = -1; if (me.act) { me.act = null; rig.scr = 0; } me.idle = 0; }
  if (me.jump) {
    const j = me.jump; j.t += dt; if (j.t < 0) { turn = wrap(j.yaw - me.yaw) * Math.min(1, dt * 14); me.yaw += turn; me.pose = 'crouch'; me.speed *= Math.exp(-dt * 9); }
    else { const t = Math.min(1, j.t / j.dur); if (!j.go) { j.go = 1; sound.puff(); } me.yaw += wrap(j.yaw - me.yaw) * Math.min(1, dt * 14); me.pos.set(lerp(j.from.x, j.to.x, t), arc(j.from.y, j.to.y, j.to.apex, t), lerp(j.from.z, j.to.z, t)); const v = (arc(j.from.y, j.to.y, j.to.apex, Math.min(1, t + .02)) - me.pos.y); me.air = clamp(-v * 28, -.75, .7); me.pose = t > .82 ? 'crouch' : 'leap'; if (t >= 1) { me.jump = null; me.pose = 'stand'; rig.squash = clamp(.35 + (j.to.apex - j.to.y) * .9, .3, 1); sound.thud(.25 + (j.to.apex - j.to.y) * .5, j.to.solid?.kind); me.idle = 0; me.speed = 0; } }
  } else {
    const a = moving ? wrap(want - me.yaw) : 0; if (moving) { turn = clamp(a, -1, 1) * Math.min(1, dt * (Math.abs(a) > 1.4 ? 9 : 6.5)); me.yaw += turn; }
    const top = moving ? (key.ShiftLeft || key.ShiftRight || stick.run ? 2.35 : stick.m ? lerp(.30, .95, stick.m) : .85) * clamp(1.15 - Math.abs(a) * .55, .12, 1) : 0; me.speed += (top - me.speed) * (1 - Math.exp(-dt * (moving ? 5 : 9))); if (me.speed < .004) me.speed = 0;
    const d = dirOf(me.yaw), nx = me.pos.x + d.x * me.speed * dt, nz = me.pos.z + d.z * me.speed * dt, y = me.pos.y, okAt = (x, z) => { const g = world.groundAt(x, z, y + .085); return g > y - .085; };
    if (me.speed > 0) { const x0 = me.pos.x, z0 = me.pos.z; if (okAt(nx + d.x * .03, nz + d.z * .03)) { me.pos.x = nx; me.pos.z = nz; } else if (okAt(nx, me.pos.z)) me.pos.x = nx; else if (okAt(me.pos.x, nz)) me.pos.z = nz; else me.speed *= .6;
      for (let i = 0; i < 2; i++) for (const o of [.10, 0, -.08]) { world.resolve(me.pos.x + d.x * o, me.pos.z + d.z * o, .058, y + .09, y + .23, c0); me.pos.x += c0.x; me.pos.z += c0.z; } if (!okAt(me.pos.x, me.pos.z)) { me.pos.x = x0; me.pos.z = z0; } const real = Math.hypot(me.pos.x - x0, me.pos.z - z0) / Math.max(dt, 1e-4); if (real < me.speed * .5) me.speed = Math.max(real, me.speed * Math.exp(-dt * 8)); }
    const g = world.groundAt(me.pos.x, me.pos.z, y + .085); me.pos.y += (g - me.pos.y) * (1 - Math.exp(-dt * 14)); if (Math.abs(g - me.pos.y) < .0004) me.pos.y = g; me.air = 0; me.idle += dt;
    if (me.act) { const A = me.act; A.t += dt; const da = wrap(A.yaw - me.yaw); turn = da * Math.min(1, dt * 8); me.yaw += turn; me.pose = A.type === 'eat' ? 'eat' : A.type === 'scratch' ? 'scratch' : 'stand'; rig.scr = A.type === 'scratch' && A.t > .25 ? 1 : 0; if (A.type === 'scratch') { const d = dirOf(A.yaw), k = 1 - Math.exp(-dt * 6), x = me.pos.x + (A.x - d.x * A.reach.dist * SIZE - me.pos.x) * k, z = me.pos.z + (A.z - d.z * A.reach.dist * SIZE - me.pos.z) * k; if (Math.abs(world.groundAt(x, z, me.pos.y + .085) - me.pos.y) < .085) { me.pos.x = x; me.pos.z = z; } } if (rig.scr && A.t > 1.15 && (A.n = (A.n || 0) - dt) < 0) { A.n = .3125; sound.scratch(); } if (A.type === 'bat' && A.t > .24 && !A.hit) { A.hit = true; const f = dirOf(me.yaw), o = A.o; o.sleep = false; o.v.set(f.x * 1.15 - f.z * .35, .55, f.z * 1.15 + f.x * .35); sound.thud(.2); } if (A.type === 'eat' && (A.n = (A.n || 0) - dt) < 0) { A.n = .34; sound.lap(); } if (A.t > (A.type === 'bat' ? .6 : A.type === 'scratch' ? 3.8 : 4.5)) { me.act = null; rig.scr = 0; } }
    else { const auto = me.idle > 9 && me.rest < 0; if (auto) me.rest = 0; me.pose = me.rest >= 0 ? RESTS[me.rest] : 'stand'; }
  }
  if (!me.act) rig.scr = 0;
  me.turn += ((turn / Math.max(dt, 1e-4)) - me.turn) * (1 - Math.exp(-dt * 10));
  // where to land, shown as a ring
  if (!me.jump && (aimT -= dt) < 0) { aimT = .06; const d = dirOf(moving ? want : view.free > 0 ? me.yaw : camF); aim = playing || test ? findJump(d) : null; } if (aim && !me.jump) { ring.position.set(aim.x, aim.y + .006, aim.z); ring.material.uniforms.a.value += (.85 - ring.material.uniforms.a.value) * .2; } else ring.material.uniforms.a.value *= .8; ring.scale.setScalar(1 + Math.sin(rig.t * 5) * .05); ring.visible = ring.material.uniforms.a.value > .02;
  const next = REST_LABELS[me.rest + 1], restBtn = $('#bRest'); if (restBtn.textContent !== next) restBtn.textContent = next;
  // he looks where the camera looks, or at the nearest toy that moves
  const toy = world.props.find(o => !o.sleep && o.m.position.distanceTo(me.pos) < 2.2), hy = me.pos.y + .32 * SIZE; if (toy) { const q = toy.m.position; rig.lookT.yaw = wrap(Math.atan2(q.x - me.pos.x, q.z - me.pos.z) - me.yaw); rig.lookT.pitch = -Math.atan2(q.y - hy, Math.hypot(q.x - me.pos.x, q.z - me.pos.z)); } else { const lt = rig.wander ||= { t: 0, y: 0, p: 0 }; if ((lt.t -= dt) < 0) { lt.t = 1.5 + Math.random() * 3.5; const front = Math.random() < .35, toCam = wrap(view.yaw - me.yaw); lt.y = front && Math.abs(toCam) < 1.5 ? toCam : (Math.random() - .5) * 1.7; lt.p = front ? -.25 : (Math.random() - .5) * .5; } const cy = wrap(camF - me.yaw); rig.lookT.yaw = moving ? clamp(cy, -.6, .6) * .6 : lt.y; rig.lookT.pitch = moving ? .04 : lt.p; }
  if (me.act) { rig.lookT.yaw = 0; rig.lookT.pitch = me.act.type === 'bat' ? .35 : 0; }
  if (rig.meowing) { const m = rig.meowing; m.t += dt / m.d; rig.mouth = Math.sin(Math.PI * Math.min(1, m.t)) ** .6 * .9; if (m.t > 1) { rig.meowing = null; rig.mouth = 0; } }
  // rig, in its own space, then placed in the room
  const sn = Math.sin(me.yaw), cs = Math.cos(me.yaw), feet = (x, z) => { x *= SIZE; z *= SIZE; const g = world.groundAt(me.pos.x + x * cs + z * sn, me.pos.z - x * sn + z * cs, me.pos.y + .09); return g < me.pos.y - .085 ? null : (g - me.pos.y) / SIZE; };
  rig.update(dt, { pose: me.pose, scratch: me.act?.reach, wall: me.act?.reach && clamp(Math.hypot(me.act.x - me.pos.x, me.act.z - me.pos.z) / SIZE, .14, .40), speed: Math.max(me.speed / SIZE, Math.min(.5, Math.abs(me.turn) * .10)), turn: me.turn, rate: me.jump ? 16 : me.pose === 'flop' || me.pose === 'loaf' ? 4 : me.act ? 9 : 6 }, feet); const R = cat.root; R.rotation.set(me.airS = lerp(me.airS || 0, me.air || 0, 1 - Math.exp(-dt * 12)), me.yaw, 0, 'YXZ'); R.position.copy(me.pos); if (me.airS) R.position.y += Math.abs(me.airS) * .02; cat.sync();
  // fur lag
  const v = me.vel; v.lerp(new THREE.Vector3().copy(me.pos).sub(me.last || me.pos).divideScalar(Math.max(dt, 1e-3)), 1 - Math.exp(-dt * 7)); (me.last ||= new THREE.Vector3()).copy(me.pos); cat.furU.sway.value.copy(v).multiplyScalar(-.16).clampLength(0, .5); const wob = Math.sin(rig.t * 1.7) * .02; cat.furU.sway.value.x += wob; cat.furU.floorY.value = me.jump ? -9 : world.groundAt(me.pos.x, me.pos.z, me.pos.y + .05) ;
  // contact shading spheres
  const at = (i, b, r, y = 0) => { const e = cat.bones[b].matrixWorld.elements; cuts.value[i].set(e[12], e[13] + y, e[14], r * SIZE); }; at(0, 'spine2', .085); at(1, 'hips', .085); at(2, 'chest', .08); at(3, 'head', .06); at(4, 'handL', .022); at(5, 'handR', .022); at(6, 'metaL', .022); at(7, 'metaR', .022); at(8, 'tail3', .035); at(9, 'tail6', .035);
  world.update(dt, me.act?.type === 'bat' ? [] : [cuts.value[4], cuts.value[5], cuts.value[2], cuts.value[1]].map((c, i) => ({ x: c.x, y: c.y, z: c.z, w: (i < 2 ? .03 : .07) * SIZE })));
  world.probe(new THREE.Vector3(me.pos.x, me.pos.y + .2, me.pos.z), light.sh.value, 1 - Math.exp(-dt * 6)); const lum = light.sh.value[0].y; rig.pupil = clamp(.60 - lum * .8, .12, .38);
  purr += ((me.rest >= 0 && me.idle > 3 ? 1 : 0) - purr) * (1 - Math.exp(-dt)); sound.purr(purr);
  // paw falls
  const ph = Math.floor(rig.phase * (rig.run > .5 ? 2 : 4)); if (ph !== me.ph && rig.gait > .5) sound.step(rig.run); me.ph = ph;
}
let aimT = 0, purr = 0;
function camera(dt) {
  if (view.free > 0) view.free -= dt; const low = { loaf: -.09, flop: -.13, sit: .05 }[me.pose] || 0, t = new THREE.Vector3(me.pos.x, me.pos.y + (.27 + low) * SIZE + clamp(1 - view.dist, 0, .5) * .16, me.pos.z); t.addScaledVector(dirOf(me.yaw), .05); if (!view.init) { view.tgt.copy(t); view.init = 1; } view.tgt.lerp(t, 1 - Math.exp(-dt * 9));
  const cp = Math.cos(view.pitch), d = new THREE.Vector3(Math.sin(view.yaw) * cp, Math.sin(view.pitch), Math.cos(view.yaw) * cp), far = Math.max(.28, world.ray(view.tgt, d, view.dist, .055) - .02); view.cur += (far - view.cur) * (1 - Math.exp(-dt * (far < view.cur ? 24 : 4))); const B = world.json.bounds; cam.position.copy(view.tgt).addScaledVector(d, view.cur); cam.position.set(clamp(cam.position.x, B[0][0] + .06, B[1][0] - .06), Math.max(.05, Math.min(cam.position.y, B[1][1] - .06)), clamp(cam.position.z, B[0][2] + .06, B[1][2] - .06)); cam.lookAt(view.tgt); comp.u.focus.value = cam.position.distanceTo(view.tgt);
}

// ------------------------------------------------------------------- input, HUD
// Looking: movement is queued and eased out over a few frames, so uneven mouse events don't jerk the camera.
// 'drag' mode never captures the cursor. Remote Desktop needs it: it sends cursor positions, not movement, so capture misreads them.
const canvas = $('#view'), body = document.body, look = { x: 0, y: 0, speed: 1, drag: false }, cap = v => clamp(v, -140, 140);
try { Object.assign(look, JSON.parse(localStorage.getItem('meeko-look') || '{}')); } catch {} look.x = look.y = 0; look.speed = clamp(+look.speed || 1, .2, 3);
const orbit = (dx, dy) => { look.x += dx * .0019 * look.speed; look.y += dy * .0016 * look.speed; };
function ease(dt) { const k = 1 - Math.exp(-dt * 26), x = look.x * k, y = look.y * k; look.x -= x; look.y -= y; view.yaw -= x; view.pitch = clamp(view.pitch + y, -.42, 1.25); }
const zoom = f => { view.dist = clamp(view.dist * f, .42, 2.8); };
function options() { $('#speed').value = look.speed; $('#drag').checked = look.drag; body.classList.toggle('drag', look.drag); try { localStorage.setItem('meeko-look', JSON.stringify({ speed: look.speed, drag: look.drag })); } catch {} }
function setDrag(v) { look.drag = v; options(); if (v) document.exitPointerLock?.(); body.classList.toggle('free', !document.pointerLockElement); tell(v ? 'Hold the mouse button and drag to look around' : 'Click to capture the mouse'); }
let told = 0; function tell(t) { const el = $('#toast'); el.textContent = t; el.classList.add('on'); clearTimeout(told); told = setTimeout(() => el.classList.remove('on'), 4200); }
$('#speed').addEventListener('input', e => { look.speed = +e.target.value; options(); }); $('#drag').addEventListener('change', e => setDrag(e.target.checked)); $('#gear').addEventListener('click', () => body.classList.toggle('opts')); options();

function capture() { if (look.drag || body.classList.contains('touch')) return; try { const r = canvas.requestPointerLock?.(); r?.catch?.(() => {}); } catch {} }
function start() { if (!playing) { playing = true; body.classList.add('playing', 'free'); if (body.classList.contains('touch')) document.documentElement.requestFullscreen?.().catch(() => {}); } body.classList.remove('opts'); sound.start(); capture(); }
$('#play').addEventListener('click', start); canvas.addEventListener('click', () => { if (playing && !document.pointerLockElement) start(); });
let held = null, wild = 0; canvas.addEventListener('mousedown', e => { held = [e.clientX, e.clientY]; }); addEventListener('mouseup', () => { held = null; });
document.addEventListener('mousemove', e => {
  if (document.pointerLockElement === canvas) { if (Math.abs(e.movementX) > 140 || Math.abs(e.movementY) > 140) { if (++wild === 8) tell('Camera jumping about? Press V for drag-to-look'); } orbit(cap(e.movementX), cap(e.movementY)); }
  else if (playing && held) { if (!e.buttons) { held = null; return; } orbit((e.clientX - held[0]) * 1.6, (e.clientY - held[1]) * 1.6); held = [e.clientX, e.clientY]; }
});
canvas.addEventListener('wheel', e => zoom(Math.exp(clamp(e.deltaY, -200, 200) * .0011)), { passive: true });
document.addEventListener('pointerlockchange', () => body.classList.toggle('free', !document.pointerLockElement));

// Touch: a stick appears under the left thumb, the right side looks around, two fingers there zoom.
const fingers = new Map(), REACH = 58, touchOn = () => { body.classList.add('touch'); }; if (phone) touchOn(); addEventListener('touchstart', touchOn, { passive: true, once: true });
function setStick(f) { let x = f.x - f.x0, y = f.y - f.y0; const d = Math.hypot(x, y), k = d > REACH ? REACH / d : 1; x *= k; y *= k; const m = Math.min(1, d / REACH); $('#knob').style.transform = `translate(${x}px,${y}px)`; stick.run = d > REACH * 1.25; $('#stick').classList.toggle('run', stick.run); if (m < .16) { stick.x = stick.y = stick.m = 0; } else { stick.x = x / REACH; stick.y = -y / REACH; stick.m = m; } }
function dropStick() { stick.x = stick.y = stick.m = 0; stick.run = false; $('#stick').classList.remove('on', 'run'); }
canvas.addEventListener('touchstart', e => {
  e.preventDefault(); touchOn(); if (!playing) return; body.classList.remove('opts'); for (const t of e.changedTouches) {
    const left = t.clientX < innerWidth * .45 && ![...fingers.values()].some(f => f.move), f = { x: t.clientX, y: t.clientY, x0: t.clientX, y0: t.clientY, move: left }; fingers.set(t.identifier, f);
    if (left) { const s = $('#stick'); s.style.left = f.x + 'px'; s.style.top = f.y + 'px'; s.classList.add('on'); setStick(f); } } }, { passive: false });
canvas.addEventListener('touchmove', e => {
  e.preventDefault(); const eyes = [...fingers.values()].filter(f => !f.move), gap = () => Math.hypot(eyes[0].x - eyes[1].x, eyes[0].y - eyes[1].y), g0 = eyes.length > 1 ? gap() : 0;
  for (const t of e.changedTouches) { const f = fingers.get(t.identifier); if (!f) continue; const dx = t.clientX - f.x, dy = t.clientY - f.y; f.x = t.clientX; f.y = t.clientY; if (f.move) setStick(f); else if (!g0) orbit(dx * 3, dy * 2.6); } if (g0) zoom(clamp(g0 / Math.max(20, gap()), .8, 1.25)); }, { passive: false });
const lift = e => { for (const t of e.changedTouches) { if (fingers.get(t.identifier)?.move) dropStick(); fingers.delete(t.identifier); } }; canvas.addEventListener('touchend', lift); canvas.addEventListener('touchcancel', lift);
for (const [id, f] of [['#bJump', () => jump()], ['#bAct', () => act()], ['#bMeow', () => meow()], ['#bRest', () => rest()]]) { const b = $(id); b.addEventListener('pointerdown', e => { e.preventDefault(); if (playing) f(); }); b.addEventListener('contextmenu', e => e.preventDefault()); }
document.addEventListener('gesturestart', e => e.preventDefault()); document.addEventListener('visibilitychange', () => { if (document.hidden) { fingers.clear(); dropStick(); sound.c?.suspend(); } else if (playing) sound.c?.resume(); });
canvas.addEventListener('webglcontextlost', () => { const m = $('#resume'); m.textContent = 'The picture was lost. Tap here to reload'; m.classList.add('lost'); m.onclick = () => location.reload(); });
addEventListener('keydown', e => { if (e.ctrlKey || e.metaKey || e.altKey) return; if (!playing) { if (e.code === 'Enter' && document.activeElement !== $('#play')) start(); return; } if (['Space', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(e.code)) e.preventDefault(); if (e.repeat) return; key[e.code] = true; if (e.code === 'Space') jump(); if (e.code === 'KeyE') meow(); if (e.code === 'KeyF') act(); if (e.code === 'KeyC') rest(); if (e.code === 'KeyM') sound.mute(); if (e.code === 'KeyV') setDrag(!look.drag); if (e.code === 'KeyH') document.body.classList.toggle('nohud'); }); addEventListener('keyup', e => { key[e.code] = false; }); addEventListener('blur', () => { for (const k in key) key[k] = false; });
world.onHit = (o, v) => { if (o.m.position.distanceTo(me.pos) < 4) (o.hard ? sound.clink(v) : sound.thud(v * .12)); };
let hudT = 0; function hud(dt) { if ((hudT -= dt) > 0) return; hudT = .12; const c = me.jump || me.act ? null : context(); $('#ctx').hidden = !c; if (c) $('#ctx span').textContent = c.label; $('#hop').hidden = !aim || !!me.jump; $('#bJump').classList.toggle('lit', !!aim && !me.jump); $('#bAct').hidden = !c; if (c) $('#bAct').textContent = c.label; }

// keep the frame rate up: thin the coat a little, then lower the resolution
// (if that makes no difference the browser itself is pacing us, so put the quality back)
const lod = { q: phone ? .45 : 1, max: phone ? .6 : 1, avg: 0, n: 0, was: 0, hold: 0 }, full0 = ratio, setRatio = r => { if (r !== ratio) { ratio = r; resize(); } };
function adapt(ms) {
  if (document.hidden || ms > 250) return; lod.avg += ms; if (++lod.n < 45) return; const a = lod.avg / lod.n; lod.avg = lod.n = 0; if (lod.hold-- > 0) return; lod.hold = 0;
  if (lod.was && a > lod.was * .93) { lod.q = lod.q0; setRatio(lod.r0); lod.was = 0; lod.hold = 40; return; } lod.was = 0;
  if (a > 20) { lod.was = a; lod.q0 = lod.q; lod.r0 = ratio; if (lod.q > .35) lod.q *= .6; else if (ratio > .7) setRatio(ratio * .75); else { lod.was = 0; lod.hold = 40; } } else if (a < 12) { if (ratio < full0) setRatio(Math.min(full0, ratio * 1.1)); else if (lod.q < lod.max) lod.q = Math.min(lod.max, lod.q * 1.1); }
}
let last = performance.now(); function frame(now) { const ms = now - last, dt = Math.min(.05, ms / 1000); last = now; adapt(ms); if (!playing) { view.yaw += dt * .06; } ease(dt); step(dt); camera(dt); const d = comp.u.focus.value; cat.setDensity(clamp(lod.q * clamp(1.75 - d * .55, .35, 1), .12, 1)); cat.setQuality(lod.q); comp.u.time.value = now % 1000; hud(dt); draw(); requestAnimationFrame(frame); }
document.body.classList.add('ready'); say('');
window.meeko = { look, stick, ease, me, rig, view, cam, cat, world, key, step, camera, draw, comp, jump, act, meow, rest, resize, renderer, lod, start, findJump, get aim() { return aim; }, THREE };
if (!test) requestAnimationFrame(frame); else { document.body.classList.add('playing'); playing = true; }
