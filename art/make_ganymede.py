"""Orbit style: Ganymede. Old dark ground broken into plates, with Galileo Regio as the largest, and between
them bright bands of parallel grooves. Frost on the poles, young craters with white rays."""
import numpy as np
from orbit_body import Body
from orbit_moons import ahead, crater, distance, gradient, rays, rim_gradient, scatter
from orbit_parts import begin, save, wrap, END

b = Body(lat0=8, lon0=195, seed=73)
R, CX, CY = b.R, b.CX, b.CY
rough = b.noise(7, 1)

# ---------- dark plates: a centre, half height, half width, all in degrees ----------
GALILEO = (34, 222)
PLATES = [(*GALILEO, 27, 29), (-4, 168, 20, 19), (44, 160, 13, 17), (-34, 226, 17, 17), (-46, 172, 11, 20), (-6, 254, 13, 9),
          (12, 135, 15, 8), (66, 200, 6, 26)]
dark = np.zeros_like(b.inside)
for la, lo, tall, wide in PLATES:
    dlo = ((b.lon - lo + 180) % 360 - 180) * np.cos(np.radians(la))
    dark |= (np.abs((b.lat - la) / tall) ** 2.6 + np.abs(dlo / wide) ** 2.6) ** (1 / 2.6) + 0.05 * rough + 0.07 * b.noise(18, 2) < 1


def band(la, lo, bearing, width, reach):
    """The pixels near a stretch of a great circle."""
    pole = ahead(la, lo, bearing + 90, 90)
    side = np.abs(distance(b, float(pole[0]), float(pole[1])) - 90)
    return (side < width) & (distance(b, la, lo) < reach)


# the bands also cut the plates: a point, a bearing, half a width and half a length. The last ones are the
# youngest, and cover the others
SULCI = [(30, 168, 20, 3.0, 34), (24, 150, 100, 2.6, 40), (-22, 214, 152, 3.6, 40), (52, 180, 84, 3.2, 50), (6, 243, 165, 3.4, 60),
         (-10, 170, 32, 2.6, 26), (-36, 196, 98, 3.4, 70), (-17, 205, 74, 4.4, 80), (6, 194, 128, 5.4, 80)]
youngest = np.full(b.inside.shape, -1)
for k, sulcus in enumerate(SULCI):
    youngest[band(*sulcus)] = k
cut = (youngest >= 0) & (distance(b, *GALILEO) > 25)
dark &= ~cut
dark_d = b.path(dark, sigma=2, min_len=60)
dark_tone = b.path(dark & (b.noise(13, 3) + 0.3 * rough > 0.7), sigma=1.6, min_len=18)
light_tone = b.path(~dark & (b.noise(20, 4) > 0.7), sigma=2, min_len=18)

# ---------- grooves: bundles of parallel lines, only on the bright ground ----------
bright = ~dark


def grooves(age, la, lo, bearing, width, reach, step=0.8):
    out = []
    for k, off in enumerate(np.arange(-width + 0.4, width, step)):
        start = ahead(la, lo, bearing + 90, off)
        lat, lon = ahead(float(start[0]), float(start[1]), bearing, np.arange(-reach, reach, 1.5))
        x, y, front = b.proj(lat, lon)
        col, row = (np.clip((v - c + R).astype(int), 0, b.N - 1) for v, c in ((x, CX), (y, CY)))
        seen = (front > 0.04) & bright[row, col] & (youngest[row, col] == age)
        for run in np.split(np.arange(len(seen)), np.flatnonzero(np.diff(seen.astype(int))) + 1):
            if seen[run[0]] and len(run) > 2:
                points = " L".join(f"{u:.1f},{v:.1f}" for u, v in zip(x[run], y[run]))
                out.append((k % 2, f"M{points}"))
    return out


lines = [g for age, s in enumerate(SULCI) for g in grooves(age, *s)]
for _ in range(60):                       # shorter bundles, in every direction
    la, lo, z = b.rng.uniform(-60, 60), b.rng.uniform(120, 270), b.rng.uniform(0, 180)
    for off in np.arange(-2.4, 2.5, 0.9):
        start = ahead(la, lo, z + 90, off)
        lat, lon = ahead(float(start[0]), float(start[1]), z, np.linspace(-7, 7, 8))
        x, y, front = b.proj(lat, lon)
        if front.min() > 0.1 and all((bright & (youngest < 0))[int(v - CY + R), int(u - CX + R)] for u, v in zip(x, y)):
            lines.append((int(off * 2) % 2, "M" + " L".join(f"{u:.1f},{v:.1f}" for u, v in zip(x, y))))
