"""Composes and renders the game's music. Every note is written out here and every sound is synthesized:
no recordings, samples or outside compositions.

    pip install -r requirements-art.txt        (needs numpy; and ffmpeg with libvorbis on the PATH)
    python tools/make_music.py [--out FOLDER] [NAME ...]

Each piece is a loop. Notes, echoes and reverb that run past the end wrap around to the start, so the loop has no
seam. A piece has one or more layers of the same length, a folder each, which the game starts together and fades
in and out (see music.py). All pieces share one tune: a rising fourth, a step and a leap (5 1 2 | 5 3 2 | 1).
"""
import argparse
from itertools import combinations
from pathlib import Path
import re
import subprocess

import numpy as np

SR = 44100
PART = 3 * SR                  # About the length of a file. music.py joins them and says why they are short.
OVERLAP = 256                  # Frames that a file shares with the next one: as in music.py.
TABLE = 2048
CALM = -20.0                   # LUFS of a piece with all its layers.
FIGHTS = {'combat': (-19.5, -17.5, -16.0), 'boss': (-18.0, -16.0)}      # With one, two and three layers: a fight never starts softer than the calm before it.
# How the energy of a piece is spread over the ear's range, in dB of the whole: (centre in Hz, calm pieces, busy pieces).
BANDS = ((45, -9, -8), (140, -5.5, -5.5), (450, -4, -5), (1300, -9, -8.5), (3500, -15, -13), (9500, -25, -20))
EDGES = (20, 80, 250, 800, 2000, 6000, 16000)
OUT = Path(__file__).resolve().parents[1] / 'assets' / 'music'
NAMES = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
QUALITIES = {'': (0, 4, 7), 'm': (0, 3, 7), '5': (0, 7), '6': (0, 4, 7, 9), 'm6': (0, 3, 7, 9), '7': (0, 4, 7, 10), 'maj7': (0, 4, 7, 11),
             'm7': (0, 3, 7, 10), 'add9': (0, 2, 4, 7), 'madd9': (0, 2, 3, 7), 'maj9': (0, 2, 4, 7, 11), 'm9': (0, 2, 3, 7, 10),
             'sus4': (0, 5, 7), 'sus2': (0, 2, 7), 'dim': (0, 3, 6)}


# ----------------------------------------------------------------------
# Notes and chords
# ----------------------------------------------------------------------
def pitch_class(name):
    return (NAMES[name[0]] + {'': 0, '#': 1, 'b': -1}[name[1:]]) % 12


def midi(note):
    name, octave = re.fullmatch(r'([A-G][#b]?)(\d)', note).groups()
    return pitch_class(name) + 12 * (int(octave) + 1) + (12 if name == 'Cb' else 0)


def hertz(note):
    return 440 * 2 ** (((midi(note) if isinstance(note, str) else note) - 69) / 12)


def chord(text):
    """(pitch classes, bass pitch class) of a chord such as F#m7/E."""
    root, quality, bass = re.fullmatch(r'([A-G][#b]?)([a-z0-9]*)(?:/([A-G][#b]?))?', text).groups()
    pcs = [(pitch_class(root) + i) % 12 for i in QUALITIES[quality]]
    return pcs, pitch_class(bass or root)


def voicings(chords, low, high, count=4):
    """Notes for each chord inside a range, moving as little as possible from one chord to the next."""
    result, last = [], None
    for text in chords:
        pcs = chord(text)[0]
        choices = []
        for notes in combinations([m for m in range(low, high + 1) if m % 12 in pcs], count):
            gaps = np.diff(notes)
            missing = len(set(pcs) - {m % 12 for m in notes})
            cost = missing * (3 if len(pcs) > count else 12) + sum(g < 3 for g in gaps) * 3 + sum(g > 9 for g in gaps) * 4
            cost += sum(abs(a - b) for a, b in zip(notes, last)) if last else abs(np.mean(notes) - (low + high) / 2)
            choices.append((cost, notes))
        last = min(choices)[1]
        result.append(last)
    return result


def bass_notes(chords, low):
    return [low + (chord(text)[1] - low) % 12 for text in chords]


# ----------------------------------------------------------------------
# Sound sources: each gives an array of samples, mono or (n, 2)
# ----------------------------------------------------------------------
def seconds(n):
    return np.arange(n) / SR


def envelope(n, attack, release, sustain=1.0, decay=0.0):
    """Rises, falls to the sustain level, and is let go in the last ``release`` seconds. Smooth everywhere."""
    env = np.ones(n)
    a, d, r = (min(n, max(1, int(x * SR))) for x in (attack, decay, release))
    env[:a] = .5 - .5 * np.cos(np.pi * np.arange(a) / a)
    if decay:
        after = np.arange(max(0, n - a))
        env[a:] = sustain + (1 - sustain) * np.exp(-3 * after / d)
    env[n - r:] *= .5 + .5 * np.cos(np.pi * np.arange(r) / r)
    return env


