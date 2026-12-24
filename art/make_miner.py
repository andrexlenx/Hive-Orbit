"""Orbit style: mining ship landed on a huge asteroid, drilling it; top view, heading right."""
import numpy as np

from orbit_parts import END, SIDE, begin, jets_group, save, thruster, wrap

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


bg.append(begin("distant-asteroids") + asteroid(120, 110, 18, 4) + asteroid(250, 830, 22, 5) + asteroid(700, 80, 14, 6)
          + asteroid(780, 835, 20, 7) + asteroid(1190, 85, 16, 8) + END + END)

# ---------------- geometry ----------------
CY = 450
ship = []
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


# ---------------- the asteroid: far bigger than the ship ----------------
# drill assembly, front to back: boom -> motor -> mounting ring -> drill head
HF_X, BOOM_LEN, MW, MH, DL, DH = 1010, 100, 113, 90, 130, 76    # motor 180 tall (the max), ring 168, drill + teeth ~173
BW = 44                                      # boom half width
RR = 1000
g_r = np.random.default_rng(21)
t_r = np.linspace(0, 2 * np.pi, 720, endpoint=False)
harm = [(7, 0.006, g_r.uniform(0, 6)), (13, 0.003, g_r.uniform(0, 6)), (29, 0.0012, g_r.uniform(0, 6))]


def rock_r(t):
    return RR * (1 + sum(a * np.sin(k * t + p) for k, a, p in harm))


def rock_pt(t, inset=0.0):
    r = rock_r(t) - inset
    return RCX + r * np.cos(t), CY + r * np.sin(t)


TIP_X = HF_X + BOOM_LEN - 6 + MW + 8 + DL     # where the drill tip ends
RCX = TIP_X - 30 + rock_r(np.pi)              # place the rock so the tip bites 30px in


def rock_t(dy):
    """Angle on the visible limb at a vertical offset dy from the ship's axis."""
    return np.pi - np.arcsin(dy / RR)


rock_d = "M" + " L".join(f"{x + OX:.1f},{y:.1f}" for x, y in (rock_pt(t) for t in t_r)) + "Z"
CONTACT_X = rock_pt(np.pi)[0]
DRILL_TIP = CONTACT_X + 30

defs.append(f'<clipPath id="rockClip"><path d="{rock_d}"/></clipPath>')
GL = RR + 70
f0 = RR / GL
defs.append(f'<radialGradient id="bigRock" gradientUnits="userSpaceOnUse" cx="{1380 + OX}" cy="120" r="950">'
            '<stop offset="0" stop-color="#f3f1ea"/><stop offset="0.4" stop-color="#b3b0a6"/>'
            '<stop offset="0.8" stop-color="#7c7a74"/><stop offset="1" stop-color="#4a4844"/></radialGradient>')
defs.append(f'<radialGradient id="bigRockGlow" gradientUnits="userSpaceOnUse" cx="{RCX + OX}" cy="{CY}" r="{GL}">'
            f'<stop offset="{f0 * 0.99:.4f}" stop-color="#f1f5ff" stop-opacity="0.8"/>'
            f'<stop offset="{f0:.4f}" stop-color="#b8c8ea" stop-opacity="0.45"/>'
            f'<stop offset="{f0 + (1 - f0) * 0.35:.4f}" stop-color="#93a7d4" stop-opacity="0.15"/>'
            '<stop offset="1" stop-color="#4a5f8f" stop-opacity="0"/></radialGradient>')
defs.append('<radialGradient id="hole" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#05070d"/>'
            '<stop offset="0.6" stop-color="#1b222c"/><stop offset="1" stop-color="#3a3834" stop-opacity="0"/></radialGradient>')

