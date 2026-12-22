"""Orbit style: Venus. A world wrapped in cloud: cream-yellow, soft sweeping chevron bands (the dark 'Y'),
bright polar collars, and a thick warm glow."""
import numpy as np
from orbit_body import Body
from orbit_parts import save

b = Body(lat0=0, lon0=0, seed=31)
R, CX, CY = b.R, b.CX, b.CY
lat, lon = b.lat, b.lon

# the clouds race faster at the equator, so cloud bands bend into chevrons opening to the west (the dark 'Y')
def chevron(u0, span=55):
    la = np.linspace(-span, span, 60)
    lo = u0 - 34 * np.abs(np.sin(np.radians(la))) ** 1.4 + 6 * np.sin(np.radians(la) * 2 + u0)
    return b.line_d(la, lo)


streaks = []
for k, u0 in enumerate(np.arange(-75, 100, 24)):
    d = chevron(u0 + b.rng.uniform(-4, 4), b.rng.uniform(40, 58))
    if d is None:
        continue
    col, op = (("#b8894a", b.rng.uniform(0.16, 0.26)) if k % 2 == 0 else ("#fffaf0", b.rng.uniform(0.22, 0.34)))
    streaks.append(f'<path d="{d}" stroke="{col}" stroke-width="{b.rng.uniform(34, 56):.0f}" opacity="{op:.2f}"/>')
collars = []
for la in (62, -62):
    d = b.line_d(np.full(90, la), np.linspace(-90, 90, 90))
    if d:
        collars.append(f'<path d="{d}" stroke="#fffaf0" stroke-width="18" opacity="0.4"/>')

defs = (b.overlays_defs("#fff4d6", highlight=0.32, rim_mid=0.25, rim_edge=0.6)
        + b.glow(["#fffbe8", "#fff0c2", "#f6dd9a", "#e6c070", "#c9a050", "#a07a3a"], mult=1.0)
        + b.base(["#fff6dc", "#f6e2b0", "#ddb879", "#94703e"]))

body = f'''<circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#base)"/>
      <g data-part="clouds" fill="none" stroke-linecap="round" filter="url(#b16)">{"".join(streaks)}{"".join(collars)}</g>'''

save("Venus.svg", b.svg("Venus", defs, 1.32, "", body, "", "#fff4d6"))
