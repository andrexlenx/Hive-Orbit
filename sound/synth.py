"""The instruments: everything that Hive-Orbit plays is computed here, with no recorded samples.

A sound is an array of shape (samples, 2), left and right, at RATE samples per second."""

import subprocess
import tempfile
import wave
import zlib
from pathlib import Path

import numpy as np
from numba import njit
from scipy.signal import butter, fftconvolve, sosfilt, sosfiltfilt

RATE = 48_000
TAU = 2 * np.pi
MARGIN = 0.1  # seconds of the loop repeated before and after it, in the files that repeat
_NAMES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def seeded(name: str) -> np.random.Generator:
    """The same noise for the same name, whatever else is made before it."""
    return np.random.default_rng(zlib.crc32(name.encode()))


def pitch(note: str) -> float:
    """Frequency of a note: A4 is 440 Hz, Bb3 is a B flat."""
    step = _NAMES[note[0]] + note.count("#") - note[1:].count("b")
    return 440 * 2 ** ((step - 9) / 12 + int(note[-1]) - 4)


def clock(seconds: float) -> np.ndarray:
    return np.arange(round(seconds * RATE)) / RATE


# --- shapes over time ---

def curve(seconds: float, *points: tuple[float, float]) -> np.ndarray:
    """Straight lines through (time, value) points."""
    t, v = zip(*points)
    return np.interp(clock(seconds), t, v)


def swell(seconds: float, attack: float, release: float) -> np.ndarray:
    """Rises, stays, falls, without corners."""
    t = clock(seconds)
    up, down = np.clip(t / max(attack, 1e-4), 0, 1), np.clip((seconds - t) / max(release, 1e-4), 0, 1)
    return np.sin(up * np.pi / 2) ** 2 * np.sin(down * np.pi / 2) ** 2


def decay(seconds: float, half: float, attack: float = 0.002) -> np.ndarray:
    """A blow: it halves every `half` seconds, and is silent at the end."""
    t = clock(seconds)
    return np.minimum(t / attack, 1) * 0.5 ** (t / half) * np.clip((seconds - t) / min(0.05, seconds / 4), 0, 1)


# --- sources ---

def sine(freq: float | np.ndarray, seconds: float, phase: float = 0) -> np.ndarray:
    n = round(seconds * RATE)
    return np.sin(TAU * np.cumsum(np.broadcast_to(freq, n)) / RATE + phase)


@njit(cache=True)
def _saw(freq: np.ndarray, phase: float) -> np.ndarray:
    out = np.empty(len(freq))
    for i in range(len(freq)):
        d = freq[i] / RATE
        x = 2 * phase - 1
        if phase < d:  # rounds the corner, or high notes would ring false
            u = phase / d
            x -= u + u - u * u - 1
        elif phase > 1 - d:
            u = (phase - 1) / d
            x -= u * u + u + u + 1
        out[i] = x
        phase = (phase + d) % 1
    return out


def saw(freq: float | np.ndarray, seconds: float, phase: float = 0) -> np.ndarray:
    return _saw(np.broadcast_to(np.asarray(freq, float), round(seconds * RATE)).copy(), phase)


def saws(freq: float | np.ndarray, seconds: float, rng: np.random.Generator, cents: float = 9, voices: int = 6) -> np.ndarray:
    """Many saws slightly out of tune, spread from left to right."""
    out = np.zeros((round(seconds * RATE), 2))
    for k, c in enumerate(np.linspace(-cents, cents, voices)):
        out += stereo(saw(freq * 2 ** (c / 1200), seconds, rng.random()), 0.8 * (-1) ** k * (0.3 + 0.7 * k / voices))
    return out / voices ** 0.5


def noise(seconds: float, rng: np.random.Generator, slope: float = 0) -> np.ndarray:
    """White noise, or darker: slope 1 is pink, 2 is brown."""
    n = round(seconds * RATE)
    spectrum = np.fft.rfft(rng.standard_normal(n))
    f = np.maximum(np.fft.rfftfreq(n, 1 / RATE), 20)
    x = np.fft.irfft(spectrum * f ** (-slope / 2), n)
    return x / x.std()


def wide_noise(seconds: float, rng: np.random.Generator, slope: float = 0) -> np.ndarray:
    return np.stack([noise(seconds, rng, slope), noise(seconds, rng, slope)], 1)


def coloured(seconds: float, rng: np.random.Generator, bands: dict[float, float]) -> np.ndarray:
    """Noise with a given loudness, in dB, in the third of an octave around each frequency."""
    n = round(seconds * RATE)
    f = np.maximum(np.fft.rfftfreq(n, 1 / RATE), 1)
    centres = np.array(list(bands))
    density = np.array(list(bands.values())) - 10 * np.log10(centres * (2 ** (1 / 6) - 2 ** (-1 / 6)))
    shape = 10 ** (np.interp(np.log(f), np.log(centres), density, -150, -150) / 20)
    return np.fft.irfft(np.fft.rfft(rng.standard_normal(n)) * shape, n) * (RATE / 2) ** 0.5


# --- filters ---

def _order(kind: str, f: float | tuple[float, float], order: int) -> np.ndarray:
    return butter(order, f, kind, fs=RATE, output="sos")


def low(x: np.ndarray, f: float, order: int = 2) -> np.ndarray:
    return sosfilt(_order("lowpass", f, order), x, axis=0)


def high(x: np.ndarray, f: float, order: int = 2) -> np.ndarray:
    return sosfilt(_order("highpass", f, order), x, axis=0)


