"""Orbit style: Mars, the Valles Marineris face. Real albedo features from lat/lon bumps, Valles Marineris as a thin
dark rift, the Tharsis volcanoes and Olympus Mons as soft shield rings, the north polar cap, a thin dusty glow."""
import numpy as np
from scipy.ndimage import gaussian_filter
from skimage.measure import find_contours, approximate_polygon

from orbit_parts import END, begin, save

S = 1200
CX = CY = S / 2
R = 400
LAT0, LON0 = 20.0, -70.0             # view centre: Valles Marineris, with the north cap and Olympus Mons in view
rng = np.random.default_rng(7)
l0, g0 = np.radians(LAT0), np.radians(LON0)

# ---------- inverse orthographic projection over the disk ----------
N = 2 * R
ys, xs = np.mgrid[0:N, 0:N] + 0.5
x = (xs - R) / R
y = -(ys - R) / R
rho = np.sqrt(x ** 2 + y ** 2)
inside = rho < 1
c = np.arcsin(np.clip(rho, 0, 1))
with np.errstate(invalid="ignore", divide="ignore"):
    lat = np.arcsin(np.clip(np.cos(c) * np.sin(l0) + np.where(rho > 0, y * np.sin(c) * np.cos(l0) / rho, 0), -1, 1))
    lon = g0 + np.arctan2(x * np.sin(c), rho * np.cos(c) * np.cos(l0) - y * np.sin(c) * np.sin(l0))
latd, lond = np.degrees(lat), np.degrees(lon)


def proj(la, lo):
    la, lo = np.radians(la), np.radians(lo)
    px = np.cos(la) * np.sin(lo - g0)
    py = np.cos(l0) * np.sin(la) - np.sin(l0) * np.cos(la) * np.cos(lo - g0)
    cosc = np.sin(l0) * np.sin(la) + np.cos(l0) * np.cos(la) * np.cos(lo - g0)
    return CX + R * px, CY - R * py, cosc


def mask_to_path(mask, sigma=1.5, tol=0.8, min_len=14):
    m = np.pad(gaussian_filter(mask.astype(float), sigma), 2)
    parts = []
    for cnt in find_contours(m, 0.5):
        if len(cnt) < min_len:
            continue
        cnt = approximate_polygon(cnt, tolerance=tol)
        parts.append("M" + " ".join(f"{p[1] - 2 + CX - R:.1f},{p[0] - 2 + CY - R:.1f}" for p in cnt) + "Z")
    return "".join(parts)


def bump(la, lo, sla, slo):
    dlo = (lond - lo + 180) % 360 - 180
    return np.exp(-(((latd - la) / sla) ** 2 + (dlo / slo) ** 2))


def noise(sigma, seed):
    n = gaussian_filter(np.random.default_rng(seed).standard_normal((N, N)), sigma)
    return n / n.std()


# ---------- dark albedo features (approximate real positions; east longitude, west is negative) ----------
dark = [
    (47, -28, 12, 26), (40, -10, 7, 12), (56, -50, 7, 22),       # Acidalia Planitia (Mare Acidalium)
    (30, -32, 5, 7),                                              # Niliacus Lacus
    (-24, -40, 12, 24), (-20, -62, 7, 12), (-30, -20, 8, 12),    # Mare Erythraeum
    (-6, -25, 6, 8), (-10, -50, 5, 7),                            # Margaritifer and Aurorae Sinus
    (-27, -87, 5, 7), (-12, -88, 3, 5),                           # Solis Lacus, the "Eye of Mars", Tithonius Lacus
    (-32, -150, 8, 18), (-30, -125, 5, 9),                        # Mare Sirenum
    (-35, -10, 6, 12), (-8, 0, 4, 10),                            # Pandorae Fretum, Sinus Meridiani
    (-45, -70, 5, 14),                                            # south of Erythraeum
]
field = sum(bump(*d) for d in dark) + 0.16 * noise(16, 1) + 0.08 * noise(5, 2)
dark_m = (field > 0.48) & inside
dark_path = mask_to_path(dark_m, sigma=2.2)
deep_m = (field > 0.95) & inside                                   # the darkest cores
deep_path = mask_to_path(deep_m, sigma=2.5)
# bright dusty plains: Tharsis, Arabia, Chryse
light = bump(5, -110, 18, 28) + bump(25, -50, 10, 14) + bump(20, 10, 14, 20)
light_m = (light + 0.2 * noise(20, 3) > 0.6) & inside & ~dark_m
light_path = mask_to_path(light_m, sigma=3, min_len=24)

