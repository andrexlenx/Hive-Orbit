"""Orbit style (concept): modular mega station. Core, corridor ring, junction nodes; docking outward top and bottom, construction left, smelting right."""
import numpy as np

from orbit_parts import END, HORIZONTAL, VERTICAL, begin, save, wrap

W, H = 2100, 1920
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
for _ in range(520):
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


bg.append(begin("distant-asteroids") + asteroid(80, 90, 20, 4) + asteroid(2030, 100, 16, 5) + asteroid(70, 1840, 18, 6) + asteroid(2020, 1830, 22, 7) + asteroid(1180, 1880, 12, 8))
bg.append(END + END)

# ---------------- geometry ----------------
# Same scale as the other stations: S = 0.38 of the hauler's scale.
S = 0.38
CX, CY = 1150, 960
ship = []
built = None


def stage(n):
    """From here on, `ship` gets what is built in this stage, when the station grows around the core of a founder ship:
    1 core, 2 docks, 3 foundry, 4 shipyard, 5 services."""
    global built
    if n != built:
        ship.append((END if built else "") + f'<g data-stage="{n}">')
        built = n


GAP = round(326 * S)                         # docking slot (Orbit standard terminal)
SEG_W = 40
SEG_L = round(870 * S)

CORE = 140                                   # central core hub (octagon)
RX, RY = 360, 330                            # corridor ring: half width / half height (corridor centre lines)
CW = 28                                      # corridor half width
CORNER = 60                                  # corner junction nodes
MID = 70                                     # left/right junction nodes
DOCKN = 125                                  # docking modules (top/bottom), wide enough for a terminal

# construction bay (left), its back wall touching the ring's left corridor
BAY_IN_L, BAY_IN_H = round(1580 * S), round(800 * S)   # fits the hauler or the miner with its legs out
WALL = 38
X_BACK = CX - RX - CW                        # bay back meets the corridor
X_IN = X_BACK - WALL
X_OPEN = X_IN - BAY_IN_L
yi, yo = BAY_IN_H / 2, BAY_IN_H / 2 + WALL

# smelting (right)
SM = 175
SM_CX = CX + RX + MID + SM                   # smelter hangs off the right junction node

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




def terminal(cx, face, sg):
    """The Orbit docking terminal (identical to the station's): two white segments perpendicular
    to the hub face at y=face, a GAP-wide slot between them, opening away from the hub (sg=-1 up, +1 down)."""
    out = []
    base = face - sg * 30                    # segments start inside the hub
    tip = face + sg * SEG_L
    for side in (-1, 1):
        inner = cx + side * GAP / 2
        outer = inner + side * SEG_W
        xa, xb = min(inner, outer), max(inner, outer)
        ya, yb = min(base, tip), max(base, tip)
        c = 12
        if sg < 0:
            seg = [(xa, ya + c), (xa + c, ya), (xb - c, ya), (xb, ya + c), (xb, yb), (xa, yb)]
        else:
            seg = [(xa, ya), (xb, ya), (xb, yb - c), (xb - c, yb), (xa + c, yb), (xa, yb - c)]
        out.append(part(seg, "url(#hull)"))
        sx0, sx1 = (inner - 10, inner - 3) if side < 0 else (inner + 3, inner + 10)
        out.append(f'<path d="{P([(sx0, ya + 14), (sx1, ya + 14), (sx1, yb - 14), (sx0, yb - 14)])}" fill="url(#hullDeep)"/>')
        out.append(begin(f"docking-lights-{VERTICAL[sg]}-{HORIZONTAL[side]}"))
        for k in range(6):
            yy = face + sg * (24 + k * (SEG_L - 48) / 5)
            out.append(lamp((sx0 + sx1) / 2, yy, 5))
        out.append(END)
        for f in (0.3, 0.7):
            yy = face + sg * SEG_L * f
            cx0, cx1 = (inner - 22, inner - 12) if side < 0 else (inner + 12, inner + 22)
            out.append(f'<path d="{P([(cx0, yy - 14), (cx1, yy - 14), (cx1, yy + 14), (cx0, yy + 14)])}" fill="url(#hullDeep)"/>')
        for k in range(3):
            bx = xa + 6 + k * 11
            by = tip - sg * 26
            out.append(f'<path d="{P([(bx, by - 5), (bx + 6, by - 5), (bx + 6, by + 5), (bx, by + 5)])}" fill="url(#yellow)"/>')
        out.append(wrap(f"light-docking-{VERTICAL[sg]}-{HORIZONTAL[side]}", lamp((xa + xb) / 2, tip - sg * 8, 7)))
    return wrap(f"docking-terminal-{VERTICAL[sg]}", "".join(out))


def docking_port(cx, face, sg):
    pw = GAP - 24
    port = [(cx - pw / 2, face - sg * 6), (cx + pw / 2, face - sg * 6), (cx + pw / 2 - 10, face + sg * 16), (cx - pw / 2 + 10, face + sg * 16)]
    glow = f'<path d="M{cx - pw / 2 + 12 + OX},{face + sg * 16} L{cx + pw / 2 - 12 + OX},{face + sg * 16}" stroke="#3fe6ff" stroke-width="8" stroke-linecap="round" opacity="0.6" filter="url(#glow3)"/>'
    glow += f'<path d="M{cx - pw / 2 + 12 + OX},{face + sg * 16} L{cx + pw / 2 - 12 + OX},{face + sg * 16}" stroke="#e6ffff" stroke-width="3" stroke-linecap="round"/>'
    return part(port, "url(#hullDeep)") + wrap(f"docking-port-glow-{VERTICAL[sg]}", glow)


def container(x0, y0, w, h, mat):
    """A sealed cargo container like the hauler's, at station scale."""
    out = part(chamfer(x0, y0, w, h, 5), mat)
    ix, iy, iw, ih = x0 + 4, y0 + 4, w - 8, h - 8
    out += part(chamfer(ix, iy, iw, ih, 3), "url(#hull)")
    for k in (1, 2, 3):
        yy = iy + ih * k / 4
        out += f'<path d="M{ix + 3 + OX},{yy:.1f} L{ix + iw - 3 + OX},{yy:.1f}" stroke="#8a95a3" stroke-width="1"/>'
    out += f'<path d="{P([(ix + iw - 11, iy + ih), (ix + iw, iy + ih - 11), (ix + iw, iy + ih - 3), (ix + iw - 3, iy + ih)])}" fill="url(#yellow)"/>'
    out += f'<circle cx="{ix + 5 + OX}" cy="{iy + 5}" r="2" fill="#22d3ee" opacity="0.9"/>'
    return out



def gusset(corner, dx, dy, leg=40):
    """A 45-degree brace filling an inside corner: right angle at `corner`, legs along +dx and +dy."""
    x, y = corner
    return part([(x, y), (x + dx * leg, y), (x, y + dy * leg)], "url(#hull)")


def seg_poly(p0, p1, w, c=4):
    p0, p1 = np.array(p0, float), np.array(p1, float)
    d = (p1 - p0) / np.linalg.norm(p1 - p0)
    n = np.array([-d[1], d[0]]) * w / 2
    return [tuple(p0 + n + d * c), tuple(p1 + n - d * c), tuple(p1 + n * 0.6), tuple(p1 - n * 0.6),
            tuple(p1 - n - d * c), tuple(p0 - n + d * c), tuple(p0 - n * 0.6), tuple(p0 + n * 0.6)]


