"""Orbit style: mineral hauler, top view, heading right, engines aft (left)."""
import numpy as np

from orbit_parts import END, SIDE, begin, jets_group, save, thruster, wrap

W, H = 1600, 900
rng = np.random.default_rng(42)
L = np.array([-0.6, -0.8])          # light comes from the upper left (SVG y down)
L = L / np.linalg.norm(L)
OX = 40                              # shift the whole ship right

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
for _ in range(230):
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


bg.append(begin("distant-asteroids") + asteroid(1460, 150, 46, 1) + asteroid(1540, 260, 16, 2) + asteroid(1490, 770, 28, 3)
          + asteroid(250, 110, 18, 4) + asteroid(180, 800, 24, 5) + END + END)

# ---------------- geometry ----------------
CY = 450
ship = []

# engine plumes (drawn first, under the hull)
plumes = []


def plume(x0, cy, h, length, idx, name):
    gid = f"pl{idx}"
    defs.append(f'<linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="{x0 + OX}" y1="0" x2="{x0 + OX - length}" y2="0">'
                '<stop offset="0" stop-color="#3fe6ff" stop-opacity="0.95"/><stop offset="0.25" stop-color="#22d3ee" stop-opacity="0.6"/>'
                '<stop offset="0.6" stop-color="#06b6d4" stop-opacity="0.22"/><stop offset="1" stop-color="#0e7490" stop-opacity="0"/></linearGradient>')
    defs.append(f'<linearGradient id="{gid}c" gradientUnits="userSpaceOnUse" x1="{x0 + OX}" y1="0" x2="{x0 + OX - length * 0.75}" y2="0">'
                '<stop offset="0" stop-color="#ffffff" stop-opacity="1"/><stop offset="0.35" stop-color="#d9fdff" stop-opacity="0.9"/>'
                '<stop offset="0.7" stop-color="#7ff6ff" stop-opacity="0.4"/><stop offset="1" stop-color="#7ff6ff" stop-opacity="0"/></linearGradient>')
    X = lambda v: v + OX
    hw = h / 2
    outer = (f"M{X(x0)},{cy - hw} C{X(x0 - length * 0.15)},{cy - hw * 1.35} {X(x0 - length * 0.55)},{cy - hw * 0.9} {X(x0 - length)},{cy} "
             f"C{X(x0 - length * 0.55)},{cy + hw * 0.9} {X(x0 - length * 0.15)},{cy + hw * 1.35} {X(x0)},{cy + hw}Z")
    cw = hw * 0.45
    core = (f"M{X(x0)},{cy - cw} C{X(x0 - length * 0.2)},{cy - cw * 1.1} {X(x0 - length * 0.5)},{cy - cw * 0.5} {X(x0 - length * 0.75)},{cy} "
            f"C{X(x0 - length * 0.5)},{cy + cw * 0.5} {X(x0 - length * 0.2)},{cy + cw * 1.1} {X(x0)},{cy + cw}Z")
    s = f'<ellipse cx="{X(x0 - length * 0.3):.1f}" cy="{cy}" rx="{length * 0.45:.1f}" ry="{h * 1.1:.1f}" fill="#22d3ee" opacity="0.10" filter="url(#blur14)"/>'
    s += f'<path d="{outer}" fill="url(#{gid})" filter="url(#blur6)"/>'
    s += f'<path d="{core}" fill="url(#{gid}c)" filter="url(#blur2)"/>'
    # shock diamonds
    for j, f in enumerate([0.12, 0.26, 0.42]):
        rx = h * (0.22 - 0.04 * j)
        s += (f'<ellipse cx="{X(x0 - length * f):.1f}" cy="{cy}" rx="{rx:.1f}" ry="{cw * (0.9 - 0.2 * j):.1f}" '
              f'fill="#ffffff" opacity="{0.75 - 0.2 * j:.2f}" filter="url(#blur2)"/>')
    plumes.append(wrap(f"exhaust-{name}", s, (X(x0), cy)))


AFT_X = 300            # nozzle throats / back of engine block
main_cy = [CY - 62, CY, CY + 62]
MAIN = ("port", "center", "starboard")        # the three main engines, top to bottom
nac_cy = [CY - 205, CY + 205]
for i, c in enumerate(main_cy):
    plume(AFT_X - 52, c, 50, 330 if i == 1 else 290, i, f"main-{MAIN[i]}")
