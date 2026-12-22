import numpy as np
from global_land_mask import globe
from scipy.ndimage import gaussian_filter
from skimage.measure import find_contours, approximate_polygon

from orbit_parts import END, begin, save

S = 1200            # canvas size
CX = CY = S / 2
R = 400             # earth radius
LAT0, LON0 = np.radians(18), np.radians(12)   # view centre (Europe / Africa)

# ---------- orthographic inverse projection over the disk ----------
N = 2 * R
ys, xs = np.mgrid[0:N, 0:N] + 0.5
x = (xs - R) / R
y = -(ys - R) / R
rho = np.sqrt(x**2 + y**2)
inside = rho < 1
c = np.arcsin(np.clip(rho, 0, 1))
with np.errstate(invalid="ignore", divide="ignore"):
    lat = np.arcsin(np.cos(c) * np.sin(LAT0) + np.where(rho > 0, y * np.sin(c) * np.cos(LAT0) / rho, 0))
    lon = LON0 + np.arctan2(x * np.sin(c), rho * np.cos(c) * np.cos(LAT0) - y * np.sin(c) * np.sin(LAT0))
latd = np.degrees(lat)
lond = (np.degrees(lon) + 180) % 360 - 180
latd[~inside] = 0
lond[~inside] = 0
land = globe.is_land(np.clip(latd, -89.9, 89.9), lond) & inside


def proj(la, lo):
    la, lo = np.radians(la), np.radians(lo)
    cosc = np.sin(LAT0) * np.sin(la) + np.cos(LAT0) * np.cos(la) * np.cos(lo - LON0)
    px = R * np.cos(la) * np.sin(lo - LON0)
    py = R * (np.cos(LAT0) * np.sin(la) - np.sin(LAT0) * np.cos(la) * np.cos(lo - LON0))
    return CX + px, CY - py, cosc


def mask_to_path(mask, sigma=1.2, tol=0.7, min_len=12):
    m = gaussian_filter(mask.astype(float), sigma)
    m = np.pad(m, 2)
    parts = []
    for cnt in find_contours(m, 0.5):
        if len(cnt) < min_len:
            continue
        cnt = approximate_polygon(cnt, tolerance=tol)
        pts = [(p[1] - 2 + CX - R, p[0] - 2 + CY - R) for p in cnt]
        parts.append("M" + " ".join(f"{a:.1f},{b:.1f}" for a, b in pts) + "Z")
    return "".join(parts)


land_path = mask_to_path(land)

# vegetation zones (all clipped to land later)
def bump(la, lo, sla, slo):
    dlo = (lond - lo + 180) % 360 - 180
    return np.exp(-(((latd - la) / sla) ** 2 + (dlo / slo) ** 2))
dfield = (bump(23, 5, 9, 26) + bump(23, 28, 9, 14) + bump(23, 47, 8, 11) + bump(32, 57, 5, 9)
          + bump(-24, 19, 6, 8) + bump(43, 60, 4, 10) + 0.9 * bump(18, -8, 5, 9))
ffield = (bump(-1, 22, 6, 9) + bump(-6, -62, 9, 14) + 0.9 * bump(60, 40, 4.5, 60) + 0.8 * bump(6, -5, 2.5, 10))
desert = land & (dfield > 0.38)
forest = land & (ffield > 0.4)
ice = land & ((latd > 66) | ((latd > 59) & (lond > -75) & (lond < -10)))  # Arctic + Greenland
desert_path = mask_to_path(desert, sigma=3, tol=1.0, min_len=20)
forest_path = mask_to_path(forest, sigma=3, tol=1.0, min_len=20)
ice_path = mask_to_path(ice, sigma=2, tol=0.8)

# ---------- graticule ----------
grat = []
for la in range(-60, 90, 30):
    lo = np.linspace(-180, 180, 721)
    X, Y, V = proj(np.full_like(lo, la), lo)
    seg = []
    for a, b, v in zip(X, Y, V):
        if v > 0:
            seg.append(f"{a:.1f},{b:.1f}")
        elif seg:
            grat.append("M" + " L".join(seg)); seg = []
    if seg: grat.append("M" + " L".join(seg))
for lo in range(-180, 180, 30):
    la = np.linspace(-90, 90, 361)
    X, Y, V = proj(la, np.full_like(la, lo))
    seg = []
    for a, b, v in zip(X, Y, V):
        if v > 0:
            seg.append(f"{a:.1f},{b:.1f}")
        elif seg:
            grat.append("M" + " L".join(seg)); seg = []
    if seg: grat.append("M" + " L".join(seg))
