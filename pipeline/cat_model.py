"""Sculpts, rigs and grooms Meeko. Writes web/assets/meeko.json + meeko.bin.

Units are metres, Y up, the cat faces +Z. The body is a set of signed-distance
primitives blended together and meshed; every primitive is tied to bones, which
gives the skin weights. Fur strands are then scattered over the skin.
"""
import json, os, sys
import numpy as np, cv2
from skimage.measure import marching_cubes
from scipy.spatial import cKDTree
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'web', 'assets')
rng = np.random.default_rng(7)
f32 = np.float32
V = lambda *a: np.array(a, f32)
def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def norm(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)

# ------------------------------------------------------------------ skeleton
BONES = []            # name, parent, world position in bind pose
IDX = {}
def bone(name, parent, pos):
    IDX[name] = len(BONES); BONES.append((name, IDX[parent] if parent else -1, V(*pos)))
bone('hips', None, (0, .212, -.145)); bone('spine1', 'hips', (0, .216, -.08))
bone('spine2', 'spine1', (0, .218, -.01)); bone('chest', 'spine2', (0, .216, .055))
bone('neck', 'chest', (0, .238, .125)); bone('head', 'neck', (0, .300, .172)); bone('jaw', 'head', (0, .302, .222))
HC = V(0, .322, .212)                      # head-local origin
TAIL0, TAIL1, NT = V(0, .232, -.195), V(0, .196, -.475), 8
for i in range(NT):
    bone(f'tail{i}', 'hips' if i == 0 else f'tail{i-1}', TAIL0 + (TAIL1 - TAIL0) * i / NT)
LEG = {}
for s, S in ((1, 'L'), (-1, 'R')):
    F = [(.034 * s, .243, .084), (.041 * s, .180, .124), (.047 * s, .124, .056), (.045 * s, .046, .088), (.045 * s, .020, .100), (.045 * s, .012, .136)]
    H = [(.040 * s, .205, -.138), (.058 * s, .131, -.088), (.050 * s, .081, -.190), (.050 * s, .020, -.174), (.050 * s, .012, -.136)]
    LEG['F' + S], LEG['H' + S] = [V(*p) for p in F], [V(*p) for p in H]
    for n, p, q in (('scap', 'chest', 0), ('uarm', 'scap', 1), ('farm', 'uarm', 2), ('hand', 'farm', 3), ('ftoe', 'hand', 4)):
        bone(n + S, p + S if p != 'chest' else p, F[q])
    for n, p, q in (('thigh', 'hips', 0), ('shin', 'thigh', 1), ('meta', 'shin', 2), ('htoe', 'meta', 3)):
        bone(n + S, p + S if p != 'hips' else p, H[q])
    bone('ear' + S, 'head', HC + V(.036 * s, .026, -.006))
NB = len(BONES)

# ------------------------------------------------------------ distance fields
def cone(p, a, b, ra, rb, sx=1.):
    q = p.copy(); a = a.copy(); b = b.copy()
    if sx != 1.: m = a[0]; q[..., 0] = (q[..., 0] - m) / sx + m; b[0] = (b[0] - m) / sx + m
    ab = b - a; t = np.clip(((q - a) @ ab) / (ab @ ab), 0, 1)
    return np.linalg.norm(q - (a + t[..., None] * ab), axis=-1) - (ra + (rb - ra) * t), t
def ell(p, c, r):
    q = (p - c); k0 = np.linalg.norm(q / r, axis=-1); k1 = np.linalg.norm(q / (r * r), axis=-1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-6)
def smin(a, b, k):
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1); return b + (a - b) * h - k * h * (1 - h)

