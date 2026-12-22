"""Orbit style: the Sun. Orthographic disk, granulation, sunspot pairs with penumbrae, faculae, limb darkening,
a warm glow pushed to 1.5 R, soft coronal streamers and one prominence on the limb."""
import numpy as np

from orbit_parts import END, begin, save

S = 1200
CX = CY = S / 2
R = 400
GLOW = 1.5 * R                      # stars get a wider glow than planets (Sun recipe)
LAT0 = 7.0                          # tilt of the solar axis toward the viewer, so the spot belts curve
rng = np.random.default_rng(11)


def proj(lat, lon):
    """Orthographic projection, view centre (LAT0, 0). Returns x, y, cos c (cos c <= 0: far side)."""
    la, lo, l0 = np.radians(lat), np.radians(lon), np.radians(LAT0)
    x = CX + R * np.cos(la) * np.sin(lo)
    y = CY - R * (np.cos(l0) * np.sin(la) - np.sin(l0) * np.cos(la) * np.cos(lo))
    cosc = np.sin(l0) * np.sin(la) + np.cos(l0) * np.cos(la) * np.cos(lo)
    return x, y, cosc


def spot(lat, lon, r, fill, opacity=1.0, extra=""):
    """A small round patch on the sphere: an ellipse squashed toward the limb."""
    x, y, c = proj(lat, lon)
    if c <= 0.05:
        return ""
    ang = np.degrees(np.arctan2(y - CY, x - CX))
    return (f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{r * c:.1f}" ry="{r:.1f}" transform="rotate({ang:.1f} {x:.1f} {y:.1f})" '
            f'fill="{fill}" opacity="{opacity:.2f}" {extra}/>')


# ---------- granulation: soft lighter cells over the whole disk ----------
gran = []
n = 0
while n < 80:
    lat, lon = np.degrees(np.arcsin(rng.uniform(-1, 1))), rng.uniform(-90, 90)
    c = proj(lat, lon)[2]
    if c < 0.2:
        continue
    gran.append(spot(lat, lon, rng.uniform(8, 16), "#fff4c2", rng.uniform(0.22, 0.4) * min(1, c * 1.6)))
    n += 1
# a second, finer and fainter layer
fine = []
for _ in range(120):
    lat, lon = np.degrees(np.arcsin(rng.uniform(-1, 1))), rng.uniform(-90, 90)
    c = proj(lat, lon)[2]
    fine.append(spot(lat, lon, rng.uniform(3, 7), "#fff4c2", rng.uniform(0.16, 0.3) * min(1, c * 1.6)))

# ---------- sunspot pairs in the active belts, with faculae around them ----------
PAIRS = [  # (lat, lon of the leading spot, spacing in lon, leading radius)
    (17, -34, 10, 20),
    (-13, 6, 12, 24),
    (24, 38, 9, 16),
]
fac, pen, umb, ring = [], [], [], []
for lat, lon, dl, r0 in PAIRS:
    members = [(lat, lon, r0), (lat + 1.5 * np.sign(lat), lon - dl, r0 * 0.72)]
    # little satellite spots trailing the pair
    for k in range(3):
        members.append((lat + rng.uniform(-2.5, 2.5), lon - dl * rng.uniform(0.3, 0.8), r0 * rng.uniform(0.18, 0.3)))
    for la, lo, r in members:
        for _ in range(3):                                   # faculae: bright patches around the group
            fac.append(spot(la + rng.uniform(-4, 4), lo + rng.uniform(-5, 5), r * rng.uniform(1.4, 2.0), "#fff4c2", rng.uniform(0.2, 0.3)))
        pen.append(spot(la, lo, r, "url(#penumbra)"))
        ring.append(spot(la, lo, r * 1.08, "none", 0.55, 'stroke="#ffd28a" stroke-width="1.6"'))
        if r > 6:
            umb.append(spot(la + 0.3, lo + 0.4, r * 0.48, "url(#umbra)"))

