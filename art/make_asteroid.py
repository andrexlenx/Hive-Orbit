"""Orbit style: an irregular asteroid. A lumpy, peanut-waisted 3D body with real craters is modelled as a radius
function on the sphere, rendered with the Orbit light (upper left, toward the viewer), and the shading is turned
into soft nested vector bands in the Moon palette. Silver-blue glow at 0.7x."""
import numpy as np
from scipy.ndimage import gaussian_filter, binary_closing, binary_fill_holes, grey_dilation
from skimage.measure import find_contours, approximate_polygon

from orbit_parts import END, begin, save

W, H = 1600, 900
SC = 2                                   # shading is computed at half resolution, paths are scaled back up
w, h = W // SC, H // SC
import argparse

PALETTES = {   # shadow colour, lit colour, glow (outer, near), specular strength
    "moon":     ("#30353d", "#e6e9ee", "#a8c0e8", "#cfe0ff", 0.0),   # the Orbit default, Moon greys
    "carbon":   ("#16171a", "#77746f", "#8a94a8", "#b8c2d4", 0.0),   # C-type: dark, carbon-rich
    "stony":    ("#33291f", "#dcc8ae", "#c8ad8a", "#eedcc2", 0.0),   # S-type: warm brown-grey silicate
    "metallic": ("#262b33", "#c4ccd6", "#9fb4d0", "#dbe6f4", 0.55),  # M-type: steel grey with a sheen
}
ap = argparse.ArgumentParser(description="Orbit irregular asteroid")
ap.add_argument("--seed", type=int, default=5, help="shape: lumps, creases, craters (5 is the reference)")
ap.add_argument("--length", type=float, default=1.62, help="long axis relative to the width (1 = round)")
ap.add_argument("--thickness", type=float, default=0.86, help="third axis relative to the width")
ap.add_argument("--waist", type=float, default=0.09, help="pinch in the middle: 0 none, 0.25 a clear peanut")
ap.add_argument("--palette", choices=PALETTES, default="moon")
ap.add_argument("--out", default="Asteroid.svg")
args = ap.parse_args()
rng = np.random.default_rng(args.seed)
DARK, LIGHT, GLOW_OUT, GLOW_NEAR, SPEC = PALETTES[args.palette]

# ---------------- the shape: radius as a function of direction ----------------
NT, NP = 900, 1800
th = np.linspace(1e-3, np.pi - 1e-3, NT)[:, None]
ph = np.linspace(0, 2 * np.pi, NP, endpoint=False)[None, :]
d = np.stack([np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph), np.cos(th) * np.ones_like(ph)], -1)

A, B, C = args.length, 1.0, args.thickness                     # proportions
r = 1 / np.sqrt((d[..., 0] / A) ** 2 + (d[..., 1] / B) ** 2 + (d[..., 2] / C) ** 2)
r *= 1 - args.waist * np.exp(-((d[..., 0] - 0.15) / 0.32) ** 2)  # the waist
lump = np.zeros_like(r)
for k in range(14):                                              # low-frequency lumps, then finer ones
    u = rng.normal(size=3); u /= np.linalg.norm(u)
    f = rng.uniform(1.2, 2.5) if k < 7 else rng.uniform(3, 6)
    a = rng.uniform(0.03, 0.06) if k < 7 else rng.uniform(0.008, 0.018)
    lump += a * np.cos(f * (d @ u) * np.pi + rng.uniform(0, 6))
facet = np.zeros_like(r)
for k in range(9):                                               # ridged terms: flat faces meeting at creases
    u = rng.normal(size=3); u /= np.linalg.norm(u)
    facet -= rng.uniform(0.02, 0.045) * np.abs(np.cos(rng.uniform(1.0, 2.2) * (d @ u) * np.pi + rng.uniform(0, 6)))
lump += facet
r *= 1 + lump

# craters: bowls with raised rims, sizes from a power law
craters = []
for k in range(70):
    c = rng.normal(size=3); c /= np.linalg.norm(c)
    alpha = float(np.clip(0.035 * rng.pareto(1.7) + 0.04, 0.04, 0.3))
    craters.append((c, alpha))
