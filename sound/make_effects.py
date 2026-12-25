"""The sounds of ships, stations, messages and interface.

They are heard as if through a hull: few high frequencies, soft attacks. Their notes belong to the scale
of the music, D F G A C, so nothing clashes with it, and the good news quote the fourth of its theme."""

import sys
from pathlib import Path

import numpy as np

import synth as s
from synth import RATE, clock, curve, decay, pitch, swell

OUT = Path(__file__).parent.parent / "web" / "src" / "sound"
ROOM = s.hall(1.4, 6000, 0.01, "bay")  # inside a station
SPACE = s.hall(3.2, 6500, 0.03, "space")
RADIO = s.hall(0.5, 5000, 0.005, "radio")


# --- materials ---

def chime(note: str, seconds: float = 1.6, soft: float = 1, pan: float = 0) -> np.ndarray:
    """Glass: the voice of the interface and of the good news."""
    f = pitch(note)
    x = s.sine(f, seconds) * decay(seconds, 0.22, 0.004)
    x += 0.32 * soft * s.sine(2.76 * f, seconds) * decay(seconds, 0.07) + 0.2 * s.sine(2.001 * f, seconds) * decay(seconds, 0.14)
    x += 0.1 * soft * s.sine(5.4 * f, seconds) * decay(seconds, 0.025)
    return s.stereo(x, pan)


def warm(notes: str, seconds: float, attack: float, release: float, name: str, bright: float = 1400) -> np.ndarray:
    """A chord that swells."""
    rng = s.seeded(name)
    x = sum(s.saws(pitch(n), seconds, rng, 8) for n in notes.split()) / len(notes.split()) ** 0.5
    shape = swell(seconds, attack, release)
    return s.sweep(x, 250 + bright * shape, 0.8) * shape[:, None]


def metal(f: float, seconds: float, half: float, name: str, dull: float = 0.6) -> np.ndarray:
    """A plate that is struck: partials with no harmony between them."""
    rng = s.seeded(name)
    x = 0
    for k, ratio in enumerate((1, 1.51, 2.32, 2.89, 3.74, 5.13, 6.6)):
        x = x + dull ** k * s.sine(f * ratio * rng.uniform(0.985, 1.015), seconds, rng.random() * 6) * decay(seconds, half / (1 + 0.55 * k), 0.001)
    knock = s.low(s.noise(seconds, rng), 1800) * decay(seconds, 0.008, 0.0008)
    return x + 0.5 * knock


def thud(f: float, seconds: float, name: str, half: float = 0.09) -> np.ndarray:
    x = np.tanh(1.6 * s.sine(f * (1 + 1.4 * decay(seconds, 0.02, 0.0005)), seconds)) * decay(seconds, half, 0.002)
    return x + 0.25 * s.low(s.noise(seconds, s.seeded(name)), 300) * decay(seconds, half / 2)


def gas(seconds: float, f1: float, f2: float, name: str, attack: float = 0.01, half: float = 0.1) -> np.ndarray:
    """What comes out of a valve."""
    return s.band(s.wide_noise(seconds, s.seeded(name), 0.6), f1, f2) * decay(seconds, half, attack)[:, None]


def servo(f1: float, f2: float, seconds: float, name: str) -> np.ndarray:
    """A small motor that starts, runs and stops."""
    t = clock(seconds) / seconds
    f = f1 + (f2 - f1) * np.sin(np.pi * np.clip(t, 0, 1)) ** 0.6
    x = 0.6 * s.saw(f, seconds) + 0.4 * s.saw(2.02 * f, seconds) + 0.25 * s.noise(seconds, s.seeded(name), 1)
    return s.band(x, 250, 2600) * swell(seconds, 0.04, 0.08)


def loop(x: np.ndarray, fade: float = 0.5) -> np.ndarray:
    return s.closed(x, fade)


def radio(x: np.ndarray, name: str) -> np.ndarray:
    """Through a small speaker, with a breath of static."""
    x = x if x.ndim == 2 else s.stereo(x)
    seconds = len(x) / RATE
    static = s.wide_noise(seconds, s.seeded(name)) * swell(seconds, 0.01, 0.06)[:, None]
    return s.reverb(s.band(np.tanh(1.5 * x) + 0.025 * static, 380, 3400), RADIO, 0.18)