def vents_on_diagonals(cx, cy, r):
    out = []
    for ang in (45, 135, 225, 315):
        g = []
        for k in (-2, -1, 0, 1, 2):
            g.append(f'<rect x="-13" y="{k * 12 - 3}" width="26" height="6" rx="3" fill="#1b222c" opacity="0.85"/>'
                     f'<rect x="-11" y="{k * 12 - 1.5}" width="22" height="3" rx="1.5" fill="#ff9a3c" opacity="0.75"/>')
        gx, gy = cx + r * np.cos(np.radians(ang)) + OX, cy + r * np.sin(np.radians(ang))
        out.append(f'<g transform="translate({gx:.1f},{gy:.1f}) rotate({ang + 90})">{"".join(g)}</g>')
    return "".join(out)


def furnace_core(name, cx, cy, r_out, r_glow, r_core):
    centre = (cx + OX, cy)
    out = [f'<circle cx="{cx + OX}" cy="{cy}" r="{r_out}" fill="url(#hullDeep)"/>', begin(f"{name}-glow", centre),
           f'<circle cx="{cx + OX}" cy="{cy}" r="{r_glow}" fill="#ff7a1a" opacity="0.55" filter="url(#glow3)"/>',
           f'<circle cx="{cx + OX}" cy="{cy}" r="{r_core}" fill="url(#furnace)"/>', END, begin(f"{name}-ring", centre)]
    for a in range(0, 360, 30):
        ra = np.radians(a)
        out.append(f'<path d="M{cx + OX + (r_core + 2) * np.cos(ra):.1f},{cy + (r_core + 2) * np.sin(ra):.1f} L{cx + OX + r_out * np.cos(ra):.1f},{cy + r_out * np.sin(ra):.1f}" stroke="#1b222c" stroke-width="{max(2, r_out / 22):.1f}"/>')
    out.append(END)
    out.append(f'<circle cx="{cx + OX}" cy="{cy}" r="{r_out}" fill="none" stroke="#ffffff" stroke-opacity="0.35" stroke-width="1.4"/>')
    out.append(f'<circle cx="{cx + OX}" cy="{cy}" r="{r_core}" fill="none" stroke="#7a3220" stroke-width="2"/>')
    return wrap(name, "".join(out), centre)


defs.append('<radialGradient id="furnace" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#fff4c2"/>'
            '<stop offset="0.35" stop-color="#ffc23d"/><stop offset="0.75" stop-color="#ff7a1a"/><stop offset="1" stop-color="#7a3220"/></radialGradient>')
defs.append('<linearGradient id="deck" x1="0" y1="0" x2="0.35" y2="1"><stop offset="0" stop-color="#4a5563"/>'
            '<stop offset="0.6" stop-color="#3a4452"/><stop offset="1" stop-color="#2a3340"/></linearGradient>')

def solar_array(name, mx, y0, y1, panels, pw=200):
    """Mast from y0 to y1; two panels of width pw on either side spanning the y-range `panels`."""
    out = [part([(mx - 8, y0), (mx + 8, y0), (mx + 8, y1), (mx - 8, y1)], "url(#hullDark)")]
    py0, py1 = panels
    for side, x0, x1 in ((-1, mx - 14 - pw, mx - 14), (1, mx + 14, mx + 14 + pw)):
        out.append(begin(f"solar-array-{name}-panel-{HORIZONTAL[side]}", (mx + side * 14 + OX, (py0 + py1) / 2)))
        out.append(part([(x0, py0), (x1, py0), (x1, py1), (x0, py1)], "url(#hullDeep)"))
        ix0, iy0, ix1, iy1 = x0 + 5, py0 + 5, x1 - 5, py1 - 5
        out.append(f'<path d="{P([(ix0, iy0), (ix1, iy0), (ix1, iy1), (ix0, iy1)])}" fill="url(#panelGrid)"/>')
        grid = [f"M{ix0 + (ix1 - ix0) * k / 6 + OX:.1f},{iy0} L{ix0 + (ix1 - ix0) * k / 6 + OX:.1f},{iy1}" for k in range(1, 6)]
        grid += [f"M{ix0 + OX},{iy0 + (iy1 - iy0) * k / 4:.1f} L{ix1 + OX},{iy0 + (iy1 - iy0) * k / 4:.1f}" for k in range(1, 4)]
        out.append(f'<path d="{" ".join(grid)}" stroke="#9fdcff" stroke-opacity="0.22" stroke-width="1"/>')
        out.append(f'<path d="{P([(ix0, iy0), (ix0 + (ix1 - ix0) * 0.6, iy0), (ix0, iy0 + (iy1 - iy0) * 0.6)])}" fill="#ffffff" opacity="0.10"/>')
        out.append(END)
    for yy in (py0 + 30, py1 - 30):
        out.append(f'<path d="M{mx - 14 + OX},{yy:.1f} L{mx + 14 + OX},{yy:.1f}" stroke="#4a5563" stroke-width="5"/>')
    return "".join(out)


def rack_box(name, x0, y0, cols, rows, cw=50, ch=40, cg=3):
    """Free-standing container rack: dark frame, bin floor, sealed containers, yellow blocks on one side."""
    w = cols * cw + (cols - 1) * cg + 20
    h = rows * ch + (rows - 1) * cg + 20
    out = [part(chamfer(x0, y0, w, h, 12), "url(#hullDark)")]
    out.append(f'<path d="{P(chamfer(x0 + 5, y0 + 5, w - 10, h - 10, 8))}" fill="url(#bin)"/>')
    for r_ in range(rows):
        for c_ in range(cols):
            x, y = x0 + 10 + c_ * (cw + cg), y0 + 10 + r_ * (ch + cg)
            box = container(x, y, cw, ch, "url(#rust)" if (r_ + c_) % 2 == 0 else "url(#steel)")
            out.append(wrap(f"rack-{name}-container-{r_ * cols + c_ + 1}", box, (x + cw / 2 + OX, y + ch / 2)))
    return "".join(out), w, h


def fabricator(name, x0, y0, w, h):
    """A fabricator unit: dark housing, a glowing cyan work slot, a vent row."""
    out = [part(chamfer(x0, y0, w, h, 10), "url(#hullDark)")]
    out.append(part(chamfer(x0 + 12, y0 + 12, w - 24, h * 0.45, 6), "url(#hullDeep)"))
    sx0, sx1, sy = x0 + 22, x0 + w - 22, y0 + 12 + h * 0.225
    out.append(begin(f"fabricator-{name}-glow"))
    out.append(f'<path d="M{sx0 + OX:.1f},{sy:.1f} L{sx1 + OX:.1f},{sy:.1f}" stroke="#3fe6ff" stroke-width="8" stroke-linecap="round" opacity="0.6" filter="url(#glow3)"/>')
    out.append(f'<path d="M{sx0 + OX:.1f},{sy:.1f} L{sx1 + OX:.1f},{sy:.1f}" stroke="#e6ffff" stroke-width="3" stroke-linecap="round"/>')
    out.append(END)
    for k in range(4):
        vx = x0 + 18 + k * (w - 36 - 22) / 3
        vy = y0 + h - 22
        out.append(f'<rect x="{vx + OX:.1f}" y="{vy - 3:.1f}" width="22" height="6" rx="3" fill="#1b222c" opacity="0.8"/>'
                   f'<rect x="{vx + 2 + OX:.1f}" y="{vy - 1.5:.1f}" width="18" height="3" rx="1.5" fill="#ff9a3c" opacity="0.6"/>')
    return "".join(out)


