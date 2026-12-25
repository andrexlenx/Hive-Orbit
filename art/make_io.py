"""Orbit style: Io. Yellow sulphur plains, white frost along the equator, rust-coloured poles, dark volcanic
hollows with lava that glows, the red ring of Pele, the horseshoe of Loki and two plumes on the edge."""
import numpy as np
from orbit_body import Body
from orbit_moons import distance, gradient, scatter
from orbit_parts import begin, save, wrap, END

b = Body(lat0=0, lon0=75, seed=51)
R, CX, CY = b.R, b.CX, b.CY
rough = b.noise(9, 1)

# ---------- plains ----------
polar = np.abs(b.lat + 3 * b.noise(20, 2) + 1.5 * rough)
poles = b.path(polar > 47, sigma=2)
caps = b.path(polar > 64, sigma=2)
frost_field = 1.15 * np.exp(-(b.lat / 26) ** 2) + 0.4 * b.noise(24, 3) * (np.abs(b.lat) < 45) + 0.1 * rough
frost = b.path(frost_field > 1.2, sigma=2, min_len=24)
frost_core = b.path(frost_field > 1.55, sigma=2, min_len=24)
ochre = b.path((b.noise(26, 4) + 0.2 * rough > 1.05) & (np.abs(b.lat) < 50), sigma=2, min_len=24)

# ---------- volcanoes ----------
PELE, LOKI = (-18.7, 104.7), (13.0, 51.2)
d = distance(b, *PELE) + 0.35 * rough + 0.9 * b.noise(22, 5)
pele_ring = b.path((d > 13) & (d < 19.5), sigma=2)
pele_inner = b.path(d < 13, sigma=2)
pele_vent = b.path(distance(b, *PELE) + 0.5 * rough < 3.6, sigma=1.5)
# Prometheus and its sisters: a small dark vent in a ring of white frost
FROSTED = [(-22, 62, 6.2), (24, 86, 5.0), (-1.5, 128, 6.5)]
halos = "".join(f'<path d="{b.circle_d(la, lo, r)}" fill="none" stroke="#fffdf0" stroke-width="13" opacity="0.6" filter="url(#b4)"/>'
                for la, lo, r in FROSTED)

d = distance(b, *LOKI)
north, east = b.lat - LOKI[0], (b.lon - LOKI[1]) * np.cos(np.radians(LOKI[0]))
loki = b.path((d < 5.4) & (d > 2.3) & ~((np.abs(north + 0.4 * east) < 0.5) & (east > 0)), sigma=1.2)
loki_island = b.circle_d(*LOKI, 2.1)

# the hollows of the volcanoes: name, latitude, longitude, radius, how much wider than tall
NAMED = [("Ra", -8.6, 35, 2.3, 1.3), ("Babbar", -39.8, 88, 3.4, 1.3), ("Ulgen", -40.4, 72, 2.2, 1.2), ("Svarog", -48.3, 93, 3.0, 1.5),
         ("Daedalus", 19.3, 86, 2.0, 1.3), ("Amaterasu", 38.1, 53, 3.0, 1.3), ("Dazhbog", 55.1, 59, 3.3, 1.4), ("Fuchi", 28.4, 32, 1.8, 1.2),
         ("Aten", -47.9, 49, 2.2, 1.4), ("Reiden", -13.4, 124, 2.0, 1.3), ("Hephaestus", 2.0, 70, 1.7, 1.3), ("Isum", 30.0, 151, 2.4, 1.2),
         ("Mazda", -8.6, 47, 1.7, 2.0), ("Heno", -57.1, 48, 2.4, 1.3), ("Viracocha", -61.2, 80, 2.4, 1.5), ("Zal", 40.3, 103, 1.9, 1.9)]
places = [(la, lo, r, s) for _, la, lo, r, s in NAMED] + [(la, lo, 1.3, 1.3) for la, lo, _ in FROSTED]
taken = [(la, lo, 1.4 * r) for la, lo, r, _ in places] + [(*PELE, 19), (*LOKI, 7)]
places += [(la, lo, r, b.rng.uniform(1, 1.7)) for la, lo, r in scatter(b, 48, lambda: np.clip(0.5 + 0.35 * b.rng.pareto(2.2), 0.5, 1.7), taken, 1.3)]
hollows, lava = [], []
for k, (la, lo, r, wide) in enumerate(places):
    edge, floor = b.circle_d(la, lo, r * 1.35, 28, wide, 0), b.circle_d(la, lo, r, 28, wide)
    if not (edge and floor):
        continue
    hollows.append(f'<path d="{edge}" fill="#b5622a" opacity="0.4" filter="url(#b1)"/><path d="{floor}" fill="url(#hollow)" stroke="#fff3b8" stroke-opacity="0.35" stroke-width="0.8"/>')
    if r > 1.6 and k % 2 == 0:
        lava.append(f'<path d="{b.circle_d(la - 0.42 * r, lo - 0.35 * r, r * 0.42, 20, 1.7 * wide)}" fill="url(#lava)"/>')
