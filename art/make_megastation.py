"""Orbit style (concept): modular mega station. Core, corridor ring, junction nodes; docking outward top and bottom, construction left, smelting right."""
from orbit_modules import *
from orbit_parts import save

W, H = 2100, 1920


# ---------------- background ----------------
bg = [begin("background"), f'<g data-part="space"><rect width="{W}" height="{H}" fill="url(#space)"/></g>']
stars = []
for _ in range(520):
    sx, sy = rng.uniform(0, W), rng.uniform(0, H)
    r = rng.choice([0.6, 0.8, 1.0, 1.4], p=[0.45, 0.3, 0.17, 0.08])
    stars.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="{r}" opacity="{rng.uniform(0.3, 0.9):.2f}"/>')
bg.append(f'<g data-part="stars" fill="#e8f4ff">{"".join(stars)}</g>')


bg.append(begin("distant-asteroids") + asteroid(80, 90, 20, 4) + asteroid(2030, 100, 16, 5) + asteroid(70, 1840, 18, 6) + asteroid(2020, 1830, 22, 7) + asteroid(1180, 1880, 12, 8))
bg.append(END + END)

# ---------------- geometry ----------------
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


CORE = 140                                   # central core hub (octagon)
RX, RY = 360, 330                            # corridor ring: half width / half height (corridor centre lines)
MID = 70                                     # left/right junction nodes

# construction bay (left), its back wall touching the ring's left corridor
X_BACK = CX - RX - CW                        # bay back meets the corridor
X_IN = X_BACK - WALL
X_OPEN = X_IN - BAY_IN_L

# smelting (right)
SM_CX = CX + RX + MID + SM                   # smelter hangs off the right junction node


def mirror_y(y):
    return 2 * CY - y


# ---------------- new module shapes ----------------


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
                     + wrap(f"light-solar-{up}", lamp(mx, top, 7, "lampRed")), (mx, base)))
    ship.append(wrap(f"solar-array-{down}", solar_array(down, mx, mirror_y(base), mirror_y(top), (mirror_y(p1), mirror_y(p0)), pw=pw)
                     + wrap(f"light-solar-{down}", lamp(mx, mirror_y(top), 7, "lampGreen")), (mx, mirror_y(base))))

stage(3)
for sg, ry0, ry1 in ((-1, CY - 160, CY - 12), (1, CY + 12, CY + 160)):   # radiators off the smelter's right face
    x0 = SM_CX + SM - 40
    rp = [(x0, ry0), (x0 + 112, ry0), (x0 + 126, ry0 + 14), (x0 + 126, ry1 - 14), (x0 + 112, ry1), (x0, ry1)]
    ship.append(part(rp, "url(#hullDeep)"))
    ship.append(f'<path d="{P([(x0 + 48, ry0 + 10), (x0 + 116, ry0 + 10), (x0 + 116, ry1 - 10), (x0 + 48, ry1 - 10)])}" fill="url(#hullDark)"/>')
    ship.append(begin(f"radiator-smelter-{VERTICAL[sg]}-glow"))
    for k in range(8):
        yy = ry0 + 20 + k * (ry1 - ry0 - 40) / 7
        ship.append(f'<path d="M{x0 + 56},{yy:.1f} L{x0 + 108},{yy:.1f}" stroke="#ff9a3c" stroke-width="2.2" stroke-linecap="round" opacity="0.7" filter="url(#glow3)"/>')
        ship.append(f'<path d="M{x0 + 56},{yy:.1f} L{x0 + 108},{yy:.1f}" stroke="#ffc23d" stroke-width="1" stroke-linecap="round" opacity="0.9"/>')
    ship.append(END)

# ======================= corridors =======================
NW, NE, SE, SW = (CX - RX, CY - RY), (CX + RX, CY - RY), (CX + RX, CY + RY), (CX - RX, CY + RY)
DM_L, DM_R = CX - DOCKN, CX + DOCKN                              # docking modules' left / right faces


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
            ship.append(f'<path d="M{x0 + 18:.1f},{yy:.1f} L{x0 + RC_W - 18:.1f},{yy:.1f}" stroke="{col}" stroke-width="{sw}" stroke-linecap="round" opacity="{op}"{flt}/>')
    ship.append(END)

# ---- modules that plug into corridors: drawn first, each tucks 4px under what it attaches to ----
TUCK = 4
GH = (CX + 219, CY - RY + BW + 80 - TUCK)                         # greenhouse: hangs from the beefy corridor
GH_HALF = 74
TW = 170


