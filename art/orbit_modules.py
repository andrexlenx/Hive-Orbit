"""Modules of the MegaStations, for the drawings of all the levels.

`at(place, svg)` adds the place to every part name, so that a module can be used more than once."""
import re

import numpy as np

from orbit_parts import END, HORIZONTAL, VERTICAL, begin, wrap


rng = np.random.default_rng(42)
L = np.array([-0.6, -0.8])          # light comes from the upper left (SVG y down)
L = L / np.linalg.norm(L)
defs = []


def P(pts):
    return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + "Z"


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
        seg = f"M{x1:.1f},{y1:.1f} L{x2:.1f},{y2:.1f}"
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


# ---------------- geometry: same scale as the MegaStation ----------------
S = 0.38
GAP = round(326 * S)
SEG_W = 40
SEG_L = round(870 * S)
CW = 28
BW = 44
DOCKN = 125
SM = 175
CORNER = 60
WALL = 38
BAY_IN_L, BAY_IN_H = round(1580 * S), round(800 * S)
yi, yo = BAY_IN_H / 2, BAY_IN_H / 2 + WALL


def joint(p, r):
    """A bearing: dark race, yellow cap, axle."""
    x, y = p
    return (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="url(#hullDeep)"/>'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r * 0.62:.1f}" fill="url(#yellow)"/>'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r * 0.22:.1f}" fill="#323b48"/>'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="none" stroke="#ffffff" stroke-opacity="0.35" stroke-width="1.2"/>')


def hatch(x0, y0, w, h):
    """Sealed hatch: dark frame, light lid with two seams, cyan light, yellow corner mark cut by the lid's chamfer."""
    out = part(chamfer(x0, y0, w, h, 8), "url(#hullDeep)")
    ix, iy, iw, ih = x0 + 6, y0 + 6, w - 12, h - 12
    out += part(chamfer(ix, iy, iw, ih, 5), "url(#hull)")
    for k in (1, 2):
        yy = iy + ih * k / 3
        out += f'<path d="M{ix + 6},{yy:.1f} L{ix + iw - 6},{yy:.1f}" stroke="#8a95a3" stroke-width="1.3"/>'
        out += f'<path d="M{ix + 6},{yy + 1.3:.1f} L{ix + iw - 6},{yy + 1.3:.1f}" stroke="#ffffff" stroke-opacity="0.5" stroke-width="1"/>'
    out += f'<path d="{P([(ix + iw - 18, iy + ih), (ix + iw, iy + ih - 18), (ix + iw, iy + ih - 5), (ix + iw - 5, iy + ih)])}" fill="url(#yellow)"/>'
    out += f'<circle cx="{ix + 9}" cy="{iy + 9}" r="3" fill="#22d3ee" opacity="0.9"/>'
    return out


def lamp(x, y, r=7, kind="lamp"):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="url(#{kind})"/>'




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
    glow = f'<path d="M{cx - pw / 2 + 12},{face + sg * 16} L{cx + pw / 2 - 12},{face + sg * 16}" stroke="#3fe6ff" stroke-width="8" stroke-linecap="round" opacity="0.6" filter="url(#glow3)"/>'
    glow += f'<path d="M{cx - pw / 2 + 12},{face + sg * 16} L{cx + pw / 2 - 12},{face + sg * 16}" stroke="#e6ffff" stroke-width="3" stroke-linecap="round"/>'
    return part(port, "url(#hullDeep)") + wrap(f"docking-port-glow-{VERTICAL[sg]}", glow)


def container(x0, y0, w, h, mat):
    """A sealed cargo container like the hauler's, at station scale."""
    out = part(chamfer(x0, y0, w, h, 5), mat)
    ix, iy, iw, ih = x0 + 4, y0 + 4, w - 8, h - 8
    out += part(chamfer(ix, iy, iw, ih, 3), "url(#hull)")
    for k in (1, 2, 3):
        yy = iy + ih * k / 4
        out += f'<path d="M{ix + 3},{yy:.1f} L{ix + iw - 3},{yy:.1f}" stroke="#8a95a3" stroke-width="1"/>'
    out += f'<path d="{P([(ix + iw - 11, iy + ih), (ix + iw, iy + ih - 11), (ix + iw, iy + ih - 3), (ix + iw - 3, iy + ih)])}" fill="url(#yellow)"/>'
    out += f'<circle cx="{ix + 5}" cy="{iy + 5}" r="2" fill="#22d3ee" opacity="0.9"/>'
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
        gx, gy = cx + r * np.cos(np.radians(ang)), cy + r * np.sin(np.radians(ang))
        out.append(f'<g transform="translate({gx:.1f},{gy:.1f}) rotate({ang + 90})">{"".join(g)}</g>')
    return "".join(out)