def crucible_block(x0, y0, x1, y1, n=3):
    out = [part(chamfer(x0, y0, x1 - x0, y1 - y0, 18), "url(#hullDark)")]
    out.append(part(chamfer(x0 + 14, y0 + 14, x1 - x0 - 28, y1 - y0 - 28, 12), "url(#hull)"))
    cy_ = (y0 + y1) / 2
    xs = [x0 + (x1 - x0) * (k + 1) / (n + 1) for k in range(n)]
    out.append(f'<path d="M{xs[0] + OX:.1f},{cy_:.1f} L{xs[-1] + OX:.1f},{cy_:.1f}" stroke="#4a5563" stroke-width="10" stroke-linecap="round"/>')
    out.append(f'<path d="M{xs[0] + OX:.1f},{cy_ - 2:.1f} L{xs[-1] + OX:.1f},{cy_ - 2:.1f}" stroke="#c9d1da" stroke-width="2"/>')
    for k, x in enumerate(xs, 1):
        out.append(furnace_core(f"crucible-{k}", x, cy_, 40, 33, 27))
    return "".join(out)


def casting_line(x0, y0, x1, y1, n=6):
    """Casting line: a dark conveyor with glowing ingot molds."""
    out = [part(chamfer(x0, y0, x1 - x0, y1 - y0, 18), "url(#hullDark)")]
    out.append(part(chamfer(x0 + 14, y0 + 14, x1 - x0 - 28, y1 - y0 - 28, 12), "url(#hull)"))
    by0, by1 = (y0 + y1) / 2 - 34, (y0 + y1) / 2 + 34
    out.append(part([(x0 + 34, by0), (x1 - 34, by0), (x1 - 34, by1), (x0 + 34, by1)], "url(#hullDeep)"))
    mw = (x1 - x0 - 68 - (n + 1) * 14) / n
    for k in range(n):
        mx0 = x0 + 34 + 14 + k * (mw + 14)
        out.append(begin(f"ingot-{k + 1}", (mx0 + mw / 2 + OX, (by0 + by1) / 2)))
        out.append(f'<rect x="{mx0 + OX:.1f}" y="{by0 + 14:.1f}" width="{mw:.1f}" height="{by1 - by0 - 28:.1f}" rx="5" fill="#ff7a1a" opacity="0.5" filter="url(#glow3)"/>')
        out.append(f'<rect x="{mx0 + 4 + OX:.1f}" y="{by0 + 18:.1f}" width="{mw - 8:.1f}" height="{by1 - by0 - 36:.1f}" rx="4" fill="url(#furnace)"/>')
        out.append(END)
    for k in range(5):
        vx = x0 + 60 + k * (x1 - x0 - 140) / 4
        for vy in (y0 + 26, y1 - 26):
            out.append(f'<rect x="{vx + OX:.1f}" y="{vy - 3:.1f}" width="26" height="6" rx="3" fill="#1b222c" opacity="0.8"/>'
                       f'<rect x="{vx + 2 + OX:.1f}" y="{vy - 1.5:.1f}" width="22" height="3" rx="1.5" fill="#ff9a3c" opacity="0.65"/>')
    return "".join(out)


def crew_band(x0, y0, x1, h, nwin):
    """A crew module: light hull with a band of cyan windows and a light at each end."""
    out = [part(chamfer(x0, y0, x1 - x0, h, 16), "url(#hull)")]
    out.append(part(chamfer(x0 + 16, y0 + h / 2 - 16, x1 - x0 - 32, 32, 10), "url(#hullDeep)"))
    for k in range(nwin):
        wx = x0 + 30 + k * (x1 - x0 - 60 - 16) / (nwin - 1)
        out.append(f'<rect x="{wx + OX:.1f}" y="{y0 + h / 2 - 7:.1f}" width="16" height="14" rx="3" fill="url(#window)"/>')
        out.append(f'<path d="M{wx + 3 + OX:.1f},{y0 + h / 2 - 4:.1f} L{wx + 9 + OX:.1f},{y0 + h / 2 - 4:.1f}" stroke="#ffffff" stroke-opacity="0.8" stroke-width="1.5" stroke-linecap="round"/>')
    out.append(lamp(x0 + 9, y0 + h / 2, 5))
    out.append(lamp(x1 - 9, y0 + h / 2, 5))
    return "".join(out)


def corridor(name, x0, y0, x1, y1):
    """An axis-aligned corridor between two points: light hull, a dark walkway strip with cyan lights, cross seams."""
    out = []
    if abs(y1 - y0) < 1e-6:                  # horizontal
        xa, xb = min(x0, x1), max(x0, x1)
        out.append(part([(xa, y0 - CW), (xb, y0 - CW), (xb, y0 + CW), (xa, y0 + CW)], "url(#hull)"))
        out.append(f'<path d="{P([(xa, y0 - 5), (xb, y0 - 5), (xb, y0 + 5), (xa, y0 + 5)])}" fill="url(#hullDeep)"/>')
        out.append(begin(f"corridor-lights-{name}"))
        for x in np.arange(xa + 24, xb - 10, 48):
            out.append(f'<circle cx="{x + OX:.1f}" cy="{y0}" r="2.2" fill="#3fe6ff" opacity="0.9"/>')
        out.append(END)
        seams = " ".join(f"M{x + OX:.1f},{y0 - CW + 4} L{x + OX:.1f},{y0 - 9} M{x + OX:.1f},{y0 + 9} L{x + OX:.1f},{y0 + CW - 4}" for x in np.arange(xa + 32, xb - 10, 64))
    else:                                    # vertical
        ya, yb = min(y0, y1), max(y0, y1)
        out.append(part([(x0 - CW, ya), (x0 + CW, ya), (x0 + CW, yb), (x0 - CW, yb)], "url(#hull)"))
        out.append(f'<path d="{P([(x0 - 5, ya), (x0 + 5, ya), (x0 + 5, yb), (x0 - 5, yb)])}" fill="url(#hullDeep)"/>')
        out.append(begin(f"corridor-lights-{name}"))
        for y in np.arange(ya + 24, yb - 10, 48):
            out.append(f'<circle cx="{x0 + OX}" cy="{y:.1f}" r="2.2" fill="#3fe6ff" opacity="0.9"/>')
        out.append(END)
        seams = " ".join(f"M{x0 - CW + 4 + OX},{y:.1f} L{x0 - 9 + OX},{y:.1f} M{x0 + 9 + OX},{y:.1f} L{x0 + CW - 4 + OX},{y:.1f}" for y in np.arange(ya + 32, yb - 10, 64))
    out.append(f'<path d="{seams}" stroke="#8a95a3" stroke-width="1.5"/>')
    return "".join(out)