ship.append(crew_tower(GH[0] - TW / 2, CY - 728, TW, NE[1] - BW + TUCK))          # sits on the beefy corridor
GH_BOT = GH[1] + GH_HALF                                           # greenhouse's flat bottom edge
NECK = 18                                                          # short collar between greenhouse and comms
C_TOP = GH_BOT + NECK
ship.append(part([(GH[0] - 26, GH_BOT - TUCK), (GH[0] + 26, GH_BOT - TUCK), (GH[0] + 26, C_TOP + TUCK), (GH[0] - 26, C_TOP + TUCK)], "url(#hullDark)"))
for yy in (GH_BOT + 6, GH_BOT + 12):
    ship.append(f'<path d="M{GH[0] - 26:.1f},{yy:.1f} L{GH[0] + 26:.1f},{yy:.1f}" stroke="#1b222c" stroke-width="1.5" opacity="0.7"/>')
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
seams = [f"M{x:.1f},{CY - yi} L{x:.1f},{CY + yi}" for x in np.arange(X_OPEN + 50, X_IN - 1, 50)]
seams += [f"M{X_OPEN},{y:.1f} L{X_IN},{y:.1f}" for y in np.arange(CY - yi + 38, CY + yi - 1, 38)]
ship.append(f'<path d="{" ".join(seams)}" stroke="#1b222c" stroke-width="1.5" opacity="0.7"/>')
ship.append(f'<path d="{" ".join(seams)}" stroke="#6f7b8a" stroke-width="1" opacity="0.35" transform="translate(1.5,1.5)"/>')
ship.append(f'<path d="M{X_OPEN},{CY - yi + 4} L{X_IN},{CY - yi + 4}" stroke="#05070d" stroke-opacity="0.45" stroke-width="8"/>')
for k in range(9):
    if k == 4:
        continue
    yy = CY - yi + 14 + k * (2 * yi - 28) / 8
    ship.append(f'<path d="{P([(X_OPEN + 4, yy - 6), (X_OPEN + 12, yy - 6), (X_OPEN + 12, yy + 6), (X_OPEN + 4, yy + 6)])}" fill="url(#yellow)"/>')
for sg in (-1, 1):
    r0, r1 = CY + sg * (yi + 4), CY + sg * (yi + 14)
    ship.append(f'<path d="{P([(X_OPEN + 20, min(r0, r1)), (X_IN, min(r0, r1)), (X_IN, max(r0, r1)), (X_OPEN + 20, max(r0, r1))])}" fill="url(#hullDeep)"/>')
    for n, tx in enumerate((X_IN - BAY_IN_L * 0.3, X_IN - BAY_IN_L * 0.62), 1):
        ship.append(begin(f"crane-{VERTICAL[sg]}-{n}", (tx, (r0 + r1) / 2)))
        ship.append(part(chamfer(tx - 18, min(r0, r1) - 6, 36, 22, 5), "url(#yellow)"))
        ship.append(f'<circle cx="{tx:.1f}" cy="{(r0 + r1) / 2:.1f}" r="3" fill="#323b48"/>')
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
    ship.append(f'<rect x="{X_IN + 8}" y="{yy - 3}" width="22" height="6" rx="3" fill="#1b222c" opacity="0.8"/>'
                f'<rect x="{X_IN + 10}" y="{yy - 1.5}" width="18" height="3" rx="1.5" fill="#ff9a3c" opacity="0.6"/>')
BL, BH2 = round(1300 * S), round(700 * S) / 2
b_back = X_IN - 22
b_front = b_back - BL
brk = []
for (x, y, dx, dy) in [(b_back, CY - BH2, -1, 1), (b_front, CY - BH2, 1, 1), (b_back, CY + BH2, -1, -1), (b_front, CY + BH2, 1, -1)]:
    brk.append(f"M{x + dx * 26:.1f},{y:.1f} L{x:.1f},{y:.1f} L{x:.1f},{y + dy * 26:.1f}")
ship.append(f'<path d="{" ".join(brk)}" fill="none" stroke="#f2b632" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" opacity="0.85"/>')
ship.append(begin("departure-lane"))
for k in range(12):
    x = b_front - 26 - k * 26
    if x < 4:
        break
    ship.append(f'<rect x="{x:.1f}" y="{CY - 2}" width="14" height="4" rx="2" fill="#3fe6ff" opacity="{max(0.12, 0.7 - k * 0.12):.2f}"/>')