# ---------- north polar cap ----------
cap = (latd + 2.2 * noise(10, 4) + 1.2 * np.sin(np.radians(lond) * 3) > 77) & inside
cap_path = mask_to_path(cap, sigma=1.8)
capdust = (latd + 2.5 * noise(8, 5) > 72) & inside & ~cap         # dark dune collar around the cap
capdust_path = mask_to_path(capdust, sigma=2.5, min_len=20)


# ---------- small circles on the sphere ----------
def small_circle(la0, lo0, r, n=64):
    a0, b0, rr = np.radians(la0), np.radians(lo0), np.radians(r)
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    la = np.arcsin(np.sin(a0) * np.cos(rr) + np.cos(a0) * np.sin(rr) * np.cos(t))
    lo = b0 + np.arctan2(np.sin(t) * np.sin(rr) * np.cos(a0), np.cos(rr) - np.sin(a0) * np.sin(la))
    return proj(np.degrees(la), np.degrees(lo))


def ring_path(la0, lo0, r):
    X, Y, V = small_circle(la0, lo0, r)
    if V.min() < 0.03:
        return None
    return "M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in zip(X, Y)) + "Z"


def volcano(la, lo, r, caldera):
    """A shield volcano: a soft raised disk lit from the upper left, an escarpment ring and a caldera pit."""
    outer, body, pit = ring_path(la, lo, r * 1.12), ring_path(la, lo, r), ring_path(la, lo, caldera)
    if body is None:
        return ""
    return (f'<path d="{outer}" fill="url(#shieldRim)" opacity="0.75" filter="url(#soft2)"/>'
            f'<path d="{body}" fill="url(#shield)" opacity="0.55" filter="url(#soft2)"/>'
            f'<path d="{body}" fill="none" stroke="#5a2418" stroke-opacity="0.22" stroke-width="1.2"/>'
            f'<path d="{pit}" fill="url(#caldera)" opacity="0.85"/>')


volcanoes = [volcano(18.6, -133.8, 6.5, 1.3),        # Olympus Mons
             volcano(-8.4, -120.5, 3.4, 0.8),        # Arsia Mons
             volcano(0.8, -113.4, 3.0, 0.6),         # Pavonis Mons
             volcano(11.8, -104.5, 3.2, 0.7),        # Ascraeus Mons
             volcano(40.5, -109.6, 3.6, 0.7)]        # Alba Mons (low and wide)


def crater(la, lo, r):
    X, Y, V = small_circle(la, lo, r, 40)
    if V.min() < 0.08:
        return ""
    d = "M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in zip(X, Y)) + "Z"
    Xo, Yo, _ = small_circle(la, lo, r * 1.2, 40)
    do = "M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in zip(Xo, Yo)) + "Z"
    return f'<path d="{do}" fill="url(#craterRim)"/><path d="{d}" fill="url(#craterFloor)"/>'


# Argyre basin: a big pale impact basin with a dark rim ring
argyre = ring_path(-49.7, -43.4, 9.5)
argyre_rim = ring_path(-49.7, -43.4, 11.5)
# cratered southern highlands
craters, placed = [], [(-49.7, -43.4, 11.5)]
tries = 0
while len(craters) < 30 and tries < 5000:
    tries += 1
    la = np.degrees(np.arcsin(rng.uniform(-0.95, 0.15)))
    lo = LON0 + rng.uniform(-80, 80)
    r = float(np.clip(0.5 * rng.pareto(1.8) + 0.7, 0.7, 3.2))
    if any(np.hypot(la - a, (lo - b) * np.cos(np.radians(la))) < (r + q) * 1.3 for a, b, q in placed):
        continue
    s = crater(la, lo, r)
    if s:
        placed.append((la, lo, r))
        craters.append(s)