for i, c in enumerate(nac_cy):
    plume(AFT_X - 10 - 38, c, 34, 240, 10 + i, f"pod-{SIDE[2 * i - 1]}")

# --- attitude thrusters, under the hull and the nacelles ---
jets = []
for sg in (-1, 1):
    for place, at in (("bow", (1173 + OX, CY + sg * 146)), ("stern", (AFT_X + 80 + OX, CY + sg * 222))):
        block, jet = thruster(f"{place}-{SIDE[sg]}", at, (0, sg), (1, 0), f"retro-{SIDE[sg]}" if place == "bow" else None)
        ship.append(block)
        jets.append(jet)

# --- side nacelles on pylons ---
for k, c in enumerate(nac_cy):
    sgn = -1 if c < CY else 1
    # pylon (angled strut) from engine block to nacelle
    py0, py1 = CY + sgn * 130, c - sgn * 14
    pylon = [(420, py0), (520, py0), (480, py1), (390, py1)]
    ship.append(part(pylon, "url(#hullDark)"))
    # radiator fin along pylon
    ship.append(f'<path d="M{405 + OX},{(py0 + py1) / 2:.1f} L{445 + OX},{(py0 + py1) / 2:.1f}" stroke="#ff9a3c" stroke-opacity="0.75" stroke-width="2" filter="url(#glow3)"/>')
    # nacelle body
    nac = [(AFT_X - 10, c - 17), (AFT_X + 160, c - 17), (AFT_X + 200, c - 10), (AFT_X + 212, c), (AFT_X + 200, c + 10),
           (AFT_X + 160, c + 17), (AFT_X - 10, c + 17)]
    ship.append(part(nac, "url(#hull)"))
    # intake ring and bands
    ship.append(f'<path d="M{AFT_X + 150 + OX},{c - 17} L{AFT_X + 150 + OX},{c + 17}" stroke="#4a5563" stroke-width="3"/>')
    ship.append(f'<path d="M{AFT_X + 40 + OX},{c - 17} L{AFT_X + 40 + OX},{c + 17}" stroke="#4a5563" stroke-width="2"/>')
    ship.append(f'<rect x="{AFT_X + 60 + OX}" y="{c - 4}" width="70" height="8" rx="4" fill="#22d3ee" opacity="0.35"/>')
    # nozzle bell
    bell = [(AFT_X - 10, c - 13), (AFT_X - 10, c + 13), (AFT_X - 48, c + 19), (AFT_X - 48, c - 19)]
    ship.append(part(bell, "url(#nozzle)"))
    ship.append(begin(f"nozzle-glow-pod-{SIDE[sgn]}"))
    ship.append(f'<path d="M{AFT_X - 48 + OX},{c - 19} L{AFT_X - 48 + OX},{c + 19}" stroke="#bff9ff" stroke-width="3" stroke-linecap="round"/>')
    ship.append(f'<path d="M{AFT_X - 48 + OX},{c - 19} L{AFT_X - 48 + OX},{c + 19}" stroke="#3fe6ff" stroke-width="8" stroke-linecap="round" opacity="0.7" filter="url(#glow3)"/>')
    ship.append(END)
    # running light at nacelle tip: port (up) red, starboard (down) green
    lamp = "lampRed" if sgn < 0 else "lampGreen"
    ship.append(wrap(f"light-pod-{SIDE[sgn]}", f'<circle cx="{AFT_X + 212 + OX}" cy="{c}" r="10" fill="url(#{lamp})"/>'))

# --- main hull body ---
BH = 148
body = [(400, CY - BH + 22), (430, CY - BH), (1160, CY - BH), (1205, CY - BH + 18), (1205, CY + BH - 18),
        (1160, CY + BH), (430, CY + BH), (400, CY + BH - 22)]
ship.append(part(body, "url(#hull)"))
# side strakes along the top and bottom edges
for sg in (-1, 1):
    y_out, y_in = CY + sg * (BH - 6), CY + sg * (BH - 24)
    strake = [(470, min(y_out, y_in)), (1150, min(y_out, y_in)), (1150, max(y_out, y_in)), (470, max(y_out, y_in))]
    ship.append(part(strake, "url(#hullDark)", 'opacity="0.7"'))
    for x in range(500, 1110, 54):
        yy = CY + sg * (BH - 15)
        ship.append(f'<rect x="{x + OX}" y="{yy - 3}" width="30" height="6" rx="3" fill="#1b222c" opacity="0.75"/>')
        ship.append(f'<rect x="{x + 2 + OX}" y="{yy - 1.5}" width="26" height="3" rx="1.5" fill="#ff9a3c" opacity="0.55"/>')