ship.append(END)
for cx_ in (b_back - BL * 0.2, b_back - BL * 0.5, b_back - BL * 0.8):
    ship.append(part(chamfer(cx_ - 16, CY - 46, 32, 92, 8), "url(#hullDark)"))
    for sg in (-1, 1):
        ship.append(part([(cx_ - 12, CY + sg * 30), (cx_ + 12, CY + sg * 30), (cx_ + 12, CY + sg * 40), (cx_ - 12, CY + sg * 40)], "url(#yellow)"))
    ship.append(f'<path d="M{cx_:.1f},{CY - 22} L{cx_:.1f},{CY + 22}" stroke="#1b222c" stroke-width="3" stroke-linecap="round" opacity="0.6"/>')
robot = 0
for rx_ in (b_back - BL * 0.32, b_back - BL * 0.68):
    for sg in (-1, 1):
        robot += 1
        ship.append(begin(f"robot-{robot}"))
        base = (rx_, CY + sg * (yi - 22))
        elbow = (rx_ + 26, CY + sg * (yi - 62))
        tipp = (rx_ - 8, CY + sg * (yi - 92))
        ship.append(part(chamfer(base[0] - 20, base[1] - 14, 40, 28, 6), "url(#hullDeep)"))
        ship.append(begin(f"robot-{robot}-arm", (base[0], base[1])))
        ship.append(part(seg_poly(base, elbow, 14), "url(#hull)"))
        ship.append(joint(base, 11))
        ship.append(begin(f"robot-{robot}-forearm", (elbow[0], elbow[1])))
        ship.append(part(seg_poly(elbow, tipp, 10), "url(#hull)"))
        ship.append(joint(elbow, 8))
        ship.append(begin(f"robot-{robot}-torch", (tipp[0], tipp[1])))
        ship.append(f'<circle cx="{tipp[0]:.1f}" cy="{tipp[1]:.1f}" r="9" fill="#3fe6ff" opacity="0.55" filter="url(#glow3)"/>')
        ship.append(lamp(tipp[0], tipp[1], 6))
        ship.append(END * 4)
for sg in (-1, 1):
    ship.append(begin(f"crates-{VERTICAL[sg]}"))
    for (dx, dy, m) in [(0, 0, "url(#steel)"), (34, 0, "url(#rust)"), (0, 28, "url(#rust)"), (34, 28, "url(#steel)")]:
        x0 = b_back - BL * 0.5 - 32 + dx
        y0 = (CY - yi + 10 + dy) if sg < 0 else (CY + yi - 10 - dy - 24)
        ship.append(part(chamfer(x0, y0, 30, 24, 4), m))
        ship.append(f'<path d="M{x0 + 5},{y0 + 12:.1f} L{x0 + 25},{y0 + 12:.1f}" stroke="#ffffff" stroke-opacity="0.45" stroke-width="1"/>')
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
ship.append(begin("core", (CX, CY)))
ship.append(f'<circle cx="{CX}" cy="{CY}" r="66" fill="url(#hullDeep)"/>')
ship.append(begin("core-glow", (CX, CY)))
ship.append(f'<circle cx="{CX}" cy="{CY}" r="50" fill="none" stroke="#3fe6ff" stroke-width="10" opacity="0.5" filter="url(#glow3)"/>')
ship.append(f'<circle cx="{CX}" cy="{CY}" r="50" fill="none" stroke="#bff9ff" stroke-width="3.5"/>')
ship.append(f'<circle cx="{CX}" cy="{CY}" r="24" fill="url(#lamp)"/>')
ship.append(END)
ship.append(begin("core-ring", (CX, CY)))
for a in range(0, 360, 30):
    ra = np.radians(a)
    ship.append(f'<path d="M{CX + 57 * np.cos(ra):.1f},{CY + 57 * np.sin(ra):.1f} L{CX + 66 * np.cos(ra):.1f},{CY + 66 * np.sin(ra):.1f}" stroke="#1b222c" stroke-width="4"/>')
ship.append(END)
ship.append(f'<circle cx="{CX}" cy="{CY}" r="66" fill="none" stroke="#ffffff" stroke-opacity="0.35" stroke-width="1.4"/>')
ship.append(END * 2)                       # the core and its stage

svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" shape-rendering="geometricPrecision">
  <title>Mega station (concept)</title>
  <defs>{"".join(defs)}</defs>
  {"".join(bg)}
  {wrap("station", "".join(ship), (CX, CY))}
</svg>
'''
save("MegaStation.svg", svg)