# lava that ran out of some of them
flows = []
for la, lo, bearing, length in [(-8.6, 35, 1.2, 9), (28.4, 32, 2.0, 7), (38.1, 53, 1.0, 9), (-39.8, 88, 4.4, 8), (-1.5, 128, 4.7, 7)]:
    t = np.linspace(0, 1, 12)
    path = b.line_d(la + length * t * np.cos(bearing) + 0.8 * np.sin(7 * t), lo + length * t * np.sin(bearing) + 0.8 * np.sin(5 * t))
    flows.append(f'<path d="{path}" stroke-width="7" stroke="#9c4a1c" opacity="0.4" filter="url(#b2)"/><path d="{path}" stroke-width="2.6" stroke="#5a2c18" opacity="0.7"/>')

# lava lakes along the shores of Loki and in Pele
shore = b.small_circle(*LOKI, 5.0, 60)
lava.append(f'<path d="M{" L".join(f"{x:.1f},{y:.1f}" for x, y in list(zip(*shore[:2]))[31:52])}" fill="none" stroke="#ffb347" stroke-width="3" stroke-linecap="round" filter="url(#b1)"/>')
lava.append(f'<path d="{b.circle_d(*PELE, 1.7, 24, 1.6)}" fill="url(#lava)" filter="url(#b1)"/>')


def plume(name, bearing, height):
    """An umbrella of gas behind the edge of the disk. `bearing` is an angle on the drawing, from the right."""
    x, y = CX + R * np.cos(np.radians(bearing)), CY + R * np.sin(np.radians(bearing))
    h = height
    streams = "".join(f'<path d="M0,0 C{0.5 * h:.1f},{0.06 * a * h:.1f} {0.84 * h:.1f},{0.3 * a * h:.1f} {0.66 * h:.1f},{0.85 * a * h:.1f}" stroke-width="{0.045 * h:.1f}"/>'
                      for a in (-1, -0.45, 0.45, 1))
    return wrap(name, f'<g transform="translate({x:.1f},{y:.1f}) rotate({bearing})">'
                f'<ellipse rx="{h}" ry="{1.25 * h:.1f}" fill="url(#plume)"/>'
                f'<g fill="none" stroke="#f2faff" stroke-linecap="round" opacity="0.3" filter="url(#b2)">{streams}</g>'
                f'<ellipse cx="4" rx="{0.42 * h:.1f}" ry="{0.13 * h:.1f}" fill="#ffffff" opacity="0.7" filter="url(#b2)"/></g>', (x, y))


defs = (b.overlays_defs("#fff4c2", rim_mid=0.16, rim_edge=0.45)
        + b.glow(["#fff8d8", "#f9e9a0", "#e6c766", "#bf9a48", "#8f7038", "#5c4a2c"], mult=0.7)
        + b.base(["#fbef9f", "#eed069", "#c99a3e", "#7d5a26"])
        + gradient("frost", "#fffef2", "#f6efc9", "#dccf98") + gradient("poles", "#c98a4a", "#a8642f", "#74401f")
        + gradient("hollow", "#1f1512", "#3a231a", "#5c3421") + gradient("pele", "#d8542c", "#b83c20", "#8a2a18") + '''
    <radialGradient id="lava"><stop offset="0" stop-color="#fff2b0"/><stop offset="0.45" stop-color="#ff9a2e"/><stop offset="1" stop-color="#e0401a" stop-opacity="0"/></radialGradient>
    <radialGradient id="plume"><stop offset="0" stop-color="#ffffff" stop-opacity="0.75"/><stop offset="0.35" stop-color="#a9d2ff" stop-opacity="0.32"/>
      <stop offset="0.8" stop-color="#8fc0ff" stop-opacity="0.42"/><stop offset="1" stop-color="#7fb4f5" stop-opacity="0"/></radialGradient>''')

body = f'''<circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#base)"/>
      {begin("plains")}<path d="{ochre}" fill="#d9903a" opacity="0.45" filter="url(#b4)"/>
      <path d="{poles}" fill="none" stroke="#8a5426" stroke-opacity="0.3" stroke-width="8" filter="url(#b2)"/>
      <path d="{poles}" fill="url(#poles)" opacity="0.6"/><path d="{caps}" fill="#6b3a1e" opacity="0.4" filter="url(#b4)"/>{END}
      {begin("frost")}<path d="{frost}" fill="url(#frost)" opacity="0.8"/><path d="{frost_core}" fill="#ffffff" opacity="0.4" filter="url(#b4)"/>{halos}{END}
      {begin("pele", b.proj(*PELE)[:2])}<path d="{pele_inner}" fill="#e9b25a" opacity="0.6" filter="url(#b4)"/>
      <path d="{pele_ring}" fill="url(#pele)" fill-rule="evenodd" opacity="0.72" filter="url(#b1)"/>
      <path d="{pele_vent}" fill="url(#hollow)" opacity="0.85"/>{END}
      <g data-part="flows" fill="none" stroke-linecap="round">{"".join(flows)}</g>
      {wrap("hollows", "".join(hollows))}
      {begin("loki", b.proj(*LOKI)[:2])}<path d="{b.circle_d(*LOKI, 6.6)}" fill="#fff6cc" opacity="0.3" filter="url(#b2)"/>
      <path d="{loki}" fill="url(#hollow)" fill-rule="evenodd"/><path d="{loki_island}" fill="#e2c06a" opacity="0.8"/>{END}
      {wrap("lava", "".join(lava))}'''

plumes = plume("plume-north", -62, 66) + plume("plume-south", 24, 50)
save("Io.svg", b.svg("Io", defs, 1.32, plumes, body, "", "#fff4c2"))
