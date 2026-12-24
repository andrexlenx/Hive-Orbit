"""Founder ship of the Orbit series, "Seed": the ship is the station. Its core, two docking terminals and four solar
arrays travel folded, and open on arrival; then the MegaStation grows around the core.

The drawing shows it open, with the engines off. Every part that moves has in `data-stowed` the transform that folds
it. In flight, the arms and the solar panels are folded. Later the panels fold again, and `engines` and `bow` go under
the core, which the map covers with the one of the station.

The engines, the reactor and the cockpit are those of the Hauler, the core is the one of the MegaStation."""
import numpy as np

from orbit_parts import END, SIDE, begin, jets_group, save, thruster, wrap

W, H = 1600, 1960
HUB, CY = 800, H // 2                       # centre of the core
ARM = 44                                    # width of a docking arm
REACH = 326 / 2 + ARM / 2                   # arms at HUB +- REACH leave the standard docking slot, 326 wide
INNER, OUTER = 244, 290                     # the two arms of a terminal travel side by side
TIP = 875                                   # how far from the axis the open arms end
PACK, LEAF = (74, 222), 148                 # solar housing, from and to; length of a panel
LEAVES = 3
UNDER_CORE = {"engines": 285, "bow": -250}  # how far they slide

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
lin("yellow", [(0, "#ffd36b", None), (1, "#d99a1e", None)])
lin("window", [(0, "#d9fdff", None), (0.4, "#7ff6ff", None), (1, "#06b6d4", None)])
lin("nozzle", [(0, "#b3bcc7", None), (0.5, "#6f7b8a", None), (1, "#3a4452", None)], 0, 0, 0, 1)
lin("panelGrid", [(0, "#0d4fa0", None), (1, "#062a63", None)])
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


def background(w, h, stars, rocks):
    out = [begin("background"), f'<g data-part="space"><rect width="{w}" height="{h}" fill="url(#space)"/></g>', '<g data-part="stars" fill="#e8f4ff">']
    for _ in range(stars):
        r = rng.choice([0.6, 0.8, 1.0, 1.4], p=[0.45, 0.3, 0.17, 0.08])
        out.append(f'<circle cx="{rng.uniform(0, w):.1f}" cy="{rng.uniform(0, h):.1f}" r="{r}" opacity="{rng.uniform(0.3, 0.9):.2f}"/>')
    return "".join(out) + END + begin("distant-asteroids") + "".join(asteroid(*r) for r in rocks) + END + END


# ---------------- pieces ----------------
def line(d, stroke, width, extra=""):
    return f'<path d="{d}" fill="none" stroke="{stroke}" stroke-width="{width}" {extra}/>'


def box(x0, y0, x1, y1):
    """The corners of a rectangle, whichever way its sides are given."""
    xa, xb, ya, yb = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
    return [(xa, ya), (xb, ya), (xb, yb), (xa, yb)]


def pill(x, y, w, h, fill, opacity=1):
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{min(w, h) / 2:.1f}" fill="{fill}" opacity="{opacity}"/>'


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