def junction(name, cx, cy, half, chamf):
    """An intersection node: octagon hull, dark inner ring, a yellow-capped bearing at the centre, four lights."""
    out = [part(chamfer(cx - half, cy - half, 2 * half, 2 * half, chamf), "url(#hull)"),
           part(chamfer(cx - half + 12, cy - half + 12, 2 * half - 24, 2 * half - 24, max(4, chamf - 8)), "url(#hullDark)"),
           joint((cx, cy), half * 0.42), begin(f"node-lights-{name}")]
    for a in (45, 135, 225, 315):
        r = half * 0.7
        out.append(lamp(cx + r * np.cos(np.radians(a)), cy + r * np.sin(np.radians(a)), 3.5))
    out.append(END)
    return "".join(out)


def docking_module(cx, cy, sg):
    """A docking module: square hull with two sealed hatches; its terminal points outward (sg=-1 up, +1 down)."""
    out = [part(chamfer(cx - DOCKN, cy - DOCKN, 2 * DOCKN, 2 * DOCKN, 20), "url(#hull)"),
           part(chamfer(cx - DOCKN + 16, cy - DOCKN + 16, 2 * DOCKN - 32, 2 * DOCKN - 32, 12), "url(#hullDark)")]
    for hx in (cx - 84, cx + 4):              # four sealed hatches
        for hy in (cy - 84, cy + 4):
            out.append(hatch(hx, hy, 80, 80))
    out.append(docking_port(cx, cy + sg * DOCKN, sg))
    return "".join(out)