def furnace_core(name, cx, cy, r_out, r_glow, r_core):
    centre = (cx, cy)
    out = [f'<circle cx="{cx}" cy="{cy}" r="{r_out}" fill="url(#hullDeep)"/>', begin(f"{name}-glow", centre),
           f'<circle cx="{cx}" cy="{cy}" r="{r_glow}" fill="#ff7a1a" opacity="0.55" filter="url(#glow3)"/>',
           f'<circle cx="{cx}" cy="{cy}" r="{r_core}" fill="url(#furnace)"/>', END, begin(f"{name}-ring", centre)]
    for a in range(0, 360, 30):
        ra = np.radians(a)
        out.append(f'<path d="M{cx + (r_core + 2) * np.cos(ra):.1f},{cy + (r_core + 2) * np.sin(ra):.1f} L{cx + r_out * np.cos(ra):.1f},{cy + r_out * np.sin(ra):.1f}" stroke="#1b222c" stroke-width="{max(2, r_out / 22):.1f}"/>')
    out.append(END)
    out.append(f'<circle cx="{cx}" cy="{cy}" r="{r_out}" fill="none" stroke="#ffffff" stroke-opacity="0.35" stroke-width="1.4"/>')
    out.append(f'<circle cx="{cx}" cy="{cy}" r="{r_core}" fill="none" stroke="#7a3220" stroke-width="2"/>')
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
        out.append(begin(f"solar-array-{name}-panel-{HORIZONTAL[side]}", (mx + side * 14, (py0 + py1) / 2)))
        out.append(part([(x0, py0), (x1, py0), (x1, py1), (x0, py1)], "url(#hullDeep)"))
        ix0, iy0, ix1, iy1 = x0 + 5, py0 + 5, x1 - 5, py1 - 5
        out.append(f'<path d="{P([(ix0, iy0), (ix1, iy0), (ix1, iy1), (ix0, iy1)])}" fill="url(#panelGrid)"/>')
        grid = [f"M{ix0 + (ix1 - ix0) * k / 6:.1f},{iy0} L{ix0 + (ix1 - ix0) * k / 6:.1f},{iy1}" for k in range(1, 6)]
        grid += [f"M{ix0},{iy0 + (iy1 - iy0) * k / 4:.1f} L{ix1},{iy0 + (iy1 - iy0) * k / 4:.1f}" for k in range(1, 4)]
        out.append(f'<path d="{" ".join(grid)}" stroke="#9fdcff" stroke-opacity="0.22" stroke-width="1"/>')
        out.append(f'<path d="{P([(ix0, iy0), (ix0 + (ix1 - ix0) * 0.6, iy0), (ix0, iy0 + (iy1 - iy0) * 0.6)])}" fill="#ffffff" opacity="0.10"/>')
        out.append(END)
    for yy in (py0 + 30, py1 - 30):
        out.append(f'<path d="M{mx - 14},{yy:.1f} L{mx + 14},{yy:.1f}" stroke="#4a5563" stroke-width="5"/>')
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
            out.append(wrap(f"rack-{name}-container-{r_ * cols + c_ + 1}", box, (x + cw / 2, y + ch / 2)))
    return "".join(out), w, h


def fabricator(name, x0, y0, w, h):
    """A fabricator unit: dark housing, a glowing cyan work slot, a vent row."""
    out = [part(chamfer(x0, y0, w, h, 10), "url(#hullDark)")]
    out.append(part(chamfer(x0 + 12, y0 + 12, w - 24, h * 0.45, 6), "url(#hullDeep)"))
    sx0, sx1, sy = x0 + 22, x0 + w - 22, y0 + 12 + h * 0.225
    out.append(begin(f"fabricator-{name}-glow"))
    out.append(f'<path d="M{sx0:.1f},{sy:.1f} L{sx1:.1f},{sy:.1f}" stroke="#3fe6ff" stroke-width="8" stroke-linecap="round" opacity="0.6" filter="url(#glow3)"/>')
    out.append(f'<path d="M{sx0:.1f},{sy:.1f} L{sx1:.1f},{sy:.1f}" stroke="#e6ffff" stroke-width="3" stroke-linecap="round"/>')
    out.append(END)
    for k in range(4):
        vx = x0 + 18 + k * (w - 36 - 22) / 3
        vy = y0 + h - 22
        out.append(f'<rect x="{vx:.1f}" y="{vy - 3:.1f}" width="22" height="6" rx="3" fill="#1b222c" opacity="0.8"/>'
                   f'<rect x="{vx + 2:.1f}" y="{vy - 1.5:.1f}" width="18" height="3" rx="1.5" fill="#ff9a3c" opacity="0.6"/>')
    return "".join(out)


