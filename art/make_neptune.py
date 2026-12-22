"""Orbit style: Neptune. Deep blue with soft bands, the Great Dark Spot with its white companion clouds,
the 'Scooter', a second small dark spot, bright cirrus streaks, a deep-blue glow."""
import numpy as np
from orbit_body import Body
from orbit_parts import END, begin, save, wrap

b = Body(lat0=-18, lon0=0, seed=71)              # the southern hemisphere, where the dark spots were seen
R, CX, CY = b.R, b.CX, b.CY
lat, lon = b.lat, b.lon
le = lat + 0.5 * np.sin(np.radians(lon * 5)) + 0.5 * b.noise(18, 1)

dark_band = (le < -48) & (le > -62)               # the dark south polar band
light_eq = (le < 12) & (le > -12)
mid_band = (le < 40) & (le > 25)
pole = le < -70

# Great Dark Spot, with white companion clouds along its southern edge
GDS = (-22, -8)
gds_halo = b.circle_d(GDS[0], GDS[1], 7.0, 64, stretch=1.9)
gds = b.circle_d(GDS[0], GDS[1], 5.6, 64, stretch=1.9)
gds_core = b.circle_d(GDS[0] + 0.5, GDS[1] + 1.0, 3.0, 48, stretch=1.9)
comp = []
for la, lo, ln in ((-29, -6, 16), (-30.5, 8, 8), (-15.5, -18, 9)):
    d = b.line_d(la + 0.8 * np.sin(np.linspace(0, np.pi, 24)), lo + np.linspace(-ln / 2, ln / 2, 24))
    if d:
        comp.append(f'<path d="{d}" stroke="#ffffff" stroke-width="7" opacity="0.8"/>')
# the Scooter and the second dark spot (D2) with a bright core
scooter = b.circle_d(-42, 20, 2.4, 32, stretch=1.6)
d2 = b.circle_d(-55, -30, 3.2, 40, stretch=1.7)
d2_core = b.circle_d(-55, -30, 1.1, 24, stretch=1.7)
# high cirrus streaks
cirrus = []
for la, lo, ln in ((27, -30, 30), (31, 25, 22), (22, 55, 14), (-38, -45, 18), (12, -60, 12)):
    d = b.line_d(np.full(30, la) + 0.5 * np.sin(np.linspace(0, 3, 30)), lo + np.linspace(-ln / 2, ln / 2, 30))
    if d:
        cirrus.append(f'<path d="{d}" stroke="#ffffff" stroke-width="{b.rng.uniform(7, 10):.1f}" opacity="{b.rng.uniform(0.4, 0.6):.2f}"/>')

defs = (b.overlays_defs("#a8d0ff", rim_mid=0.2, rim_edge=0.55)
        + b.glow(["#b8dcff", "#7fb4ff", "#4f8cf0", "#2f66d0", "#1f48a8", "#142f70"], mult=0.95)
        + b.base(["#8ec0ff", "#4f8ff0", "#2456c4", "#0c2466"]) + '''
    <linearGradient id="spot" x1="0.15" y1="0.1" x2="0.85" y2="0.9">
      <stop offset="0" stop-color="#16307a"/><stop offset="1" stop-color="#0c1d52"/>
    </linearGradient>''')

body = f'''<circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#base)"/>
      {begin("bands")}<path d="{b.path(light_eq, sigma=4)}" fill="#7fb0ff" opacity="0.35" filter="url(#b16)"/>
      <path d="{b.path(mid_band, sigma=4)}" fill="#2a5cc8" opacity="0.35" filter="url(#b16)"/>
      <path d="{b.path(dark_band, sigma=4)}" fill="#163a94" opacity="0.6" filter="url(#b8)"/>
      <path d="{b.path(pole, sigma=4)}" fill="#3a6ad8" opacity="0.4" filter="url(#b16)"/>{END}
      {begin("great-dark-spot", b.proj(*GDS)[:2])}<path d="{gds_halo}" fill="#2a5cc8" opacity="0.6" filter="url(#b4)"/>
      <path d="{gds}" fill="url(#spot)" opacity="0.92" filter="url(#b1)"/>
      <path d="{gds_core}" fill="#0a1640" opacity="0.5" filter="url(#b2)"/>{END}
      {begin("small-dark-spot", b.proj(-55, -30)[:2])}<path d="{d2}" fill="url(#spot)" opacity="0.85" filter="url(#b1)"/>
      <path d="{d2_core}" fill="#e8f4ff" opacity="0.8" filter="url(#b1)"/>{END}
      {wrap("scooter", f'<path d="{scooter}" fill="#ffffff" opacity="0.75" filter="url(#b2)"/>')}
      <g data-part="clouds" fill="none" stroke-linecap="round" filter="url(#b2)">{"".join(comp)}</g>
      <g data-part="cirrus" fill="none" stroke-linecap="round" filter="url(#b4)">{"".join(cirrus)}</g>'''

save("Neptune.svg", b.svg("Neptune", defs, 1.32, "", body, "", "#a8d0ff"))
