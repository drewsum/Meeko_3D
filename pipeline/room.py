"""Builds the living room: geometry, lightmap layout, collision boxes and loose objects.

Coordinates are metres, Y up. Every surface is a small grid ("chart") so that its place in the
lightmap is known exactly. Writes pipeline/build/room.npz for the Blender bake, and web/assets/room.*
"""
import json, os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); WEB = os.path.join(HERE, '..', 'web', 'assets'); BUILD = os.path.join(HERE, 'build'); os.makedirs(BUILD, exist_ok=True)
R = np.random.default_rng(11); pi = np.pi
X0, X1, Z0, Z1, HT = -3.6, 3.6, -2.9, 2.9, 2.55
MATS = {  # texture, metres per repeat, roughness, normal strength, specular
 'floor': ('floor', 1.6, .34, .5, 1), 'wall': ('wall', 1.1, .95, .35, .3), 'ceil': (None, 1, .95, 0, .2), 'trim': (None, 1, .45, 0, .8), 'darkwood': ('darkwood', .9, .45, .4, .8), 'oak': ('oak', .8, .5, .35, .8),
 'fabric': ('fabric', .16, 1, .8, .1), 'plush': ('plush', .28, 1, 1, .05), 'sisal': ('sisal', .22, 1, 1, .1), 'rug': ('rug', 0, 1, 0, .05), 'art': ('art', 0, .5, 0, .4), 'book': (None, 1, .7, 0, .5), 'black': (None, 1, .4, 0, 1),
 'ceramic': (None, 1, .18, 0, 1.2), 'leaf': ('leaf', 0, .45, 0, .9), 'curtain': ('fabric', .1, 1, .3, .05), 'plaid': ('plaid', .45, 1, 0, .1), 'card': ('card', .5, .95, 0, .1), 'cloth': ('fabric', .10, 1, .5, .1), 'glow': (None, 1, 1, 0, 0), 'soil': (None, 1, 1, 0, 0)}
charts, solids, cur = [], [], {'dens': 1.}
def chart(P, N, UV, size, mat, col=(1, 1, 1)):
    charts.append(dict(P=np.asarray(P, float), N=np.asarray(N, float), UV=np.asarray(UV, float), size=size, mat=mat, col=col, dens=cur['dens']))
def solid(lo, hi, kind='wood', top=True, name=None): solids.append(dict(min=[round(float(v), 4) for v in lo], max=[round(float(v), 4) for v in hi], kind=kind, top=top, **({'name': name} if name else {})))
def rot(ax, a):
    c, s = np.cos(a), np.sin(a); return np.array({'x': [[1, 0, 0], [0, c, -s], [0, s, c]], 'y': [[c, 0, s], [0, 1, 0], [-s, 0, c]], 'z': [[c, -s, 0], [s, c, 0], [0, 0, 1]]}[ax], float)
def box(c, s, mat, r=.006, col=(1, 1, 1), sol=None, puff=0, M=None, seg=2, skip='', fit=None, top=True, grainx=None, sub=1, name=None):
    """rounded box; c centre, s full size, sol = surface kind to collide with"""
    c, h = np.array(c, float), np.array(s, float) / 2; r = min(r, h.min() * .98)
    for a in range(3):
        for sg in (1, -1):
            if 'xyz'[a] + '+-'[sg < 0] in skip: continue
            u, v = (a + 1) % 3, (a + 2) % 3
            def ln(k):
                b = r * np.tan(np.linspace(0, pi / 4, seg + 1)); m = np.linspace(-(h[k] - r), h[k] - r, sub + 1); return np.unique(np.round(np.r_[-(h[k] - r) - b, m, (h[k] - r) + b], 7))
            U, W = np.meshgrid(ln(u), ln(v), indexing='ij'); p = np.zeros(U.shape + (3,)); p[..., a] = sg * h[a]; p[..., u] = U; p[..., v] = W
            inner = np.clip(p, -(h - r), h - r); d = p - inner; n = d / np.linalg.norm(d, axis=-1, keepdims=True); q = inner + r * n
            if puff: k = np.clip(1 - (p[..., u] / h[u]) ** 2, 0, 1) * np.clip(1 - (p[..., v] / h[v]) ** 2, 0, 1); q[..., a] += sg * puff * k; g = np.gradient(q, axis=(0, 1)); n2 = np.cross(g[0], g[1]) * sg; n = n2 / np.maximum(np.linalg.norm(n2, axis=-1, keepdims=True), 1e-9)
            if sg < 0: q, n, U, W = q[::-1], n[::-1], U[::-1], W[::-1]
            # texture runs along the longest side
            uv = np.stack([U, W], -1) if h[u] >= h[v] else np.stack([W, U], -1)
            uv = uv + R.random(2) * 3 if fit is None else np.stack([(U / h[u] + 1) / 2, (W / h[v] + 1) / 2], -1)
            if fit is not None: uv = fit(a, sg, uv)
            if M is not None: q, n = q @ M.T, n @ M.T
            chart(q + c, n, uv, (2 * h[u], 2 * h[v]), mat, col)
    if sol: solid(c - h, c + h, sol, top, name)