def beep(note: str, seconds: float, half: float = 0.06) -> np.ndarray:
    f = pitch(note)
    return (s.sine(f, seconds) + 0.3 * s.sine(3 * f, seconds) * decay(seconds, 0.02)) * decay(seconds, half, 0.004)


# --- interface ---

def click():
    return s.mix(0.16, (0, 0.8 * s.stereo(s.sine(pitch("D6"), 0.12) * decay(0.12, 0.012, 0.001))),
                 (0, 0.3 * s.stereo(s.band(s.noise(0.04, s.seeded("click")), 1500, 5000) * decay(0.04, 0.004, 0.0005))))


def two(a: str, b: str, gap: float = 0.07):
    return s.mix(0.7, (0, 0.7 * chime(a, 0.5, 0.5, -0.2)), (gap, chime(b, 0.6, 0.5, 0.2)))


def select():
    return s.reverb(s.mix(0.6, (0, chime("A5", 0.6, 0.8)), (0.03, 0.35 * chime("D6", 0.5, 0.6))), RADIO, 0.2)


def breath(first: float, last: float, name: str):
    """A panel that opens or closes."""
    seconds = 0.32
    f = curve(seconds, (0, first), (seconds, last))
    return s.sweep(s.wide_noise(seconds, s.seeded(name), 0.7), f, 1.4, "band") * swell(seconds, 0.09, 0.2)[:, None]


def pause():
    """Time stops: the pitch falls, as if somebody put a hand on the record."""
    f = pitch("A4") * curve(0.55, (0, 1), (0.12, 1), (0.55, 0.5))
    x = (s.sine(f, 0.55) + 0.25 * s.sine(2 * f, 0.55)) * swell(0.55, 0.01, 0.4)
    return s.reverb(s.low(x, 1800), RADIO, 0.25)


def resume():
    f = pitch("D4") * curve(0.5, (0, 0.6), (0.28, 1), (0.5, 1))
    x = (s.sine(f, 0.5) + 0.25 * s.sine(2 * f, 0.5)) * swell(0.5, 0.12, 0.25)
    return s.mix(0.9, (0, s.reverb(x, RADIO, 0.25)), (0.27, 0.5 * chime("A4", 0.6, 0.6)))


def start():
    """The simulation begins: the first notes of the theme over a chord that opens."""
    theme = [(0.35, chime("A4", 2, 0.8, -0.3)), (0.65, chime("D5", 2, 0.8, 0.1)), (0.95, chime("E5", 2, 0.8, 0.3)), (1.25, 1.1 * chime("F5", 2.4, 0.9))]
    x = s.mix(4, (0, 0.5 * warm("D2 A2 D3 A3 F4", 4, 1.3, 2.2, "start", 2200)), (1.22, 0.8 * thud(48, 1.2, "start", 0.25)), *[(t, 0.5 * y) for t, y in theme])
    return s.reverb(x, SPACE, 0.45)


def leave():
    x = s.mix(2.2, (0, 0.5 * warm("D2 A2 D3 A3", 2.2, 0.15, 1.8, "leave", 900)), (0.05, 0.4 * chime("F5")), (0.3, 0.4 * chime("D5")), (0.55, 0.45 * chime("A4")))
    return s.reverb(x, SPACE, 0.35)


def offline():
    """The server does not answer."""
    return s.reverb(s.mix(0.9, *[(k * 0.2, beep(n, 0.3, 0.08)) for k, n in enumerate(("F4", "F4", "D4"))]), RADIO, 0.25)


# --- ships ---

def engine(root: str, dark: float, name: str, whine: float):
    """A loop: the player changes its volume and its speed with the thrust."""
    seconds, rng = 6.5, s.seeded(name)
    t, f = clock(seconds), pitch(root)
    roar = s.low(s.wide_noise(seconds, rng, 1.6), dark) * (0.85 + 0.15 * np.sin(s.TAU * 3.1 * t) * np.sin(s.TAU * 0.7 * t))[:, None]
    body = s.sweep(s.saws(f, seconds, rng, 14), 6 * f + 60 * np.sin(s.TAU * 0.5 * t), 0.9)
    fifth = s.sweep(s.saws(1.5 * f, seconds, rng, 9), 7 * f, 0.9)
    thin = s.stereo(s.sine(whine * (1 + 0.002 * np.sin(s.TAU * 5 * t)), seconds) + 0.5 * s.sine(1.007 * whine, seconds))
    hiss = s.band(s.wide_noise(seconds, rng, 1), 900, 2600)
    return loop(0.4 * roar + 0.5 * s.high(body, 60) + 0.3 * fifth + 0.012 * thin + 0.09 * hiss, 0.5)


