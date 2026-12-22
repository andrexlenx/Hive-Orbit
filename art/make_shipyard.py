"""Orbit style: shipyard with a construction bay, a docking terminal, storage and solar panels, top view."""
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


bg.append(begin("distant-asteroids") + asteroid(1500, 170, 22, 4) + asteroid(1470, 1050, 18, 5) + asteroid(960, 110, 14, 6) + asteroid(1040, 1125, 18, 7) + END + END)

# ---------------- geometry ----------------
# Same scale as the smelting station: S = 0.38 of the hauler's scale.
S = 0.38
CY = 600
ship = []
GAP = round(326 * S)                         # docking slot: identical to the station's terminals
SEG_W = 40
SEG_L = round(870 * S)

HUB_CX, HUB = 560, 160                       # fabrication hub (octagon)
BAY_X0 = HUB_CX + HUB                        # back of the construction bay touches the hub
WALL = 38                                    # bay wall thickness (100 hauler units)
BAY_IN_L = round(1580 * S)                   # interior length: hauler 1224 / miner 1147 long + clearance
BAY_IN_H = round(800 * S)                    # interior width: miner with legs ~604 / hauler 444 wide + clearance
BAY_X1 = BAY_X0 + WALL + BAY_IN_L            # open end
MAST_X = 210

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


# ---------------- solar array (mast drawn under the spine) ----------------
ship.append(begin("solar-array", (MAST_X + OX, CY)))
panel = 0
ship.append(part([(MAST_X - 8, 128), (MAST_X + 8, 128), (MAST_X + 8, H - 128), (MAST_X - 8, H - 128)], "url(#hullDark)"))
for (y0, y1) in ((140, 532), (H - 532, H - 140)):
    for (x0, x1) in ((MAST_X - 152, MAST_X - 14), (MAST_X + 14, MAST_X + 152)):
        panel += 1
        ship.append(begin(f"solar-array-panel-{panel}", ((x1 if x1 < MAST_X else x0) + OX, (y0 + y1) / 2)))
        ship.append(part([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], "url(#hullDeep)"))
        ix0, iy0, ix1, iy1 = x0 + 5, y0 + 5, x1 - 5, y1 - 5
        ship.append(f'<path d="{P([(ix0, iy0), (ix1, iy0), (ix1, iy1), (ix0, iy1)])}" fill="url(#panelGrid)"/>')
        grid = [f"M{ix0 + (ix1 - ix0) * k / 4 + OX:.1f},{iy0} L{ix0 + (ix1 - ix0) * k / 4 + OX:.1f},{iy1}" for k in range(1, 4)]
        grid += [f"M{ix0 + OX},{iy0 + (iy1 - iy0) * k / 10:.1f} L{ix1 + OX},{iy0 + (iy1 - iy0) * k / 10:.1f}" for k in range(1, 10)]
        ship.append(f'<path d="{" ".join(grid)}" stroke="#9fdcff" stroke-opacity="0.22" stroke-width="1"/>')
        ship.append(f'<path d="{P([(ix0, iy0), (ix0 + (ix1 - ix0) * 0.75, iy0), (ix0, iy0 + (iy1 - iy0) * 0.35)])}" fill="#ffffff" opacity="0.10"/>')
        ship.append(END)
    for yy in (y0 + 40, (y0 + y1) / 2, y1 - 40):
        ship.append(f'<path d="M{MAST_X - 14 + OX},{yy:.1f} L{MAST_X + 14 + OX},{yy:.1f}" stroke="#4a5563" stroke-width="5"/>')
ship.append(wrap("light-solar-up", lamp(MAST_X, 128, 7, "lampRed")))
ship.append(wrap("light-solar-down", lamp(MAST_X, H - 128, 7, "lampGreen")))
ship.append(END)

