"""Orbit style: smelting space station with solar arrays and two docking terminals, top view."""
import numpy as np

from orbit_parts import END, HORIZONTAL, VERTICAL, begin, save, wrap

W, H = 1600, 1200
rng = np.random.default_rng(42)
L = np.array([-0.6, -0.8])          # light comes from the upper left (SVG y down)
L = L / np.linalg.norm(L)
OX = 0                               # shift the whole ship right

defs, layers = [], []


def P(pts):
    return "M" + " L".join(f"{x + OX:.1f},{y:.1f}" for x, y in pts) + "Z"


def chamfer(x, y, w, h, c):
    return [(x + c, y), (x + w - c, y), (x + w, y + c), (x + w, y + h - c),
            (x + w - c, y + h), (x + c, y + h), (x, y + h - c), (x, y + c)]


def lin(id_, stops, x1=0, y1=0, x2=0.35, y2=1):
    s = "".join(f'<stop offset="{o}" stop-color="{c}"' + (f' stop-opacity="{a}"' if a is not None else "") + "/>"
                for o, c, a in stops)
    defs.append(f'<linearGradient id="{id_}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">{s}</linearGradient>')


def edges(pts, hi=0.55, lo=0.45, w=1.4):
    """Rim light on edges facing the light, dark line on edges facing away."""
    out = []
    n = len(pts)
    # orientation (shoelace) so outward normals are right
    area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
    sgn = 1 if area > 0 else -1
    for i in range(n):
        (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % n]
        d = np.array([x2 - x1, y2 - y1])
        if np.hypot(*d) < 1e-6:
            continue
        nrm = sgn * np.array([d[1], -d[0]]) / np.hypot(*d)
        k = float(nrm @ L)
        seg = f"M{x1 + OX:.1f},{y1:.1f} L{x2 + OX:.1f},{y2:.1f}"
        if k > 0.25:
            out.append(f'<path d="{seg}" stroke="#ffffff" stroke-opacity="{hi * k:.2f}" stroke-width="{w}" stroke-linecap="round"/>')
        elif k < -0.25:
            out.append(f'<path d="{seg}" stroke="#0b1220" stroke-opacity="{lo * -k:.2f}" stroke-width="{w}" stroke-linecap="round"/>')
    return "".join(out)


def part(pts, fill, extra=""):
    return f'<path d="{P(pts)}" fill="{fill}" {extra}/>' + edges(pts)


# ---------------- materials ----------------
lin("hull", [(0, "#f2f5f8", None), (0.45, "#c9d1da", None), (1, "#8a95a3", None)])
lin("hullDark", [(0, "#9aa5b2", None), (0.5, "#6f7b8a", None), (1, "#4a5563", None)])
lin("hullDeep", [(0, "#5d6878", None), (1, "#323b48", None)])
lin("rust", [(0, "#e8a06a", None), (0.5, "#c1653a", None), (1, "#7a3220", None)])
lin("steel", [(0, "#8fa4ba", None), (0.5, "#5f7690", None), (1, "#3b4c60", None)])
lin("yellow", [(0, "#ffd36b", None), (1, "#d99a1e", None)])
lin("bin", [(0, "#1b222c", None), (1, "#3a4452", None)])
lin("window", [(0, "#d9fdff", None), (0.4, "#7ff6ff", None), (1, "#06b6d4", None)])
lin("nozzle", [(0, "#b3bcc7", None), (0.5, "#6f7b8a", None), (1, "#3a4452", None)], 0, 0, 0, 1)
lin("panelGrid", [(0, "#0d4fa0", None), (1, "#062a63", None)])
ores = {
    "copper": ("#f0b07a", "#c1653a", "#6e2c18"),
    "iron": ("#b9c0c9", "#737b88", "#3f4652"),
    "ice": ("#ffffff", "#d6ecf7", "#8fb6cc"),
    "crystal": ("#d9fdff", "#3fe6ff", "#0e7490"),
    "gold": ("#fff0b8", "#e0b468", "#8a5a22"),
}
for k, (a, b, c) in ores.items():
    lin(f"ore-{k}", [(0, a, None), (0.5, b, None), (1, c, None)], 0, 0, 0.7, 1)

