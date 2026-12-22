import numpy as np
from scipy.ndimage import gaussian_filter
from skimage.measure import find_contours, approximate_polygon

from orbit_parts import END, begin, save

S = 1200
CX = CY = S / 2
R = 400
LAT0, LON0 = np.radians(0), np.radians(0)   # Earth-facing near side
rng = np.random.default_rng(11)

N = 2 * R
ys, xs = np.mgrid[0:N, 0:N] + 0.5
x = (xs - R) / R
y = -(ys - R) / R
rho = np.sqrt(x**2 + y**2)
inside = rho < 1
c = np.arcsin(np.clip(rho, 0, 1))
with np.errstate(invalid="ignore", divide="ignore"):
    lat = np.arcsin(np.where(rho > 0, y * np.sin(c) / rho, 0))
    lon = np.arctan2(x * np.sin(c), rho * np.cos(c))
latd, lond = np.degrees(lat), np.degrees(lon)


def proj(la, lo):
    la, lo = np.radians(la), np.radians(lo)
    cosc = np.cos(la) * np.cos(lo)
    return CX + R * np.cos(la) * np.sin(lo), CY - R * np.sin(la), cosc


def mask_to_path(mask, sigma=1.5, tol=0.7, min_len=12):
    m = np.pad(gaussian_filter(mask.astype(float), sigma), 2)
    parts = []
    for cnt in find_contours(m, 0.5):
        if len(cnt) < min_len:
            continue
        cnt = approximate_polygon(cnt, tolerance=tol)
        parts.append("M" + " ".join(f"{p[1]-2+CX-R:.1f},{p[0]-2+CY-R:.1f}" for p in cnt) + "Z")
    return "".join(parts)


def bump(la, lo, sla, slo):
    return np.exp(-(((latd - la) / sla) ** 2 + ((lond - lo) / slo) ** 2))


# ---------- maria (approximate real positions) ----------
maria = [
    (20, -55, 17, 14), (5, -60, 14, 9), (35, -64, 9, 8), (-2, -45, 8, 8),    # Oceanus Procellarum
    (34, -16, 9, 13),                       # Imbrium
    (28, 17, 6.5, 6.5),                     # Serenitatis
    (9, 30, 7, 9), (3, 22, 4, 5),           # Tranquillitatis
    (17, 59, 4.5, 5),                       # Crisium
    (-7, 51, 6, 5.5),                       # Fecunditatis
    (-15, 34, 3.5, 3.5),                    # Nectaris
    (-20, -17, 6, 9),                       # Nubium
    (-24, -39, 4, 4),                       # Humorum
    (13, 4, 3, 4),                          # Vaporum
    (7, -30, 5, 6),                         # Insularum
    (-10, -22, 3.5, 4),                     # Cognitum
    (56, -20, 4, 16), (57, 10, 3.5, 18),    # Frigoris
    (26, 0, 5, 6),                          # Imbrium–Serenitatis bridge
    (-5, 5, 2.5, 3),                        # Sinus Medii
]
field = sum(bump(a, b, sa * 1.5, sb * 1.5 / max(np.cos(np.radians(a)), 0.45) ** 0.5) for a, b, sa, sb in maria)
noise = gaussian_filter(rng.standard_normal((N, N)), 18)
noise /= noise.std()
field = field + 0.14 * noise
mare = (field > 0.62) & inside
mare_path = mask_to_path(mare, sigma=2.5)

# lighter blotches inside maria (lava-flow tone variation)
tone = (gaussian_filter(rng.standard_normal((N, N)), 26) > 0.25 * 0.04) & mare
noise2 = gaussian_filter(rng.standard_normal((N, N)), 22)
tone = (noise2 > noise2.std() * 0.6) & mare
tone_path = mask_to_path(tone, sigma=3, min_len=20)


# ---------- craters ----------
def small_circle(la0, lo0, r, n=48):
    la0, lo0, r = np.radians(la0), np.radians(lo0), np.radians(r)
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    la = np.arcsin(np.sin(la0) * np.cos(r) + np.cos(la0) * np.sin(r) * np.cos(t))
    lo = lo0 + np.arctan2(np.sin(t) * np.sin(r) * np.cos(la0), np.cos(r) - np.sin(la0) * np.sin(la))
    return proj(np.degrees(la), np.degrees(lo))


