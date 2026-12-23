// Poses Meeko: gait, sitting, loafing, flopping, jumping, tail, ears and eyes. Everything is
// procedural; legs are solved so the paws land where the ground is.
import * as THREE from 'three';
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), Q = () => new THREE.Quaternion(), clamp = THREE.MathUtils.clamp, lerp = THREE.MathUtils.lerp;
const X = V(1, 0, 0), Y = V(0, 1, 0), Zz = V(0, 0, 1), smooth = t => (t = clamp(t, 0, 1), t * t * (3 - 2 * t));
const eul = (x, y, z) => Q().setFromEuler(new THREE.Euler(x, y, z, 'YXZ'));

// pitch angles are radians, positive tips the nose down; feet are offsets from the standing position
const BASE = { hipY: .229, hipZ: 0, hip: 0, s1: 0, s2: 0, ch: 0, neck: -.10, roll: 0, lift: 0, fz: 0, fx: 0, hz: 0, hx: 0, meta: 1.36, hand: 1.25, tail: .15, tailTip: .35, tailYaw: 0, tailCurl: 0, free: 0, headPitch: 0, headRoll: 0, headYaw: 0, neckYaw: 0, scap: 0, paws: 0, toe: 0 };
export const POSES = {
  stand: {},
  sit: { hipY: .088, hipZ: .035, hip: -.96, s1: .06, s2: .12, ch: .22, neck: .34, fz: -.030, fx: -.010, hz: .128, hx: .026, meta: .16, tail: -.10, tailTip: .0, tailYaw: -.5, tailCurl: 2.3 },
  loaf: { hipY: .098, hip: .02, s1: .05, s2: .02, ch: -.10, neck: -.28, fz: .075, fx: .0, hz: .085, hx: .035, meta: .12, hand: .25, tail: -.10, tailTip: 0, tailYaw: -.5, tailCurl: 2.0, scap: .35 },
  flop: { hipY: .09, hip: -.10, s1: .06, s2: .10, ch: -.02, neck: -.16, neckYaw: -.42, roll: 1.72, free: 1, tail: .10, tailTip: .35, tailYaw: .30, tailCurl: -.30, headRoll: -.50, headYaw: -.12, headPitch: .10 },
  crouch: { hipY: .160, hip: -.10, s1: .10, s2: .06, ch: .02, neck: -.25, hz: .035, meta: .75, tail: .05, tailTip: .1 },
  leap: { hipY: .225, hip: -.10, s1: -.10, s2: -.08, ch: -.05, neck: -.05, free: 1, fz: .085, hz: -.115, meta: .55, hand: .7, tail: .25, tailTip: .2, paws: .06 },
  eat: { hipY: .225, hip: .16, s1: .10, s2: .12, ch: .14, neck: .75, headPitch: .75, fz: .045, tail: .0, tailTip: .1 },
  scratch: { hipY: .190, hipZ: .030, hip: -.66, s1: -.12, s2: -.16, ch: -.12, neck: .10, hz: .02, meta: 1.05, tail: -.35, tailTip: .5, headPitch: -.42 },
};
for (const k in POSES) POSES[k] = { ...BASE, ...POSES[k] };

// Where the paws rest when stretched out on one side: front legs reach past the head, hind
// legs trail behind, top legs draped over the bottom ones. L is the upper side.
const LYING = { L1: V(.103, .027, .290), R1: V(.155, .018, .256), L0: V(.180, .022, -.282), R0: V(.118, .018, -.348) };
// Low things are scratched with a level back from farther off; tall ones get climbed.
export const scratchReach = top => { const y = clamp(top - .035, .24, .59), q = smooth((y - .24) / .34); return { y, q, dist: y < .42 ? lerp(.355, .33, (y - .24) / .18) : lerp(.33, .232, (y - .42) / .17) }; };