# ---------- Valles Marineris: a long canyon (mask), Noctis Labyrinthus at its west end ----------
VM = [(-6.5, -104, 0.7), (-7.5, -88, 1.0), (-9.5, -74, 2.2), (-11, -64, 1.4), (-13, -56, 1.1),
      (-12.5, -46, 1.9), (-11, -40, 1.6), (-8, -36, 1.0)]        # (lat, lon, half width in degrees)
v_lo = np.array([p[1] for p in VM]); v_la = np.array([p[0] for p in VM]); v_w = np.array([p[2] for p in VM])
fine_lo = np.linspace(v_lo[0], v_lo[-1], 400)
fine_la, fine_w = np.interp(fine_lo, v_lo, v_la), np.interp(fine_lo, v_lo, v_w)
within = (lond > v_lo[0] - 1) & (lond < v_lo[-1] + 1)
cl_la = np.interp(lond, fine_lo, fine_la)
cl_w = np.interp(lond, fine_lo, fine_w)
canyon = within & (np.abs(latd - cl_la) < cl_w * (1 + 0.35 * noise(3, 8))) & inside
noctis = (bump(-7, -103, 3.2, 5) > 0.35) & (np.abs(noise(2.2, 9)) < 0.28) & inside
canyon_path = mask_to_path(canyon | noctis, sigma=1.0, tol=0.6, min_len=8)

# ---------- thin water-ice clouds on the Tharsis volcanoes' flanks (orographic) ----------
clouds = []
for la, lo in ((18.6, -138), (12, -108), (-8, -125)):
    for k in range(3):
        lo_ = lo + np.linspace(-6, 6, 24)
        la_ = la + 1.2 * k - 1.2 + 0.6 * np.sin(np.linspace(0, np.pi * 2, 24) + k)
        X, Y, V = proj(la_, lo_)
        if V.min() < 0.05:
            continue
        d = "M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in zip(X, Y))
        clouds.append(f'<path d="{d}" stroke-width="{rng.uniform(5, 9):.1f}" opacity="{rng.uniform(0.18, 0.3):.2f}"/>')

# ---------- stars ----------
stars = []
while len(stars) < 160:
    sx, sy = rng.uniform(0, S, 2)
    if (sx - CX) ** 2 + (sy - CY) ** 2 < (R * 1.35) ** 2:
        continue
    r = rng.choice([0.6, 0.8, 1.0, 1.4], p=[0.45, 0.3, 0.17, 0.08])
    stars.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="{r}" opacity="{rng.uniform(0.35, 0.95):.2f}"/>')