rock = [f'<circle cx="{RCX + OX}" cy="{CY}" r="{GL}" fill="url(#bigRockGlow)"/>', f'<path d="{rock_d}" fill="url(#bigRock)"/>']
inner = []
placed = []
tries = 0
while len(placed) < 14 and tries < 3000:
    tries += 1
    cx_, cy_ = g_r.uniform(CONTACT_X + 30, 1640), g_r.uniform(-30, 930)
    cr = float(np.clip(8 + 30 * g_r.pareto(2.2), 8, 60))
    if np.hypot(cx_ - RCX, cy_ - CY) > RR - cr * 0.5:
        continue
    if abs(cy_ - CY) < 90 + cr and cx_ < CONTACT_X + 140:
        continue
    if any(np.hypot(cx_ - a, cy_ - b) < (cr + q) * 1.1 for a, b, q in placed):
        continue
    placed.append((cx_, cy_, cr))
    # Orbit crater lighting: dark floor offset toward the light, bright rim at the lower right
    inner.append(f'<ellipse cx="{cx_ + OX + cr * 0.08:.1f}" cy="{cy_ + cr * 0.08:.1f}" rx="{cr * 0.82:.1f}" ry="{cr:.1f}" fill="#ffffff" opacity="0.14"/>'
                 f'<ellipse cx="{cx_ + OX:.1f}" cy="{cy_:.1f}" rx="{cr * 0.78:.1f}" ry="{cr * 0.95:.1f}" fill="#5d5b55" opacity="0.5"/>')
inner.append(f'<ellipse cx="{CONTACT_X + 22 + OX:.1f}" cy="{CY}" rx="60" ry="80" fill="url(#hole)"/>')
rock.append(f'<g clip-path="url(#rockClip)">{"".join(inner)}</g>')
bg.append(wrap("asteroid", "".join(rock)))

# ---------------- engines ----------------
AFT_X = 260
main_cy = [CY - 62, CY, CY + 62]
MAIN = ("port", "center", "starboard")        # the three main engines, top to bottom
nac_cy = [CY - 205, CY + 205]
for i, c in enumerate(main_cy):
    plume(AFT_X - 52, c, 50, 230 if i == 1 else 205, i, f"main-{MAIN[i]}")
for i, c in enumerate(nac_cy):
    plume(AFT_X - 48, c, 34, 175, 10 + i, f"pod-{SIDE[2 * i - 1]}")

BH = 140
# --- attitude thrusters, under the hull and the pods ---
jets = []
for sg in (-1, 1):
    for place, at in (("bow", (900 + OX, CY + sg * BH)), ("stern", (AFT_X + 80 + OX, CY + sg * 222))):
        block, jet = thruster(f"{place}-{SIDE[sg]}", at, (0, sg), (1, 0), f"retro-{SIDE[sg]}" if place == "bow" else None)
        ship.append(block)
        jets.append(jet)

# --- side engine pods on angled arms (same as the hauler) ---
for c in nac_cy:
    sgn = -1 if c < CY else 1
    py0, py1 = CY + sgn * (BH - 12), c - sgn * 14
    ship.append(part([(380, py0), (480, py0), (440, py1), (350, py1)], "url(#hullDark)"))
    ship.append(f'<path d="M{385 + OX},{(py0 + py1) / 2:.1f} L{425 + OX},{(py0 + py1) / 2:.1f}" stroke="#ff9a3c" stroke-opacity="0.75" stroke-width="2" filter="url(#glow3)"/>')
    nac = [(AFT_X - 10, c - 17), (AFT_X + 160, c - 17), (AFT_X + 200, c - 10), (AFT_X + 212, c), (AFT_X + 200, c + 10),
           (AFT_X + 160, c + 17), (AFT_X - 10, c + 17)]
    ship.append(part(nac, "url(#hull)"))
    ship.append(f'<path d="M{AFT_X + 150 + OX},{c - 17} L{AFT_X + 150 + OX},{c + 17}" stroke="#4a5563" stroke-width="3"/>')
    ship.append(f'<path d="M{AFT_X + 40 + OX},{c - 17} L{AFT_X + 40 + OX},{c + 17}" stroke="#4a5563" stroke-width="2"/>')
    ship.append(f'<rect x="{AFT_X + 60 + OX}" y="{c - 4}" width="70" height="8" rx="4" fill="#22d3ee" opacity="0.35"/>')
    ship.append(part([(AFT_X - 10, c - 13), (AFT_X - 10, c + 13), (AFT_X - 48, c + 19), (AFT_X - 48, c - 19)], "url(#nozzle)"))
    ship.append(begin(f"nozzle-glow-pod-{SIDE[sgn]}"))
    ship.append(f'<path d="M{AFT_X - 48 + OX},{c - 19} L{AFT_X - 48 + OX},{c + 19}" stroke="#bff9ff" stroke-width="3" stroke-linecap="round"/>')
    ship.append(f'<path d="M{AFT_X - 48 + OX},{c - 19} L{AFT_X - 48 + OX},{c + 19}" stroke="#3fe6ff" stroke-width="8" stroke-linecap="round" opacity="0.7" filter="url(#glow3)"/>')
    ship.append(END)
    ship.append(wrap(f"light-pod-{SIDE[sgn]}", f'<circle cx="{AFT_X + 212 + OX}" cy="{c}" r="10" fill="url(#{"lampRed" if sgn < 0 else "lampGreen"})"/>'))