# --- chassis: one continuous hull under the hub, joining the terminal, the rack and the bay ---
_hx0, _hx1 = HUB_CX - HUB, HUB_CX + HUB
_ytop, _ybot = CY - HUB, CY + HUB
_rr0, _rr1 = HUB_CX - 88, HUB_CX + 88                  # storage rack's sides
_bay_top = CY - (round(800 * S) / 2 + WALL)
LOW_BOT = CY + HUB + 66                                # bottom edge of the thickened lower bay wall
# brace at the outer side of the terminal's left segment: base on the hub's top edge, drawn under it
ship.append(part([(HUB_CX - GAP / 2 - SEG_W, _ytop), (HUB_CX - GAP / 2 - SEG_W - 40, _ytop), (HUB_CX - GAP / 2 - SEG_W, _ytop - 40)], "url(#hull)"))
ship.append(part([(_hx0, _ytop), (BAY_X0 - 8, _ytop), (BAY_X0 - 8, _ybot), (_hx0, _ybot)], "url(#hull)"))


def gusset(corner, dx, dy, leg=40):
    """A 45-degree brace filling an inside corner: right angle at `corner`, legs along +dx and +dy."""
    x, y = corner
    return part([(x, y), (x + dx * leg, y), (x, y + dy * leg)], "url(#hull)")


ship.append(gusset((_hx0, CY - 44), -1, -1))           # chassis meets the spine, above
ship.append(gusset((_hx0, CY + 44), -1, 1))            # and below
ship.append(gusset((_rr0, _ybot), -1, 1))              # chassis meets the storage rack (left side)
ship.append(gusset((_rr1, LOW_BOT), 1, 1))             # lower bay wall meets the storage rack (right side)
# braces at the base of the docking terminal's segments
TERM_R = HUB_CX + GAP / 2 + SEG_W                     # outer edge of the terminal's right segment
ship.append(part([(TERM_R, _bay_top), (TERM_R + 40, _bay_top), (TERM_R, _bay_top - 40)], "url(#hull)"))

# ---------------- docking terminal (top) and storage rack (bottom), both under the hub ----------------
ship.append(terminal(HUB_CX, CY - HUB, -1))
RW_COLS, RW_ROWS, CW_, CH_, CG = 3, 6, 50, 40, 3
rack_w = RW_COLS * CW_ + (RW_COLS - 1) * CG + 20
rack_h = RW_ROWS * CH_ + (RW_ROWS - 1) * CG + 20
rx0, ry0 = HUB_CX - rack_w / 2, CY + HUB - 30
rack = chamfer(rx0, ry0, rack_w, rack_h + 48, 14)
ship.append(part(rack, "url(#hullDark)"))
ship.append(f'<path d="{P(chamfer(rx0 + 6, ry0 + 36, rack_w - 12, rack_h - 12, 9))}" fill="url(#bin)"/>')
for r_ in range(RW_ROWS):
    for c_ in range(RW_COLS):
        x0 = rx0 + 10 + c_ * (CW_ + CG)
        y0 = ry0 + 40 + r_ * (CH_ + CG)
        ship.append(wrap(f"rack-container-{r_ * RW_COLS + c_ + 1}", container(x0, y0, CW_, CH_, "url(#rust)" if (r_ + c_) % 2 == 0 else "url(#steel)"), (x0 + CW_ / 2 + OX, y0 + CH_ / 2)))
for k in range(3):                           # yellow hazard blocks at the rack's far end
    bx = HUB_CX - 17 + k * 12
    by = ry0 + rack_h + 36
    ship.append(f'<path d="{P([(bx, by - 4), (bx + 6, by - 4), (bx + 6, by + 4), (bx, by + 4)])}" fill="url(#yellow)"/>')

# ---------------- spine from the solar array to the hub ----------------
ship.append(part(chamfer(MAST_X - 30, CY - 44, HUB_CX - MAST_X, 88, 16), "url(#hull)"))
for sg in (-1, 1):
    y_out, y_in = CY + sg * 39, CY + sg * 25
    ship.append(part([(250, min(y_out, y_in)), (HUB_CX - HUB - 10, min(y_out, y_in)), (HUB_CX - HUB - 10, max(y_out, y_in)), (250, max(y_out, y_in))], "url(#hullDark)", 'opacity="0.7"'))
    for x in range(262, HUB_CX - HUB - 40, 46):
        yy = CY + sg * 32
        ship.append(f'<rect x="{x + OX}" y="{yy - 3}" width="26" height="6" rx="3" fill="#1b222c" opacity="0.75"/>')
        ship.append(f'<rect x="{x + 2 + OX}" y="{yy - 1.5}" width="22" height="3" rx="1.5" fill="#ff9a3c" opacity="0.55"/>')