def crucible_block(x0, y0, x1, y1, n=3):
    out = [part(chamfer(x0, y0, x1 - x0, y1 - y0, 18), "url(#hullDark)")]
    out.append(part(chamfer(x0 + 14, y0 + 14, x1 - x0 - 28, y1 - y0 - 28, 12), "url(#hull)"))
    cy_ = (y0 + y1) / 2
    xs = [x0 + (x1 - x0) * (k + 1) / (n + 1) for k in range(n)]
    out.append(f'<path d="M{xs[0]:.1f},{cy_:.1f} L{xs[-1]:.1f},{cy_:.1f}" stroke="#4a5563" stroke-width="10" stroke-linecap="round"/>')
    out.append(f'<path d="M{xs[0]:.1f},{cy_ - 2:.1f} L{xs[-1]:.1f},{cy_ - 2:.1f}" stroke="#c9d1da" stroke-width="2"/>')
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
        out.append(begin(f"ingot-{k + 1}", (mx0 + mw / 2, (by0 + by1) / 2)))
        out.append(f'<rect x="{mx0:.1f}" y="{by0 + 14:.1f}" width="{mw:.1f}" height="{by1 - by0 - 28:.1f}" rx="5" fill="#ff7a1a" opacity="0.5" filter="url(#glow3)"/>')
        out.append(f'<rect x="{mx0 + 4:.1f}" y="{by0 + 18:.1f}" width="{mw - 8:.1f}" height="{by1 - by0 - 36:.1f}" rx="4" fill="url(#furnace)"/>')
        out.append(END)
    for k in range(5):
        vx = x0 + 60 + k * (x1 - x0 - 140) / 4
        for vy in (y0 + 26, y1 - 26):
            out.append(f'<rect x="{vx:.1f}" y="{vy - 3:.1f}" width="26" height="6" rx="3" fill="#1b222c" opacity="0.8"/>'
                       f'<rect x="{vx + 2:.1f}" y="{vy - 1.5:.1f}" width="22" height="3" rx="1.5" fill="#ff9a3c" opacity="0.65"/>')
    return "".join(out)


def crew_band(x0, y0, x1, h, nwin):
    """A crew module: light hull with a band of cyan windows and a light at each end."""
    out = [part(chamfer(x0, y0, x1 - x0, h, 16), "url(#hull)")]
    out.append(part(chamfer(x0 + 16, y0 + h / 2 - 16, x1 - x0 - 32, 32, 10), "url(#hullDeep)"))
    for k in range(nwin):
        wx = x0 + 30 + k * (x1 - x0 - 60 - 16) / (nwin - 1)
        out.append(f'<rect x="{wx:.1f}" y="{y0 + h / 2 - 7:.1f}" width="16" height="14" rx="3" fill="url(#window)"/>')
        out.append(f'<path d="M{wx + 3:.1f},{y0 + h / 2 - 4:.1f} L{wx + 9:.1f},{y0 + h / 2 - 4:.1f}" stroke="#ffffff" stroke-opacity="0.8" stroke-width="1.5" stroke-linecap="round"/>')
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
            out.append(f'<circle cx="{x:.1f}" cy="{y0}" r="2.2" fill="#3fe6ff" opacity="0.9"/>')
        out.append(END)
        seams = " ".join(f"M{x:.1f},{y0 - CW + 4} L{x:.1f},{y0 - 9} M{x:.1f},{y0 + 9} L{x:.1f},{y0 + CW - 4}" for x in np.arange(xa + 32, xb - 10, 64))
    else:                                    # vertical
        ya, yb = min(y0, y1), max(y0, y1)
        out.append(part([(x0 - CW, ya), (x0 + CW, ya), (x0 + CW, yb), (x0 - CW, yb)], "url(#hull)"))
        out.append(f'<path d="{P([(x0 - 5, ya), (x0 + 5, ya), (x0 + 5, yb), (x0 - 5, yb)])}" fill="url(#hullDeep)"/>')
        out.append(begin(f"corridor-lights-{name}"))
        for y in np.arange(ya + 24, yb - 10, 48):
            out.append(f'<circle cx="{x0}" cy="{y:.1f}" r="2.2" fill="#3fe6ff" opacity="0.9"/>')
        out.append(END)
        seams = " ".join(f"M{x0 - CW + 4},{y:.1f} L{x0 - 9},{y:.1f} M{x0 + 9},{y:.1f} L{x0 + CW - 4},{y:.1f}" for y in np.arange(ya + 32, yb - 10, 64))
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
                out.append(f'<path d="M{x:.1f},{y0 + 16} L{x:.1f},{y1 - 16}" stroke="{col}" stroke-width="{sw}" stroke-linecap="round" opacity="{op}"{flt}/>')
    return "".join(out)


