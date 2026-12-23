"""Paints every texture the room uses into web/assets/tex. No downloads, no photos."""
import os, numpy as np, cv2
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'web', 'assets', 'tex'); os.makedirs(OUT, exist_ok=True)
R = np.random.default_rng(3); f = np.float32
def fbm(h, w, sx, sy, o=5, seed=0):                       # tileable noise, cell sizes in pixels
    r = np.random.default_rng(seed); a = np.zeros((h, w), f); amp = 1.; t = 0
    for i in range(o):
        gx, gy = max(2, int(round(w / sx * 2 ** i))), max(2, int(round(h / sy * 2 ** i)))
        if gx > w or gy > h: break
        g = r.random((gy, gx)).astype(f); g = np.pad(g, 2, mode='wrap'); k = cv2.resize(g, (int(w * (gx + 4) / gx), int(h * (gy + 4) / gy)), interpolation=cv2.INTER_CUBIC)
        ox, oy = int(2 * w / gx), int(2 * h / gy); a += amp * k[oy:oy + h, ox:ox + w]; t += amp; amp *= .5
    return a / t
def ramp(x, *c): x = np.clip(x, 0, 1); p = np.linspace(0, 1, len(c)); c = np.array(c, f); return np.stack([np.interp(x, p, c[:, i]) for i in range(3)], -1)
def save(n, im, q=90): cv2.imwrite(os.path.join(OUT, n + '.jpg'), np.clip(im, 0, 255).astype(np.uint8)[..., ::-1], [1, q])
def normal(n, h, s):
    gx = np.roll(h, -1, 1) - np.roll(h, 1, 1); gy = np.roll(h, -1, 0) - np.roll(h, 1, 0); v = np.dstack([-gx * s, gy * s, np.ones_like(h)]); v /= np.linalg.norm(v, axis=2, keepdims=True); save(n + '_n', v * 127.5 + 127.5, 92)
def grain(h, w, seed, figure=1.):                          # wood running along x
    n = fbm(h, w, w / 2, h / 5, 4, seed); y = np.arange(h, dtype=f)[:, None] / h
    rings = np.sin((y * 7 + n * 5.5 * figure) * 6.283) * .5 + .5; pores = fbm(h, w, 120, 3, 3, seed + 1); return rings ** 1.5 * .45 + pores * .75, pores
def planks(n, rows, W, H, cols, seed):
    im = np.zeros((H, W, 3), f); hgt = np.zeros((H, W), f); r = np.random.default_rng(seed); ph = H // rows
    for i in range(rows):
        cuts = sorted((r.random(2) * .35 + np.array([.05, .55])) * W); off = int(cuts[0]); L = [int(cuts[1] - cuts[0]), W - int(cuts[1] - cuts[0])]; x = off
        for l in L:
            g, p = grain(ph, max(l, 8), r.integers(1e6), r.uniform(.4, 1.2)); c = ramp(g * .85 + r.uniform(-.14, .14), *cols) * r.uniform(.88, 1.1); hh = p * .25; e = 3
            hh[:e] -= .5; hh[-e:] -= .5; hh[:, :e] -= .5; hh[:, -e:] -= .5; c[:2] *= .35; c[-1:] *= .35; c[:, :2] *= .4
            xs = (np.arange(l) + x) % W; im[i * ph:(i + 1) * ph, xs] = c; hgt[i * ph:(i + 1) * ph, xs] = hh; x += l
    save(n, im); normal(n, cv2.GaussianBlur(hgt, (0, 0), .8), 1.6)
planks('floor', 8, 2048, 1024, [(58, 34, 22), (92, 56, 36), (120, 76, 49), (140, 92, 61)], 5)
for n, c, s in (('darkwood', [(36, 21, 14), (62, 37, 24), (86, 53, 34)], 1), ('oak', [(150, 108, 68), (186, 142, 95), (212, 172, 124)], 2)):
    g, p = grain(512, 1024, s, .8); save(n, ramp(g * .9, *c)); normal(n, p, 1.)