def thruster():
    """The attitude jets, plasma: short and airy."""
    return s.mix(0.34, (0, gas(0.34, 700, 3600, "jet", 0.012, 0.05)), (0, 0.25 * s.stereo(thud(95, 0.2, "jet", 0.03))))


def landing():
    legs = [(0, 0.16 * servo(330, 520, 0.42, "leg1")), (0.5, 0.75 * thud(62, 0.8, "land", 0.1)), (0.56, 0.45 * thud(74, 0.5, "land2", 0.06)),
            (0.5, 0.22 * metal(210, 0.6, 0.07, "leg")), (0.52, 0.5 * gas(1.3, 200, 1500, "dust", 0.05, 0.22))]
    return s.reverb(s.mix(1.9, *legs), ROOM, 0.2)


def takeoff():
    seconds, rng = 2.2, s.seeded("takeoff")
    f = curve(seconds, (0, 120), (0.7, 700), (seconds, 220))
    x = s.sweep(s.wide_noise(seconds, rng, 1.2), f, 0.9) * swell(seconds, 0.35, 1.5)[:, None]
    return s.reverb(s.mix(seconds, (0, x), (0, 0.5 * metal(180, 0.5, 0.05, "unhook")),
                          (0.05, 0.5 * s.stereo(s.sine(curve(seconds, (0, 40), (1, 78), (seconds, 60)), seconds) * swell(seconds, 0.3, 1.5)))), ROOM, 0.15)


def drill():
    """A loop, 64 steps of 65 ms: the same pace as the grooves in the drawing."""
    step, steps, fade = 0.065, 64, 0.52  # the fade is of 8 steps, so that the pace goes on
    seconds, rng = step * steps + fade, s.seeded("drill")
    t = clock(seconds)
    turn = 0.55 + 0.45 * np.cos(s.TAU * t / step) * (0.8 + 0.2 * np.cos(s.TAU * t / (4 * step)))
    motor = s.band(s.saw(pitch("D2"), seconds) + 0.6 * s.saw(pitch("A2") * 1.003, seconds), 60, 900) * (0.7 + 0.3 * turn)
    grind = s.band(s.wide_noise(seconds, rng, 0.8), 350, 1900) * (turn ** 2)[:, None]
    chips = np.zeros((len(t), 2))
    for _ in range(170):
        f = rng.uniform(700, 2600)
        s.put(chips, s.stereo(rng.uniform(0.1, 1) ** 2 * s.sine(f, 0.05) * decay(0.05, 0.006, 0.0005), rng.uniform(-0.7, 0.7)), rng.uniform(0, seconds - 0.1))
    return loop(0.22 * s.stereo(motor) + 0.42 * grind + 0.5 * chips, fade)


def cargo():
    """Containers that change hands."""
    parts = [(0, 0.3 * servo(200, 300, 0.5, "arm"))]
    for k, f in enumerate((230, 258, 205, 274)):
        parts += [(0.32 + 0.24 * k, 0.55 * s.stereo(metal(f, 0.5, 0.05, f"box{k}", 0.55), 0.4 * (-1) ** k)), (0.32 + 0.24 * k, 0.5 * thud(78, 0.3, f"box{k}", 0.04))]
    return s.reverb(s.mix(1.9, *parts), ROOM, 0.3)


def docking():
    parts = [(0, 0.28 * servo(240, 380, 0.65, "clamp")), (0.68, 0.9 * metal(147, 1.2, 0.14, "clamp", 0.62)), (0.68, thud(55, 0.8, "clamp", 0.12)),
             (0.86, 0.5 * metal(196, 0.8, 0.08, "lock")), (1.0, 0.45 * gas(1.4, 600, 4200, "air", 0.06, 0.24))]
    return s.reverb(s.mix(2.5, *parts), ROOM, 0.4)