def crew_band_v(x0, y0, w, y1, nwin):
    """A vertical crew module: light hull, a column of cyan windows, a light at each end."""
    out = [part(chamfer(x0, y0, w, y1 - y0, 16), "url(#hull)")]
    out.append(part(chamfer(x0 + w / 2 - 16, y0 + 16, 32, y1 - y0 - 32, 10), "url(#hullDeep)"))
    for k in range(nwin):
        wy = y0 + 30 + k * (y1 - y0 - 60 - 16) / (nwin - 1)
        out.append(f'<rect x="{x0 + w / 2 - 7:.1f}" y="{wy:.1f}" width="14" height="16" rx="3" fill="url(#window)"/>')
        out.append(f'<path d="M{x0 + w / 2 - 4:.1f},{wy + 3:.1f} L{x0 + w / 2 - 4:.1f},{wy + 9:.1f}" stroke="#ffffff" stroke-opacity="0.8" stroke-width="1.5" stroke-linecap="round"/>')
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




# ---------------- new module shapes ----------------
def tank_pod(x0, y0, w, h, n=3):
    """Fuel / gas storage: a frame holding a row of round tanks."""
    out = [part(chamfer(x0, y0, w, h, 12), "url(#hullDark)")]
    out.append(f'<path d="{P(chamfer(x0 + 6, y0 + 6, w - 12, h - 12, 8))}" fill="url(#bin)"/>')
    r = min((w - 24) / (2 * n) - 4, h / 2 - 12)
    for k in range(n):
        cx_ = x0 + 12 + (w - 24) * (k + 0.5) / n
        cy_ = y0 + h / 2
        out.append(f'<circle cx="{cx_:.1f}" cy="{cy_:.1f}" r="{r + 4:.1f}" fill="url(#hullDeep)"/>')
        out.append(f'<circle cx="{cx_:.1f}" cy="{cy_:.1f}" r="{r:.1f}" fill="url(#tank)"/>')
        out.append(f'<path d="M{cx_ - r * 0.7:.1f},{cy_:.1f} L{cx_ + r * 0.7:.1f},{cy_:.1f}" stroke="#8a95a3" stroke-width="1.5"/>')
        out.append(f'<circle cx="{cx_:.1f}" cy="{cy_:.1f}" r="{r * 0.22:.1f}" fill="url(#yellow)"/>')
        out.append(f'<circle cx="{cx_:.1f}" cy="{cy_:.1f}" r="{r:.1f}" fill="none" stroke="#ffffff" stroke-opacity="0.4" stroke-width="1.2"/>')
    return "".join(out)


def comms_module(x0, y0, w, h):
    """Communications: a base with a large dish, its feed held on three struts."""
    out = [part(chamfer(x0, y0, w, h, 14), "url(#hullDark)")]
    cx_, cy_ = x0 + w * 0.42, y0 + h / 2
    R = min(w * 0.36, h / 2 - 8)
    out.append(begin("comms-dish", (cx_, cy_)))
    out.append(f'<circle cx="{cx_:.1f}" cy="{cy_:.1f}" r="{R + 5:.1f}" fill="url(#hullDeep)"/>')
    out.append(f'<circle cx="{cx_:.1f}" cy="{cy_:.1f}" r="{R:.1f}" fill="url(#dish)"/>')
    for f in (0.72, 0.45):
        out.append(f'<circle cx="{cx_:.1f}" cy="{cy_:.1f}" r="{R * f:.1f}" fill="none" stroke="#8a95a3" stroke-width="1.2" opacity="0.7"/>')
    for a in (90, 210, 330):
        ra = np.radians(a)
        out.append(f'<path d="M{cx_ + R * 0.95 * np.cos(ra):.1f},{cy_ + R * 0.95 * np.sin(ra):.1f} L{cx_:.1f},{cy_:.1f}" stroke="#4a5563" stroke-width="2.5"/>')
    out.append(f'<circle cx="{cx_:.1f}" cy="{cy_:.1f}" r="7" fill="url(#hullDeep)"/>')
    out.append(lamp(cx_, cy_, 5))
    out.append(f'<circle cx="{cx_:.1f}" cy="{cy_:.1f}" r="{R:.1f}" fill="none" stroke="#ffffff" stroke-opacity="0.5" stroke-width="1.4"/>')
    out.append(END)
    for k in range(3):                       # equipment racks beside the dish
        out.append(f'<rect x="{x0 + w - 30:.1f}" y="{y0 + 18 + k * (h - 36) / 3 + 4:.1f}" width="16" height="{(h - 36) / 3 - 8:.1f}" rx="3" fill="#1b222c" opacity="0.85"/>')
        out.append(f'<rect x="{x0 + w - 26:.1f}" y="{y0 + 18 + k * (h - 36) / 3 + 8:.1f}" width="8" height="5" rx="2" fill="#3fe6ff" opacity="0.9"/>')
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
            out.append(f'<rect x="{cx0 + 6:.1f}" y="{sy + 2:.1f}" width="{cw_ - 12:.1f}" height="{(h - 40) / segs - 4:.1f}" rx="2" fill="{col}" opacity="{0.9 if j < lit else 0.8}"/>')
        out.append(END)
    return "".join(out)