def body_prims():
    P = []            # (kind, args, blend, group, weights at A, weights at B)
    slim = lambda r, g: r * (.92 if g == 'spine' else 1.)          # Meeko is a small, light cat under all that fur
    c = lambda a, b, ra, rb, k, g, wa, wb=None, sx=1.: P.append((V(*a), V(*b), slim(ra, g), slim(rb, g), sx, k, g, wa, wb or wa))
    c((0, .210, .112), (0, .212, .02), .062, .067, .02, 'spine', None, sx=.90)
    c((0, .200, .128), (0, .186, .06), .040, .040, .03, 'spine', None)
    c((0, .212, .02), (0, .205, -.07), .067, .069, .006, 'spine', None, sx=.96)
    c((0, .205, -.07), (0, .212, -.145), .069, .063, .006, 'spine', None, sx=.98)
    c((0, .212, -.145), (0, .216, -.180), .063, .043, .008, 'spine', None)
    c((0, .222, .105), (0, .292, .178), .050, .043, .03, 'spine', None)
    c((0, .186, .05), (0, .184, -.09), .050, .054, .02, 'spine', None)
    for s, S in ((1, 'L'), (-1, 'R')):
        c((.034 * s, .185, -.055), (.050 * s, .152, -.092), .026, .026, .03, 'H' + S, {'hips': .5, 'spine1': .5}, {'thigh' + S: .7, 'hips': .3}, .8)
        F, H = LEG['F' + S], LEG['H' + S]; g, h = 'F' + S, 'H' + S
        c(F[0], F[1], .029, .027, .030, g, {'scap' + S: 1}, {'scap' + S: .5, 'uarm' + S: .5})
        c(F[1], F[2], .027, .0225, .022, g, {'scap' + S: .3, 'uarm' + S: .7}, {'uarm' + S: .5, 'farm' + S: .5})
        c(F[2], F[3], .0215, .0145, .012, g, {'uarm' + S: .5, 'farm' + S: .5}, {'farm' + S: .5, 'hand' + S: .5})
        c(F[3], F[4], .0145, .0150, .008, g, {'farm' + S: .5, 'hand' + S: .5}, {'hand' + S: .8, 'ftoe' + S: .2})
        c(F[4], F[4] + V(0, -.003, .020), .0165, .0135, .008, g, {'hand' + S: .7, 'ftoe' + S: .3}, {'ftoe' + S: 1}, 1.15)
        c(H[0], H[1], .056, .043, .028, h, {'thigh' + S: .8, 'hips': .2}, {'thigh' + S: .5, 'shin' + S: .5}, .80)
        c(H[0] + V(.004 * s, -.012, -.022), (H[1] + H[2]) / 2 + V(0, .012, -.012), .046, .026, .020, h, {'thigh' + S: .7, 'hips': .3}, {'thigh' + S: .45, 'shin' + S: .55}, .85)   # hamstrings
        c(H[1], H[2], .039, .0125, .014, h, {'thigh' + S: .5, 'shin' + S: .5}, {'shin' + S: .5, 'meta' + S: .5}, .85)
        c(H[2], H[3], .0140, .0145, .007, h, {'shin' + S: .5, 'meta' + S: .5}, {'meta' + S: .7, 'htoe' + S: .3})
        c(H[3] + V(0, -.003, 0), H[3] + V(0, -.006, .030), .0145, .0132, .008, h, {'meta' + S: .7, 'htoe' + S: .3}, {'htoe' + S: 1}, 1.15)
        for q, base, b in ((g, F[4] + V(0, -.009, .030), 'ftoe'), (h, H[3] + V(0, -.009, .038), 'htoe')):
            for i, o in enumerate((-.0125, -.0043, .0043, .0125)):
                z = -.004 if i in (0, 3) else .001
                c(base + V(o, 0, z - .006), base + V(o, -.0008, z + .003), .0072, .0066, .004, q, {b + S: 1})
    for i in range(NT):
        a, b = TAIL0 + (TAIL1 - TAIL0) * i / NT, TAIL0 + (TAIL1 - TAIL0) * (i + 1) / NT
        w = lambda j: {f'tail{min(j, NT-1)}': 1} if j >= NT else ({'hips': .5, 'tail0': .5} if j == 0 else {f'tail{j-1}': .5, f'tail{j}': .5})
        r = lambda j: .0155 * (1 - .5 * j / NT)
        c(a, b, r(i), r(i + 1), .0015 if i else .02, 'tail', w(i), w(i + 1))
    return P
BP = body_prims()
SPZ = [('hips', -.135), ('spine1', -.045), ('spine2', .02), ('chest', .085), ('neck', .150), ('head', .185)]
def spine_w(p):
    W = np.zeros((len(p), NB), f32); z = p[:, 2] + .35 * np.clip(p[:, 1] - .25, 0, .1); zs = np.array([a[1] for a in SPZ])
    i = np.clip(np.searchsorted(zs, z) - 1, 0, len(zs) - 2); t = sstep(0, 1, (z - zs[i]) / (zs[i + 1] - zs[i]))
    ids = np.array([IDX[a[0]] for a in SPZ]); r = np.arange(len(p))
    W[r, ids[i]] += 1 - t; W[r, ids[i + 1]] += t; return W
def body_sdf(p, weights=False):
    d = None; acc = np.zeros((len(p), NB), f32) if weights else None; tot = 0; parts = {}
    for a, b, ra, rb, sx, k, g, wa, wb in BP:
        di, t = cone(p, a, b, ra, rb, sx); d = di if d is None else smin(d, di, k)
        if weights:
            w = np.exp(-np.clip(di, -.02, 1) / .006).astype(f32); tot = tot + w; parts[g] = parts.get(g, 0) + w
            if wa is None: acc += w[:, None] * spine_w(p)
            else:
                for n, x in wa.items(): acc[:, IDX[n]] += w * x * (1 - t)
                for n, x in wb.items(): acc[:, IDX[n]] += w * x * t
    if weights: return acc / tot[:, None], {k: v / tot for k, v in parts.items()}
    return d

# head, in head-local coordinates (origin HC). Proportions measured from photos.
EYE = V(.0208, .0035, .0296); ER = .0106
def eye_frame(s):
    f = norm(V(.27 * s, .05, 1)); r = norm(np.cross(V(0, 1, 0), f)); u = np.cross(f, r)
    a = -.13 * s; return f, r * np.cos(a) - u * np.sin(a), u * np.cos(a) + r * np.sin(a)