# --- main hull ---
HF = 1010                                    # hull front
# The drill and the legs are drawn BEFORE the hull: they come out from under it, and fold back there.
# --- drill boom ---
MX0 = HF + BOOM_LEN - 6                      # motor housing starts where the boom ends
ship.append(begin("drill", stowed=f"translateX({HF - 10 - TIP_X:g}px)"))   # the tip stops 10px inside the nose
ship.append(begin("drill-boom"))
ship.append(part([(HF - 60, CY - BW), (MX0 + 10, CY - BW), (MX0 + 10, CY + BW), (HF - 60, CY + BW)], "url(#hullDark)"))
# hydraulic lines along the boom, held by two clamps
for sg in (-1, 1):
    yl = CY + sg * 22
    ship.append(f'<path d="M{HF - 30 + OX},{yl} L{MX0 + 6 + OX},{yl}" stroke="#c9d1da" stroke-width="5" stroke-opacity="0.85" stroke-linecap="round"/>')
    ship.append(f'<path d="M{HF - 30 + OX},{yl + 2.5} L{MX0 + 6 + OX},{yl + 2.5}" stroke="#323b48" stroke-width="1.4" stroke-opacity="0.8"/>')
    ship.append(f'<path d="M{HF - 30 + OX},{yl - 1.5} L{MX0 + 6 + OX},{yl - 1.5}" stroke="#ffffff" stroke-width="1" stroke-opacity="0.6"/>')
for xc in (HF + 26, HF + 64):
    ship.append(part([(xc, CY - BW + 6), (xc + 10, CY - BW + 6), (xc + 10, CY + BW - 6), (xc, CY + BW - 6)], "url(#hullDeep)"))

ship.append(END)

# --- motor housing and mounting ring ---
DB = MX0 + MW + 8                            # drill head base
ship.append(begin("drill-motor"))
ship.append(part(chamfer(MX0, CY - MH, MW, 2 * MH, 19), "url(#yellow)"))
for k in range(6):                           # cooling fins across the housing
    x = MX0 + 19 + k * 15
    ship.append(f'<path d="M{x + OX},{CY - MH + 20} L{x + OX},{CY + MH - 20}" stroke="#7a5a10" stroke-width="4" stroke-linecap="round" opacity="0.55"/>')
    ship.append(f'<path d="M{x - 2.5 + OX},{CY - MH + 20} L{x - 2.5 + OX},{CY + MH - 20}" stroke="#fff0b8" stroke-width="1.2" opacity="0.6"/>')
ship.append(part([(DB - 14, CY - DH - 8), (DB, CY - DH - 8), (DB, CY + DH + 8), (DB - 14, CY + DH + 8)], "url(#hullDeep)"))

ship.append(END)