ATM = R * 1.32
f = R / ATM
svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {S} {S}" width="{S}" height="{S}" shape-rendering="geometricPrecision">
  <title>Mars</title>
  <defs>
    <radialGradient id="space" cx="50%" cy="50%" r="75%">
      <stop offset="0" stop-color="#0b1a33"/><stop offset="0.55" stop-color="#060d1f"/><stop offset="1" stop-color="#02040b"/>
    </radialGradient>
    <!-- glow: thin dusty pink-orange air, opacities x0.6 of Earth's -->
    <radialGradient id="glow" gradientUnits="userSpaceOnUse" cx="{CX}" cy="{CY}" r="{ATM:.1f}">
      <stop offset="{f * 0.96:.4f}" stop-color="#ffd2b8" stop-opacity="0.6"/>
      <stop offset="{f:.4f}" stop-color="#ffb08a" stop-opacity="0.55"/>
      <stop offset="{f + 0.10 * (1 - f):.4f}" stop-color="#f0906a" stop-opacity="0.3"/>
      <stop offset="{f + 0.28 * (1 - f):.4f}" stop-color="#d0704e" stop-opacity="0.14"/>
      <stop offset="{f + 0.55 * (1 - f):.4f}" stop-color="#a0503a" stop-opacity="0.05"/>
      <stop offset="1" stop-color="#7a3a2a" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="base" gradientUnits="userSpaceOnUse" cx="{CX - R * 0.35:.1f}" cy="{CY - R * 0.4:.1f}" r="{R * 1.45:.1f}">
      <stop offset="0" stop-color="#f2ab72"/><stop offset="0.4" stop-color="#e0864e"/>
      <stop offset="0.75" stop-color="#c1653a"/><stop offset="1" stop-color="#7a3220"/>
    </radialGradient>
    <linearGradient id="dark" x1="0" y1="0" x2="0.35" y2="1">
      <stop offset="0" stop-color="#a65a36"/><stop offset="0.5" stop-color="#8a4128"/><stop offset="1" stop-color="#6a2e1c"/>
    </linearGradient>
    <linearGradient id="deep" x1="0" y1="0" x2="0.35" y2="1">
      <stop offset="0" stop-color="#7a3a24"/><stop offset="1" stop-color="#5a2418"/>
    </linearGradient>
    <linearGradient id="canyon" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#3a140a"/><stop offset="1" stop-color="#6a2e1c"/>
    </linearGradient>
    <linearGradient id="light" x1="0" y1="0" x2="0.35" y2="1">
      <stop offset="0" stop-color="#f6c08e"/><stop offset="1" stop-color="#e2a070"/>
    </linearGradient>
    <linearGradient id="ice" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#f2e6dc"/>
    </linearGradient>
    <linearGradient id="shield" x1="0.15" y1="0.1" x2="0.85" y2="0.9">
      <stop offset="0" stop-color="#f6c08e"/><stop offset="0.55" stop-color="#d98a56"/><stop offset="1" stop-color="#a65a36"/>
    </linearGradient>
    <linearGradient id="shieldRim" x1="0.15" y1="0.1" x2="0.85" y2="0.9">
      <stop offset="0" stop-color="#ffe2c4" stop-opacity="0.3"/><stop offset="0.5" stop-color="#ffffff" stop-opacity="0.05"/>
      <stop offset="1" stop-color="#4a1c10" stop-opacity="0.45"/>
    </linearGradient>
    <linearGradient id="caldera" x1="0.15" y1="0.1" x2="0.85" y2="0.9">
      <stop offset="0" stop-color="#5a2418"/><stop offset="1" stop-color="#b8693e"/>
    </linearGradient>
    <linearGradient id="craterFloor" x1="0.15" y1="0.1" x2="0.85" y2="0.9">
      <stop offset="0" stop-color="#8a4128"/><stop offset="0.55" stop-color="#c47a4c"/><stop offset="1" stop-color="#e8a978"/>
    </linearGradient>
    <linearGradient id="craterRim" x1="0.15" y1="0.1" x2="0.85" y2="0.9">
      <stop offset="0" stop-color="#ffffff" stop-opacity="0.22"/><stop offset="0.5" stop-color="#ffffff" stop-opacity="0.04"/>
      <stop offset="1" stop-color="#3a160c" stop-opacity="0.25"/>
    </linearGradient>
    <linearGradient id="basin" x1="0.15" y1="0.1" x2="0.85" y2="0.9">
      <stop offset="0" stop-color="#b8693e"/><stop offset="0.6" stop-color="#e2a070"/><stop offset="1" stop-color="#f0b886"/>
    </linearGradient>
    <radialGradient id="shade" gradientUnits="userSpaceOnUse" cx="{CX - R * 0.45:.1f}" cy="{CY - R * 0.5:.1f}" r="{R * 2.0:.1f}">
      <stop offset="0.35" stop-color="#000814" stop-opacity="0"/><stop offset="0.62" stop-color="#000814" stop-opacity="0.35"/>
      <stop offset="0.85" stop-color="#000814" stop-opacity="0.72"/>
    </radialGradient>
    <radialGradient id="highlight" gradientUnits="userSpaceOnUse" cx="{CX - R * 0.42:.1f}" cy="{CY - R * 0.48:.1f}" r="{R * 0.75:.1f}">
      <stop offset="0" stop-color="#ffffff" stop-opacity="0.3"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="rim" gradientUnits="userSpaceOnUse" cx="{CX}" cy="{CY}" r="{R}">
      <stop offset="0.82" stop-color="#ffc9a8" stop-opacity="0"/><stop offset="0.95" stop-color="#ffc9a8" stop-opacity="0.18"/>
      <stop offset="1" stop-color="#ffe2d0" stop-opacity="0.5"/>
    </radialGradient>
    <clipPath id="disk"><circle cx="{CX}" cy="{CY}" r="{R}"/></clipPath>
    <filter id="soft" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation="5"/></filter>
    <filter id="edge" x="-5%" y="-5%" width="110%" height="110%"><feGaussianBlur stdDeviation="2.8"/></filter>
    <filter id="soft2" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="2"/></filter>
    <filter id="cloud" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="3.5"/></filter>
  </defs>
  <g data-part="background">
    <g data-part="space"><rect width="{S}" height="{S}" fill="url(#space)"/></g>
    <g data-part="stars" fill="#e8f4ff">{"".join(stars)}</g>
  </g>
  {begin("glow", (CX, CY))}<circle cx="{CX}" cy="{CY}" r="{ATM:.1f}" fill="url(#glow)"/>{END}
  {begin("globe", (CX, CY))}
  <g clip-path="url(#disk)">
    {begin("surface", (CX, CY))}
    <circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#base)"/>
    {begin("terrain")}
    <path d="{light_path}" fill="url(#light)" opacity="0.55" filter="url(#soft)"/>
    <path d="{dark_path}" fill="none" stroke="#8a4128" stroke-opacity="0.45" stroke-width="8" stroke-linejoin="round" filter="url(#edge)"/>
    <path d="{dark_path}" fill="url(#dark)" opacity="0.9"/>
    <path d="{deep_path}" fill="url(#deep)" opacity="0.7" filter="url(#soft)"/>
    <path d="{argyre_rim}" fill="none" stroke="#6a2e1c" stroke-opacity="0.45" stroke-width="7" filter="url(#edge)"/>
    <path d="{argyre}" fill="url(#basin)" opacity="0.85"/>
    {END}
    <g data-part="craters">{"".join(craters)}</g>
    {begin("canyon")}
    <path d="{canyon_path}" fill="none" stroke="#4a1c10" stroke-opacity="0.4" stroke-width="10" stroke-linejoin="round" filter="url(#edge)"/>
    <path d="{canyon_path}" fill="none" stroke="#f6c08e" stroke-opacity="0.45" stroke-width="1.6" transform="translate(1,1.8)"/>
    <path d="{canyon_path}" fill="url(#canyon)"/>
    {END}
    <g data-part="volcanoes">{"".join(volcanoes)}</g>
    <g data-part="clouds" fill="none" stroke="#ffffff" stroke-linecap="round" filter="url(#cloud)">{"".join(clouds)}</g>
    {begin("polar-cap")}
    <path d="{capdust_path}" fill="#6a2e1c" opacity="0.45" filter="url(#soft)"/>
    <path d="{cap_path}" fill="none" stroke="#ffffff" stroke-opacity="0.5" stroke-width="7" filter="url(#edge)"/>
    <path d="{cap_path}" fill="url(#ice)"/>
    {END}
    {END}
    {begin("lighting", (CX, CY))}
      <circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#highlight)"/>
      <circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#shade)"/>
    {END}
    <g data-part="rim"><circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#rim)"/></g>
  </g>
  <g data-part="outline"><circle cx="{CX}" cy="{CY}" r="{R - 0.5}" fill="none" stroke="#ffd2b8" stroke-opacity="0.5" stroke-width="1.5"/></g>
  {END}
</svg>
'''
save("Mars.svg", svg)
