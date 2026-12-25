"""Orbit style: Callisto. The most cratered surface there is: dark ground sprinkled with bright ice, and
Valhalla, a pale scar with rings that reach across a third of the disk. Asgard is a smaller one."""
import numpy as np
from orbit_body import Body
from orbit_moons import ahead, crater, distance, gradient, rays, rim_gradient, scatter
from orbit_parts import begin, save, wrap, END

b = Body(lat0=4, lon0=287, seed=84)
R, CX, CY = b.R, b.CX, b.CY
rough = b.noise(7, 1)
VALHALLA, ASGARD = (15, 304), (32, 218)

# ---------- plains ----------
pale = b.path(b.noise(24, 2) + 0.25 * rough > 0.75, sigma=2, min_len=24)
deep = b.path(b.noise(20, 3) + 0.25 * rough < -0.85, sigma=2, min_len=24)


def basin(place, core, radii, gaps):
    """A pale floor and broken rings around it: each has a bright crest and a dark foot outside."""
    out = [f'<path d="{b.path(distance(b, *place) + 0.5 * rough < 1.75 * core, sigma=2)}" fill="#cdbda6" opacity="0.28" filter="url(#b4)"/>',
           f'<path d="{b.path(distance(b, *place) + 0.35 * rough < core, sigma=2)}" fill="url(#scar)" opacity="0.8" filter="url(#b1)"/>']
    for k, r in enumerate(radii):
        turn = b.rng.uniform(0, 360)
        for start in np.arange(0, 360, 360 / gaps):
            z = turn + start + np.linspace(0, 360 / gaps * b.rng.uniform(0.7, 0.97), 26)
            wobble = 0.22 * np.sin(np.radians(3 * z + 70 * k)) + 0.12 * np.sin(np.radians(11 * z + 40 * k))
            fade = 1 - 0.62 * k / len(radii)
            foot, crest = b.line_d(*ahead(*place, z, r + 0.5 + wobble)), b.line_d(*ahead(*place, z, r + wobble))
            if foot and crest:
                out.append(f'<path d="{foot}" fill="none" stroke="#1f1813" stroke-width="3" opacity="{0.45 * fade:.2f}"/>'
                           f'<path d="{crest}" fill="none" stroke="#e6d8c2" stroke-width="2.2" stroke-linecap="round" opacity="{0.7 * fade:.2f}"/>')
    return "".join(out)


valhalla = basin(VALHALLA, 7.5, [9.5, 11.6, 13.7, 15.9, 18.2, 20.6, 23.1, 25.7, 28.5, 31.5], 5)
asgard = basin(ASGARD, 4.5, [6.5, 8.6, 10.8, 13.2], 4)

# ---------- craters ----------
LOFN, BURR = (-56.5, 337), (42.5, 225)
YOUNG = [(*LOFN, 3.4), (-24, 262, 1.8), (-9, 318, 1.5), (48, 285, 1.7), (-38, 295, 1.4), (5, 250, 1.3), (30, 340, 1.4), (-5, 283, 0.9)]
big = [(-32, 318, 3.6), (-14, 272, 2.8), (-52, 270, 3.2), (54, 312, 2.8), (38, 262, 2.5), (-20, 240, 2.9), (62, 262, 2.4), (-30, 345, 2.6)]
taken = [*((la, lo, 1.3 * r) for la, lo, r in YOUNG), *big, (*VALHALLA, 8), (*ASGARD, 5)]
small = scatter(b, 330, lambda: np.clip(0.42 + 0.34 * b.rng.pareto(2.1), 0.42, 2.2), taken, 1.05)
icy = [(la, lo, r) for la, lo, r in small if r < 0.95 and b.rng.random() < 0.5]
muted = [c for c in small if c not in icy]
# the smallest ones are only specks of ice
specks = []
for la, lo, r in scatter(b, 420, lambda: b.rng.uniform(0.12, 0.26), (), 1.0):
    x, y, front = b.proj(la, lo)
    specks.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{7 * r * (0.5 + 0.5 * front):.1f}" opacity="{b.rng.uniform(0.35, 0.9):.2f}"/>')
streaks = rays(b, *LOFN, 26, 3, (10, 26), (2.5, 6), (0.2, 0.42)) + "".join(rays(b, la, lo, 15, 1.6, (4, 11), (1.4, 3.2), (0.2, 0.42)) for la, lo, _ in YOUNG[1:])

defs = (b.overlays_defs("#efe4d4", rim_mid=0.14, rim_edge=0.42)
        + b.glow(["#efe6d8", "#d3c6b4", "#aa9c8a", "#827666", "#605749", "#454038"], mult=0.65)
        + b.base(["#93816d", "#746352", "#54473b", "#352d27"])
        + gradient("scar", "#efe4d0", "#cdbda6", "#9c8c78")
        + gradient("craterFloor", "#3a3028", "#6f6050", "#a39079") + gradient("craterBright", "#b5a895", "#efe8dc", "#ffffff") + rim_gradient("#15100c"))

body = f'''<circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#base)"/>
      {begin("plains")}<path d="{pale}" fill="#a8957f" opacity="0.32" filter="url(#b4)"/><path d="{deep}" fill="#33291f" opacity="0.35" filter="url(#b4)"/>{END}
      {begin("asgard", b.proj(*ASGARD)[:2])}{asgard}{END}
      {begin("valhalla", b.proj(*VALHALLA)[:2])}{valhalla}{END}
      <g data-part="rays" fill="none" stroke="#fff8ec" stroke-linecap="round" filter="url(#b1)">{streaks}</g>
      <g data-part="specks" fill="#fff8ec">{"".join(specks)}</g>
      {wrap("craters", "".join(crater(b, *c) for c in big + muted) + "".join(crater(b, *c, "craterBright") for c in icy + YOUNG))}'''

save("Callisto.svg", b.svg("Callisto", defs, 1.32, "", body, "", "#efe4d4"))
