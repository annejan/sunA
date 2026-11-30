#!/usr/bin/env python3
"""Jos, Ruim Je Step Op (MOD mix): a Dutch children's carnival song with cartoon violence as a ProTracker module,
140 BPM, D major (with the carnival's C), 4 channels, within the Boozedrome MOD limits (30 November).

jos_mod.py   writes out/jos_mod.mod and .mp3
             (first the stems: stems/jos_vox.wav and stems/jos_sa3/, not in git; see below)

The song: Jos leaves his kick scooter in the hall. Elger comes home with a cake and flies through the hall; grandma
steps on it and rolls round the corner onto the neighbour's roof; Elger has moved it five times already, and five
times it stands in the same place; at night Jos trips over it himself. "Oké, ik ruim hem wel op!"

The vocals: ACE-Step (code/gag.py "Jos ruim je step op", seed 1, the 4B LM and SFT, CFG 7, shift 3, 140 BPM; style
in STYLE), its voice split off with Mel-Band RoFormer (code/sep.py), at 6 593 Hz (G#1: an Amiga phone line, so the
whole story fits under 500 kB). Whisper heard every word of the take. The band is ours, made here, on ACE-Step's
chords (measured on its band and voice, averaged over the three verses, the three choruses, the two bridges):
  channel 1: stomping drums (kick on 1 and 3, a snare on 2 and 4, hats on the offbeats)
  channel 2: the vocals
  channel 3: a musette accordion's "pa" on 2 and 4 (three reeds a note, the wet beating), and the slapstick
             (Stable Audio 3 Small-SFX: scooter wheels, crash, splat, slide whistle, boing, bonk, party horn)
  channel 4: the tuba's "oom" on 1 and 3: the root, then the fifth
"""
import os
import wave
from fractions import Fraction

import numpy as np
from scipy import signal

import mod
from mod import C3_RATE, PAL

HERE = os.path.dirname(os.path.abspath(__file__))
STEMS = os.path.join(HERE, "stems")
SA3 = os.path.join(STEMS, "jos_sa3")
BPM = 140
BAR = 240 / BPM
OFF = 1.2857           # ACE-Step's bar 0 (the first verse starts on bar 2): its kick on 1 and 3, measured at 140.0
STYLE = ("Dutch carnival party song for kids, oompah brass, accordion, bouncy tuba bass, stomping drums, one "
         "cheerful Dutch male singer, clear vocals, sing-along chorus, funny")
VOX_RATE, VOX_NOTE = PAL / 538, "G#1"
SFX_RATE, SFX_NOTE = PAL / 538, "G#1"

# ACE-Step's chords, a half bar each (two per bar)
VERSE = ["G", "D", "Em", "Bm", "C", "Bm", "A", "D", "D", "D", "D", "D", "G", "Bm", "F#m", "D"]
CHORUS = ["Bm", "D", "D", "D", "D", "D", "G", "Bm", "G", "G", "C", "C", "G", "G", "A", "D"]
BRIDGE = ["Em", "C", "D", "G", "D", "A", "Bm", "D"]
VOICING = {"D": [62, 66, 69], "G": [62, 67, 71], "A": [61, 64, 69], "Bm": [62, 66, 71], "Em": [64, 67, 71],
           "C": [60, 64, 67], "F#m": [61, 66, 69]}
ROOT = {"D": 38, "G": 31, "A": 33, "Bm": 35, "Em": 40, "C": 36, "F#m": 30}


def read(path):
    with wave.open(path) as w:
        sr, ch = w.getframerate(), w.getnchannels()
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float).reshape(-1, ch).mean(1)
    return x / 32768, sr


def at(x, sr, rate):
    fr = Fraction(rate / sr).limit_denominator(2000)
    return signal.resample_poly(x, fr.numerator, fr.denominator)


def fade(x, a, b, rate):
    x = x.copy()
    na, nb = max(1, int(a * rate)), max(1, int(b * rate))
    x[:na] *= np.linspace(0, 1, na)
    x[-nb:] *= np.linspace(1, 0, nb)
    return x