# drill head: an ogive cone with spiral flutes and carbide teeth
tt = np.linspace(0, 1, 24)
upper = [(DB + DL * t, CY - DH * (1 - t ** 1.6)) for t in tt]
cone = upper + [(x, 2 * CY - y) for x, y in reversed(upper[:-1])]
defs.append(f'<clipPath id="coneClip"><path d="{P(cone)}"/></clipPath>')
ship.append(begin("drill-head", (DB + OX, CY)))
ship.append(f'<path d="{P(cone)}" fill="url(#nozzle)"/>')
flutes = []
for k in range(-4, 8):
    x0 = DB + k * 30
    flutes.append(f'<path d="{P([(x0, CY - DH - 4), (x0 + 18, CY - DH - 4), (x0 + 62, CY + DH + 4), (x0 + 44, CY + DH + 4)])}" fill="#323b48" opacity="0.55"/>')
    flutes.append(f'<path d="M{x0 + 18 + OX},{CY - DH - 4} L{x0 + 62 + OX},{CY + DH + 4}" stroke="#ffffff" stroke-opacity="0.55" stroke-width="1.8"/>')
ship.append(f'<g clip-path="url(#coneClip)">{wrap("drill-flutes", "".join(flutes))}<path d="{P(cone)}" fill="url(#highlightCone)"/></g>')
defs.append('<linearGradient id="highlightCone" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff" stop-opacity="0.35"/><stop offset="0.45" stop-color="#ffffff" stop-opacity="0"/><stop offset="1" stop-color="#05070d" stop-opacity="0.25"/></linearGradient>')
ship.append(edges(cone))
for t in (0.12, 0.32, 0.52, 0.72):          # carbide teeth along both edges
    for sg in (-1, 1):
        x = DB + DL * t
        y = CY + sg * DH * (1 - t ** 1.6)
        tooth = [(x - 10, y), (x + 10, y), (x + 3, y + sg * 13)]
        ship.append(part(tooth, "url(#hull)"))
ship.append(begin("drill-motion"))
# motion arcs: the head is spinning
for sg in (-1, 1):
    ship.append(f'<path d="M{DB + DL * 0.08 + OX:.1f},{CY + sg * DH * 1.08:.1f} Q{DB + DL * 0.45 + OX:.1f},{CY + sg * DH * 1.16:.1f} {DB + DL * 0.78 + OX:.1f},{CY + sg * DH * 0.75:.1f}" fill="none" stroke="#ffffff" stroke-opacity="0.35" stroke-width="2" stroke-linecap="round"/>')

ship.append(END + END + END)

# --- landing legs braced on the rock ---


def seg_poly(p0, p1, w, c=5):
    p0, p1 = np.array(p0, float), np.array(p1, float)
    d = (p1 - p0) / np.linalg.norm(p1 - p0)
    n = np.array([-d[1], d[0]]) * w / 2
    return [tuple(p0 + n + d * c), tuple(p1 + n - d * c), tuple(p1 + n * 0.6), tuple(p1 - n * 0.6),
            tuple(p1 - n - d * c), tuple(p0 - n + d * c), tuple(p0 - n * 0.6), tuple(p0 + n * 0.6)]


def joint(p, r):
    x, y = p
    return (f'<circle cx="{x + OX:.1f}" cy="{y:.1f}" r="{r}" fill="url(#hullDeep)"/>'
            f'<circle cx="{x + OX:.1f}" cy="{y:.1f}" r="{r * 0.62:.1f}" fill="url(#yellow)"/>'
            f'<circle cx="{x + OX:.1f}" cy="{y:.1f}" r="{r * 0.22:.1f}" fill="#323b48"/>'
            f'<circle cx="{x + OX:.1f}" cy="{y:.1f}" r="{r}" fill="none" stroke="#ffffff" stroke-opacity="0.35" stroke-width="1.2"/>')


