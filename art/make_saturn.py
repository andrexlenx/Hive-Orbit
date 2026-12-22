"""Orbit style: Saturn. Soft golden bands, the north polar hexagon, 10 % oblate; rings C, B, Cassini division, A with
the Encke gap and the thin F ring, tilted 26 deg; back half behind the body, front half over it; the planet's
shadow on the rings and the rings' shadow on the planet."""
import numpy as np
from orbit_body import Body
from orbit_parts import save, wrap

TILT = 26.0                                    # we look down on the north face of the rings
R = 250                                        # smaller body so the rings fit the 1200 canvas
b = Body(lat0=TILT, lon0=0, R=R, seed=51)
CX, CY = b.CX, b.CY
SQ = 0.902                                     # oblateness
lat, lon = b.lat, b.lon
k = np.sin(np.radians(TILT))                   # ring ellipse: ry = rx * k

# ---------- bands: low contrast ----------
le = lat + 0.5 * np.sin(np.radians(lon * 7)) + 0.3 * b.noise(14, 1)
BANDS = [  # (north, south, colour, opacity)
    (90, 70, "url(#polar)", 0.95), (62, 55, "#d9bf8a", 0.6), (46, 38, "#d2b27a", 0.55),
    (30, 20, "#c9a66c", 0.6), (-8, -20, "#ceac74", 0.45), (-32, -42, "#d6bb88", 0.4),
]
bands = []
for n_, s_, fill, op in BANDS:
    d = b.path((le < n_) & (le > s_), sigma=2.5)
    bands.append(f'<path d="{d}" fill="{fill}" opacity="{op}" filter="url(#b2)"/>')
# the north polar hexagon
hexa = [b.proj(76.5, lo) for lo in np.arange(15, 375, 60)]
hex_d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y, _ in hexa) + "Z"


# ---------- rings ----------
def ell(r):
    rx, ry = r * R, r * R * k
    return f"M{CX - rx:.1f},{CY:.1f} A{rx:.1f},{ry:.1f} 0 1 0 {CX + rx:.1f},{CY:.1f} A{rx:.1f},{ry:.1f} 0 1 0 {CX - rx:.1f},{CY:.1f}Z"


def annulus(r0, r1):
    return ell(r1) + " " + ell(r0)


RINGS = [  # (inner, outer, fill, opacity)
    (1.24, 1.53, "url(#ringC)", 0.32),
    (1.53, 1.95, "url(#ringB)", 0.92),
    (2.03, 2.20, "url(#ringA)", 0.8),
    (2.215, 2.27, "url(#ringA)", 0.75),
]
ring_g = "".join(f'<path d="{annulus(a, c)}" fill-rule="evenodd" fill="{f}" opacity="{o}"/>' for a, c, f, o in RINGS)
ring_g += f'<path d="{ell(2.33)}" fill="none" stroke="#e8dcc4" stroke-opacity="0.55" stroke-width="1.3"/>'      # F ring
for r in (1.62, 1.72, 1.84, 2.09, 2.14):                                                                       # ringlets
    ring_g += f'<path d="{ell(r)}" fill="none" stroke="#fff6e2" stroke-opacity="0.18" stroke-width="1.2"/>'
# the planet's shadow on the far side of the rings (away from the upper-left light)
shadow = (f'<g mask="url(#ringMask)"><ellipse cx="{CX + R * 0.32:.1f}" cy="{CY - R * 0.1:.1f}" rx="{R * 0.98:.1f}" ry="{R * 0.86:.1f}" '
          f'fill="#000814" opacity="0.6" filter="url(#b2)"/></g>')
# the rings' shadow on the planet: a thin dark arc just above where the front rings cross it
rs_rx, rs_ry = 1.5 * R, 1.5 * R * k
ring_shadow = (f'<path d="M{CX - rs_rx:.1f},{CY - R * 0.1:.1f} A{rs_rx:.1f},{rs_ry:.1f} 0 0 0 {CX + rs_rx:.1f},{CY - R * 0.1:.1f}" '
               f'fill="none" stroke="#3a2a14" stroke-opacity="0.35" stroke-width="7" filter="url(#b2)"/>')