defs.append('''
<radialGradient id="space" cx="50%" cy="50%" r="80%">
  <stop offset="0" stop-color="#0b1a33"/><stop offset="0.55" stop-color="#060d1f"/><stop offset="1" stop-color="#02040b"/>
</radialGradient>
<filter id="blur2" x="-20%" y="-50%" width="140%" height="200%"><feGaussianBlur stdDeviation="2"/></filter>
<filter id="blur6" x="-30%" y="-80%" width="160%" height="260%"><feGaussianBlur stdDeviation="6"/></filter>
<filter id="blur14" x="-50%" y="-120%" width="200%" height="340%"><feGaussianBlur stdDeviation="14"/></filter>
<filter id="glow3" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="3"/></filter>
<radialGradient id="lamp" cx="50%" cy="50%" r="50%">
  <stop offset="0" stop-color="#ffffff"/><stop offset="0.3" stop-color="#7ff6ff" stop-opacity="0.9"/><stop offset="1" stop-color="#22d3ee" stop-opacity="0"/>
</radialGradient>
<radialGradient id="lampRed" cx="50%" cy="50%" r="50%">
  <stop offset="0" stop-color="#ffffff"/><stop offset="0.3" stop-color="#ff7a6b" stop-opacity="0.9"/><stop offset="1" stop-color="#ff3b30" stop-opacity="0"/>
</radialGradient>
<radialGradient id="lampGreen" cx="50%" cy="50%" r="50%">
  <stop offset="0" stop-color="#ffffff"/><stop offset="0.3" stop-color="#8dffb0" stop-opacity="0.9"/><stop offset="1" stop-color="#22c55e" stop-opacity="0"/>
</radialGradient>
<radialGradient id="rock" cx="35%" cy="30%" r="80%">
  <stop offset="0" stop-color="#f3f1ea"/><stop offset="0.45" stop-color="#b3b0a6"/><stop offset="1" stop-color="#5d5b55"/>
</radialGradient>
<radialGradient id="rockGlow" cx="50%" cy="50%" r="50%">
  <stop offset="0.62" stop-color="#dbe6ff" stop-opacity="0.5"/><stop offset="0.8" stop-color="#93a7d4" stop-opacity="0.15"/><stop offset="1" stop-color="#4a5f8f" stop-opacity="0"/>
</radialGradient>
''')

# ---------------- background ----------------
bg = [begin("background"), f'<g data-part="space"><rect width="{W}" height="{H}" fill="url(#space)"/></g>']
stars = []
for _ in range(300):
    sx, sy = rng.uniform(0, W), rng.uniform(0, H)
    r = rng.choice([0.6, 0.8, 1.0, 1.4], p=[0.45, 0.3, 0.17, 0.08])
    stars.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="{r}" opacity="{rng.uniform(0.3, 0.9):.2f}"/>')
bg.append(f'<g data-part="stars" fill="#e8f4ff">{"".join(stars)}</g>')


def asteroid(cx, cy, r, seed):
    g = np.random.default_rng(seed)
    t = np.linspace(0, 2 * np.pi, 40, endpoint=False)
    rad = r * (1 + sum(g.uniform(0.03, 0.09) * np.sin(k * t + g.uniform(0, 6)) for k in (2, 3, 5)))
    pts = " L".join(f"{cx + a * np.cos(b):.1f},{cy + a * np.sin(b):.1f}" for a, b in zip(rad, t))
    s = f'<circle cx="{cx}" cy="{cy}" r="{r * 1.45:.1f}" fill="url(#rockGlow)"/>'
    s += f'<path d="M{pts}Z" fill="url(#rock)"/>'
    for _ in range(3):
        a, d = g.uniform(0, 6.28), g.uniform(0, 0.5) * r
        cr = g.uniform(0.12, 0.22) * r
        s += (f'<ellipse cx="{cx + d * np.cos(a):.1f}" cy="{cy + d * np.sin(a):.1f}" rx="{cr:.1f}" ry="{cr * 0.85:.1f}" '
              f'fill="#7c7a74" opacity="0.55"/>')
    return s


bg.append(begin("distant-asteroids") + asteroid(560, 120, 20, 4) + asteroid(1090, 1100, 26, 5) + asteroid(1560, 610, 14, 6) + asteroid(40, 560, 16, 7) + END + END)

# ---------------- geometry ----------------
# Drawn at S = 0.38 of the hauler's scale, so a hauler (hull 296 wide, 444 with pods,
# 1038 from nose to pods) docks nose-first between the two white segments.
S = 0.38
CX, CY = 800, 600
ship = []
GAP = round(326 * S)                         # empty slot between the segments: hauler hull 296 + 15 each side
SEG_W = 40                                   # width of one white segment
SEG_L = round(870 * S)                       # segment length, shorter than the hauler's nose-to-pods 1038
HUB = 175                                    # half size of the smelter hub (octagon)