def undocking():
    parts = [(0, 0.6 * gas(0.8, 700, 4500, "vent", 0.02, 0.12)), (0.34, 0.75 * metal(165, 0.9, 0.09, "free")), (0.34, 0.8 * thud(60, 0.6, "free")),
             (0.5, 0.25 * servo(360, 210, 0.6, "free"))]
    return s.reverb(s.mix(1.6, *parts), ROOM, 0.4)


def energy():
    """Energy given to a ship that had none."""
    seconds = 1.5
    f = pitch("D3") * 2 ** curve(seconds, (0, 0), (1.1, 1), (seconds, 1))
    hum = s.sweep(s.saws(f, seconds, s.seeded("energy"), 6), curve(seconds, (0, 300), (1.1, 2600), (seconds, 900)), 1.6)
    pulse = 0.65 + 0.35 * np.sin(s.TAU * np.cumsum(curve(seconds, (0, 7), (1.1, 22), (seconds, 22))) / RATE)
    x = s.mix(2.4, (0, 0.5 * hum * (pulse * swell(seconds, 0.2, 0.4))[:, None]), (1.05, 0.45 * chime("D5")), (1.17, 0.45 * chime("A5")))
    return s.reverb(x, ROOM, 0.3)


def warning():
    """The battery is almost empty."""
    return s.reverb(s.mix(1.1, *[(0.36 * k, s.stereo(s.low(s.saw(pitch("F4"), 0.26) + s.saw(pitch("C4"), 0.26), 1300) * swell(0.26, 0.015, 0.14))) for k in (0, 1)]), ROOM, 0.3)


def derelict():
    """A ship goes dark."""
    seconds = 2.6
    f = pitch("A2") * 2 ** curve(seconds, (0, 0), (0.35, 0), (seconds, -2.2))
    x = s.sweep(s.saws(f, seconds, s.seeded("derelict"), 12), curve(seconds, (0, 1700), (seconds, 90)), 1.1)
    stumble = 1 - 0.55 * (np.sin(s.TAU * np.cumsum(curve(seconds, (0, 13), (seconds, 3))) / RATE) > 0.4)
    x = x * (s.low(stumble, 60, 1) * swell(seconds, 0.03, 1.4))[:, None]
    return s.reverb(s.mix(3, (0, x), (0.2, 0.22 * chime("D4", 1.5, 0.5)), (0.75, 0.2 * chime("A3", 1.8, 0.5))), SPACE, 0.4)


def contact():
    return s.reverb(s.mix(1, (0, thud(70, 0.7, "hit", 0.08)), (0, 0.6 * metal(128, 0.9, 0.11, "hit", 0.7)), (0.07, 0.25 * metal(310, 0.4, 0.04, "hit2"))), ROOM, 0.25)


def impact():
    seconds, rng = 3, s.seeded("impact")
    fire = s.sweep(s.wide_noise(seconds, rng, 1.4), 110 + 2600 * decay(seconds, 0.12, 0.003), 0.7) * decay(seconds, 0.36, 0.004)[:, None]
    debris = [(rng.uniform(0.15, 1.3), rng.uniform(0.05, 0.2) * s.stereo(metal(rng.uniform(180, 700), 0.4, 0.04, f"bit{k}"), rng.uniform(-0.8, 0.8))) for k in range(9)]
    return s.reverb(np.tanh(1.4 * s.mix(seconds, (0, 0.9 * fire), (0, 1.1 * thud(42, 1.6, "impact", 0.28)), *debris)), SPACE, 0.35)


# --- stations and ring ---

def welding():
    """A loop: robots at work in the bay."""
    seconds, rng = 8.8, s.seeded("welding")
    out = 0.06 * s.stereo(s.low(s.saw(pitch("D2"), seconds), 260))
    for at, length in ((0.3, 1.1), (2.0, 0.6), (3.0, 1.5), (5.6, 0.9), (6.9, 1.0)):
        n = round(length * RATE)
        sparks = np.interp(np.arange(n), np.arange(0, n + 400, 400), rng.random(len(np.arange(0, n + 400, 400))) ** 3)
        arc = s.band(s.noise(length, rng), 900, 3800) * sparks + 0.35 * s.band(s.saw(100, length), 300, 2400) * (0.4 + sparks)
        s.put(out, s.stereo(0.45 * arc * swell(length, 0.02, 0.1), rng.uniform(-0.6, 0.6)), at)
    for k, at in enumerate((1.35, 2.55, 4.7, 6.45)):
        s.put(out, 0.16 * s.stereo(servo(rng.uniform(180, 300), rng.uniform(320, 480), 0.5, f"robot{k}"), 0.5 * (-1) ** k), at)
        s.put(out, 0.2 * s.stereo(metal(rng.uniform(190, 330), 0.5, 0.06, f"part{k}"), 0.5 * (-1) ** k), at + 0.5)
    around = np.zeros_like(out)
    s.put(around, s.reverb(out, ROOM, 0.35), 0)
    return loop(around, 0.8)