def band(x: np.ndarray, f1: float, f2: float, order: int = 2) -> np.ndarray:
    return sosfilt(_order("bandpass", (f1, f2), order), x, axis=0)


@njit(cache=True)
def _sweep(x: np.ndarray, cutoff: np.ndarray, damping: float) -> tuple[np.ndarray, np.ndarray]:
    lows, bands = np.empty_like(x), np.empty_like(x)
    a = b = 0.0
    for i in range(len(x)):
        g = np.tan(np.pi * min(cutoff[i], 0.45 * RATE) / RATE)
        h = (x[i] - (damping + g) * a - b) / (1 + g * (g + damping))
        m = a + g * h
        a = m + g * h
        n = b + g * m
        b = n + g * m
        lows[i], bands[i] = n, m
    return lows, bands


def sweep(x: np.ndarray, cutoff: float | np.ndarray, resonance: float = 0.7, kind: str = "low") -> np.ndarray:
    """A filter that moves. `resonance` is its Q; `kind` is low or band."""
    if x.ndim == 2:
        return np.stack([sweep(x[:, k], cutoff, resonance, kind) for k in (0, 1)], 1)
    c = np.broadcast_to(np.asarray(cutoff, float), len(x)).copy()
    lows, bands = _sweep(x.astype(float), c, 1 / resonance)
    return lows if kind == "low" else bands / resonance


# --- space ---

def stereo(x: np.ndarray, pan: float | np.ndarray = 0) -> np.ndarray:
    """`pan` goes from -1, left, to 1, right."""
    a = (np.asarray(pan) + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)], 1) * 2 ** 0.5


def hall(seconds: float, bright: float = 5000, delay: float = 0.02, name: str = "hall") -> np.ndarray:
    """The echo of a large room: noise that dies out, first the high frequencies."""
    rng, length = seeded(name), seconds * 1.3
    t, out = clock(length), 0
    for f1, f2, k in ((60, 400, 1.0), (400, 1600, 0.85), (1600, bright, 0.5)):
        x = band(wide_noise(length, rng), f1, f2) * np.exp(-6.9 * t / (seconds * k))[:, None]
        out = out + x * np.clip(t / 0.03, 0, 1)[:, None]
    out = np.concatenate([np.zeros((round(delay * RATE), 2)), out])
    return out / np.sqrt((out ** 2).sum(0)).mean()


def reverb(x: np.ndarray, room: np.ndarray, wet: float) -> np.ndarray:
    """The sound with its echo after it, so longer than before."""
    x = x if x.ndim == 2 else stereo(x)
    out = wet * fftconvolve(x, room, axes=0)
    out[:len(x)] += x
    return out


def echoes(x: np.ndarray, delay: float, feedback: float, times: int, bright: float = 2500) -> np.ndarray:
    """Repeats that bounce from side to side, darker each time, without the first sound."""
    d = round(delay * RATE)
    out, one = np.zeros((len(x) + d * times, 2)), x
    for k in range(1, times + 1):
        one = low(one[:, ::-1], bright, 1) * feedback
        out[k * d:k * d + len(x)] += one
    return out


# --- putting together ---

def mix(seconds: float, *parts: tuple[float, np.ndarray]) -> np.ndarray:
    """Sounds that start at different times: (time, sound). What goes past the end is cut, with a short fade."""
    out = np.zeros((round(seconds * RATE), 2))
    for at, x in parts:
        put(out, x, at)
    fade = round(0.02 * RATE)
    out[-fade:] *= np.linspace(1, 0, fade)[:, None]
    return out


def put(track: np.ndarray, x: np.ndarray, at: float, around: bool = False) -> None:
    """Add a sound to a track. `around`: what goes past the end comes back at the start, for loops."""
    x = x if x.ndim == 2 else stereo(x)
    i = round(at * RATE)
    if around:
        i %= len(track)
        while len(x):
            n = min(len(x), len(track) - i)
            track[i:i + n] += x[:n]
            x, i = x[n:], 0
    elif i < len(track):
        n = min(len(x), len(track) - i)
        track[i:i + n] += x[:n]


def closed(x: np.ndarray, fade: float) -> np.ndarray:
    """A loop: the last `fade` seconds melt into the first ones, and the sound gets that much shorter."""
    x = x if x.ndim == 2 else stereo(x)
    n = round(fade * RATE)
    a = np.sin(np.linspace(0, np.pi / 2, n))[:, None]
    out = x[:-n].copy()
    out[:n] = out[:n] * a + x[-n:] * a[::-1]
    return out


def steady(x: np.ndarray) -> np.ndarray:
    """The slow drift and what is too low to hear, out, with no change in time."""
    return sosfiltfilt(_order("highpass", 28, 2), x, axis=0)


def level(x: np.ndarray, peak: float) -> np.ndarray:
    """`peak` in dB below the maximum."""
    return x * 10 ** (peak / 20) / np.abs(x).max()


def save(path: Path, x: np.ndarray, loop: bool = False, bitrate: str = "112k") -> None:
    """An MP3, which every browser reads. The coding adds some silence at both ends, so a loop is
    stored with a piece of itself before and after: the player repeats what is between the two."""
    if loop:
        n = round(MARGIN * RATE)
        x = np.concatenate([x[-n:], x, x[:n]])
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(suffix=".wav") as f:
        with wave.open(f.name, "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes((np.clip(x, -1, 1) * 32767).round().astype("<i2").tobytes())
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", f.name, "-c:a", "libmp3lame", "-b:a", bitrate,
                        "-map_metadata", "-1", "-fflags", "+bitexact", str(path)], check=True)