groove_shadow = "".join(d for odd, d in lines if odd)
groove_light = "".join(d for odd, d in lines if not odd)

# the old furrows of Galileo Regio: arcs around a point to the south-west
furrows = []
for r in np.arange(20, 62, 4.6):
    lat, lon = ahead(-8, 190, np.linspace(0, 90, 60), r + 0.4 * np.sin(np.linspace(0, 20, 60)))
    x, y, front = b.proj(lat, lon)
    col, row = (np.clip((v - c + R).astype(int), 0, b.N - 1) for v, c in ((x, CX), (y, CY)))
    keep = (front > 0.05) & (distance(b, *GALILEO)[row, col] < 24) & dark[row, col]
    if keep.sum() > 4:
        furrows.append("M" + " L".join(f"{u:.1f},{v:.1f}" for u, v in zip(x[keep], y[keep])))
furrows = "".join(furrows)

# ---------- frost on the poles ----------
cap = np.abs(b.lat + 2 * b.noise(16, 5) + rough)
frost, frost_core = b.path(cap > 58, sigma=2), b.path(cap > 70, sigma=2)

# ---------- craters ----------
OSIRIS, TROS, CISTI = (-38, 194), (11, 243), (-31.7, 152)
YOUNG = [(*OSIRIS, 2.4), (*TROS, 1.7), (*CISTI, 1.5), (24, 184, 1.2), (56, 222, 1.4), (-8, 216, 1.1)]
MEMPHIS = (15.4, 228, 5.2)                # a pale scar where a crater has sunk into the ice
old = scatter(b, 85, lambda: np.clip(0.45 + 0.4 * b.rng.pareto(2.0), 0.45, 2.4), [*((la, lo, 2 * r) for la, lo, r in YOUNG), MEMPHIS])
streaks = (rays(b, *OSIRIS, 30, 2.5, (12, 34), (2.5, 7), (0.2, 0.5)) + rays(b, *TROS, 18, 2, (7, 18), (2, 4.5)) + rays(b, *CISTI, 18, 2, (7, 18), (2, 4.5))
           + "".join(rays(b, *c[:2], 14, 1.4, (4, 10), (1.5, 3)) for c in YOUNG[3:]))

defs = (b.overlays_defs("#eef0f5", rim_mid=0.16, rim_edge=0.45)
        + b.glow(["#f7f7fa", "#e2e4ec", "#c2c6d2", "#9a9fb0", "#74798a", "#535766"], mult=0.75)
        + b.base(["#e3dccf", "#c4baab", "#978c7f", "#5f574f"])
        + gradient("dark", "#8a7867", "#6d5c4e", "#4c4038") + gradient("scar", "#cfc4b4", "#b5a998", "#8f8475")
        + gradient("frost", "#ffffff", "#e6edf5", "#b9c4d2")
        + gradient("craterFloor", "#6f655b", "#a89d90", "#d8cfc2") + gradient("craterBright", "#b7b1a8", "#f0eeea", "#ffffff") + rim_gradient("#2f2823"))

body = f'''<circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#base)"/>
      <g data-part="grooves" fill="none" stroke-width="1.5"><path d="{light_tone}" fill="#f3ede2" opacity="0.3" filter="url(#b4)"/>
      <path d="{groove_shadow}" stroke="#6f655a" opacity="0.36"/><path d="{groove_light}" stroke="#fbf6ec" opacity="0.42"/></g>
      {begin("plates")}<path d="{dark_d}" fill="none" stroke="#4c4038" stroke-opacity="0.35" stroke-width="7" stroke-linejoin="round" filter="url(#b2)"/>
      <path d="{dark_d}" fill="url(#dark)"/><path d="{dark_tone}" fill="#a08c78" opacity="0.35" filter="url(#b4)"/>
      <path d="{furrows}" fill="none" stroke="#b09c88" stroke-width="2.4" stroke-linecap="round" opacity="0.45"/>
      <path d="{b.circle_d(*MEMPHIS)}" fill="url(#scar)" opacity="0.6" filter="url(#b1)"/>{END}
      {begin("frost")}<path d="{frost}" fill="url(#frost)" opacity="0.45" filter="url(#b4)"/><path d="{frost_core}" fill="url(#frost)" opacity="0.55" filter="url(#b4)"/>{END}
      <g data-part="rays" fill="none" stroke="#ffffff" stroke-linecap="round" filter="url(#b2)">{streaks}</g>
      {wrap("craters", "".join(crater(b, *c) for c in old) + "".join(crater(b, *c, "craterBright") for c in YOUNG))}'''

save("Ganymede.svg", b.svg("Ganymede", defs, 1.32, "", body, "", "#eef0f5"))
