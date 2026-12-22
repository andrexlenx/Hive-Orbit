"""Orbit style: Mercury. A Moon-like airless body, warmer grey, crowded with craters, with the Caloris basin,
darker smooth plains, a few bright ray craters and a faint silver halo."""
import numpy as np
from orbit_body import Body
from orbit_parts import END, begin, save, wrap

b = Body(lat0=10, lon0=-150, seed=21)          # Caloris basin right of centre
R, CX, CY = b.R, b.CX, b.CY

# ---------- smooth plains (darker, few craters) ----------
plains = b.bump(30, -170, 14, 16) * 0.9 + b.bump(62, -150, 9, 40) + b.bump(-5, -120, 8, 10) * 0.7 + b.bump(15, 160, 10, 12) * 0.7
field = plains + 0.16 * b.noise(14, 1)
plain_m = field > 0.5
plain_path = b.path(plain_m, sigma=2.5)
tone_path = b.path((b.noise(22, 2) > 0.7) & plain_m, sigma=3, min_len=20)


def crater(la, lo, r, kind="normal"):
    d = b.circle_d(la, lo, r, vmin=0.05)
    if d is None:
        return ""
    do = b.circle_d(la, lo, r * 1.18, vmin=0.0)
    floor = {"normal": "url(#craterFloor)", "bright": "url(#craterBright)", "dark": "url(#craterDark)"}[kind]
    return (f'<path d="{do}" fill="url(#craterRim)"/><path d="{d}" fill="{floor}"/>'
            f'<path d="{d}" fill="none" stroke="#f4f0e8" stroke-opacity="0.35" stroke-width="0.8"/>')


# Caloris basin: a pale floor ringed by mountains (two rings)
cal_floor = b.circle_d(30.5, -170.8, 11.5)
cal_ring1, cal_ring2 = b.circle_d(30.5, -170.8, 12.5), b.circle_d(30.5, -170.8, 14.5)

named = [(-20, -140, 3.5, "bright"), (40, -120, 3.0, "normal"), (-45, -175, 6.0, "normal"),
         (5, -100, 2.2, "bright"), (-10, -165, 4.5, "dark"), (55, 170, 4.0, "normal"), (-30, -105, 5.0, "normal")]
craters, placed = [], [(30.5, -170.8, 15.0)]
for la, lo, r, k in named:
    craters.append(crater(la, lo, r, k))
    placed.append((la, lo, r))
tries = 0
while len(placed) < 170 and tries < 9000:
    tries += 1
    la = np.degrees(np.arcsin(b.rng.uniform(-0.97, 0.97)))
    lo = -150 + b.rng.uniform(-85, 85)
    r = float(np.clip(0.45 * b.rng.pareto(1.5) + 0.5, 0.5, 4.0))
    X, Y, V = b.proj(la, lo)
    if V < 0.05:
        continue
    py, px = int(Y - (CY - R)), int(X - (CX - R))
    if 0 <= py < b.N and 0 <= px < b.N and plain_m[py, px] and b.rng.random() < 0.7:
        continue
    if any(np.hypot(la - a, (lo - c) * np.cos(np.radians(la))) < (r + q) * 1.15 for a, c, q in placed):
        continue
    placed.append((la, lo, r))
    craters.append(crater(la, lo, r))


# ---------- ray systems from the young bright craters ----------
def rays(la0, lo0, n, lmin, lmax, wmin, wmax):
    out = []
    for _ in range(n):
        az, L = b.rng.uniform(0, 2 * np.pi), b.rng.uniform(lmin, lmax)
        dist = np.radians(np.linspace(4, L, 40))
        a0, c0 = np.radians(la0), np.radians(lo0)
        la = np.arcsin(np.sin(a0) * np.cos(dist) + np.cos(a0) * np.sin(dist) * np.cos(az))
        lo = c0 + np.arctan2(np.sin(az) * np.sin(dist) * np.cos(a0), np.cos(dist) - np.sin(a0) * np.sin(la))
        d = b.line_d(np.degrees(la), np.degrees(lo))
        if d:
            out.append(f'<path d="{d}" stroke-width="{b.rng.uniform(wmin, wmax):.1f}" opacity="{b.rng.uniform(0.12, 0.28):.2f}"/>')
    return out