grat_path = " ".join(grat)

# ---------- stylised cloud streaks following latitude bands ----------
rng = np.random.default_rng(7)
clouds = []
bands = [(-48, 6), (-35, 4), (-8, 3), (5, 4), (38, 4), (52, 5), (62, 3)]
for la_c, n in bands:
    for _ in range(n):
        lo0 = rng.uniform(-80, 100)
        length = rng.uniform(12, 38)
        lo = np.linspace(lo0, lo0 + length, 60)
        la = la_c + rng.uniform(-4, 4) + 1.2 * np.sin(np.linspace(0, np.pi * rng.uniform(0.5, 1.2), 60) + rng.uniform(0, 6))
        X, Y, V = proj(la, lo)
        if (V > 0.08).sum() < 20:
            continue
        keep = V > 0.08
        d = "M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in zip(X[keep], Y[keep]))
        k = float(np.mean(V[keep])) ** 0.5
        w = rng.uniform(10, 20) * k
        op = rng.uniform(0.28, 0.45)
        clouds.append(f'<path d="{d}" stroke-width="{w:.1f}" opacity="{op:.2f}"/>')
        clouds.append(f'<path d="{d}" stroke-width="{w*0.45:.1f}" opacity="{op+0.3:.2f}"/>')

# ---------- stars ----------
stars = []
for _ in range(160):
    sx, sy = rng.uniform(0, S, 2)
    if (sx - CX) ** 2 + (sy - CY) ** 2 < (R * 1.35) ** 2:
        continue
    r = rng.choice([0.6, 0.8, 1.0, 1.4], p=[0.45, 0.3, 0.17, 0.08])
    stars.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="{r}" opacity="{rng.uniform(0.35, 0.95):.2f}"/>')