def greenhouse(cx_, cy_, half):
    """Greenhouse: an octagonal frame with a glass dome over rings of crops."""
    out = [part(chamfer(cx_ - half, cy_ - half, 2 * half, 2 * half, half * 0.4), "url(#hull)")]
    R = half * 0.78
    out.append(f'<circle cx="{cx_}" cy="{cy_}" r="{R + 5:.1f}" fill="url(#hullDeep)"/>')
    out.append(f'<circle cx="{cx_}" cy="{cy_}" r="{R:.1f}" fill="#1b222c"/>')
    for f in (0.9, 0.68, 0.46):
        out.append(f'<circle cx="{cx_}" cy="{cy_}" r="{R * f:.1f}" fill="none" stroke="url(#plants)" stroke-width="{R * 0.14:.1f}"/>')
    for a in range(0, 360, 45):
        ra = np.radians(a)
        out.append(f'<path d="M{cx_ + R * 0.3 * np.cos(ra):.1f},{cy_ + R * 0.3 * np.sin(ra):.1f} L{cx_ + R * np.cos(ra):.1f},{cy_ + R * np.sin(ra):.1f}" stroke="#323b48" stroke-width="3"/>')
    out.append(f'<circle cx="{cx_}" cy="{cy_}" r="{R * 0.24:.1f}" fill="url(#hullDark)"/>')
    out.append(f'<circle cx="{cx_}" cy="{cy_}" r="{R:.1f}" fill="url(#glass)" opacity="0.55"/>')
    out.append(f'<path d="M{cx_ - R * 0.62:.1f},{cy_ - R * 0.35:.1f} Q{cx_ - R * 0.45:.1f},{cy_ - R * 0.7:.1f} {cx_ - R * 0.05:.1f},{cy_ - R * 0.78:.1f}" fill="none" stroke="#ffffff" stroke-opacity="0.75" stroke-width="4" stroke-linecap="round"/>')
    out.append(f'<circle cx="{cx_}" cy="{cy_}" r="{R:.1f}" fill="none" stroke="#ffffff" stroke-opacity="0.45" stroke-width="1.4"/>')
    return "".join(out)



def beefy_corridor(xa, xb, y):
    """A wide main corridor: light hull, two walkways with cyan lights, darker edge strips with orange vents."""
    out = [part([(xa, y - BW), (xb, y - BW), (xb, y + BW), (xa, y + BW)], "url(#hull)")]
    for sg in (-1, 1):
        out.append(f'<path d="{P([(xa, y + sg * 14 - 4), (xb, y + sg * 14 - 4), (xb, y + sg * 14 + 4), (xa, y + sg * 14 + 4)])}" fill="url(#hullDeep)"/>')
        out.append(begin(f"corridor-lights-main-{VERTICAL[sg]}"))
        for x in np.arange(xa + 20, xb - 8, 40):
            out.append(f'<circle cx="{x:.1f}" cy="{y + sg * 14}" r="2" fill="#3fe6ff" opacity="0.9"/>')
        out.append(END)
        e0, e1 = (y - BW + 4, y - BW + 18) if sg < 0 else (y + BW - 18, y + BW - 4)
        out.append(part([(xa + 6, e0), (xb - 6, e0), (xb - 6, e1), (xa + 6, e1)], "url(#hullDark)", 'opacity="0.75"'))
        for x in np.arange(xa + 18, xb - 34, 44):
            out.append(f'<rect x="{x:.1f}" y="{(e0 + e1) / 2 - 3:.1f}" width="24" height="6" rx="3" fill="#1b222c" opacity="0.8"/>'
                       f'<rect x="{x + 2:.1f}" y="{(e0 + e1) / 2 - 1.5:.1f}" width="20" height="3" rx="1.5" fill="#ff9a3c" opacity="0.6"/>')
    seams = " ".join(f"M{x:.1f},{y - 6} L{x:.1f},{y + 6}" for x in np.arange(xa + 30, xb - 10, 60))
    out.append(f'<path d="{seams}" stroke="#8a95a3" stroke-width="1.5"/>')
    return "".join(out)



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
            out.append(f'<rect x="{bx - 8:.1f}" y="{wy:.1f}" width="16" height="16" rx="3" fill="url(#window)"/>')
            out.append(f'<path d="M{bx - 5:.1f},{wy + 3:.1f} L{bx - 5:.1f},{wy + 9:.1f}" stroke="#ffffff" stroke-opacity="0.8" stroke-width="1.5" stroke-linecap="round"/>')
        out.append(END)
    out.append(wrap("light-crew-left", lamp(x0 + 22, y0 + 12, 5)))
    out.append(wrap("light-crew-right", lamp(x0 + w - 22, y0 + 12, 5)))
    return "".join(out)