# ---------------------------------------------------------------- the band's sounds
R = C3_RATE


TUBA_RATE = PAL / 428                     # the tuba has nothing above 1.5 kHz: C-2's rate, C2 on C-2


def tuba(seconds=.45, base=36):
    """A tuba note at C-2 (C2): harmonics falling 1/n^1.4, a soft 25 ms attack."""
    R = TUBA_RATE
    t = np.arange(int(seconds * R)) / R
    ph = 2 * np.pi * 440 * 2 ** ((base - 69) / 12) * t
    y = sum(np.sin(n * ph) / n ** 1.4 * (1 if n < 6 else .5) for n in range(1, 10))
    env = np.minimum(1, t / .025) * np.exp(-t / .45)
    return fade(np.tanh(1.6 * y * env / np.abs(y).max()), .001, .04, R)


def accordion(notes, seconds=.24, rate=PAL / 428):
    """A musette chord: three reeds a note (dry, +12 and -12 cents), a narrow pulse each, a short "pa"."""
    hi = 44100                             # made at 44.1 kHz, then brought down (no aliased pulse)
    t = np.arange(int(seconds * hi)) / hi
    y = np.zeros(len(t))
    for n in notes:
        for c in (0, 12, -12):
            ph = (t * 440 * 2 ** ((n - 69) / 12 + c / 1200)) % 1
            y += np.where(ph < .3, 1.0, -.43)
    y = signal.sosfilt(signal.butter(2, [250, 4500], "band", fs=hi, output="sos"), y)
    return fade(at(y * np.minimum(1, t / .008) * np.exp(-t / .2), hi, rate), .001, .03, rate)


def snare(seconds=.15, seed=3):
    t = np.arange(int(seconds * R)) / R
    n = signal.sosfilt(signal.butter(2, [900, 7000], "band", fs=R, output="sos"),
                       np.random.default_rng(seed).standard_normal(len(t)))
    return (n * np.exp(-t / .05) + .8 * np.sin(2 * np.pi * 190 * t) * np.exp(-t / .03)) * np.minimum(1, t / .001)


def hat(seconds=.05, seed=5):
    t = np.arange(int(seconds * R)) / R
    n = signal.sosfilt(signal.butter(2, 6000, "high", fs=R, output="sos"),
                       np.random.default_rng(seed).standard_normal(len(t)))
    return n * np.exp(-t / .012)


m = mod.Module("jos ruim je step op")
KICK = m.sample(mod.gabber_kick(seconds=.2, drive=1.6), volume=46, name="kick")
SNARE = m.sample(mod.int8(snare()), volume=34, name="snare")
HAT = m.sample(mod.int8(hat()), volume=20, name="hat")
TUBA = m.sample(mod.int8(tuba()), volume=28, name="tuba")
ACC = {c: m.sample(mod.int8(accordion(v)), volume=50, name=f"musette {c}") for c, v in VOICING.items()}


def sfx(name, seconds, vol=48, start=0.0):
    x, sr = read(os.path.join(SA3, name + ".wav"))
    y = at(x[int(start * sr):int((start + seconds) * sr)], sr, SFX_RATE)
    return m.sample(mod.int8(fade(y, .002, .08, SFX_RATE)), volume=vol, name="sa3 " + name)


WHEELS = sfx("wheels", 1.0)
CRASH = sfx("crash", 1.0, vol=52)
SPLAT = sfx("splat", .6)
SLIDE = sfx("slide", 1.1)
BOING = sfx("boing", .6)
BONK = sfx("bonk", .5, vol=52)
TOETER = sfx("toeter", .6)


