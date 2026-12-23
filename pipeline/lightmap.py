"""Cleans up the baked light map and packs it for the web: pipeline/build/lightmap.npy -> web/assets/lightmap.webp"""
import os, json, numpy as np, cv2
HERE = os.path.dirname(os.path.abspath(__file__)); a = np.load(os.path.join(HERE, 'build', 'lightmap.npy')).astype(np.float32); a = np.nan_to_num(np.maximum(a, 0))
rng = 5.0; e = np.clip(a / rng, 0, 1) ** (1 / 2.2)
lum = a.mean(2); used = lum > 0
for k in (3, 5):                                   # single bright pixels are sampling noise
    m = cv2.medianBlur(lum, k); g = np.where(used & (m > 0) & (lum > m * 1.25 + .004), (m * 1.1 + .001) / np.maximum(lum, 1e-6), 1.); a = a * g[..., None]; lum = a.mean(2)
e = np.clip(a / rng, 0, 1) ** (1 / 2.2); e8 = (e * 255).astype(np.uint8); d = cv2.bilateralFilter(e.astype(np.float32), 9, .055, 2.6); e = np.where(used[..., None], d, e)
y = cv2.cvtColor(e.astype(np.float32), cv2.COLOR_RGB2YCrCb)                  # colour speckle is more visible than brightness, so smooth it harder
for c in (1, 2): y[..., c] = np.where(used, cv2.bilateralFilter(y[..., c], 15, .045, 5), y[..., c])
e = np.clip(cv2.cvtColor(y, cv2.COLOR_YCrCb2RGB), 0, 1); s = np.where(e ** 2.2 <= .0031308, e ** 2.2 * 12.92, 1.055 * np.maximum(e ** 2.2, 1e-8) ** (1 / 2.4) - .055); s = s * 255 + np.random.default_rng(1).uniform(-.5, .5, s.shape[:2])[..., None]
out = os.path.join(HERE, '..', 'web', 'assets'); cv2.imwrite(os.path.join(out, 'lightmap.webp'), np.clip(np.round(s), 0, 255).astype(np.uint8)[..., ::-1], [cv2.IMWRITE_WEBP_QUALITY, 97]); json.dump({'range': rng}, open(os.path.join(out, 'lightmap.json'), 'w')); print('max', a.max(), 'p99', np.percentile(a[used], 99), 'median', np.median(a[used]))
