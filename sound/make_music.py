"""The music: three minutes and a half in D minor that repeat without a seam, in two layers.

`calm` is always there: pads, bass, bells and the theme on a soft piano. `swarm` adds strings, arpeggio
and pulse, and the simulator raises it as the swarm grows. They have the same length and share the beat."""

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import synth as s
from synth import RATE, pitch

BEAT = 60 / 75
BAR = 4 * BEAT
BARS = 64
OUT = Path(__file__).parent.parent / "web" / "src" / "sound"

# (bass, notes of the pad, from the lowest). Each chord lasts two bars, and moves little from the one before.
CHORDS = {
    "Dm9": ("D2", "A3 C4 E4 F4 A4"), "Bbmaj9": ("Bb1", "A3 C4 D4 F4 A4"), "Fadd9": ("F2", "A3 C4 F4 G4 C5"),
    "C6": ("C2", "G3 C4 E4 A4 D5"), "Gm9": ("G1", "Bb3 D4 F4 A4 D5"), "Am7": ("A1", "G3 C4 E4 G4 C5"),
    "Bblyd": ("Bb1", "Bb3 D4 E4 A4 D5"), "Csus": ("C2", "G3 C4 D4 G4 C5"), "F/A": ("A1", "A3 C4 F4 C5"),
    "Asus": ("A1", "G3 A3 D4 E4 A4"), "A7": ("A1", "G3 A3 C#4 E4 A4"),
}
A = "Dm9 Bbmaj9 Fadd9 C6".split()
B = "Gm9 Am7 Bblyd Csus".split()
C = "Bbmaj9 F/A Gm9 Asus".split()
SONG = [A, A, A, B, C, B, A, ["Dm9", "Bbmaj9", "Gm9", "Asus"]]  # eight bars each

# Melodies: (beat, note, beats). The theme climbs a fourth, twice: the effects quote it.
THEME = [
    (0, "A4", 1.5), (1.5, "D5", 1.5), (3, "E5", 1), (4, "F5", 3), (7, "E5", 1),
    (8, "D5", 5), (13, "C5", 1.5), (14.5, "A4", 1.5),
    (16, "C5", 1.5), (17.5, "F5", 1.5), (19, "G5", 1), (20, "A5", 3), (23, "G5", 1),
    (24, "E5", 4.5), (28.5, "D5", 1.5), (30, "C5", 1), (31, "E5", 1),
]
ANSWER = [
    (0, "D5", 4), (4, "Bb4", 2), (6, "A4", 2), (8, "C5", 5), (13, "E5", 1.5), (14.5, "G5", 1.5),
    (16, "F5", 5), (21, "E5", 1.5), (22.5, "D5", 1.5), (24, "D5", 3), (27, "E5", 1), (28, "G5", 4),
]
UNDER = [(0, "D3", 6), (6, "E3", 2), (8, "F3", 6), (14, "E3", 2), (16, "C4", 6), (22, "A3", 2), (24, "G3", 6), (30, "A3", 2)]
STARS = [(1, "E6"), (6.5, "A5"), (9, "D6"), (15, "C6"), (17.5, "G6"), (22, "F6"), (25, "E6"), (30.5, "A5")]
LAST = [(0, "A4", 1.5), (1.5, "D5", 1.5), (3, "E5", 1), (4, "F5", 5), (12, "E5", 1.5), (13.5, "D5", 2.5), (16, "Bb4", 6), (24, "A4", 7)]


def pad(note: str, seconds: float, rng: np.random.Generator, bright: float, phase: float) -> np.ndarray:
    f = pitch(note)
    x = s.saws(f, seconds, rng, 10) + 0.5 * s.stereo(s.sine(f, seconds, rng.random() * 6))
    slow = 0.5 - 0.5 * np.cos(s.TAU * (s.clock(seconds) / (4 * BAR) + phase))
    return s.sweep(x, (420 + 1.1 * f) * (1 + bright * slow), 0.8) * s.swell(seconds, 1.7, 2.8)[:, None]