def cyl(a, b, r0, r1, mat, n=20, caps='tb', col=(1, 1, 1), sol=None, bow=0, rows=1, inside=False):
    a, b = np.array(a, float), np.array(b, float); ax = b - a; L = np.linalg.norm(ax); ax /= L; t = np.array([1, 0, 0]) if abs(ax[0]) < .9 else np.array([0, 0, 1]); e = np.cross(ax, t); e /= np.linalg.norm(e); g = np.cross(ax, e)
    th = np.linspace(0, 2 * pi, n + 1); vv = np.linspace(0, 1, rows + 1); rr = r0 + (r1 - r0) * vv + bow * np.sin(pi * vv); dr = np.gradient(rr, vv * L) if rows > 1 else np.full(2, (r1 - r0) / L)
    ring = np.cos(th)[:, None] * e + np.sin(th)[:, None] * g; P = a + ring[:, None] * rr[None, :, None] + ax * (vv * L)[None, :, None]; N = ring[:, None] - ax * dr[None, :, None]; N = N / np.linalg.norm(N, axis=-1, keepdims=True)
    UV = np.stack(np.meshgrid(th * max(r0, r1), vv * L, indexing='ij'), -1);
    if inside: P, N, UV = P[::-1], -N[::-1], UV[::-1]
    chart(P, N, UV, (2 * pi * max(rr), L), mat, col)
    for k, (q, r_, s) in {'t': (b, rr[-1], 1), 'b': (a, rr[0], -1)}.items():
        if k in caps:
            rad = np.array([.0, 1]) * r_; P = q + ring[:, None] * rad[None, :, None]; D = np.stack(np.meshgrid(th, rad, indexing='ij'), -1); UV = np.stack([D[..., 1] * np.cos(D[..., 0]), D[..., 1] * np.sin(D[..., 0])], -1); N = np.broadcast_to(ax * s, P.shape)
            if s > 0: P, N, UV = P[::-1], N[::-1], UV[::-1]
            charts.append(dict(P=P[:, ::-1] if s > 0 else P[:, ::-1], N=N, UV=UV[:, ::-1], size=(2 * r_, 2 * r_), mat=mat, col=col, dens=cur['dens'], disc=True))
    if sol: r = max(r0, r1); lo, hi = np.minimum(a, b), np.maximum(a, b); m = r * (1 - np.abs(ax)); solid(lo - m, hi + m, sol)
def sheet(P, mat, col=(1, 1, 1), uv=None, size=None):          # free-form grid seen from both sides
    P = np.asarray(P, float); g = np.gradient(P, axis=(0, 1)); N = np.cross(g[0], g[1]); N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9); du = np.linalg.norm(np.diff(P, axis=0), axis=-1).sum(0).max(); dv = np.linalg.norm(np.diff(P, axis=1), axis=-1).sum(1).max()
    if uv is None: uv = np.stack(np.meshgrid(np.linspace(0, du, P.shape[0]), np.linspace(0, dv, P.shape[1]), indexing='ij'), -1)
    chart(P, N, uv, size or (du, dv), mat, col); chart(P[::-1] - N[::-1] * .0008, -N[::-1], uv[::-1], size or (du, dv), mat, col)
# Furniture is built around one spot, then moved as a group: start() before it, settle() after.
# Turns are quarters, so collision boxes stay square to the room. settle() returns the same move for a single point.
def start(): return len(charts), len(solids)
def settle(g, pivot, to, turn=0):
    M = np.round(rot('y', turn * pi / 2)); a, b = np.array([pivot[0], 0, pivot[1]]), np.array([to[0], 0, to[1]]); f = lambda p: (np.asarray(p, float) - a) @ M.T + b
    for c in charts[g[0]:]: c['P'] = f(c['P']); c['N'] = c['N'] @ M.T
    for s in solids[g[1]:]: q = np.stack([f(s['min']), f(s['max'])]); s['min'], s['max'] = np.round(q.min(0), 4).tolist(), np.round(q.max(0), 4).tolist()
    return f
hexc = lambda s: tuple(((int(s[i:i + 2], 16) / 255) ** 2.2) for i in (0, 2, 4))

# ---------------------------------------------------------------------- shell
WIN = [(-1.95, -.75), (.55, 1.75)]; WY0, WY1, T = .52, 2.12, .22
box((0, -.05, 0), (X1 - X0 + .4, .1, Z1 - Z0 + .4), 'floor', 0.0005, sub=1, skip='x+x-z+z-y-'); solid((-9, -1, -9), (9, 0, 9), 'floor')
box((0, HT + .05, 0), (X1 - X0 + .5, .1, Z1 - Z0 + .5), 'ceil', .001, (.86, .85, .82), skip='x+x-z+z-')
wall = lambda c, s, **k: box(c, s, 'wall', .001, sol='wall', **k)
wall((0, HT / 2, Z0 - .1), (X1 - X0 + .4, HT, .2)); wall((0, HT / 2, Z1 + .1), (X1 - X0 + .4, HT, .2)); wall((X1 + .1, HT / 2, 0), (.2, HT, Z1 - Z0))
xs = X0 - T / 2; zz = [Z0] + [v for w in WIN for v in w] + [Z1]
for a, b in zip(zz[::2], zz[1::2]): wall((xs, HT / 2, (a + b) / 2), (T, HT, b - a))
for a, b in WIN:
    m, w = (a + b) / 2, b - a; wall((xs, WY0 / 2, m), (T, WY0, w)); wall((xs, (WY1 + HT) / 2, m), (T, HT - WY1, w)); solid((X0 - .30, WY0, a), (X0 - T + .05, WY1, b), 'glass')
    box((X0 + .06, WY0 + .015, m), (.42, .035, w + .16), 'trim', .008, (.82, .80, .76), sol='wood', name='sill')                                              # deep sill to lounge on
    fx = X0 - T + .04; tr = lambda c, s: box(c, s, 'trim', .004, (.84, .82, .78))
    for z in (a + .025, b - .025): tr((fx, (WY0 + WY1) / 2, z), (.06, WY1 - WY0, .05))
    for y in (WY0 + .055, WY1 - .025, (WY0 + WY1) / 2 + .1): tr((fx, y, m), (.055, .05, w))
    for k in (1, 2): tr((fx, (WY0 + WY1) / 2, a + w * k / 3), (.03, WY1 - WY0, .022))
    for y in (.95, 1.75): tr((fx, y, m), (.03, .022, w))
    for z in (a - .05, b + .05): tr((X0 + .012, (WY0 + WY1) / 2 + .02, z), (.03, WY1 - WY0 + .06, .1))
    tr((X0 + .015, WY1 + .06, m), (.045, .12, w + .26)); cyl((X0 + .10, WY1 + .20, a - .34), (X0 + .10, WY1 + .20, b + .34), .012, .012, 'black', 10, col=(.03, .03, .03))
    for zc, s in ((a - .20, 1), (b + .20, -1)):                                                                                                       # curtains
        u = np.linspace(0, 1, 40); v = np.linspace(0, 1, 7); U, Vv = np.meshgrid(u, v, indexing='ij'); fold = np.sin(U * 2 * pi * 5.5) * (.022 + .016 * Vv); P = np.stack([X0 + .10 + fold, WY1 + .19 - Vv * (WY1 + .15), zc + (U - .5) * (.30 + .04 * Vv)], -1); sheet(P, 'curtain', (.95, .92, .86))