ship.append(joint((MAST_X, CY), 22))

# --- crew module (cosmetic), hung directly under the thickened lower bay wall ---
_mod_top = LOW_BOT - 8
MODX0, MODX1, MODH = BAY_X0 + 80, BAY_X1 - 80, 92
for n, cxr in enumerate((MODX0 + 130, MODX1 - 130), 1):   # radiator panels hanging below the module
    rp = [(cxr - 66, _mod_top + MODH - 10), (cxr + 66, _mod_top + MODH - 10), (cxr + 66, _mod_top + MODH + 150),
          (cxr + 52, _mod_top + MODH + 164), (cxr - 52, _mod_top + MODH + 164), (cxr - 66, _mod_top + MODH + 150)]
    ship.append(part(rp, "url(#hullDeep)"))
    ship.append(f'<path d="{P([(cxr - 58, _mod_top + MODH), (cxr + 58, _mod_top + MODH), (cxr + 58, _mod_top + MODH + 146), (cxr - 58, _mod_top + MODH + 146)])}" fill="url(#hullDark)"/>')
    ship.append(begin(f"radiator-{n}-glow"))
    for k in range(9):
        yy = _mod_top + MODH + 12 + k * 15
        ship.append(f'<path d="M{cxr - 50 + OX},{yy} L{cxr + 50 + OX},{yy}" stroke="#ff9a3c" stroke-width="2.2" stroke-linecap="round" opacity="0.7" filter="url(#glow3)"/>')
        ship.append(f'<path d="M{cxr - 50 + OX},{yy} L{cxr + 50 + OX},{yy}" stroke="#ffc23d" stroke-width="1" stroke-linecap="round" opacity="0.9"/>')
    ship.append(END)
c = 26                                               # square top (it meets the wall), chamfered bottom corners
mod = [(MODX0, _mod_top), (MODX1, _mod_top), (MODX1, _mod_top + MODH - c), (MODX1 - c, _mod_top + MODH),
       (MODX0 + c, _mod_top + MODH), (MODX0, _mod_top + MODH - c)]
ship.append(part(mod, "url(#hull)"))
ship.append(gusset((MODX0, LOW_BOT), -1, 1))           # braces where the module meets the wall
ship.append(gusset((MODX1, LOW_BOT), 1, 1))
ship.append(part(chamfer(MODX0 + 20, _mod_top + 30, MODX1 - MODX0 - 40, 32, 10), "url(#hullDeep)"))   # window band
nwin = 16
ship.append(begin("crew-windows"))
for k in range(nwin):
    wx = MODX0 + 34 + k * (MODX1 - MODX0 - 68 - 16) / (nwin - 1)
    ship.append(f'<rect x="{wx + OX:.1f}" y="{_mod_top + 39}" width="16" height="14" rx="3" fill="url(#window)"/>')
    ship.append(f'<path d="M{wx + 3 + OX:.1f},{_mod_top + 42} L{wx + 9 + OX:.1f},{_mod_top + 42}" stroke="#ffffff" stroke-opacity="0.8" stroke-width="1.5" stroke-linecap="round"/>')
ship.append(END)
for sg in (-1, 1):
    ship.append(wrap(f"light-crew-{HORIZONTAL[sg]}", lamp(MODX0 + 12 if sg < 0 else MODX1 - 12, _mod_top + MODH / 2, 6)))

# ---------------- construction bay: a U open to the right, so finished ships fly straight out ----------------
yi, yo = BAY_IN_H / 2, BAY_IN_H / 2 + WALL
bx0, bxi, bx1 = BAY_X0 - 10, BAY_X0 + WALL, BAY_X1
# the lower wall is thickened down to the crew module and runs left to the storage rack;
# the upper wall runs left until it meets the docking terminal's right segment
U = [(TERM_R, CY - yo), (bx1 - 18, CY - yo), (bx1, CY - yo + 18), (bx1, CY - yi), (bxi, CY - yi), (bxi, CY + yi),
     (bx1, CY + yi), (bx1, LOW_BOT - 18), (bx1 - 18, LOW_BOT), (_rr1, LOW_BOT), (_rr1, _ybot), (bx0, _ybot), (bx0, _ytop), (TERM_R, _ytop)]
