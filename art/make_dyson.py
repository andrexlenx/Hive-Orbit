"""Orbit style: Dyson sphere segment, edge-on from above. Builds both DysonSegment.svg (deployed, sun to the left) and DysonSegmentStowed.svg (wings folded back for leaving the construction bay)."""
import numpy as np

from orbit_parts import END, SIDE, VERTICAL, begin, jets_group, save, thruster, wrap

W, H = 1600, 900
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
for _ in range(230):
    sx, sy = rng.uniform(0, W), rng.uniform(0, H)
    r = rng.choice([0.6, 0.8, 1.0, 1.4], p=[0.45, 0.3, 0.17, 0.08])
    stars.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="{r}" opacity="{rng.uniform(0.3, 0.9):.2f}"/>')
bg.append(f'<g data-part="stars" fill="#e8f4ff">{"".join(stars)}</g>')


# ---------------- extra materials ----------------
lin("cells", [(0, "#1d6fd0", None), (0.5, "#0d4fa0", None), (1, "#062a63", None)], 0, 0, 1, 0)        # facing left
lin("cellsUp", [(0, "#1d6fd0", None), (0.5, "#0d4fa0", None), (1, "#062a63", None)], 0, 0, 0, 1)      # facing up
lin("cellsDown", [(0, "#1d6fd0", None), (0.5, "#0d4fa0", None), (1, "#062a63", None)], 0, 1, 0, 0)    # facing down
defs.append('''
<linearGradient id="glass" x1="0" y1="0" x2="1" y2="0">
  <stop offset="0" stop-color="#fff4c2"/><stop offset="0.18" stop-color="#d9fdff"/>
  <stop offset="0.55" stop-color="#7ff6ff"/><stop offset="1" stop-color="#0e7490"/>
</linearGradient>
<linearGradient id="glassLeft" x1="0" y1="0" x2="1" y2="0">
  <stop offset="0" stop-color="#d9fdff"/><stop offset="0.5" stop-color="#7ff6ff"/><stop offset="1" stop-color="#0e7490"/>
</linearGradient>
<linearGradient id="glassUp" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#d9fdff"/><stop offset="0.5" stop-color="#7ff6ff"/><stop offset="1" stop-color="#0e7490"/>
</linearGradient>
<linearGradient id="glassDown" x1="0" y1="1" x2="0" y2="0">
  <stop offset="0" stop-color="#7ff6ff"/><stop offset="0.6" stop-color="#22d3ee"/><stop offset="1" stop-color="#0e7490"/>
</linearGradient>
''')
bg.append(END)
BASE_DEFS, BASE_BG = list(defs), list(bg)

# ---------------- the sun (deployed view only), far bigger than the segment ----------------
SUN = (-4900, 450, 5000)
SUN_DEFS = f'''
<radialGradient id="sunBody" gradientUnits="userSpaceOnUse" cx="{SUN[0]}" cy="450" r="{SUN[2]}">
  <stop offset="0" stop-color="#fff4c2"/><stop offset="0.9740" stop-color="#fff4c2"/><stop offset="0.9910" stop-color="#ffc23d"/><stop offset="1" stop-color="#ff7a1a"/>
</radialGradient>
<radialGradient id="sunLimb" gradientUnits="userSpaceOnUse" cx="{SUN[0]}" cy="450" r="{SUN[2]}">
  <stop offset="0.9820" stop-color="#ff7a1a" stop-opacity="0"/><stop offset="1" stop-color="#ff7a1a" stop-opacity="0.45"/>
</radialGradient>
<radialGradient id="sunGlow" gradientUnits="userSpaceOnUse" cx="{SUN[0]}" cy="450" r="{SUN[2] + 170}">
  <stop offset="0.9671" stop-color="#ffc23d" stop-opacity="0.6"/><stop offset="0.9770" stop-color="#ff9a3c" stop-opacity="0.2"/>
  <stop offset="1" stop-color="#ff9a3c" stop-opacity="0"/>
</radialGradient>'''