def radiator(x0, y0, x1, y1, horizontal):
    """A radiator panel: dark frame, glowing orange fins across its short side."""
    out = [part(chamfer(x0, y0, x1 - x0, y1 - y0, 12), "url(#hullDeep)")]
    out.append(f'<path d="{P([(x0 + 8, y0 + 8), (x1 - 8, y0 + 8), (x1 - 8, y1 - 8), (x0 + 8, y1 - 8)])}" fill="url(#hullDark)"/>')
    if horizontal:                            # fins run vertically along a long horizontal panel
        n = int((x1 - x0 - 32) // 15)
        for k in range(n):
            x = x0 + 18 + k * (x1 - x0 - 36) / max(1, n - 1)
            for (sw, col, op, flt) in ((2.2, "#ff9a3c", 0.7, ' filter="url(#glow3)"'), (1, "#ffc23d", 0.9, "")):
                out.append(f'<path d="M{x + OX:.1f},{y0 + 16} L{x + OX:.1f},{y1 - 16}" stroke="{col}" stroke-width="{sw}" stroke-linecap="round" opacity="{op}"{flt}/>')
    return "".join(out)


def crew_band_v(x0, y0, w, y1, nwin):
    """A vertical crew module: light hull, a column of cyan windows, a light at each end."""
    out = [part(chamfer(x0, y0, w, y1 - y0, 16), "url(#hull)")]
    out.append(part(chamfer(x0 + w / 2 - 16, y0 + 16, 32, y1 - y0 - 32, 10), "url(#hullDeep)"))
    for k in range(nwin):
        wy = y0 + 30 + k * (y1 - y0 - 60 - 16) / (nwin - 1)
        out.append(f'<rect x="{x0 + w / 2 - 7 + OX:.1f}" y="{wy:.1f}" width="14" height="16" rx="3" fill="url(#window)"/>')
        out.append(f'<path d="M{x0 + w / 2 - 4 + OX:.1f},{wy + 3:.1f} L{x0 + w / 2 - 4 + OX:.1f},{wy + 9:.1f}" stroke="#ffffff" stroke-opacity="0.8" stroke-width="1.5" stroke-linecap="round"/>')
    out.append(lamp(x0 + w / 2, y0 + 9, 5))
    out.append(lamp(x0 + w / 2, y1 - 9, 5))
    return "".join(out)




defs.append('<radialGradient id="tank" cx="35%" cy="30%" r="75%"><stop offset="0" stop-color="#f2f5f8"/>'
            '<stop offset="0.5" stop-color="#c9d1da"/><stop offset="1" stop-color="#6f7b8a"/></radialGradient>')
defs.append('<radialGradient id="dish" cx="38%" cy="34%" r="70%"><stop offset="0" stop-color="#ffffff"/>'
            '<stop offset="0.55" stop-color="#d9dee5"/><stop offset="1" stop-color="#8a95a3"/></radialGradient>')
defs.append('<radialGradient id="glass" cx="38%" cy="34%" r="70%"><stop offset="0" stop-color="#d9fdff" stop-opacity="0.9"/>'
            '<stop offset="0.6" stop-color="#7ff6ff" stop-opacity="0.55"/><stop offset="1" stop-color="#06b6d4" stop-opacity="0.6"/></radialGradient>')
defs.append('<linearGradient id="plants" x1="0" y1="0" x2="0.35" y2="1"><stop offset="0" stop-color="#8fd16a"/>'
            '<stop offset="0.5" stop-color="#4fa64a"/><stop offset="1" stop-color="#2f7d3c"/></linearGradient>')


def mirror_y(y):
    return 2 * CY - y


# ---------------- new module shapes ----------------
def tank_pod(x0, y0, w, h, n=3):
    """Fuel / gas storage: a frame holding a row of round tanks."""
    out = [part(chamfer(x0, y0, w, h, 12), "url(#hullDark)")]
    out.append(f'<path d="{P(chamfer(x0 + 6, y0 + 6, w - 12, h - 12, 8))}" fill="url(#bin)"/>')
    r = min((w - 24) / (2 * n) - 4, h / 2 - 12)
    for k in range(n):
        cx_ = x0 + 12 + (w - 24) * (k + 0.5) / n
        cy_ = y0 + h / 2
        out.append(f'<circle cx="{cx_ + OX:.1f}" cy="{cy_:.1f}" r="{r + 4:.1f}" fill="url(#hullDeep)"/>')
        out.append(f'<circle cx="{cx_ + OX:.1f}" cy="{cy_:.1f}" r="{r:.1f}" fill="url(#tank)"/>')
        out.append(f'<path d="M{cx_ - r * 0.7 + OX:.1f},{cy_:.1f} L{cx_ + r * 0.7 + OX:.1f},{cy_:.1f}" stroke="#8a95a3" stroke-width="1.5"/>')
        out.append(f'<circle cx="{cx_ + OX:.1f}" cy="{cy_:.1f}" r="{r * 0.22:.1f}" fill="url(#yellow)"/>')
        out.append(f'<circle cx="{cx_ + OX:.1f}" cy="{cy_:.1f}" r="{r:.1f}" fill="none" stroke="#ffffff" stroke-opacity="0.4" stroke-width="1.2"/>')
    return "".join(out)


def comms_module(x0, y0, w, h):
    """Communications: a base with a large dish, its feed held on three struts."""
    out = [part(chamfer(x0, y0, w, h, 14), "url(#hullDark)")]
    cx_, cy_ = x0 + w * 0.42, y0 + h / 2
    R = min(w * 0.36, h / 2 - 8)
    out.append(begin("comms-dish", (cx_ + OX, cy_)))
    out.append(f'<circle cx="{cx_ + OX:.1f}" cy="{cy_:.1f}" r="{R + 5:.1f}" fill="url(#hullDeep)"/>')
    out.append(f'<circle cx="{cx_ + OX:.1f}" cy="{cy_:.1f}" r="{R:.1f}" fill="url(#dish)"/>')
    for f in (0.72, 0.45):
        out.append(f'<circle cx="{cx_ + OX:.1f}" cy="{cy_:.1f}" r="{R * f:.1f}" fill="none" stroke="#8a95a3" stroke-width="1.2" opacity="0.7"/>')
    for a in (90, 210, 330):
        ra = np.radians(a)
        out.append(f'<path d="M{cx_ + R * 0.95 * np.cos(ra) + OX:.1f},{cy_ + R * 0.95 * np.sin(ra):.1f} L{cx_ + OX:.1f},{cy_:.1f}" stroke="#4a5563" stroke-width="2.5"/>')
    out.append(f'<circle cx="{cx_ + OX:.1f}" cy="{cy_:.1f}" r="7" fill="url(#hullDeep)"/>')
    out.append(lamp(cx_, cy_, 5))
    out.append(f'<circle cx="{cx_ + OX:.1f}" cy="{cy_:.1f}" r="{R:.1f}" fill="none" stroke="#ffffff" stroke-opacity="0.5" stroke-width="1.4"/>')
    out.append(END)
    for k in range(3):                       # equipment racks beside the dish
        out.append(f'<rect x="{x0 + w - 30 + OX:.1f}" y="{y0 + 18 + k * (h - 36) / 3 + 4:.1f}" width="16" height="{(h - 36) / 3 - 8:.1f}" rx="3" fill="#1b222c" opacity="0.85"/>')
        out.append(f'<rect x="{x0 + w - 26 + OX:.1f}" y="{y0 + 18 + k * (h - 36) / 3 + 8:.1f}" width="8" height="5" rx="2" fill="#3fe6ff" opacity="0.9"/>')
    return "".join(out)


def battery_bank(x0, y0, w, h, n=4):
    """Power storage: tall cells with cyan charge bars."""
    out = [part(chamfer(x0, y0, w, h, 12), "url(#hullDark)")]
    cw_ = (w - 24 - (n - 1) * 8) / n
    for k in range(n):
        cx0 = x0 + 12 + k * (cw_ + 8)
        out.append(part(chamfer(cx0, y0 + 12, cw_, h - 24, 6), "url(#hullDeep)"))
        segs = 5
        lit = 4 if k % 2 == 0 else 3
        out.append(begin(f"battery-{k + 1}-charge"))
        for j in range(segs):
            sy = y0 + h - 22 - (j + 1) * (h - 40) / segs
            col = "#3fe6ff" if j < lit else "#1b222c"
            out.append(f'<rect x="{cx0 + 6 + OX:.1f}" y="{sy + 2:.1f}" width="{cw_ - 12:.1f}" height="{(h - 40) / segs - 4:.1f}" rx="2" fill="{col}" opacity="{0.9 if j < lit else 0.8}"/>')
        out.append(END)
    return "".join(out)


def greenhouse(cx_, cy_, half):
    """Greenhouse: an octagonal frame with a glass dome over rings of crops."""
    out = [part(chamfer(cx_ - half, cy_ - half, 2 * half, 2 * half, half * 0.4), "url(#hull)")]
    R = half * 0.78
    out.append(f'<circle cx="{cx_ + OX}" cy="{cy_}" r="{R + 5:.1f}" fill="url(#hullDeep)"/>')
    out.append(f'<circle cx="{cx_ + OX}" cy="{cy_}" r="{R:.1f}" fill="#1b222c"/>')
    for f in (0.9, 0.68, 0.46):
        out.append(f'<circle cx="{cx_ + OX}" cy="{cy_}" r="{R * f:.1f}" fill="none" stroke="url(#plants)" stroke-width="{R * 0.14:.1f}"/>')
    for a in range(0, 360, 45):
        ra = np.radians(a)
        out.append(f'<path d="M{cx_ + R * 0.3 * np.cos(ra) + OX:.1f},{cy_ + R * 0.3 * np.sin(ra):.1f} L{cx_ + R * np.cos(ra) + OX:.1f},{cy_ + R * np.sin(ra):.1f}" stroke="#323b48" stroke-width="3"/>')
    out.append(f'<circle cx="{cx_ + OX}" cy="{cy_}" r="{R * 0.24:.1f}" fill="url(#hullDark)"/>')
    out.append(f'<circle cx="{cx_ + OX}" cy="{cy_}" r="{R:.1f}" fill="url(#glass)" opacity="0.55"/>')
    out.append(f'<path d="M{cx_ - R * 0.62 + OX:.1f},{cy_ - R * 0.35:.1f} Q{cx_ - R * 0.45 + OX:.1f},{cy_ - R * 0.7:.1f} {cx_ - R * 0.05 + OX:.1f},{cy_ - R * 0.78:.1f}" fill="none" stroke="#ffffff" stroke-opacity="0.75" stroke-width="4" stroke-linecap="round"/>')
    out.append(f'<circle cx="{cx_ + OX}" cy="{cy_}" r="{R:.1f}" fill="none" stroke="#ffffff" stroke-opacity="0.45" stroke-width="1.4"/>')
    return "".join(out)


# ======================= solar: three mirrored pairs =======================
# (name, x, base y of the top array, top of the mast, panel range of the top array, panel width); the bottom array mirrors it
FAB_TOP = CY - yo - 96 + 4
PAIRS = [
    ("bay", 444, CY - yo + 20, 300, (330, FAB_TOP - 24), 150),            # from the bay's walls, between the fabricators
    ("ring", CX - RX, CY - RY - CORNER + 10, 220, (250, 560), 150),        # from the corner nodes
    ("smelter", SM_CX, CY - 385 + 10, 210, (240, 545), 140),                 # from the refinery and the casting line
]
for (name, mx, base, top, (p0, p1), pw) in PAIRS:
    up, down = f"{name}-up", f"{name}-down"
    stage({"smelter": 3, "bay": 4, "ring": 5}[name])
    ship.append(wrap(f"solar-array-{up}", solar_array(up, mx, top, base, (p0, p1), pw=pw)
                     + wrap(f"light-solar-{up}", lamp(mx, top, 7, "lampRed")), (mx + OX, base)))
    ship.append(wrap(f"solar-array-{down}", solar_array(down, mx, mirror_y(base), mirror_y(top), (mirror_y(p1), mirror_y(p0)), pw=pw)
                     + wrap(f"light-solar-{down}", lamp(mx, mirror_y(top), 7, "lampGreen")), (mx + OX, mirror_y(base))))

stage(3)
for sg, ry0, ry1 in ((-1, CY - 160, CY - 12), (1, CY + 12, CY + 160)):   # radiators off the smelter's right face
    x0 = SM_CX + SM - 40
    rp = [(x0, ry0), (x0 + 112, ry0), (x0 + 126, ry0 + 14), (x0 + 126, ry1 - 14), (x0 + 112, ry1), (x0, ry1)]
    ship.append(part(rp, "url(#hullDeep)"))
    ship.append(f'<path d="{P([(x0 + 48, ry0 + 10), (x0 + 116, ry0 + 10), (x0 + 116, ry1 - 10), (x0 + 48, ry1 - 10)])}" fill="url(#hullDark)"/>')
    ship.append(begin(f"radiator-smelter-{VERTICAL[sg]}-glow"))
    for k in range(8):
        yy = ry0 + 20 + k * (ry1 - ry0 - 40) / 7
        ship.append(f'<path d="M{x0 + 56 + OX},{yy:.1f} L{x0 + 108 + OX},{yy:.1f}" stroke="#ff9a3c" stroke-width="2.2" stroke-linecap="round" opacity="0.7" filter="url(#glow3)"/>')
        ship.append(f'<path d="M{x0 + 56 + OX},{yy:.1f} L{x0 + 108 + OX},{yy:.1f}" stroke="#ffc23d" stroke-width="1" stroke-linecap="round" opacity="0.9"/>')
    ship.append(END)

# ======================= corridors =======================
NW, NE, SE, SW = (CX - RX, CY - RY), (CX + RX, CY - RY), (CX + RX, CY + RY), (CX - RX, CY + RY)
DM_L, DM_R = CX - DOCKN, CX + DOCKN                              # docking modules' left / right faces
BW = 44                                                          # beefy corridor half width


def beefy_corridor(xa, xb, y):
    """A wide main corridor: light hull, two walkways with cyan lights, darker edge strips with orange vents."""
    out = [part([(xa, y - BW), (xb, y - BW), (xb, y + BW), (xa, y + BW)], "url(#hull)")]
    for sg in (-1, 1):
        out.append(f'<path d="{P([(xa, y + sg * 14 - 4), (xb, y + sg * 14 - 4), (xb, y + sg * 14 + 4), (xa, y + sg * 14 + 4)])}" fill="url(#hullDeep)"/>')
        out.append(begin(f"corridor-lights-main-{VERTICAL[sg]}"))
        for x in np.arange(xa + 20, xb - 8, 40):
            out.append(f'<circle cx="{x + OX:.1f}" cy="{y + sg * 14}" r="2" fill="#3fe6ff" opacity="0.9"/>')
        out.append(END)
        e0, e1 = (y - BW + 4, y - BW + 18) if sg < 0 else (y + BW - 18, y + BW - 4)
        out.append(part([(xa + 6, e0), (xb - 6, e0), (xb - 6, e1), (xa + 6, e1)], "url(#hullDark)", 'opacity="0.75"'))
        for x in np.arange(xa + 18, xb - 34, 44):
            out.append(f'<rect x="{x + OX:.1f}" y="{(e0 + e1) / 2 - 3:.1f}" width="24" height="6" rx="3" fill="#1b222c" opacity="0.8"/>'
                       f'<rect x="{x + 2 + OX:.1f}" y="{(e0 + e1) / 2 - 1.5:.1f}" width="20" height="3" rx="1.5" fill="#ff9a3c" opacity="0.6"/>')
    seams = " ".join(f"M{x + OX:.1f},{y - 6} L{x + OX:.1f},{y + 6}" for x in np.arange(xa + 30, xb - 10, 60))
    out.append(f'<path d="{seams}" stroke="#8a95a3" stroke-width="1.5"/>')
    return "".join(out)


# radiator columns through the right-hand nodes (drawn under the corridors and nodes), mirrored top / bottom
RC_W = 84
stage(5)
for sg, y0, y1 in ((-1, CY - 700, CY - 132), (1, mirror_y(CY - 132), mirror_y(CY - 700))):
    x0 = NE[0] - RC_W / 2
    ship.append(part(chamfer(x0, y0, RC_W, y1 - y0, 14), "url(#hullDeep)"))
    ship.append(f'<path d="{P([(x0 + 9, y0 + 10), (x0 + RC_W - 9, y0 + 10), (x0 + RC_W - 9, y1 - 10), (x0 + 9, y1 - 10)])}" fill="url(#hullDark)"/>')
    ship.append(begin(f"radiator-ring-{VERTICAL[sg]}-glow"))
    for yy in np.arange(y0 + 22, y1 - 14, 15):
        for (sw, col, op, flt) in ((2.2, "#ff9a3c", 0.7, ' filter="url(#glow3)"'), (1, "#ffc23d", 0.9, "")):
            ship.append(f'<path d="M{x0 + 18 + OX:.1f},{yy:.1f} L{x0 + RC_W - 18 + OX:.1f},{yy:.1f}" stroke="{col}" stroke-width="{sw}" stroke-linecap="round" opacity="{op}"{flt}/>')
    ship.append(END)

# ---- modules that plug into corridors: drawn first, each tucks 4px under what it attaches to ----
TUCK = 4
GH = (CX + 219, CY - RY + BW + 80 - TUCK)                         # greenhouse: hangs from the beefy corridor
GH_HALF = 74
TW = 170


def crew_tower(x0, y0, w, y1):
    """A large crew tower: wide hull, two columns of windows either side of a central spine, lights on top."""
    out = [part(chamfer(x0, y0, w, y1 - y0, 22), "url(#hull)")]
    out.append(part([(x0 + w / 2 - 6, y0 + 20), (x0 + w / 2 + 6, y0 + 20), (x0 + w / 2 + 6, y1 - 10), (x0 + w / 2 - 6, y1 - 10)], "url(#hullDark)"))
    for side in (-1, 1):
        bx = x0 + w / 2 + side * (w / 4 + 2)
        out.append(part(chamfer(bx - 18, y0 + 22, 36, y1 - y0 - 40, 10), "url(#hullDeep)"))
        n = int((y1 - y0 - 80) // 26)
        out.append(begin(f"crew-windows-{HORIZONTAL[side]}"))
        for k in range(n):
            wy = y0 + 36 + k * (y1 - y0 - 80) / n
            out.append(f'<rect x="{bx - 8 + OX:.1f}" y="{wy:.1f}" width="16" height="16" rx="3" fill="url(#window)"/>')
            out.append(f'<path d="M{bx - 5 + OX:.1f},{wy + 3:.1f} L{bx - 5 + OX:.1f},{wy + 9:.1f}" stroke="#ffffff" stroke-opacity="0.8" stroke-width="1.5" stroke-linecap="round"/>')
        out.append(END)
    out.append(wrap("light-crew-left", lamp(x0 + 22, y0 + 12, 5)))
    out.append(wrap("light-crew-right", lamp(x0 + w - 22, y0 + 12, 5)))
    return "".join(out)


ship.append(crew_tower(GH[0] - TW / 2, CY - 728, TW, NE[1] - BW + TUCK))          # sits on the beefy corridor
GH_BOT = GH[1] + GH_HALF                                           # greenhouse's flat bottom edge
NECK = 18                                                          # short collar between greenhouse and comms
C_TOP = GH_BOT + NECK
ship.append(part([(GH[0] - 26, GH_BOT - TUCK), (GH[0] + 26, GH_BOT - TUCK), (GH[0] + 26, C_TOP + TUCK), (GH[0] - 26, C_TOP + TUCK)], "url(#hullDark)"))
for yy in (GH_BOT + 6, GH_BOT + 12):
    ship.append(f'<path d="M{GH[0] - 26 + OX:.1f},{yy:.1f} L{GH[0] + 26 + OX:.1f},{yy:.1f}" stroke="#1b222c" stroke-width="1.5" opacity="0.7"/>')
COMMS = (GH[0] - 70, C_TOP, 140, (CY - CW + TUCK) - C_TOP)
ship.append(comms_module(*COMMS))                                                   # between the collar and the corridor
ship.append(wrap("greenhouse", greenhouse(GH[0], GH[1], GH_HALF)))
BATT_Y0 = CY + CW - TUCK
RACK_TOP_BR = CY + RY - CW - (3 * 40 + 2 * 3 + 20)              # top edge of the bottom-right rack
ship.append(battery_bank(CX + CORE + 8, BATT_Y0, 140, RACK_TOP_BR + TUCK - BATT_Y0, 4))   # between corridor and rack

ship.append(corridor("top", NW[0], NW[1], DM_L, NW[1]))                 # top-left
ship.append(beefy_corridor(DM_R - 20, NE[0] + 10, NE[1]))        # top-right: the beefy corridor
ship.append(corridor("bottom", SW[0], SW[1], SE[0], SE[1]))                # bottom row
stage(2)
ship.append(corridor("core-top", CX, CY - CORE + 10, CX, CY - RY))           # spokes
ship.append(corridor("core-bottom", CX, CY + CORE - 10, CX, CY + RY))
stage(4)
ship.append(corridor("core-bay", X_BACK - 10, CY, CX - CORE + 10, CY))       # bay to core
stage(3)
ship.append(corridor("core-smelter", CX + CORE - 10, CY, SM_CX - SM + 20, CY))   # core to smelter
ship.append(corridor("smelter-refinery", SM_CX, CY - SM + 20, SM_CX, CY - 220))       # smelter to refinery / casting line
ship.append(corridor("smelter-casting", SM_CX, CY + SM - 20, SM_CX, CY + 220))

# ======================= inner modules =======================
TOPI, BOTI = CY - RY + CW, CY + RY - CW                          # inner edges of the top / bottom corridors
RCW = 46                                                         # container width in the corridor racks
_, rw, rh = rack_box("", 0, 0, 3, 3, cw=RCW)
stage(5)
# storage racks, each centred on its corridor segment, clear of the nodes and docking modules
for (name, x_mid, y0) in (("top-left", (NW[0] + CORNER + DM_L) / 2, TOPI), ("bottom-left", (SW[0] + CORNER + DM_L) / 2, BOTI - rh),
                          ("bottom-right", (DM_R + SE[0] - CORNER) / 2, BOTI - rh)):
    rk, _, _ = rack_box(name, x_mid - rw / 2, y0, 3, 3, cw=RCW)
    ship.append(rk)
stage(4)
# tank pods either side of the bay-to-core corridor
for sg in (-1, 1):
    y0 = (CY - CW - 70) if sg < 0 else (CY + CW)
    ship.append(tank_pod(X_BACK, y0, 230, 70, 3))
# right of the core: comms under the greenhouse, batteries under the core-to-smelter corridor

# docking terminals (under the docking modules), pointing outward
stage(2)
ship.append(terminal(CX, CY - RY - DOCKN, -1))
ship.append(terminal(CX, CY + RY + DOCKN, 1))

# ======================= construction (left): bay, fabricators of two sizes =======================
stage(4)
for sg in (-1, 1):
    fy0 = FAB_TOP if sg < 0 else (CY + yo - 4)
    ship.append(fabricator(f"{VERTICAL[sg]}-large", X_OPEN + 36, fy0, 240, 96))
    ship.append(fabricator(f"{VERTICAL[sg]}-small", 444 + 44, fy0, X_BACK - 444 - 44 - 30, 96))
U = [(X_OPEN, CY - yo + 18), (X_OPEN + 18, CY - yo), (X_BACK, CY - yo), (X_BACK, CY + yo), (X_OPEN + 18, CY + yo),
     (X_OPEN, CY + yo - 18), (X_OPEN, CY + yi), (X_IN, CY + yi), (X_IN, CY - yi), (X_OPEN, CY - yi)]
ship.append(part(U, "url(#hull)"))
floor = [(X_OPEN, CY - yi), (X_IN, CY - yi), (X_IN, CY + yi), (X_OPEN, CY + yi)]
ship.append(f'<path d="{P(floor)}" fill="url(#deck)"/>')
seams = [f"M{x + OX:.1f},{CY - yi} L{x + OX:.1f},{CY + yi}" for x in np.arange(X_OPEN + 50, X_IN - 1, 50)]
seams += [f"M{X_OPEN + OX},{y:.1f} L{X_IN + OX},{y:.1f}" for y in np.arange(CY - yi + 38, CY + yi - 1, 38)]
ship.append(f'<path d="{" ".join(seams)}" stroke="#1b222c" stroke-width="1.5" opacity="0.7"/>')
ship.append(f'<path d="{" ".join(seams)}" stroke="#6f7b8a" stroke-width="1" opacity="0.35" transform="translate(1.5,1.5)"/>')
ship.append(f'<path d="M{X_OPEN + OX},{CY - yi + 4} L{X_IN + OX},{CY - yi + 4}" stroke="#05070d" stroke-opacity="0.45" stroke-width="8"/>')
for k in range(9):
    if k == 4:
        continue
    yy = CY - yi + 14 + k * (2 * yi - 28) / 8
    ship.append(f'<path d="{P([(X_OPEN + 4, yy - 6), (X_OPEN + 12, yy - 6), (X_OPEN + 12, yy + 6), (X_OPEN + 4, yy + 6)])}" fill="url(#yellow)"/>')
for sg in (-1, 1):
    r0, r1 = CY + sg * (yi + 4), CY + sg * (yi + 14)
    ship.append(f'<path d="{P([(X_OPEN + 20, min(r0, r1)), (X_IN, min(r0, r1)), (X_IN, max(r0, r1)), (X_OPEN + 20, max(r0, r1))])}" fill="url(#hullDeep)"/>')
    for n, tx in enumerate((X_IN - BAY_IN_L * 0.3, X_IN - BAY_IN_L * 0.62), 1):
        ship.append(begin(f"crane-{VERTICAL[sg]}-{n}", (tx + OX, (r0 + r1) / 2)))
        ship.append(part(chamfer(tx - 18, min(r0, r1) - 6, 36, 22, 5), "url(#yellow)"))
        ship.append(f'<circle cx="{tx + OX:.1f}" cy="{(r0 + r1) / 2:.1f}" r="3" fill="#323b48"/>')
        ship.append(END)
    ship.append(begin(f"bay-lights-{VERTICAL[sg]}"))
    for k in range(7):
        ship.append(lamp(X_IN - 40 - k * (BAY_IN_L - 80) / 6, CY + sg * (yi + 26), 4.5))
    ship.append(END)
    for k in range(3):
        hx = X_OPEN + 24 + k * 10
        ship.append(f'<path d="{P([(hx, CY + sg * (yi + 18) - 5), (hx + 5, CY + sg * (yi + 18) - 5), (hx + 5, CY + sg * (yi + 18) + 5), (hx, CY + sg * (yi + 18) + 5)])}" fill="url(#yellow)"/>')
    ship.append(wrap(f"light-bay-{VERTICAL[sg]}", lamp(X_OPEN + 6, CY + sg * (yi + 19), 8, "lampGreen")))
for k in range(-3, 4):
    yy = CY + k * 34
    ship.append(f'<rect x="{X_IN + 8 + OX}" y="{yy - 3}" width="22" height="6" rx="3" fill="#1b222c" opacity="0.8"/>'
                f'<rect x="{X_IN + 10 + OX}" y="{yy - 1.5}" width="18" height="3" rx="1.5" fill="#ff9a3c" opacity="0.6"/>')
BL, BH2 = round(1300 * S), round(700 * S) / 2
b_back = X_IN - 22
b_front = b_back - BL
brk = []
for (x, y, dx, dy) in [(b_back, CY - BH2, -1, 1), (b_front, CY - BH2, 1, 1), (b_back, CY + BH2, -1, -1), (b_front, CY + BH2, 1, -1)]:
    brk.append(f"M{x + dx * 26 + OX:.1f},{y:.1f} L{x + OX:.1f},{y:.1f} L{x + OX:.1f},{y + dy * 26:.1f}")
ship.append(f'<path d="{" ".join(brk)}" fill="none" stroke="#f2b632" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" opacity="0.85"/>')
ship.append(begin("departure-lane"))
for k in range(12):
    x = b_front - 26 - k * 26
    if x < 4:
        break
    ship.append(f'<rect x="{x + OX:.1f}" y="{CY - 2}" width="14" height="4" rx="2" fill="#3fe6ff" opacity="{max(0.12, 0.7 - k * 0.12):.2f}"/>')
ship.append(END)
for cx_ in (b_back - BL * 0.2, b_back - BL * 0.5, b_back - BL * 0.8):
    ship.append(part(chamfer(cx_ - 16, CY - 46, 32, 92, 8), "url(#hullDark)"))
    for sg in (-1, 1):
        ship.append(part([(cx_ - 12, CY + sg * 30), (cx_ + 12, CY + sg * 30), (cx_ + 12, CY + sg * 40), (cx_ - 12, CY + sg * 40)], "url(#yellow)"))
    ship.append(f'<path d="M{cx_ + OX:.1f},{CY - 22} L{cx_ + OX:.1f},{CY + 22}" stroke="#1b222c" stroke-width="3" stroke-linecap="round" opacity="0.6"/>')
robot = 0
for rx_ in (b_back - BL * 0.32, b_back - BL * 0.68):
    for sg in (-1, 1):
        robot += 1
        ship.append(begin(f"robot-{robot}"))
        base = (rx_, CY + sg * (yi - 22))
        elbow = (rx_ + 26, CY + sg * (yi - 62))
        tipp = (rx_ - 8, CY + sg * (yi - 92))
        ship.append(part(chamfer(base[0] - 20, base[1] - 14, 40, 28, 6), "url(#hullDeep)"))
        ship.append(begin(f"robot-{robot}-arm", (base[0] + OX, base[1])))
        ship.append(part(seg_poly(base, elbow, 14), "url(#hull)"))
        ship.append(joint(base, 11))
        ship.append(begin(f"robot-{robot}-forearm", (elbow[0] + OX, elbow[1])))
        ship.append(part(seg_poly(elbow, tipp, 10), "url(#hull)"))
        ship.append(joint(elbow, 8))
        ship.append(begin(f"robot-{robot}-torch", (tipp[0] + OX, tipp[1])))
        ship.append(f'<circle cx="{tipp[0] + OX:.1f}" cy="{tipp[1]:.1f}" r="9" fill="#3fe6ff" opacity="0.55" filter="url(#glow3)"/>')
        ship.append(lamp(tipp[0], tipp[1], 6))
        ship.append(END * 4)
for sg in (-1, 1):
    ship.append(begin(f"crates-{VERTICAL[sg]}"))
    for (dx, dy, m) in [(0, 0, "url(#steel)"), (34, 0, "url(#rust)"), (0, 28, "url(#rust)"), (34, 28, "url(#steel)")]:
        x0 = b_back - BL * 0.5 - 32 + dx
        y0 = (CY - yi + 10 + dy) if sg < 0 else (CY + yi - 10 - dy - 24)
        ship.append(part(chamfer(x0, y0, 30, 24, 4), m))
        ship.append(f'<path d="M{x0 + 5 + OX},{y0 + 12:.1f} L{x0 + 25 + OX},{y0 + 12:.1f}" stroke="#ffffff" stroke-opacity="0.45" stroke-width="1"/>')
    ship.append(END)

for sg in (-1, 1):                           # solar gimbals on the bay walls
    ship.append(joint((444, CY + sg * (yo - 19)), 14))

# ======================= smelting and refining (right) =======================
RB_X0, RB_X1 = SM_CX - 165, SM_CX + 165
stage(3)
ship.append(crucible_block(RB_X0, CY - 385, RB_X1, CY - 215, 3))
ship.append(casting_line(RB_X0, CY + 215, RB_X1, CY + 385, 5))
for sg in (-1, 1):
    ship.append(joint((SM_CX, CY + sg * (385 - 12)), 14))      # solar gimbals on the refinery / casting line
ship.append(part(chamfer(SM_CX - SM, CY - SM, 2 * SM, 2 * SM, 70), "url(#hull)"))
ship.append(part(chamfer(SM_CX - SM + 22, CY - SM + 22, 2 * SM - 44, 2 * SM - 44, 58), "url(#hullDark)"))
ship.append(vents_on_diagonals(SM_CX, CY, 120))
ship.append(furnace_core("furnace", SM_CX, CY, 86, 74, 64))

# ======================= nodes, docking modules, core =======================
stage(5)
for name, (nx, ny) in (("top-left", NW), ("top-right", NE), ("bottom-right", SE), ("bottom-left", SW)):
    ship.append(junction(name, nx, ny, CORNER, 22))
stage(2)
ship.append(docking_module(CX, CY - RY, -1))
ship.append(docking_module(CX, CY + RY, 1))
stage(1)
ship.append(part(chamfer(CX - CORE, CY - CORE, 2 * CORE, 2 * CORE, 50), "url(#hull)"))
ship.append(part(chamfer(CX - CORE + 18, CY - CORE + 18, 2 * CORE - 36, 2 * CORE - 36, 40), "url(#hullDark)"))
ship.append(vents_on_diagonals(CX, CY, 96))
ship.append(begin("core", (CX + OX, CY)))
ship.append(f'<circle cx="{CX + OX}" cy="{CY}" r="66" fill="url(#hullDeep)"/>')
ship.append(begin("core-glow", (CX + OX, CY)))
ship.append(f'<circle cx="{CX + OX}" cy="{CY}" r="50" fill="none" stroke="#3fe6ff" stroke-width="10" opacity="0.5" filter="url(#glow3)"/>')
ship.append(f'<circle cx="{CX + OX}" cy="{CY}" r="50" fill="none" stroke="#bff9ff" stroke-width="3.5"/>')
ship.append(f'<circle cx="{CX + OX}" cy="{CY}" r="24" fill="url(#lamp)"/>')
ship.append(END)
ship.append(begin("core-ring", (CX + OX, CY)))
for a in range(0, 360, 30):
    ra = np.radians(a)
    ship.append(f'<path d="M{CX + OX + 57 * np.cos(ra):.1f},{CY + 57 * np.sin(ra):.1f} L{CX + OX + 66 * np.cos(ra):.1f},{CY + 66 * np.sin(ra):.1f}" stroke="#1b222c" stroke-width="4"/>')
ship.append(END)
ship.append(f'<circle cx="{CX + OX}" cy="{CY}" r="66" fill="none" stroke="#ffffff" stroke-opacity="0.35" stroke-width="1.4"/>')
ship.append(END * 2)                       # the core and its stage

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" shape-rendering="geometricPrecision">
  <title>Mega station (concept)</title>
  <defs>{"".join(defs)}</defs>
  {"".join(bg)}
  {wrap("station", "".join(ship), (CX, CY))}
</svg>
'''
save("MegaStation.svg", svg)