craters.append((np.array([0.75, 0.2, 0.62]) / np.linalg.norm([0.75, 0.2, 0.62]), 0.36))     # one big one on the larger lobe
for c, alpha in craters:
    ang = np.arccos(np.clip(d @ c, -1, 1))
    t = ang / alpha
    bowl = np.where(t < 1, (t ** 2 - 1), 0) * 0.18 * alpha
    rim = np.where((t >= 1) & (t < 1.6), (1 - (t - 1) / 0.6) ** 2, 0) * 0.05 * alpha
    r *= 1 + bowl + rim

P = r[..., None] * d

# ---------------- orientation and view ----------------
def rot(ax, deg):
    a = np.radians(deg); c, s = np.cos(a), np.sin(a)
    return {"x": np.array([[1, 0, 0], [0, c, -s], [0, s, c]]),
            "y": np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]),
            "z": np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])}[ax]


M = rot("z", 12) @ rot("x", -35) @ rot("y", 38)
Pv = P @ M.T                                                       # view space: x right, y up, z toward the viewer
dth = np.gradient(Pv, axis=0)
dph = (np.roll(Pv, -1, axis=1) - np.roll(Pv, 1, axis=1)) / 2
n = np.cross(dth, dph)
n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-12
n *= np.sign(np.sum(n * Pv, -1, keepdims=True))                    # outward

L = np.array([-0.55, 0.62, 0.56]); L /= np.linalg.norm(L)          # Orbit light: upper left, toward the viewer
shade = 0.04 + 0.9 * np.clip(n @ L, 0, 1) + 0.06 * np.clip(n[..., 2], 0, 1)   # key light + a little fill toward the viewer
if SPEC:                                                           # metallic sheen: a tight highlight
    Hh = L + np.array([0, 0, 1.0]); Hh /= np.linalg.norm(Hh)
    shade = shade * (1 - SPEC * 0.3) + SPEC * np.clip(n @ Hh, 0, 1) ** 28

# ---------------- splat into a z-buffer at half resolution ----------------
# fit any proportions to the same frame: at most 1300 x 720 px
span_x = Pv[..., 0].max() - Pv[..., 0].min(); span_y = Pv[..., 1].max() - Pv[..., 1].min()
scale = min(1300 / span_x, 720 / span_y) / SC
cx0 = (Pv[..., 0].max() + Pv[..., 0].min()) / 2; cy0 = (Pv[..., 1].max() + Pv[..., 1].min()) / 2
X = (w / 2 + (Pv[..., 0] - cx0) * scale).ravel()
Y = (h / 2 - (Pv[..., 1] - cy0) * scale).ravel()
Z = Pv[..., 2].ravel()
S_ = shade.ravel()
ix, iy = np.round(X).astype(int), np.round(Y).astype(int)
ok = (ix >= 0) & (ix < w) & (iy >= 0) & (iy < h)
ix, iy, Z, S_ = ix[ok], iy[ok], Z[ok], S_[ok]
idx = iy * w + ix
order = np.lexsort((Z, idx))
idx, S_ = idx[order], S_[order]
last = np.r_[idx[1:] != idx[:-1], True]
img = np.full(w * h, np.nan)
img[idx[last]] = S_[last]
img = img.reshape(h, w)
mask = ~np.isnan(img)
mask = binary_fill_holes(binary_closing(mask, iterations=2))
filled = np.where(np.isnan(img), -1, img)
for _ in range(3):                                                  # close the splat gaps
    filled = np.where((filled < 0) & mask, grey_dilation(filled, size=3), filled)
filled = np.where(mask, np.clip(filled, 0, 1), 0)
shade_img = gaussian_filter(filled, 1.4)


def to_path(m, sigma=0.8, tol=0.5, min_len=6):
    mm = np.pad(gaussian_filter(m.astype(float), sigma), 2)
    out = []
    for cnt in find_contours(mm, 0.5):
        if len(cnt) < min_len:
            continue
        cnt = approximate_polygon(cnt, tolerance=tol)
        out.append("M" + " ".join(f"{(p[1] - 2) * SC:.1f},{(p[0] - 2) * SC:.1f}" for p in cnt) + "Z")
    return "".join(out)


