"""The music: three minutes and a half in D minor that repeat without a seam, in six layers.

The first is calm, and is there from the start: pads, bass, bells and the theme on a soft piano. The
others come in one after the other as the swarm grows, each with more instruments and more notes. The
beat never changes, so that they can join at any moment, but it is divided more and more finely: the
music starts at 75 beats per minute and ends up sounding like 150."""

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

import synth as s
from synth import RATE, pitch

BEAT = 60 / 75
BAR = 4 * BEAT
BARS = 64
LOOP_BARS = 16  # of the drums, which do not follow the chords
OUT = Path(__file__).parent.parent / "web" / "src" / "sound"

# (bass, notes of the pad, from the lowest). Each chord lasts two bars, and moves little from the one before.
CHORDS = {
    "Dm9": ("D2", "A3 C4 E4 F4 A4"), "Bbmaj9": ("Bb1", "A3 C4 D4 F4 A4"), "Fadd9": ("F2", "A3 C4 F4 G4 C5"),
    "C6": ("C2", "G3 C4 E4 A4 D5"), "Gm9": ("G1", "Bb3 D4 F4 A4 D5"), "Am7": ("A1", "G3 C4 E4 G4 C5"),
    "Bbmaj7": ("Bb1", "Bb3 D4 F4 A4 D5"), "Csus": ("C2", "G3 C4 D4 G4 C5"), "F/A": ("A1", "A3 C4 F4 C5"),
    "Asus": ("A1", "G3 A3 D4 E4 A4"), "A7": ("A1", "G3 A3 C#4 E4 A4"),
}
A = "Dm9 Bbmaj9 Fadd9 C6".split()
B = "Gm9 Am7 Bbmaj7 Csus".split()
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


def track(bars: int = BARS) -> np.ndarray:
    return np.zeros((round(bars * BAR * RATE), 2))


def wet(x: np.ndarray, room: np.ndarray, much: float) -> np.ndarray:
    """With the echo of the room, whose end comes back at the start."""
    out = np.zeros_like(x)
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