def head_sdf(p):
    q = p.copy(); q[..., 0] = np.abs(q[..., 0]); c = lambda *a: cone(q, V(*a[0]), V(*a[1]), a[2], a[3])[0]
    d = ell(q, V(0, .006, -.002), V(.0415, .0335, .0440))
    d = smin(d, ell(q, V(.0275, -.0130, .008), V(.0225, .0205, .0265)), .014)       # cheeks
    d = smin(d, c((0, .014, .030), (0, -.0075, .0500), .0125, .0082), .010)        # bridge
    d = smin(d, c((.010, .0170, .0300), (.028, .0145, .0195), .0085, .0080), .008) # brow
    d = smin(d, c((.020, -.0125, .0295), (.030, -.006, .018), .0110, .0110), .008) # cheekbone
    d = smin(d, ell(q, V(.0105, -.0222, .0430), V(.0140, .0100, .0135)), .0065)     # whisker pads
    d = smin(d, c((0, -.0310, .0380), (0, -.028, .020), .0085, .0150), .010)       # chin
    d = smin(d, c((0, -.004, -.02), (0, -.03, -.05), .036, .040), .02)             # to neck
    e = EYE; d = smin(d, np.linalg.norm(q - e, axis=-1) - (ER + .0010), .003)
    f, r, u = eye_frame(1); w = q - e; a, b = w @ r, w @ u
    carve = (np.sqrt((a / .0092) ** 2 + ((b + .0006) / .0066) ** 2) - 1) * .0065
    d = np.maximum(d, np.where(w @ f > 0, -carve, 1e3 * 0 - .02))
    mouth = np.sqrt((q[..., 1] + .0312 - .35 * np.maximum(q[..., 0] - .004, 0) + .2 * q[..., 0]) ** 2) - .0007
    return np.maximum(d, np.where((q[..., 2] > .030) & (q[..., 0] < .017), -mouth, -1))

def mesh(sdf, lo, hi, h):
    ax = [np.arange(l, u, h, dtype=f32) for l, u in zip(lo, hi)]; n = [len(a) for a in ax]
    vol = np.empty(n, f32)
    for i, x in enumerate(ax[0]):
        g = np.stack(np.meshgrid([x], ax[1], ax[2], indexing='ij'), -1).reshape(-1, 3).astype(f32); vol[i] = sdf(g).reshape(n[1], n[2])
    v, f, _, _ = marching_cubes(vol, 0.); v = v * h + np.array(lo); return v.astype(f32), f[:, ::-1].astype(np.uint32)
def grad(sdf, p, e=.0008):
    return norm(np.stack([sdf(p + V(*o)) - sdf(p - V(*o)) for o in ((e, 0, 0), (0, e, 0), (0, 0, e))], -1)).astype(f32)
def fix(v, f, n):
    fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    return f if (fn * n[f[:, 0]]).sum() > 0 else f[:, ::-1]

print('meshing'); sys.stdout.flush()
bv, bf = mesh(body_sdf, (-.12, -.002, -.50), (.12, .345, .235), .0036); bn = grad(body_sdf, bv); bf = fix(bv, bf, bn)
hv, hf = mesh(head_sdf, (-.058, -.075, -.095), (.058, .046, .066), .0011); hn = grad(head_sdf, hv, .0005); hf = fix(hv, hf, hn)
bv[:, 1] = np.maximum(bv[:, 1], .0008)
BW, BPARTS = body_sdf(bv, True)
def smooth_w(W, f, it):
    from scipy.sparse import coo_matrix
    e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]).astype(int); n = len(W)
    A = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)).tocsr(); A = A + A.T; D = np.asarray(A.sum(1)); 
    for _ in range(it): W = .4 * W + .6 * (A @ W) / D
    return W
BW = smooth_w(BW, bf, 7)
HW = np.zeros((len(hv), NB), f32); back = sstep(-.045, -.085, hv[:, 2] + .4 * hv[:, 1])
jaw = sstep(-.0305, -.0325, hv[:, 1] - .15 * np.abs(hv[:, 0])) * sstep(.008, .022, hv[:, 2]) * sstep(.024, .016, np.abs(hv[:, 0]))
HW[:, IDX['jaw']] = jaw; HW[:, IDX['neck']] = back * (1 - jaw) * .7; HW[:, IDX['head']] = 1 - HW.sum(1)

