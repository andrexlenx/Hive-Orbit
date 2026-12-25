"""The sounds of ships, stations, messages and interface.

They are heard as if through a hull: few high frequencies, soft attacks. Their notes belong to the scale
of the music, D F G A C, so nothing clashes with it, and the good news quote the fourth of its theme."""

import sys
from pathlib import Path

import numpy as np
from numba import njit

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


def dense(x: np.ndarray, much: float) -> np.ndarray:
    """Rounds the peaks and adds harmonics, so that low sounds are heard on small speakers too."""
    return np.tanh(much * x / np.abs(x).max()) / np.tanh(much)


# The winch: an electric motor that drives a hydraulic pump, as measured on a real one. The motor turns
# 60.7 times a second, and the pump has many pistons, so what sings is not the motor but its multiples.
WINCH_ORDERS = {1: -42, 2: -56, 3: -57, 4: -39, 5: -38, 6: -38, 7: -32, 8: -41, 9: -32, 10: -25.5, 11: -31, 12: -23.5, 13: -38, 14: -47, 15: -43, 16: -46,
                18: -45, 19: -45, 20: -44, 21: -45, 23: -44, 24: -45, 25: -46, 26: -40, 27: -46, 28: -46, 29: -43, 30: -46, 47: -47}
WINCH_OIL = {30: -64, 60: -58, 125: -55, 200: -51, 315: -46, 500: -45, 630: -44, 800: -43, 1000: -42, 1250: -39, 1600: -37, 2000: -38, 2500: -39,
             3150: -35.5, 4000: -30, 5000: -29.5, 6300: -30, 8000: -31, 10000: -37, 12500: -39, 16000: -80}
WINCH_CLICK = {500: -40, 1600: -30, 4000: -22, 8000: -14, 12500: -18}
_t = clock(1.6)
SHED = s.wide_noise(1.6, s.seeded("shed")) * (10 ** (-32 * _t / 20))[:, None] * np.minimum(_t / 0.004, 1)[:, None]
SHED /= np.sqrt((SHED ** 2).sum(0)).mean()