def table(freq, shape, cutoff=20000.0, steep=2.0):
    """One cycle of a wave whose harmonics stay below hearing range, dulled above ``cutoff``."""
    count = max(1, int(min(16000, SR * .45) / freq))
    h = np.arange(1, count + 1)
    amps = shape(h, h * freq) / (1 + (h * freq / cutoff) ** 2) ** (steep / 2)
    spectrum = np.zeros(TABLE // 2 + 1, complex)
    count = min(count, TABLE // 2 - 1)
    spectrum[1:count + 1] = -1j * amps[:count] * TABLE / 2
    return np.fft.irfft(spectrum, TABLE)


def play_table(wave, freq, n, start=0.0):
    phase = (start + (np.cumsum(freq) / SR if isinstance(freq, np.ndarray) else freq * seconds(n))) % 1.0 * TABLE
    i = phase.astype(np.int64)
    return wave[i % TABLE] * (1 - (phase - i)) + wave[(i + 1) % TABLE] * (phase - i)


def saw(h, f):
    return 1 / h


def hollow(h, f):
    return (h % 2) / h + .06 / h


def voice(h, f):
    """Harmonics shaped like a sung 'ah'."""
    peaks = sum(gain * np.exp(-((f - at) / width) ** 2) for at, width, gain in ((650, 160, 1), (1100, 180, .55), (2600, 350, .22), (3400, 400, .12)))
    return (peaks + .12 / h) / h ** .35


def detune(freq, cents):
    return freq * 2 ** (cents / 1200)


def ensemble(freq, n, shape, dull, bright, env, rng, spread=7, voices=3, vibrato=0.0):
    """Several slightly different players on each side; louder is brighter."""
    out = np.zeros((n, 2))
    low, high = table(freq, shape, dull), table(freq, shape, bright)
    for side in (0, 1):
        for i in range(voices):
            f = detune(freq, spread * (2 * i / max(1, voices - 1) - 1) + rng.uniform(-1.5, 1.5))
            if vibrato:
                rate = rng.uniform(4.6, 5.6)
                f = f * 2 ** (vibrato * np.sin(2 * np.pi * rate * seconds(n) + rng.uniform(0, 6)) * np.minimum(1, seconds(n) / .6) / 1200)
            start = rng.random()
            out[:, side] += play_table(low, f, n, start) * (1 - env) + play_table(high, f, n, start) * env
    return out * env[:, None] / voices


class Band:
    """The instruments. ``n`` is how long a note is held, in samples."""
    def __init__(self, seed):
        self.rng = np.random.default_rng(seed)

    def pad(self, f, n, attack=1.2, release=1.6, bright=1800):
        n += int(release * SR)
        return ensemble(f, n, saw, 350, bright, envelope(n, attack, release), self.rng) * .5

    def strings(self, f, n, attack=.35, release=.5, bright=3000):
        n += int(release * SR)
        return ensemble(f, n, saw, 700, bright, envelope(n, attack, release), self.rng, spread=9, vibrato=9) * .5

    def choir(self, f, n, attack=.7, release=1.2):
        n += int(release * SR)
        return ensemble(f, n, voice, 1500, 9000, envelope(n, attack, release), self.rng, spread=11, voices=4, vibrato=16) * .5

    def horn(self, f, n, attack=.09, release=.3, bright=1700):
        n += int(release * SR)
        return ensemble(f, n, saw, 500, bright, envelope(n, attack, release, .75, .5), self.rng, spread=4, voices=2, vibrato=6) * .6

    def brass(self, f, n, bright=4200):
        return self.horn(f, n, .04, .16, bright)

    def spiccato(self, f, n, bright=4000):
        n = int(min(n, .3 * SR))
        return ensemble(f, n, saw, 800, bright, envelope(n, .006, .1, .25, .12), self.rng, spread=8, voices=3) * .7

    def flute(self, f, n, attack=.08):
        n += int(.25 * SR)
        t = seconds(n)
        f = f * 2 ** (14 * np.sin(2 * np.pi * 5.1 * t) * np.clip((t - .3) / .5, 0, 1) / 1200)
        wave = table(float(f[0]), lambda h, _: np.where(h == 1, 1, np.where(h == 2, .28, np.where(h == 3, .1, .02 / h))))
        return play_table(wave, f, n) * envelope(n, attack, .25, .85, .4) * .6

    def reed(self, f, n):
        n += int(.2 * SR)
        t = seconds(n)
        f = f * 2 ** ((-60 * np.exp(-t * 18) + 12 * np.sin(2 * np.pi * 5 * t) * np.clip((t - .35) / .4, 0, 1)) / 1200)     # Slides up into the note.
        return play_table(table(float(f[-1]), hollow, 1500), f, n) * envelope(n, .05, .2, .8, .4) * .55

    def pluck(self, f, n=None, bright=1.0, ring=1.6):
        n = int(min(4.0, ring * (3 if f < 200 else 2)) * SR)
        t, out = seconds(n), np.zeros(n)
        for h in range(1, max(2, min(22, int(15000 / f)))):
            out += np.sin(np.pi * h * .19) / h ** (1.5 - .4 * bright) * np.sin(2 * np.pi * f * h * (1 + .00004 * h * h) * t) * np.exp(-t * (1.7 + .55 * h) / ring * 1.6)
        return out * envelope(n, .002, .1) * .5

    def bell(self, f, n=None, ring=2.6):
        n = int(ring * 1.6 * SR)
        t = seconds(n)
        out = sum(gain * np.sin(2 * np.pi * f * ratio * t) * np.exp(-t * decay / ring)
                  for ratio, gain, decay in ((1, 1, 3.2), (2.0, .45, 4.5), (3.01, .28, 7), (4.17, .16, 11), (5.43, .1, 16), (8.2, .05, 28)) if f * ratio < 15000)
        return out * envelope(n, .003, .2) * .45

    def glass(self, f, n=None):
        n = int(1.1 * SR)
        t = seconds(n)
        return np.sin(2 * np.pi * f * t + 1.4 * np.exp(-t * 14) * np.sin(2 * np.pi * f * 4 * t)) * np.exp(-t * 5.5) * envelope(n, .003, .1) * .4

    def keys(self, f, n):
        n += int(.35 * SR)
        t = seconds(n)
        body = np.sin(2 * np.pi * f * t + 1.1 * np.exp(-t * 2.2) * np.sin(2 * np.pi * f * t))
        tine = .12 * np.sin(2 * np.pi * f * 14 * t) * np.exp(-t * 22) if f * 14 < 15000 else 0
        return (body * np.exp(-t * .9) + tine) * envelope(n, .004, .3) * (1 + .12 * np.sin(2 * np.pi * 4.6 * t)) * .45

    def bass(self, f, n, bright=420, attack=.012):
        n += int(.08 * SR)
        wave = table(f, saw, bright)
        body = play_table(wave, f, n) + .8 * np.sin(2 * np.pi * f * seconds(n))
        return np.tanh(body * 1.1) * envelope(n, attack, .08, .7, .35) * .55

    def drone(self, f, n):
        """Held for the whole piece, so whole cycles must fit into it."""
        f = round(f * n / SR) * SR / n
        t = seconds(n)
        slow = 2 * np.pi * t * SR / n
        return (np.sin(2 * np.pi * f * t) * (.8 + .2 * np.sin(3 * slow)) + .35 * np.sin(4 * np.pi * f * t + 1) * (.6 + .4 * np.sin(5 * slow + 2))
                + .15 * np.sin(6 * np.pi * f * t) * (.5 + .5 * np.sin(7 * slow))) * .5

    # Percussion ---------------------------------------------------------
    def noise(self, n, low, high):
        spectrum = np.fft.rfft(self.rng.standard_normal(n))
        f = np.fft.rfftfreq(n, 1 / SR)
        spectrum *= 1 / (1 + (low / np.maximum(f, 1)) ** 6) / (1 + (f / high) ** 6)
        out = np.fft.irfft(spectrum, n)
        return out / (np.abs(out).max() + 1e-9)

    def kick(self, deep=1.0):
        n = int(.45 * SR)
        t = seconds(n)
        phase = 2 * np.pi * np.cumsum(46 * deep + 130 * np.exp(-t * 38)) / SR
        return np.tanh(1.6 * np.sin(phase) * np.exp(-t * 8)) * envelope(n, .001, .1) + .12 * self.noise(n, 2000, 6000) * np.exp(-t * 220)

    def snare(self):
        n = int(.32 * SR)
        t = seconds(n)
        return (.6 * self.noise(n, 900, 8000) * np.exp(-t * 17) + .5 * np.sin(2 * np.pi * (185 + 60 * np.exp(-t * 40)) * t) * np.exp(-t * 24)) * envelope(n, .001, .05)

    def hat(self, long=False):
        n = int((.3 if long else .07) * SR)
        return self.noise(n, 7500, 15000) * np.exp(-seconds(n) * (13 if long else 60)) * envelope(n, .001, .02) * .5

    def shaker(self):
        n = int(.12 * SR)
        return self.noise(n, 4500, 11000) * envelope(n, .035, .08) * .4

    def tom(self, f):
        n = int(.6 * SR)
        t = seconds(n)
        phase = 2 * np.pi * np.cumsum(f * (1 + .6 * np.exp(-t * 22))) / SR
        return (np.sin(phase) * np.exp(-t * 7) + .15 * self.noise(n, 300, 3000) * np.exp(-t * 40)) * envelope(n, .001, .1)

    def taiko(self, f=62):
        n = int(1.4 * SR)
        t = seconds(n)
        phase = 2 * np.pi * np.cumsum(f * (1 + .5 * np.exp(-t * 26))) / SR
        return np.tanh(1.5 * np.sin(phase) * np.exp(-t * 4) + .4 * np.sin(phase * 1.59) * np.exp(-t * 9) + .3 * self.noise(n, 150, 2200) * np.exp(-t * 34)) * envelope(n, .001, .3)

    def crash(self):
        n = int(2.4 * SR)
        return self.noise(n, 3500, 14000) * np.exp(-seconds(n) * 2.6) * envelope(n, .002, .4) * .5

    def swell(self, n):
        """A breath of noise that grows into the next bar."""
        return self.noise(n, 700, 9000) * np.linspace(0, 1, n) ** 3 * envelope(n, .01, .04) * .4

    def clank(self, f=410):
        n = int(1.6 * SR)
        t = seconds(n)
        return sum(g * np.sin(2 * np.pi * f * r * t) * np.exp(-t * d) for r, g, d in
                   ((1, .5, 5), (1.48, .5, 7), (2.09, .4, 9), (2.86, .3, 12), (3.97, .3, 16), (5.31, .2, 22))) * envelope(n, .001, .2) * .4


# ----------------------------------------------------------------------
# A piece and its layers
# ----------------------------------------------------------------------
class Piece:
    def __init__(self, name, bpm, bars, layers=('',)):
        self.name, self.bpm, self.bars = name, bpm, bars
        self.n = round(bars * 4 * 60 / bpm * SR)
        self.band = Band(sum(map(ord, name)))
        self.dry = {layer: np.zeros((self.n, 2)) for layer in layers}
        self.wet = {layer: np.zeros((self.n, 2)) for layer in layers}
        self.layer = layers[0]

    def length(self, beats):
        return int(round(beats * 60 / self.bpm * SR))

    def put(self, bar, beat, sound, gain=1.0, pan=0.0, room=.25):
        """Add a sound at a bar (from 1) and a beat (from 0). Pan is -1 to 1, room the share sent to the reverb."""
        if sound.ndim == 1:
            sound = sound[:, None] * np.array([np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)]) * 1.2
        elif pan:
            sound = sound * np.array([min(1, 1 - pan), min(1, 1 + pan)])
        at = np.arange(len(sound)) + self.length((bar - 1) * 4 + beat)
        for start in range(0, len(sound), self.n):               # Longer than the loop: round again.
            part = slice(start, start + self.n)
            where = at[part] % self.n
            self.dry[self.layer][where] += sound[part] * gain * (1 - room * .5)
            self.wet[self.layer][where] += sound[part] * gain * room

    def tune(self, instrument, notes, gain=1.0, pan=0.0, room=.4, shift=0):
        """``notes``: text of bars split by |, each a row of NOTE:BEATS, with - for a rest."""
        for bar, text in enumerate(notes.split('|'), 1):
            beat = 0.0
            for word in text.split():
                note, _, length = word.partition(':')
                length = float(length or 1)
                if note != '-':
                    self.put(bar, beat, instrument(hertz(midi(note) + shift), self.length(length)), gain, pan, room)
                beat += length

    def echo(self, layer, beats, feedback, share):
        """A repeating echo that crosses from side to side."""
        source, total = self.dry[layer].copy(), np.zeros((self.n, 2))
        for i in range(1, 7):
            source = np.roll(source, self.length(beats), axis=0)[:, ::-1] * (feedback if i > 1 else 1)
            total += source
        self.dry[layer] += total * share
        self.wet[layer] += total * share * .3

    def reverb(self, length, amount, tone=5000):
        """Every layer in the same room, by convolution with a decaying noise. Circular, like the loop."""
        rng, n = np.random.default_rng(9), min(self.n, int(length * 1.3 * SR))
        t = seconds(n)
        room = np.zeros((self.n, 2))
        for side in (0, 1):
            noise = rng.standard_normal(n)
            spectrum, f = np.fft.rfft(noise), np.fft.rfftfreq(n, 1 / SR)
            dull = np.fft.irfft(spectrum / (1 + (f / (tone * .3)) ** 2) / (1 + (150 / np.maximum(f, 1)) ** 2), n)
            clear = np.fft.irfft(spectrum / (1 + (f / tone) ** 2) / (1 + (150 / np.maximum(f, 1)) ** 2), n)
            fade = np.exp(-t * 2.2 / length)
            tail = (clear * fade + dull * (1 - fade)) * np.exp(-6.9 * t / length)
            tail[:int(.018 * SR)] = 0
            room[:n, side] = tail / np.sqrt((tail ** 2).sum())
        spectrum = np.fft.rfft(room, axis=0)
        for layer in self.dry:
            self.dry[layer] += np.fft.irfft(np.fft.rfft(self.wet[layer], axis=0) * spectrum, self.n, axis=0) * amount

    def tone(self, busy):
        """Lift what is dull and hold back what booms, alike in every layer, until the whole piece is balanced like BANDS."""
        f = np.fft.rfftfreq(self.n, 1 / SR)
        spectra = {layer: np.fft.rfft(data, axis=0) for layer, data in self.dry.items()}
        power = (np.abs(sum(spectra.values())) ** 2).sum(axis=1)
        gain = np.zeros(len(BANDS))
        curve = np.ones(len(f))
        for _ in range(6):
            now = power * curve ** 2
            share = np.array([10 * np.log10(now[(f >= a) & (f < b)].sum() / now.sum() + 1e-9) for a, b in zip(EDGES, EDGES[1:])])
            gain = np.clip(gain + .7 * (np.array([row[2 if busy else 1] for row in BANDS]) - share), -9, 10)
            curve = 10 ** (np.interp(np.log(np.maximum(f, 1)), np.log([row[0] for row in BANDS]), gain) / 20)
        curve[f < 28] *= (f[f < 28] / 28) ** 2
        for layer, spectrum in spectra.items():
            self.dry[layer] = np.fft.irfft(spectrum * curve[:, None], self.n, axis=0)
        print(f'{self.name:24} tone ' + ' '.join(f'{g:+.0f}' for g in gain) + ' dB')

    def finish(self, folder, quality):
        """Even out the loudness, then write each layer as a folder of short files."""
        layers = {name: data - data.mean(axis=0) for name, data in self.dry.items()}
        if self.name in FIGHTS:
            total = np.zeros((self.n, 2))
            for (name, data), target in zip(layers.items(), FIGHTS[self.name]):
                low, high = -40.0, 40.0
                while high - low > .1:
                    middle = (low + high) / 2
                    low, high = (middle, high) if loudness(total + data * 10 ** (middle / 20)) < target else (low, middle)
                layers[name] = data * 10 ** (low / 20)
                total += layers[name]
        else:
            total = sum(layers.values())
            gain = 10 ** ((CALM - loudness(total)) / 20)
            layers = {name: data * gain for name, data in layers.items()}
            total *= gain
        peak = np.abs(total).max()
        for name, data in layers.items():
            data = np.where(np.abs(data) > .6, np.sign(data) * (.6 + .38 * np.tanh((np.abs(data) - .6) / .38)), data)      # Rounds off peaks only.
            place = folder / (self.name + (f'_{name}' if name else ''))
            place.mkdir(parents=True, exist_ok=True)
            for old in place.glob('*.ogg'):
                old.unlink()
            count = max(1, round(self.n / PART))
            for i in range(count):
                part = data[np.arange(self.n * i // count, self.n * (i + 1) // count + OVERLAP) % self.n]
                subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-', '-c:a', 'libvorbis', '-q:a', str(quality),
                                '-map_metadata', '-1', '-fflags', '+bitexact', '-flags:a', '+bitexact', str(place / f'{i + 1:02}.ogg')],
                               input=part.astype('<f4').tobytes(), check=True)
            size = sum(path.stat().st_size for path in place.glob('*.ogg'))
            print(f'{place.name:24} {self.n / SR:5.1f} s  {size // 1024:4} KB  level {20 * np.log10(np.sqrt((data ** 2).mean())):6.1f} dB')
        print(f'{"":24} peak of all layers {peak:.2f}')


def loudness(data):
    """Integrated loudness in LUFS, as ffmpeg measures it."""
    done = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-', '-af', 'ebur128', '-f', 'null', '-'],
                          input=(data * .1).astype('<f4').tobytes(), capture_output=True, check=True)
    return float(re.findall(r'I:\s+(-?[\d.]+) LUFS', done.stderr.decode())[-1]) + 20


