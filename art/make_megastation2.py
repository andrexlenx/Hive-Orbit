"""Orbit style: the MegaStation at level 2. Four terminals (two up, two down), a construction bay on each side."""
from orbit_modules import *
from orbit_parts import save

W, H = 2960, 2040
CX, CY = W // 2, H // 2 + 10
RX, RY, DX = 640, 400, 400                 # ring half width and half height; docks at CX +- DX
BACK = RX + CW                             # where the bays start
ship = []

for d in (-1, 1):
    side = HORIZONTAL[d]
    X = lambda u, d=d: CX + d * (BACK + u)
    for sg in (-1, 1):
        place = f"{VERTICAL[sg]}-{side}"
        for name, u in (("inner", 222), ("outer", 522)):          # solar masts on the bay walls
            ship.append(mast(f"{name}-{place}", X(u), CY + sg * (yo - 6), CY + sg * 690, (CY + sg * 316, CY + sg * 660), 126))
        # radiator column through the corner node
        x0, ya, yb = CX + d * RX - 42, *sorted((CY + sg * 210, CY + sg * 740))
        ship.append(part(chamfer(x0, ya, 84, yb - ya, 14), "url(#hullDeep)"))
        ship.append(f'<path d="{P(box(x0 + 9, ya + 10, x0 + 75, yb - 10))}" fill="url(#hullDark)"/>' + begin(f"radiator-ring-{place}-glow"))
        for y in np.arange(ya + 22, yb - 14, 15):
            p = f"M{x0 + 18:.1f},{y:.1f} L{x0 + 66:.1f},{y:.1f}"
            ship.append(line(p, "#ff9a3c", 2.2, 'stroke-linecap="round" opacity="0.7" filter="url(#glow3)"') + line(p, "#ffc23d", 1, 'stroke-linecap="round" opacity="0.9"'))
        ship.append(END)
        for name, u0, u1 in (("large", 242, 502), ("small", 24, 202)):
            fx = sorted((X(u0), X(u1)))
            ship.append(fabricator(f"{place}-{name}", fx[0], CY - yo - 92 if sg < 0 else CY + yo - 4, fx[1] - fx[0], 96))

# corridors
for sg in (-1, 1):
    y = CY + sg * RY
    for d in (-1, 1):
        place = f"{VERTICAL[sg]}-{HORIZONTAL[d]}"
        ship.append(corridor(f"node-{place}", CX + d * RX, y, CX + d * DX, y))
        ship.append(corridor(f"side-{place}", CX + d * RX, CY, CX + d * RX, y))
        ship.append(at(place, beefy_corridor(*sorted((CX + d * (DX + 100), CX + d * 130)), y)))
    ship.append(corridor(f"core-{VERTICAL[sg]}", CX, CY, CX, y))
for d in (-1, 1):
    ship.append(corridor(f"bay-{HORIZONTAL[d]}", CX, CY, CX + d * (BACK + 10), CY))

# storage and services in the four quarters of the ring
for sg in (-1, 1):
    for d in (-1, 1):
        x0 = CX + d * DX - 107
        ship.append(rack(f"{VERTICAL[sg]}-{HORIZONTAL[d]}", x0, CY - RY + DOCKN - 4 if sg < 0 else CY + RY - DOCKN - 142, 4, 3))
ship.append(at("left", tank_pod(CX - RX + CW, CY - CW - 70, 250, 70, 3)))
ship.append(at("right", battery_bank(CX + RX - CW - 150, CY - CW - 96, 150, 100, 4)))
ship.append(at("left", comms_module(CX - RX + CW, CY + CW - 4, 150, 104)))
ship.append(at("right", tank_pod(CX + RX - CW - 250, CY + CW, 250, 70, 3)))

for d in (-1, 1):
    ship.append(at(HORIZONTAL[d], bay(CX + d * BACK, CY, d)))
    for sg in (-1, 1):
        ship += [joint((CX + d * (BACK + u), CY + sg * (yo - 19)), 14) for u in (222, 522)]
        ship.append(junction(f"{VERTICAL[sg]}-{HORIZONTAL[d]}", CX + d * RX, CY + sg * RY, CORNER, 22))
        ship.append(at(HORIZONTAL[d], dock(CX + d * DX, CY + sg * RY, sg)))
ship.append(smelter(CX, CY - RY, CY - RY - 500))
ship.append(garden(CX, CY + RY, 150, CY + 880))
ship.append(core(CX, CY, 160))

rocks = [(110, 110, 24, 4), (2830, 130, 18, 5), (90, 1920, 20, 6), (2850, 1900, 26, 7), (1010, 60, 12, 8)]
save("MegaStation2.svg", document("Mega station, level 2", W, H, "station", (CX, CY), background(W, H, 700, rocks), "".join(ship)))