ship.append(part(U, "url(#hull)"))
# a dark strip with orange-glowing vents along the thick lower wall
_sy0, _sy1 = CY + yo + 4, LOW_BOT - 8
ship.append(part([(_rr1 + 16, _sy0), (bx1 - 40, _sy0), (bx1 - 40, _sy1), (_rr1 + 16, _sy1)], "url(#hullDark)", 'opacity="0.7"'))
for x in range(int(_rr1) + 30, int(bx1) - 70, 46):
    yy = (_sy0 + _sy1) / 2
    ship.append(f'<rect x="{x + OX}" y="{yy - 3:.1f}" width="26" height="6" rx="3" fill="#1b222c" opacity="0.75"/>')
    ship.append(f'<rect x="{x + 2 + OX}" y="{yy - 1.5:.1f}" width="22" height="3" rx="1.5" fill="#ff9a3c" opacity="0.55"/>')
# --- the bay floor: a dark deck with plate seams ---
defs.append('<linearGradient id="deck" x1="0" y1="0" x2="0.35" y2="1"><stop offset="0" stop-color="#4a5563"/>'
            '<stop offset="0.6" stop-color="#3a4452"/><stop offset="1" stop-color="#2a3340"/></linearGradient>')
floor = [(bxi, CY - yi), (bx1, CY - yi), (bx1, CY + yi), (bxi, CY + yi)]
ship.append(f'<path d="{P(floor)}" fill="url(#deck)"/>')
seams = []
for x in np.arange(bxi + 50, bx1 - 1, 50):
    seams.append(f"M{x + OX:.1f},{CY - yi} L{x + OX:.1f},{CY + yi}")
for y in np.arange(CY - yi + 38, CY + yi - 1, 38):
    seams.append(f"M{bxi + OX},{y:.1f} L{bx1 + OX},{y:.1f}")
ship.append(f'<path d="{" ".join(seams)}" stroke="#1b222c" stroke-width="1.5" opacity="0.7"/>')
ship.append(f'<path d="{" ".join(seams)}" stroke="#6f7b8a" stroke-width="1" opacity="0.35" transform="translate(1.5,1.5)"/>')
# shadow cast onto the floor by the walls on the lit (top and back) sides
ship.append(f'<path d="M{bxi + OX},{CY - yi + 4} L{bx1 + OX},{CY - yi + 4} M{bxi + 4 + OX},{CY - yi} L{bxi + 4 + OX},{CY + yi}" stroke="#05070d" stroke-opacity="0.45" stroke-width="8"/>')
# yellow hazard blocks along the floor's edge at the open end
for k in range(9):
    if k == 4:
        continue                             # leave the departure lane clear
    yy = CY - yi + 14 + k * (2 * yi - 28) / 8
    ship.append(f'<path d="{P([(bx1 - 12, yy - 6), (bx1 - 4, yy - 6), (bx1 - 4, yy + 6), (bx1 - 12, yy + 6)])}" fill="url(#yellow)"/>')

for sg in (-1, 1):
    # crane rail along the inner edge of each side wall, with two yellow crane trolleys
    r0, r1 = (CY + sg * yi + sg * 4, CY + sg * yi + sg * 14)
    ship.append(f'<path d="{P([(bxi, min(r0, r1)), (bx1 - 20, min(r0, r1)), (bx1 - 20, max(r0, r1)), (bxi, max(r0, r1))])}" fill="url(#hullDeep)"/>')
    for n, tx in enumerate((bxi + BAY_IN_L * 0.3, bxi + BAY_IN_L * 0.62), 1):
        ship.append(begin(f"crane-{VERTICAL[sg]}-{n}", (tx + OX, (r0 + r1) / 2)))
        tr = chamfer(tx - 18, min(r0, r1) - 6, 36, 22, 5)
        ship.append(part(tr, "url(#yellow)"))
        ship.append(f'<circle cx="{tx + OX:.1f}" cy="{(r0 + r1) / 2:.1f}" r="3" fill="#323b48"/>')
        ship.append(END)
    # guide lights along the outer half of each wall
    ship.append(begin(f"bay-lights-{VERTICAL[sg]}"))
    for k in range(7):
        lx = bxi + 40 + k * (BAY_IN_L - 80) / 6
        ship.append(lamp(lx, CY + sg * (yi + 26), 4.5))
    ship.append(END)
    # yellow hazard blocks and a beacon at each open tip
    for k in range(3):
        hx = bx1 - 34 + k * 10
        ship.append(f'<path d="{P([(hx, CY + sg * (yi + 18) - 5), (hx + 5, CY + sg * (yi + 18) - 5), (hx + 5, CY + sg * (yi + 18) + 5), (hx, CY + sg * (yi + 18) + 5)])}" fill="url(#yellow)"/>')
    ship.append(wrap(f"light-bay-{VERTICAL[sg]}", lamp(bx1 - 6, CY + sg * (yi + 19), 8, "lampGreen")))