def bass(note: str, seconds: float) -> np.ndarray:
    f = pitch(note)
    x = s.sine(f, seconds) + 0.55 * s.sine(2 * f, seconds) + 0.25 * s.sine(3 * f, seconds) + 0.1 * s.sine(4 * f, seconds)
    return s.stereo(np.tanh(1.2 * x) * s.swell(seconds, 0.35, 1.2))


def piano(note: str, strength: float, rng: np.random.Generator, hold: float) -> np.ndarray:
    """Felt between the hammers and the strings: few high partials, a soft attack."""
    f, seconds = pitch(note), min(hold + 2.2, 7)
    out = 0
    for k in range(1, 10):
        g = k * f * (1 + 0.0004 * k * k) ** 0.5
        if g > 7000:
            break
        loud = strength ** (0.5 + 0.28 * k) * k ** -1.35 * (1 - 0.6 * (k == 7))
        for c in (-0.7, 0.8):
            tone = s.sine(g * 2 ** (c / 1200), seconds, rng.random() * 6)
            out = out + s.stereo(loud * tone * s.decay(seconds, 1.1 * (330 / f) ** 0.6 / k ** 0.75, 0.007), 0.25 * c + 0.1)
    felt = s.low(s.noise(0.09, rng), 700) * s.decay(0.09, 0.015)
    out[:len(felt)] += 0.05 * strength * s.stereo(felt)
    release = np.clip((hold + 1.6 - s.clock(seconds)) / 1.2, 0, 1)[:len(out), None]
    return out * release


def bell(note: str, strength: float, pan: float) -> np.ndarray:
    f, seconds = pitch(note), 5
    wobble = 1.6 * strength * s.sine(3.5 * f, seconds) * s.decay(seconds, 0.25)
    x = np.sin(s.TAU * f * s.clock(seconds) + wobble) + 0.3 * s.sine(2.003 * f, seconds) * s.decay(seconds, 0.4)
    return s.stereo(strength * x * s.decay(seconds, 0.9, 0.006), pan)


def strings(note: str, seconds: float, rng: np.random.Generator, bright: float) -> np.ndarray:
    f, length = pitch(note), seconds + 0.7
    t = s.clock(length)
    late = np.clip((t - 0.35) / 0.8, 0, 1)
    vibrato = 2 ** (late * (9 * np.sin(s.TAU * 5.1 * t + rng.random() * 6)) / 1200)
    x = s.saws(f * vibrato, length, rng, 7, 7)
    shape = s.swell(length, 0.32, 0.9) * (0.8 + 0.2 * np.sin(np.pi * np.clip(t / seconds, 0, 1)))
    x = s.sweep(x, (700 + 1.6 * f) * (0.55 + bright * shape), 0.75)
    return s.high(x, 0.8 * f) * shape[:, None]


def pluck(note: str, strength: float, bright: float, rng: np.random.Generator, pan: float) -> np.ndarray:
    f, seconds = pitch(note), 0.9
    x = s.saw(f, seconds, rng.random()) + 0.6 * s.saw(f * 1.004, seconds, rng.random()) + 0.7 * s.sine(f / 2, seconds)
    x = s.sweep(x, 260 + 0.7 * f + bright * strength * 2600 * s.decay(seconds, 0.055), 1.1)
    return s.stereo(strength * x * s.decay(seconds, 0.14, 0.004), pan)


def heart(strength: float, rng: np.random.Generator) -> np.ndarray:
    seconds = 0.7
    f = 46 + 70 * s.decay(seconds, 0.018, 0.0005)
    skin = s.low(s.noise(seconds, rng), 420) * s.decay(seconds, 0.012)
    return s.stereo(strength * (np.tanh(1.5 * s.sine(f, seconds)) * s.decay(seconds, 0.11, 0.003) + 0.12 * skin))


def tick(strength: float, rng: np.random.Generator, pan: float) -> np.ndarray:
    return s.stereo(strength * s.band(s.noise(0.12, rng), 5200, 9500) * s.decay(0.12, 0.012, 0.003), pan)


def riser(seconds: float, rng: np.random.Generator) -> np.ndarray:
    up = np.linspace(0, 1, round(seconds * RATE))
    return s.sweep(s.wide_noise(seconds, rng, 1), 200 * 14 ** up, 1.2, "band") * (up ** 2.5 * s.swell(seconds, 0.1, 0.12))[:, None]