# woven sofa cloth, plush cat-tree pile, sisal rope, wall plaster
y, x = np.mgrid[0:512, 0:512].astype(f); w = np.maximum(np.sin(x * np.pi / 4) * (np.floor(y / 4) % 2 * 2 - 1), np.sin(y * np.pi / 4) * (np.floor(x / 4) % 2 * 2 - 1)); n = fbm(512, 512, 6, 6, 2, 8); b = fbm(512, 512, 200, 200, 3, 9)
save('fabric', ramp(w * .16 + n * .75 + b * .2 - .05, (120, 110, 98), (186, 174, 158), (222, 212, 198))); normal('fabric', cv2.GaussianBlur(w * .5 + n, (0, 0), .7), 1.4)
n = fbm(512, 512, 9, 9, 3, 12); b = fbm(512, 512, 150, 150, 3, 13); save('plush', ramp(n * 1.1 + b * .4 - .3, (128, 116, 102), (190, 178, 162), (228, 219, 205))); normal('plush', cv2.GaussianBlur(n, (0, 0), 1.2), 6)
t = (y + x * 8 / 512 * 2) / 512 * 32; tw = np.abs(np.sin(t * np.pi)); fi = np.sin((x + (t % 1) * 22) * .55) * .5 + .5; n = fbm(512, 512, 14, 3, 3, 15); save('sisal', ramp(tw ** .6 * .62 + fi * .13 + n * .3 - .05, (72, 54, 34), (168, 137, 95), (214, 187, 143))); normal('sisal', tw ** .7 * 1.6 + fi * .25, 3)
n = fbm(1024, 1024, 26, 26, 3, 20); save('wall', np.dstack([np.full((64, 64), v, f) for v in (214, 203, 184)])); normal('wall', cv2.GaussianBlur(np.maximum(n, .5), (0, 0), 1.5), 3.2)
n = fbm(512, 512, 40, 4, 3, 21); save('card', ramp(n * .5 + .3, (150, 112, 74), (186, 145, 100), (204, 166, 120)))
P = np.zeros((512, 512, 3), f) + (72, 78, 86)
for a, wd, c, al in ((0, 90, (38, 42, 50), .7), (128, 46, (196, 178, 150), .6), (256, 90, (38, 42, 50), .7), (390, 20, (204, 150, 62), .75)):
    for ax in (0, 1): m = (((y if ax else x) - a) % 512 < wd)[..., None] * al * (.72 + .28 * (((x + y) // 4) % 2))[..., None]; P = P * (1 - m) + np.array(c, f) * m
save('plaid', P * (.9 + .2 * fbm(512, 512, 5, 5, 2, 22))[..., None]); lf = np.abs(x / 256 - 1); ve = np.abs(((y / 512 * 9 + lf * 2.2) % 1) - .5); save('leaf', ramp(.35 + .4 * fbm(512, 512, 90, 90, 3, 23) + .25 * (ve > .46) + .3 * (lf < .025), (22, 48, 20), (52, 92, 40), (128, 160, 88)))
# faded oriental rug: mirrored motifs in borders and a field
H, W = 1536, 1024; hh, hw = H // 2, W // 2; yy, xx = np.mgrid[0:hh, 0:hw].astype(f); e = np.minimum(yy, xx); IV, NV, RD, BL, TN = [np.array(c, f) for c in ((216, 204, 188), (62, 68, 86), (150, 82, 70), (126, 146, 160), (186, 158, 134))]
def stamp(cell, seed, k):
    r = np.random.default_rng(seed); g = r.random((k, k)); g = (g + g[::-1] + g[:, ::-1] + g[::-1, ::-1]) / 4; g = np.maximum(g, g.T); u, v = ((xx % cell) / cell * k).astype(int) % k, ((yy % cell) / cell * k).astype(int) % k; return g[v, u]
im = np.zeros((hh, hw, 3), f) + IV; s1, s2, s3 = stamp(128, 31, 16), stamp(256, 34, 32), stamp(64, 33, 12); fld = e > 176
for m, c in (((s2 > .62) & fld, NV), ((s2 < .37) & fld, RD), ((np.abs(s2 - .5) < .018) & fld, BL), ((s1 > .66) & ~fld & (e > 60), NV), ((s1 < .34) & ~fld & (e > 60), BL), ((s1 > .52) & (s1 < .55) & ~fld & (e > 60), RD), ((s3 > .6) & (e < 48) & (e > 14), TN)): im[m] = c
d = np.abs(xx - hw) / hw + np.abs(yy - hh) / hh
for lo, hi, c in ((.0, .10, RD), (.10, .125, NV), (.30, .325, NV), (.325, .36, TN), (.36, .375, NV)): im[(d >= lo) & (d < hi)] = c
for a in (8, 50, 58, 168, 178): im[(e >= a) & (e < a + 3)] = NV
im = np.vstack([np.hstack([im, im[:, ::-1]]), np.hstack([im, im[:, ::-1]])[::-1]]); wear = np.clip(fbm(H, W, 260, 260, 5, 35) * 1.5 - .35, 0, .8)[..., None]; im = im * (1 - wear * .75) + IV * wear * .75; Y, X = np.mgrid[0:H, 0:W]; im *= (.90 + .10 * np.sin(X * 1.57) * np.sin(Y * 1.57))[..., None] * (.9 + .2 * fbm(H, W, 4, 4, 2, 36))[..., None]
save('rug', cv2.GaussianBlur(im, (0, 0), .8))
# six framed landscapes in one 3x2 sheet
A = np.zeros((1024, 1536, 3), f); pal = [((70, 120, 190), (236, 190, 150), (170, 70, 42)), ((22, 26, 60), (120, 80, 130), (30, 24, 40)), ((130, 175, 205), (235, 235, 225), (44, 84, 86)), ((240, 176, 98), (250, 220, 170), (96, 54, 70)), ((88, 132, 170), (214, 222, 226), (80, 92, 84)), ((36, 70, 110), (240, 140, 90), (52, 36, 54))]
for i, (a, b, c) in enumerate(pal):
    v = np.linspace(0, 1, 512, dtype=f)[:, None]; k = np.repeat(ramp(v[:, 0] * 1.4, a, b)[:, None], 512, 1); k += (fbm(512, 512, 200, 40, 4, 40 + i)[..., None] - .5) * 60
    if i in (1, 5):
        for q in R.integers(0, 512, (160, 2)): k[q[0] // 2, q[1]] = 235
    for l in range(5):
        r = fbm(512, 512, 260 / (1 + .5 * l), 512, 5, 60 + i * 9 + l)[5]; top = 512 * (.40 + .13 * l) + (r - .5) * 230 / (1 + .4 * l); m = np.arange(512)[:, None] > top[None]; col = np.array(b, f) * (.62 - .15 * l) + np.array(c, f) * (.38 + .15 * l) * (1.05 - .11 * l); k[m] = (col * (.85 + .3 * fbm(512, 512, 90, 14, 4, 80 + l)[..., None]))[m]
    A[i // 3 * 512:(i // 3 + 1) * 512, i % 3 * 512:(i % 3 + 1) * 512] = k
save('art', A)
# garden outside: overcast sky, lawn, autumn trees
H, W = 1024, 2048; v = np.linspace(0, 1, H, dtype=f); im = np.repeat(ramp(v * 1.7, (176, 204, 236), (216, 228, 240), (240, 240, 236))[:, None], W, 1); im += (fbm(H, W, 700, 160, 5, 50)[..., None] - .5) * 36
gr = v[:, None] > .70; im = np.where(gr[..., None], ramp(fbm(H, W, 300, 30, 5, 51), (70, 104, 46), (112, 146, 66), (150, 166, 90)), im).astype(np.uint8).copy()
for d in range(3):
    for k in range((26, 15, 7)[d]):
        cx, by, s = R.integers(0, W), int(H * (.70 + .035 * d + R.random() * .03)), (60, 110, 190)[d] * R.uniform(.7, 1.3); base = np.array([(196, 132, 48), (178, 66, 40), (206, 160, 70), (92, 112, 56), (150, 92, 52)][R.integers(5)], f); cv2.line(im, (cx, by), (cx, int(by - s * 1.4)), (72, 58, 48), max(2, int(s * .07)), cv2.LINE_AA)
        for j in range(int(260 + 120 * d)): a, r = R.random() * 6.28, np.sqrt(R.random()); p = (int(cx + np.cos(a) * r * s * .75), int(by - s * 1.55 + np.sin(a) * r * s * .95)); sh = .62 + .5 * (1 - (p[1] - by + s * 2.5) / (s * 1.9)) + R.uniform(-.16, .16); cv2.circle(im, p, int(s * R.uniform(.04, .12)), tuple(float(q) for q in np.clip(base * sh * (.75 + .1 * d) + (1 - .4 * d) * 28, 0, 255)), -1, cv2.LINE_AA)
save('garden', cv2.GaussianBlur(im, (0, 0), 2.2), 88)