bb = lambda c, s: box(c, s, 'darkwood', .012)
bb((0, .06, Z0 + .01), (X1 - X0, .12, .025)); bb((0, .06, Z1 - .01), (X1 - X0, .12, .025)); bb((X0 + .01, .06, 0), (.025, .12, Z1 - Z0)); dz = 1.95                                                                              # the door, on the right wall
for a, b in ((Z0, dz - .52), (dz + .52, Z1)): bb((X1 - .01, .06, (a + b) / 2), (.025, .12, b - a))
cr = lambda c, s: box(c, s, 'trim', .018, (.84, .82, .78))                                                                          # crown moulding
cr((0, HT - .035, Z0 + .025), (X1 - X0, .07, .05)); cr((0, HT - .035, Z1 - .025), (X1 - X0, .07, .05)); cr((X0 + .025, HT - .035, 0), (.05, .07, Z1 - Z0)); cr((X1 - .025, HT - .035, 0), (.05, .07, Z1 - Z0))
box((X1 - .012, 1.02, dz), (.05, 2.04, .84), 'darkwood', .004)
for y, h in ((.50, .62), (1.38, .92)):
    for z in (-.19, .19): box((X1 - .040, y, dz + z), (.012, h, .27), 'darkwood', .005, (.82, .82, .82))
for z in (-.47, .47): box((X1 - .02, 1.06, dz + z), (.055, 2.12, .10), 'darkwood', .008)
box((X1 - .02, 2.13, dz), (.055, .11, 1.06), 'darkwood', .008); cyl((X1 - .03, 1.0, dz - .35), (X1 - .09, 1.0, dz - .35), .012, .024, 'black', 14, col=(.35, .28, .16))