def crater_svg(la, lo, r, kind="normal"):
    X, Y, V = small_circle(la, lo, r)
    if V.min() < 0.05:
        return ""
    d = "M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in zip(X, Y)) + "Z"
    # rim (outer halo, lit bottom-right) + floor
    Xo, Yo, _ = small_circle(la, lo, r * 1.18)
    do = "M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in zip(Xo, Yo)) + "Z"
    floor = {"normal": "url(#craterFloor)", "dark": "url(#craterDark)", "bright": "url(#craterBright)"}[kind]
    return (f'<path d="{do}" fill="url(#craterRim)"/>'
            f'<path d="{d}" fill="{floor}"/>'
            f'<path d="{d}" fill="none" stroke="#f4f2ec" stroke-opacity="0.35" stroke-width="0.8"/>')


named = [
    (-43.3, -11.2, 2.6, "bright"),   # Tycho
    (9.6, -20.1, 2.8, "normal"),     # Copernicus
    (8.1, -38.0, 1.0, "bright"),     # Kepler
    (23.7, -47.4, 1.2, "bright"),    # Aristarchus
    (51.6, -9.4, 3.1, "dark"),       # Plato
    (-5.2, -68.6, 5.0, "dark"),      # Grimaldi
    (-58.4, -14.4, 7.0, "normal"),   # Clavius
    (-9.3, -1.9, 4.5, "normal"),     # Ptolemaeus
    (-13.4, -1.0, 3.5, "normal"),    # Alphonsus
    (-29.9, -5.2, 3.5, "normal"),    # Walter
    (-11.4, 26.4, 3.3, "normal"),    # Theophilus
    (-16.6, 26.0, 3.2, "normal"),    # Cyrillus
    (8.2, 61.1, 1.3, "bright"),      # Proclus
    (-26.9, 60.4, 4.4, "normal"),    # Petavius
    (47.2, 26.6, 2.6, "normal"),     # Aristoteles
    (-20.7, -46.0, 2.9, "normal"),   # Gassendi
    (-40.6, -50.5, 2.2, "normal"),   # Schickard-ish
    (29.8, -11.4, 1.0, "normal"),    # Archimedes small
    (-34.1, 36.4, 2.1, "normal"),    # Piccolomini
    (-51.2, 21.5, 3.0, "normal"),    # Maurolycus-ish
]
craters = []
for la, lo, r, k in named:
    craters.append(crater_svg(la, lo, r, k))

placed = [(la, lo, r) for la, lo, r, _ in named]
tries = 0
while len(placed) < 120 and tries < 6000:
    tries += 1
    la = np.degrees(np.arcsin(rng.uniform(-0.97, 0.97)))
    lo = rng.uniform(-82, 82)
    r = float(np.clip(0.5 * rng.pareto(1.6) + 0.55, 0.55, 3.5))
    # fewer craters on maria
    py, px = int(CY - R * np.sin(np.radians(la)) - (CY - R)), int(CX + R * np.cos(np.radians(la)) * np.sin(np.radians(lo)) - (CX - R))
    if 0 <= py < N and 0 <= px < N and mare[py, px] and rng.random() < 0.75:
        continue
    if any(np.hypot(la - a, (lo - b) * np.cos(np.radians(la))) < (r + q) * 1.25 for a, b, q in placed):
        continue
    placed.append((la, lo, r))
    craters.append(crater_svg(la, lo, r))


# ---------- ray systems ----------
def great_rays(la0, lo0, n, lmin, lmax, wmin, wmax):
    out = []
    for _ in range(n):
        az = rng.uniform(0, 2 * np.pi)
        L = rng.uniform(lmin, lmax)
        dist = np.radians(np.linspace(1.5 * (lmax / 60) + 1.5, L, 50))
        a0, b0 = np.radians(la0), np.radians(lo0)
        la = np.arcsin(np.sin(a0) * np.cos(dist) + np.cos(a0) * np.sin(dist) * np.cos(az))
        lo = b0 + np.arctan2(np.sin(az) * np.sin(dist) * np.cos(a0), np.cos(dist) - np.sin(a0) * np.sin(la))
        X, Y, V = proj(np.degrees(la), np.degrees(lo))
        keep = V > 0.02
        if keep.sum() < 5:
            continue
        d = "M" + " L".join(f"{p:.1f},{q:.1f}" for p, q in zip(X[keep], Y[keep]))
        out.append(f'<path d="{d}" stroke-width="{rng.uniform(wmin, wmax):.1f}" opacity="{rng.uniform(0.12, 0.3):.2f}"/>')
    return out