# panel seams on the hull
for x in (450, 1180):
    ship.append(f'<path d="M{x + OX},{CY - BH + 26} L{x + OX},{CY + BH - 26}" stroke="#8a95a3" stroke-width="1.5"/>')
    ship.append(f'<path d="M{x + 1.5 + OX},{CY - BH + 26} L{x + 1.5 + OX},{CY + BH - 26}" stroke="#ffffff" stroke-opacity="0.5" stroke-width="1"/>')

# --- engine block (aft) ---
block = [(AFT_X, CY - 100), (AFT_X + 120, CY - 100), (AFT_X + 170, CY - 60), (AFT_X + 170, CY + 60),
         (AFT_X + 120, CY + 100), (AFT_X, CY + 100)]
ship.append(part(block, "url(#hullDark)"))
inner = [(AFT_X + 14, CY - 84), (AFT_X + 112, CY - 84), (AFT_X + 150, CY - 54), (AFT_X + 150, CY + 54),
         (AFT_X + 112, CY + 84), (AFT_X + 14, CY + 84)]
ship.append(part(inner, "url(#hull)"))
# reactor ring (sci-fi core)
rcx, rcy = AFT_X + 78, CY
ship.append(begin("reactor", (rcx + OX, rcy)))
ship.append(f'<circle cx="{rcx + OX}" cy="{rcy}" r="40" fill="url(#hullDeep)"/>')
ship.append(begin("reactor-glow", (rcx + OX, rcy)))
ship.append(f'<circle cx="{rcx + OX}" cy="{rcy}" r="30" fill="none" stroke="#3fe6ff" stroke-width="6" opacity="0.55" filter="url(#glow3)"/>')
ship.append(f'<circle cx="{rcx + OX}" cy="{rcy}" r="30" fill="none" stroke="#bff9ff" stroke-width="2.5"/>')
ship.append(f'<circle cx="{rcx + OX}" cy="{rcy}" r="14" fill="url(#lamp)"/>')
ship.append(END)
ship.append(f'<circle cx="{rcx + OX}" cy="{rcy}" r="40" fill="none" stroke="#ffffff" stroke-opacity="0.35" stroke-width="1.2"/>')
ship.append(begin("reactor-ring", (rcx + OX, rcy)))
for a in range(0, 360, 45):
    ra = np.radians(a)
    ship.append(f'<path d="M{rcx + OX + 34 * np.cos(ra):.1f},{rcy + 34 * np.sin(ra):.1f} L{rcx + OX + 40 * np.cos(ra):.1f},{rcy + 40 * np.sin(ra):.1f}" stroke="#1b222c" stroke-width="3"/>')
ship.append(END + END)
# hazard marks on the block's rear edge: 8 blocks, centred on the ship's axis
for j in range(8):
    y0 = CY - 90 + j * 24
    ship.append(f'<path d="M{AFT_X + 2 + OX},{y0} L{AFT_X + 10 + OX},{y0} L{AFT_X + 10 + OX},{y0 + 12} L{AFT_X + 2 + OX},{y0 + 12}Z" fill="url(#yellow)"/>')

# main engine bells
for i, c in enumerate(main_cy):
    bell = [(AFT_X, c - 18), (AFT_X, c + 18), (AFT_X - 52, c + 26), (AFT_X - 52, c - 26)]
    ship.append(part(bell, "url(#nozzle)"))
    for f in (0.35, 0.7):
        xx = AFT_X - 52 * f
        hh = 18 + 8 * f
        ship.append(f'<path d="M{xx + OX:.1f},{c - hh:.1f} L{xx + OX:.1f},{c + hh:.1f}" stroke="#2a3340" stroke-width="1.5" opacity="0.7"/>')
    ship.append(begin(f"nozzle-glow-main-{MAIN[i]}"))
    ship.append(f'<path d="M{AFT_X - 52 + OX},{c - 26} L{AFT_X - 52 + OX},{c + 26}" stroke="#3fe6ff" stroke-width="10" stroke-linecap="round" opacity="0.75" filter="url(#glow3)"/>')
    ship.append(f'<path d="M{AFT_X - 52 + OX},{c - 26} L{AFT_X - 52 + OX},{c + 26}" stroke="#e6ffff" stroke-width="3.5" stroke-linecap="round"/>')
    ship.append(END)