# ears: cupped sheets, front side opens forward and outward
def ear(s, nu=15, nv=17):
    Ib, Ob, T = V(.0150, .0300, .000), V(.0490, .0130, -.010), V(.0465, .0770, -.009)
    out = []
    for v in np.linspace(-.18, 1, nv):
        vv = max(v, 0); mid = (Ib + Ob) / 2 * (1 - v) + T * v; hw = (Ob - Ib) / 2 * (1 - vv ** 1.9) ** .72
        lean = V(.004, .001, 0) * np.sin(np.pi * vv)
        for u in np.linspace(-1, 1, nu):
            out.append(mid + lean + hw * u + V(-.10, .05, -1) * (.0165 * (1 - vv) ** .75 + .002) * (1 - abs(u) ** 2.2))
    P = np.array(out, f32); f = []
    for j in range(nv - 1):
        for i in range(nu - 1):
            a = j * nu + i; f += [(a, a + 1, a + nu), (a + 1, a + nu + 1, a + nu)]
    f = np.array(f, np.uint32); P[:, 0] *= s
    n = np.zeros_like(P); fn = np.cross(P[f[:, 1]] - P[f[:, 0]], P[f[:, 2]] - P[f[:, 0]])
    for k in range(3): np.add.at(n, f[:, k], fn)
    n = norm(n)
    if n[nu * 8 + nu // 2][2] < 0: n = -n; f = f[:, ::-1]
    uv = np.stack(np.meshgrid(np.linspace(-1, 1, nu), np.linspace(-.18, 1, nv)), -1).reshape(-1, 2)
    th = (.0013 * (1 - .6 * np.clip(uv[:, 1], 0, 1)))[:, None]
    return np.r_[P, P - n * th], np.r_[n, -n], np.r_[f, f[:, ::-1] + len(P)], np.r_[uv, uv], np.r_[np.ones(len(P)), np.zeros(len(P))]

# nose leather
def nose_sdf(p):
    q = p.copy(); q[..., 0] = np.abs(q[..., 0])
    d = ell(q, V(0, -.0142, .0528), V(.0072, .0036, .0056))
    d = smin(d, ell(q, V(.0040, -.0156, .0530), V(.0034, .0028, .0046)), .002)
    d = smin(d, cone(q, V(0, -.017, .0555), V(0, -.0205, .0545), .0014, .0006)[0], .0025)
    d = np.maximum(d, -(cone(q, V(.0034, -.0166, .0595), V(.0072, -.0156, .0535), .0010, .0014)[0]))
    return d
nv_, nf_ = mesh(nose_sdf, (-.010, -.026, .044), (.010, -.006, .064), .0004); nn = grad(nose_sdf, nv_, .0002); nf_ = fix(nv_, nf_, nn)

# -------------------------------------------------------------------- colours
C = lambda *a: np.array(a, f32) / 255
WHITE, BLACK, PINK = C(251, 249, 245), C(15, 13, 14), C(206, 150, 148)
def mix(a, b, t): t = np.asarray(t)[..., None]; return a * (1 - t) + b * t
def noise(p, s, seed=0):
    r = np.random.default_rng(seed); o = 0
    for _ in range(6): k = norm(r.normal(size=3)) * r.uniform(.6, 1.4) / s * 6.28; o = o + np.sin(p @ k + r.uniform(0, 6.28))
    return o / 3.5
# Meeko's markings. The face pattern is an outline traced from the front, in pixels of a 1180-wide
# portrait: a black mask, white muzzle, and a white blaze that climbs one cheek only (Meeko's left).
FACE = [(-60, 900), (60, 885), (150, 868), (250, 812), (285, 752), (310, 733), (320, 800), (345, 822), (440, 822), (480, 813), (512, 850), (545, 830), (600, 852), (645, 882), (700, 910), (747, 892),
        (738, 852), (756, 830), (750, 740), (733, 690), (765, 648), (800, 638), (838, 682), (870, 658), (905, 680), (940, 730), (1000, 770), (1045, 830), (1250, 860), (1250, 1500), (-60, 1500)]
def face_xy(px, py):                                                        # portrait pixels to head-local millimetres
    x = (np.asarray(px, float) - 513) * .1224; a = np.abs(x); x = np.sign(x) * np.where(a > 30, 30 + (a - 30) * .41, a)
    return x, np.interp(py, [35, 250, 605, 790, 850, 930, 1030, 1500], [69, 38, 3.5, -14, -20.5, -31.2, -42, -92])
FG = 8                                                                     # raster cells per millimetre
def face_field():
    x, y = face_xy(*np.array(FACE, float).T); m = np.zeros((130 * FG, 130 * FG), np.uint8); cv2.fillPoly(m, [np.round(np.stack([(x + 65) * FG, (y + 90) * FG], -1)).astype(np.int32)], 1)
    return (cv2.distanceTransform(m, cv2.DIST_L2, 5) - cv2.distanceTransform(1 - m, cv2.DIST_L2, 5)) / FG   # millimetres inside the white
FF = face_field()
def head_col(p, n):
    x, y, z = p.T; q = lambda a, o: np.clip(((a * 1000 + o) * FG).astype(int), 0, 130 * FG - 1)
    front = FF[q(y, 90), q(x, 65)]; side = (np.where(x > 0, -.013, -.023) - y) * 1000
    k = sstep(.002, .020, z); sd = side * (1 - k) + front * k + .55 * noise(p, .007, 3)
    col = mix(np.tile(BLACK, (len(p), 1)), WHITE, sstep(-.6, .6, sd))
    lip = sstep(.0034, .0012, np.abs(y + .0318)) * sstep(.0095, .004, np.abs(x)) * sstep(.030, .038, z); return mix(col, PINK, lip * .85)
def body_col(p, n, part):
    g = lambda k: part.get(k, 0 * p[:, 0]); x, y, z = p.T; N1, N2 = noise(p, .055, 1), noise(p, .02, 2); left = sstep(-.02, .02, x)
    legF, legH, tail = np.clip(g('FL') + g('FR'), 0, 1), np.clip(g('HL') + g('HR'), 0, 1), np.clip(g('tail') * 1.2, 0, 1) * sstep(-.18, -.205, z)
    e = lambda v, w: sstep(-w, w, v)
    bib = e(n[:, 2] * .94 - n[:, 1] * .35 - .10 + .42 * left * sstep(.20, .25, y) + .10 * N1 + .06 * N2, .07) * e(z + .3 * np.clip(y - .22, 0, .1) - .085, .008)
    belly = e(-n[:, 1] - .50 + .10 * N1 + .06 * N2, .08)
    flank = e(.204 + .010 * N1 + .006 * N2 - y, .004) * e(-.005 + .012 * N2 + .10 * (.18 - y) - z, .006) * e(z + .188 + .008 * N1 - .25 * np.clip(.14 - y, 0, .1), .005)   # belly, thigh and side, but not the rump
    w = np.maximum(np.maximum(bib, belly), flank)
    sock = e(.150 + .010 * N1 + .005 * N2 - y, .005); w = w * (1 - legF * sstep(.21, .18, y)) + legF * sstep(.21, .18, y) * np.maximum(sock, bib * .9)      # black shoulder, white from the elbow down
    hock = e(-n[:, 2] - .50 + .12 * N2 + .25 * left, .12) * sstep(.050, .060, y + .006 * N2) * sstep(.150, .125, y) * legH; w = w * (1 - legH * sstep(.15, .13, y)) + legH * sstep(.15, .13, y) * (1 - hock)
    return mix(np.tile(BLACK, (len(p), 1)), WHITE, np.clip(w, 0, 1) * (1 - tail))

# ---------------------------------------------------------------------- groom
def scatter(v, f, count, dens=None):
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]; ar = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    if dens is not None: ar = ar * dens[f].mean(1)
    t = rng.choice(len(f), count, p=ar / ar.sum()); r1, r2 = np.sqrt(rng.random(count)), rng.random(count)
    w = np.stack([1 - r1, r1 * (1 - r2), r1 * r2], -1); return t, w