# ---------------- pieces for more than one place ----------------
def at(place, svg):
    """The same modules under other part names: `docking-port-glow-up` becomes `docking-port-glow-up-left`."""
    return re.sub(r'data-part="([^"]+)"', rf'data-part="\1-{place}"', svg)


def line(d, stroke, width, extra=""):
    return f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="{width}" {extra}/>'


def box(x0, y0, x1, y1):
    """The corners of a rectangle, whichever way its sides are given."""
    xa, xb, ya, yb = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
    return [(xa, ya), (xb, ya), (xb, yb), (xa, yb)]


def pill(x, y, w, h, fill, opacity=1):
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{min(w, h) / 2:.1f}" fill="{fill}" opacity="{opacity}"/>'


def background(w, h, stars, rocks):
    out = [begin("background"), f'<g data-part="space"><rect width="{w}" height="{h}" fill="url(#space)"/></g>', '<g data-part="stars" fill="#e8f4ff">']
    for _ in range(stars):
        r = rng.choice([0.6, 0.8, 1.0, 1.4], p=[0.45, 0.3, 0.17, 0.08])
        out.append(f'<circle cx="{rng.uniform(0, w):.1f}" cy="{rng.uniform(0, h):.1f}" r="{r}" opacity="{rng.uniform(0.3, 0.9):.2f}"/>')
    return "".join(out) + END + begin("distant-asteroids") + "".join(asteroid(*r) for r in rocks) + END + END


def dock(cx, cy, sg):
    """Docking module with its terminal, pointing up (-1) or down (+1)."""
    return terminal(cx, cy + sg * DOCKN, sg) + docking_module(cx, cy, sg)