# ----------------------------------------------------------------------
# The pieces
# ----------------------------------------------------------------------
def carpet(p, chords, low, high, instrument, gain, beats=4, room=.45, count=4):
    """Held chords, one for each word."""
    for i, notes in enumerate(voicings(chords, low, high, count)):
        for j, note in enumerate(notes):
            p.put(1 + i * beats // 4, i * beats % 4, instrument(hertz(note), p.length(beats)), gain, (j / (count - 1) - .5) * .7, room)


def ripple(p, chords, low, high, pattern, step, instrument, gain, beats=4, room=.4, accents=(1,), wide=.7, bars=None):
    """Broken chords: ``pattern`` holds places in the chord, or None for a rest. It runs on across the bar lines."""
    place = 0
    for i, notes in enumerate(voicings(chords, low, high, max(k for k in pattern if k is not None) + 1)):
        for k in range(round(beats / step)):
            index, at = pattern[place % len(pattern)], i * beats + k * step
            place += 1
            if index is None or bars and int(at // 4) + 1 not in bars:
                continue
            level = accents[(place - 1) % len(accents)] * p.band.rng.uniform(.88, 1.1)
            at = max(0, at + p.band.rng.normal(0, .006) * p.bpm / 60)          # Nobody plays like a clock.
            p.put(1 + int(at // 4), at % 4, instrument(hertz(notes[index]), p.length(step)), gain * level, wide * np.sin(place * 2.4), room)


def walk(p, chords, low, rhythm, instrument, gain, beats=4, room=.05, bars=None):
    """The bass: ``rhythm`` holds (beat, length, steps above the root)."""
    for i, root in enumerate(bass_notes(chords, low)):
        for beat, length, up in rhythm:
            at = i * beats + beat
            if bars is None or int(at // 4) + 1 in bars:
                p.put(1 + int(at // 4), at % 4, instrument(hertz(root + up), p.length(length)), gain, 0, room)


def beat(p, bars, pattern, sound, gain, room=.12, pan=0.0):
    """Drums. ``pattern`` is one bar in equal steps: x loud, o soft, . silent."""
    text = pattern.replace(' ', '')
    for bar in bars:
        for i, mark in enumerate(text):
            if mark != '.':
                p.put(bar, i * 4 / len(text), sound(), gain * (1 if mark == 'x' else .5) * p.band.rng.uniform(.9, 1.05), pan, room)


def title():
    """The whole tune, at rest: harp, strings and a flute."""
    p = Piece('title', 72, 16)
    b = p.band
    chords = 'Dadd9 A/C# Bm7 Gmaj7 D/F# Gadd9 Em7 Asus4 Bb C D Dsus2 Gm6 D/A Em7 A7'.split()
    carpet(p, chords, 50, 69, lambda f, n: b.pad(f, n, bright=1500), .32)
    carpet(p, chords, 62, 78, lambda f, n: b.strings(f, n, .9, 1.0, 2400), .12, count=3)
    walk(p, chords, 33, ((0, 3.98, 0),), lambda f, n: b.bass(f, n, 260, .06), .5)
    ripple(p, chords, 57, 81, (0, 2, 1, 3, 2, 4, 3, 1), .5, lambda f, n: b.pluck(f, ring=1.8), .34, accents=(1, .6, .75, .6))
    p.tune(b.flute, 'A4:1 D5:1 E5:2 | A5:2 F#5:1 E5:1 | D5:3 C#5:1 | B4:4 | A4:1 D5:1 E5:2 | B5:2 A5:1 G5:1 | F#5:1 G5:1 B5:2 | A5:4 '
                    '| D5:1 F5:1 G5:2 | C6:2 G5:1 E5:1 | F#5:4 | -:4 | Bb5:2 A5:1 G5:1 | A5:2 F#5:2 | E5:2 G5:1 F#5:1 | E5:3 -:1', .30, .08, .5)
    p.tune(lambda f, n: b.horn(f, n, .2, .6, 1200), '-:4 | -:4 | -:4 | -:4 | -:4 | -:4 | -:4 | -:4 | Bb3:4 | C4:4 | D4:4 | A3:4 | G3:4 | A3:4 | -:4 | -:4', .28, -.25, .5)
    p.put(8, 0, b.swell(p.length(4)), .10)
    p.reverb(3.6, .9)
    p.tone(busy=False)
    return p


def union():
    """Frontier Union: horns and strings, steady and proud."""
    p = Piece('union', 66, 16, ('bed', 'tune'))
    b = p.band
    chords = 'Cadd9 F/C Am7 G F C/E Dm7 Gsus4 Ab Bb C Csus2 Fm6 C/G Dm7 G'.split()
    carpet(p, chords, 48, 67, lambda f, n: b.strings(f, n, .8, 1.1, 1700), .26)
    carpet(p, chords, 60, 76, lambda f, n: b.pad(f, n, 1.5, 1.8, 2200), .12, count=3)
    walk(p, chords, 36, ((0, 2.8, 0), (3, .9, 0)), lambda f, n: b.bass(f, n, 240, .05), .42)
    beat(p, range(1, 17), 'o...x...', lambda: b.tom(52), .20, .5)
    ripple(p, chords, 60, 79, (0, 1, 2, 3), 1, lambda f, n: b.pluck(f, ring=1.4), .20, bars=(3, 4, 7, 8, 11, 12, 15, 16))
    p.layer = 'tune'
    p.tune(lambda f, n: b.horn(f, n, .10, .4), 'G3:1 C4:1 D4:2 | A4:2 G4:1 F4:1 | E4:3 D4:1 | D4:4 | A3:1 C4:1 F4:2 | G4:2 E4:2 | F4:1 E4:1 D4:2 | C4:2 D4:2 '
                                                   '| Eb4:2 C4:2 | F4:2 D4:2 | G4:4 | -:4 | Ab4:2 G4:1 F4:1 | E4:2 G4:2 | F4:2 A4:2 | G4:3 -:1', .46, -.1, .5)
    p.tune(b.flute, '-:4 | -:4 | -:4 | -:4 | -:4 | -:4 | -:4 | -:4 | -:4 | -:4 | G4:1 C5:1 D5:2 | G5:2 E5:1 D5:1 | C5:4 | -:4 | -:4 | -:4', .26, .3, .6)
    p.reverb(3.2, .9)
    p.tone(busy=False)
    return p


def helix():
    """Helix Research: glass, long echoes and a pattern of three over four."""
    p = Piece('helix', 76, 16, ('bed', 'tune'))
    b = p.band
    chords = 'Emaj9 F#/E C#m9 Amaj9 Emaj9 G#m7 Bsus2 F#sus4'.split()
    carpet(p, chords, 52, 71, lambda f, n: b.pad(f, n, 2.2, 2.6, 2600), .26, beats=8)
    carpet(p, chords, 64, 80, lambda f, n: b.choir(f, n, 2.0, 2.4), .07, beats=8, count=3)
    walk(p, chords, 28, ((0, 7.5, 0),), lambda f, n: b.bass(f, n, 260, .4), .28, beats=8)
    ripple(p, chords, 64, 88, (0, 2, 4, 1, 3, 5), .5, b.glass, .20, beats=8, accents=(1, .55, .7), room=.35)
    p.echo('bed', .75, .55, .10)
    p.layer = 'tune'
    p.tune(b.bell, 'B4:1 E5:1 F#5:2 | B5:3 G#5:1 | F#5:4 | -:4 | -:2 C#5:1 E5:1 | G#5:2 F#5:2 | E5:4 | -:4 | B4:1 E5:1 F#5:2 | B5:3 C#6:1 | D#6:2 B5:2 | -:4 '
                   '| F#5:2 D#5:1 C#5:1 | B4:4 | -:4 | -:4', .60, .15, .6)
    ripple(p, chords, 76, 95, (None, 2, None, None, 1, None, 0, None, None, None, 2), .5, b.glass, .10, beats=8, room=.6, wide=.9)
    p.echo('tune', 1.5, .5, .28)
    p.reverb(4.4, 1.0, 7000)
    p.tone(busy=False)
    return p


def belt():
    """Belt Cooperative: plucked strings, a reed and far-off metal."""
    p = Piece('belt', 62, 16, ('bed', 'tune'))
    b = p.band
    chords = 'Am7 Am7 D D Am7 C G G Fmaj7 C G Am7 Dm7 Fmaj7 G Am7'.split()
    carpet(p, chords, 45, 64, lambda f, n: b.pad(f, n, 1.4, 1.6, 900), .28)
    walk(p, chords, 33, ((0, 2.4, 0), (2.5, 1.2, 7)), lambda f, n: b.bass(f, n, 420), .34)
    ripple(p, chords, 52, 74, (0, 2, 1, 3, 2, 1, 4, 2), .5, lambda f, n: b.pluck(f, bright=1.4, ring=1.2), .40, accents=(1, .6, .8, .55), wide=.35, room=.2)
    beat(p, range(1, 17), '..o...x.', lambda: b.shaker(), .22, .2, .3)
    beat(p, range(2, 17, 4), '......x.', lambda: b.clank(233), .12, .9, -.6)
    beat(p, range(4, 17, 4), '...x....', lambda: b.clank(311), .09, .9, .6)
    p.layer = 'tune'
    p.tune(b.reed, 'E4:1 A4:1 B4:2 | E5:2 C5:1 B4:1 | A4:4 | -:4 | E4:1 G4:1 A4:2 | G4:2 E4:2 | D4:1 E4:1 G4:2 | -:4 | A4:2 C5:1 B4:1 | G4:3 E4:1 | D4:2 B3:2 | A3:3 -:1 '
                   '| F4:1 A4:1 C5:2 | A4:2 E4:2 | D4:1 E4:1 G4:1 B4:1 | A4:4', .40, .1, .45)
    p.echo('tune', 1.5, .4, .16)
    p.reverb(2.6, .8, 4000)
    p.tone(busy=False)
    return p


def ashfall():
    """The Ashfall: a low drone, voices, and pieces of the tune."""
    p = Piece('ashfall', 50, 12, ('bed', 'tune'))
    b = p.band
    chords = 'Dm Ebmaj7/D Dm Gm/D Bbmaj7/D A'.split()
    p.put(1, 0, b.drone(hertz('D2'), p.n), .34, 0, .1)
    p.put(1, 0, b.drone(hertz('A1'), p.n), .16, 0, .1)
    carpet(p, chords, 50, 67, lambda f, n: b.choir(f, n, 2.4, 2.8), .22, beats=8, count=3)
    carpet(p, chords, 38, 57, lambda f, n: b.pad(f, n, 3.0, 3.0, 700), .30, beats=8, count=3)
    for bar, at in ((1, 0), (3, 2), (5, 0), (7, 3), (9, 0), (11, 0), (11, 3)):
        p.put(bar, at, b.taiko(44), .34, 0, .8)
    for i in range(70):                                      # Embers.
        p.put(1, b.rng.uniform(0, 48), b.noise(int(.02 * SR), 2500, 9000) * np.exp(-seconds(int(.02 * SR)) * 300), b.rng.uniform(.03, .10), b.rng.uniform(-.9, .9), .6)
    p.put(6, 0, b.swell(p.length(4)), .10, 0, .6)
    p.put(12, 0, b.swell(p.length(4)), .14, 0, .6)
    p.layer = 'tune'
    p.tune(lambda f, n: b.strings(f, n, .5, 1.2, 1900), 'A3:2 D4:2 | F4:3 D4:1 | G4:3 F4:1 | Eb4:2 D4:2 | -:4 | D4:1 F4:1 A4:2 | Bb4:3 A4:1 | G4:4 | -:4 | D4:2 F4:2 | E4:3 D4:1 | C#4:4',
           .42, -.15, .6)
    p.tune(b.bell, '-:4 | -:4 | -:4 | -:2 G5:2 | -:4 | -:4 | -:4 | -:4 | F5:2 D5:2 | -:4 | -:4 | -:4', .10, .4, .9)
    p.reverb(5.5, 1.1, 3500)
    p.tone(busy=False)
    return p


def groove(p, soft=1.0):
    b, bars = p.band, range(1, p.bars + 1)
    beat(p, bars, 'x.......o.o.....', lambda: b.kick(.9), .30 * soft, .05)
    beat(p, bars, '....o.......o...', lambda: b.noise(int(.14 * SR), 1800, 7000) * np.exp(-seconds(int(.14 * SR)) * 26), .11 * soft, .3)
    beat(p, bars, 'o.o.x.o.o.o.x.o.', b.shaker, .13 * soft, .1, .35)


def station_union():
    """A Union station: electric piano and a calm beat."""
    p = Piece('station_union', 84, 16)
    b = p.band
    chords = 'Cmaj9 Am7 Fmaj7 Gsus4 Cmaj9 Em7 Fmaj7 G Am7 Em7 Fmaj7 C/E Dm7 G Cmaj9 G'.split()
    carpet(p, chords, 52, 70, lambda f, n: b.pad(f, n, .9, 1.2, 1100), .16)
    for i, notes in enumerate(voicings(chords, 55, 74)):
        for at, long, level in ((0, 1.4, 1), (1.5, .9, .6), (2.5, 1.3, .75)):
            for j, note in enumerate(notes):
                p.put(i + 1, at, b.keys(hertz(note), p.length(long)), .16 * level, (j - 1.5) * .25, .25)
    walk(p, chords, 36, ((0, 1.4, 0), (1.5, .4, 0), (2.5, 1.3, 7)), lambda f, n: b.bass(f, n, 450), .32)
    groove(p)
    p.tune(b.flute, '-:4 | -:4 | -:4 | -:4 | G4:1 C5:1 D5:2 | G5:2 E5:1 D5:1 | C5:4 | -:4 | -:4 | -:4 | A4:1 C5:1 E5:2 | G5:2 E5:2 | F5:1 E5:1 D5:2 | B4:2 D5:2 | C5:4 | -:4', .20, .2, .5)
    p.reverb(2.2, .7)
    p.tone(busy=True)
    return p


def station_helix():
    """A Helix station: soft pulses and bells."""
    p = Piece('station_helix', 88, 16)
    b = p.band
    chords = 'Emaj9 C#m7 Amaj7 B6 Emaj9 G#m7 Amaj7 Bsus4 C#m7 G#m7 Amaj7 E/G# F#m7 B6 Emaj9 B'.split()
    carpet(p, chords, 52, 71, lambda f, n: b.pad(f, n, .8, 1.3, 1700), .20)
    ripple(p, chords, 64, 86, (0, 3, 1, 4, 2, 3), .5, b.glass, .17, accents=(1, .5, .7, .5), room=.3)
    walk(p, chords, 28, ((0, 1.9, 0), (2, .9, 12), (3, .9, 7)), lambda f, n: b.bass(f, n, 380), .32)
    groove(p, .8)
    p.tune(b.bell, 'B4:1 E5:1 F#5:2 | -:4 | -:4 | B5:2 F#5:2 | G#5:4 | -:4 | -:4 | -:4 | E5:1 G#5:1 B5:2 | -:4 | C#6:2 B5:2 | G#5:4 | A5:1 G#5:1 E5:2 | F#5:4 | E5:4 | -:4', .20, -.2, .6)
    p.echo('', .75, .4, .07)
    p.reverb(2.8, .7, 7000)
    p.tone(busy=True)
    return p


def station_belt():
    """A Belt station: guitar, brushes and a tune to hum over a drink."""
    p = Piece('station_belt', 80, 16)
    b = p.band
    chords = 'Am7 D7 G Cmaj7 Fmaj7 C E7 Am7 Am7 D7 G Em7 Fmaj7 G C E7'.split()
    carpet(p, chords, 48, 66, lambda f, n: b.pad(f, n, .8, 1.0, 800), .15)
    ripple(p, chords, 52, 74, (0, 2, 3, 1, 4, 2, 3, 2), .5, lambda f, n: b.pluck(f, bright=1.3, ring=1.0), .36, accents=(1, .55, .8, .6), wide=.3, room=.18)
    walk(p, chords, 33, ((0, 1.4, 0), (2, 1.4, 7)), lambda f, n: b.bass(f, n, 500), .32)
    groove(p, .9)
    p.tune(b.reed, 'E4:1 A4:1 B4:2 | A4:2 F#4:2 | G4:4 | -:4 | -:4 | E4:1 G4:1 C5:2 | B4:2 G#4:2 | A4:4 | C5:1 B4:1 A4:2 | F#4:2 A4:2 | B4:4 | -:4 | A4:1 G4:1 F4:2 | D4:2 G4:2 | E4:4 | -:4',
           .24, .15, .4)
    p.reverb(1.8, .6, 4500)
    p.tone(busy=True)
    return p


COMBAT = 'Dm Dm Bb C Dm Dm Gm A Bb C Dm Dm Bb C F A Dm Dm Eb Eb Dm Dm Gm A'.split()


def combat():
    """A fight in three layers: hunted, fighting, and with your back to the wall."""
    p = Piece('combat', 132, 24, ('1', '2', '3'))
    b, bars = p.band, range(1, 25)
    carpet(p, COMBAT, 45, 62, lambda f, n: b.pad(f, n, .3, .6, 1300), .20, count=3)
    walk(p, COMBAT, 38, tuple((i * .5, .42, 12 if i in (3, 6) else 0) for i in range(8)), lambda f, n: b.bass(f, n, 1000), .36)
    beat(p, bars, 'x.......x.......', b.kick, .34, .05)
    beat(p, bars, 'o.x.o.x.o.x.o.x.', b.hat, .16, .05, .25)
    ripple(p, COMBAT, 62, 81, (0, None, 1, None, None, 2, None, None), .5, lambda f, n: b.pluck(f, bright=1.2, ring=.7), .16, room=.4)
    p.layer = '2'
    beat(p, bars, 'x..o..x.x.o...o.', b.kick, .58, .04)
    beat(p, bars, '....x.......x...', b.snare, .60, .25)
    beat(p, bars, 'xoooxoooxoooxooo', b.hat, .17, .04, -.3)
    beat(p, (4, 12, 20), '........x.x.xxxx', lambda: b.tom(110), .34, .3, -.3)
    beat(p, (8, 16, 24), '....x.x.x.xxxxxx', lambda: b.tom(86), .40, .3, .3)
    ripple(p, COMBAT, 50, 69, (0, 0, 2, 0, 3, 0, 2, 1), .5, b.spiccato, .42, accents=(1, .6, .8, .6), wide=.3, room=.25)
    ripple(p, COMBAT, 62, 81, (3, 1, 2, 1), .25, b.spiccato, .16, accents=(1, .5, .7, .5), wide=.5, room=.3, bars=range(9, 17))
    p.layer = '3'
    p.tune(b.brass, 'A3:1 D4:1 E4:2 | A4:3 F4:1 | D4:2 F4:2 | E4:4 | A3:1 D4:1 E4:2 | A4:3 F4:1 | G4:2 Bb4:2 | A4:4 | D4:2 F4:2 | G4:2 E4:2 | F4:1 E4:1 D4:2 | A4:4 '
                    '| Bb4:2 A4:1 F4:1 | G4:2 E4:2 | A4:2 C5:2 | C#5:4 | D5:4 | A4:2 F4:2 | G4:4 | Bb4:2 G4:2 | A4:1 D5:1 E5:2 | F5:2 D5:2 | Bb4:2 G4:2 | A4:3 -:1', .34, -.1, .35)
    p.tune(b.brass, ' | '.join(f'{note}:4' for note in 'D3 D3 Bb2 C3 D3 D3 G2 A2 Bb2 C3 D3 D3 Bb2 C3 F3 A2 D3 D3 Eb3 Eb3 D3 D3 G2 A2'.split()), .30, .2, .3)
    carpet(p, COMBAT, 57, 74, lambda f, n: b.choir(f, n, .15, .4), .13, count=3)
    ripple(p, COMBAT, 74, 93, (0, 1, 2, 3, 2, 1), .25, b.glass, .10, accents=(1, .6, .8), wide=.6, room=.3)
    beat(p, (1, 9, 17), 'x...', b.crash, .34, .3)
    beat(p, bars, 'x.....x...x.....', lambda: b.taiko(56), .32, .3)
    p.put(8, 0, b.swell(p.length(4)), .20)
    p.put(24, 0, b.swell(p.length(4)), .26)
    p.reverb(1.7, .7, 6000)
    p.tone(busy=True)
    return p


BOSS = 'Em Em F Em Em C F B Am Em F Em C Am F B'.split()


def boss():
    """A warlord. The second layer joins when it is badly damaged."""
    p = Piece('boss', 100, 16, ('1', '2'))
    b, bars = p.band, range(1, 17)
    walk(p, BOSS, 28, ((0, 1.4, 0), (1.5, .4, 0), (2, .9, 0), (3, .4, 0), (3.5, .4, 1)), lambda f, n: b.bass(f, n, 900), .32)
    beat(p, bars, 'x..x..x...x.x...', lambda: b.taiko(58), .50, .25)
    beat(p, bars, '....x.......x...', lambda: b.tom(74), .34, .4)
    beat(p, range(4, 17, 4), '........x.xxx.xx', lambda: b.tom(98), .36, .35, .3)
    ripple(p, BOSS, 52, 69, (0, 0, 1, 0, 2, 0, 1, 0), .25, b.spiccato, .34, accents=(1, .5, .7, .5), wide=.35, room=.25)
    carpet(p, BOSS, 52, 69, lambda f, n: b.choir(f, n, .25, .5), .24, count=3)
    p.tune(b.brass, 'E2:3 F2:1 | E2:4 | F2:4 | E2:3 D2:1 | E2:4 | C3:4 | F2:4 | B2:4 | A2:3 B2:1 | E2:4 | F2:4 | E2:4 | C3:4 | A2:4 | F2:4 | B2:3 D3:1', .46, 0, .3)
    beat(p, (1, 9), 'x...', b.crash, .26, .4)
    p.layer = '2'
    beat(p, bars, 'x.x...x.x.x...x.', b.kick, .50, .04)
    beat(p, bars, '....x.......x..o', b.snare, .62, .25)
    beat(p, bars, 'xoxoxoxoxoxoxoxo', b.hat, .18, .05, -.3)
    p.tune(b.brass, 'B3:1 E4:1 F4:2 | B4:3 G4:1 | A4:2 F4:2 | E4:4 | B3:1 E4:1 G4:2 | C5:3 B4:1 | A4:2 C5:2 | B4:2 D#4:2 | C5:2 B4:1 A4:1 | G4:2 E4:2 | F4:1 A4:1 C5:2 | B4:4 '
                    '| E5:2 D5:1 C5:1 | C5:2 A4:2 | F4:2 A4:2 | B4:2 D#5:2', .38, -.1, .4)
    ripple(p, BOSS, 71, 90, (3, 2, 1, 0, 1, 2), .25, b.spiccato, .15, accents=(1, .6, .8), wide=.6, room=.35)
    beat(p, (1, 5, 9, 13), 'x...', b.crash, .28, .35)
    p.put(16, 0, b.swell(p.length(4)), .24)
    p.reverb(2.4, .8, 5000)
    p.tone(busy=True)
    return p


PIECES = (title, union, helix, belt, ashfall, station_union, station_helix, station_belt, combat, boss)


def main():
    parser = argparse.ArgumentParser(description='Render the music.')
    parser.add_argument('names', nargs='*', metavar='NAME', help='only these: ' + ', '.join(piece.__name__ for piece in PIECES))
    parser.add_argument('--out', type=Path, default=OUT)
    parser.add_argument('--quality', type=float, default=2.0, help='Vorbis quality')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for piece in PIECES:
        if not args.names or piece.__name__ in args.names:
            piece().finish(args.out, args.quality)


if __name__ == '__main__':
    main()