rays = great_rays(-43.3, -11.2, 20, 18, 60, 3, 8) + great_rays(9.6, -20.1, 16, 6, 18, 1.5, 4) \
     + great_rays(8.1, -38.0, 10, 4, 10, 1.2, 3) + great_rays(23.7, -47.4, 9, 4, 10, 1.2, 3) \
     + great_rays(8.2, 61.1, 10, 5, 14, 1.5, 3.5)

# ---------- stars ----------
stars = []
for _ in range(170):
    sx, sy = rng.uniform(0, S, 2)
    if (sx - CX) ** 2 + (sy - CY) ** 2 < (R * 1.35) ** 2:
        continue
    r = rng.choice([0.6, 0.8, 1.0, 1.4], p=[0.45, 0.3, 0.17, 0.08])
    stars.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="{r}" opacity="{rng.uniform(0.35, 0.95):.2f}"/>')

ATM = R * 1.32
f = R / ATM

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {S} {S}" width="{S}" height="{S}" shape-rendering="geometricPrecision">
  <title>Moon</title>
  <defs>
    <radialGradient id="space" cx="50%" cy="50%" r="75%">
      <stop offset="0" stop-color="#121827"/>
      <stop offset="0.55" stop-color="#080c18"/>
      <stop offset="1" stop-color="#02040a"/>
    </radialGradient>

    <!-- Glow: silver-blue, fading outward -->
    <radialGradient id="glow" gradientUnits="userSpaceOnUse" cx="{CX}" cy="{CY}" r="{ATM:.1f}">
      <stop offset="{f*0.96:.4f}" stop-color="#f1f5ff" stop-opacity="1"/>
      <stop offset="{f:.4f}" stop-color="#dbe6ff" stop-opacity="0.85"/>
      <stop offset="{f + (1-f)*0.10:.4f}" stop-color="#b8c8ea" stop-opacity="0.45"/>
      <stop offset="{f + (1-f)*0.28:.4f}" stop-color="#93a7d4" stop-opacity="0.2"/>
      <stop offset="{f + (1-f)*0.55:.4f}" stop-color="#6f84b5" stop-opacity="0.07"/>
      <stop offset="1" stop-color="#4a5f8f" stop-opacity="0"/>
    </radialGradient>

    <radialGradient id="highland" gradientUnits="userSpaceOnUse" cx="{CX - R*0.35:.1f}" cy="{CY - R*0.4:.1f}" r="{R*1.45:.1f}">
      <stop offset="0" stop-color="#f3f1ea"/>
      <stop offset="0.4" stop-color="#d9d6cc"/>
      <stop offset="0.75" stop-color="#b3b0a6"/>
      <stop offset="1" stop-color="#8a877f"/>
    </radialGradient>
    <linearGradient id="mare" x1="0" y1="0" x2="0.4" y2="1">
      <stop offset="0" stop-color="#8f96a1"/>
      <stop offset="0.5" stop-color="#737b88"/>
      <stop offset="1" stop-color="#5d6471"/>
    </linearGradient>
    <linearGradient id="mareTone" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#9ba1aa"/>
      <stop offset="1" stop-color="#7f8691"/>
    </linearGradient>

    <linearGradient id="craterFloor" x1="0.15" y1="0.1" x2="0.85" y2="0.9">
      <stop offset="0" stop-color="#7c7a74"/>
      <stop offset="0.55" stop-color="#b9b6ad"/>
      <stop offset="1" stop-color="#dedbd2"/>
    </linearGradient>
    <linearGradient id="craterDark" x1="0.15" y1="0.1" x2="0.85" y2="0.9">
      <stop offset="0" stop-color="#4f5560"/>
      <stop offset="1" stop-color="#6c727e"/>
    </linearGradient>
    <linearGradient id="craterBright" x1="0.15" y1="0.1" x2="0.85" y2="0.9">
      <stop offset="0" stop-color="#a9a69e"/>
      <stop offset="0.5" stop-color="#ecebe5"/>
      <stop offset="1" stop-color="#ffffff"/>
    </linearGradient>
    <linearGradient id="craterRim" x1="0.15" y1="0.1" x2="0.85" y2="0.9">
      <stop offset="0" stop-color="#ffffff" stop-opacity="0.28"/>
      <stop offset="0.5" stop-color="#ffffff" stop-opacity="0.05"/>
      <stop offset="1" stop-color="#3b3a36" stop-opacity="0.25"/>
    </linearGradient>

    <radialGradient id="shade" gradientUnits="userSpaceOnUse" cx="{CX - R*0.45:.1f}" cy="{CY - R*0.5:.1f}" r="{R*2.0:.1f}">
      <stop offset="0.35" stop-color="#05070d" stop-opacity="0"/>
      <stop offset="0.62" stop-color="#05070d" stop-opacity="0.35"/>
      <stop offset="0.85" stop-color="#05070d" stop-opacity="0.72"/>
    </radialGradient>
    <radialGradient id="highlight" gradientUnits="userSpaceOnUse" cx="{CX - R*0.42:.1f}" cy="{CY - R*0.48:.1f}" r="{R*0.75:.1f}">
      <stop offset="0" stop-color="#ffffff" stop-opacity="0.3"/>
      <stop offset="1" stop-color="#ffffff" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="rim" gradientUnits="userSpaceOnUse" cx="{CX}" cy="{CY}" r="{R}">
      <stop offset="0.82" stop-color="#e6edff" stop-opacity="0"/>
      <stop offset="0.95" stop-color="#e6edff" stop-opacity="0.18"/>
      <stop offset="1" stop-color="#ffffff" stop-opacity="0.5"/>
    </radialGradient>

    <clipPath id="disk"><circle cx="{CX}" cy="{CY}" r="{R}"/></clipPath>
    <filter id="soft" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation="4"/></filter>
    <filter id="edge" x="-5%" y="-5%" width="110%" height="110%"><feGaussianBlur stdDeviation="2.5"/></filter>
    <filter id="rayBlur" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation="2.6"/></filter>
  </defs>

  <!-- Space -->
  <g data-part="background">
    <g data-part="space"><rect width="{S}" height="{S}" fill="url(#space)"/></g>
    <g data-part="stars" fill="#e8f0ff">{"".join(stars)}</g>
  </g>

  <!-- Glow -->
  {begin("glow", (CX, CY))}<circle cx="{CX}" cy="{CY}" r="{ATM:.1f}" fill="url(#glow)"/>{END}

  <!-- Moon -->
  {begin("globe", (CX, CY))}
  <g clip-path="url(#disk)">
    {begin("surface", (CX, CY))}
    <circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#highland)"/>

    {begin("maria")}
    <path d="{mare_path}" fill="none" stroke="#6b7280" stroke-opacity="0.45" stroke-width="8" stroke-linejoin="round" filter="url(#edge)"/>
    <path d="{mare_path}" fill="url(#mare)"/>
    <path d="{tone_path}" fill="url(#mareTone)" opacity="0.45" filter="url(#soft)"/>
    {END}

    <!-- ray systems -->
    <g data-part="rays" fill="none" stroke="#fbfaf6" stroke-linecap="round" filter="url(#rayBlur)">
      {"".join(rays)}
    </g>

    <!-- craters -->
    <g data-part="craters">{"".join(craters)}</g>

    {END}
    {begin("lighting", (CX, CY))}
      <circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#highlight)"/>
      <circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#shade)"/>
    {END}
    <g data-part="rim"><circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#rim)"/></g>
  </g>
  <g data-part="outline"><circle cx="{CX}" cy="{CY}" r="{R - 0.5}" fill="none" stroke="#eef3ff" stroke-opacity="0.5" stroke-width="1.5"/></g>
  {END}
</svg>
'''
save("Moon.svg", svg)