ray_paths = rays(-20, -140, 16, 15, 45, 2.5, 6) + rays(5, -100, 12, 8, 25, 1.5, 4)

defs = (b.overlays_defs("#efe9df", rim_mid=0.16, rim_edge=0.45)
        + b.glow(["#f6f2ea", "#e6dfd2", "#c9c0b0", "#a39a8a", "#7d7568", "#5a544b"], mult=0.85)
        + b.base(["#ddd3c4", "#b9ae9d", "#8c8273", "#564f46"]) + '''
    <linearGradient id="plain" x1="0" y1="0" x2="0.35" y2="1">
      <stop offset="0" stop-color="#a8a092"/><stop offset="0.5" stop-color="#8d8579"/><stop offset="1" stop-color="#6f685e"/>
    </linearGradient>
    <linearGradient id="caloris" x1="0.15" y1="0.1" x2="0.85" y2="0.9">
      <stop offset="0" stop-color="#b9b0a2"/><stop offset="0.6" stop-color="#d8d0c2"/><stop offset="1" stop-color="#e8e1d4"/>
    </linearGradient>
    <linearGradient id="craterFloor" x1="0.15" y1="0.1" x2="0.85" y2="0.9">
      <stop offset="0" stop-color="#7a7369"/><stop offset="0.55" stop-color="#b3aa9c"/><stop offset="1" stop-color="#dcd4c6"/>
    </linearGradient>
    <linearGradient id="craterDark" x1="0.15" y1="0.1" x2="0.85" y2="0.9">
      <stop offset="0" stop-color="#4f4a44"/><stop offset="1" stop-color="#6f685e"/>
    </linearGradient>
    <linearGradient id="craterBright" x1="0.15" y1="0.1" x2="0.85" y2="0.9">
      <stop offset="0" stop-color="#a39b8e"/><stop offset="0.5" stop-color="#ebe6dc"/><stop offset="1" stop-color="#ffffff"/>
    </linearGradient>
    <linearGradient id="craterRim" x1="0.15" y1="0.1" x2="0.85" y2="0.9">
      <stop offset="0" stop-color="#ffffff" stop-opacity="0.28"/><stop offset="0.5" stop-color="#ffffff" stop-opacity="0.05"/>
      <stop offset="1" stop-color="#3a352f" stop-opacity="0.28"/>
    </linearGradient>''')

body = f'''<circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#base)"/>
      {begin("plains")}<path d="{plain_path}" fill="none" stroke="#7a7369" stroke-opacity="0.3" stroke-width="8" stroke-linejoin="round" filter="url(#b2)"/>
      <path d="{plain_path}" fill="url(#plain)" opacity="0.5"/>
      <path d="{tone_path}" fill="#b2aa9c" opacity="0.4" filter="url(#b4)"/>{END}
      {begin("caloris")}<path d="{cal_ring2}" fill="none" stroke="#5c564e" stroke-opacity="0.4" stroke-width="7" filter="url(#b2)"/>
      <path d="{cal_ring1}" fill="none" stroke="#f0eadf" stroke-opacity="0.45" stroke-width="4" filter="url(#b1)"/>
      <path d="{cal_floor}" fill="url(#caloris)" opacity="0.85"/>{END}
      <g data-part="rays" fill="none" stroke="#fbf8f2" stroke-linecap="round" filter="url(#b2)">{"".join(ray_paths)}</g>
      {wrap("craters", "".join(craters))}'''

save("Mercury.svg", b.svg("Mercury", defs, 1.32, "", body, "", "#efe9df"))
