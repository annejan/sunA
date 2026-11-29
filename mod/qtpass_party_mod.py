#!/usr/bin/env python3
"""QtPass 2.0, the party (MOD mix): the happy 90s rave of the QtPass 2.0 film (../qtpass-world-v2/audio.py) as a
ProTracker module, 144 BPM, B minor and D, 4 channels, within the Boozedrome MOD limits. Made on the CPU only.

qtpass_party_mod.py   writes out/qtpass_party_mod.mod and .mp3

The film song's own notes: its vi IV I V (Bm G D A), the piano riff, the anthem, the third phrase that climbs to the
seventh, the pause menu's chords and the rave piano's stab rhythm; its vocoder robot says "Q T Pass" and "two point
oh" (made here the same way: a saw through the formants of its vowels). The last drop goes a tone higher, as the
film's third drop does. All sounds are made here except the M1 piano (ST-44) and the open hat (ST-61):
  channel 1: a round rave kick (mod.gabber_kick, driven softly) with a clap on 2 and 4, an open hat on the offbeats
  channel 2: the offbeat bass, a filtered saw
  channel 3: M1 piano chords on the stab rhythm, or the chip square's arpeggios (the "crickets" of Flash The C Six)
  channel 4: the lead: a pluck for the riff, a looped detuned saw for the anthem, a hoover, the robot
"""
import os

import numpy as np
from scipy import signal

import mod

R = mod.C3_RATE
PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
NAMES = ["C-", "C#", "D-", "D#", "E-", "F-", "F#", "G-", "G#", "A-", "A#", "B-"]


def midi(name):
    """"F#5" -> 78."""
    pc = PC[name[0]] + (1 if "#" in name else 0)
    return 12 * (int(name[-1]) + 1) + pc


def note(m, base):
    """The MOD note that plays MIDI m on a sample that sounds MIDI `base` on C-3."""
    i = m - base + 24
    assert 0 <= i < 36, (m, base)
    return f"{NAMES[i % 12]}{i // 12 + 1}"


def env(t, a, d):
    return np.minimum(t / a, 1) * np.exp(-t / d)


def saw_loop(cycle, voices=(0,), cycles=64):
    """A looped saw, `cycle` samples a period; detuned voices as whole cycles in the loop (so the loop is seamless):
    voices (-1, 0, 1) play 63, 64 and 65 cycles in it."""
    n = cycle * cycles
    t = np.arange(n) / n
    return sum(2 * ((t * (cycles + v)) % 1) - 1 for v in voices) / len(voices)


# ---- the samples
m = mod.Module("qtpass 2.0 party")
kick = mod.gabber_kick(seconds=.3, drive=1.6)
import st_index
clap, _ = st_index.load("ST-34/claps")
KICK = m.sample(kick, name="rave kick", volume=64)
KICKCLAP = m.sample(mod.mix(kick, clap), name="kick+clap", volume=64)
HAT = m.sample("ST-61/phald-hihatopen", volume=30)

# the bass: a saw 128 samples a period (C-3 plays C3, MIDI 48), filtered, short; offbeat stabs
t = np.arange(int(.2 * R)) / R
b = np.tile(saw_loop(128, cycles=1), 30)[:len(t)]
b = signal.sosfilt(signal.butter(2, 700, fs=R, output="sos"), b) * env(t, .002, .09)
BASS = m.sample(mod.int8(b), name="offbeat bass", volume=56)
BASS_BASE = 48