# stars: keep them off the planet and the rings
stars = []
while len(stars) < 150:
    sx, sy = b.rng.uniform(0, b.S, 2)
    if ((sx - CX) / (2.45 * R)) ** 2 + ((sy - CY) / (2.45 * R * k + R * 0.5)) ** 2 < 1 or (sx - CX) ** 2 + (sy - CY) ** 2 < (1.45 * R) ** 2:
        continue
    r = b.rng.choice([0.6, 0.8, 1.0, 1.4], p=[0.45, 0.3, 0.17, 0.08])
    stars.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="{r}" opacity="{b.rng.uniform(0.35, 0.95):.2f}"/>')
stars_svg = f'<g fill="#e8f4ff">{"".join(stars)}</g>'

defs = (b.overlays_defs("#fff3dc", rim_mid=0.16, rim_edge=0.45)
        + b.glow(["#fff6e4", "#f6e6c8", "#e8d0a8", "#c8ac84", "#a08868", "#7a6650"], mult=0.5)
        + b.base(["#fbedc8", "#ecd39c", "#c9a668", "#7c6038"]) + f'''
    <linearGradient id="polar" x1="0" y1="0" x2="0.35" y2="1">
      <stop offset="0" stop-color="#c8c6a6"/><stop offset="1" stop-color="#8f9478"/>
    </linearGradient>
    <linearGradient id="ringB" gradientUnits="userSpaceOnUse" x1="{CX - 2 * R}" y1="0" x2="{CX + 2 * R}" y2="0">
      <stop offset="0" stop-color="#fff4dc"/><stop offset="0.5" stop-color="#e8d3a8"/><stop offset="1" stop-color="#b89a6a"/>
    </linearGradient>
    <linearGradient id="ringA" gradientUnits="userSpaceOnUse" x1="{CX - 2.3 * R}" y1="0" x2="{CX + 2.3 * R}" y2="0">
      <stop offset="0" stop-color="#efe2c6"/><stop offset="0.5" stop-color="#d4be94"/><stop offset="1" stop-color="#a08660"/>
    </linearGradient>
    <linearGradient id="ringC" gradientUnits="userSpaceOnUse" x1="{CX - 1.5 * R}" y1="0" x2="{CX + 1.5 * R}" y2="0">
      <stop offset="0" stop-color="#c8b898"/><stop offset="1" stop-color="#8a7a60"/>
    </linearGradient>
    <clipPath id="backHalf"><rect x="0" y="0" width="{b.S}" height="{CY}"/></clipPath>
    <clipPath id="frontHalf"><rect x="0" y="{CY}" width="{b.S}" height="{CY}"/></clipPath>
    <mask id="ringMask" maskUnits="userSpaceOnUse" x="0" y="0" width="{b.S}" height="{b.S}"><path fill-rule="evenodd" fill="#ffffff" d="{annulus(1.24, 2.35)}"/></mask>''')

behind = f'<g data-part="rings-back" clip-path="url(#backHalf)">{ring_g}{wrap("rings-shadow", shadow)}</g>'
front = f'<g data-part="rings-front" clip-path="url(#frontHalf)">{ring_g}</g>'
body = f'''<circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#base)"/>
      {wrap("bands", "".join(bands))}
      <g data-part="polar-hexagon"><path d="{hex_d}" fill="#a9ad90" fill-opacity="0.35" stroke="#7c7f66" stroke-opacity="0.5" stroke-width="1.6" stroke-linejoin="round" filter="url(#b1)"/></g>'''
# the ring shadow sits on the planet, under the oblate transform like the body
body += ring_shadow

svg = b.svg("Saturn", defs, 1.32, behind, body, front, "#fff3dc", squash=SQ, stars=stars_svg)
save("Saturn.svg", svg)