# stowed, the thigh points aft along the edge of the hull and the shin comes back under it
FOLD_HIP, FOLD_KNEE = 143, 153
for sg in (-1, 1):
    HIP = (944, CY + sg * (BH - 32))                   # hip bearing, under the hull's front shoulder
    tf = rock_t(sg * 262)
    FOOT = np.array(rock_pt(tf, inset=3))              # pad pressed slightly into the surface
    nrm = np.array([np.cos(tf), np.sin(tf)])           # outward normal of the rock
    tan = np.array([-nrm[1], nrm[0]])
    ANK = tuple(FOOT + nrm * 24)                       # ankle bearing just above the pad
    # knee: halfway along, pushed outward (away from the ship's axis)
    mid = (np.array(HIP) + np.array(ANK)) / 2
    KNEE = tuple(mid + np.array([-10, sg * 62]))
    ship.append(begin(f"leg-{SIDE[sg]}", (HIP[0] + OX, HIP[1]), f"rotate({sg * FOLD_HIP}deg)"))
    ship.append(part(seg_poly(HIP, KNEE, 26), "url(#hullDark)"))
    ship.append(joint(HIP, 22))
    ship.append(begin(f"leg-{SIDE[sg]}-shin", (KNEE[0] + OX, KNEE[1]), f"rotate({-sg * FOLD_KNEE}deg)"))
    ship.append(part(seg_poly(KNEE, ANK, 22), "url(#hullDark)"))
    pad_c = FOOT + nrm * 7
    pad = [tuple(pad_c + tan * u + nrm * v) for u, v in [(-40, -7), (40, -7), (46, 0), (40, 7), (-40, 7), (-46, 0)]]
    ship.append(part(pad, "url(#hullDeep)"))
    ship.append(part([tuple(np.array(ANK) + tan * u + nrm * v) for u, v in [(-12, -20), (12, -20), (12, 4), (-12, 4)]], "url(#hullDark)"))
    ship.append(joint(ANK, 13))
    ship.append(joint(KNEE, 17))
    ship.append(END + END)

# --- hull ---
hull = [(380, CY - BH + 22), (410, CY - BH), (960, CY - BH), (HF, CY - BH + 30), (HF, CY + BH - 30),
        (960, CY + BH), (410, CY + BH), (380, CY + BH - 22)]
ship.append(part(hull, "url(#hull)"))
for sg in (-1, 1):
    y_out, y_in = CY + sg * (BH - 5), CY + sg * (BH - 21)
    ship.append(part([(450, min(y_out, y_in)), (930, min(y_out, y_in)), (930, max(y_out, y_in)), (450, max(y_out, y_in))],
                     "url(#hullDark)", 'opacity="0.7"'))
    for x in range(474, 900, 54):
        yy = CY + sg * (BH - 13)
        ship.append(f'<rect x="{x + OX}" y="{yy - 3}" width="30" height="6" rx="3" fill="#1b222c" opacity="0.75"/>')
        ship.append(f'<rect x="{x + 2 + OX}" y="{yy - 1.5}" width="26" height="3" rx="1.5" fill="#ff9a3c" opacity="0.55"/>')

# --- engine section (same as the hauler) ---
block = [(AFT_X, CY - 100), (AFT_X + 120, CY - 100), (AFT_X + 170, CY - 60), (AFT_X + 170, CY + 60),
         (AFT_X + 120, CY + 100), (AFT_X, CY + 100)]
ship.append(part(block, "url(#hullDark)"))
ship.append(part([(AFT_X + 14, CY - 84), (AFT_X + 112, CY - 84), (AFT_X + 150, CY - 54), (AFT_X + 150, CY + 54),
                  (AFT_X + 112, CY + 84), (AFT_X + 14, CY + 84)], "url(#hull)"))
rcx = AFT_X + 78
ship.append(begin("reactor", (rcx + OX, CY)))
ship.append(f'<circle cx="{rcx + OX}" cy="{CY}" r="40" fill="url(#hullDeep)"/>')
ship.append(begin("reactor-glow", (rcx + OX, CY)))
ship.append(f'<circle cx="{rcx + OX}" cy="{CY}" r="30" fill="none" stroke="#3fe6ff" stroke-width="6" opacity="0.55" filter="url(#glow3)"/>')
ship.append(f'<circle cx="{rcx + OX}" cy="{CY}" r="30" fill="none" stroke="#bff9ff" stroke-width="2.5"/>')
ship.append(f'<circle cx="{rcx + OX}" cy="{CY}" r="14" fill="url(#lamp)"/>')
ship.append(END)
ship.append(f'<circle cx="{rcx + OX}" cy="{CY}" r="40" fill="none" stroke="#ffffff" stroke-opacity="0.35" stroke-width="1.2"/>')
ship.append(begin("reactor-ring", (rcx + OX, CY)))
for a in range(0, 360, 45):
    ra = np.radians(a)
    ship.append(f'<path d="M{rcx + OX + 34 * np.cos(ra):.1f},{CY + 34 * np.sin(ra):.1f} L{rcx + OX + 40 * np.cos(ra):.1f},{CY + 40 * np.sin(ra):.1f}" stroke="#1b222c" stroke-width="3"/>')