def sun_layers():
    out = [begin("sun"), wrap("sun-glow", f'<circle cx="{SUN[0]}" cy="{SUN[1]}" r="{SUN[2] + 170}" fill="url(#sunGlow)"/>'),
           f'<circle cx="{SUN[0]}" cy="{SUN[1]}" r="{SUN[2]}" fill="url(#sunBody)"/>']
    g = np.random.default_rng(3)
    blobs = []
    for _ in range(60):                              # granulation on the visible part of the disk
        yy = g.uniform(40, 860)
        xe = SUN[0] + np.sqrt(max(SUN[2] ** 2 - (yy - SUN[1]) ** 2, 0))
        xx = g.uniform(xe - 110, xe - 6)
        blobs.append(f'<ellipse cx="{xx:.1f}" cy="{yy:.1f}" rx="{g.uniform(3, 7):.1f}" ry="{g.uniform(5, 11):.1f}" fill="#ffc23d" opacity="{g.uniform(0.15, 0.3):.2f}"/>')
    out.append(f'<g data-part="sun-granulation" filter="url(#blur2)">{"".join(blobs)}</g>')
    out.append(f'<circle cx="{SUN[0]}" cy="{SUN[1]}" r="{SUN[2]}" fill="url(#sunLimb)"/>' + END)
    return out


# ---------------- geometry (always written in DEPLOYED coordinates) ----------------
CY = 450
SX, R = SUN[0], 560 - SUN[0]         # part of a sphere centred on the sun; at this scale its curvature is minimal
GLASS, CELLS, BACK = 16, 24, 12      # collector layers, front to back
T = GLASS + CELLS + BACK
R_BACK = R + T
R_SPINE = R + 120                    # spine of the truss
SPAN = 380                           # the collector runs from CY - 380 to CY + 380
TILE = 2 * SPAN / 10                 # ten tiles
HINGE = 2 * TILE                     # wings start two tiles from the centre: centre section = 4 tiles, each wing = 3


def ang(y):
    """Angle on the sphere for a height y (px) above/below the axis."""
    return np.degrees(np.arcsin(y / R))


def pol(r, y):
    """A point at radius r and height y (px from the axis, along the collector)."""
    t = np.radians(ang(y))
    return (SX + r * np.cos(t), CY + r * np.sin(t))


def band(r0, r1, y0, y1, n=12):
    out = [pol(r1, y) for y in np.linspace(y0, y1, n)]
    return out + [pol(r0, y) for y in np.linspace(y1, y0, n)]


PIVOT = {-1: pol(R_SPINE, -HINGE), 1: pol(R_SPINE, HINGE)}   # the two fold hinges, on the spine


STERN = {-1: (920, 170), 1: (920, 730)}      # outer edge of the end caps, with the wings stowed


def fold(w):
    """Turn of a wing until its spine, hinge to tip, runs straight back (+x): ~90 degrees."""
    cx, cy = np.subtract(pol(R_SPINE, w * SPAN), PIVOT[w])
    return -np.arctan2(cy, cx)


class View:
    """Places deployed-coordinate geometry. In the stowed view each wing is turned 90 degrees about its hinge,
    swinging back so it lies along the bus with its glass facing out."""

    def __init__(self, stowed, frac=1.0):
        self.stowed, self.frac = stowed, frac          # frac < 1: part-way through the fold

    def tf(self, pts, w):
        if not self.stowed or w == 0:
            return [tuple(p) for p in pts]
        px, py = PIVOT[w]
        th = fold(w) * self.frac
        c, s_ = np.cos(th), np.sin(th)
        out = []
        for x, y in pts:
            dx, dy = x - px, y - py
            out.append((px + dx * c - dy * s_, py + dx * s_ + dy * c))
        return out

    def glass(self, w):
        if not self.stowed:
            return "url(#glass)"
        return {0: "url(#glassLeft)", -1: "url(#glassUp)", 1: "url(#glassDown)"}[w]

    def cells(self, w):
        if not self.stowed or w == 0:
            return "url(#cells)"
        return "url(#cellsUp)" if w < 0 else "url(#cellsDown)"


def bar(p, q, w, fill="url(#hull)"):
    p, q = np.array(p, float), np.array(q, float)
    d = (q - p) / np.linalg.norm(q - p)
    nrm = np.array([-d[1], d[0]]) * w / 2
    return [tuple(p + nrm), tuple(q + nrm), tuple(q - nrm), tuple(p - nrm)]


