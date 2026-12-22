"""Orbit style: shared parts for every round body. Orthographic projection (any view centre), lat/lon masks
to SVG paths, small circles on the sphere, the glow, the light overlays and the star field."""
import numpy as np
from scipy.ndimage import gaussian_filter
from skimage.measure import find_contours, approximate_polygon

from orbit_parts import END, begin, wrap


class Body:
    def __init__(self, lat0=0.0, lon0=0.0, R=400, S=1200, seed=1):
        self.R, self.S = R, S
        self.CX = self.CY = S / 2
        self.l0, self.g0 = np.radians(lat0), np.radians(lon0)
        self.rng = np.random.default_rng(seed)
        N = self.N = 2 * R
        ys, xs = np.mgrid[0:N, 0:N] + 0.5
        x, y = (xs - R) / R, -(ys - R) / R
        rho = np.sqrt(x ** 2 + y ** 2)
        self.inside = rho < 1
        c = np.arcsin(np.clip(rho, 0, 1))
        with np.errstate(invalid="ignore", divide="ignore"):
            lat = np.arcsin(np.clip(np.cos(c) * np.sin(self.l0) + np.where(rho > 0, y * np.sin(c) * np.cos(self.l0) / rho, 0), -1, 1))
            lon = self.g0 + np.arctan2(x * np.sin(c), rho * np.cos(c) * np.cos(self.l0) - y * np.sin(c) * np.sin(self.l0))
        self.lat, self.lon = np.degrees(lat), (np.degrees(lon) + 180) % 360 - 180
        self.cosc = np.where(self.inside, np.cos(c), 0)

    # ---- projection ----
    def proj(self, la, lo):
        la, lo = np.radians(la), np.radians(lo)
        l0, g0 = self.l0, self.g0
        px = np.cos(la) * np.sin(lo - g0)
        py = np.cos(l0) * np.sin(la) - np.sin(l0) * np.cos(la) * np.cos(lo - g0)
        cosc = np.sin(l0) * np.sin(la) + np.cos(l0) * np.cos(la) * np.cos(lo - g0)
        return self.CX + self.R * px, self.CY - self.R * py, cosc

    # ---- fields and masks ----
    def noise(self, sigma, seed):
        n = gaussian_filter(np.random.default_rng(seed).standard_normal((self.N, self.N)), sigma)
        return n / n.std()

    def bump(self, la, lo, sla, slo):
        dlo = (self.lon - lo + 180) % 360 - 180
        return np.exp(-(((self.lat - la) / sla) ** 2 + (dlo / slo) ** 2))

    def path(self, mask, sigma=1.5, tol=0.8, min_len=14):
        m = np.pad(gaussian_filter((mask & self.inside).astype(float), sigma), 2)
        out = []
        for cnt in find_contours(m, 0.5):
            if len(cnt) < min_len:
                continue
            cnt = approximate_polygon(cnt, tolerance=tol)
            out.append("M" + " ".join(f"{p[1] - 2 + self.CX - self.R:.1f},{p[0] - 2 + self.CY - self.R:.1f}" for p in cnt) + "Z")
        return "".join(out)

    # ---- small circles on the sphere ----
    def small_circle(self, la0, lo0, r, n=48, stretch=1.0):
        """A circle of angular radius r (degrees) on the sphere; stretch > 1 widens it east-west (ovals)."""
        a0, b0, rr = np.radians(la0), np.radians(lo0), np.radians(r)
        t = np.linspace(0, 2 * np.pi, n, endpoint=False)
        la = np.arcsin(np.sin(a0) * np.cos(rr) + np.cos(a0) * np.sin(rr) * np.cos(t))
        lo = b0 + stretch * np.arctan2(np.sin(t) * np.sin(rr) * np.cos(a0), np.cos(rr) - np.sin(a0) * np.sin(la))
        return self.proj(np.degrees(la), np.degrees(lo))

    def circle_d(self, la0, lo0, r, n=48, stretch=1.0, vmin=0.03):
        X, Y, V = self.small_circle(la0, lo0, r, n, stretch)
        if V.min() < vmin:
            return None
        return "M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in zip(X, Y)) + "Z"

    def line_d(self, la, lo, vmin=0.02):
        X, Y, V = self.proj(np.asarray(la), np.asarray(lo))
        keep = V > vmin
        if keep.sum() < 3:
            return None
        return "M" + " L".join(f"{a:.1f},{b:.1f}" for a, b in zip(X[keep], Y[keep]))

    # ---- stars ----
    def stars(self, n=160, clear=1.35):
        out = []
        while len(out) < n:
            sx, sy = self.rng.uniform(0, self.S, 2)
            if (sx - self.CX) ** 2 + (sy - self.CY) ** 2 < (self.R * clear) ** 2:
                continue
            r = self.rng.choice([0.6, 0.8, 1.0, 1.4], p=[0.45, 0.3, 0.17, 0.08])
            out.append(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="{r}" opacity="{self.rng.uniform(0.35, 0.95):.2f}"/>')
        return f'<g fill="#e8f4ff">{"".join(out)}</g>'

    # ---- standard gradients ----
    def glow(self, colors, mult=1.0, k=1.32, id_="glow"):
        """colors: six stops (rim, inner, mid, outer, fade, end) as in the README's glow table."""
        R, f = self.R, 1 / k
        offs = [f * 0.96, f, f + 0.10 * (1 - f), f + 0.28 * (1 - f), f + 0.55 * (1 - f), 1]
        ops = [1.0, 0.9, 0.5, 0.23, 0.08, 0]
        stops = "".join(f'<stop offset="{o:.4f}" stop-color="{c}" stop-opacity="{a * mult:.3f}"/>' for o, c, a in zip(offs, colors, ops))
        return f'<radialGradient id="{id_}" gradientUnits="userSpaceOnUse" cx="{self.CX}" cy="{self.CY}" r="{R * k:.1f}">{stops}</radialGradient>'

    def base(self, colors, id_="base"):
        """A 4-stop base lit from the upper left."""
        R, CX, CY = self.R, self.CX, self.CY
        stops = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in zip((0, 0.4, 0.75, 1), colors))
        return f'<radialGradient id="{id_}" gradientUnits="userSpaceOnUse" cx="{CX - R * 0.35:.1f}" cy="{CY - R * 0.4:.1f}" r="{R * 1.45:.1f}">{stops}</radialGradient>'

    def overlays_defs(self, rim, highlight=0.3, rim_mid=0.18, rim_edge=0.5):
        R, CX, CY = self.R, self.CX, self.CY
        return f'''
    <radialGradient id="space" cx="50%" cy="50%" r="75%">
      <stop offset="0" stop-color="#0b1a33"/><stop offset="0.55" stop-color="#060d1f"/><stop offset="1" stop-color="#02040b"/>
    </radialGradient>
    <radialGradient id="highlight" gradientUnits="userSpaceOnUse" cx="{CX - R * 0.42:.1f}" cy="{CY - R * 0.48:.1f}" r="{R * 0.75:.1f}">
      <stop offset="0" stop-color="#ffffff" stop-opacity="{highlight}"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="shade" gradientUnits="userSpaceOnUse" cx="{CX - R * 0.45:.1f}" cy="{CY - R * 0.5:.1f}" r="{R * 2.0:.1f}">
      <stop offset="0.35" stop-color="#000814" stop-opacity="0"/><stop offset="0.62" stop-color="#000814" stop-opacity="0.35"/>
      <stop offset="0.85" stop-color="#000814" stop-opacity="0.72"/>
    </radialGradient>
    <radialGradient id="rim" gradientUnits="userSpaceOnUse" cx="{CX}" cy="{CY}" r="{R}">
      <stop offset="0.82" stop-color="{rim}" stop-opacity="0"/><stop offset="0.95" stop-color="{rim}" stop-opacity="{rim_mid}"/>
      <stop offset="1" stop-color="{rim}" stop-opacity="{rim_edge}"/>
    </radialGradient>
    <clipPath id="disk"><circle cx="{CX}" cy="{CY}" r="{R}"/></clipPath>
    <filter id="b1" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation="1.2"/></filter>
    <filter id="b2" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation="2.5"/></filter>
    <filter id="b4" x="-10%" y="-10%" width="120%" height="120%"><feGaussianBlur stdDeviation="4"/></filter>
    <filter id="b8" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="8"/></filter>
    <filter id="b16" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="16"/></filter>'''

    def overlays(self):
        CX, CY, R = self.CX, self.CY, self.R
        light = f'<circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#highlight)"/><circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#shade)"/>'
        return wrap("lighting", light, (CX, CY)) + wrap("rim", f'<circle cx="{CX}" cy="{CY}" r="{R}" fill="url(#rim)"/>')

    def svg(self, title, defs, glow_r_k, behind, body, front, hairline, squash=1.0, glow=True, stars=None):
        """The standard layer stack. squash < 1 flattens the body and glow vertically (oblate giants)."""
        S, CX, CY, R = self.S, self.CX, self.CY, self.R
        sq = f' transform="translate(0,{CY * (1 - squash):.2f}) scale(1,{squash})"' if squash != 1 else ""
        glow_c = f'<circle cx="{CX}" cy="{CY}" r="{R * glow_r_k:.1f}" fill="url(#glow)"/>' if glow else ""
        return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {S} {S}" width="{S}" height="{S}" shape-rendering="geometricPrecision">
  <title>{title}</title>
  <defs>{defs}</defs>
  <g data-part="background">
    {wrap("space", f'<rect width="{S}" height="{S}" fill="url(#space)"/>')}
    {wrap("stars", stars if stars is not None else self.stars(clear=max(1.35, glow_r_k + 0.03)))}
  </g>
  {wrap("glow", f"<g{sq}>{glow_c}</g>", (CX, CY))}
  {behind}
  {begin("globe", (CX, CY))}<g{sq}>
    <g clip-path="url(#disk)">
      {wrap("surface", body, (CX, CY))}
      {self.overlays()}
    </g>
    {wrap("outline", f'<circle cx="{CX}" cy="{CY}" r="{R - 0.5}" fill="none" stroke="{hairline}" stroke-opacity="0.5" stroke-width="1.5"/>')}
  </g>{END}
  {front}
</svg>
'''