def harmony(bar: int) -> tuple[str, list[str]]:
    """The bass and the notes of the chord in a bar."""
    name = SONG[bar // 8][bar % 8 // 2]
    root, notes = CHORDS["A7" if name == "Asus" and bar % 2 else name]
    return root, notes.split()


def up(note: str, octaves: int = 1) -> str:
    return note[:-1] + str(int(note[-1]) + octaves)


def flow(room: np.ndarray) -> np.ndarray:
    """Second layer: the arpeggio, in eighths and then in sixteenths, and the cellos."""
    rng = s.seeded("flow")
    bows, plucks = track(), track()
    for part, loud in enumerate((0.5, 0.7, 0.9, 0, 0.6, 0, 1, 0)):
        for beat, n, beats in UNDER if loud else ():
            if part in (0, 4):  # chords that are not those of the theme: only their bass
                n = up(harmony(8 * part + int(beat // 4))[0], 1)
            s.put(bows, 0.2 * loud * strings(n, beats * BEAT, rng, 0.7), (8 * part + beat / 4) * BAR - 0.06, around=True)
    for part, octave in ((3, 0), (5, 0), (5, -1)):
        for beat, n, beats in ANSWER:
            s.put(bows, 0.18 * strings(up(n, octave), beats * BEAT, rng, 1), (8 * part + beat / 4) * BAR - 0.06, around=True)

    # the accents come every three, three and two
    order = [0, 2, 4, 1, 3, 5, 2, 4, 3, 5, 1, 4, 2, 5, 3, 1]
    force = [0.6, 0.65, 0.75, 0.85, 0.55, 0.85, 1, 0.6]
    for k in range(BARS * 16):
        part = k // 128
        if part < 3 and k % 2:
            continue
        notes = harmony(k // 16)[1]
        n = (notes + [up(notes[0])])[order[k % 16] % (len(notes) + 1)]
        accent = 1 if k % 8 in (0, 3, 6) else 0.62
        s.put(plucks, 0.2 * pluck(n, force[part] * accent * rng.uniform(0.85, 1), 0.8 + 0.5 * force[part], rng, 0.5 * np.sin(k * 0.7)),
              k * BEAT / 4 + rng.uniform(0, 0.006), around=True)
    far = track()
    s.put(far, s.echoes(plucks, 3 * BEAT / 4, 0.5, 5), 0, around=True)
    return wet(bows, room, 0.55) + wet(0.9 * plucks + 0.75 * far, room, 0.3)


def drum(f: float, strength: float, rng: np.random.Generator, pan: float = 0) -> np.ndarray:
    """A large drum, struck with a stick wrapped in felt."""
    seconds = 0.8
    skin = np.tanh(1.6 * s.sine(f * (1 + 0.9 * s.decay(seconds, 0.02, 0.0005)), seconds)) * s.decay(seconds, 0.09, 0.002)
    skin += 0.35 * s.sine(1.6 * f, seconds) * s.decay(seconds, 0.05, 0.002) + 1.1 * s.band(s.noise(seconds, rng), 150, 2600) * s.decay(seconds, 0.013, 0.001)
    return s.stereo(strength * skin, pan)


def pulse(room: np.ndarray) -> np.ndarray:
    """Third layer: a heartbeat, drums and a shaker. The bars that repeat are few."""
    rng, out = s.seeded("pulse"), track(LOOP_BARS)
    for bar in range(LOOP_BARS):
        at = bar * BAR
        for beat, k in ((0, 1), (0.75, 0.45), (2, 0.85), *(((3.5, 0.5),) if bar % 2 else ())):
            s.put(out, 0.42 * heart(k, rng), at + beat * BEAT, around=True)
        hits = [(0, 82, 0.8), (3, 98, 0.5), (6, 82, 0.6), (8, 82, 0.7), (11, 123, 0.5), (14, 98, 0.55)]
        if bar % 4 == 3:
            hits += [(12, 147, 0.5), (13, 123, 0.55), (15, 82, 0.7)]
        for j, f, k in hits:
            s.put(out, 0.2 * drum(f, k * rng.uniform(0.9, 1.05), rng, (f - 105) / 80), at + j * BEAT / 4, around=True)
        for j in range(16):
            s.put(out, 0.22 * tick((0.55, 0.3, 1, 0.35)[j % 4] * rng.uniform(0.8, 1), rng, 0.4 * (-1) ** j), at + j * BEAT / 4, around=True)
    return wet(out, room, 0.14)


def spiccato(note: str, strength: float, rng: np.random.Generator, pan: float) -> np.ndarray:
    """Many bows that bounce on the strings."""
    f, seconds = pitch(note), 0.34
    x = s.saws(f, seconds, rng, 11, 5) + 0.12 * s.wide_noise(seconds, rng, 1) * s.decay(seconds, 0.012)[:, None]
    x = s.sweep(x, 500 + 1.4 * f + 6500 * strength * s.decay(seconds, 0.05, 0.008), 0.8)
    return strength * s.high(x, 0.7 * f) * s.decay(seconds, 0.075, 0.009)[:, None] * [1 - 0.5 * max(pan, 0), 1 + 0.5 * min(pan, 0)]


def drive(room: np.ndarray) -> np.ndarray:
    """Fourth layer: the bass runs in sixteenths, and short strings over it."""
    rng = s.seeded("drive")
    low, bows = track(), track()
    force = [0.7, 0.8, 0.9, 1, 0.7, 1, 1, 0.8]
    for k in range(BARS * 16):
        root, notes = harmony(k // 16)
        loud, at = force[k // 128], k * BEAT / 4
        accent = 1 if k % 8 in (0, 3, 6) else 0.6
        f = pitch(root) * (2 if pitch(root) < 60 else 1) * (2 if k % 16 in (7, 14) else 1)
        x = s.saw(f, 0.24, rng.random()) + 0.5 * s.saw(1.006 * f, 0.24, rng.random()) + 0.7 * s.sine(f, 0.24)
        x = np.tanh(1.3 * s.sweep(x, 150 + (500 + 900 * loud) * accent * s.decay(0.24, 0.045, 0.004), 1.3)) * s.swell(0.24, 0.004, 0.07)
        s.put(low, 0.15 * loud * accent * s.stereo(x), at, around=True)
        line = (notes[0], notes[2], notes[0], notes[3], notes[1], notes[0], notes[-1], notes[2])[k % 8]
        s.put(bows, 0.34 * loud * accent * rng.uniform(0.9, 1) * spiccato(line, loud * accent, rng, -0.5), at, around=True)
        if accent == 1 or k // 128 in (3, 5, 6):
            s.put(bows, 0.21 * loud * accent * spiccato(up(line), loud * accent, rng, 0.6), at + 0.004, around=True)
    return low + wet(bows, room, 0.35)


def snare(strength: float, rng: np.random.Generator) -> np.ndarray:
    seconds = 0.4
    body = s.sine(188 * (1 + 0.5 * s.decay(seconds, 0.01, 0.0005)), seconds) * s.decay(seconds, 0.045, 0.001)
    wires = s.band(s.wide_noise(seconds, rng), 900, 8500) * s.decay(seconds, 0.05, 0.001)[:, None]
    return strength * (0.8 * s.stereo(body) + 0.45 * wires)


def crash(rng: np.random.Generator) -> np.ndarray:
    return s.band(s.wide_noise(3, rng), 2500, 11000) * s.decay(3, 0.4, 0.004)[:, None]


def beat(room: np.ndarray) -> np.ndarray:
    """Fifth layer: a drum kit twice as fast as the rest, 150 beats per minute."""
    rng, out = s.seeded("beat"), track(LOOP_BARS)
    wood = track(LOOP_BARS)
    step = BEAT / 8  # a sixteenth, at 150
    for bar in range(LOOP_BARS):
        at, fill = bar * BAR, bar % 8 == 7
        for j in (0, 6, 10, 16, 22, 26, *((30,) if bar % 2 else ())):
            if not (fill and j > 22):
                s.put(out, 0.52 * heart(1 if j % 16 == 0 else 0.8, rng), at + j * step, around=True)
                s.put(out, 0.2 * s.stereo(s.band(s.noise(0.03, rng), 1500, 5000) * s.decay(0.03, 0.004, 0.0005)), at + j * step, around=True)
        for j in (4, 12, 20, 28):
            s.put(wood, 0.42 * snare(1, rng), at + j * step, around=True)
        for j in (7, 15, 23) if bar % 2 else (9, 25):
            s.put(wood, 0.1 * snare(1, rng), at + j * step, around=True)
        if fill:
            for i, j in enumerate((22, 24, 25, 26, 27, 29, 30, 31)):
                s.put(wood, 0.3 * drum((196, 175, 175, 147, 147, 123, 110, 98)[i], 0.6 + 0.05 * i, rng, 0.6 - 0.17 * i), at + j * step, around=True)
        for j in range(32):
            s.put(out, 0.32 * tick((0.6, 0.28, 1, 0.34)[j % 4] * rng.uniform(0.8, 1), rng, 0.3), at + j * step, around=True)
    for bar, k in ((0, 1), (8, 0.7)):
        s.put(out, 0.2 * k * crash(rng), bar * BAR, around=True)
    return out + wet(wood, room, 0.22)


def brass(note: str, seconds: float, rng: np.random.Generator, strength: float) -> np.ndarray:
    f, length = pitch(note), seconds + 0.35
    t = s.clock(length)
    shape = s.swell(length, 0.07, 0.4) * (0.75 + 0.25 * np.clip(t / max(seconds, 0.6), 0, 1))
    lip = 2 ** ((5 * np.sin(s.TAU * 4.8 * t) * np.clip(t - 0.4, 0, 1) - 25 * s.decay(length, 0.02)) / 1200)
    x = s.sweep(s.saws(f * lip, length, rng, 6, 5), 0.8 * f + (1500 + 4.5 * f) * strength * shape, 0.85)
    return np.tanh(1.2 * x) * shape[:, None]


def choir(note: str, seconds: float, rng: np.random.Generator) -> np.ndarray:
    """An open vowel: three bands of a rich sound."""
    f, t = pitch(note), s.clock(seconds)
    x = s.saws(f * 2 ** (8 * np.sin(s.TAU * 4.6 * t + rng.random() * 6) / 1200), seconds, rng, 14, 6)
    vowel = sum(k * s.band(x, 0.88 * c, 1.12 * c, 1) for c, k in ((720, 1), (1180, 0.6), (2750, 0.6)))
    return (vowel + 0.25 * s.low(x, 1.5 * f)) * s.swell(seconds, 0.5, 0.9)[:, None]


def glory(room: np.ndarray) -> np.ndarray:
    """Last layer: the theme on the brass, a choir, and an arpeggio twice as fast as the first one."""
    rng = s.seeded("glory")
    horns, voices, sparks = track(), track(), track()

    def sound(tune: list, part: int, loud: float, octave: int = 0) -> None:
        for at, n, beats in tune:
            s.put(horns, 0.15 * loud * brass(up(n, octave), beats * BEAT * 0.96, rng, loud), (8 * part + at / 4) * BAR, around=True)

    for part in (1, 2, 6):
        sound(THEME, part, 0.9 if part < 6 else 1)
        sound(THEME, part, 0.8, -1)
    for part in (3, 5):
        sound(ANSWER, part, 1)
        sound(ANSWER, part, 0.7, -1)
    sound(LAST, 7, 0.8)
    sound(LAST, 7, 0.6, -1)
    for part in (0, 4):  # long notes, that grow
        for k in range(4):
            root, notes = harmony(8 * part + 2 * k)
            for n in (up(root), notes[1], notes[3]):
                s.put(horns, 0.1 * brass(n, 2 * BAR * 0.94, rng, 0.45 + 0.12 * k), (8 * part + 2 * k) * BAR, around=True)
    for bar in range(BARS):
        for n in harmony(bar)[1][1:]:
            if n == "E4" and "F4" in harmony(bar)[1]:  # too close to sing together
                continue
            s.put(voices, 0.075 * choir(up(n), BAR + 0.8, rng), bar * BAR - 0.2, around=True)
        notes = harmony(bar)[1]
        ladder = notes + [up(n) for n in notes if pitch(n) < 500]
        for j in range(32):
            n = up(ladder[(j if j < 16 else 31 - j) * 3 % len(ladder)])
            loud = (1 if j % 8 in (0, 3, 6) else 0.6) * rng.uniform(0.8, 1)
            s.put(sparks, 0.14 * pluck(n, loud, 1.4, rng, 0.75 * np.sin(j * 0.9)), bar * BAR + j * BEAT / 8, around=True)
    winds = track()
    for part in (1, 3, 5, 6, 8):
        s.put(winds, 0.14 * riser(2 * BAR, rng), (8 * part - 2) * BAR, around=True)
        s.put(winds, 0.06 * crash(rng), 8 * part * BAR, around=True)
    return wet(horns, room, 0.45) + wet(voices, room, 0.7) + wet(sparks, room, 0.4) + wet(winds, room, 0.5)


LAYERS = {"calm": calm, "flow": flow, "pulse": pulse, "drive": drive, "beat": beat, "glory": glory}
GAIN = {"calm": 0.47, "flow": 0.62, "pulse": 1.1, "drive": 0.9, "beat": 0.95, "glory": 0.75}


def make(name: str, out: Path) -> str:
    x = LAYERS[name](s.hall(4.2, 5200, 0.03)) * GAIN[name]
    x = s.steady(np.concatenate([x[-RATE:], x, x[:RATE]]))[RATE:-RATE]
    s.save(out / f"music-{name}.mp3", x, loop=True, bitrate="96k" if len(x) == len(track()) else "160k")
    return f"{name}: {20 * np.log10(np.sqrt((x ** 2).mean())):.1f} dB, peak {np.abs(x).max():.2f}"


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    names = sys.argv[2:] or LAYERS
    with ProcessPoolExecutor() as pool:
        print(*pool.map(make, names, [out] * len(names)), sep="\n")