# ------------------------------------------------------------------ furniture
g = start(); box((.75, .006, .55), (2.7, .012, 3.7), 'rug', .004, fit=lambda a, s, uv: uv[..., ::-1] if a == 1 else uv * 0 + .02)
settle(g, (.75, .55), (.35, -.45), 1)
def picture(c, axis, w, h, i, frame=(.02, .02, .02), side=1):
    s = lambda d, a, b: (a, b, d) if axis == 'z' else (d, b, a); off = lambda d: (c[0], c[1], c[2] + d * side) if axis == 'z' else (c[0] + d * side, c[1], c[2])
    for q in (1, -1): o = off(.012); box((o[0] + (q * w / 2 if axis == 'z' else 0), o[1], o[2] + (q * w / 2 if axis == 'x' else 0)), s(.028, .024, h + .024), 'black', .003, frame); box((o[0], o[1] + q * h / 2, o[2]), s(.028, w, .024), 'black', .003, frame)
    box(off(.006), s(.01, w, h), 'trim', .001, (.86, .85, .82)); g = np.linspace(-.5, .5, 2); aw, ah = w * .66, h * .66; U, W = np.meshgrid(g, g, indexing='ij'); o = off(.0125)
    if axis == 'z': P = np.stack([o[0] + U * aw * side, o[1] + W * ah, 0 * U + o[2]], -1); N = (0, 0, side)
    else: P = np.stack([0 * U + o[0], o[1] + W * ah, o[2] - U * aw * side], -1); N = (side, 0, 0)
    asp = min(1, aw / ah); ash = min(1, ah / aw); uv = np.stack([(i % 3 + .5 + U * asp * .98) / 3, 1 - (i // 3 + .5 - W * ash * .98) / 2], -1); chart(P, np.broadcast_to(np.array(N, float), P.shape), uv, (aw, ah), 'art')
# sofa on the back wall, looking down the room
g = start()
sx, sz = 3.05, .85; F = (1., .97, .92)
box((sx - .02, .17, sz), (.92, .14, 2.08), 'fabric', .03, F); solid((sx - .47, .04, sz - 1.04), (sx + .47, .43, sz + 1.04), 'fabric', name='sofa')
for k in (-1, 1): box((sx - .08, .335, sz + k * .43), (.80, .19, .85), 'fabric', .055, F, puff=.018, sub=6)
box((sx + .37, .50, sz), (.20, .62, 2.08), 'fabric', .07, F, sol='fabric', sub=2, name='sofaback')
for k in (-1, 1): box((sx + .20, .62, sz + k * .43), (.21, .44, .84), 'fabric', .08, F, puff=.03, M=rot('z', -.16), sub=6)
for k in (-1, 1): box((sx - .02, .36, sz + k * 1.11), (.92, .52, .19), 'fabric', .07, F, sol='fabric', sub=2, name='arm')
for a in (-.38, .36):
    for k in (-1, 1): cyl((sx + a, 0, sz + k * 1.05), (sx + a, .11, sz + k * 1.05), .016, .022, 'darkwood', 12)
box((sx + .02, .60, sz - .70), (.15, .40, .42), 'cloth', .07, hexc('5f7f86'), puff=.04, M=rot('y', -.25) @ rot('z', -.30), sub=8); box((sx + .0, .58, sz + .74), (.15, .38, .40), 'cloth', .07, hexc('c08a4a'), puff=.04, M=rot('y', .3) @ rot('z', -.34), sub=8)
u = np.linspace(0, 1, 30); v = np.linspace(-.5, .5, 14); path = np.array([(sx + .50, .55), (sx + .485, .80), (sx + .43, .835), (sx + .33, .835), (sx + .25, .80), (sx + .13, .62), (sx + .04, .468), (sx - .20, .472), (sx - .43, .458), (sx - .515, .40), (sx - .53, .22)]); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]; pu = np.stack([np.interp(u * s[-1], s, path[:, i]) for i in (0, 1)], -1)
P = np.stack([np.repeat(pu[:, :1], 14, 1), pu[:, 1:] + .006 + .006 * np.sin(v * 21 + u[:, None] * 6), sz + .10 + v[None] * .62 + .02 * np.sin(u * 7)[:, None]], -1); sheet(P[:, ::-1], 'plaid')
settle(g, (sx, sz), (.35, -2.35), 1)
# coffee table
g = start()
tx, tz = 1.45, .85; box((tx, .405, tz), (.62, .035, 1.12), 'oak', .01, sol='wood', name='coffee'); box((tx, .14, tz), (.54, .02, 1.02), 'oak', .006, sol='wood')
for a in (-1, 1):
    for b in (-1, 1): box((tx + a * .285, .195, tz + b * .535), (.028, .39, .028), 'black', .003, (.025, .025, .028), sol='metal', top=False)
for i, (w, d, c) in enumerate(((.20, .27, '35505c'), (.18, .25, 'a5583e'), (.16, .22, 'd9cdb4'))): box((tx - .1, .4345 + i * .024, tz - .32), (w, .023, d), 'book', .003, hexc(c), M=rot('y', .2 * i - .1))
solid((tx - .2, .42, tz - .46), (tx, .494, tz - .18), 'wood')
at_table = settle(g, (tx, tz), (.35, -.75), 1)
# bookcase, front wall beside the tall tree
g = start()
bx, bw, bd, bh = -2.35, 1.30, .32, 1.86; bz = Z0 + bd / 2 + .005
for a in (-1, 1): box((bx + a * (bw / 2 - .012), bh / 2, bz), (.024, bh, bd), 'darkwood', .003, sol='wood')
box((bx, bh / 2, Z0 + .012), (bw, bh, .012), 'darkwood', .002); SH = [.07, .44, .80, 1.15, 1.50, bh]
for y in SH: box((bx, y - .012, bz), (bw - .04 if y < bh else bw + .02, .024, bd), 'darkwood', .003, sol='wood', name='bookcase')
BC = ['7b2f2a', '2f4858', 'c9b48a', '4a5a3c', '8a6a45', '23303d', 'b8a99a', '6b3b4a', 'd8d2c4', '9c5a32', '3b4b63', '556b5d']
for si, y in enumerate(SH[:-1]):
    x = bx - bw / 2 + .03; end = bx + bw / 2 - .03; gap = {0: (.35, .75), 1: (.75, 1.2), 2: (.1, .45), 3: (.6, 1.0), 4: (.2, .7)}[si]; g0, g1 = [bx - bw / 2 + q for q in gap]; st = None
    while x < end - .03:
        if g0 < x < g1:
            if st is not None: solid((st, y, Z0 + .05), (x, y + .24, Z0 + .25), 'wood', False); st = None
            x = g1; continue
        if st is None: st = x
        w = R.uniform(.016, .042); h = R.uniform(.19, .275) if si else R.uniform(.22, .32); d = R.uniform(.14, .19); lean = 0; box((x + w / 2, y + h / 2, Z0 + .06 + d / 2), (w * .96, h, d), 'book', .002, hexc(BC[R.integers(12)]), seg=1, skip='x-y-z-' if False else 'y-z-'); x += w
    if st is not None: solid((st, y, Z0 + .05), (min(x, end), y + .24, Z0 + .25), 'wood', False)
box((bx + .30, bh + .09, bz), (.34, .18, .24), 'card', .004, sol='card')
at_books = settle(g, (bx, Z0), (-1.55, Z1), 2)
# media console with a turntable and speakers, right wall
g = start()
mx, mw, mh, md = .15, 1.90, .50, .42; mz = Z0 + md / 2 + .02
box((mx, .30, mz), (mw, .38, md), 'oak', .006); solid((mx - mw / 2, .10, mz - md / 2), (mx + mw / 2, .49, mz + md / 2), 'wood', name='console')
for k in range(4): box((mx - mw / 2 + mw * (k + .5) / 4, .30, mz + md / 2 + .004), (mw / 4 - .012, .345, .014), 'oak', .003, (.9, .88, .85)); cyl((mx - mw / 2 + mw * (k + (.85 if k % 2 == 0 else .15)) / 4, .33, mz + md / 2 + .008), (mx - mw / 2 + mw * (k + (.85 if k % 2 == 0 else .15)) / 4, .33, mz + md / 2 + .026), .007, .010, 'black', 10, col=(.03, .03, .03))
for a in (-1, 1):
    for b in (-1, 1): cyl((mx + a * (mw / 2 - .1), 0, mz + b * .14), (mx + a * (mw / 2 - .1), .115, mz + b * .14), .012, .02, 'black', 12, col=(.03, .03, .03))
for a in (-1, 1):
    c = mx + a * .80; box((c, .49 + .15, mz - .02), (.19, .30, .22), 'oak', .006, (.95, .82, .60), sol='wood', name='speaker')
    for y, r in ((.585, .062), (.725, .032)): cyl((c, y, mz + .088), (c, y, mz + .096), r, r * .94, 'black', 24, 't', (.02, .02, .022)); cyl((c, y, mz + .097), (c, y, mz + .101), r * .35, r * .1, 'black', 16, 't', (.05, .05, .055))
box((mx + .1, .525, mz), (.42, .055, .33), 'darkwood', .006, sol='wood'); cyl((mx + .05, .553, mz), (mx + .05, .566, mz), .142, .142, 'black', 40, 't', (.015, .015, .016)); cyl((mx + .05, .566, mz), (mx + .05, .5675, mz), .045, .045, 'book', 24, 't', hexc('b05a3a')); cyl((mx + .265, .55, mz - .10), (mx + .265, .59, mz - .10), .016, .014, 'trim', 14); box((mx + .222, .588, mz - .01), (.008, .006, .20), 'trim', .002, (.6, .6, .6), M=rot('y', .45))
at_console = settle(g, (mx, Z0), (X1, -.10), -1)
# floating shelves: three climb from the sideboard to the bookcase and the tall tree, one is a lookout above the low tree
for i, (x, y, w, back) in enumerate(((-.72, 1.20, .50, 0), (-.05, 1.50, .52, 0), (.50, 1.30, .52, 0), (-1.55, 1.30, .54, 1))):
    g = start()
    box((x, y, Z0 + .135), (w, .035, .27), 'oak', .006, sol='wood', name='shelf'); box((x, y + .022, Z0 + .14), (w - .06, .014, .22), 'plush', .006, (.95, .93, .9))
    for a in (-1, 1): box((x + a * w * .36, y - .055, Z0 + .012), (.022, .10, .012), 'black', .002, (.02, .02, .02)); box((x + a * w * .36, y - .024, Z0 + .11), (.022, .010, .21), 'black', .002, (.02, .02, .02))
    if not back: at_shelf = settle(g, (0, Z0), (0, Z1), 2)
for (x, y, w, h, i) in ((-.42, 1.62, .56, .72, 5), (.35, 1.68, .72, .54, 2), (1.10, 1.60, .52, .68, 4)): picture((x, y, Z0), 'z', w, h, i)
for (z, y, w, h, i) in ((-.10, 1.55, .9, .66, 0), (-.90, 1.62, .5, .5, 3), (.70, 1.52, .5, .66, 1)): picture((X1, y, z), 'x', w, h, i, side=-1)
for (x, y, w, h, i) in ((1.42, 1.62, .62, .46, 0), (.72, 1.86, .40, .50, 1), (.05, 2.14, .40, .40, 3)): picture((x, y, Z1), 'z', w, h, i, side=-1)

# --------------------------------------------------------------------- cat gear
PL = (1., .985, .96)
def platform(c, s, lip=False, name='perch'):
    box(c, s, 'plush', .022, PL, sol='plush', seg=3, name=name)
    if lip:
        x, y, z = c; w, h, d = s; r = .035
        for a, b, L, ax in ((0, 1, w, 'x'), (0, -1, w, 'x'), (1, 0, d, 'z'), (-1, 0, d, 'z')): p = (x + a * (w / 2 - r), y + h / 2 + r * .7, z + b * (d / 2 - r)); q = (L / 2 - r * .5); cyl((p[0] - q * (ax == 'x'), p[1], p[2] - q * (ax == 'z')), (p[0] + q * (ax == 'x'), p[1], p[2] + q * (ax == 'z')), r, r, 'plush', 14, col=PL)
def post(x, z, y0, y1, r=.05, m='sisal'): cyl((x, y0, z), (x, y1, z), r, r, m, 22, ''); solid((x - r, y0, z - r), (x + r, y1, z + r), 'sisal', False, 'post')
def condo(c, s, hole, hr):                                                                                                                       # box with a round doorway on one side
    x, y, z = c; w, h, d = s; t = .03; box((x, y + h / 2 - t / 2, z), (w, t, d), 'plush', .014, PL, sol='plush', name='condo'); box((x, y - h / 2 + t / 2, z), (w, t, d), 'plush', .012, PL, sol='plush')
    for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        cc = (x + a * (w - t) / 2, y, z + b * (d - t) / 2); ss = (t if a else w - 2 * t * 0, h - 2 * t + .01, t if b else d)
        if (a, b) != hole: box(cc, ss, 'plush', .012, PL, sol='plush', top=False); continue
        n = 48; th = np.linspace(0, 2 * pi, n + 1); hw, hh = (d if a else w) / 2, (h - t) / 2; C, S = np.cos(th), np.sin(th); k = np.minimum(hw / np.maximum(np.abs(C), 1e-6), hh / np.maximum(np.abs(S), 1e-6)); oy = -.012
        for side in (1, -1):
            rin, rout = np.stack([C * hr, S * hr + oy], -1), np.stack([C * k, S * k], -1); q = np.stack([rin, rout], 1); off = (a + b) * side * t / 2
            P = np.stack([np.full(q.shape[:2], cc[0] + off), cc[1] + q[..., 1], cc[2] + q[..., 0]], -1) if a else np.stack([cc[0] + q[..., 0], cc[1] + q[..., 1], np.full(q.shape[:2], cc[2] + off)], -1)
            N = np.zeros_like(P); N[..., 0 if a else 2] = (a + b) * side; g = np.cross(P[1, 0] - P[0, 0], P[0, 1] - P[0, 0]) @ N[0, 0]
            if g < 0: P, N, q = P[::-1], N[::-1], q[::-1]
            charts.append(dict(P=P, N=N, UV=q, size=(2 * hw, 2 * hh), mat='plush', col=PL, dens=cur['dens'], disc=True))
        e = np.array((a, 0, b)) * .5 * t; c0 = np.array((cc[0], cc[1] + oy, cc[2])); cyl(c0 - e, c0 + e, hr, hr, 'plush', n, '', PL, inside=True)
        for sgn in (1, -1): L = (hw - hr); o = np.array((b, 0, a), float) * 0 + np.array((0 if a else sgn, 0, sgn if a else 0)) * (hw - L / 2); lo = np.array(cc) + o - np.array([t / 2 if a else L / 2, h / 2, L / 2 if a else t / 2]); solid(lo, lo + np.array([t if a else L, h, L if a else t]), 'plush', False)
# tall tree by the second window
g = start()
cx, cz = 2.45, -2.33
platform((cx, .025, cz), (1.00, .05, .84), name='base'); condo((cx + .19, .235, cz - .12), (.50, .37, .48), (0, 1), .125)
post(cx - .34, cz + .24, .05, .62); post(cx - .34, cz - .28, .05, 1.02); post(cx + .34, cz + .02, .42, 1.40); post(cx + .02, cz - .27, .42, 1.78); post(cx - .33, cz + .24, .66, .67)
platform((cx - .27, .64, cz + .20), (.44, .045, .40)); platform((cx - .28, 1.04, cz - .23), (.46, .045, .36)); platform((cx + .29, 1.42, cz + .05), (.42, .05, .44)); platform((cx + .02, 1.80, cz - .18), (.52, .05, .46), True, 'crow')
cyl((cx - .44, .60, cz + .38), (cx - .44, .40, cz + .38), .002, .002, 'black', 5, ''); cyl((cx - .44, .34, cz + .38), (cx - .44, .40, cz + .38), .022, .012, 'cloth', 12, col=hexc('e0662a'))
settle(g, (cx, cz), (-2.95, 2.33), 2)
# low tree beside the sofa
g = start()
lx, lz = -3.12, -.10
platform((lx, .025, lz), (.62, .05, .66), name='base'); post(lx - .13, lz - .20, .05, .72, .045); post(lx + .16, lz + .18, .05, .34, .045); platform((lx + .10, .36, lz + .14), (.40, .045, .38)); platform((lx - .08, .745, lz - .09), (.46, .05, .46), True, 'nest')
settle(g, (lx, lz), (-1.55, -2.50))
# scratching post, ramp board, bed, box, bowls, tunnel
g = start()
platform((-1.02, .02, 2.42), (.40, .04, .40), name='base'); post(-1.02, 2.42, .04, .74, .048); box((-1.02, .752, 2.42), (.15, .03, .15), 'plush', .014, PL, sol='plush')
settle(g, (-1.02, 2.42), (-3.20, -.10))
g = start()
ex, ez = -.95, -.70; cyl((ex, .0, ez), (ex, .07, ez), .19, .20, 'cloth', 32, 't', hexc('d8cbb8')); solid((ex - .18, 0, ez - .18), (ex + .18, .055, ez + .18), 'plush', name='bed'); a = np.linspace(0, 2 * pi, 37); b = np.linspace(0, 2 * pi, 13); A, Bb = np.meshgrid(a, b, indexing='ij'); rr = .235 + .062 * np.cos(Bb); P = np.stack([ex + rr * np.cos(A), .068 + .062 * np.sin(Bb), ez + rr * np.sin(A)], -1); N = np.stack([np.cos(Bb) * np.cos(A), np.sin(Bb), np.cos(Bb) * np.sin(A)], -1); chart(P[:, ::-1], N[:, ::-1], np.stack([A * .24, Bb * .062], -1)[:, ::-1], (1.5, .39), 'cloth', hexc('8b8f93'))
settle(g, (ex, ez), (-2.05, .45))
g = start()
qx, qz, qw, qh, qd, t = -1.95, 1.55, .52, .30, .42, .008
for c, s in (((0, qh / 2, -qd / 2), (qw, qh, t)), ((-qw / 2, qh / 2, 0), (t, qh, qd)), ((qw / 2, qh / 2, 0), (t, qh, qd)), ((0, qh * .27, qd / 2), (qw, qh * .54, t))): box((qx + c[0], c[1], qz + c[2]), s, 'card', .002, sol='card', top=False)
box((qx, .006, qz), (qw, .01, qd), 'card', .002, sol='card', name='box'); box((qx, .30 + .045, qz - qd / 2 - .055), (qw, t, .14), 'card', .002, M=rot('x', .75)); box((qx - qw / 2 - .06, .30 + .03, qz), (.14, t, qd), 'card', .002, M=rot('z', .5)); box((qx + qw / 2 + .055, .255, qz), (.13, t, qd), 'card', .002, M=rot('z', .95))
settle(g, (qx, qz), (-.45, 1.45), 1)
g = start()
for i, (x, c) in enumerate(((1.42, '3a6a78'), (1.68, 'b9542f'))): z = Z0 + .20; cyl((x, 0, z), (x, .05, z), .085, .072, 'ceramic', 28, '', hexc(c)); cyl((x, .046, z), (x, .012, z), .068, .055, 'ceramic', 28, '', (.8, .78, .74), inside=True); cyl((x, .046, z), (x, .0505, z), .072, .068, 'ceramic', 28, '', (.8, .78, .74)); cyl((x, .010, z), (x, .034 if i else .030, z), .062, .062, 'soil' if i else 'ceramic', 28, 't', (.20, .10, .045) if i else (.42, .52, .56)); solid((x - .07, 0, z - .07), (x + .07, .035, z + .07), 'ceramic', False, 'food' if i else 'water')
box((1.55, .004, Z0 + .21), (.60, .008, .30), 'cloth', .003, hexc('5b6670'))
settle(g, (1.55, Z0), (2.15, Z1), 2)
g = start()
ux, uz, ur, uL = -.55, 1.55, .165, .50                                                                                                       # crinkle tunnel, runs along x
for k in range(5):
    a, b = ux - uL + k * uL * .4, ux - uL + (k + 1) * uL * .4; c = hexc('b9c7c0' if k % 2 else '4f7276')
    for ins in (False, True): cyl((a, ur + .002, uz), (b, ur + .002, uz), ur - .004 * ins, ur - .004 * ins, 'cloth', 32, '', c, bow=-.006, rows=4, inside=ins)
solid((ux - uL, 0, uz - ur - .01), (ux + uL, .22, uz - ur + .01), 'cloth', False); solid((ux - uL, 0, uz + ur - .01), (ux + uL, .22, uz + ur + .01), 'cloth', False)
tun = settle(g, (ux, uz), (1.75, .50), 1); tun = np.stack([tun((ux - uL, 0, uz - ur)), tun((ux + uL, 2 * ur, uz + ur))])
# ---------------------------------------------------------- armchair, lamp, plants
                                                                                                                              # floor lamp in the reading corner
g = start()
cyl((3.18, .0, 2.32), (3.18, .02, 2.32), .13, .13, 'black', 28, 't', (.03, .03, .03)); cyl((3.18, .02, 2.32), (3.18, 1.32, 2.32), .010, .010, 'black', 10, '', (.03, .03, .03)); cyl((3.18, 1.28, 2.32), (3.18, 1.56, 2.32), .19, .13, 'glow', 32, '', (1., .80, .56)); cyl((3.18, 1.28, 2.32), (3.18, 1.56, 2.32), .187, .127, 'glow', 32, '', (1., .84, .62), inside=True); solid((3.12, 0, 2.26), (3.24, 1.5, 2.38), 'metal', False)
settle(g, (3.18, 2.32), (3.25, -2.55))
def armchair(cx, cz, c, face):
    M = rot('y', face); f = lambda p: tuple(np.array((cx, 0, cz)) + M @ np.array(p, float)); col = hexc(c); b = lambda p, s, **k: box(f(p), s, 'cloth', k.pop('r', .05), col, M=M, **k)
    b((0, .20, 0), (.72, .16, .70)); b((0, .34, .03), (.52, .16, .60), puff=.02, sub=6); b((0, .56, -.29), (.70, .62, .17), r=.07); b((-.315, .36, .02), (.13, .34, .68), r=.055); b((.315, .36, .02), (.13, .34, .68), r=.055)
    for x in (-.3, .3):
        for z in (-.28, .28): q = f((x, 0, z)); cyl(q, (q[0], .13, q[2]), .012, .02, 'darkwood', 10)
g = start()
armchair(1.72, 2.36, '6f7f6a', pi); acx, acz = 1.72, 2.36
solid((acx - .36, .06, acz - .35), (acx + .36, .425, acz + .35), 'fabric', name='chair'); solid((acx - .35, .1, acz + .205), (acx + .35, .87, acz + .375), 'fabric'); solid((acx - .38, .1, acz - .36), (acx - .25, .53, acz + .32), 'fabric'); solid((acx + .25, .1, acz - .36), (acx + .38, .53, acz + .32), 'fabric')
settle(g, (acx, acz), (3.02, -1.85), 1)
g = start()
box((.35, .77, Z1 - .19), (1.35, .035, .32), 'oak', .006, sol='wood', name='sideboard'); box((.35, .22, Z1 - .19), (1.27, .02, .28), 'oak', .004, sol='wood')
for a in (-1, 1):
    for b in (-1, 1): box((.35 + a * .635, .38, Z1 - .19 + b * .135), (.026, .76, .026), 'black', .003, (.025, .025, .028), sol='metal', top=False)
box((-.03, .285, Z1 - .19), (.36, .12, .24), 'sisal', .02, (.9, .85, .8)); solid((-.21, .23, Z1 - .31), (.15, .345, Z1 - .07), 'cloth');
at_side = settle(g, (.35, Z1), (1.0, Z1))
def plant(x, z, pr, ph, n, H, L, pot):
    cyl((x, 0, z), (x, ph, z), pr * .74, pr, 'ceramic', 32, 'b', pot, bow=pr * .06, rows=6); cyl((x, ph, z), (x, ph - .03, z), pr * .93, pr * .92, 'ceramic', 32, '', pot, inside=True); cyl((x, ph, z), (x, ph + .001, z), pr, pr * .93, 'ceramic', 32, '', pot); cyl((x, ph - .05, z), (x, ph - .025, z), pr * .93, pr * .93, 'soil', 24, 't', (.045, .030, .022)); solid((x - pr * .85, 0, z - pr * .85), (x + pr * .85, ph, z + pr * .85), 'ceramic', False)
    for i in range(n):
        a = i * 2.39996 + R.uniform(-.3, .3); h = ph + (H - ph) * ((i + 1) / n) ** .75 * R.uniform(.85, 1.05); re = L * (.95 - .55 * i / n) * R.uniform(.8, 1.15); l = L * R.uniform(.75, 1.1); D = np.array([np.cos(a), 0, np.sin(a)]); S = np.array([-D[2], 0, D[0]]); base = np.array([x, ph - .03, z]) + D * .02; tip = np.array([x, h, z]) + D * re
        mid = (base + tip) / 2 + np.array([0, .16 * (h - ph), 0]) - D * re * .18; tt = np.linspace(0, 1, 7)[:, None]; C = (1 - tt) ** 2 * base + 2 * tt * (1 - tt) * mid + tt ** 2 * tip
        for q in range(6): cyl(C[q], C[q + 1], .0045, .0045, 'leaf', 6, '', (.7, .8, .5))
        u = np.linspace(-1, 1, 7); v = np.linspace(0, 1, 9); wv = np.sin(pi * np.clip(v, 0, 1) ** .72) ** .8 * l * .36; droop = -.55 * v ** 2 * l * R.uniform(.5, 1.2); P = tip + D * (v * l)[None, :, None] * .9 + np.array([0, 1, 0]) * (droop[None] + np.abs(u)[:, None] ** 1.5 * wv[None] * .35 + .10 * l * v[None])[..., None] + S * (u[:, None] * wv[None])[..., None]
        sheet(P, 'leaf', (1, 1, 1), uv=np.stack(np.meshgrid((u + 1) / 2, v, indexing='ij'), -1))
plant(-3.10, -2.38, .19, .34, 17, 1.55, .36, hexc('d9d3c6')); plant(3.30, 1.12, .12, .22, 12, .72, .20, hexc('7d8f8a'))
# pendant
g = start()
cyl((.75, HT, .5), (.75, 2.12, .5), .004, .004, 'black', 6, '', (.02, .02, .02)); cyl((.75, 1.93, .5), (.75, 2.13, .5), .21, .045, 'black', 40, 't', (.035, .035, .04), bow=.03, rows=8); cyl((.75, 1.93, .5), (.75, 2.13, .5), .207, .042, 'glow', 40, '', (.95, .78, .55), bow=.03, rows=8, inside=True)
settle(g, (.75, .5), (.35, -.10))

# --------------------------------------------- loose things to bat about (not baked)
cons = .4901; side_y = .7875
pt = lambda f, x, y, z: [round(float(v), 4) for v in f((x, y, z))]
PROPS = [dict(kind='mug', pos=pt(at_table, tx + .16, .4225, tz + .30), col='c2583a'), dict(kind='mug', pos=pt(at_table, tx + .05, .4225, tz + .44), col='e8e1d2'), dict(kind='mug', pos=pt(at_console, mx - .42, cons, mz + .06), col='3f6673'),
 dict(kind='vase', pos=pt(at_side, .62, side_y, Z1 - .20), col='5d7d86'), dict(kind='vase', pos=pt(at_side, .80, side_y, Z1 - .17), col='d9b277', s=.75), dict(kind='mug', pos=pt(at_side, .35, side_y, Z1 - .22), col='7d8f5a'),
 dict(kind='ball', pos=[-.70, .035, -.15], r=.035, col='e0662a'), dict(kind='ball', pos=[-1.35, .045, 1.05], r=.045, col='4f8f9a'), dict(kind='yarn', pos=[.95, .06, 1.35], r=.05, col='c04a4a'), dict(kind='ball', pos=[2.35, .03, -.95], r=.03, col='e8d9a0'), dict(kind='mouse', pos=[.35, .03, .45], r=.026, col='8d8a86'),
 dict(kind='vase', pos=pt(at_books, bx - .42, bh, bz + .03), col='b0866a', s=.8), dict(kind='mug', pos=[.17, 1.5175 + .008, Z1 - .17], col='d8a13c')]

# ---------------------------------------------------------- lightmap layout and output
RES = int(os.environ.get('MEEKO_LM', 4096)); PAD = 3
def pack(scale):
    S = [(max(4, int(np.ceil(c['size'][0] * scale * c['dens'])) + 1), max(4, int(np.ceil(c['size'][1] * scale * c['dens'])) + 1)) for c in charts]; order = sorted(range(len(S)), key=lambda i: -min(S[i][1], S[i][0])); x = y = PAD; row = 0; out = [None] * len(S)
    for i in order:
        w, h = S[i]; flip = h > w; w, h = (h, w) if flip else (w, h)
        if w + 2 * PAD > RES: return None
        if x + w + PAD > RES: x = PAD; y += row + PAD; row = 0
        if y + h + PAD > RES: return None
        out[i] = (x, y, w, h, flip); x += w + PAD; row = max(row, h)
    return out
lo, hi = 20., 1200.
for _ in range(18): m = (lo + hi) / 2; lo, hi = (m, hi) if pack(m) else (lo, m)
place = pack(lo); print(len(charts), 'charts,', round(lo), 'lightmap pixels per metre')
names = list(MATS); acc = {m: dict(P=[], N=[], T=[], L=[], C=[], I=[], n=0) for m in names}
for c, (x, y, w, h, flip) in zip(charts, place):
    P = c['P']; a, b = P.shape[:2]
    if c.get('disc'): q = c['UV'] / np.array(c['size']) + .5; s, t = q[..., 0], q[..., 1]
    else:
        du = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=-1).max(1))]; dv = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=-1).max(0))]; s, t = np.meshgrid(du / max(du[-1], 1e-9), dv / max(dv[-1], 1e-9), indexing='ij')
    if flip: s, t = t, s
    L = np.stack([(x + .5 + s * (w - 1)) / RES, (y + .5 + t * (h - 1)) / RES], -1); A = acc[c['mat']]; rep = MATS[c['mat']][1]; i = np.arange(a * b).reshape(a, b); q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4); tri = np.r_[q[:, [0, 1, 2]], q[:, [0, 2, 3]]]
    p = P.reshape(-1, 3); fn = np.cross(p[tri[:, 1]] - p[tri[:, 0]], p[tri[:, 2]] - p[tri[:, 0]]); ok = np.linalg.norm(fn, axis=1) > 1e-12; tri, fn = tri[ok], fn[ok]
    if (fn * c['N'].reshape(-1, 3)[tri[:, 0]]).sum() < 0: tri = tri[:, ::-1]
    A['P'].append(p); A['N'].append(c['N'].reshape(-1, 3)); A['T'].append((c['UV'] / rep if rep else c['UV']).reshape(-1, 2)); A['L'].append(L.reshape(-1, 2)); A['C'].append(np.broadcast_to(np.array(c['col'], float), p.shape)); A['I'].append(tri + A['n']); A['n'] += len(p)