def joint(p, r):
    """A bearing: dark race, yellow cap, axle."""
    x, y = p
    return (f'<circle cx="{x + OX:.1f}" cy="{y:.1f}" r="{r}" fill="url(#hullDeep)"/>'
            f'<circle cx="{x + OX:.1f}" cy="{y:.1f}" r="{r * 0.62:.1f}" fill="url(#yellow)"/>'
            f'<circle cx="{x + OX:.1f}" cy="{y:.1f}" r="{r * 0.22:.1f}" fill="#323b48"/>'
            f'<circle cx="{x + OX:.1f}" cy="{y:.1f}" r="{r}" fill="none" stroke="#ffffff" stroke-opacity="0.35" stroke-width="1.2"/>')


def hatch(x0, y0, w, h):
    """Sealed hatch: dark frame, light lid with two seams, cyan light, yellow corner mark cut by the lid's chamfer."""
    out = part(chamfer(x0, y0, w, h, 8), "url(#hullDeep)")
    ix, iy, iw, ih = x0 + 6, y0 + 6, w - 12, h - 12
    out += part(chamfer(ix, iy, iw, ih, 5), "url(#hull)")
    for k in (1, 2):
        yy = iy + ih * k / 3
        out += f'<path d="M{ix + 6 + OX},{yy:.1f} L{ix + iw - 6 + OX},{yy:.1f}" stroke="#8a95a3" stroke-width="1.3"/>'
        out += f'<path d="M{ix + 6 + OX},{yy + 1.3:.1f} L{ix + iw - 6 + OX},{yy + 1.3:.1f}" stroke="#ffffff" stroke-opacity="0.5" stroke-width="1"/>'
    out += f'<path d="{P([(ix + iw - 18, iy + ih), (ix + iw, iy + ih - 18), (ix + iw, iy + ih - 5), (ix + iw - 5, iy + ih)])}" fill="url(#yellow)"/>'
    out += f'<circle cx="{ix + 9 + OX}" cy="{iy + 9}" r="3" fill="#22d3ee" opacity="0.9"/>'
    return out


def lamp(x, y, r=7, kind="lamp"):
    return f'<circle cx="{x + OX:.1f}" cy="{y:.1f}" r="{r}" fill="url(#{kind})"/>'


# ---------------- solar arrays (masts drawn under the spine) ----------------
SPINE_X0, SPINE_X1, SPINE_H = 228, 1372, 44
for name, mx in (("left", 270), ("right", 1330)):
    ship.append(begin(f"solar-array-{name}", (mx + OX, CY)))
    panel = 0
    ship.append(part([(mx - 8, 128), (mx + 8, 128), (mx + 8, H - 128), (mx - 8, H - 128)], "url(#hullDark)"))   # mast
    for (y0, y1) in ((140, 532), (H - 532, H - 140)):
        for (x0, x1) in ((mx - 152, mx - 14), (mx + 14, mx + 152)):
            panel += 1
            ship.append(begin(f"solar-array-{name}-panel-{panel}", ((x1 if x1 < mx else x0) + OX, (y0 + y1) / 2)))
            ship.append(part([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], "url(#hullDeep)"))              # frame
            ix0, iy0, ix1, iy1 = x0 + 5, y0 + 5, x1 - 5, y1 - 5
            ship.append(f'<path d="{P([(ix0, iy0), (ix1, iy0), (ix1, iy1), (ix0, iy1)])}" fill="url(#panelGrid)"/>')
            grid = []
            for k in range(1, 4):                                    # 4 columns
                x = ix0 + (ix1 - ix0) * k / 4
                grid.append(f"M{x + OX:.1f},{iy0} L{x + OX:.1f},{iy1}")
            for k in range(1, 10):                                   # 10 rows
                y = iy0 + (iy1 - iy0) * k / 10
                grid.append(f"M{ix0 + OX},{y:.1f} L{ix1 + OX},{y:.1f}")
            ship.append(f'<path d="{" ".join(grid)}" stroke="#9fdcff" stroke-opacity="0.22" stroke-width="1"/>')
            # sheen: light from the upper left
            ship.append(f'<path d="{P([(ix0, iy0), (ix0 + (ix1 - ix0) * 0.75, iy0), (ix0, iy0 + (iy1 - iy0) * 0.35)])}" fill="#ffffff" opacity="0.10"/>')
            ship.append(END)
        # struts tying the panels to the mast
        for yy in (y0 + 40, (y0 + y1) / 2, y1 - 40):
            ship.append(f'<path d="M{mx - 14 + OX},{yy:.1f} L{mx + 14 + OX},{yy:.1f}" stroke="#4a5563" stroke-width="5"/>')
    ship.append(wrap(f"light-solar-{name}-up", lamp(mx, 128, 7, "lampRed")))
    ship.append(wrap(f"light-solar-{name}-down", lamp(mx, H - 128, 7, "lampGreen")))
    ship.append(END)