# ---------- coronal streamers: soft tapered paths out of the limb ----------
streams = []
for k in range(12):
    a = np.radians(k * 30 + rng.uniform(-10, 10))
    ln = R * rng.uniform(0.25, 0.45)
    w = rng.uniform(0.12, 0.2)
    r_in = R * 0.97
    p0 = (CX + r_in * np.cos(a - w), CY + r_in * np.sin(a - w))
    p1 = (CX + r_in * np.cos(a + w), CY + r_in * np.sin(a + w))
    tip = (CX + (R + ln) * np.cos(a), CY + (R + ln) * np.sin(a))
    c0 = (CX + (R + ln * 0.45) * np.cos(a - w * 0.7), CY + (R + ln * 0.45) * np.sin(a - w * 0.7))
    c1 = (CX + (R + ln * 0.45) * np.cos(a + w * 0.7), CY + (R + ln * 0.45) * np.sin(a + w * 0.7))
    streams.append(f'<path d="M{p0[0]:.1f},{p0[1]:.1f} Q{c0[0]:.1f},{c0[1]:.1f} {tip[0]:.1f},{tip[1]:.1f} '
                   f'Q{c1[0]:.1f},{c1[1]:.1f} {p1[0]:.1f},{p1[1]:.1f}Z" fill="#ffc23d" opacity="0.15"/>')

# ---------- one prominence: a glowing loop standing on the limb (upper right, away from the light's highlight) ----------
pa0, pa1 = np.radians(-40), np.radians(-22)
pm = (pa0 + pa1) / 2


def limb_pt(a, r=R * 0.995):
    return (CX + r * np.cos(a), CY + r * np.sin(a))


def ctrl(k):
    return (CX + R * k * np.cos(pm), CY + R * k * np.sin(pm))


# a filled arch of plasma: outer curve out, inner curve back, feet on the limb
o0, o1, i0, i1 = limb_pt(pa0 - 0.035), limb_pt(pa1 + 0.035), limb_pt(pa0 + 0.03), limb_pt(pa1 - 0.03)
co, ci = ctrl(1.38), ctrl(1.22)
arch = (f"M{o0[0]:.1f},{o0[1]:.1f} Q{co[0]:.1f},{co[1]:.1f} {o1[0]:.1f},{o1[1]:.1f} "
        f"L{i1[0]:.1f},{i1[1]:.1f} Q{ci[0]:.1f},{ci[1]:.1f} {i0[0]:.1f},{i0[1]:.1f}Z")
q0, q1 = limb_pt(pa0), limb_pt(pa1)
cm = ctrl(1.3)
core = f"M{q0[0]:.1f},{q0[1]:.1f} Q{cm[0]:.1f},{cm[1]:.1f} {q1[0]:.1f},{q1[1]:.1f}"
prominence = (f'<path d="{arch}" fill="#ff7a1a" opacity="0.55" transform="translate(0,0)" filter="url(#blur10)"/>'
              f'<path d="{arch}" fill="url(#plasma)" opacity="0.95"/>'
              f'<path d="{core}" fill="none" stroke="#fff4c2" stroke-width="3" stroke-linecap="round" opacity="0.85" filter="url(#blur2)"/>')

# ---------- stars (outside the glow) ----------
stars = []
while len(stars) < 160:
    sx, sy = rng.uniform(0, S), rng.uniform(0, S)
    if (sx - CX) ** 2 + (sy - CY) ** 2 < (GLOW * 1.02) ** 2:
        continue
    r = rng.choice([0.6, 0.8, 1.0, 1.4], p=[0.45, 0.3, 0.17, 0.08])
    stars.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="{r}" opacity="{rng.uniform(0.35, 0.95):.2f}"/>')

