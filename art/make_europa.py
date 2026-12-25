"""Orbit style: Europa. A smooth shell of ice, blue in the north and south, stained with rust where it broke:
long double ridges, arcs like waves, patches of chaos, and very few craters. Pwyll is the bright one."""
import numpy as np
from orbit_body import Body
from orbit_moons import ahead, crater, gradient, rays, rim_gradient
from orbit_parts import begin, save, wrap, END

b = Body(lat0=2, lon0=82, seed=62)
R, CX, CY = b.R, b.CX, b.CY
rough = b.noise(6, 1)

# ---------- plains ----------
blue = b.path((np.abs(b.lat) / 50 + 0.35 * b.noise(30, 2) + 0.05 * rough) > 0.95, sigma=3, min_len=30)
# mottled ground, darkest where the plasma of Jupiter hits the ice from behind (270 W)
stain = 0.9 * b.bump(-4, 78, 24, 42) + 0.38 * b.noise(17, 3) + 0.16 * rough
mottled = b.path(stain > 0.78, sigma=1.6, min_len=20)
mottled_core = b.path(stain > 1.12, sigma=1.6, min_len=16)

# ---------- chaos: rust-coloured ground with broken rafts of ice ----------
CHAOS = [(9.5, 87, 6.0), (-31, 100, 5.0), (24, 57, 4.2), (-14, 42, 5.0), (-47, 58, 5.0), (43, 92, 4.0), (2, 122, 5.5)]
chaos = np.zeros_like(b.inside)
for la, lo, r in CHAOS:
    chaos |= (((b.lat - la) / r) ** 2 + ((b.lon - lo) * np.cos(np.radians(la)) / (1.25 * r)) ** 2) ** 0.5 + 0.16 * rough + 0.12 * b.noise(13, 4) < 1
chaos_d = b.path(chaos, sigma=1.4)
rafts = b.path(chaos & (b.noise(4.5, 5) > 0.75), sigma=0.8, tol=1.0, min_len=8)


# ---------- lines ----------
def line(la, lo, bearing, length, width, sag=0.0, rust="#8a4a2c"):
    """A ridge through a place: a stain, two dark edges and a bright middle. `sag` bends it."""
    s = np.linspace(-length / 2, length / 2, 40)
    lat, lon = ahead(la, lo, bearing, s)
    wander = sag * (1 - (2 * s / length) ** 2) + 0.5 * np.sin(s / 6 + lo)
    d = b.line_d(lat + wander * np.sin(np.radians(bearing)), lon - wander * np.cos(np.radians(bearing)) / np.maximum(np.cos(np.radians(lat)), 0.3))
    if d is None:
        return ""
    middle = f'<path d="{d}" stroke="#f6e7d2" stroke-width="{0.3 * width:.1f}" opacity="0.75"/>' if width > 3 else ""
    return (f'<path d="{d}" stroke="#b5714a" stroke-width="{2.6 * width:.1f}" opacity="0.22" filter="url(#b2)"/>'
            f'<path d="{d}" stroke="{rust}" stroke-width="{width:.1f}" opacity="0.72"/>{middle}')


# the long ones: latitude and longitude of a point, bearing, length, width, bend
MAJOR = [(38, 110, 128, 180, 5.6, 6), (28, 70, 62, 180, 6.0, -7), (14, 95, 118, 180, 5.2, 5), (-12, 70, 72, 180, 4.8, 8),
         (-28, 85, 108, 180, 5.6, -6), (5, 60, 24, 180, 4.8, 5), (10, 108, 158, 180, 4.4, -5), (-5, 38, 150, 180, 4.2, 4)]
major = "".join(line(*m) for m in MAJOR)
minor = "".join(line(b.rng.uniform(-60, 65), b.rng.uniform(15, 150), b.rng.uniform(20, 160), b.rng.uniform(25, 80), b.rng.uniform(1.0, 2.4),
                     b.rng.uniform(-5, 5), "#a86f50") for _ in range(32))
