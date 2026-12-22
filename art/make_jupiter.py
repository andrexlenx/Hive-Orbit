"""Orbit style: Jupiter. Real belts and zones with wavy edges, the Great Red Spot in its hollow, a chain of white
ovals, blue-grey festoons along the equator, dark barges, polar regions, a soft cream glow, 6.5 % oblate."""
import numpy as np
from orbit_body import Body
from orbit_parts import END, begin, save, wrap

b = Body(lat0=3, lon0=0, seed=41)
R, CX, CY = b.R, b.CX, b.CY
lat, lon = b.lat, b.lon
wav = (0.8 * np.sin(np.radians(lon * 9 + 20)) + 0.5 * np.sin(np.radians(lon * 17 + lat * 3))
       + 0.45 * b.noise(11, 1))                                  # wavy band edges with small eddies
le = lat + wav

# (north edge, south edge, fill, opacity) for the belts, from north to south
BELTS = [
    (90, 47, "url(#polar)", 0.9),       # north polar region
    (41, 37, "url(#beltThin)", 0.7),    # NNTB
    (28, 24, "url(#beltThin)", 0.85),   # NTB
    (17, 7, "url(#neb)", 1.0),          # North Equatorial Belt
    (-7, -19, "url(#seb)", 1.0),        # South Equatorial Belt
    (-28, -33, "url(#beltThin)", 0.85), # STB
    (-41, -45, "url(#beltThin)", 0.6),  # SSTB
    (-49, -90, "url(#polar)", 0.9),     # south polar region
]
belts = []
for n_, s_, fill, op in BELTS:
    m = (le < n_) & (le > s_)
    d = b.path(m, sigma=1.2, tol=0.6)
    belts.append(f'<path d="{d}" fill="none" stroke="#8a5a36" stroke-opacity="0.25" stroke-width="4" filter="url(#b2)"/>'
                 f'<path d="{d}" fill="{fill}" opacity="{op}"/>')
# lighter rifts and darker cores inside the two big belts
rifts = []
for n_, s_ in ((17, 7), (-7, -19)):
    core = (le < n_ - 2) & (le > s_ + 2)
    rifts.append(f'<path d="{b.path(core & (b.noise(8, 30 + n_) > 1.2), sigma=1.5, min_len=10)}" fill="#f3dcb8" opacity="0.4" filter="url(#b2)"/>')
    rifts.append(f'<path d="{b.path(core & (b.noise(9, 40 + n_) < -1.1), sigma=1.5, min_len=10)}" fill="#8a4f2c" opacity="0.35" filter="url(#b2)"/>')
# orange tint in the equatorial zone
ez = b.path((le < 6) & (le > -6) & (b.noise(16, 5) > 0.3), sigma=3, min_len=20)

