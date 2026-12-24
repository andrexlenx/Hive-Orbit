"""The drawings must keep the structure the animations rely on (see art/README.md)."""
import re
from pathlib import Path
from xml.etree import ElementTree

import pytest

ART = Path(__file__).resolve().parent.parent / "web" / "src" / "art"
DRAWINGS = sorted(ART.glob("*.svg"))


def test_all_drawings_are_there():
    assert len(DRAWINGS) == 22


def test_the_station_can_be_built_in_stages():
    """The map uncovers them one at a time around the core of a founder (web/src/opening.ts)."""
    station = next(e for e in ElementTree.parse(ART / "MegaStation.svg").getroot() if e.get("data-part") == "station")
    assert {e.get("data-stage") for e in station} == set("12345")
    core, = [e for e in station if e.get("data-stage") == "1"]
    assert any(e.get("data-part") == "core" for e in core)


@pytest.mark.parametrize("path", DRAWINGS, ids=lambda p: p.stem)
def test_structure(path):
    text = path.read_text(encoding="utf-8")
    root = ElementTree.fromstring(text)
    parts = [e for e in root.iter() if "data-part" in e.attrib]
    names = [e.get("data-part") for e in parts]

    assert len(names) == len(set(names)), "part names are unique"
    assert all(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", n) for n in names)
    # animations set transform and opacity, so a part must not have its own
    assert not [n for e, n in zip(parts, names) if "transform" in e.attrib or "opacity" in e.attrib]
    # the map understands only these moves (web/src/sprites.ts)
    stowed = [e.get("data-stowed") for e in root.iter() if "data-stowed" in e.attrib]
    assert all(re.fullmatch(r"translate[XY]\(-?[\d.]+px\)|rotate\(-?[\d.]+deg\)", s) for s in stowed)
    # everything drawn belongs to a part, and removing the first one leaves a transparent background
    drawn = [e for e in root if e.tag.split("}")[1] not in ("title", "defs")]
    assert all("data-part" in e.attrib for e in drawn)
    assert drawn[0].get("data-part") == "background"

    ids = re.findall(r' id="([^"]+)"', text)
    prefix = re.sub(r"(?<!^)(?=[A-Z])", "-", path.stem).lower() + "-"
    assert len(ids) == len(set(ids)) and all(i.startswith(prefix) for i in ids)
    assert set(re.findall(r"url\(#([^)]+)\)", text)) <= set(ids)