ATM = R * 1.32   # outer radius of atmosphere glow
f = R / ATM

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {S} {S}" width="{S}" height="{S}" shape-rendering="geometricPrecision">
  <title>Earth</title>
  <defs>
    <radialGradient id="space" cx="50%" cy="50%" r="75%">
      <stop offset="0" stop-color="#0b1a33"/>
      <stop offset="0.55" stop-color="#060d1f"/>
      <stop offset="1" stop-color="#02040b"/>
    </radialGradient>

    <!-- Atmosphere: cyan, fading outward -->
    <radialGradient id="atmosphere" gradientUnits="userSpaceOnUse" cx="{CX}" cy="{CY}" r="{ATM:.1f}">
      <stop offset="{f*0.96:.4f}" stop-color="#7ff6ff" stop-opacity="1"/>
      <stop offset="{f:.4f}" stop-color="#3fe6ff" stop-opacity="0.95"/>
      <stop offset="{f + (1-f)*0.10:.4f}" stop-color="#22d3ee" stop-opacity="0.55"/>
      <stop offset="{f + (1-f)*0.28:.4f}" stop-color="#06b6d4" stop-opacity="0.26"/>
      <stop offset="{f + (1-f)*0.55:.4f}" stop-color="#0891b2" stop-opacity="0.09"/>
      <stop offset="1" stop-color="#0e7490" stop-opacity="0"/>
    </radialGradient>

    <radialGradient id="ocean" gradientUnits="userSpaceOnUse" cx="{CX - R*0.35:.1f}" cy="{CY - R*0.4:.1f}" r="{R*1.45:.1f}">
      <stop offset="0" stop-color="#3db7f0"/>
      <stop offset="0.35" stop-color="#1a7fd1"/>
      <stop offset="0.7" stop-color="#0d4fa0"/>
      <stop offset="1" stop-color="#062a63"/>
    </radialGradient>

    <linearGradient id="land" x1="0" y1="0" x2="0.35" y2="1">
      <stop offset="0" stop-color="#8fd16a"/>
      <stop offset="0.5" stop-color="#4fa64a"/>
      <stop offset="1" stop-color="#2f7d3c"/>
    </linearGradient>
    <linearGradient id="forest" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#2f8a43"/>
      <stop offset="1" stop-color="#1d6632"/>
    </linearGradient>
    <linearGradient id="desert" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#f3d28b"/>
      <stop offset="0.6" stop-color="#e0b468"/>
      <stop offset="1" stop-color="#c98f4a"/>
    </linearGradient>
    <linearGradient id="ice" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#ffffff"/>
      <stop offset="1" stop-color="#d6ecf7"/>
    </linearGradient>

    <!-- Day/night shading and highlight -->
    <radialGradient id="shade" gradientUnits="userSpaceOnUse" cx="{CX - R*0.45:.1f}" cy="{CY - R*0.5:.1f}" r="{R*2.0:.1f}">
      <stop offset="0.35" stop-color="#000814" stop-opacity="0"/>
      <stop offset="0.62" stop-color="#000814" stop-opacity="0.35"/>
      <stop offset="0.85" stop-color="#000814" stop-opacity="0.72"/>
    </radialGradient>
    <radialGradient id="highlight" gradientUnits="userSpaceOnUse" cx="{CX - R*0.42:.1f}" cy="{CY - R*0.48:.1f}" r="{R*0.75:.1f}">
      <stop offset="0" stop-color="#ffffff" stop-opacity="0.32"/>
      <stop offset="1" stop-color="#ffffff" stop-opacity="0"/>
    </radialGradient>
    <!-- Inner rim: atmosphere seen through the limb -->
    <radialGradient id="rim" gradientUnits="userSpaceOnUse" cx="{CX}" cy="{CY}" r="{R}">
      <stop offset="0.82" stop-color="#67e8f9" stop-opacity="0"/>
      <stop offset="0.95" stop-color="#67e8f9" stop-opacity="0.22"/>
      <stop offset="1" stop-color="#a5f3fc" stop-opacity="0.6"/>
    </radialGradient>

    <clipPath id="globe"><circle cx="{CX}" cy="{CY}" r="{R}"/></clipPath>
    <clipPath id="landClip"><path d="{land_path}" fill-rule="evenodd"/></clipPath>

    <filter id="soft" x="-10%" y="-10%" width="120%" height="120%">
      <feGaussianBlur stdDeviation="5"/>
    </filter>
    <filter id="cloudBlur" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="3.5"/>
    </filter>
    <filter id="coast" x="-5%" y="-5%" width="110%" height="110%">
      <feGaussianBlur stdDeviation="3"/>
    </filter>
  </defs>

  <!-- Space -->
  <g data-part="background">
    <g data-part="space"><rect width="{S}" height="{S}" fill="url(#space)"/></g>
    <g data-part="stars" fill="#e8f4ff">{"".join(stars)}</g>
  </g>

  <!-- Atmosphere glow -->
  {begin("glow", (CX, CY))}<circle cx="{CX}" cy="{CY}" r="{ATM:.1f}" fill="url(#atmosphere)"/>{END}

  <!-- Globe -->
  {begin("globe", (CX, CY))}
  <g clip-path="url(#globe)">
    {begin("surface", (CX, CY))}
    <circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#ocean)"/>
    <path d="{grat_path}" fill="none" stroke="#9fdcff" stroke-opacity="0.10" stroke-width="1"/>

    {begin("land")}
    <!-- shallow-water halo around coasts -->
    <path d="{land_path}" fill="none" stroke="#5fd4f5" stroke-opacity="0.45" stroke-width="7" stroke-linejoin="round" filter="url(#coast)" fill-rule="evenodd"/>

    <!-- land -->
    <path d="{land_path}" fill="url(#land)" fill-rule="evenodd"/>
    <g clip-path="url(#landClip)">
      <path d="{forest_path}" fill="url(#forest)" filter="url(#soft)" opacity="0.85"/>
      <path d="{desert_path}" fill="url(#desert)" filter="url(#soft)"/>
      <path d="{ice_path}" fill="url(#ice)"/>
    </g>
    <path d="{land_path}" fill="none" stroke="#d9f99d" stroke-opacity="0.35" stroke-width="0.8" stroke-linejoin="round" fill-rule="evenodd"/>
    {END}

    <!-- clouds -->
    <g data-part="clouds" fill="none" stroke="#ffffff" stroke-linecap="round" stroke-linejoin="round" filter="url(#cloudBlur)">
      {"".join(clouds)}
    </g>

    {END}
    {begin("lighting", (CX, CY))}
      <circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#highlight)"/>
      <circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#shade)"/>
    {END}
    <g data-part="rim"><circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#rim)"/></g>
  </g>
  <g data-part="outline"><circle cx="{CX}" cy="{CY}" r="{R - 0.5}" fill="none" stroke="#a5f3fc" stroke-opacity="0.55" stroke-width="1.5"/></g>
  {END}
</svg>
'''
save("Earth.svg", svg)