blob = bytearray(); groups = []; npz = {}
def put(a):
    while len(blob) % 4: blob.append(0)
    o = len(blob); blob.extend(a.tobytes()); return [o, int(a.size)]
for m in names:
    A = acc[m]
    if not A['n']: continue
    P, N, T_, L, C, I = [np.concatenate(A[k]) for k in 'PNTLCI']; npz.update({m + '_P': P, m + '_L': L, m + '_T': T_, m + '_C': C, m + '_I': I, m + '_N': N}); tex, rep, ro, ns, sp = MATS[m]
    groups.append(dict(mat=m, tex=tex, rough=ro, nscale=ns, spec=sp, pos=put(P.astype('<f4')), nor=put(np.round(np.clip(np.c_[N, 0 * N[:, 0]], -1, 1) * 127).astype(np.int8)), uv=put(T_.astype('<f4')), lm=put(np.round(L * 65535).astype('<u2')), col=put(np.round(np.clip(np.c_[C, 0 * C[:, 0] + 1], 0, 1) * 255).astype(np.uint8)), idx=put(I.astype('<u4'))))
    if m in ('curtain', 'leaf') or True: pass
np.savez_compressed(os.path.join(BUILD, 'room.npz'), names=np.array([g['mat'] for g in groups]), tex=np.array([g['tex'] or '' for g in groups]), **npz)
os.makedirs(WEB, exist_ok=True); open(os.path.join(WEB, 'room.bin'), 'wb').write(blob); json.dump(dict(groups=groups, solids=solids, props=PROPS, bounds=[[X0, 0, Z0], [X1, HT, Z1]], windows=[[a, b, WY0, WY1] for a, b in WIN], camera=[dict(min=tun.min(0).round(4).tolist(), max=tun.max(0).round(4).tolist())], spawn=[-.55, 0, .55]), open(os.path.join(WEB, 'room.json'), 'w'))
print('tris', sum(len(npz[g['mat'] + '_I']) for g in groups), 'bytes', len(blob), 'solids', len(solids))