def joint(p, r):
    x, y = p
    return (f'<circle cx="{x + OX:.1f}" cy="{y:.1f}" r="{r}" fill="url(#hullDeep)"/>'
            f'<circle cx="{x + OX:.1f}" cy="{y:.1f}" r="{r * 0.62:.1f}" fill="url(#yellow)"/>'
            f'<circle cx="{x + OX:.1f}" cy="{y:.1f}" r="{r * 0.22:.1f}" fill="#323b48"/>'
            f'<circle cx="{x + OX:.1f}" cy="{y:.1f}" r="{r}" fill="none" stroke="#ffffff" stroke-opacity="0.35" stroke-width="1.2"/>')


def line(pts):
    return "M" + " L".join(f"{x + OX:.1f},{y:.1f}" for x, y in pts)


def plume_r(x0, cy, h, length, idx):
    """Exhaust pointing right (away from the sun)."""
    gid = f"pl{idx}"
    defs.append(f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="{x0}" y1="0" x2="{x0 + length}" y2="0">'
                '<stop offset="0" stop-color="#3fe6ff" stop-opacity="0.95"/><stop offset="0.25" stop-color="#22d3ee" stop-opacity="0.6"/>'
                '<stop offset="0.6" stop-color="#06b6d4" stop-opacity="0.22"/><stop offset="1" stop-color="#0e7490" stop-opacity="0"/></linearGradient>')
    defs.append(f'<linearGradient id="{gid}c" gradientUnits="userSpaceOnUse" x1="{x0}" y1="0" x2="{x0 + length * 0.75}" y2="0">'
                '<stop offset="0" stop-color="#ffffff" stop-opacity="1"/><stop offset="0.35" stop-color="#d9fdff" stop-opacity="0.9"/>'
                '<stop offset="0.7" stop-color="#7ff6ff" stop-opacity="0.4"/><stop offset="1" stop-color="#7ff6ff" stop-opacity="0"/></linearGradient>')
    hw, cw = h / 2, h / 2 * 0.45
    outer = (f"M{x0},{cy - hw} C{x0 + length * 0.15},{cy - hw * 1.35} {x0 + length * 0.55},{cy - hw * 0.9} {x0 + length},{cy} "
             f"C{x0 + length * 0.55},{cy + hw * 0.9} {x0 + length * 0.15},{cy + hw * 1.35} {x0},{cy + hw}Z")
    core = (f"M{x0},{cy - cw} C{x0 + length * 0.2},{cy - cw * 1.1} {x0 + length * 0.5},{cy - cw * 0.5} {x0 + length * 0.75},{cy} "
            f"C{x0 + length * 0.5},{cy + cw * 0.5} {x0 + length * 0.2},{cy + cw * 1.1} {x0},{cy + cw}Z")
    s = f'<ellipse cx="{x0 + length * 0.3:.1f}" cy="{cy}" rx="{length * 0.45:.1f}" ry="{h * 1.1:.1f}" fill="#22d3ee" opacity="0.10" filter="url(#blur14)"/>'
    s += f'<path d="{outer}" fill="url(#{gid})" filter="url(#blur6)"/>'
    s += f'<path d="{core}" fill="url(#{gid}c)" filter="url(#blur2)"/>'
    for j, f in enumerate([0.12, 0.26, 0.42]):
        s += (f'<ellipse cx="{x0 + length * f:.1f}" cy="{cy}" rx="{h * (0.22 - 0.04 * j):.1f}" ry="{cw * (0.9 - 0.2 * j):.1f}" '
              f'fill="#ffffff" opacity="{0.75 - 0.2 * j:.2f}" filter="url(#blur2)"/>')
    return s


# truss layout, in px along the collector
CENTRE_NODES = [-HINGE + 14, 0, HINGE - 14]        # collector nodes of the centre section
CENTRE_SPINE = [-HINGE / 2, HINGE / 2]              # its spine nodes (under the bus)
WING_NODES = [HINGE + 14, SPAN - 14]                # collector nodes of a wing (|y|)
WING_SPINE = (HINGE + SPAN) / 2                     # the wing's spine node (|y|)
BX0, BX1, BH = 672, 872, 120                        # service bus
EX0, EX1 = 864, 944                                 # engine block