# the lead: three detuned saws, 16 samples a period (C-3 plays about C6, MIDI 84), looped; a pluck from it
sup = saw_loop(16, (-1, 0, 1))
sup = signal.sosfilt(signal.butter(1, 6000, fs=R, output="sos"), np.tile(sup, 4))[len(sup):len(sup) * 2]
LEAD = m.sample(mod.int8(sup, .8), name="supersaw", volume=40, loop=(0, len(sup)))
LEAD.finetune = 2
t = np.arange(int(.25 * R)) / R
PLUCK = m.sample(mod.int8(np.tile(sup, 8)[:len(t)] * env(t, .002, .07)), name="pluck", volume=44)
PLUCK.finetune = 2
LEAD_BASE = 84
h = mod.hoover(hz=523.25)
HOOVER = m.sample(h, name="hoover", volume=42, loop=(int(.3 * R) // 2 * 2, (len(h) - int(.3 * R)) // 2 * 2))
HOOVER_BASE = 72

# the chip square: 64 samples a period (C-3 plays about C4, MIDI 60), looped, for 0xy arpeggios
CHIP = m.sample(mod.int8(np.tile(np.where(np.arange(64) < 32, 1.0, -1.0), 16), .6), name="chip square",
                volume=30, loop=(0, 64 * 16))
CHIP.finetune = 2
CHIP_BASE = 60

# the M1 piano chords (voiced between B3 and D5, as the film's voicing() does), a tone higher for the last drop
QUAL = {"": (0, 4, 7), "m": (0, 3, 7), "maj7": (0, 4, 7, 11), "6": (0, 4, 7, 9), "m7": (0, 3, 7, 10)}


def voicing(name, lo=59, hi=74):
    root = PC[name[0]] + (1 if name[1:2] == "#" else 0)
    q = QUAL[name[1:].lstrip("#")]
    out = sorted({lo + (root + i - lo) % 12 for i in q})
    return [n if n <= hi else n - 12 for n in out]


CHORDS = ["Bm", "G", "D", "A", "C#m", "A", "E", "B", "Gmaj7", "A6", "F#m7", "Bm7"]
PIANO = {c: m.sample(mod.stack("ST-44/m1piano8'", voicing(c)), name=f"m1 {c}", volume=44) for c in CHORDS}
ROOT = {c: PC[c[0]] + (1 if c[1:2] == "#" else 0) for c in CHORDS}
ARP = {c: ("037" if c[1:].lstrip("#").startswith("m") else "047") for c in CHORDS}


# ---- the robot (audio.py's robot(), at this rate): a saw on each syllable's note through its vowels' formants
VOWELS = {"a": (730, 1090, 2440), "i": (270, 2290, 3010), "u": (300, 870, 2240), "o": (570, 840, 2410),
          "n": (250, 1700, 2600)}
rng = np.random.default_rng(144)


def bp(x, lo, hi):
    return signal.sosfilt(signal.butter(2, [lo, min(hi, R * .45)], btype="band", fs=R, output="sos"), x)


def robot(syllables, gap=.04):
    out = []
    for cons, vowels, mi, d in syllables:
        n = np.arange(int(d * R)) / R
        f = 440 * 2 ** ((mi - 69) / 12)
        src = 2 * ((f * n) % 1) - 1 + .3 * (2 * ((2 * f * n) % 1) - 1)
        u = n / d
        y = np.zeros_like(n)
        parts = [VOWELS[v] for v in vowels]
        for j, (f1, f2, f3) in enumerate(parts):
            w = np.clip(1 - abs(u * (len(parts) - 1) - j), 0, 1) if len(parts) > 1 else 1
            y += w * (bp(src, f1 * .85, f1 * 1.15) + .6 * bp(src, f2 * .9, f2 * 1.1)
                      + .3 * bp(src, f3 * .92, f3 * 1.08))
        y *= np.minimum(n / .015, 1) * np.clip((d * .9 - n) / .03, 0, 1)
        burst = {"k": (1500, 4500, .03), "t": (3000, 7500, .02), "p": (200, 1500, .02), "": None}[cons[:1]]
        if burst:
            bn = np.arange(int(burst[2] * R)) / R
            out.append(bp(rng.standard_normal(len(bn)), burst[0], burst[1]) * np.exp(-bn / burst[2] * 3) * .4)
        out.append(y)
        if cons.endswith("s"):
            hn = np.arange(int(.14 * R)) / R
            out.append(bp(rng.standard_normal(len(hn)), 4000, 8000) * np.exp(-hn * 14) * .3)
        out.append(np.zeros(int(gap * R)))
    return mod.int8(np.concatenate(out), .95)


QTPASS = m.sample(robot([("k", "iu", 76, .32), ("t", "i", 74, .3), ("ps", "a", 71, .5)]), name="q t pass")
TWOPOINTOH = m.sample(robot([("t", "u", 74, .3), ("p", "oin", 76, .3), ("", "ou", 78, .55)]), name="two point oh")

# ---- the film song's notes
P = ["Bm", "G", "D", "A"]
UP = {"Bm": "C#m", "G": "A", "D": "E", "A": "B"}            # a tone higher
RIFF = ["D6 . . B5 . . F#5 . B5 . . C#6 . . D6 .", "B5 . . G5 . . D5 . G5 . . A5 . . B5 .",
        "A5 . . F#5 . . D5 . F#5 . . G5 . . A5 .", "C#6 . . A5 . . E5 . A5 . . B5 . . C#6 ."]
ANTHEM = ["F#5 - - D5 F#5 - A5 -", "G5 - - - - - D5 E5", "F#5 - - D5 F#5 - A5 -", "E5 - - - C#5 - E5 -",
          "F#5 - - D5 F#5 - B5 -", "D6 - - - B5 - A5 G5", "A5 - - - F#5 - D5 -", "E5 - - - - - . ."]
THIRD = ["B5 - - G5 B5 - D6 -", "F#6 - - D6 F#6 - D6 E6", "E6 - - - - - F#6 G6"]
MENU = [("Gmaj7", "F#5 . . D5 . . B4 . . . A4 . B4 . D5 ."), ("A6", "E5 . . C#5 . . A4 . . . F#4 . A4 . C#5 ."),
        ("F#m7", "C#5 . . A4 . . F#4 . . . E4 . F#4 . A4 ."), ("Bm7", "D5 . . . A4 . . . F#5 . . . E5 . . .")]
STABS = (0, 3, 6, 10, 12)


# ---- the parts
def drums(p, kick=True, hats=True, roll=False):
    for bar in range(4):
        for b in range(4):
            if kick:
                p.put(bar * 16 + 4 * b, 0, "C-3", KICKCLAP if b % 2 else KICK)
            if hats:
                p.put(bar * 16 + 4 * b + 2, 0, "C-3", HAT)
    if roll:                                           # the last bar: claps on every sixteenth, rising
        for r in range(48, 64):
            p.put(r, 0, "C-3", KICKCLAP, f"C{16 + 3 * (r - 48):02X}")


def bass(p, chords):
    for bar, c in enumerate(chords):
        for k in (2, 6, 10, 14):
            p.put(bar * 16 + k, 1, note(35 + (ROOT[c] - 11) % 12, BASS_BASE), BASS)      # B1 to A#2


def piano(p, chords, held=False):
    for bar, c in enumerate(chords):
        for k in ((0,) if held else STABS):
            p.put(bar * 16 + k, 2, "C-3", PIANO[c])


def chips(p, chords, fast=True):
    for bar, c in enumerate(chords):
        for k in range(0, 16, 1 if fast else 2):
            p.put(bar * 16 + k, 2, note(52 + (ROOT[c] - 4) % 12, CHIP_BASE), CHIP, "0" + ARP[c][1:])   # E3 to D#4:
                                                       # the arpeggio's fifth stays under B-3


def line(p, bars, smp, base, up=0, step=2, ch=3):
    """Token lines on the lead channel: a token a `step` rows, "-" holds, "." stops the note."""
    for bar, toks in enumerate(bars):
        for k, tok in enumerate(toks.split()):
            r = bar * 16 + k * step
            if tok == "-":
                continue
            if tok == ".":
                if smp.loop:
                    p.put(r, ch, None, None, "C00")
                continue
            p.put(r, ch, note(midi(tok) + up, base), smp)


def pattern(kick=True, hats=True, roll=False, chords=P, up=0, keys="piano"):
    p = m.pattern()
    drums(p, kick, hats, roll)
    if kick or hats:
        bass(p, chords)
    if keys == "piano":
        piano(p, chords)
    elif keys == "held":
        piano(p, chords, held=True)
    elif keys == "chips":
        chips(p, chords)
    return p


Pu = [UP[c] for c in P]
INTRO = pattern(kick=False, keys=None)
INTRO.put(0, 3, None, None, "F06")
line(INTRO, RIFF, PLUCK, LEAD_BASE, step=1)
INTRO.put(1, 3, None, None, "F90")                    # 144 BPM
INTRO2 = pattern(keys="held")
line(INTRO2, RIFF, PLUCK, LEAD_BASE, step=1)
GROOVE = pattern()
line(GROOVE, RIFF, PLUCK, LEAD_BASE, step=1)
ROBOT = pattern(keys="chips")
for r, s in ((0, QTPASS), (16, None), (32, QTPASS), (48, TWOPOINTOH)):
    if s:
        ROBOT.put(r, 3, "C-3", s)
DROP_A = pattern()
line(DROP_A, ANTHEM[:4], LEAD, LEAD_BASE)
DROP_B = pattern()
line(DROP_B, ANTHEM[4:], LEAD, LEAD_BASE)
DROP_B.put(60, 3, "C-3", QTPASS)
BREAK = pattern(kick=False, hats=False, keys="chips")
line(BREAK, RIFF, PLUCK, LEAD_BASE, step=1)
BUILD = pattern(kick=False, keys="held", roll=True)
BUILD.put(0, 3, "C-3", TWOPOINTOH)
BUILD.put(32, 3, "C-3", QTPASS)
for r in range(48, 64):
    BUILD.put(r, 1, None, None, "C00")
HOOV_A = pattern()
line(HOOV_A, ANTHEM[:4], HOOVER, HOOVER_BASE, up=-12)
HOOV_B = pattern(roll=True)
line(HOOV_B, ANTHEM[4:], HOOVER, HOOVER_BASE, up=-12)
MENUP = m.pattern()                                    # the pause menu: piano and the chip melody, a shuffle
for bar, (c, mel) in enumerate(MENU):
    MENUP.put(bar * 16, 2, "C-3", PIANO[c])
    MENUP.put(bar * 16 + 8, 2, "C-3", PIANO[c])
    for k in (0, 6, 8, 14):
        MENUP.put(bar * 16 + k, 0, "C-3", KICK if k in (0, 8) else HAT)
line(MENUP, [mel for _, mel in MENU], PLUCK, LEAD_BASE, step=1)
RISE = pattern(kick=False, roll=True, keys="chips")
RISE.put(0, 3, "C-3", QTPASS)
RISE.put(16, 3, "C-3", QTPASS)
RISE.put(32, 3, "D-3", TWOPOINTOH)
for r in range(32, 64, 2):
    RISE.put(r, 2, None, None, "E92")                  # the crickets tremble faster into the drop
LAST_A = pattern(chords=Pu, up=2)
line(LAST_A, ANTHEM[:4], LEAD, LEAD_BASE, up=2)
LAST_B = pattern(chords=Pu, up=2)
line(LAST_B, ANTHEM[4:], LEAD, LEAD_BASE, up=2)
LAST_C = pattern(chords=Pu, up=2, keys="chips", roll=True)  # the third phrase, a bar's breath on vi first
line(LAST_C, ["C#6 - - - - - - -"] + THIRD, LEAD, LEAD_BASE, up=2)
END = m.pattern()                                      # the seventh resolves: one last hit of everything on E
END.put(0, 0, "C-3", KICKCLAP)
END.put(0, 1, note(40, BASS_BASE), BASS)
END.put(0, 2, "C-3", PIANO["E"])
END.put(0, 3, note(midi("E6"), LEAD_BASE), LEAD)
for r in range(4, 32, 2):
    END.put(r, 3, None, None, "A02")
END.put(8, 3, "D-3", TWOPOINTOH)                      # "two point oh" on the ringing chord (at row 32: a silence)
END.put(31, 0, None, None, "D00")

m.order = [p.index for p in [INTRO, INTRO2, GROOVE, ROBOT, DROP_A, DROP_B, DROP_A, DROP_B, BREAK, BUILD, HOOV_A,
                              HOOV_B, MENUP, RISE, LAST_A, LAST_B, LAST_A, LAST_C, END]]

if __name__ == "__main__":
    m.write("out/qtpass_party_mod.mod")
    print(mod.render("out/qtpass_party_mod.mod", "out/qtpass_party_mod.mp3"))
    print(f"{os.path.getsize('out/qtpass_party_mod.mod') // 1024} kB")