cracks = "".join(f'<path d="{d}"/>' for d in (
    b.line_d(*ahead(b.rng.uniform(-70, 70), b.rng.uniform(5, 160), b.rng.uniform(0, 180), np.linspace(0, b.rng.uniform(12, 45), 12))) for _ in range(60)) if d)

# arcs like waves, one for each day of Europa
cycloids = []
for la, lo, bearing, n, size in [(-54, 78, 88, 9, 9.0), (58, 88, 96, 8, 8.0)]:
    t = np.linspace(0, n, 12 * n + 1)
    lat, lon = ahead(la, lo, bearing, (t - n / 2) * size)
    d = b.line_d(lat + 0.36 * size * np.abs(np.sin(np.pi * t)), lon)
    cycloids.append(f'<path d="{d}" stroke="#b5714a" stroke-width="7" opacity="0.2" filter="url(#b2)"/><path d="{d}" stroke="#93543a" stroke-width="2.2" opacity="0.75"/>')

# ---------- craters ----------
PWYLL, CALLANISH = (-25.2, 89), (-16.7, 25.5)
pwyll = rays(b, *PWYLL, 26, 1.5, (9, 30), (2.5, 7), (0.2, 0.5))
rings = "".join(f'<path d="{b.circle_d(*CALLANISH, r)}" fill="none" stroke="#8a4a2c" stroke-width="2" opacity="{o}"/>' for r, o in ((2.6, 0.7), (3.9, 0.5), (5.2, 0.32)))
craters = rings + "".join(crater(b, *c) for c in [(3, 120.5, 1.2), (52, 48, 1.1), (-52, 112, 1.0), (33, 36, 0.8), (-8, 104, 0.7), (18, 76, 0.7), (-38, 70, 0.8)])

defs = (b.overlays_defs("#eaf6ff", rim_mid=0.18, rim_edge=0.5)
        + b.glow(["#f8fcff", "#dceefc", "#b9d6f0", "#8fb3d8", "#6a8cb4", "#465f82"], mult=0.8)
        + b.base(["#fdf9f0", "#ecdfcb", "#bfae99", "#7f7468"])
        + gradient("blue", "#eef8ff", "#bcd6ea", "#8aa9c4") + gradient("mottled", "#cf9a72", "#b27a55", "#83553c")
        + gradient("chaos", "#b06a42", "#94522f", "#6b3a24") + gradient("craterFloor", "#b9a999", "#ece6dc", "#ffffff") + rim_gradient("#4a3a30"))

body = f'''<circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#base)"/>
      {begin("plains")}<path d="{blue}" fill="url(#blue)" opacity="0.6" filter="url(#b8)"/>
      <path d="{mottled}" fill="url(#mottled)" opacity="0.34" filter="url(#b2)"/>
      <path d="{mottled_core}" fill="url(#mottled)" opacity="0.4" filter="url(#b1)"/>{END}
      <g data-part="cracks" fill="none" stroke="#a5745a" stroke-width="0.9" stroke-linecap="round">{cracks}</g>
      <g data-part="lines" fill="none" stroke-linecap="round">{minor}{"".join(cycloids)}</g>
      {begin("chaos")}<path d="{chaos_d}" fill="none" stroke="#b5714a" stroke-opacity="0.35" stroke-width="8" filter="url(#b2)"/>
      <path d="{chaos_d}" fill="url(#chaos)" opacity="0.6"/><path d="{rafts}" fill="#f0dfc8" opacity="0.6"/>{END}
      <g data-part="ridges" fill="none" stroke-linecap="round">{major}</g>
      <g data-part="rays" fill="none" stroke="#ffffff" stroke-linecap="round" filter="url(#b2)">{pwyll}</g>
      {begin("craters")}{craters}<path d="{b.circle_d(*PWYLL, 3.2)}" fill="#ffffff" opacity="0.6" filter="url(#b2)"/>{crater(b, *PWYLL, 1.5)}{END}'''

save("Europa.svg", b.svg("Europa", defs, 1.32, "", body, "", "#eaf6ff"))