def lerp_attr(A, f, t, w): return (A[f[t]] * w[..., None]).sum(1)
def tangent(d, n): return norm(d - n * (d * n).sum(1, keepdims=True))
S = {k: [] for k in ('p', 'n', 'd', 'len', 'wid', 'c0', 'c1', 'W', 'cl', 'clv', 'soft')}
def add(p, n, d, L, wid, c0, c1, W, clump, ng, soft, lean=0):
    k = max(4, len(p) // ng); g = rng.choice(len(p), k, False); tr = cKDTree(p[g]); dist, i = tr.query(p); G = g[i]
    if lean: d = norm(d + (rng.normal(0, 1, (k, 3)) * lean)[i] * np.asarray(clump).reshape(-1, 1) * 2)
    S['p'].append(p); S['n'].append(n); S['d'].append(d.astype(f32)); S['len'].append(L * rng.normal(1, .13, len(p)).clip(.6, 1.35)); S['wid'].append(np.broadcast_to(wid, len(p)))
    lockshade = rng.normal(1, .07, k)[i][:, None]
    j = (rng.normal(1, .10, (len(p), 1)) * lockshade); S['c0'].append(np.clip(c0 * j, 0, 1)); S['c1'].append(np.clip(c1 * j, 0, 1)); S['W'].append(W)
    S['clv'].append(p[G] - p); S['cl'].append(np.broadcast_to(clump, len(p)) * rng.uniform(.6, 1, len(p))); S['soft'].append(np.broadcast_to(soft, len(p)))

print('groom'); sys.stdout.flush()
Q = float(os.environ.get('MEEKO_FUR', 1))
# body
dens = 1 + .8 * sstep(.09, .15, bv[:, 2]) + 1.6 * sstep(.09, .02, bv[:, 1]) + 1.6 * BPARTS['tail']
inhead = head_sdf(bv - HC) < -.004; dens = dens * ~inhead * (bv[:, 1] > .004)
t, w = scatter(bv, bf, int(205000 * Q), dens); p = lerp_attr(bv, bf, t, w).astype(f32); n = norm(lerp_attr(bn, bf, t, w)); W = lerp_attr(BW, bf, t, w)
part = {k: lerp_attr(v_[:, None], bf, t, w)[:, 0] for k, v_ in BPARTS.items()}; x, y, z = p.T
legF, legH, tail = part['FL'] + part['FR'], part['HL'] + part['HR'], np.clip(part['tail'] * 1.3, 0, 1) * sstep(-.17, -.20, z)
o = lambda *a: np.tile(V(*a), (len(p), 1))
d = o(0, -.30, -1.); d = mix(d, o(0, -.9, -.8), sstep(.6, -.2, n[:, 1])); d = mix(d, o(0, -.5, -1), sstep(-.4, -.8, n[:, 1]))
front = sstep(.10, .145, z); d = mix(d, np.stack([.45 * np.sign(x) * sstep(0, .02, np.abs(x)), 0 * x - 1, 0 * x - .25], -1), front)
low = np.clip(legF + legH, 0, 1) * sstep(.20, .13, y); d = mix(d, np.stack([0 * x, 0 * x - 1, -.28 - .75 * np.clip(legH, 0, 1) * sstep(.07, .11, y)], -1), low); foot = sstep(.034, .018, y) * low; d = mix(d, o(0, -.35, 1), foot * (n[:, 1] > .1)); d = mix(d, norm(TAIL1 - TAIL0)[None] * np.ones((len(p), 1)), tail)
d = d + np.stack([noise(p, .06, 11), noise(p, .06, 12), noise(p, .06, 13)], -1) * .16 * (1 - low[:, None] * .6)
under = rng.random(len(p)) < .42                                             # woolly undercoat: shorter and more upright, it holds the long coat off the body
L = .031 + .008 * sstep(.5, -.4, n[:, 1]) + .006 * sstep(-.5, -.9, n[:, 1]) * sstep(-.06, .02, z); L = L + front * (.019 * sstep(.20, .25, y) - .012 * sstep(.20, .16, y) * sstep(.02, .045, np.abs(x)))
brit = np.clip(sstep(-.115, -.18, z) * sstep(.245, .19, y) * sstep(.095, .145, y) * sstep(.5, -.5, n[:, 2]) * (1 - tail), 0, 1); L = L + .008 * brit * (1 - .5 * low)
hindL, foreL = np.clip(legH, 0, 1), np.clip(legF, 0, 1); rear = sstep(.35, -.8, n[:, 2])
Lh = .009 + .019 * sstep(.095, .165, y) + .013 * rear * sstep(.080, .120, y); Lf = .009 + .013 * sstep(.060, .15, y) + .010 * rear * sstep(.05, .11, y)   # feathering down the back of each leg
L = L * (1 - low) + (hindL * Lh + foreL * Lf) / np.maximum(hindL + foreL, 1e-3) * low; L = L * (1 - foot * .35)
tz = np.clip((-.2 - z) / .28, 0, 1); L = L * (1 - tail) + tail * (.040 + .026 * np.sin(np.pi * np.clip(tz * .80 + .14, 0, 1)))
lift = .62 + .16 * front + .22 * brit; lift = lift * (1 - low) + (.24 + .34 * sstep(.05, .12, y)) * low; lift = lift * (1 - tail) + tail * (1.0 - .35 * tz) * (.45 + .55 * sstep(0, .22, tz))
lift = lift * (.65 + .7 * rng.random(len(p))) * np.where(under, 1.55, 1); L = L * np.where(under, .66, 1)
dd = norm(tangent(d, n) + n * lift[:, None]); col = body_col(p, n, part)
stray = (rng.random(len(p)) < .0035) * .6; c1 = mix(col, WHITE, stray); c0 = mix(c1, C(120, 112, 108), .10)              # the odd white hair in the black
add(p, n, dd, L, np.where(under, .00036, np.where(low > .5, .00026, .00030)), c0, c1, W, np.where(under, .25, .62 + .12 * front + .10 * brit - .22 * low), 75, np.clip(L / .06, .1, 1), .085)
# head
near = np.linalg.norm(hv - np.stack([np.sign(hv[:, 0]) * EYE[0], 0 * hv[:, 0] + EYE[1], 0 * hv[:, 0] + EYE[2]], -1), axis=1) < ER + .0012
dn = (1 + 1.6 * sstep(.0, .035, hv[:, 2])) * (hv[:, 2] + .5 * hv[:, 1] > -.075) * (nose_sdf(hv) > .0004)
ef = {}
hide = np.zeros(len(hv), bool)
for s in (1, -1):
    f_, r_, u_ = eye_frame(s); q = hv - EYE * V(s, 1, 1); hide |= (q @ f_ > 0) & (((q @ r_) / .0101) ** 2 + ((q @ u_) / .0080) ** 2 < 1)
hide |= (np.abs(hv[:, 1] + .0312) < .0012) & (hv[:, 2] > .03) & (np.abs(hv[:, 0]) < .015); dn = dn * ~hide
t, w = scatter(hv, hf, int(88000 * Q), dn); p = lerp_attr(hv, hf, t, w).astype(f32); n = norm(lerp_attr(hn, hf, t, w)); W = lerp_attr(HW, hf, t, w); x, y, z = p.T; r = np.abs(x)
NO = V(0, -.012, .062); d = norm(p - NO); d = d + np.stack([0 * x, -.75 * sstep(0, -.03, y) * sstep(.012, .03, r), -.6 * sstep(.02, .04, r)], -1)
d = mix(d, np.stack([12 * x, 0 * x - .55, 0 * x - 1], -1), sstep(-.030, -.037, y))
ed = np.min([np.linalg.norm(p - EYE * V(s, 1, 1), axis=1) for s in (1, -1)], 0) - ER; dn_ = np.linalg.norm(p - V(0, -.014, .056), axis=1)
L = .0022 + .0075 * sstep(.008, .045, dn_) + .034 * sstep(.045, .085, dn_) * sstep(.028, .010, y) + .004 * sstep(.045, .08, dn_)
L += .008 * sstep(-.026, -.04, y) * sstep(.045, .015, z); L *= .38 + .62 * sstep(.002, .012, ed)
nape = sstep(-.030, -.055, z); L = L * (1 - .35 * nape); lift = (.24 + .42 * sstep(.045, .08, dn_) * sstep(.028, .010, y)) * (1 - .75 * nape) * (.7 + .6 * rng.random(len(p))); dd = norm(tangent(d, n) + n * lift[:, None]); col = head_col(p, n)
rim = sstep(.0032, .0008, ed); col = mix(col, BLACK, rim * .85)
add(p + HC, n, dd, L, .00013 + .00009 * sstep(.03, .08, dn_), col, col, W, .10 + .32 * sstep(.05, .09, dn_), 26, np.clip(L / .05, .04, 1))
# ears
EM = []
for s, SN in ((1, 'L'), (-1, 'R')):
    ev, en, efc, euv, side = ear(s); EM.append((ev, en, efc, euv, side, SN)); half = len(efc) // 2; We = lambda k: np.eye(NB, dtype=f32)[np.full(k, IDX['ear' + SN])]
    axis = norm(V(.0465 * s - .032 * s, .0770 - .02, -.005))
    k = int(6500 * Q); t, w = scatter(ev, efc[half:], k, (euv[:, 1] > .0) * 1.); fb = efc[half:]; p = lerp_attr(ev, fb, t, w).astype(f32); n = norm(lerp_attr(en, fb, t, w)); vv = lerp_attr(euv, fb, t, w)[:, 1]
    c = np.tile(BLACK * 1.1, (k, 1)); add(p + HC, n, norm(tangent(np.tile(axis, (k, 1)), n) + n * .22), .0065 - .003 * vv + .004 * (vv < .15), .00017, c, c, We(k), .15, 20, .1)
    k = int(2600 * Q); t, w = scatter(ev, efc[:half], k, (euv[:, 1] > .0) * (1.2 - np.abs(euv[:, 0]) * .2)); p = lerp_attr(ev, efc, t, w).astype(f32); n = norm(lerp_attr(en, efc, t, w)); uv = lerp_attr(euv, efc, t, w)
    c = mix(np.tile(C(92, 66, 64), (k, 1)), BLACK * 1.3, .3 + .7 * sstep(.4, .95, np.abs(uv[:, 0]))); add(p + HC, n, norm(tangent(np.tile(axis, (k, 1)), n) + n * .2), .0045, .00014, c, c, We(k), .1, 20, .1)
    k = int(120 * Q); sel = rng.random((k, 2)); i = np.argmin(np.abs(euv[None, :len(ev)//2, 0] - (-1 + .7 * sel[:, :1] ** 1.3)) + np.abs(euv[None, :len(ev)//2, 1] - sel[:, 1:] * .55), 1)  # furnishings from the inner edge
    p = ev[i] + rng.normal(0, .0009, (k, 3)); n = en[i]; dirn = norm(V(1.0 * s, .30, .45) + rng.normal(0, .16, (k, 3))); c = mix(np.tile(WHITE, (k, 1)), C(120, 112, 112), rng.random(k) * .9)
    add((p + HC).astype(f32), n, dirn, .024 + .018 * rng.random(k), .00013, c * .9, c, We(k), .35, 14, .35)
    k = int(500 * Q); i = np.argsort(np.linalg.norm(euv[:len(ev)//2] - np.array([1, .12]), axis=1))[:14]; i = rng.choice(i, k); p = ev[i] + rng.normal(0, .0025, (k, 3))   # wisps at outer base
    c = mix(np.tile(BLACK * 1.2, (k, 1)), WHITE, rng.random(k) ** 3 * .6); add((p + HC).astype(f32), en[i], norm(V(.9 * s, -.05, -.45) + rng.normal(0, .22, (k, 3))), .026 + .012 * rng.random(k), .00013, c, c, We(k), .4, 14, .6)
S = {k: np.concatenate(v_).astype(f32) for k, v_ in S.items()}
o = rng.permutation(len(S['p'])); S = {k: v_[o] for k, v_ in S.items()}; N = len(o); print('strands', N)

# whiskers: root, direction, length, droop (head-local)
wh = []
for s in (1, -1):
    for row in range(4):
        for i in range(4 - (row == 3)):
            q = V((.0115 + .0032 * i) * s, -.0185 - .0032 * row, .0525 - .0042 * i)
            for _ in range(12): dv = head_sdf(q[None])[0]; q = q - grad(head_sdf, q[None], .0004)[0] * dv
            wh.append([*map(float, q), *map(float, norm(V((1.0 - .05 * i) * s, .22 - .24 * row + rng.normal(0, .05), .25 - .20 * i))), float(.070 + .009 * i + rng.uniform(-.010, .014)), .32 + .1 * row])
    for i in range(4):
        q = V((.015 + .003 * i) * s, .0185 + .001 * i, .034 - .001 * i); q = q - grad(head_sdf, q[None], .0004)[0] * head_sdf(q[None])[0]
        wh.append([*map(float, q), *map(float, norm(V((.35 + .16 * i) * s, .85, .30))), .050 + .007 * i, -.45])
W_ = np.array(wh, f32); k = len(W_); one = np.ones(k, f32)
Wh = dict(p=W_[:, :3] + HC, n=W_[:, 3:6], d=W_[:, 3:6], len=W_[:, 6], wid=one * .00042, c0=np.tile(C(226, 222, 214), (k, 1)), c1=np.tile(C(255, 252, 246), (k, 1)), W=np.eye(NB, dtype=f32)[np.full(k, IDX['head'])], cl=0 * one, clv=np.zeros((k, 3), f32), soft=one)
S = {q: np.concatenate([Wh[q], S[q]]).astype(f32) for q in S}; N += k

# ------------------------------------------------------------------- packing
def top4(W):
    i = np.argsort(-W, 1)[:, :4]; w = np.take_along_axis(W, i, 1); w = w / w.sum(1, keepdims=True); q = np.round(w * 255).astype(int); q[:, 0] += 255 - q.sum(1); return i.astype(np.uint8), q.astype(np.uint8)
blob = bytearray(); meta = {'attrs': {}}
def put(name, a, size):
    while len(blob) % 4: blob.append(0)
    meta['attrs'][name] = {'type': str(a.dtype), 'offset': len(blob), 'count': int(a.size), 'size': size}; blob.extend(a.tobytes())
i8 = lambda a: np.round(np.clip(a, -1, 1) * 127).astype(np.int8); u8 = lambda a: np.round(np.clip(a, 0, 1) * 255).astype(np.uint8)
pad = lambda a, b: np.c_[a, np.broadcast_to(b, len(a)) if np.ndim(b) == 0 else b]
put('s_pos', pad(S['p'], S['len']), 4); put('s_nor', pad(i8(S['n']), u8(S['soft']).astype(np.int16).clip(0, 254) // 2).astype(np.int8), 4)
put('s_dir', pad(i8(S['d']), i8(S['cl'])).astype(np.int8), 4); put('s_clv', pad(i8(S['clv'] / .02), i8(rng.uniform(-1, 1, N))).astype(np.int8), 4)
put('s_c0', pad(u8(S['c0']), u8(S['wid'] / .0005)), 4); put('s_c1', pad(u8(S['c1']), u8(rng.random(N))), 4); bi, bw = top4(S['W']); put('s_bi', bi, 4); put('s_bw', bw, 4)
# skin: body + head + ears + nose in one mesh. colour alpha marks nose leather
col_b = body_col(bv, bn, BPARTS); col_h = head_col(hv, hn); eb = sstep(.0045, .001, np.min([np.linalg.norm(hv - EYE * V(s, 1, 1), axis=1) for s in (1, -1)], 0) - ER); col_h = mix(col_h, BLACK, eb)
vs, ns, cs, ws, fs, k = [bv, hv + HC], [bn, hn], [pad(col_b * .8, 0), pad(col_h * .8, 0)], [BW, HW], [bf, hf + len(bv)], len(bv) + len(hv)
for ev, en, efc, euv, side, SN in EM:
    c = np.where(side[:, None] > 0, C(118, 80, 78) * .8, BLACK * 1.2); vs.append(ev + HC); ns.append(en); cs.append(pad(c, 0)); ws.append(np.eye(NB, dtype=f32)[np.full(len(ev), IDX['ear' + SN])]); fs.append(efc + k); k += len(ev)
vs.append(nv_ + HC); ns.append(nn); hole = sstep(.0012, .0, cone(np.abs(nv_ * V(1, 0, 0)) + nv_ * V(0, 1, 1), V(.0034, -.0166, .0595), V(.0072, -.0156, .0535), .0010, .0014)[0]); cs.append(pad(mix(np.tile(C(25, 20, 22), (len(nv_), 1)), C(10, 8, 8), hole), 1)); ws.append(np.eye(NB, dtype=f32)[np.full(len(nv_), IDX['head'])]); fs.append(nf_ + k)
vs, ns, cs, ws, fs = map(np.concatenate, (vs, ns, cs, ws, fs)); bi, bw = top4(ws)
put('m_pos', vs.astype(f32), 3); put('m_nor', pad(i8(ns), 0).astype(np.int8), 4); put('m_col', u8(cs), 4); put('m_bi', bi, 4); put('m_bw', bw, 4); put('m_idx', fs.astype(np.uint32), 1)
meta.update(strands=N, headCentre=HC.tolist(), eye=EYE.tolist(), eyeRadius=ER, eyeFrames=[[a.tolist() for a in eye_frame(s)] for s in (1, -1)], whiskers=len(wh),
            bones=[{'name': a, 'parent': int(b), 'pos': c.tolist()} for a, b, c in BONES], tailBones=NT)
os.makedirs(OUT, exist_ok=True); open(os.path.join(OUT, 'meeko.bin'), 'wb').write(blob); json.dump(meta, open(os.path.join(OUT, 'meeko.json'), 'w'))
print('verts', len(vs), 'tris', len(fs), 'bytes', len(blob))