# back wall: vents
for k in range(-3, 4):
    yy = CY + k * 34
    ship.append(f'<rect x="{bx0 + 16 + OX}" y="{yy - 3}" width="22" height="6" rx="3" fill="#1b222c" opacity="0.8"/>'
                f'<rect x="{bx0 + 18 + OX}" y="{yy - 1.5}" width="18" height="3" rx="1.5" fill="#ff9a3c" opacity="0.6"/>')
# berth markings: yellow corner brackets where a ship is built, and a cyan departure lane out of the bay
BL, BH2 = round(1300 * S), round(700 * S) / 2
bxs = bxi + 22
brk = []
for (x, y, dx, dy) in [(bxs, CY - BH2, 1, 1), (bxs + BL, CY - BH2, -1, 1), (bxs, CY + BH2, 1, -1), (bxs + BL, CY + BH2, -1, -1)]:
    brk.append(f"M{x + dx * 26 + OX:.1f},{y:.1f} L{x + OX:.1f},{y:.1f} L{x + OX:.1f},{y + dy * 26:.1f}")
ship.append(f'<path d="{" ".join(brk)}" fill="none" stroke="#f2b632" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" opacity="0.85"/>')
lane = []
for k in range(14):
    x = bxs + BL + 12 + k * 26
    if x > W - 10:
        break
    lane.append(f'<rect x="{x + OX:.1f}" y="{CY - 2}" width="14" height="4" rx="2" fill="#3fe6ff" opacity="{max(0.08, 0.7 - k * 0.07):.2f}"/>')
ship.append(wrap("departure-lane", "".join(lane)))

# --- building equipment on the floor ---
# ship cradle: three supports along the centre line, where a ship rests while it is built
for cx_ in (bxs + BL * 0.2, bxs + BL * 0.5, bxs + BL * 0.8):
    ship.append(part(chamfer(cx_ - 16, CY - 46, 32, 92, 8), "url(#hullDark)"))
    for sg in (-1, 1):
        ship.append(part([(cx_ - 12, CY + sg * 30), (cx_ + 12, CY + sg * 30), (cx_ + 12, CY + sg * 40), (cx_ - 12, CY + sg * 40)], "url(#yellow)"))
    ship.append(f'<path d="M{cx_ + OX:.1f},{CY - 22} L{cx_ + OX:.1f},{CY + 22}" stroke="#1b222c" stroke-width="3" stroke-linecap="round" opacity="0.6"/>')


def seg_poly(p0, p1, w, c=4):
    p0, p1 = np.array(p0, float), np.array(p1, float)
    d = (p1 - p0) / np.linalg.norm(p1 - p0)
    n = np.array([-d[1], d[0]]) * w / 2
    return [tuple(p0 + n + d * c), tuple(p1 + n - d * c), tuple(p1 + n * 0.6), tuple(p1 - n * 0.6),
            tuple(p1 - n - d * c), tuple(p0 - n + d * c), tuple(p0 - n * 0.6), tuple(p0 + n * 0.6)]


# welding robots: base bearing near the wall, two-segment arm, glowing tip aimed at the build area
robot = 0
for rx_ in (bxs + BL * 0.32, bxs + BL * 0.68):
    for sg in (-1, 1):
        robot += 1
        ship.append(begin(f"robot-{robot}"))
        base = (rx_, CY + sg * (yi - 22))
        elbow = (rx_ - 26, CY + sg * (yi - 62))
        tipp = (rx_ + 8, CY + sg * (yi - 92))
        ship.append(part(chamfer(base[0] - 20, base[1] - 14, 40, 28, 6), "url(#hullDeep)"))      # floor mount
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