def track() -> np.ndarray:
    return np.zeros((round(BARS * BAR * RATE), 2))


def wet(x: np.ndarray, room: np.ndarray, much: float) -> np.ndarray:
    """With the echo of the room, whose end comes back at the start."""
    out = track()
    s.put(out, s.reverb(x, room, much), 0, around=True)
    return out


def calm(room: np.ndarray) -> np.ndarray:
    rng = s.seeded("calm")
    pads, low, keys, stars = track(), track(), track(), track()
    glow = [0.5, 0.8, 1.2, 1.5, 0.7, 1.7, 1.9, 0.9]
    for part, chords in enumerate(SONG):
        for k, name in enumerate(chords):
            root, notes = CHORDS[name]
            at = (8 * part + 2 * k) * BAR
            halves = [(0, notes)] if name != "Asus" else [(0, notes), (BAR, CHORDS["A7"][1])]
            for late, voicing in halves:
                length = 2 * BAR / len(halves) + 2.4
                for n in voicing.split():
                    loud = 0.078 * (330 / pitch(n)) ** 0.3
                    s.put(pads, loud * pad(n, length, rng, glow[part], (at + late) / (4 * BAR)), at + late - 0.8, around=True)
            s.put(low, 0.12 * bass(root, 2 * BAR + 0.6), at - 0.1, around=True)

    def play(tune: list, part: int, loud: float) -> None:
        for beat, n, beats in tune:
            soft = loud * rng.uniform(0.88, 1.06) * (1.08 if beat % 4 == 0 else 0.95)
            s.put(keys, 0.3 * piano(n, soft, rng, beats * BEAT), 8 * part * BAR + beat * BEAT + rng.uniform(0, 0.022), around=True)

    play(THEME, 1, 0.55)
    play(THEME, 2, 0.62)
    play([x for x in ANSWER if x[0] % 4 == 0], 3, 0.42)  # the strings lead there
    play(THEME, 6, 0.72)
    play([(b, n[:-1] + str(int(n[-1]) - 1), d) for b, n, d in THEME if b % 8 == 0], 6, 0.6)  # an octave below
    play(LAST, 7, 0.5)
    for part, loud in ((0, 0.5), (4, 0.75), (7, 0.35)):
        for j, (beat, n) in enumerate(STARS):
            s.put(stars, 0.12 * bell(n, loud, 0.6 * (-1) ** j), 8 * part * BAR + beat * BEAT, around=True)
    far = track()
    s.put(far, s.echoes(stars, 3 * BEAT / 2, 0.55, 5), 0, around=True)
    air = s.closed(s.wide_noise(BARS * BAR + 4, rng, 1), 4)  # the wind of the star, hardly there
    air = np.stack([s.sweep(air[:, k], 500 + 260 * np.sin(s.TAU * (np.arange(len(air)) / len(air) * 9 + k / 3)), 0.9, "band") for k in (0, 1)], 1)
    return wet(pads, room, 0.5) + low + wet(keys, room, 0.55) + wet(stars + 0.8 * far, room, 0.9) + 0.006 * air[:len(pads)]