# ---------------- docking terminals (drawn under the hub) ----------------
for sg in (-1, 1):                           # -1: top terminal, +1: bottom terminal (opposite side)
    base = CY + sg * (HUB - 30)              # segments start inside the hub
    tip = CY + sg * (HUB + SEG_L)
    ship.append(begin(f"docking-terminal-{VERTICAL[sg]}"))
    for side in (-1, 1):
        inner = CX + side * GAP / 2
        outer = inner + side * SEG_W
        xa, xb = min(inner, outer), max(inner, outer)
        ya, yb = min(base, tip), max(base, tip)
        c = 12
        if sg < 0:
            seg = [(xa, ya + c), (xa + c, ya), (xb - c, ya), (xb, ya + c), (xb, yb), (xa, yb)]
        else:
            seg = [(xa, ya), (xb, ya), (xb, yb - c), (xb - c, yb), (xa + c, yb), (xa, yb - c)]
        ship.append(part(seg, "url(#hull)"))
        # inner guide strip with cyan guide lights, facing the slot
        sx0, sx1 = (inner - 10, inner - 3) if side < 0 else (inner + 3, inner + 10)
        ship.append(f'<path d="{P([(sx0, ya + 14), (sx1, ya + 14), (sx1, yb - 14), (sx0, yb - 14)])}" fill="url(#hullDeep)"/>')
        n_lights = 6
        ship.append(begin(f"docking-lights-{VERTICAL[sg]}-{HORIZONTAL[side]}"))
        for k in range(n_lights):
            yy = CY + sg * (HUB + 24 + k * (SEG_L - 48) / (n_lights - 1))
            ship.append(lamp((sx0 + sx1) / 2, yy, 5))
        ship.append(END)
        # retracted docking clamps: dark recesses flush with the inner edge
        for f in (0.3, 0.7):
            yy = CY + sg * (HUB + SEG_L * f)
            cx0, cx1 = (inner - 22, inner - 12) if side < 0 else (inner + 12, inner + 22)
            ship.append(f'<path d="{P([(cx0, yy - 14), (cx1, yy - 14), (cx1, yy + 14), (cx0, yy + 14)])}" fill="url(#hullDeep)"/>')
        # yellow hazard blocks across the segment tip, and a beacon
        for k in range(3):
            bx = xa + 6 + k * 11
            by = tip - sg * 26
            ship.append(f'<path d="{P([(bx, by - 5), (bx + 6, by - 5), (bx + 6, by + 5), (bx, by + 5)])}" fill="url(#yellow)"/>')
        ship.append(wrap(f"light-docking-{VERTICAL[sg]}-{HORIZONTAL[side]}", lamp((xa + xb) / 2, tip - sg * 8, 7)))
    ship.append(END)

# ---------------- spine ----------------
spine = chamfer(SPINE_X0, CY - SPINE_H, SPINE_X1 - SPINE_X0, 2 * SPINE_H, 16)
ship.append(part(spine, "url(#hull)"))
for sg in (-1, 1):                           # darker edge strips with orange-glowing vents
    y_out, y_in = CY + sg * (SPINE_H - 5), CY + sg * (SPINE_H - 19)
    for (x0, x1) in ((300, 600), (1000, 1300)):
        ship.append(part([(x0, min(y_out, y_in)), (x1, min(y_out, y_in)), (x1, max(y_out, y_in)), (x0, max(y_out, y_in))], "url(#hullDark)", 'opacity="0.7"'))
        for x in range(x0 + 14, x1 - 30, 46):
            yy = CY + sg * (SPINE_H - 12)
            ship.append(f'<rect x="{x + OX}" y="{yy - 3}" width="26" height="6" rx="3" fill="#1b222c" opacity="0.75"/>')
            ship.append(f'<rect x="{x + 2 + OX}" y="{yy - 1.5}" width="22" height="3" rx="1.5" fill="#ff9a3c" opacity="0.55"/>')
for mx in (270, 1330):
    ship.append(joint((mx, CY), 22))         # solar array gimbals

