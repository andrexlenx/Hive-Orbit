"""Named parts for the Orbit drawings, so each piece of a drawing can be animated on its own.

A part is a group with a `data-part` name. It never has a transform or an opacity of its own, so an
animation can set both without changing how the drawing looks at rest. Parts that turn, slide or
stretch carry their pivot as the CSS `transform-origin`, in canvas units. Parts that fold away carry
the transform that does it as `data-stowed`."""
import re
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent.parent / "web" / "src" / "art"
END = "</g>"
SIDE = {-1: "port", 1: "starboard"}      # ships head right, so port is up
VERTICAL = {-1: "up", 1: "down"}
HORIZONTAL = {-1: "left", 1: "right"}


def begin(name, pivot=None, stowed=None):
    """Opens a part. Close it with END."""
    origin = "" if pivot is None else f' style="transform-origin:{round(float(pivot[0]), 1):g}px {round(float(pivot[1]), 1):g}px"'
    folded = "" if stowed is None else f' data-stowed="{stowed}"'
    return f'<g data-part="{name}"{origin}{folded}>'


def wrap(name, content, pivot=None):
    return begin(name, pivot) + content + END


def thruster(name, at, out, nose, retro=None):
    """Attitude thruster on the edge of a hull: the block with its nozzles, and what comes out of them.

    `at` is on the edge, `out` points away from the hull and `nose` towards the bow. With `retro` there is a
    smaller nozzle that points forward, and its jet has that name. The materials are those of the ships."""
    at, out, nose = (np.array(v, float) for v in (at, out, nose))

    def path(d, o, u, v, k=1.0):
        """A path written for a nozzle in `o` that points along `u`."""
        def place(m):
            x, y = o + k * (float(m[1]) * u + float(m[2]) * v)
            return f"{x:.1f},{y:.1f}"
        return re.sub(r"(-?[\d.]+),(-?[\d.]+)", place, d)

    def nozzle(o, u, v, k):
        return (f'<path d="{path("M-4,-6 L12,-11 L12,11 L-4,6Z", o, u, v, k)}" fill="url(#hullDark)" stroke="#0b1220" stroke-opacity="0.5" stroke-width="1"/>'
                f'<path d="{path("M12,-11 L12,11", o, u, v, k)}" stroke="#bff9ff" stroke-width="2.5" stroke-linecap="round"/>')

    def jet(jet_name, o, u, v, k):
        layers = [("outer", 165, "M10,-9 C50,-20 95,-30 150,-34 Q175,0 150,34 C95,30 50,20 10,9Z", "blur6",
                   [(0, "#3fe6ff", 0.95), (0.45, "#22d3ee", 0.4), (1, "#0e7490", 0)]),
                  ("core", 112, "M10,-6 C40,-10 70,-11 105,-9 Q116,0 105,9 C70,11 40,10 10,6Z", "blur2",
                   [(0, "#ffffff", 1), (0.45, "#d9fdff", 0.5), (1, "#7ff6ff", 0)])]
        s = ""
        for kind, length, d, blur, stops in layers:
            (x1, y1), (x2, y2) = o + k * 10 * u, o + k * length * u
            s += (f'<linearGradient id="{jet_name}-{kind}" gradientUnits="userSpaceOnUse" x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}">'
                  + "".join(f'<stop offset="{f}" stop-color="{c}" stop-opacity="{a}"/>' for f, c, a in stops) + "</linearGradient>"
                  f'<path d="{path(d, o, u, v, k)}" fill="url(#{jet_name}-{kind})" filter="url(#{blur})"/>')
        return wrap(jet_name, s, o + k * 10 * u)

    side = at + 14 * out
    block = nozzle(side, out, nose, 1)
    jets = jet(f"jet-{name}", side, out, nose, 1)
    if retro:
        front = at + 7 * out + 27 * nose
        block += nozzle(front, nose, out, 0.75)
        jets += jet(f"jet-{retro}", front, nose, out, 0.75)
    corners = path("M-2,-20 L3,-25 L11,-25 L16,-20 L16,20 L11,25 L3,25 L-2,20Z", at, out, nose)
    block += f'<path d="{corners}" fill="url(#hull)" stroke="#0b1220" stroke-opacity="0.55" stroke-width="1.5"/>'
    for b in (-17, 8):                    # yellow marks
        block += f'<path d="{path(f"M4.5,{b} L4.5,{b + 9} L9.5,{b + 9} L9.5,{b}Z", at, out, nose)}" fill="url(#yellow)"/>'
    return wrap(f"thruster-{name}", block), jets


def jets_group(jets):
    """All the jets of a ship. A ship at rest does not use them: what animates one shows the group."""
    return begin("jets").replace(">", ' display="none">') + "".join(jets) + END


def save(file_name, svg):
    """Writes the drawing. Ids get the drawing's name as a prefix, so several drawings can share a page."""
    prefix = re.sub(r"(?<!^)(?=[A-Z])", "-", Path(file_name).stem).lower() + "-"
    svg = re.sub(r' id="([^"]+)"', rf' id="{prefix}\1"', svg)
    svg = re.sub(r"url\(#([^)]+)\)", rf"url(#{prefix}\1)", svg)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / file_name).write_text(svg, encoding="utf-8", newline="\n")
    print(file_name, round(len(svg) / 1024), "KB")