def built():
    """A new ship leaves the bay: the fourth of the theme."""
    parts = [(0, 0.45 * chime("A4", 1.4, 0.7, -0.2)), (0.17, 0.55 * chime("D5", 1.8, 0.8, 0.2)), (0.02, 0.35 * warm("D3 A3", 1.6, 0.25, 1.1, "built", 1500)),
             (0, 0.4 * thud(65, 0.6, "built"))]
    return s.reverb(s.mix(2.2, *parts), ROOM, 0.4)


def collector():
    """The wings open, and the sun reaches them."""
    seconds = 3.4
    light = warm("D4 A4 C5 E5", seconds, 1.5, 1.6, "collector", 4200)
    glints = [(0.75 + 0.13 * k, 0.26 * chime(n, 1.8, 1, 0.6 * (-1) ** k)) for k, n in enumerate("D5 F5 A5 C6 E6 A6".split())]
    wings = [(0, 0.16 * servo(190, 270, 1.0, "wing")), (0.98, 0.3 * metal(240, 0.5, 0.05, "wing"))]
    return s.reverb(s.mix(3.8, (0.1, 0.3 * light), *glints, *wings), SPACE, 0.5)


def upgraded():
    """The station has its new shape."""
    notes = [(0.5, "A4"), (0.72, "D5"), (0.94, "E5"), (1.16, "A5")]
    parts = [(0, 0.9 * thud(44, 1.6, "level", 0.3)), (0, 0.5 * metal(110, 1.6, 0.2, "level")), (0.1, 0.55 * warm("D2 A2 D3 A3 E4 A4", 4.2, 0.9, 2.6, "level", 3000)),
             *[(t, 0.42 * chime(n, 2.2, 0.9, 0.3 * (-1) ** k)) for k, (t, n) in enumerate(notes)]]
    return s.reverb(s.mix(4.6, *parts), SPACE, 0.5)


def founded():
    """A station more: all of the first phrase of the theme."""
    notes = [(1.0, "A4"), (1.45, "D5"), (1.9, "E5"), (2.2, "F5"), (3.1, "A5")]
    mechanics = [(0, 0.25 * servo(150, 230, 1.1, "arms")), (1.05, 0.8 * thud(50, 1, "arms", 0.18)), (1.05, 0.5 * metal(131, 1.3, 0.16, "arms")),
                 (2.2, 0.6 * thud(46, 1.2, "arms2", 0.22))]
    chords = [(0.3, 0.42 * warm("Bb1 F2 D3 A3", 2.6, 1.2, 1.0, "f1", 1800)), (2.1, 0.6 * warm("D2 A2 F3 C4 E4", 4.4, 0.5, 3.2, "f2", 3000))]
    return s.reverb(s.mix(6.6, *mechanics, *chords, *[(t, 0.42 * chime(n, 2.6, 0.9, 0.3 * (-1) ** k)) for k, (t, n) in enumerate(notes)]), SPACE, 0.5)


# --- messages between the agents ---

def said(*notes: tuple[float, str, float]):
    end = max(t for t, _, _ in notes) + 0.3
    return radio(s.mix(end, *[(t, 0.8 * beep(n, 0.25, half)) for t, n, half in notes]), "said" + "".join(n for _, n, _ in notes))


# --- places ---