ship.append(END + END)
for j in range(8):                           # hazard blocks, centred on the axis
    y0 = CY - 90 + j * 24
    ship.append(f'<path d="M{AFT_X + 2 + OX},{y0} L{AFT_X + 10 + OX},{y0} L{AFT_X + 10 + OX},{y0 + 12} L{AFT_X + 2 + OX},{y0 + 12}Z" fill="url(#yellow)"/>')
for i, c in enumerate(main_cy):
    ship.append(part([(AFT_X, c - 18), (AFT_X, c + 18), (AFT_X - 52, c + 26), (AFT_X - 52, c - 26)], "url(#nozzle)"))
    for f in (0.35, 0.7):
        xx, hh = AFT_X - 52 * f, 18 + 8 * f
        ship.append(f'<path d="M{xx + OX:.1f},{c - hh:.1f} L{xx + OX:.1f},{c + hh:.1f}" stroke="#2a3340" stroke-width="1.5" opacity="0.7"/>')
    ship.append(begin(f"nozzle-glow-main-{MAIN[i]}"))
    ship.append(f'<path d="M{AFT_X - 52 + OX},{c - 26} L{AFT_X - 52 + OX},{c + 26}" stroke="#3fe6ff" stroke-width="10" stroke-linecap="round" opacity="0.75" filter="url(#glow3)"/>')
    ship.append(f'<path d="M{AFT_X - 52 + OX},{c - 26} L{AFT_X - 52 + OX},{c + 26}" stroke="#e6ffff" stroke-width="3.5" stroke-linecap="round"/>')
    ship.append(END)

# --- sealed hatches (2 x 2) and a vent grille in the middle of the hull ---
HW, HHt, HG = 118, 96, 8                     # hatch width, height, gap
for col in range(2):
    x0 = 456 + col * (HW + HG)
    for y0 in (CY - HG / 2 - HHt, CY + HG / 2):
        ship.append(part(chamfer(x0, y0, HW, HHt, 10), "url(#hullDeep)"))
        ix, iy, iw, ih = x0 + 7, y0 + 7, HW - 14, HHt - 14
        ship.append(part(chamfer(ix, iy, iw, ih, 6), "url(#hull)"))
        for k in (1, 2):
            yy = iy + ih * k / 3
            ship.append(f'<path d="M{ix + 8 + OX},{yy:.1f} L{ix + iw - 8 + OX},{yy:.1f}" stroke="#8a95a3" stroke-width="1.5"/>')
            ship.append(f'<path d="M{ix + 8 + OX},{yy + 1.5:.1f} L{ix + iw - 8 + OX},{yy + 1.5:.1f}" stroke="#ffffff" stroke-opacity="0.5" stroke-width="1"/>')
        # yellow corner mark, cut by the lid's 6px chamfer
        ship.append(f'<path d="{P([(ix + iw - 24, iy + ih), (ix + iw, iy + ih - 24), (ix + iw, iy + ih - 6), (ix + iw - 6, iy + ih)])}" fill="url(#yellow)"/>')
        ship.append(f'<circle cx="{ix + 12 + OX}" cy="{iy + 11}" r="3.5" fill="#22d3ee" opacity="0.9"/>')