def swarm(room: np.ndarray) -> np.ndarray:
    rng = s.seeded("swarm")
    bows, plucks, drums, winds = track(), track(), track(), track()

    def sing(tune: list, part: int, loud: float, bright: float, octave: int = 0) -> None:
        for beat, n, beats in tune:
            n = n[:-1] + str(int(n[-1]) + octave)
            s.put(bows, 0.22 * loud * strings(n, beats * BEAT, rng, bright), 8 * part * BAR + beat * BEAT - 0.06, around=True)

    sing(UNDER, 1, 0.7, 0.5)
    sing(UNDER, 2, 0.9, 0.7)
    sing(ANSWER, 3, 0.85, 0.9)
    sing(ANSWER, 5, 0.9, 1.1)
    sing(ANSWER, 5, 0.55, 0.9, -1)
    sing(UNDER, 6, 1, 0.8)
    sing(THEME, 6, 0.8, 1.2)
    sing([(0, "D4", 8), (8, "D4", 8), (16, "D4", 8), (24, "E4", 7)], 7, 0.6, 0.5)

    # sixteenths, with the accents every three, three and two
    order = [0, 2, 4, 1, 3, 5, 2, 4, 3, 5, 1, 4, 2, 5, 3, 1]
    force = [0, 0.35, 0.6, 0.8, 0.3, 0.8, 1, 0.45]
    for part, chords in enumerate(SONG):
        for k in range(8 * 16):
            loud = force[part]
            if part == 1:
                loud *= k / 128  # it comes in slowly
            if part == 7:
                loud *= 1 - k / 128
            if part == 4:
                loud *= 1 if k % 4 == 0 else 0
            if loud < 0.02 or (part < 3 and k % 2):  # eighths, at first
                continue
            notes = CHORDS[chords[k // 32]][1].split()
            notes.append(notes[0][:-1] + str(int(notes[0][-1]) + 1))
            n = notes[order[k % 16] % len(notes)]
            if part in (5, 6) and k % 16 in (6, 14):
                n = n[:-1] + str(int(n[-1]) + 1)
            accent = 1 if k % 8 in (0, 3, 6) else 0.62
            at = 8 * part * BAR + k * BEAT / 4 + rng.uniform(0, 0.006)
            s.put(plucks, 0.21 * pluck(n, loud * accent * rng.uniform(0.85, 1), 0.5 + 0.5 * force[part], rng, 0.5 * np.sin(k * 0.7)), at, around=True)
    far = track()
    s.put(far, s.echoes(plucks, 3 * BEAT / 4, 0.5, 5), 0, around=True)

    for part, loud in ((2, 0.55), (3, 0.8), (5, 0.8), (6, 1), (7, 0.45)):
        for bar in range(8):
            at = (8 * part + bar) * BAR
            for beat, k in ((0, 1), (0.75, 0.45), (2, 0.8), *(((3.5, 0.5),) if bar % 2 else ())):
                s.put(drums, 0.4 * heart(loud * k, rng), at + beat * BEAT, around=True)
            for j in range(16 if part in (5, 6) else 8 if part == 3 else 0):
                step = 4 / (16 if part in (5, 6) else 8)
                weight = (0.5, 0.25, 0.9, 0.3)[j % 4] if step == 0.25 else (0.35, 0.9)[j % 2]
                s.put(drums, 0.12 * tick(loud * weight * rng.uniform(0.7, 1), rng, 0.35 * (-1) ** j), at + j * step * BEAT, around=True)
    for part in (3, 5, 6):
        s.put(winds, 0.1 * riser(2 * BAR, rng), 8 * part * BAR - 2 * BAR, around=True)
        s.put(winds, 0.3 * heart(1, rng), 8 * part * BAR, around=True)
    return wet(bows, room, 0.55) + wet(0.9 * plucks + 0.75 * far, room, 0.3) + wet(drums, room, 0.12) + wet(winds, room, 0.6)


def together(*layers: np.ndarray) -> list[np.ndarray]:
    """The same volume for both, and the same hand on it when their sum is too loud."""
    layers = [s.steady(np.concatenate([x[-RATE:], x, x[:RATE]]))[RATE:-RATE] for x in layers]
    whole = sum(layers)
    gain = 0.14 / np.sqrt((whole ** 2).mean())
    top = np.abs(whole).max(1) * gain
    n = RATE // 100
    blocks = np.maximum.reduceat(top, np.arange(0, len(top), n))
    around = np.max([np.roll(blocks, k) for k in range(-6, 7)], 0)
    hand = np.minimum(1, 0.8 / around)
    smooth = np.convolve(np.concatenate([hand[-9:], hand, hand[:9]]), np.hanning(11)[1:-1] / np.hanning(11).sum(), "same")[9:-9]
    hand = np.interp(np.arange(len(top)), (np.arange(len(blocks)) + 0.5) * n, smooth, period=len(top))
    return [x * gain * hand[:, None] for x in layers]


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    room = s.hall(4.2, 5200, 0.03)
    with ProcessPoolExecutor(2) as pool:
        layers = [pool.submit(f, room) for f in (calm, swarm)]
        layers = together(*(x.result() for x in layers))
    for name, x in zip(("calm", "swarm"), layers):
        s.save(out / f"music-{name}.mp3", x, loop=True)