# ---------------------------------------------------------------- the vocals: ACE-Step's bars, a beat of pickup
_x, _sr = read(os.path.join(STEMS, "jos_vox.wav"))
_x = signal.sosfilt(signal.butter(2, 120, "high", fs=_sr, output="sos"), _x)
_env = np.sqrt(signal.sosfilt(signal.butter(1, 12, fs=_sr, output="sos"), _x ** 2) + 1e-12)
_thr = .12 * _env.max()
_x = _x * np.where(_env > _thr, (_env / _thr) ** (1 / 5 - 1), 1.0)      # 5:1: the words even, over a stomping band
_x = np.tanh(2.5 * _x / np.abs(_x).max())                                # and saturated: loud as a carnival PA
_v = at(_x, _sr, VOX_RATE)
_cuts = []


SIX = BAR / 16
_lvl = np.sqrt(signal.sosfilt(signal.butter(1, 20, fs=VOX_RATE, output="sos"), _v ** 2))
LEAD = {}                                  # the rows a take starts before its bar


def take(bar, bars):
    """ACE-Step's bars [bar, bar + bars), cut at the quietest point around each end (between the lines: up to a
    beat early for the pickups, "Hij ziet ...", and the last half bar's tail), on the row grid."""
    t0, t1 = OFF + bar * BAR, OFF + (bar + bars) * BAR
    def quietest(a, b):
        i, j = int(a * VOX_RATE), int(b * VOX_RATE)
        return (i + int(np.argmin(_lvl[i:j]))) / VOX_RATE
    s0 = quietest(t0 - .3 * BAR, t0 + .05 * BAR)
    lead = max(0, int(np.ceil((t0 - s0) / SIX - .01)))
    s0 = t0 - lead * SIX
    e0 = quietest(t1 - .45 * BAR, t1)
    seg = fade(_v[int(s0 * VOX_RATE):int(e0 * VOX_RATE)], .005, .06, VOX_RATE)
    _cuts.append(seg)
    return seg, lead


PARTS = {"v1a": (2, 4), "v1b": (6, 4), "jos": (10, 2), "anders": (14, 2), "v2a": (18, 4), "v2b": (22, 4),
         "bridge": (34, 4), "v3a": (43, 4), "v3b": (47, 4), "ruimt": (51, 2), "nu": (55, 2)}
_takes = {k: take(*v) for k, v in PARTS.items()}
_peak = max(np.abs(s).max() for s in _cuts)
VOX = {k: m.sample((s / _peak * 127 * .98).round().clip(-128, 127).astype(np.int8), volume=64, name=f"jos {k}")
       for k, (s, _) in _takes.items()}
LEAD = {k: lead for k, (_, lead) in _takes.items()}


# ---------------------------------------------------------------- the song on one timeline of rows (16 a bar)
ROWS = []          # [row][ch] = (note, sample, effect)


def cell(row, ch, note=None, smp=None, eff=None):
    while len(ROWS) <= row:
        ROWS.append([None] * 4)
    ROWS[row][ch] = (note, smp, eff)