# --- cargo bay: one compartment, two tight rows of sealed containers ---
NC, CW, CHh, GAP = 5, 130, 106, 4
BX0 = 486
BX1 = BX0 + NC * CW + (NC - 1) * GAP
BY0, BY1 = CY - CHh - GAP / 2 - 8, CY + CHh + GAP / 2 + 8
bay_outer = chamfer(BX0 - 14, BY0 - 8, BX1 - BX0 + 28, BY1 - BY0 + 16, 14)
ship.append(part(bay_outer, "url(#hullDark)"))
bay_in = chamfer(BX0 - 6, BY0, BX1 - BX0 + 12, BY1 - BY0, 10)
ship.append(f'<path d="{P(bay_in)}" fill="url(#bin)"/>')
# bay corner hazard marks
for (hx, hy, sx, sy) in [(BX0 - 14, BY0 - 8, 1, 1), (BX1 + 14, BY0 - 8, -1, 1), (BX0 - 14, BY1 + 8, 1, -1), (BX1 + 14, BY1 + 8, -1, -1)]:
    pass
colors = ["url(#rust)", "url(#steel)"]
for row, y0 in enumerate([CY - GAP / 2 - CHh, CY + GAP / 2]):
    for ci in range(NC):
        x0 = BX0 + ci * (CW + GAP)
        mat = colors[(ci + row) % 2]
        shell = chamfer(x0, y0, CW, CHh, 10)
        ship.append(begin(f"cargo-{row * NC + ci + 1}", (x0 + CW / 2 + OX, y0 + CHh / 2)))
        ship.append(part(shell, mat))
        ix, iy, iw, ih = x0 + 9, y0 + 9, CW - 18, CHh - 18
        ship.append(part(chamfer(ix, iy, iw, ih, 6), "url(#hull)"))
        for k in range(1, 4):
            yy = iy + ih * k / 4
            ship.append(f'<path d="M{ix + 6 + OX},{yy:.1f} L{ix + iw - 6 + OX},{yy:.1f}" stroke="#8a95a3" stroke-width="1.5"/>')
            ship.append(f'<path d="M{ix + 6 + OX},{yy + 1.5:.1f} L{ix + iw - 6 + OX},{yy + 1.5:.1f}" stroke="#ffffff" stroke-opacity="0.5" stroke-width="1"/>')
        ship.append(f'<path d="{P([(ix + iw - 26, iy + ih), (ix + iw, iy + ih - 26), (ix + iw, iy + ih - 6), (ix + iw - 6, iy + ih)])}" fill="url(#yellow)"/>')
        ship.append(f'<circle cx="{ix + 14 + OX}" cy="{iy + 12}" r="3.5" fill="#22d3ee" opacity="0.9"/>')
        ship.append(END)
# rim shadow cast into the bay on the lit side
ship.append(f'<path d="M{BX0 - 6 + OX},{BY0 + 10} L{BX0 - 6 + OX},{BY1 - 10} M{BX0 + 4 + OX},{BY0} L{BX1 - 4 + OX},{BY0}" stroke="#05070d" stroke-opacity="0.45" stroke-width="6"/>')
# --- forward section / command module ---
NX = 1200
bow = [(NX, CY - 132), (NX + 110, CY - 122), (NX + 205, CY - 78), (NX + 258, CY - 30), (NX + 272, CY),
       (NX + 258, CY + 30), (NX + 205, CY + 78), (NX + 110, CY + 122), (NX, CY + 132)]
ship.append(part(bow, "url(#hull)"))
# armour plates on the shoulders
for sg in (-1, 1):
    pl = [(NX + 18, CY + sg * 112), (NX + 106, CY + sg * 104), (NX + 186, CY + sg * 68), (NX + 96, CY + sg * 64), (NX + 18, CY + sg * 74)]
    ship.append(part(pl, "url(#hullDark)", 'opacity="0.6"'))
    # yellow hazard dashes along the bow edges
    A = np.array([NX + 110, CY + sg * 122]); B = np.array([NX + 205, CY + sg * 78])
    for j in range(5):
        t0, t1 = 0.1 + j * 0.17, 0.18 + j * 0.17
        p0, p1 = A + (B - A) * t0, A + (B - A) * t1
        off = np.array([-5, -sg * 10])
        ship.append(f'<path d="{P([tuple(p0), tuple(p1), tuple(p1 + off), tuple(p0 + off)])}" fill="url(#yellow)"/>')