def bay(x_back, cy, d):
    """Construction bay. The outer face of its back wall is at x_back; it opens to the left (d=-1) or right (d=1)."""
    X = lambda u: x_back + d * u                      # distance from the back wall, going out
    IN, OPEN = WALL, WALL + BAY_IN_L
    u_shape = [(X(OPEN), cy - yo + 18), (X(OPEN - 18), cy - yo), (X(0), cy - yo), (X(0), cy + yo), (X(OPEN - 18), cy + yo),
               (X(OPEN), cy + yo - 18), (X(OPEN), cy + yi), (X(IN), cy + yi), (X(IN), cy - yi), (X(OPEN), cy - yi)]
    out = [part(u_shape, "url(#hull)"), f'<path d="{P(box(X(IN), cy - yi, X(OPEN), cy + yi))}" fill="url(#deck)"/>']
    seams = [f"M{X(u):.1f},{cy - yi} L{X(u):.1f},{cy + yi}" for u in np.arange(IN + 50, OPEN - 1, 50)]
    seams += [f"M{X(IN)},{y:.1f} L{X(OPEN)},{y:.1f}" for y in np.arange(cy - yi + 38, cy + yi - 1, 38)]
    out.append(line(" ".join(seams), "#1b222c", 1.5, 'opacity="0.7"'))
    out.append(line(" ".join(seams), "#6f7b8a", 1, 'opacity="0.35" transform="translate(1.5,1.5)"'))
    out.append(line(f"M{X(IN)},{cy - yi + 4} L{X(OPEN)},{cy - yi + 4}", "#05070d", 8, 'stroke-opacity="0.45"'))
    for k in (0, 1, 2, 3, 5, 6, 7, 8):                # threshold marks
        y = cy - yi + 14 + k * (2 * yi - 28) / 8
        out.append(f'<path d="{P(box(X(OPEN - 4), y - 6, X(OPEN - 12), y + 6))}" fill="url(#yellow)"/>')
    for sg in (-1, 1):
        r0, r1 = cy + sg * (yi + 4), cy + sg * (yi + 14)
        out.append(f'<path d="{P(box(X(IN), r0, X(OPEN - 20), r1))}" fill="url(#hullDeep)"/>')
        for n, f in enumerate((0.3, 0.62), 1):
            u = IN + BAY_IN_L * f
            out.append(begin(f"crane-{VERTICAL[sg]}-{n}", (X(u), (r0 + r1) / 2)))
            out.append(part(chamfer(X(u) - 18, min(r0, r1) - 6, 36, 22, 5), "url(#yellow)"))
            out.append(f'<circle cx="{X(u):.1f}" cy="{(r0 + r1) / 2:.1f}" r="3" fill="#323b48"/>' + END)
        out.append(begin(f"bay-lights-{VERTICAL[sg]}"))
        out += [lamp(X(IN + 40 + k * (BAY_IN_L - 80) / 6), cy + sg * (yi + 26), 4.5) for k in range(7)]
        out.append(END)
        for k in range(3):
            u, y = OPEN - 24 - k * 10, cy + sg * (yi + 18)
            out.append(f'<path d="{P(box(X(u), y - 5, X(u - 5), y + 5))}" fill="url(#yellow)"/>')
        out.append(wrap(f"light-bay-{VERTICAL[sg]}", lamp(X(OPEN - 6), cy + sg * (yi + 19), 8, "lampGreen")))
    for k in range(-3, 4):                            # vents on the back wall
        xm = X(WALL / 2)
        out.append(pill(xm - 11, cy + k * 34 - 3, 22, 6, "#1b222c", 0.8) + pill(xm - 9, cy + k * 34 - 1.5, 18, 3, "#ff9a3c", 0.6))
    BL, BH = round(1300 * S), round(700 * S) / 2      # the marked building area
    u0, u1 = IN + 22, IN + 22 + BL
    marks = [f"M{X(u + e * 26):.1f},{cy + sg * BH:.1f} L{X(u):.1f},{cy + sg * BH:.1f} L{X(u):.1f},{cy + sg * (BH - 26):.1f}"
             for u, e in ((u0, 1), (u1, -1)) for sg in (-1, 1)]
    out.append(line(" ".join(marks), "#f2b632", 3, 'stroke-linecap="round" stroke-linejoin="round" opacity="0.85"'))
    out.append(begin("departure-lane"))
    for k in range(9):
        x = X(u1 + 26 + k * 26)
        out.append(f'<rect x="{min(x, x + d * 14):.1f}" y="{cy - 2}" width="14" height="4" rx="2" fill="#3fe6ff" opacity="{max(0.12, 0.7 - k * 0.09):.2f}"/>')
    out.append(END)
    for f in (0.2, 0.5, 0.8):                         # cradles
        x = X(u0 + BL * f)
        out.append(part(chamfer(x - 16, cy - 46, 32, 92, 8), "url(#hullDark)"))
        out += [part(box(x - 12, cy + sg * 30, x + 12, cy + sg * 40), "url(#yellow)") for sg in (-1, 1)]
        out.append(line(f"M{x:.1f},{cy - 22} L{x:.1f},{cy + 22}", "#1b222c", 3, 'stroke-linecap="round" opacity="0.6"'))
    robot = 0
    for f in (0.32, 0.68):
        for sg in (-1, 1):
            robot += 1
            x = X(u0 + BL * f)
            base, elbow, tip = (x, cy + sg * (yi - 22)), (x + 26, cy + sg * (yi - 62)), (x - 8, cy + sg * (yi - 92))
            out.append(begin(f"robot-{robot}") + part(chamfer(x - 20, base[1] - 14, 40, 28, 6), "url(#hullDeep)"))
            out.append(arm(f"robot-{robot}", base, elbow, tip) + END)
    for sg in (-1, 1):
        out.append(begin(f"crates-{VERTICAL[sg]}"))
        for dx, dy, m in ((0, 0, "steel"), (34, 0, "rust"), (0, 28, "rust"), (34, 28, "steel")):
            x0 = X(u0 + BL * 0.5) - 32 + dx
            y0 = cy - yi + 10 + dy if sg < 0 else cy + yi - 34 - dy
            out.append(part(chamfer(x0, y0, 30, 24, 4), f"url(#{m})"))
            out.append(line(f"M{x0 + 5:.1f},{y0 + 12:.1f} L{x0 + 25:.1f},{y0 + 12:.1f}", "#ffffff", 1, 'stroke-opacity="0.45"'))
        out.append(END)
    return "".join(out)


def arm(name, base, elbow, tip, w=14):
    """A robot arm with a lit torch: arm, forearm and torch turn on their own joints."""
    return "".join([begin(f"{name}-arm", base), part(seg_poly(base, elbow, w), "url(#hull)"), joint(base, w * 0.8),
                    begin(f"{name}-forearm", elbow), part(seg_poly(elbow, tip, w * 0.72), "url(#hull)"), joint(elbow, w * 0.58),
                    begin(f"{name}-torch", tip),
                    f'<circle cx="{tip[0]:.1f}" cy="{tip[1]:.1f}" r="{w * 0.65:.1f}" fill="#3fe6ff" opacity="0.55" filter="url(#glow3)"/>',
                    lamp(*tip, w * 0.43), END * 3])


def mast(name, x, wall, tip, panels, pw):
    """Solar mast from a wall to its tip, up or down; `panels` is the span of its two panels."""
    sg = -1 if tip < wall else 1
    svg = solar_array(name, x, min(wall, tip), max(wall, tip), (min(panels), max(panels)), pw=pw)
    lit = wrap(f"light-solar-{name}", lamp(x, tip, 7, "lampRed" if sg < 0 else "lampGreen"))
    return wrap(f"solar-array-{name}", svg + lit, (x, wall))