# parts crates: two stacks against the side walls, between the welding robots
for sg in (-1, 1):
    ship.append(begin(f"crates-{VERTICAL[sg]}"))
    for k, (dx, dy, w, h, m) in enumerate([(0, 0, 30, 24, "url(#steel)"), (34, 0, 30, 24, "url(#rust)"), (0, 28, 30, 24, "url(#rust)"), (34, 28, 30, 24, "url(#steel)")]):
        x0 = bxs + BL * 0.5 - 32 + dx
        y0 = (CY - yi + 10 + dy) if sg < 0 else (CY + yi - 10 - dy - h)
        ship.append(part(chamfer(x0, y0, w, h, 4), m))
        ship.append(f'<path d="M{x0 + 5 + OX},{y0 + h / 2:.1f} L{x0 + w - 5 + OX},{y0 + h / 2:.1f}" stroke="#ffffff" stroke-opacity="0.45" stroke-width="1"/>')
    ship.append(END)


# ---------------- fabrication hub ----------------
hub = chamfer(HUB_CX - HUB, CY - HUB, 2 * HUB, 2 * HUB, 56)
ship.append(part(hub, "url(#hull)"))
ship.append(part(chamfer(HUB_CX - HUB + 20, CY - HUB + 20, 2 * HUB - 40, 2 * HUB - 40, 46), "url(#hullDark)"))
for ang in (45, 135, 225, 315):
    g = []
    for k in (-2, -1, 0, 1, 2):
        g.append(f'<rect x="-13" y="{k * 12 - 3}" width="26" height="6" rx="3" fill="#1b222c" opacity="0.85"/>'
                 f'<rect x="-11" y="{k * 12 - 1.5}" width="22" height="3" rx="1.5" fill="#ff9a3c" opacity="0.75"/>')
    gx, gy = HUB_CX + 108 * np.cos(np.radians(ang)) + OX, CY + 108 * np.sin(np.radians(ang))
    ship.append(f'<g transform="translate({gx:.1f},{gy:.1f}) rotate({ang + 90})">{"".join(g)}</g>')
# power core: cyan, like the ships' reactors
ship.append(begin("core", (HUB_CX + OX, CY)))
ship.append(f'<circle cx="{HUB_CX + OX}" cy="{CY}" r="74" fill="url(#hullDeep)"/>')
ship.append(begin("core-glow", (HUB_CX + OX, CY)))
ship.append(f'<circle cx="{HUB_CX + OX}" cy="{CY}" r="56" fill="none" stroke="#3fe6ff" stroke-width="10" opacity="0.5" filter="url(#glow3)"/>')
ship.append(f'<circle cx="{HUB_CX + OX}" cy="{CY}" r="56" fill="none" stroke="#bff9ff" stroke-width="3.5"/>')
ship.append(f'<circle cx="{HUB_CX + OX}" cy="{CY}" r="26" fill="url(#lamp)"/>')
ship.append(END)
ship.append(begin("core-ring", (HUB_CX + OX, CY)))
for a in range(0, 360, 30):
    ra = np.radians(a)
    ship.append(f'<path d="M{HUB_CX + OX + 64 * np.cos(ra):.1f},{CY + 64 * np.sin(ra):.1f} L{HUB_CX + OX + 74 * np.cos(ra):.1f},{CY + 74 * np.sin(ra):.1f}" stroke="#1b222c" stroke-width="4"/>')
ship.append(END)
ship.append(f'<circle cx="{HUB_CX + OX}" cy="{CY}" r="74" fill="none" stroke="#ffffff" stroke-opacity="0.35" stroke-width="1.4"/>')
ship.append(END)
ship.append(docking_port(HUB_CX, CY - HUB, -1))

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" shape-rendering="geometricPrecision">
  <title>Shipyard</title>
  <defs>{"".join(defs)}</defs>
  {"".join(bg)}
  {wrap("station", "".join(ship), (W / 2, CY))}
</svg>
'''
save("Shipyard.svg", svg)