# big cockpit canopy
canopy = [(NX + 110, CY - 50), (NX + 180, CY - 46), (NX + 228, CY - 24), (NX + 246, CY), (NX + 228, CY + 24),
          (NX + 180, CY + 46), (NX + 110, CY + 50), (NX + 94, CY + 28), (NX + 94, CY - 28)]
frame = [(x + (6 if x < NX + 100 else -4 if x > NX + 240 else 0), y) for x, y in canopy]
ship.append(part([(NX + 102, CY - 58), (NX + 184, CY - 54), (NX + 236, CY - 28), (NX + 256, CY), (NX + 236, CY + 28),
                  (NX + 184, CY + 54), (NX + 102, CY + 58), (NX + 84, CY + 32), (NX + 84, CY - 32)], "url(#hullDeep)"))
ship.append(begin("cockpit"))
ship.append(f'<path d="{P(canopy)}" fill="#22d3ee" opacity="0.55" filter="url(#glow3)"/>')
ship.append(part(canopy, "url(#window)"))
ship.append(f'<g clip-path="url(#canopyClip)"><path d="M{NX + 100 + OX},{CY - 30} L{NX + 136 + OX},{CY - 44}" stroke="#ffffff" stroke-opacity="0.85" stroke-width="4" stroke-linecap="round"/>'
            f'<path d="M{NX + 150 + OX},{CY - 40} L{NX + 184 + OX},{CY - 42}" stroke="#ffffff" stroke-opacity="0.7" stroke-width="3" stroke-linecap="round"/>'
            f'<path d="M{NX + 198 + OX},{CY - 30} L{NX + 222 + OX},{CY - 20}" stroke="#ffffff" stroke-opacity="0.6" stroke-width="2.5" stroke-linecap="round"/></g>')
ship.append(END)
defs.append(f'<clipPath id="canopyClip"><path d="{P(canopy)}"/></clipPath>')
# sensor dishes and antennas
for sg in (-1, 1):
    dx, dy = NX + 48, CY + sg * 40
    ship.append(begin(f"sensor-{SIDE[sg]}", (dx + OX, dy)))
    ship.append(f'<circle cx="{dx + OX}" cy="{dy}" r="17" fill="url(#hullDark)"/>')
    ship.append(f'<circle cx="{dx + OX}" cy="{dy}" r="12" fill="url(#hull)"/>')
    ship.append(f'<circle cx="{dx + OX}" cy="{dy}" r="3" fill="#3fe6ff"/>')
    ship.append(f'<path d="M{dx + OX - 8},{dy - 8} A12 12 0 0 1 {dx + OX + 8},{dy - 8}" fill="none" stroke="#ffffff" stroke-opacity="0.6" stroke-width="1.5"/>')
    ship.append(END)
    # short antenna rod rooted inside the hull, lamp at the hull edge (red = port/up, green = starboard/down)
    ship.append(f'<path d="M{NX + 44 + OX},{CY + sg * 116} L{NX + 32 + OX},{CY + sg * 133}" stroke="#b9c2cc" stroke-width="2.5" stroke-linecap="round"/>')
    ship.append(f'<circle cx="{NX + 44 + OX}" cy="{CY + sg * 116}" r="3" fill="#8a95a3"/>')
    lamp = "lampRed" if sg < 0 else "lampGreen"
    ship.append(wrap(f"light-bow-{SIDE[sg]}", f'<circle cx="{NX + 32 + OX}" cy="{CY + sg * 133}" r="7" fill="url(#{lamp})"/>'))
ship.append(wrap("light-nose", f'<circle cx="{NX + 272 + OX}" cy="{CY}" r="9" fill="url(#lamp)"/>'))

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" shape-rendering="geometricPrecision">
  <title>Mineral hauler</title>
  <defs>{"".join(defs)}</defs>
  {"".join(bg)}
  <g data-part="exhaust">{"".join(plumes)}</g>
  {jets_group(jets)}
  {wrap("ship", "".join(ship), (900, CY))}
</svg>
'''
save("Hauler.svg", svg)
