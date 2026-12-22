"""Orbit style: Uranus. Tipped on its side: the north pole faces us and the Sun, so the faint bands circle it.
Pale cyan, almost featureless, a bright polar hood, a cyan glow like Earth's."""
import numpy as np
from orbit_body import Body
from orbit_parts import END, begin, save

b = Body(lat0=58, lon0=0, seed=61)
R, CX, CY = b.R, b.CX, b.CY
lat = b.lat + 0.6 * b.noise(20, 1)

hood = lat > 62                                   # the bright north polar hood
collar = (lat > 50) & (lat < 58)                  # a slightly darker collar around it
band1 = (lat > 22) & (lat < 34)                   # faint mid-latitude bands
band2 = (lat > -2) & (lat < 8)
clouds = []
for la, lo, ln in ((40, -40, 14), (36, 30, 10), (46, 70, 8)):  # a few small bright methane clouds
    d = b.line_d(np.full(20, la) + np.linspace(-0.6, 0.6, 20), lo + np.linspace(-ln / 2, ln / 2, 20))
    if d:
        clouds.append(f'<path d="{d}" stroke="#ffffff" stroke-width="5" opacity="0.5"/>')

defs = (b.overlays_defs("#c9fbff", highlight=0.24, rim_mid=0.2, rim_edge=0.55)
        + b.glow(["#b8fbff", "#7ff0ff", "#40d6ea", "#14b4cc", "#0a90a8", "#0e6f80"], mult=0.9)
        + b.base(["#e4fdff", "#aaf0f6", "#66d0de", "#2a8ea4"]))

body = f'''<circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#base)"/>
      {begin("bands")}<path d="{b.path(band2, sigma=4)}" fill="#a8e2e8" opacity="0.35" filter="url(#b16)"/>
      <path d="{b.path(band1, sigma=4)}" fill="#5cbccc" opacity="0.45" filter="url(#b16)"/>
      <path d="{b.path(collar, sigma=4)}" fill="#5cbccc" opacity="0.4" filter="url(#b16)"/>
      <path d="{b.path(hood, sigma=4)}" fill="#f4ffff" opacity="0.3" filter="url(#b16)"/>{END}
      <g data-part="clouds" fill="none" stroke-linecap="round" filter="url(#b4)">{"".join(clouds)}</g>'''

save("Uranus.svg", b.svg("Uranus", defs, 1.32, "", body, "", "#c9fbff"))