export class Rig {
  constructor(cat) {
    this.cat = cat; this.b = cat.bones; this.p = { ...BASE }; this.t = 0; this.phase = 0; this.gait = 0; this.run = 0; this.bind = {}; for (const k in this.b) this.bind[k] = this.b[k].userData.bind;
    this.w = {}; this.legs = []; this.look = { yaw: 0, pitch: 0 }; this.lookT = { yaw: 0, pitch: 0 }; this.tail = Array.from({ length: 8 }, () => ({ p: 0, y: 0, vp: 0, vy: 0 })); this.blink = 0; this.blinkT = 2; this.ear = [0, 0]; this.earT = 3; this.mouth = 0; this.swat = 0; this.scr = 0; this.scrA = 0; this.scrT = 0; this.lag = 0; this.squash = 0; this.pupil = .6; this.sleepy = .12;
    for (const s of ['L', 'R']) for (const f of [1, 0]) {
      const n = f ? ['uarm', 'farm', 'hand', 'ftoe'] : ['thigh', 'shin', 'meta', 'htoe'], j = n.map(k => this.bind[k + s]); this.legs.push({ s, f, n: n.map(k => k + s), foot: j[3].clone(), l1: j[0].distanceTo(j[1]), l2: j[1].distanceTo(j[2]), l3: j[2].distanceTo(j[3]), y: 0, d: [0, 1, 2].map(i => j[i + 1].clone().sub(j[i]).normalize()) });
    }
  }
  // place a bone: q is its orientation in the rig's own space
  put(name, q, pos) {
    const b = this.b[name], par = b.parent && this.w[b.parent.name]; let p;
    if (par) { p = b.userData.rest.clone(); if (pos) p.add(pos); b.position.copy(p); p.applyQuaternion(par.q).add(par.p); b.quaternion.copy(par.q).invert().multiply(q); } else { p = pos.clone(); b.position.copy(p); b.quaternion.copy(q); }
    return this.w[name] = { p, q: q.clone() };
  }
  // feet(x,z) gives ground height relative to the body's ground, in rig space, or null over a drop
  update(dt, st, feet) {
    this.t += dt; const P = this.p, tgt = POSES[st.pose] || POSES.stand, k = 1 - Math.exp(-dt * (st.rate || 7)); for (const n in P) P[n] += (tgt[n] - P[n]) * k;
    const SR = st.scratch || scratchReach(1), low = st.pose === 'scratch' ? 1 - SR.q : 0; if (low) { const S0 = POSES.scratch; P.hip += (lerp(S0.hip, .30, low) - S0.hip) * k; P.neck += (lerp(S0.neck, -.15, low) - S0.neck) * k; P.headPitch += -S0.headPitch * low * k; }
    this.scrA += ((this.scr ? 1 : 0) - this.scrA) * (1 - Math.exp(-dt * 8)); this.scrT = this.scr ? this.scrT + dt : 0; const scA = smooth(this.scrA), rake = smooth((this.scrT - .75) / .35), stroke = o => { const c = (this.scrT * 1.6 + o) % 1; return c < .62 ? { d: smooth(c / .62), off: 0 } : { d: 1 - smooth((c - .62) / .38), off: Math.sin(Math.PI * (c - .62) / .38) }; };
    const sp = st.speed, moving = smooth(sp / .25) * (st.pose === 'stand' || st.pose === 'eat' ? 1 : 0); this.gait += (moving - this.gait) * (1 - Math.exp(-dt * 10)); const run = smooth((sp - 1.15) / .9); this.run += (run - this.run) * (1 - Math.exp(-dt * 6)); const r = this.run, g = this.gait;
    const freq = lerp(1.25 + sp * 1.05, 2.0 + sp * .62, r); this.phase = (this.phase + dt * freq * (g > .02 ? 1 : 0)) % 1; const ph = this.phase * Math.PI * 2, duty = lerp(.62, .36, r), stride = Math.min(.24, sp * duty / freq), breathe = Math.sin(this.t * (1.9 + g * 2)) * (1 - g * .6);
    const w = this.w, bob = g * lerp(.0035 * Math.cos(ph * 2), .013 * Math.sin(ph), r), turn = clamp(st.turn, -3, 3); this.lag += (turn - this.lag) * (1 - Math.exp(-dt * 6)); this.squash += (0 - this.squash) * (1 - Math.exp(-dt * 7));
    // spine
    const flex = g * r * Math.sin(ph) * .30, sway = g * (1 - r) * Math.sin(ph) * .05, yaw = this.lag * .075, crouch = g * lerp(.010, .018, r) + this.squash * .07; let acc = P.hip - flex * .9 + this.squash * .05;
    const Rroll = eul(0, 0, P.roll); const spine = (x, y, z) => Rroll.clone().multiply(eul(x, y, z)); const up = lerp(0, .075, clamp(P.roll / 2, 0, 1));
    this.put('hips', spine(acc, sway - yaw * .5, sway * .6), V(0, lerp(P.hipY - crouch + bob - scA * rake * (.008 + .004 * Math.cos(this.scrT * 20.1)), up + .02, P.free * clamp(P.roll, 0, 1)), -.145 + P.hipZ - scA * rake * .024).applyQuaternion(Q()));
    acc += P.s1 + flex * .7; this.put('spine1', spine(acc, sway * .3 + yaw * .1, 0)); acc += P.s2 + flex * .7; this.put('spine2', spine(acc, -sway * .5 + yaw * .7, -sway * .3), V(0, breathe * .0008, 0)); acc += P.ch + flex * .3 - this.squash * .03; this.put('chest', spine(acc, -sway + yaw * 1.3 + scA * rake * Math.sin(this.scrT * 10.05) * .07, -sway * .6), V(0, breathe * .0012, 0));
    // head: steadied against the body and turned toward whatever he is watching
    const L = this.look, lk = 1 - Math.exp(-dt * 7); L.yaw += (clamp(this.lookT.yaw, -1.25, 1.25) - L.yaw) * lk; L.pitch += (clamp(this.lookT.pitch, -.7, .8) - L.pitch) * lk; const free = 1 - clamp(P.roll, 0, 1) * .7, hy = L.yaw * free, hp = L.pitch * free;
    this.put('neck', spine(acc * .55 + P.neck + hp * .25 - g * r * .10, yaw * 1.6 + hy * .42 + P.neckYaw, 0)); const nod = g * (1 - r) * Math.sin(ph * 2 + .6) * .025 + breathe * .006; const hq = spine(P.headPitch + hp + nod + g * .05, yaw * 2 + hy + P.headYaw, P.headRoll + (this.tilt || 0)); this.put('head', hq);
    this.mouth = Math.max(0, this.mouth - dt * 0); this.put('jaw', hq.clone().multiply(eul(this.mouth * .42, 0, 0)));
    ['L', 'R'].forEach((s, i) => { const m = i ? -1 : 1, tw = this.ear[i]; this.put('ear' + s, hq.clone().multiply(eul(-.10 * r * g - tw * .25 - (st.pose === 'flop' ? .1 : 0), m * (tw * .55 + .10 * r * g), m * (-.06 - tw * .15 - .25 * r * g)))); });
    // legs
    const OFF = { R0: 0, R1: .25, L0: .5, L1: .75 }, RUN = { R0: 0, L0: .09, R1: .50, L1: .60 };
    for (const l of this.legs) {
      const id = l.s + l.f, side = l.s === 'L' ? 1 : -1; let o = (lerp(OFF[id], RUN[id], r) + this.phase) % 1, z, h, swing = o >= duty;
      if (!swing) { z = lerp(.5, -.5, o / duty); h = 0; } else { const q = (o - duty) / (1 - duty); z = lerp(-.5, .5, smooth(q)); h = Math.sin(Math.PI * Math.pow(q, .85)); }
      const loose = P.free * clamp(P.roll, 0, 1); const lz = z * stride * g, lh = h * g * lerp(.026, .045, r); let foot = V(l.foot.x + (l.f ? P.fx : P.hx) * side + turn * -.004 * side, l.foot.y, l.foot.z + (l.f ? P.fz : P.hz) + lz); foot.x *= 1 - .22 * g; foot.x += turn * .012 * z * g * (l.f ? 1 : -1);
      let fold = swing ? h * g : 0, toe = P.toe; if (l.f && P.paws) { foot.y += P.paws; }
      // scratching: a long reach up the post first, then alternate rakes with nearly straight arms
      const sc = l.f && scA > .01 ? scA : 0;
      if (l.f && side > 0 && this.swat > 0) { const q = 1 - this.swat, a = Math.sin(Math.PI * Math.min(1, q * 1.15)); foot.y += a * .115; foot.z += a * .10; foot.x += Math.sin(q * 6.28) * .035; fold = Math.max(fold, a * .3); toe = a * -.5; }
      if (P.free < .5 && sc < .5) { let gy = feet(foot.x, foot.z); if (gy === null) for (let q = .85; q > .1 && gy === null; q -= .15) { const cx = foot.x * lerp(1, q, .5), cz = lerp(-.01, foot.z, q); gy = feet(cx, cz); if (gy !== null) { foot.x = cx; foot.z = cz; } } l.y += ((gy ?? 0) - l.y) * (1 - Math.exp(-dt * 18)); } else l.y *= Math.exp(-dt * 10);
      foot.y += lh + l.y * (1 - P.free);
      if (sc) { const a = stroke(side > 0 ? 0 : .5), hi = (side > 0 ? .012 : -.012) * (1 - rake); foot.lerp(V(.030 * side, SR.y + hi - a.d * .065 * rake, (st.wall ?? SR.dist) - .012 - a.off * .035 * rake), sc); fold *= 1 - sc; }
      if (loose > .01) foot.lerp(LYING[id].clone().add(V(0, breathe * .0010 * side, Math.sin(this.t * .7 + side + l.f * 2) * .003)), loose);
      let q0, S; if (l.f) { const a = clamp(-(foot.z - l.foot.z) * 2.6 - P.scap * .6 - sc * .5 - loose * .3, -1.2, .5); const c = w.chest; q0 = this.put('scap' + l.s, c.q.clone().multiply(eul(a * .45, 0, 0)), V(0, (foot.z - l.foot.z) * -.02, 0)).q; S = this.put(l.n[0], q0).p;
        if (loose < .01) { const T0 = foot.clone().add(V(0, l.l3 * .95, -l.l3 * .3)); if (sc) T0.lerp(foot.clone().addScaledVector(S.clone().sub(foot).normalize(), l.l3), sc); const gap = T0.distanceTo(S) - (l.l1 + l.l2) * lerp(.985, .997, sc); if (gap > 0 || sc) { /* raking: the shoulder blade slides back and forth so the elbow stays straight */ const slide = T0.sub(S).normalize().multiplyScalar(clamp(gap, -.05 * sc, .04 + .01 * sc)).applyQuaternion(c.q.clone().invert()); slide.y += (foot.z - l.foot.z) * -.02; this.put('scap' + l.s, q0, slide); S = this.put(l.n[0], q0).p; } } } else S = this.put(l.n[0], w.hips.q).p;
      const inc = l.f ? lerp(P.hand, -.35, fold) + clamp(-(foot.z - l.foot.z) * 1.6, -.2, .5) * g : lerp(P.meta, .45, fold) + clamp(-lz * 2.4, -.35, .3); let d3 = l.f ? V(0, Math.sin(inc), -Math.cos(inc)) : V(0, Math.sin(inc), -Math.cos(inc)); 
      // off the ground, or lying down, the paw simply carries on the line of the leg
      const line = Math.max(loose, sc); if (line > .01) { const u = S.clone().sub(foot).normalize(); if (loose > .01) u.add(l.f ? V(.10, 0, -.06) : V(-.30, 0, -.16)); d3.lerp(u.normalize(), line).normalize(); }
      const T = foot.clone().addScaledVector(d3, l.l3), D = T.clone().sub(S); let len = D.length(); const max = (l.l1 + l.l2) * .995; if (len > max) { T.copy(S).addScaledVector(D, max / len); D.copy(T).sub(S); len = max; } len = Math.max(len, Math.abs(l.l1 - l.l2) + .004); D.normalize();
      const pole = (l.f ? V(side * .06, -.12, -1) : V(side * .28, .25, 1)); if (sc) pole.lerp(V(side * .10, -D.z, D.y), sc); /* elbows stay on the underside of a raised arm */ if (loose > .01) pole.applyQuaternion(Q().slerp(Rroll, loose)); pole.addScaledVector(D, -pole.dot(D)).normalize(); const ca = clamp((l.l1 * l.l1 + len * len - l.l2 * l.l2) / (2 * l.l1 * len), -1, 1), sa = Math.sqrt(1 - ca * ca), J = S.clone().addScaledVector(D, ca * l.l1).addScaledVector(pole, sa * l.l1);
      const aim = (n, i, from, to, base) => { const dir = to.clone().sub(from).normalize(), cur = l.d[i].clone().applyQuaternion(base); return this.put(n, Q().setFromUnitVectors(cur, dir).multiply(base)); }, bq = loose > .5 ? Rroll : Q();
      this.w[l.n[0]].p = S; aim(l.n[0], 0, S, J, bq); aim(l.n[1], 1, J, T, bq); aim(l.n[2], 2, T, foot, bq); { const flat = Q().multiply(eul(toe + fold * (l.f ? .9 : .7), 0, 0)); if (sc) flat.slerp(eul(-1.35, 0, 0), sc); if (loose > .01) flat.slerp(w[l.n[2]].q.clone().multiply(eul(l.f ? .75 : .85, 0, 0)), loose); this.put(l.n[3], flat); }
    }
    // tail: each joint chases its target with a little spring, so it trails behind turns
    const happy = g * (1 - r) * .95 + (st.pose === 'stand' ? .15 : 0), tq = Rroll; let py = 0, pp = 0;
    this.tail.forEach((s, i) => {
      const u = i / 7, idle = Math.sin(this.t * 1.1 - i * .55) * .16 * u + Math.sin(this.t * .43 + 1 - i * .3) * .14 * u, pt = P.tail + P.tailTip * u + happy * (1.15 - .35 * u) + r * g * (.15 - .1 * u) + idle * .25 * (st.pose === 'flop' ? 2 : P.hipY > .15 ? 1 : .15), yt = P.tailYaw * Math.min(1, u * 3) + P.tailCurl * u + idle * (st.pose === 'flop' ? 0 : P.hipY > .15 ? 1 : .35) - this.lag * .22 * u + g * Math.sin(ph - i * .5) * .10 * u;
      const kk = 90 - i * 6, c = 13; s.vp += ((pt - s.p) * kk - s.vp * c) * dt; s.vy += ((yt - s.y) * kk - s.vy * c) * dt; s.p += s.vp * dt; s.y += s.vy * dt; this.put('tail' + i, tq.clone().multiply(eul(0, s.y, 0)).multiply(eul(s.p, 0, 0)));
    });
    // small involuntary things
    if ((this.blinkT -= dt) < 0) { this.blinkT = 1.8 + Math.random() * 4.5; this.bl = 0; } if (this.bl !== undefined) { this.bl += dt / (st.pose === 'loaf' || st.pose === 'flop' ? .55 : .2); this.blink = Math.sin(Math.PI * Math.min(1, this.bl)); if (this.bl >= 1) { this.bl = undefined; this.blink = 0; } }
    if ((this.earT -= dt) < 0) { this.earT = 1.2 + Math.random() * 5; this.ei = Math.random() < .5 ? 0 : 1; this.et = 0; } if (this.et !== undefined) { this.et += dt / .32; this.ear[this.ei] = Math.sin(Math.PI * Math.min(1, this.et)) * .8; if (this.et >= 1) { this.et = undefined; this.ear[this.ei] = 0; } }
    const slp = { sit: .10, loaf: .42, flop: .30 }[st.pose] || .04; this.sleepy += (slp - this.sleepy) * (1 - Math.exp(-dt * 1.5)); const bl = clamp(Math.max(this.sleepy, this.blink), 0, 1);
    this.cat.eyes.forEach((e, i) => { e.blink.value = bl; e.pupil.value += (this.pupil - e.pupil.value) * (1 - Math.exp(-dt * 3)); e.gaze.value.set(clamp(this.lookT.yaw - L.yaw, -.3, .3) * -.35, clamp(L.pitch - this.lookT.pitch, -.2, .2) * .4); });
    this.swat = Math.max(0, this.swat - dt / .55);
  }
}