def winch(seconds: float, name: str, speed: float = 60.7) -> np.ndarray:
    """It clicks, picks up speed in a third of a second, keeps it, and stops at once. The echo comes after `seconds`."""
    rng, t = s.seeded(name), clock(seconds)
    f = speed * (1 - 0.2 * np.exp(-np.maximum(t - 0.1, 0) / 0.12)) * (1 + 0.001 * t)
    turn = s.TAU * np.cumsum(f) / RATE

    def wander(depth: float) -> np.ndarray:
        """No tone keeps the same loudness for long."""
        knots = np.arange(0, seconds + 0.5, 0.25)
        return 10 ** (depth * np.interp(t, knots, rng.uniform(-1, 1, len(knots))) / 20)

    orders = dict(WINCH_ORDERS)
    for k in range(58, 96):  # the pump rings here, a crowd of thin tones
        orders[k] = -41 - rng.uniform(0, 7) + (3 if k in (61, 63, 64, 77, 85, 91) else 0)
    tones = np.zeros((len(t), 2))
    for k, loud in orders.items():
        start = 4 * np.exp(-np.maximum(t - 0.25, 0) / 0.25) if k == 10 else 0  # the loudest while it starts
        a = 10 ** ((loud + start) / 20) * wander(2.5)
        x = a * np.sin(k * turn + rng.uniform(0, 6))
        if k >= 58:  # two pumps, not quite together
            x = 0.7 * x + 0.7 * a * np.sin((k + 0.14) * turn + rng.uniform(0, 6))
        tones += s.stereo(x, rng.uniform(-0.45, 0.45))
    beat = 1 + 0.1 * np.sin(turn) + 0.09 * np.sin(3 * turn + 1) + 0.05 * np.sin(2 * turn + 2)
    both = s.coloured(seconds, rng, WINCH_OIL)
    oil = np.stack([0.87 * both + 0.5 * s.coloured(seconds, rng, WINCH_OIL) for _ in range(2)], 1) * beat[:, None]
    going = np.interp(t, (0.06, 0.13, 0.28, seconds - 0.6, seconds - 0.02, seconds), (0, 0.75, 1, 1, 1.2, 0))
    x = (tones + oil) * going[:, None]
    for at, k in ((0, 1), (0.022, 0.8)):  # the relay
        s.put(x, k * s.coloured(0.03, rng, WINCH_CLICK) * decay(0.03, 0.006, 0.0005) * 0.4, at)
    out = np.concatenate([x, np.zeros((RATE // 5, 2))])
    s.put(out, 0.3 * s.band(s.noise(0.15, rng, 1), 90, 1400) * decay(0.15, 0.014, 0.001), seconds - 0.03)  # the valve that closes
    return s.reverb(out, SHED, 0.75) * 3


# The impact wrench: compressed air that turns a rotor with six blades, as measured on a real one. Each
# blade that passes the port makes a puff, about 600 a second: that is the note one hears.
WRENCH_ORDERS = (-16.5, -20.5, -18.5, -28, -34, -38, -44, -44, -43, -45)
WRENCH_AIR = {50: -62, 200: -58, 800: -50, 1600: -44, 2500: -38, 3150: -35, 4000: -37, 5000: -35, 6300: -32, 8000: -31, 10000: -28.5, 12500: -31, 16000: -38, 20000: -44}
WRENCH_REST = {50: -60, 200: -48, 800: -43, 1600: -41, 2500: -40, 4000: -38, 6300: -38, 10000: -39, 12500: -42, 16000: -52, 20000: -62}
WRENCH_VALVE = {100: -38, 400: -30, 1000: -24, 2500: -20, 5000: -18, 10000: -18, 16000: -26}


@njit(cache=True)
def _rotor(on: np.ndarray) -> np.ndarray:
    """Puffs per second: up in a moment with the air, down slowly without it."""
    f, out, since = 0.0, np.empty(len(on)), 0.0
    for i in range(len(on)):
        since = 0.0 if i and on[i] != on[i - 1] else since + 1 / RATE
        if on[i]:  # it goes a little too fast, then settles
            f += (578 + 29 * min(1.0, np.exp(-(since - 0.45) / 0.25)) - f) / (0.07 * RATE)
        else:
            f -= f / ((0.17 + 0.2 * since) * RATE)
        out[i] = f
    return out


def wrench(bursts: tuple[tuple[float, float], ...], name: str) -> np.ndarray:
    """Pulls of the trigger, as (time, seconds). Between them the rotor slows down, and one hears the blades one by one."""
    seconds = max(a + n for a, n in bursts) + 0.9
    rng, t = s.seeded(name), clock(seconds)
    on = np.zeros(len(t))
    for a, n in bursts:
        on[round(a * RATE):round((a + n) * RATE)] = 1
    f = _rotor(on)
    turn = np.cumsum(f) / RATE
    air = s.low(np.concatenate([on, on[-1:]]), 45, 1)[:-1]  # the valve does not jump
    full = np.clip(f / 590, 0, 1)
    note = -sum(10 ** (k / 20) * np.cos(s.TAU * (j + 1) * turn) for j, k in enumerate(WRENCH_ORDERS))
    note *= (0.4 + 0.6 * full ** 1.5) * (1 + 0.03 * np.sin(s.TAU * turn / 6) + 0.03 * np.sin(s.TAU * turn / 3 + 1))
    puffs = np.zeros(len(t))
    passes = np.flatnonzero(np.diff(np.floor(turn)) > 0)
    blade = rng.uniform(0.75, 1.1, 6)  # none is worn like the others
    puffs[passes] = blade[np.arange(len(passes)) % 6] * rng.uniform(0.75, 1.1, len(passes))
    w = clock(0.006)
    ring = np.sin(s.TAU * 830 * w + 0.4) * np.exp(-w / 0.0011) - 0.3 * np.sin(s.TAU * 1650 * w) * np.exp(-w / 0.0006)
    slow = np.minimum((300 / np.maximum(f, 60)) ** 0.45, 1.4)  # the slower, the more each one is heard, until they stop
    blades = -0.66 * s.high(np.convolve(puffs, ring)[:len(t)], 90) * slow * np.clip(f / 45 - 0.7, 0, 1)
    x = s.stereo(note * air + blades * (1 - air) + 0.25 * blades * air * (1 - full))
    for bands, k in ((WRENCH_AIR, air * (0.65 + 0.35 * np.clip(turn / 900, 0, 1))), (WRENCH_REST, (1 - air) * np.clip(f / 110, 0, 1))):
        both = s.coloured(seconds, rng, bands)
        x += np.stack([0.95 * both + 0.3 * s.coloured(seconds, rng, bands) for _ in range(2)], 1) * k[:, None]
    for a, _ in bursts:
        puff = s.coloured(0.05, rng, WRENCH_VALVE) * np.interp(clock(0.05), (0, 0.004, 0.02, 0.028, 0.05), (0, 0.42, 0.42, 0.12, 0))
        s.put(x, puff, a - 0.004)
    return x * 2


# The puff of a fire extinguisher, as measured on a real one: loudness in dB of each third of an octave when
# the valve opens, while the gas flows, and once the valve is closed.
PUFF_OPENING = {80: -60, 200: -45, 400: -45, 630: -38, 1000: -36, 1600: -34, 2000: -28, 2500: -25, 4000: -24, 6300: -25, 8000: -25, 10000: -27, 12500: -34, 16000: -47}
PUFF_FLOW = {31: -73, 80: -65, 125: -51, 250: -51, 315: -38, 400: -40, 500: -43, 630: -36, 800: -39, 1000: -33, 1600: -29, 2000: -27, 4000: -29, 6300: -32, 8000: -37, 10000: -42, 12500: -50, 16000: -66}
PUFF_REST = {80: -75, 125: -72, 200: -63, 315: -56, 500: -52, 800: -47, 1250: -51, 2000: -55, 4000: -58, 6300: -61, 8000: -66, 10000: -72, 12500: -85}


def puff(seconds: float, name: str) -> np.ndarray:
    """It opens in 25 ms with a burst, flows for `seconds`, then fades by half every 45 ms."""
    rng, whole = s.seeded(name), seconds + 0.5
    t = clock(whole)

    def shape(*points: tuple[float, float]) -> np.ndarray:
        """Loudness in dB at some moments."""
        return 10 ** (np.interp(t, *zip(*points)) / 20)

    knots = np.arange(0, whole + 0.1, 0.06)
    gusts = 10 ** (np.interp(t, knots, rng.uniform(-1.5, 1.5, len(knots))) / 20)
    opening = s.coloured(whole, rng, PUFF_OPENING) * shape((0, -36), (0.025, 2), (0.045, 0), (0.075, -12), (0.12, -40))
    flow = s.coloured(whole, rng, PUFF_FLOW) * gusts * shape((0, -40), (0.03, -6), (0.06, 0), (seconds, 0), (seconds + 0.03, -12), (seconds + 0.08, -40))
    rest = s.coloured(whole, rng, PUFF_REST) * shape((seconds - 0.02, -60), (seconds + 0.03, 3), (whole, -61))
    return opening + flow + rest


def stone(f: float, seconds: float, half: float, name: str) -> np.ndarray:
    """A blow on rock: noise that rings in a few places, and dies at once."""
    rng = s.seeded(name)
    hit = s.noise(seconds, rng) * decay(seconds, half, 0.0008)
    return sum(k * s.band(hit, 0.86 * f * q, 1.16 * f * q, 1) for q, k in ((1, 1.4), (rng.uniform(1.7, 2), 0.9), (rng.uniform(2.8, 3.4), 0.6), (rng.uniform(5, 6), 0.35)))


def switch(f: float, name: str, pan: float = 0) -> np.ndarray:
    """A large breaker that goes on or off."""
    return s.mix(0.8, (0, 0.9 * s.stereo(metal(f, 0.7, 0.05, name, 0.55), pan)), (0, 0.8 * s.stereo(thud(f / 2.6, 0.5, name, 0.05), pan)), (0.035, 0.3 * s.stereo(metal(2.3 * f, 0.3, 0.02, name + "b"), pan)))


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
    """The attitude jets: two short puffs, the second one longer."""
    return s.reverb(s.mix(1.5, (0, s.stereo(puff(0.2, "jet1"), -0.2)), (0.34, 0.9 * s.stereo(puff(0.36, "jet2"), 0.2))), ROOM, 0.05)


def landing():
    """The engines hold the ship, then let go: its legs sink into the dust and take the weight."""
    seconds, rng = 1.15, s.seeded("landing")
    hold = s.sweep(s.wide_noise(seconds, rng, 1.3), curve(seconds, (0, 260), (0.8, 620), (seconds, 120)), 0.8) * swell(seconds, 0.45, 0.16)[:, None]
    parts = [(0, 0.42 * hold), (1.05, 1.1 * thud(47, 1.2, "land", 0.16)), (1.05, 0.5 * stone(170, 0.5, 0.04, "land")), (1.17, 0.6 * thud(58, 0.8, "land2", 0.09)),
             (1.17, 0.35 * stone(230, 0.4, 0.03, "land2")), (1.08, 0.4 * gas(1.5, 130, 1100, "dust", 0.05, 0.26)), (1.3, 0.16 * gas(0.8, 500, 2400, "legs", 0.08, 0.14))]
    parts += [(1.25 + rng.uniform(0, 0.8), rng.uniform(0.03, 0.12) * s.stereo(stone(rng.uniform(500, 1400), 0.12, 0.008, f"grain{k}"), rng.uniform(-0.7, 0.7))) for k in range(14)]
    return s.reverb(dense(s.mix(2.8, *parts), 2.5), ROOM, 0.18)


def takeoff():
    seconds, rng = 2.2, s.seeded("takeoff")
    f = curve(seconds, (0, 120), (0.7, 700), (seconds, 220))
    x = s.sweep(s.wide_noise(seconds, rng, 1.2), f, 0.9) * swell(seconds, 0.35, 1.5)[:, None]
    return s.reverb(s.mix(seconds, (0, x), (0, 0.5 * metal(180, 0.5, 0.05, "unhook")),
                          (0.05, 0.5 * s.stereo(s.sine(curve(seconds, (0, 40), (1, 78), (seconds, 60)), seconds) * swell(seconds, 0.3, 1.5)))), ROOM, 0.15)


def drill():
    """A loop, 64 steps of 65 ms, the pace of the grooves in the drawing: a hammer drill that breaks rock."""
    step, steps, fade = 0.065, 64, 0.52  # the fade is of 8 steps, so that the pace goes on
    seconds, rng = step * steps + fade, s.seeded("drill")
    t = clock(seconds)
    bite = 0.7 + 0.3 * np.sin(s.TAU * t / (16 * step)) * np.sin(s.TAU * t / (64 * step) + 1)  # how hard the rock is, there
    out = np.zeros((len(t), 2))
    for k in range(steps + 8):  # the hammer
        hard = 1 if k % 4 == 0 else rng.uniform(0.55, 0.85)
        s.put(out, 0.8 * hard * s.stereo(stone(rng.uniform(150, 210), 0.12, 0.014, f"blow{k % steps}"), rng.uniform(-0.15, 0.15)), k * step)
        s.put(out, 0.22 * hard * thud(66, 0.1, f"blow{k % steps}", 0.02), k * step)
    for k in range(420):  # what breaks off, and grinds between the bit and the wall
        f = rng.uniform(280, 2400)
        s.put(out, rng.uniform(0.1, 1) ** 2 * 0.75 * s.stereo(stone(f, 0.08, rng.uniform(0.003, 0.012), f"chip{k}"), rng.uniform(-0.8, 0.8)), rng.uniform(0, seconds - 0.1))
    for k, at in enumerate((0.9, 2.35, 3.5)):  # a larger piece gives way
        s.put(out, 0.9 * s.stereo(stone(95 + 20 * k, 0.5, 0.05, f"crack{k}"), 0.4 * (-1) ** k), at)
    turn = 0.6 + 0.4 * np.cos(s.TAU * t / step)
    gravel = s.band(s.wide_noise(seconds, rng, 1.2), 160, 1300) * (bite * turn)[:, None]
    f = 48 * (1.12 - 0.16 * bite)  # the motor slows down where the rock is hard
    motor = np.tanh(1.8 * s.sweep(s.saw(f, seconds) + 0.8 * s.saw(1.5 * f, seconds), 420, 1.1)) * (0.75 + 0.25 * turn)
    return dense(loop(out + 0.45 * gravel + 0.13 * s.stereo(motor), fade), 2.2)


def cargo():
    """A heavy load that changes hands: clamps, iron that bends under the weight, two containers put down."""
    def groan(seconds: float, f: float, name: str) -> np.ndarray:
        rng = s.seeded(name)
        slip = f * (1 + 0.1 * np.interp(clock(seconds), np.linspace(0, seconds, 9), rng.uniform(-1, 1, 9)))
        x = s.saw(slip, seconds) * (0.6 + 0.4 * s.low(s.noise(seconds, rng), 14) / 0.02).clip(0, 1.6)
        return sum(k * s.band(x, 0.93 * c, 1.07 * c, 1) for c, k in ((173, 1), (291, 0.8), (467, 0.6), (760, 0.35))) * swell(seconds, 0.25, 0.3)
    parts = [(0, 0.8 * s.stereo(metal(118, 0.9, 0.08, "grab", 0.6), -0.3)), (0, 0.7 * thud(56, 0.6, "grab", 0.07)), (0.12, 0.32 * winch(1.35, "load", 48)), (0.3, 0.9 * groan(1.1, 43, "groan"))]
    for k, (at, f) in enumerate(((1.45, 74), (2.35, 66))):
        parts += [(at, 1.2 * thud(41 - 3 * k, 1.3, f"down{k}", 0.2)), (at, 0.75 * s.stereo(metal(f, 1.6, 0.24, f"down{k}", 0.72), 0.3 * (-1) ** k)), (at + 0.09, 0.35 * s.stereo(metal(1.9 * f, 0.8, 0.08, f"rest{k}", 0.6), 0.4 * (-1) ** k))]
    parts += [(1.75, 0.45 * groan(0.6, 38, "groan2"))]
    return s.reverb(dense(s.mix(4, *parts), 2.5), ROOM, 0.35)


def docking():
    """The winch pulls the ship in, and the clamps close."""
    parts = [(0, 0.5 * winch(1.9, "pull")), (1.88, 0.9 * thud(48, 1, "clamp", 0.13)), (1.88, 0.6 * metal(121, 1.2, 0.12, "clamp", 0.6)), (2.04, 0.4 * metal(163, 0.7, 0.06, "clamp2", 0.55))]
    return s.reverb(s.mix(3.3, *parts), ROOM, 0.25)


def undocking():
    """The air leaves all at once, then less and less."""
    seconds, rng = 1.9, s.seeded("vent")
    left = 0.5 ** (clock(seconds) / 0.42)
    air = s.sweep(s.wide_noise(seconds, rng, 0.4), 260 + 4200 * left, 0.9, "band") * (left ** 0.8 * swell(seconds, 0.012, 0.4))[:, None]
    return s.reverb(s.mix(2.6, (0, air)), ROOM, 0.25)


def energy():
    """All the systems come back on: breakers, a turbine that gathers speed, screens, and a steady hum."""
    seconds = 4
    rise = 1 / (1 + np.exp(-(clock(seconds) - 1.5) * 2.6))
    f = 38 + 72 * rise
    core = s.sweep(s.saws(f, seconds, s.seeded("core"), 7), 110 + 1300 * rise ** 2, 1.1)
    whine = s.stereo(s.sine(7 * f * (1 + 0.6 * rise), seconds) + 0.5 * s.sine(7.04 * f * (1 + 0.6 * rise), seconds)) * 0.06
    fans = s.sweep(s.wide_noise(seconds, s.seeded("fans"), 1), 160 + 1500 * rise, 1, "band") * 0.25
    alive = (core + whine + fans) * (swell(seconds, 0.5, 1.1) * (0.35 + 0.65 * rise))[:, None]
    parts = [(0.12, 0.6 * alive), (0, switch(150, "on0")), (0.75, 0.7 * switch(182, "on1", -0.5)), (1.15, 0.75 * switch(208, "on2", 0.5)), (1.45, 0.8 * switch(240, "on3"))]
    parts += [(1.75 + 0.075 * k, 0.1 * s.stereo(beep(n, 0.12, 0.025), 0.5 * (-1) ** k)) for k, n in enumerate("D6 A5 F6 D6 C6 A6".split())]
    parts += [(2.35, 0.4 * chime("D5", 1.6, 0.6, -0.2)), (2.5, 0.45 * chime("A5", 1.8, 0.6, 0.2))]
    return s.reverb(s.mix(4.4, *parts), ROOM, 0.3)


def warning():
    """The battery is almost empty."""
    return s.reverb(s.mix(1.1, *[(0.36 * k, s.stereo(s.low(s.saw(pitch("F4"), 0.26) + s.saw(pitch("C4"), 0.26), 1300) * swell(0.26, 0.015, 0.14))) for k in (0, 1)]), ROOM, 0.3)


def derelict():
    """All the systems go off, one after the other: the turbine loses speed, the breakers fall, then nothing."""
    seconds = 3.9
    fall = 0.5 ** (np.clip(clock(seconds) - 0.35, 0, None) / 0.95)
    f = 24 + 88 * fall
    core = s.sweep(s.saws(f, seconds, s.seeded("core"), 7), 60 + 1300 * fall ** 1.5, 1.1)
    whine = s.stereo(s.sine(11 * f, seconds) + 0.5 * s.sine(11.06 * f, seconds)) * (0.07 * fall)[:, None]
    fans = s.sweep(s.wide_noise(seconds, s.seeded("fans"), 1), 90 + 1500 * fall, 1, "band") * 0.25
    alive = (core + whine + fans) * (swell(seconds, 0.08, 1.2) * (0.25 + 0.75 * fall))[:, None]
    parts = [(0, 0.6 * alive), (0.35, 0.8 * switch(240, "on3")), (0.95, 0.75 * switch(208, "on2", 0.5)), (1.45, 0.7 * switch(182, "on1", -0.5)), (2.45, 1.1 * switch(120, "on0"))]
    parts += [(0.5 + 0.14 * k + 0.05 * k * k, (0.13 - 0.02 * k) * beep(n, 0.2, 0.03)) for k, n in enumerate("A5 F5 D5 C5 A4".split())]
    parts += [(2.75, 0.14 * s.stereo(metal(92, 1.4, 0.2, "cold", 0.75), 0.3))]
    return s.reverb(s.mix(4.6, *parts), SPACE, 0.3)


def contact():
    return s.reverb(s.mix(1, (0, thud(70, 0.7, "hit", 0.08)), (0, 0.6 * metal(128, 0.9, 0.11, "hit", 0.7)), (0.07, 0.25 * metal(310, 0.4, 0.04, "hit2"))), ROOM, 0.25)


def impact():
    """Only the blow."""
    seconds, rng = 0.9, s.seeded("impact")
    blast = s.sweep(s.wide_noise(seconds, rng, 1.2), 90 + 5200 * decay(seconds, 0.035, 0.001), 0.7) * decay(seconds, 0.075, 0.001)[:, None]
    return s.reverb(np.tanh(1.9 * s.mix(seconds, (0, 0.9 * blast), (0, 1.2 * thud(44, 0.9, "impact", 0.12)), (0, 0.4 * stone(120, 0.5, 0.04, "impact")))), ROOM, 0.1)


# --- stations and ring ---

def welding():
    """A loop, the yard at work: welding on plates, bolts driven home, a laser that cuts."""
    seconds, rng = 12.8, s.seeded("welding")
    out = 0.05 * s.stereo(s.low(s.saw(pitch("D2"), seconds), 260))

    def weld(length: float, name: str) -> np.ndarray:
        """An arc that spits: a hundred small bursts a second, none like the others, on a plate that rings."""
        own, n = s.seeded(name), round(length * RATE)
        x = np.zeros(n + RATE)
        at = 0.0
        while at < length:
            i, m = round(at * RATE), round(own.uniform(0.002, 0.006) * RATE)
            x[i:i + m] += own.normal(0, own.uniform(0.3, 1) ** 2, m) * np.linspace(1, 0, m)
            at += own.exponential(0.007) + 0.002 + (own.random() < 0.015) * own.uniform(0.05, 0.16)
        x = x[:n]
        plate = sum(k * s.band(x, 0.985 * c, 1.015 * c, 1) for c, k in ((420, 2), (1130, 2), (2310, 1.6)))
        return (s.band(x, 1100, 7500) + 0.5 * plate + 0.1 * s.band(s.saw(100, length), 200, 1500)) * swell(length, 0.01, 0.05)

    def laser(length: float, name: str) -> np.ndarray:
        """A beam that lights up with a snap and hisses through the metal."""
        own, t = s.seeded(name), clock(length)
        f = 880 * (1 + 1.6 * decay(length, 0.02, 0.0005)) * (1 + 0.004 * np.sin(s.TAU * 31 * t))
        beam = s.saw(f, length) + 0.8 * s.saw(1.006 * f, length) + 0.5 * s.saw(0.5 * f, length)
        beam = s.band(beam, 700, 4200) * (0.8 + 0.2 * np.sin(s.TAU * 100 * t))
        melt = s.band(s.noise(length, own), 2600, 7800) * (0.6 + 0.4 * s.low(s.noise(length, own), 25) / 0.03).clip(0.1, 1.6)
        return (0.3 * beam + 0.4 * melt) * swell(length, 0.004, 0.09)

    for at, x, pan in ((0.2, 1.1 * weld(1.5, "arc1"), -0.4), (5.0, 1.0 * weld(1.0, "arc2"), 0.5), (6.3, 1.1 * weld(0.6, "arc3"), 0.5), (10.1, 1.0 * weld(1.4, "arc4"), -0.2),
                       (3.2, 0.42 * laser(1.4, "beam1"), 0.35), (8.5, 0.4 * laser(1.1, "beam2"), -0.5)):
        s.put(out, s.stereo(x, pan), at)
    for at, bursts, pan in ((1.8, ((0.01, 0.3), (0.72, 0.34)), 0.1), (6.9, ((0.01, 0.28), (0.62, 0.9)), -0.35), (11.55, ((0.01, 0.32),), 0.45)):
        s.put(out, 0.3 * wrench(bursts, f"bolt{at}") * [1 - max(pan, 0), 1 + min(pan, 0)], at)
    around = np.zeros_like(out)
    s.put(around, s.reverb(out, ROOM, 0.3), 0, around=True)
    return dense(loop(around, 0.8), 1.8)


def built():
    """A new ship leaves the bay: the fourth of the theme."""
    parts = [(0, 0.45 * chime("A4", 1.4, 0.7, -0.2)), (0.17, 0.55 * chime("D5", 1.8, 0.8, 0.2)), (0.02, 0.35 * warm("D3 A3", 1.6, 0.25, 1.1, "built", 1500)),
             (0, 0.4 * thud(65, 0.6, "built"))]
    return s.reverb(s.mix(2.2, *parts), ROOM, 0.4)


def collector():
    """The wings open: the winch, and nothing else."""
    return winch(3.6, "wings")


def upgraded():
    """The station has its new shape."""
    notes = [(0.5, "A4"), (0.72, "D5"), (0.94, "E5"), (1.16, "A5")]
    parts = [(0, 0.9 * thud(44, 1.6, "level", 0.3)), (0, 0.5 * metal(110, 1.6, 0.2, "level")), (0.1, 0.55 * warm("D2 A2 D3 A3 E4 A4", 4.2, 0.9, 2.6, "level", 3000)),
             *[(t, 0.42 * chime(n, 2.2, 0.9, 0.3 * (-1) ** k)) for k, (t, n) in enumerate(notes)]]
    return s.reverb(s.mix(4.6, *parts), SPACE, 0.5)


def founded():
    """A station more: the winch opens its arms, then all of the first phrase of the theme."""
    notes = [(1.5, "A4"), (1.95, "D5"), (2.4, "E5"), (2.7, "F5"), (3.6, "A5")]
    mechanics = [(0, 0.3 * winch(1.6, "arms")), (1.55, 0.8 * thud(50, 1, "arms", 0.18)), (1.55, 0.5 * metal(131, 1.3, 0.16, "arms")),
                 (2.7, 0.6 * thud(46, 1.2, "arms2", 0.22))]
    chords = [(0.8, 0.42 * warm("Bb1 F2 D3 A3", 2.6, 1.2, 1.0, "f1", 1800)), (2.6, 0.6 * warm("D2 A2 F3 C4 E4", 4.4, 0.5, 3.2, "f2", 3000))]
    return s.reverb(s.mix(7.1, *mechanics, *chords, *[(t, 0.42 * chime(n, 2.6, 0.9, 0.3 * (-1) ** k)) for k, (t, n) in enumerate(notes)]), SPACE, 0.5)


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
    "thruster": (thruster, -6, False), "landing": (landing, -7, False), "takeoff": (takeoff, -8, False), "drill": (drill, -7, True),
    "cargo": (cargo, -6, False), "docking": (docking, -7, False), "undocking": (undocking, -8, False), "energy": (energy, -7, False),
    "warning": (warning, -10, False), "derelict": (derelict, -7, False), "contact": (contact, -8, False), "impact": (impact, -3, False),
    "welding": (welding, -7, True), "built": (built, -8, False), "collector": (collector, -9, False), "upgraded": (upgraded, -5, False), "founded": (founded, -4, False),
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
    for name in sys.argv[2:] or EFFECTS:
        make, peak, repeats = EFFECTS[name]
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