# ---------- Great Red Spot in its hollow ----------
GRS = (-22.5, -25)
hollow = b.circle_d(GRS[0], GRS[1], 8.2, 64, stretch=1.65)
grs_rim = b.circle_d(GRS[0], GRS[1], 6.6, 64, stretch=1.65)
grs = b.circle_d(GRS[0], GRS[1], 5.8, 64, stretch=1.65)
grs_core = b.circle_d(GRS[0] + 0.4, GRS[1] + 0.6, 3.0, 48, stretch=1.65)
# swirl lines inside the spot
swirls = []
for k, (r_, st) in enumerate(((4.6, 1.65), (3.6, 1.6), (2.2, 1.55))):
    X, Y, _ = b.small_circle(GRS[0], GRS[1], r_, 48, stretch=st)
    a0 = k * 1.7
    idx = (np.arange(48) + int(a0 * 7)) % 48
    pts = list(zip(X[idx][:32], Y[idx][:32]))
    swirls.append("M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts))
# turbulent wake to the west of the spot (in the SEB)
wake = []
for k in range(4):
    la0 = -17 - b.rng.uniform(0, 4)
    lo0 = GRS[1] - 14 - k * 5 - b.rng.uniform(0, 3)
    t = np.linspace(0, np.pi * 1.4, 16)
    d = b.line_d(la0 + 1.6 * np.sin(t), lo0 + 4 * np.cos(t) - t * 1.5)
    if d:
        wake.append(f'<path d="{d}" stroke="#fff1dc" stroke-width="{b.rng.uniform(2, 3.5):.1f}" opacity="{b.rng.uniform(0.35, 0.6):.2f}"/>')

# ---------- white ovals, dark barges, festoons ----------
ovals = []
for lo0 in (8, 30, 52, -62):
    d = b.circle_d(-40.5, lo0, 2.3, 32, stretch=1.45)
    dr = b.circle_d(-40.5, lo0, 2.9, 32, stretch=1.45)
    if d:
        ovals.append(f'<path d="{dr}" fill="#a8764a" opacity="0.35" filter="url(#b1)"/><path d="{d}" fill="url(#oval)"/>')
for lo0 in (-50, 22):
    d = b.circle_d(14.5, lo0, 1.4, 32, stretch=2.4)
    if d:
        ovals.append(f'<path d="{d}" fill="#6e3a22" opacity="0.75" filter="url(#b1)"/>')
festoons = []
for lo0 in np.arange(-70, 80, 32):
    lo0 += b.rng.uniform(-5, 5)
    t = np.linspace(0, 1, 20)
    la = 7.5 - 7.5 * t
    lo = lo0 - 9 * t ** 1.4
    d = b.line_d(la, lo)
    if d:
        festoons.append(f'<path d="{d}" stroke="#6f84a0" stroke-width="{b.rng.uniform(4, 6):.1f}" opacity="0.4"/>')
    X, Y, V = b.proj(0.6, lo0 - 9.5)
    if V > 0.1:
        festoons.append(f'<ellipse cx="{X:.1f}" cy="{Y:.1f}" rx="{9 * V:.1f}" ry="4" fill="#6f84a0" opacity="0.45"/>')

defs = (b.overlays_defs("#fff3dc", rim_mid=0.16, rim_edge=0.45)
        + b.glow(["#fff6e4", "#f6e6c8", "#e8d0a8", "#c8ac84", "#a08868", "#7a6650"], mult=0.5)
        + b.base(["#fbf1de", "#f0dcbc", "#d2b48c", "#8a6a4a"]) + '''
    <linearGradient id="neb" x1="0" y1="0" x2="0.35" y2="1">
      <stop offset="0" stop-color="#d79a66"/><stop offset="0.5" stop-color="#b9774a"/><stop offset="1" stop-color="#8e5534"/>
    </linearGradient>
    <linearGradient id="seb" x1="0" y1="0" x2="0.35" y2="1">
      <stop offset="0" stop-color="#d9a273"/><stop offset="0.5" stop-color="#bf8152"/><stop offset="1" stop-color="#93603c"/>
    </linearGradient>
    <linearGradient id="beltThin" x1="0" y1="0" x2="0.35" y2="1">
      <stop offset="0" stop-color="#e2be96"/><stop offset="1" stop-color="#b8916a"/>
    </linearGradient>
    <linearGradient id="polar" x1="0" y1="0" x2="0.35" y2="1">
      <stop offset="0" stop-color="#cdbda8"/><stop offset="0.5" stop-color="#ab9c8c"/><stop offset="1" stop-color="#7c7068"/>
    </linearGradient>
    <linearGradient id="grs" x1="0.15" y1="0.1" x2="0.85" y2="0.9">
      <stop offset="0" stop-color="#e89466"/><stop offset="0.55" stop-color="#c8603a"/><stop offset="1" stop-color="#9a4026"/>
    </linearGradient>
    <linearGradient id="oval" x1="0.15" y1="0.1" x2="0.85" y2="0.9">
      <stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#efe4d2"/>
    </linearGradient>''')

body = f'''<circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#base)"/>
      <path d="{ez}" fill="#e9b884" opacity="0.35" filter="url(#b8)"/>
      {wrap("bands", "".join(belts + rifts))}
      <g data-part="festoons" fill="none" stroke-linecap="round" filter="url(#b4)">{"".join(festoons)}</g>
      <g data-part="wake" fill="none" stroke-linecap="round" filter="url(#b2)">{"".join(wake)}</g>
      {begin("great-red-spot", b.proj(*GRS)[:2])}<path d="{hollow}" fill="#fbf1de" opacity="0.9" filter="url(#b2)"/>
      <path d="{grs_rim}" fill="#e8a070" opacity="0.8" filter="url(#b1)"/>
      <path d="{grs}" fill="url(#grs)"/>
      <path d="{grs_core}" fill="#b04a2c" opacity="0.55" filter="url(#b2)"/>
      {begin("great-red-spot-swirl", b.proj(*GRS)[:2])}<g fill="none" stroke="#f7c9a4" stroke-width="2" stroke-linecap="round" opacity="0.45" filter="url(#b1)">{"".join(f'<path d="{d}"/>' for d in swirls)}</g>{END}{END}
      {wrap("ovals", "".join(ovals))}'''

save("Jupiter.svg", b.svg("Jupiter", defs, 1.32, "", body, "", "#fff3dc", squash=0.935))
