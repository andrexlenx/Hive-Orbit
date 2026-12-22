"""Named parts for the Orbit drawings, so each piece of a drawing can be animated on its own.

A part is a group with a `data-part` name. It never has a transform or an opacity of its own, so an
animation can set both without changing how the drawing looks at rest. Parts that turn, slide or
stretch carry their pivot as the CSS `transform-origin`, in canvas units. Parts that fold away carry
the transform that does it as `data-stowed`."""
import re
from pathlib import Path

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


def save(file_name, svg):
    """Writes the drawing. Ids get the drawing's name as a prefix, so several drawings can share a page."""
    prefix = re.sub(r"(?<!^)(?=[A-Z])", "-", Path(file_name).stem).lower() + "-"
    svg = re.sub(r' id="([^"]+)"', rf' id="{prefix}\1"', svg)
    svg = re.sub(r"url\(#([^)]+)\)", rf"url(#{prefix}\1)", svg)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / file_name).write_text(svg, encoding="utf-8", newline="\n")
    print(file_name, round(len(svg) / 1024), "KB")