def station():
    """A loop: what one hears near a station."""
    seconds, rng = 12.5, s.seeded("station")
    t = clock(seconds)
    hum = sum(k * s.saws(pitch(n), seconds, rng, 5, 4) for n, k in (("D2", 1), ("A2", 0.5), ("D3", 0.3)))
    hum = s.sweep(hum, 210 + 70 * np.sin(s.TAU * t / 6), 0.8)
    air = s.band(s.wide_noise(seconds, rng, 1), 250, 900) * (0.7 + 0.3 * np.sin(s.TAU * t / 4))[:, None]
    far = np.zeros((len(t), 2))
    for k in range(5):
        s.put(far, s.stereo(metal(rng.uniform(150, 260), 1, 0.12, f"far{k}"), rng.uniform(-0.8, 0.8)), 1 + 2.1 * k + rng.uniform(0, 1))
    far = s.low(s.reverb(far, SPACE, 1.2)[:len(t)], 700)
    return loop(0.5 * hum + 0.13 * air + 0.05 * far, 1)


def star():
    """A loop: the sun, if one could hear it."""
    seconds, rng = 13, s.seeded("star")
    t = clock(seconds)
    boil = s.low(s.wide_noise(seconds, rng, 2), 170) * (0.75 + 0.25 * np.sin(s.TAU * t / 3 + 2 * np.sin(s.TAU * t / 6)))[:, None]
    flames = s.sweep(s.wide_noise(seconds, rng, 1.2), 420 + 230 * np.sin(s.TAU * t / 4), 1.3, "band")
    note = s.sweep(s.saws(pitch("D2"), seconds, rng, 18), 190, 0.8)
    return loop(0.7 * boil + 0.35 * flames + 0.2 * note, 1)


EFFECTS = {  # name: (maker, peak in dB, loop)
    "click": (click, -14, False), "on": (lambda: two("A5", "D6"), -13, False), "off": (lambda: two("D6", "A5"), -14, False),
    "select": (select, -13, False), "open": (lambda: breath(500, 1700, "open"), -12, False), "close": (lambda: breath(1700, 450, "close"), -13, False),
    "pause": (pause, -11, False), "resume": (resume, -11, False), "start": (start, -5, False), "exit": (leave, -8, False), "offline": (offline, -10, False),
    "engine-miner": (lambda: engine("D2", 700, "miner", 1175), -9, True), "engine-hauler": (lambda: engine("A1", 500, "hauler", 880), -8, True),
    "engine-collector": (lambda: engine("A2", 1100, "ion", 1760), -11, True),
    "thruster": (thruster, -14, False), "landing": (landing, -7, False), "takeoff": (takeoff, -8, False), "drill": (drill, -10, True),
    "cargo": (cargo, -9, False), "docking": (docking, -7, False), "undocking": (undocking, -8, False), "energy": (energy, -9, False),
    "warning": (warning, -10, False), "derelict": (derelict, -7, False), "contact": (contact, -8, False), "impact": (impact, -4, False),
    "welding": (welding, -11, True), "built": (built, -8, False), "collector": (collector, -8, False), "upgraded": (upgraded, -5, False), "founded": (founded, -4, False),
    "say-call": (lambda: said((0, "A4", 0.05), (0.1, "D5", 0.05), (0.2, "D5", 0.05)), -15, False),
    "say-propose": (lambda: said((0, "D5", 0.04), (0.09, "F5", 0.07)), -15, False),
    "say-accept": (lambda: said((0, "F5", 0.04), (0.08, "A5", 0.04), (0.16, "C6", 0.08)), -15, False),
    "say-reject": (lambda: said((0, "F5", 0.05), (0.11, "C5", 0.09)), -16, False),
    "say-inform": (lambda: said((0, "G5", 0.05)), -18, False),
    "say-failure": (lambda: said((0, "D5", 0.05), (0.12, "D5", 0.05), (0.24, "G4", 0.12)), -14, False),
    "station": (station, -13, True), "star": (star, -10, True),
}

if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    for name, (make, peak, repeats) in EFFECTS.items():
        x = make()
        x = x if x.ndim == 2 else s.stereo(x)
        if repeats:
            n = len(x)
            x = s.steady(np.concatenate([x, x, x]))[n:2 * n]
        else:
            x = s.steady(np.concatenate([x, np.zeros((RATE // 10, 2))]))
            loud = np.flatnonzero(np.abs(x).max(1) > np.abs(x).max() * 1e-3)
            x = x[:loud[-1] + 1]
            tail = min(len(x) // 4, RATE // 10)
            x[-tail:] *= np.linspace(1, 0, tail)[:, None]
        s.save(out / f"{name}.mp3", s.level(x, peak), loop=repeats, bitrate="96k")