def build(stowed, frac=1.0, name=None):
    v = View(stowed, frac)
    defs[:] = BASE_DEFS
    bg = list(BASE_BG)
    plumes, ship, jets = [], [], []
    if not stowed:
        defs.append(SUN_DEFS)
        bg += sun_layers()

    def P2(pts, w):
        return P(v.tf(pts, w))

    def add(pts, fill, w, extra=""):
        ship.append(part(v.tf(pts, w), fill, extra))

    def section(w):
        """One collector section with its truss: w = 0 centre, -1 top wing, +1 bottom wing."""
        name = f"wing-{VERTICAL[w]}" if w else "collector"
        move = f"rotate({np.degrees(fold(w)):.1f}deg)" if w and not stowed else None
        ship.append(begin(name, PIVOT[w] if w else (R + SX, CY), move))
        if w != 0:
            # attitude thruster on the end cap: it points outwards when the wing is stowed, as in flight
            th = 0 if stowed else -fold(w)
            c, s_ = np.cos(th), np.sin(th)
            dx, dy = np.subtract(STERN[w], PIVOT[w])
            block, jet = thruster(f"stern-{SIDE[-w]}", (PIVOT[w][0] + dx * c - dy * s_, PIVOT[w][1] + dx * s_ + dy * c),
                                  (-w * s_, w * c), (-c, -s_))
            ship.append(block)
            jets.append(jet)
            # the coupling block at the tip, under everything
            yt = w * SPAN
            cpl = band(R + 10, R_BACK - 10, min(yt, yt + w * 18), max(yt, yt + w * 18), 3)
            ship.append(part(v.tf(cpl, w), "url(#hullDeep)"))
        if w == 0:
            y0, y1 = -HINGE, HINGE
        else:
            y0, y1 = (-SPAN, -HINGE) if w < 0 else (HINGE, SPAN)
        # -- spine and struts first, under the collector --
        if w == 0:
            add(band(R_SPINE - 9, R_SPINE + 9, y0 + 4, y1 - 4, 12), "url(#hullDark)", w)
            for s in CENTRE_SPINE:
                for n in CENTRE_NODES:
                    if abs(n - s) < HINGE:
                        add(bar(pol(R_BACK - 4, n), pol(R_SPINE, s), 10), "url(#hull)", w)
        else:
            ys = w * WING_SPINE
            add(band(R_SPINE - 9, R_SPINE + 9, (y0 + 4) if w < 0 else (y0 + 6), (y1 - 6) if w < 0 else (y1 - 4), 12), "url(#hullDark)", w)
            for n in WING_NODES:
                add(bar(pol(R_BACK - 4, w * n), pol(R_SPINE, ys), 10), "url(#hull)", w)
        # -- the collector: back plate, cells, glass --
        add(band(R + GLASS + CELLS, R_BACK, y0, y1), "url(#hullDark)", w)
        add(band(R + GLASS, R + GLASS + CELLS, y0, y1), v.cells(w), w)
        for k in (0.33, 0.66):
            rr = R + GLASS + CELLS * k
            pts = v.tf([pol(rr, y) for y in np.linspace(y0 + 6, y1 - 6, 12)], w)
            ship.append(f'<path d="{line(pts)}" fill="none" stroke="#3fa8ff" stroke-opacity="0.45" stroke-width="1"/>')
        g = band(R, R + GLASS, y0, y1)
        ship.append(f'<path d="{P2(g, w)}" fill="#7ff6ff" opacity="0.45" filter="url(#glow3)"/>')
        add(g, v.glass(w), w)
        fe = v.tf([pol(R, y) for y in np.linspace(y0, y1, 12)], w)          # the face toward the sun
        if stowed:
            ship.append(f'<path d="{line(fe)}" fill="none" stroke="#ffffff" stroke-opacity="0.8" stroke-width="1.6"/>')
        else:
            ship.append(f'<path d="{line(fe)}" fill="none" stroke="#ffc23d" stroke-width="7" opacity="0.55" filter="url(#glow3)"/>')
            ship.append(f'<path d="{line(fe)}" fill="none" stroke="#fff4c2" stroke-width="2"/>')
        ship.append(begin(f"{name}-glints"))
        for y in np.arange(y0 + TILE * 0.35, y1, TILE * 1.3):              # glints
            a0, a1 = v.tf([pol(R + 3, y), pol(R + GLASS - 3, y + 14)], w)
            ship.append(f'<path d="M{a0[0] + OX:.1f},{a0[1]:.1f} L{a1[0] + OX:.1f},{a1[1]:.1f}" stroke="#ffffff" stroke-width="2.5" stroke-linecap="round" opacity="0.85"/>')
        ship.append(END)
        for k in range(1, round((y1 - y0) / TILE)):                         # tile ribs
            y = y0 + k * TILE
            add(bar(pol(R - 1, y), pol(R_BACK + 1, y), 5), "url(#hullDeep)", w)
        # -- joints on the truss --
        nodes = CENTRE_NODES if w == 0 else [w * n for n in WING_NODES]
        for n in nodes:
            ship.append(joint(v.tf([pol(R_BACK + 6, n)], w)[0], 9))
        if w != 0:
            ship.append(joint(v.tf([pol(R_SPINE, w * WING_SPINE)], w)[0], 11))
            # -- tip: end cap, hazard blocks, navigation light --
            add(band(R - 4, R_BACK + 4, min(yt - w * 4, yt + w * 26), max(yt - w * 4, yt + w * 26), 4), "url(#hull)", w)
            yb = yt + w * 36
            for k in range(3):
                r0 = R + 14 + k * 10
                ship.append(f'<path d="{P2(band(r0, r0 + 6, yb - 6, yb + 6, 2), w)}" fill="url(#yellow)"/>')
            lp, lq = v.tf([pol(R_BACK - 2, yt + w * 13), pol(R_BACK + 14, yt + w * 13)], w)
            ship.append(part(bar(lp, lq, 6), "url(#hullDark)"))
            ship.append(wrap(f"light-{name}", f'<circle cx="{lq[0] + OX:.1f}" cy="{lq[1]:.1f}" r="11" fill="url(#{"lampRed" if w < 0 else "lampGreen"})"/>'))
        ship.append(END)

    # ---- stowed only: launch locks between the folded spines and the bus, and tail supports (under everything) ----
    if stowed and frac == 1:
        ship.append(begin("launch-locks"))
        for sg in (-1, 1):
            for lx in (740, 830):
                ya, yb_ = CY + sg * (abs(PIVOT[sg][1] - CY) + 2), CY + sg * (BH - 6)
                ship.append(part([(lx, min(ya, yb_)), (lx + 28, min(ya, yb_)), (lx + 28, max(ya, yb_)), (lx, max(ya, yb_))], "url(#hullDeep)"))
                yy = (ya + yb_) / 2
                ship.append(f'<path d="{P([(lx + 4, yy - 4), (lx + 24, yy - 4), (lx + 24, yy + 4), (lx + 4, yy + 4)])}" fill="url(#yellow)"/>')
            ship.append(part(bar((924, CY + sg * 56), (894, CY + sg * (abs(PIVOT[sg][1] - CY) + 2)), 14), "url(#hullDark)"))
        ship.append(END)

    # ---- attitude thrusters at the ends of the centre section. The nose is the glass: port is down ----
    for sg in (-1, 1):
        block, jet = thruster(f"bow-{SIDE[-sg]}", (604, CY + sg * 153), (0, sg), (-1, 0), f"retro-{SIDE[-sg]}")
        ship.append(block)
        jets.append(jet)

    # ---- the collector: wings first, then the centre section (it carries the hinge brackets) ----
    for w in (-1, 1, 0):
        section(w)
    for sg in (-1, 1):                                             # fold hinges, always on top
        ship.append(joint(PIVOT[sg], 15))
    if stowed and frac == 1:
        for sg in (-1, 1):
            ship.append(joint((924, CY + sg * 56), 8))

    # ---- radiators: deployed only, they retract into the bus for transport ----
    if not stowed:
        for sg in (-1, 1):
            y_in, y_out = CY + sg * (BH - 10), CY + sg * (BH + 96)
            x0, x1 = 766, 844
            ry0, ry1 = min(y_in, y_out), max(y_in, y_out)
            ship.append(begin(f"radiator-{VERTICAL[sg]}", ((x0 + x1) / 2 + OX, y_in)))
            ship.append(part(chamfer(x0, ry0, x1 - x0, ry1 - ry0, 10), "url(#hullDeep)"))
            ship.append(f'<path d="{P([(x0 + 8, ry0 + 8), (x1 - 8, ry0 + 8), (x1 - 8, ry1 - 8), (x0 + 8, ry1 - 8)])}" fill="url(#hullDark)"/>')
            ship.append(begin(f"radiator-{VERTICAL[sg]}-glow"))
            for yy in np.arange(ry0 + 18, ry1 - 10, 13):
                ship.append(f'<path d="M{x0 + 16 + OX},{yy:.1f} L{x1 - 16 + OX},{yy:.1f}" stroke="#ff9a3c" stroke-width="2.2" opacity="0.7" filter="url(#glow3)"/>')
                ship.append(f'<path d="M{x0 + 16 + OX},{yy:.1f} L{x1 - 16 + OX},{yy:.1f}" stroke="#ffc23d" stroke-width="1" opacity="0.9"/>')
            ship.append(END + END)

    # ---- engine (under the bus) ----
    NZ = EX1 + 46
    plumes.append(wrap("exhaust-main", plume_r(NZ, CY, 46, 210, 0) if stowed else plume_r(NZ, CY, 52, 300, 0), (NZ, CY)))
    blk = [(EX0, CY - 44), (EX0 + 26, CY - 66), (EX1, CY - 66), (EX1, CY + 66), (EX0 + 26, CY + 66), (EX0, CY + 44)]
    ship.append(part(blk, "url(#hullDark)"))
    ship.append(part([(EX0 + 12, CY - 38), (EX0 + 32, CY - 54), (EX1 - 12, CY - 54), (EX1 - 12, CY + 54), (EX0 + 32, CY + 54), (EX0 + 12, CY + 38)], "url(#hull)"))
    rcx = EX0 + 44
    ship.append(begin("reactor", (rcx + OX, CY)))
    ship.append(f'<circle cx="{rcx + OX}" cy="{CY}" r="28" fill="url(#hullDeep)"/>')
    ship.append(begin("reactor-glow", (rcx + OX, CY)))
    ship.append(f'<circle cx="{rcx + OX}" cy="{CY}" r="20" fill="none" stroke="#3fe6ff" stroke-width="5" opacity="0.55" filter="url(#glow3)"/>')
    ship.append(f'<circle cx="{rcx + OX}" cy="{CY}" r="20" fill="none" stroke="#bff9ff" stroke-width="2"/>')
    ship.append(f'<circle cx="{rcx + OX}" cy="{CY}" r="9" fill="url(#lamp)"/>')
    ship.append(END)
    ship.append(f'<circle cx="{rcx + OX}" cy="{CY}" r="28" fill="none" stroke="#ffffff" stroke-opacity="0.35" stroke-width="1.2"/>')
    ship.append(begin("reactor-ring", (rcx + OX, CY)))
    for a in range(0, 360, 45):
        ra = np.radians(a)
        ship.append(f'<path d="M{rcx + OX + 23 * np.cos(ra):.1f},{CY + 23 * np.sin(ra):.1f} L{rcx + OX + 28 * np.cos(ra):.1f},{CY + 28 * np.sin(ra):.1f}" stroke="#1b222c" stroke-width="2.5"/>')
    ship.append(END + END)
    for j in range(5):
        y0 = CY - 58 + j * 24
        ship.append(f'<path d="M{EX1 - 9 + OX},{y0} L{EX1 - 2 + OX},{y0} L{EX1 - 2 + OX},{y0 + 12} L{EX1 - 9 + OX},{y0 + 12}Z" fill="url(#yellow)"/>')
    ship.append(part([(EX1, CY - 18), (NZ, CY - 27), (NZ, CY + 27), (EX1, CY + 18)], "url(#nozzle)"))
    for f in (0.35, 0.7):
        xx, hh = EX1 + 46 * f, 18 + 9 * f
        ship.append(f'<path d="M{xx + OX:.1f},{CY - hh:.1f} L{xx + OX:.1f},{CY + hh:.1f}" stroke="#2a3340" stroke-width="1.5" opacity="0.7"/>')
    ship.append(begin("nozzle-glow-main"))
    ship.append(f'<path d="M{NZ + OX},{CY - 27} L{NZ + OX},{CY + 27}" stroke="#3fe6ff" stroke-width="10" stroke-linecap="round" opacity="0.75" filter="url(#glow3)"/>')
    ship.append(f'<path d="M{NZ + OX},{CY - 27} L{NZ + OX},{CY + 27}" stroke="#e6ffff" stroke-width="3.5" stroke-linecap="round"/>')
    ship.append(END)

    # ---- service bus ----
    ship.append(part(chamfer(BX0, CY - BH, BX1 - BX0, 2 * BH, 22), "url(#hull)"))
    for sg in (-1, 1):
        y_out, y_in = CY + sg * (BH - 5), CY + sg * (BH - 19)
        ship.append(part([(BX0 + 30, min(y_out, y_in)), (BX1 - 30, min(y_out, y_in)), (BX1 - 30, max(y_out, y_in)), (BX0 + 30, max(y_out, y_in))],
                         "url(#hullDark)", 'opacity="0.7"'))
        for x in range(BX0 + 46, BX1 - 50, 44):
            yy = CY + sg * (BH - 12)
            ship.append(f'<rect x="{x + OX}" y="{yy - 3}" width="26" height="6" rx="3" fill="#1b222c" opacity="0.75"/>')
            ship.append(f'<rect x="{x + 2 + OX}" y="{yy - 1.5}" width="22" height="3" rx="1.5" fill="#ff9a3c" opacity="0.55"/>')
    HW, HHt, HG = 80, 84, 8
    for y0 in (CY - HG / 2 - HHt, CY + HG / 2):
        x0 = BX0 + 18
        ship.append(part(chamfer(x0, y0, HW, HHt, 10), "url(#hullDeep)"))
        ix, iy, iw, ih = x0 + 7, y0 + 7, HW - 14, HHt - 14
        ship.append(part(chamfer(ix, iy, iw, ih, 6), "url(#hull)"))
        for k in (1, 2):
            yy = iy + ih * k / 3
            ship.append(f'<path d="M{ix + 8 + OX},{yy:.1f} L{ix + iw - 8 + OX},{yy:.1f}" stroke="#8a95a3" stroke-width="1.5"/>')
            ship.append(f'<path d="M{ix + 8 + OX},{yy + 1.5:.1f} L{ix + iw - 8 + OX},{yy + 1.5:.1f}" stroke="#ffffff" stroke-opacity="0.5" stroke-width="1"/>')
        ship.append(f'<path d="{P([(ix + iw - 22, iy + ih), (ix + iw, iy + ih - 22), (ix + iw, iy + ih - 6), (ix + iw - 6, iy + ih)])}" fill="url(#yellow)"/>')
        ship.append(f'<circle cx="{ix + 11 + OX}" cy="{iy + 10}" r="3.5" fill="#22d3ee" opacity="0.9"/>')
    CX0 = BX0 + 112
    ship.append(part(chamfer(CX0, CY - 88, 62, 176, 10), "url(#hullDeep)"))
    ship.append(part(chamfer(CX0 + 7, CY - 81, 48, 162, 6), "url(#hullDark)"))
    ship.append(begin("bus-windows"))
    for k in range(6):
        yy = CY - 70 + k * 25
        ship.append(f'<rect x="{CX0 + 19 + OX}" y="{yy}" width="24" height="14" rx="3" fill="url(#window)"/>')
        ship.append(f'<path d="M{CX0 + 22 + OX},{yy + 3} L{CX0 + 22 + OX},{yy + 9}" stroke="#ffffff" stroke-opacity="0.8" stroke-width="1.5" stroke-linecap="round"/>')
    ship.append(END)

    title = "Dyson sphere segment, stowed" if stowed else "Dyson sphere segment"
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" shape-rendering="geometricPrecision">
  <title>{title}</title>
  <defs>{"".join(defs)}</defs>
  {"".join(bg)}
  <g data-part="exhaust">{"".join(plumes)}</g>
  {jets_group(jets)}
  {wrap("ship", "".join(ship), (775, CY))}
</svg>
'''
    name = name or ("DysonSegmentStowed.svg" if stowed else "DysonSegment.svg")
    save(name, svg)


build(False)
build(True)