# ---------------- storage modules (ore in on the left, ingots out on the right) ----------------
for (mx0, mx1) in ((432, 618), (982, 1168)):
    mod = chamfer(mx0, CY - 112, mx1 - mx0, 224, 18)
    ship.append(part(mod, "url(#hullDark)"))
    hw, hh, g = 80, 98, 8
    for col in range(2):
        for row in range(2):
            hx = mx0 + (mx1 - mx0 - 2 * hw - g) / 2 + col * (hw + g)
            hy = CY - g / 2 - hh + row * (hh + g)
            ship.append(hatch(hx, hy, hw, hh))

# ---------------- smelter hub ----------------
hub = chamfer(CX - HUB, CY - HUB, 2 * HUB, 2 * HUB, 70)
ship.append(part(hub, "url(#hull)"))
ring = chamfer(CX - HUB + 22, CY - HUB + 22, 2 * HUB - 44, 2 * HUB - 44, 58)
ship.append(part(ring, "url(#hullDark)"))
# vent grilles on the four diagonal faces
for ang in (45, 135, 225, 315):
    g = []
    for k in (-2, -1, 0, 1, 2):
        g.append(f'<rect x="{-13 + OX}" y="{k * 12 - 3}" width="26" height="6" rx="3" fill="#1b222c" opacity="0.85"/>'
                 f'<rect x="{-11 + OX}" y="{k * 12 - 1.5}" width="22" height="3" rx="1.5" fill="#ff9a3c" opacity="0.75"/>')
    rx_, ry_ = CX + 120 * np.cos(np.radians(ang)), CY + 120 * np.sin(np.radians(ang))
    ship.append(f'<g transform="translate({rx_:.1f},{ry_:.1f}) rotate({ang + 90})">{"".join(g)}</g>')
# furnace core
defs.append('<radialGradient id="furnace" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#fff4c2"/>'
            '<stop offset="0.35" stop-color="#ffc23d"/><stop offset="0.75" stop-color="#ff7a1a"/><stop offset="1" stop-color="#7a3220"/></radialGradient>')
ship.append(begin("furnace", (CX + OX, CY)))
ship.append(f'<circle cx="{CX + OX}" cy="{CY}" r="86" fill="url(#hullDeep)"/>')
ship.append(begin("furnace-glow", (CX + OX, CY)))
ship.append(f'<circle cx="{CX + OX}" cy="{CY}" r="74" fill="#ff7a1a" opacity="0.55" filter="url(#glow3)"/>')
ship.append(f'<circle cx="{CX + OX}" cy="{CY}" r="64" fill="url(#furnace)"/>')
ship.append(END)
ship.append(begin("furnace-ring", (CX + OX, CY)))
for a in range(0, 360, 30):                  # crucible ring segments
    ra = np.radians(a)
    ship.append(f'<path d="M{CX + OX + 66 * np.cos(ra):.1f},{CY + 66 * np.sin(ra):.1f} L{CX + OX + 86 * np.cos(ra):.1f},{CY + 86 * np.sin(ra):.1f}" stroke="#1b222c" stroke-width="4"/>')
ship.append(END)
ship.append(f'<circle cx="{CX + OX}" cy="{CY}" r="86" fill="none" stroke="#ffffff" stroke-opacity="0.35" stroke-width="1.4"/>')
ship.append(f'<circle cx="{CX + OX}" cy="{CY}" r="64" fill="none" stroke="#7a3220" stroke-width="2"/>')

ship.append(END)

# docking ports: where a hauler's nose meets the hub, centred in each slot
for sg in (-1, 1):
    face = CY + sg * HUB
    pw = GAP - 24
    port = [(CX - pw / 2, face - sg * 6), (CX + pw / 2, face - sg * 6), (CX + pw / 2 - 10, face + sg * 16), (CX - pw / 2 + 10, face + sg * 16)]
    ship.append(part(port, "url(#hullDeep)"))
    ship.append(begin(f"docking-port-glow-{VERTICAL[sg]}"))
    ship.append(f'<path d="M{CX - pw / 2 + 12 + OX},{face + sg * 16} L{CX + pw / 2 - 12 + OX},{face + sg * 16}" stroke="#3fe6ff" stroke-width="8" stroke-linecap="round" opacity="0.6" filter="url(#glow3)"/>')
    ship.append(f'<path d="M{CX - pw / 2 + 12 + OX},{face + sg * 16} L{CX + pw / 2 - 12 + OX},{face + sg * 16}" stroke="#e6ffff" stroke-width="3" stroke-linecap="round"/>')
    ship.append(END)

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" shape-rendering="geometricPrecision">
  <title>Smelting station</title>
  <defs>{"".join(defs)}</defs>
  {"".join(bg)}
  {wrap("station", "".join(ship), (CX, CY))}
</svg>
'''
save("Station.svg", svg)