VX0, VX1, VH = 718, 846, 100                 # vent grille module
ship.append(part(chamfer(VX0, CY - VH, VX1 - VX0, 2 * VH, 10), "url(#hullDeep)"))
ship.append(part(chamfer(VX0 + 7, CY - VH + 7, VX1 - VX0 - 14, 2 * VH - 14, 6), "url(#hullDark)"))
for dy in (-78, -54, -30, -6, 18, 42, 66):     # 12px rows, symmetric about the axis
    for vx in (VX0 + 18, VX0 + 68):
        ship.append(f'<rect x="{vx + OX}" y="{CY + dy:.1f}" width="42" height="12" rx="6" fill="#1b222c" opacity="0.85"/>')
        ship.append(f'<rect x="{vx + 3 + OX}" y="{CY + dy + 4:.1f}" width="36" height="4" rx="2" fill="#ff9a3c" opacity="0.65"/>')

# --- command module with a forward-facing cockpit ---
CM = [(858, CY - 70), (962, CY - 70), (1002, CY - 42), (1002, CY + 42), (962, CY + 70), (858, CY + 70)]
ship.append(part(CM, "url(#hullDark)"))
frame = [(900, CY - 54), (958, CY - 54), (994, CY - 28), (994, CY + 28), (958, CY + 54), (900, CY + 54), (884, CY + 34), (884, CY - 34)]
ship.append(part(frame, "url(#hullDeep)"))
canopy = [(904, CY - 46), (954, CY - 46), (986, CY - 24), (986, CY + 24), (954, CY + 46), (904, CY + 46), (892, CY + 30), (892, CY - 30)]
ship.append(begin("cockpit"))
ship.append(f'<path d="{P(canopy)}" fill="#22d3ee" opacity="0.55" filter="url(#glow3)"/>')
ship.append(part(canopy, "url(#window)"))
defs.append(f'<clipPath id="canopyClip"><path d="{P(canopy)}"/></clipPath>')
ship.append(f'<g clip-path="url(#canopyClip)"><path d="M{898 + OX},{CY - 28} L{928 + OX},{CY - 42}" stroke="#ffffff" stroke-opacity="0.85" stroke-width="4" stroke-linecap="round"/>'
            f'<path d="M{940 + OX},{CY - 40} L{966 + OX},{CY - 34}" stroke="#ffffff" stroke-opacity="0.65" stroke-width="3" stroke-linecap="round"/></g>')

ship.append(END)

# --- sparks where the drill bites the rock ---
fx = []
gs = np.random.default_rng(9)
sparks = []
for _ in range(34):
    side = gs.choice([-1, 1])
    a = np.pi + side * gs.uniform(0.75, 1.7)
    r0 = gs.uniform(48, 60)
    x0, y0 = DRILL_TIP - 22 + r0 * np.cos(a) * 0.35, CY + r0 * np.sin(a) * 0.95
    ln = gs.uniform(12, 34)
    x1, y1 = x0 + ln * np.cos(a), y0 + ln * np.sin(a)
    col = gs.choice(["#fff4c2", "#ffc23d", "#ff9a3c"])
    sparks.append(f'<path d="M{x0 + OX:.1f},{y0:.1f} L{x1 + OX:.1f},{y1:.1f}" stroke="{col}" stroke-width="{gs.uniform(1.2, 2.4):.1f}" stroke-linecap="round" opacity="{gs.uniform(0.6, 1):.2f}"/>')
fx.append(begin("drill-sparks", (DRILL_TIP - 22 + OX, CY)))
fx.append(f'<g filter="url(#glow3)" opacity="0.8">{"".join(sparks)}</g><g>{"".join(sparks)}</g>' + END)
fx.append(wrap("drill-heat", f'<ellipse cx="{DRILL_TIP - 22 + OX:.0f}" cy="{CY}" rx="16" ry="58" fill="#ffc23d" opacity="0.35" filter="url(#blur6)"/>', (DRILL_TIP - 22 + OX, CY)))

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" shape-rendering="geometricPrecision">
  <title>Mining ship</title>
  <defs>{"".join(defs)}</defs>
  {"".join(bg)}
  <g data-part="exhaust">{"".join(plumes)}</g>
  {jets_group(jets)}
  {wrap("ship", "".join(ship), (782, CY))}
  <g data-part="effects">{"".join(fx)}</g>
</svg>
'''
save("Miner.svg", svg)