f = R / GLOW
svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {S} {S}" width="{S}" height="{S}" shape-rendering="geometricPrecision">
  <title>The Sun</title>
  <defs>
    <radialGradient id="space" cx="50%" cy="50%" r="75%">
      <stop offset="0" stop-color="#0b1a33"/><stop offset="0.55" stop-color="#060d1f"/><stop offset="1" stop-color="#02040b"/>
    </radialGradient>
    <radialGradient id="glow" gradientUnits="userSpaceOnUse" cx="{CX}" cy="{CY}" r="{GLOW:.1f}">
      <stop offset="{f * 0.96:.4f}" stop-color="#ffc23d" stop-opacity="1"/>
      <stop offset="{f:.4f}" stop-color="#ffc23d" stop-opacity="0.9"/>
      <stop offset="{f + 0.10 * (1 - f):.4f}" stop-color="#ffb347" stop-opacity="0.5"/>
      <stop offset="{f + 0.28 * (1 - f):.4f}" stop-color="#ffb347" stop-opacity="0.23"/>
      <stop offset="{f + 0.55 * (1 - f):.4f}" stop-color="#ff7a1a" stop-opacity="0.08"/>
      <stop offset="1" stop-color="#ff7a1a" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="body" gradientUnits="userSpaceOnUse" cx="{CX}" cy="{CY}" r="{R}">
      <stop offset="0" stop-color="#fff4c2"/><stop offset="0.55" stop-color="#ffc23d"/><stop offset="1" stop-color="#ff7a1a"/>
    </radialGradient>
    <radialGradient id="limb" gradientUnits="userSpaceOnUse" cx="{CX}" cy="{CY}" r="{R}">
      <stop offset="0.7" stop-color="#ff7a1a" stop-opacity="0"/><stop offset="1" stop-color="#ff7a1a" stop-opacity="0.45"/>
    </radialGradient>
    <radialGradient id="plasma" gradientUnits="userSpaceOnUse" cx="{CX}" cy="{CY}" r="{R * 1.36:.1f}">
      <stop offset="0.72" stop-color="#ffc23d"/><stop offset="0.86" stop-color="#ff9a3c"/><stop offset="1" stop-color="#ff7a1a"/>
    </radialGradient>
    <radialGradient id="penumbra" cx="45%" cy="40%" r="60%">
      <stop offset="0" stop-color="#c2410c"/><stop offset="0.7" stop-color="#d9531a"/><stop offset="1" stop-color="#e8722a"/>
    </radialGradient>
    <radialGradient id="umbra" cx="45%" cy="40%" r="60%">
      <stop offset="0" stop-color="#5a1a06"/><stop offset="1" stop-color="#8a2e0e"/>
    </radialGradient>
    <filter id="blur2" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="2"/></filter>
    <filter id="blur4" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="4"/></filter>
    <filter id="blur24" x="-80%" y="-80%" width="260%" height="260%"><feGaussianBlur stdDeviation="24"/></filter>
    <filter id="blur3" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="3"/></filter>
    <filter id="blur6" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="6"/></filter>
    <filter id="blur10" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="10"/></filter>
    <clipPath id="disk"><circle cx="{CX}" cy="{CY}" r="{R}"/></clipPath>
  </defs>
  <g data-part="background">
    <g data-part="space"><rect width="{S}" height="{S}" fill="url(#space)"/></g>
    <g data-part="stars" fill="#e8f4ff">{"".join(stars)}</g>
  </g>
  {begin("glow", (CX, CY))}<circle cx="{CX}" cy="{CY}" r="{GLOW:.1f}" fill="url(#glow)"/>{END}
  {begin("corona", (CX, CY))}<g filter="url(#blur24)">{"".join(streams)}</g>{END}
  {begin("prominence", limb_pt(pm))}{prominence}{END}
  {begin("globe", (CX, CY))}
  <g clip-path="url(#disk)">
    {begin("surface", (CX, CY))}
    <circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#body)"/>
    <g data-part="granulation" filter="url(#blur4)">{"".join(gran)}</g>
    <g data-part="fine-granulation" filter="url(#blur2)">{"".join(fine)}</g>
    {begin("sunspots")}
    <g filter="url(#blur6)">{"".join(fac)}</g>
    <g filter="url(#blur2)">{"".join(pen)}</g>
    <g>{"".join(ring)}</g>
    <g filter="url(#blur2)">{"".join(umb)}</g>
    {END}
    {END}
    <g data-part="rim"><circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#limb)"/></g>
  </g>
  <g data-part="outline"><circle cx="{CX}" cy="{CY}" r="{R - 0.5}" fill="none" stroke="#ffb347" stroke-opacity="0.5" stroke-width="1.5"/></g>
  {END}
</svg>
'''
save("Sun.svg", svg)