def smelter(cx, cy, stack):
    """Furnace block with its three crucibles above, and two cooling columns up to y=stack."""
    out = []
    for side in (-1, 1):
        x0, y0, y1 = cx + side * 92 - 42, stack, cy - 360
        out.append(part(chamfer(x0, y0, 84, y1 - y0, 14), "url(#hullDeep)"))
        out.append(f'<path d="{P(box(x0 + 9, y0 + 10, x0 + 75, y1))}" fill="url(#hullDark)"/>' + begin(f"radiator-{HORIZONTAL[side]}-glow"))
        for y in np.arange(y0 + 22, y1 - 30, 15):
            d = f"M{x0 + 18:.1f},{y:.1f} L{x0 + 66:.1f},{y:.1f}"
            out.append(line(d, "#ff9a3c", 2.2, 'stroke-linecap="round" opacity="0.7" filter="url(#glow3)"') + line(d, "#ffc23d", 1, 'stroke-linecap="round" opacity="0.9"'))
        out.append(END)
    out.append(corridor("crucibles", cx, cy - 240, cx, cy - SM + 20))
    out.append(crucible_block(cx - 165, cy - 385, cx + 165, cy - 215, 3))
    out.append(part(chamfer(cx - SM, cy - SM, 2 * SM, 2 * SM, 70), "url(#hull)"))
    out.append(part(chamfer(cx - SM + 22, cy - SM + 22, 2 * SM - 44, 2 * SM - 44, 58), "url(#hullDark)"))
    out.append(vents_on_diagonals(cx, cy, 120) + furnace_core("furnace", cx, cy, 86, 74, 64))
    return "".join(out)


def garden(cx, cy, half, foot):
    """Large greenhouse with a crew tower below it, down to y=foot."""
    tower = part(chamfer(cx - 85, cy + half - 10, 170, foot - cy - half + 10, 22), "url(#hull)")
    top, n = cy + half + 6, int((foot - cy - half - 40) // 26)
    tower += part(box(cx - 6, top, cx + 6, foot - 16), "url(#hullDark)")
    for side in (-1, 1):
        bx = cx + side * 45
        tower += part(chamfer(bx - 18, top, 36, foot - 18 - top, 10), "url(#hullDeep)") + begin(f"crew-windows-{HORIZONTAL[side]}")
        for k in range(n):
            y = top + 12 + k * (foot - 34 - top) / n
            tower += (f'<rect x="{bx - 8}" y="{y:.1f}" width="16" height="16" rx="3" fill="url(#window)"/>'
                      + line(f"M{bx - 5},{y + 3:.1f} L{bx - 5},{y + 9:.1f}", "#ffffff", 1.5, 'stroke-opacity="0.8" stroke-linecap="round"'))
        tower += END + wrap(f"light-crew-{HORIZONTAL[side]}", lamp(cx + side * 63, foot - 11, 5))
    return tower + greenhouse(cx, cy, half)


def core(cx, cy, half):
    """The command core: octagon, vents, cyan reactor."""
    k, c = half / 140, (cx, cy)
    out = [part(chamfer(cx - half, cy - half, 2 * half, 2 * half, 50 * k), "url(#hull)"),
           part(chamfer(cx - half + 18, cy - half + 18, 2 * half - 36, 2 * half - 36, 40 * k), "url(#hullDark)"),
           vents_on_diagonals(cx, cy, 96 * k), begin("core", c), f'<circle cx="{cx}" cy="{cy}" r="{66 * k:.1f}" fill="url(#hullDeep)"/>',
           begin("core-glow", c),
           f'<circle cx="{cx}" cy="{cy}" r="{50 * k:.1f}" fill="none" stroke="#3fe6ff" stroke-width="{10 * k:.1f}" opacity="0.5" filter="url(#glow3)"/>',
           f'<circle cx="{cx}" cy="{cy}" r="{50 * k:.1f}" fill="none" stroke="#bff9ff" stroke-width="{3.5 * k:.1f}"/>',
           f'<circle cx="{cx}" cy="{cy}" r="{24 * k:.1f}" fill="url(#lamp)"/>', END, begin("core-ring", c)]
    for a in np.radians(range(0, 360, 30)):
        out.append(line(f"M{cx + 57 * k * np.cos(a):.1f},{cy + 57 * k * np.sin(a):.1f} L{cx + 66 * k * np.cos(a):.1f},{cy + 66 * k * np.sin(a):.1f}", "#1b222c", 4))
    out.append(END + f'<circle cx="{cx}" cy="{cy}" r="{66 * k:.1f}" fill="none" stroke="#ffffff" stroke-opacity="0.35" stroke-width="1.4"/>' + END)
    return "".join(out)


def rack(name, x0, y0, cols, rows):
    return rack_box(name, x0, y0, cols, rows, cw=46)[0]


def document(title, w, h, name, pivot, back, body, extra=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" shape-rendering="geometricPrecision">\n'
            f'  <title>{title}</title>\n  <defs>{"".join(defs)}</defs>\n  {back}\n  {extra}{wrap(name, body, pivot)}\n</svg>\n')