# ---------------- shading bands: Moon palette, dark to light ----------------
silhouette = to_path(mask, sigma=1.0, tol=0.4)
STEPS = np.linspace(0.05, 0.95, 26)
PAL = [DARK, LIGHT]
def mix(a, b_, t):
    a, b_ = np.array([int(a[i:i + 2], 16) for i in (1, 3, 5)]), np.array([int(b_[i:i + 2], 16) for i in (1, 3, 5)])
    c = (a + (b_ - a) * t).round().astype(int)
    return "#%02x%02x%02x" % tuple(c)
LEVELS = [(t, mix(PAL[0], PAL[1], (k + 1) / len(STEPS)) ) for k, t in enumerate(STEPS)]
bands = []
for t, col in LEVELS:
    p = to_path((shade_img > t) & mask)
    if p:
        bands.append(f'<path d="{p}" fill="{col}"/>')

# rim light along the lit edge and a crisp outline
edge = mask & ~gaussian_filter(mask.astype(float), 3).__gt__(0.95)

# ---------------- glow and stars ----------------
stars = []
far = gaussian_filter(mask.astype(float), 25) < 0.01
while len(stars) < 210:
    sx, sy = rng.uniform(0, W), rng.uniform(0, H)
    if not far[int(sy // SC), int(sx // SC)]:
        continue
    rr = rng.choice([0.6, 0.8, 1.0, 1.4], p=[0.45, 0.3, 0.17, 0.08])
    stars.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="{rr}" opacity="{rng.uniform(0.35, 0.95):.2f}"/>')

ys_, xs_ = np.nonzero(mask)
centre = (xs_.mean() * SC, ys_.mean() * SC)      # it tumbles around the middle of its outline

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" shape-rendering="geometricPrecision">
  <title>Irregular asteroid</title>
  <defs>
    <radialGradient id="space" cx="50%" cy="50%" r="75%">
      <stop offset="0" stop-color="#0b1a33"/><stop offset="0.55" stop-color="#060d1f"/><stop offset="1" stop-color="#02040b"/>
    </radialGradient>
    <filter id="glowBlur" x="-20%" y="-30%" width="140%" height="160%"><feGaussianBlur stdDeviation="22"/></filter>
    <filter id="glowNear" x="-10%" y="-20%" width="120%" height="140%"><feGaussianBlur stdDeviation="7"/></filter>
    <filter id="soft" x="-5%" y="-5%" width="110%" height="110%"><feGaussianBlur stdDeviation="1.6"/></filter>
    <clipPath id="body"><path d="{silhouette}"/></clipPath>
    <linearGradient id="rimLight" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#ffffff" stop-opacity="0.55"/><stop offset="0.45" stop-color="#ffffff" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <g data-part="background">
    <g data-part="space"><rect width="{W}" height="{H}" fill="url(#space)"/></g>
    <g data-part="stars" fill="#e8f4ff">{"".join(stars)}</g>
  </g>
  {begin("asteroid", centre)}
  <g data-part="glow">
  <path d="{silhouette}" fill="none" stroke="{GLOW_OUT}" stroke-width="40" stroke-opacity="0.28" filter="url(#glowBlur)"/>
  <path d="{silhouette}" fill="none" stroke="{GLOW_NEAR}" stroke-width="10" stroke-opacity="0.35" filter="url(#glowNear)"/>
  </g>
  <g data-part="rock">
  <g clip-path="url(#body)">
    <path d="{silhouette}" fill="{DARK}"/>
    <g filter="url(#soft)">{"".join(bands)}</g>
    <g data-part="rim-light"><path d="{silhouette}" fill="none" stroke="url(#rimLight)" stroke-width="5"/></g>
  </g>
  <path d="{silhouette}" fill="none" stroke="{GLOW_NEAR}" stroke-opacity="0.35" stroke-width="1.2"/>
  </g>
  {END}
</svg>
'''
save(args.out, svg)