# ---------------- engines and cockpit, from the Hauler ----------------
def plume(name, x, y, h, length):
    """Exhaust of one engine, from the nozzle at (x, y) to the left."""
    g, hw, cw = f"plume-{name}", h / 2, h * 0.225
    for gid, reach, stops in ((g, 1, ((0, "#3fe6ff", 0.95), (0.25, "#22d3ee", 0.6), (0.6, "#06b6d4", 0.22), (1, "#0e7490", 0))),
                              (g + "-core", 0.75, ((0, "#ffffff", 1), (0.35, "#d9fdff", 0.9), (0.7, "#7ff6ff", 0.4), (1, "#7ff6ff", 0)))):
        s = "".join(f'<stop offset="{o}" stop-color="{c}" stop-opacity="{a}"/>' for o, c, a in stops)
        defs.append(f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="{x}" y1="0" x2="{x - length * reach}" y2="0">{s}</linearGradient>')
    outer = (f"M{x},{y - hw} C{x - length * 0.15},{y - hw * 1.35} {x - length * 0.55},{y - hw * 0.9} {x - length},{y} "
             f"C{x - length * 0.55},{y + hw * 0.9} {x - length * 0.15},{y + hw * 1.35} {x},{y + hw}Z")
    inner = (f"M{x},{y - cw} C{x - length * 0.2},{y - cw * 1.1} {x - length * 0.5},{y - cw * 0.5} {x - length * 0.75},{y} "
             f"C{x - length * 0.5},{y + cw * 0.5} {x - length * 0.2},{y + cw * 1.1} {x},{y + cw}Z")
    s = f'<ellipse cx="{x - length * 0.3:.1f}" cy="{y}" rx="{length * 0.45:.1f}" ry="{h * 1.1:.1f}" fill="#22d3ee" opacity="0.10" filter="url(#blur14)"/>'
    s += f'<path d="{outer}" fill="url(#{g})" filter="url(#blur6)"/><path d="{inner}" fill="url(#{g}-core)" filter="url(#blur2)"/>'
    for j, f in enumerate((0.12, 0.26, 0.42)):
        s += (f'<ellipse cx="{x - length * f:.1f}" cy="{y}" rx="{h * (0.22 - 0.04 * j):.1f}" ry="{cw * (0.9 - 0.2 * j):.1f}" '
              f'fill="#ffffff" opacity="{0.75 - 0.2 * j:.2f}" filter="url(#blur2)"/>')
    return wrap(f"exhaust-{name}", s, (x, y))


def bell(name, x, y, r, length):
    """Engine bell with its mouth at x - length."""
    out = part([(x, y - r * 0.7), (x, y + r * 0.7), (x - length, y + r), (x - length, y - r)], "url(#nozzle)")
    for f in (0.35, 0.7):
        h = r * (0.7 + 0.3 * f)
        out += line(f"M{x - length * f:.1f},{y - h:.1f} L{x - length * f:.1f},{y + h:.1f}", "#2a3340", 1.5, 'opacity="0.7"')
    d = f"M{x - length},{y - r} L{x - length},{y + r}"
    return out + wrap(f"nozzle-glow-{name}", line(d, "#3fe6ff", 10, 'stroke-linecap="round" opacity="0.75" filter="url(#glow3)"')
                      + line(d, "#e6ffff", 3.5, 'stroke-linecap="round"'))


def engine_block(x, y):
    """The Hauler's engine block, 170 long, with the reactor and three main bells."""
    out = [part([(x, y - 100), (x + 120, y - 100), (x + 170, y - 60), (x + 170, y + 60), (x + 120, y + 100), (x, y + 100)], "url(#hullDark)"),
           part([(x + 14, y - 84), (x + 112, y - 84), (x + 150, y - 54), (x + 150, y + 54), (x + 112, y + 84), (x + 14, y + 84)], "url(#hull)")]
    c = (x + 78, y)
    out += [begin("reactor", c), f'<circle cx="{c[0]}" cy="{y}" r="40" fill="url(#hullDeep)"/>', begin("reactor-glow", c),
            f'<circle cx="{c[0]}" cy="{y}" r="30" fill="none" stroke="#3fe6ff" stroke-width="6" opacity="0.55" filter="url(#glow3)"/>',
            f'<circle cx="{c[0]}" cy="{y}" r="30" fill="none" stroke="#bff9ff" stroke-width="2.5"/>', lamp(*c, 14), END, begin("reactor-ring", c)]
    for a in np.radians(range(0, 360, 45)):
        out.append(line(f"M{c[0] + 34 * np.cos(a):.1f},{y + 34 * np.sin(a):.1f} L{c[0] + 40 * np.cos(a):.1f},{y + 40 * np.sin(a):.1f}", "#1b222c", 3))
    out.append(END * 2)
    out += [f'<path d="{P(box(x + 2, y - 90 + j * 24, x + 10, y - 78 + j * 24))}" fill="url(#yellow)"/>' for j in range(8)]
    out += [bell(f"main-{n}", x, y + dy, 26, 52) for n, dy in (("port", -62), ("center", 0), ("starboard", 62))]
    return "".join(out)


def engine_plumes(x, y):
    return "".join(plume(f"main-{n}", x - 52, y + dy, 50, le) for n, dy, le in (("port", -62, 230), ("center", 0, 260), ("starboard", 62, 230)))


def canopy(x, y, k=1.0):
    """Cockpit glass, 160 long at k=1, its rear edge at x."""
    pts = [(16, -50), (86, -46), (134, -24), (152, 0), (134, 24), (86, 46), (16, 50), (0, 28), (0, -28)]
    frame = [(8, -58), (90, -54), (142, -28), (162, 0), (142, 28), (90, 54), (8, 58), (-10, 32), (-10, -32)]
    at_ = lambda ps: [(x + a * k, y + b * k) for a, b in ps]
    s = part(at_(frame), "url(#hullDeep)") + begin("cockpit")
    s += f'<path d="{P(at_(pts))}" fill="#22d3ee" opacity="0.55" filter="url(#glow3)"/>' + part(at_(pts), "url(#window)")
    for (a, b), (c, d), w, o in (((10, -30), (42, -42), 4, 0.85), ((56, -40), (88, -40), 3, 0.7), ((104, -30), (126, -20), 2.5, 0.6)):
        s += line(f"M{x + a * k:.1f},{y + b * k:.1f} L{x + c * k:.1f},{y + d * k:.1f}", "#ffffff", w * k, f'stroke-opacity="{o}" stroke-linecap="round"')
    return s + END


def strip(xa, xb, y, step=54):
    """A dark strake with orange vents along the hull."""
    out = part(box(xa, y - 9, xb, y + 9), "url(#hullDark)", 'opacity="0.7"')
    for x in np.arange(xa + 24, xb - 36, step):
        out += pill(x, y - 3, 30, 6, "#1b222c", 0.75) + pill(x + 2, y - 1.5, 26, 3, "#ff9a3c", 0.55)
    return out


def folded_array(name, x0, y0, x1, y1, n):
    """Solar panels packed like an accordion: n leaves side by side."""
    out = [begin(f"folded-array-{name}"), part(box(x0, y0, x1, y1), "url(#hullDeep)")]
    for k in range(n):
        w = (x1 - x0 - 8) / n
        a, b, c, d = x0 + 4 + k * w + 1.5, y0 + 6, x0 + 4 + (k + 1) * w - 1.5, y1 - 6
        out.append(part(box(a, b, c, d), "url(#panelGrid)"))
        m = [f"M{a:.1f},{b + (d - b) * j / 4:.1f} L{c:.1f},{b + (d - b) * j / 4:.1f}" for j in (1, 2, 3)]
        out.append(line(" ".join(m), "#9fdcff", 1, 'stroke-opacity="0.3"'))
    return "".join(out) + END


# ---------------- the ship ----------------
def docking_arm(name, x, y0, y1, inside):
    """An open arm along y, from its bearing at y0 to its tip at y1; `inside` (+1 or -1) is the side of the slot."""
    sg, h = np.sign(y1 - y0), ARM / 2
    out = [part([(x - h, y0 - sg * h), (x + h, y0 - sg * h), (x + h, y1 - sg * 14), (x + h - 14, y1), (x - h + 14, y1), (x - h, y1 - sg * 14)], "url(#hull)")]
    a, b = x + inside * (h - 4), x + inside * (h - 18)
    out.append(f'<path d="{P(box(a, y0 + sg * 40, b, y1 - sg * 28))}" fill="url(#hullDeep)"/>' + begin(f"docking-lights-{name}"))
    out += [lamp((a + b) / 2, y0 + sg * (70 + k * (abs(y1 - y0) - 130) / 6), 6) for k in range(7)]
    out.append(END)
    for f in (0.3, 0.7):
        y = y0 + (y1 - y0) * f
        out.append(part(box(x - inside * (h - 3), y - 16, x - inside * (h - 15), y + 16), "url(#hullDeep)"))
    out += [f'<path d="{P(box(x - h + 5 + k * 13, y1 - sg * 36, x - h + 12 + k * 13, y1 - sg * 24))}" fill="url(#yellow)"/>' for k in range(3)]
    return "".join(out) + joint((x, y0), 17)


def panel(x0, y0, x1, y1):
    """One solar panel: frame, blue cells, a soft reflection."""
    a, b, c, d = x0 + 5, y0 + 5, x1 - 5, y1 - 5
    grid = " ".join([f"M{a + (c - a) * k / 5:.1f},{b} L{a + (c - a) * k / 5:.1f},{d}" for k in range(1, 5)]
                    + [f"M{a},{b + (d - b) * k / 4:.1f} L{c},{b + (d - b) * k / 4:.1f}" for k in range(1, 4)])
    return (part(box(x0, y0, x1, y1), "url(#hullDeep)") + f'<path d="{P(box(a, b, c, d))}" fill="url(#panelGrid)"/>'
            + line(grid, "#9fdcff", 1, 'stroke-opacity="0.22"')
            + f'<path d="{P([(a, b), (a + (c - a) * 0.6, b), (a, b + (d - b) * 0.6)])}" fill="#ffffff" opacity="0.10"/>')


def thrusters():
    """Attitude thrusters, as on the other ships: blocks under the hull, and their jets, off at rest."""
    found = [(place, *thruster(f"{place}-{SIDE[sg]}", (x, CY + sg * y), (0, sg), (1, 0), f"retro-{SIDE[sg]}" if place == "bow" else None))
             for sg in (-1, 1) for place, x, y in (("bow", 1290, 74), ("stern", 345, 290))]
    blocks = {end: "".join(block for place, block, _ in found if place == end) for end in ("bow", "stern")}
    return blocks, jets_group([jet for *_, jet in found])


def seed():
    """The ship in four groups, so that the station can take it apart: `engines`, `bow`, `wings` and `hub`, from the bottom up."""
    blocks = thrusters()[0]
    engines, bow, wings, hub = [blocks["stern"]], [blocks["bow"]], [], []
    for sg in (-1, 1):
        side = SIDE[sg]
        # engine pod on its pylon
        y = CY + sg * 267
        engines.append(part([(430, CY + sg * 60), (520, CY + sg * 60), (404, y - sg * 10), (330, y - sg * 10)], "url(#hullDark)"))
        engines.append(bell(f"pod-{side}", 300, y, 22, 40))
        engines.append(part([(298, y - 24), (386, y - 24), (396, y - 14), (396, y + 14), (386, y + 24), (298, y + 24)], "url(#hull)") + pill(314, y - 4, 60, 8, "#22d3ee", 0.45))
        # solar panels, under their housings
        for name, x0 in (("aft", 462), ("fore", 1018)):
            for k in range(LEAVES, 0, -1):
                y0, y1 = sorted((CY + sg * (PACK[1] + (k - 1) * LEAF), CY + sg * (PACK[1] + k * LEAF)))
                lamps = wrap(f"light-solar-{name}-{side}", lamp(x0 + 60, y1 - 9 if sg > 0 else y0 + 9, 8, "lampRed" if sg < 0 else "lampGreen")) if k == LEAVES else ""
                wings.append(begin(f"solar-{name}-{side}-{k}", (x0 + 60, (y0 + y1) / 2), f"translateY({-sg * k * LEAF}px)") + panel(x0, y0, x0 + 120, y1) + lamps + END)
    # spine and bow
    hub.append(part([(600, CY - 74), (1000, CY - 74), (1000, CY + 74), (600, CY + 74)], "url(#hull)"))
    engines.append(part([(440, CY - 74), (600, CY - 74), (600, CY + 74), (440, CY + 74)], "url(#hull)"))
    bow.append(part([(1000, CY - 74), (1190, CY - 74), (1190, CY + 74), (1000, CY + 74)], "url(#hull)"))
    for sg in (-1, 1):
        engines.append(strip(470, 600, CY + sg * 54, 44))
        bow.append(strip(1000, 1130, CY + sg * 54, 44))
        ya, yb = sorted((CY + sg * PACK[0], CY + sg * PACK[1]))
        for name, x0 in (("aft", 462), ("fore", 1018)):
            wings.append(folded_array(f"{name}-{SIDE[sg]}", x0 - 4, ya, x0 + 124, yb, 7))
    bow.append(part([(1150, CY - 96), (1220, CY - 90), (1330, CY - 58), (1392, CY - 20), (1400, CY), (1392, CY + 20), (1330, CY + 58), (1220, CY + 90), (1150, CY + 96)], "url(#hull)"))
    for sg in (-1, 1):
        bow.append(part([(1162, CY + sg * 82), (1216, CY + sg * 77), (1296, CY + sg * 54), (1216, CY + sg * 58), (1162, CY + sg * 62)], "url(#hullDark)", 'opacity="0.6"'))
    bow.append(canopy(1214, CY, 0.95) + wrap("light-nose", lamp(1400, CY, 9)))
    engines.append(engine_block(290, CY))
    # terminals: a base on the core with the docking port, and two arms that cross when folded
    for sg in (-1, 1):
        side, face = SIDE[sg], CY + sg * 318
        ya, yb = sorted((CY + sg * 200, face))
        hub.append(part(chamfer(HUB - 226, ya, 452, yb - ya, 22), "url(#hullDark)"))
        hub.append(part(chamfer(HUB - 150, ya + 12, 300, yb - ya - 24, 10), "url(#hullDeep)"))
        hub += [hatch(HUB - 141 + k * 96, (ya + yb) / 2 - 41 + sg * 4, 90, 82) for k in range(3)]
        port = [(HUB - 118, face - sg * 6), (HUB + 118, face - sg * 6), (HUB + 100, face + sg * 18), (HUB - 100, face + sg * 18)]
        d = f"M{HUB - 96},{face + sg * 18} L{HUB + 96},{face + sg * 18}"
        hub.append(part(port, "url(#hullDeep)") + wrap(f"docking-port-glow-{side}", line(d, "#3fe6ff", 9, 'stroke-linecap="round" opacity="0.6" filter="url(#glow3)"')
                                                        + line(d, "#e6ffff", 3.5, 'stroke-linecap="round"')))
        for name, x, y0, d in (("fore", HUB - REACH, INNER, 1), ("aft", HUB + REACH, OUTER, -1)):   # where each arm points when folded
            name = f"{name}-{side}"
            hub.append(begin(f"arm-{name}", (x, CY + sg * y0), f"rotate({-sg * d * 90}deg)") + docking_arm(name, x, CY + sg * y0, CY + sg * TIP, d) + END)
    hub.append(core(HUB, CY, 212))
    for a in (0, 180):                      # sealed ports where the corridors will plug in
        x = HUB + (203 if a == 0 else -203)
        hub.append(part(chamfer(x - 9, CY - 48, 18, 96, 5), "url(#hullDeep)") + line(f"M{x},{CY - 34} L{x},{CY + 34}", "#f2b632", 5, 'stroke-dasharray="10 9.3"'))
    slide = {name: f"translateX({x}px)" for name, x in UNDER_CORE.items()}
    return (begin("engines", (HUB, CY), slide["engines"]) + "".join(engines) + END + begin("bow", (HUB, CY), slide["bow"]) + "".join(bow) + END
            + wrap("wings", "".join(wings)) + wrap("hub", "".join(hub)))


def exhaust():
    """The flames, hidden: the ship has arrived."""
    flames = engine_plumes(290, CY) + "".join(plume(f"pod-{SIDE[sg]}", 260, CY + sg * 267, 40, 190) for sg in (-1, 1))
    return begin("exhaust").replace(">", ' display="none">') + flames + END


sky = background(W, H, 420, [(1500, 110, 36, 1), (1540, 215, 14, 2), (1470, H - 80, 26, 3), (150, 80, 18, 4), (110, H - 90, 24, 5)])
ship = exhaust() + thrusters()[1] + wrap("ship", seed(), (HUB, CY))
svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" shape-rendering="geometricPrecision">
  <title>Founder ship (concept)</title>
  <defs>{"".join(defs)}</defs>
  {sky}
  {ship}
</svg>
'''
save("Founder.svg", svg)
