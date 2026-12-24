"""Orbit style: the MegaStation at level 3. Six terminals (three up, three down), four construction bays,
two furnaces and a habitat ring around the core."""
from orbit_modules import *
from orbit_parts import save

W, H = 3240, 2560
CX, CY = W // 2, H // 2
TX, RY = 720, 580                          # side trunks at CX +- TX; main rows at CY +- RY
BACK, BAY_Y = TX + CW, 265                 # where the bays start; bay centres at CY +- BAY_Y
FX = 360                                   # furnaces and greenhouses at CX +- FX
CENTRE = RY + 70                           # the middle docks stand out a little
ship = []

for d in (-1, 1):
    side = HORIZONTAL[d]
    X = lambda u, d=d: CX + d * (BACK + u)
    for sg in (-1, 1):
        place = f"{VERTICAL[sg]}-{side}"
        wall = CY + sg * (BAY_Y + yo)
        for name, u in (("inner", 262), ("outer", 552)):
            ship.append(mast(f"{name}-{place}", X(u), wall - sg * 6, CY + sg * 975, (CY + sg * 580, CY + sg * 945), 126))
        fx = sorted((X(284), X(530)))
        ship.append(fabricator(f"{place}-large", fx[0], wall - 92 if sg < 0 else wall - 4, fx[1] - fx[0], 96))
        fx = sorted((X(108), X(240)))
        ship.append(fabricator(f"{place}-small", fx[0], wall - 92 if sg < 0 else wall - 4, fx[1] - fx[0], 96))
    # assembly hall between the two bays
    xa, xb = sorted((X(-6), X(604)))
    ship.append(part(chamfer(xa, CY - 79, xb - xa, 158, 18), "url(#hull)"))
    for k, (u0, u1) in enumerate(((50, 306), (322, 578)), 1):
        fx = sorted((X(u0), X(u1)))
        ship.append(fabricator(f"hall-{side}-{k}", fx[0], CY - 60, fx[1] - fx[0], 120))

# corridors
for sg in (-1, 1):
    y = CY + sg * RY
    for d in (-1, 1):
        place = f"{VERTICAL[sg]}-{HORIZONTAL[d]}"
        ship.append(at(place, beefy_corridor(*sorted((CX + d * TX, CX + d * 100)), y)))
        ship.append(corridor(f"trunk-{place}", CX + d * TX, CY, CX + d * TX, y))
    ship.append(corridor(f"core-{VERTICAL[sg]}", CX, CY, CX, y))
for d in (-1, 1):
    ship.append(corridor(f"core-{HORIZONTAL[d]}", CX, CY, CX + d * TX, CY))

# storage and services on the trunks
for d in (-1, 1):
    wide = 215
    x0 = CX + d * (TX - CW) - (wide if d > 0 else 0)
    for sg in (-1, 1):
        name, hh = f"{VERTICAL[sg]}-{HORIZONTAL[d]}", 232
        y0 = CY - 205 - hh if sg < 0 else CY + 205
        ship.append(rack(name, x0, y0, 4, 5))
    ship.append(at(f"up-{HORIZONTAL[d]}", tank_pod(x0 - d * 36, CY - CW - 76, wide, 72, 3)))
ship.append(battery_bank(CX - TX + CW + 36, CY + CW + 4, 150, 110, 4))
ship.append(comms_module(CX + TX - CW - 196, CY + CW + 4, 160, 116))


def habitat_ring(r_in, r_out):
    """Round habitat that can turn around the core: light hull, a dark band of lit windows, yellow joints."""
    mid = (r_in + r_out) / 2
    circle = lambda r, w, stroke, extra="": f'<circle cx="{CX}" cy="{CY}" r="{r:.1f}" fill="none" stroke="{stroke}" stroke-width="{w}" {extra}/>'
    out = [circle(mid, r_out - r_in, "url(#ringHull)"), begin("habitat-ring", (CX, CY)), circle(mid, 30, "url(#hullDeep)")]
    n = 60
    for k in range(n):
        a = 360 * k / n
        if k % 5 == 0:                     # a bulkhead every five windows
            out.append(f'<g transform="translate({CX},{CY}) rotate({a})"><rect x="{r_in + 5}" y="-7" width="{r_out - r_in - 10}" height="14" rx="3" fill="url(#hullDark)"/>'
                       f'<rect x="{mid - 5}" y="-4" width="10" height="8" fill="#f2b632"/></g>')
        else:
            out.append(f'<g transform="translate({CX},{CY}) rotate({a})"><rect x="{mid - 8}" y="-9" width="16" height="18" rx="3" fill="#3fe6ff"/>'
                       f'<rect x="{mid - 5}" y="-6" width="5" height="12" rx="2" fill="#e6ffff"/></g>')
    out.append(END)
    for r, turn in ((r_out, 0), (r_in, 180)):   # rim light on the lit side, shade on the other
        for a, stroke, op in ((233 + turn, "#ffffff", 0.75), (53 + turn, "#0b1220", 0.55)):
            p0, p1 = np.radians(a - 65), np.radians(a + 65)
            out.append(line(f"M{CX + r * np.cos(p0):.1f},{CY + r * np.sin(p0):.1f} A{r},{r} 0 0 1 {CX + r * np.cos(p1):.1f},{CY + r * np.sin(p1):.1f}",
                            stroke, 2, f'stroke-opacity="{op}" stroke-linecap="round"'))
    return "".join(out)


lin("ringHull", [(0, "#f2f5f8", None), (0.45, "#c9d1da", None), (1, "#7d8896", None)], 0.15, 0, 0.85, 1)
ship.append(wrap("habitat", habitat_ring(268, 340), (CX, CY)))

for d in (-1, 1):
    side = HORIZONTAL[d]
    for sg in (-1, 1):
        place = f"{VERTICAL[sg]}-{side}"
        ship.append(at(place, bay(CX + d * BACK, CY + sg * BAY_Y, d)))
        ship += [joint((CX + d * (BACK + u), CY + sg * (BAY_Y + yo - 19)), 14) for u in (262, 552)]
    ship.append(junction(f"{side}", CX + d * TX, CY, CORNER, 22))
    for sg in (-1, 1):
        ship.append(at(side, dock(CX + d * TX, CY + sg * RY, sg)))
    ship.append(at(side, smelter(CX + d * FX, CY - RY, CY - RY - 510)))
    ship.append(at(side, garden(CX + d * FX, CY + RY, 165, CY + 1080)))
for sg in (-1, 1):
    ship.append(at("center", dock(CX, CY + sg * CENTRE, sg)))
ship.append(core(CX, CY, 185))

rocks = [(110, 120, 26, 4), (3110, 140, 20, 5), (100, 2430, 22, 6), (3120, 2400, 28, 7), (700, 70, 12, 8)]
save("MegaStation3.svg", document("Mega station, level 3", W, H, "station", (CX, CY), background(W, H, 900, rocks), "".join(ship)))