def note_of(midi_note, base=36):
    i = midi_note - base + 12                  # the tuba: its base on C-2
    return mod.NAMES[i % 12] + str(i // 12 + 1)


def band(bar0, chords, drums=True, accordion=True, quiet=()):
    """Oompah under a list of half-bar chords from bar0: the tuba on 1 and 3 (the root; the same chord again: the
    fifth below), the accordion on 2 and 4 (and the offbeat eighths in a chorus: hossen), the drums."""
    prev = None
    for h, c in enumerate(chords):
        r = bar0 * 16 + h * 8
        root = ROOT[c] if c != prev else (ROOT[c] - 5 if ROOT[c] - 5 >= 28 else ROOT[c] + 7)
        cell(r, 3, note_of(root), TUBA)
        if accordion and r + 4 not in quiet:
            cell(r + 4, 2, "C-2", ACC[c])
        if drums:
            cell(r, 0, "C-3", KICK)
            cell(r + 2, 0, "C-3", HAT)
            cell(r + 4, 0, "C-3", SNARE)
            cell(r + 6, 0, "C-3", HAT)
        prev = c


def sing(bar, part):
    cell(bar * 16 - LEAD[part], 1, VOX_NOTE, VOX[part])


def hit(bar, smp, ch=2):
    cell(int(round(bar * 16)), ch, SFX_NOTE, smp)


def quiet_after(bar, beats):
    """The rows where the accordion keeps still while a sound effect rings."""
    r = int(round(bar * 16))
    return set(range(r, r + 4 * beats))


def verse(bar0, a, b, fx):
    q = set()
    for at_bar, smp, beats in fx:
        q |= quiet_after(bar0 + at_bar, beats)
    band(bar0, VERSE, quiet=q)
    sing(bar0, a)
    sing(bar0 + 4, b)
    for at_bar, smp, beats in fx:
        hit(bar0 + at_bar, smp)


def chorus(bar0, first, third, last_word=False):
    q = quiet_after(bar0 + 5.75, 3)
    band(bar0, CHORUS, quiet=q)
    for k in range(8):                    # hossen: the accordion on the offbeat eighths too
        for r in (2, 6, 10, 14):
            row = (bar0 + k) * 16 + r
            if row not in q and (bar0 + k) * 16 + r < (bar0 + 8) * 16:
                cell(row, 2, "C-2", ACC[CHORUS[2 * k + (r >= 8)]], "C1C")
    sing(bar0, first)
    sing(bar0 + 2, first)
    sing(bar0 + 4, third)
    sing(bar0 + 6, first)
    hit(bar0 + 5.75, BOING)                # "... op z'n kop": boing


# the arrangement, in MOD bars
INTRO = 0
band(INTRO, ["D", "D", "G", "G", "A", "A", "D", "D"])
cell(0, 1, None, None, "F06")                 # the vocal channel is free in the intro
cell(1, 1, None, None, f"F{BPM:02X}")
hit(INTRO + 3.5, TOETER)
V1 = 4                                    # Elger, the cake, the hall
verse(V1, "v1a", "v1b", [(2.5, WHEELS, 2), (3.5, CRASH, 2), (5.6, SPLAT, 2)])
C1 = 12
chorus(C1, "jos", "anders")
V2 = 20                                   # grandma, the corner, the neighbour's roof
verse(V2, "v2a", "v2b", [(2.6, WHEELS, 2), (4.6, SLIDE, 3), (7.6, CRASH, 2)])
C2 = 28
chorus(C2, "jos", "anders")
BR = 36                                   # Elger has moved it five times
band(BR, BRIDGE + BRIDGE, drums=True)
sing(BR, "bridge")
sing(BR + 4, "bridge")
hit(BR + 3.75, BOING)
hit(BR + 7.75, BOING)
V3 = 44                                   # at night: Jos himself
verse(V3, "v3a", "v3b", [(2.5, WHEELS, 2), (3.4, BONK, 2), (5.6, CRASH, 2)])
C3 = 52
chorus(C3, "ruimt", "nu")
END = 60                                  # the last "Jos ruimt zijn step op!", the party horn
band(END, ["D", "D", "G", "A"], accordion=True)
sing(END, "ruimt")
cell(END * 16 + 32, 0, "C-3", KICK)
cell(END * 16 + 32, 3, note_of(26), TUBA)
cell(END * 16 + 32, 2, "C-2", ACC["D"])
hit(END + 2.25, TOETER)

# the timeline cut into patterns
for p0 in range(0, len(ROWS), 64):
    p = m.pattern()
    for r in range(64):
        if p0 + r < len(ROWS):
            for ch, c in enumerate(ROWS[p0 + r]):
                if c:
                    p.put(r, ch, *c)
m.order = [p.index for p in m.patterns]

if __name__ == "__main__":
    out = os.path.join(HERE, "out", "jos_mod.mod")
    m.write(out)
    print(mod.render(out, out[:-4] + ".mp3"))
    print(f"{os.path.getsize(out)} bytes, {len(m.samples)} samples, {len(m.patterns)} patterns, longest "
          f"{max(len(s.data) for s in m.samples)} bytes")
