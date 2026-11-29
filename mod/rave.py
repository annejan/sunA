"""A happy-rave kit for 4-channel modules, made here (from qtpass_party_mod.py): the sounds and the parts.

    import mod, rave
    m = mod.Module("name")
    k = rave.Kit(m, ["Bm", "G", "D", "A"])              # the chords it will play (M1 piano samples are made for them)
    p = k.pattern(chords=["Bm", "G", "D", "A"])          # drums, offbeat bass, piano stabs: one chord a bar
    k.line(p, ["F#5 - - D5 F#5 - A5 -", ...], k.lead, rave.LEAD_BASE)   # a token line on channel 4

Channels: 1 the kick (a clap mixed in on 2 and 4) and an open hat on the offbeats, 2 the offbeat bass, 3 the M1
piano (stabs or held) or the chip square's 0xy arpeggios, 4 the lead (pluck, a looped detuned saw, a hoover).
"""
import numpy as np
from scipy import signal

import mod
import st_index

R = mod.C3_RATE
PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
NAMES = ["C-", "C#", "D-", "D#", "E-", "F-", "F#", "G-", "G#", "A-", "A#", "B-"]
BASS_BASE, LEAD_BASE, HOOVER_BASE, CHIP_BASE = 48, 84, 72, 60     # the MIDI note each sample sounds on C-3
STABS = (0, 3, 6, 10, 12)                                         # the rave piano's rhythm, in sixteenths
QUAL = {"": (0, 4, 7), "m": (0, 3, 7), "maj7": (0, 4, 7, 11), "6": (0, 4, 7, 9), "m7": (0, 3, 7, 10)}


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


def root(name):
    return PC[name[0]] + (1 if name[1:2] == "#" else 0)


def voicing(name, lo=59, hi=74):
    """A chord's notes between B3 and D5 (as the QtPass film's voicing() does)."""
    q = QUAL[name[1:].lstrip("#")]
    out = sorted({lo + (root(name) + i - lo) % 12 for i in q})
    return [n if n <= hi else n - 12 for n in out]


class Kit:
    def __init__(self, m, chords, stabs=STABS, kick_drive=1.6, bass_volume=56, bass_decay=.09):
        self.m, self.stabs = m, stabs
        kick = mod.gabber_kick(seconds=.3, drive=kick_drive)
        clap, _ = st_index.load("ST-34/claps")
        self.kick = m.sample(kick, name="rave kick", volume=64)
        self.kickclap = m.sample(mod.mix(kick, clap), name="kick+clap", volume=64)
        self.hat = m.sample("ST-61/phald-hihatopen", volume=30)
        # the bass: a saw 128 samples a period (C-3 plays C3), filtered, short; offbeat stabs
        t = np.arange(int(.2 * R)) / R
        b = np.tile(saw_loop(128, cycles=1), 30)[:len(t)]
        b = signal.sosfilt(signal.butter(2, 700, fs=R, output="sos"), b) * env(t, .002, bass_decay)
        self.bass_smp = m.sample(mod.int8(b), name="offbeat bass", volume=bass_volume)
        # the lead: three detuned saws, 16 samples a period (C-3 plays about C6), looped; a pluck from it
        sup = saw_loop(16, (-1, 0, 1))
        sup = signal.sosfilt(signal.butter(1, 6000, fs=R, output="sos"), np.tile(sup, 4))[len(sup):len(sup) * 2]
        self.lead = m.sample(mod.int8(sup, .8), name="supersaw", volume=40, loop=(0, len(sup)))
        self.lead.finetune = 2
        t = np.arange(int(.25 * R)) / R
        self.pluck = m.sample(mod.int8(np.tile(sup, 8)[:len(t)] * env(t, .002, .07)), name="pluck", volume=44)
        self.pluck.finetune = 2
        h = mod.hoover(hz=523.25)
        self.hoover = m.sample(h, name="hoover", volume=42,
                               loop=(int(.3 * R) // 2 * 2, (len(h) - int(.3 * R)) // 2 * 2))
        # the chip square: 64 samples a period (C-3 plays about C4), looped, for 0xy arpeggios ("the crickets")
        self.chip = m.sample(mod.int8(np.tile(np.where(np.arange(64) < 32, 1.0, -1.0), 16), .6),
                             name="chip square", volume=30, loop=(0, 64 * 16))
        self.chip.finetune = 2
        self.piano_smp = {c: m.sample(mod.stack("ST-44/m1piano8'", voicing(c)), name=f"m1 {c}", volume=44)
                          for c in dict.fromkeys(chords)}

    def drums(self, p, kick=True, hats=True, roll=False):
        for bar in range(4):
            for b in range(4):
                if kick:
                    p.put(bar * 16 + 4 * b, 0, "C-3", self.kickclap if b % 2 else self.kick)
                if hats:
                    p.put(bar * 16 + 4 * b + 2, 0, "C-3", self.hat)
        if roll:                                       # the last bar: claps on every sixteenth, rising
            for r in range(48, 64):
                p.put(r, 0, "C-3", self.kickclap, f"C{16 + 3 * (r - 48):02X}")

    def bass(self, p, chords):
        for bar, c in enumerate(chords):
            for k in (2, 6, 10, 14):
                p.put(bar * 16 + k, 1, note(35 + (root(c) - 11) % 12, BASS_BASE), self.bass_smp)   # B1 to A#2

    def piano(self, p, chords, held=False):
        for bar, c in enumerate(chords):
            for k in ((0,) if held else self.stabs):
                p.put(bar * 16 + k, 2, "C-3", self.piano_smp[c])

    def chips(self, p, chords, fast=True):
        for bar, c in enumerate(chords):
            arp = "37" if c[1:].lstrip("#").startswith("m") else "47"
            for k in range(0, 16, 1 if fast else 2):    # E3 to D#4: the arpeggio's fifth stays under B-3
                p.put(bar * 16 + k, 2, note(52 + (root(c) - 4) % 12, CHIP_BASE), self.chip, "0" + arp)

    def line(self, p, bars, smp, base, up=0, step=2, ch=3):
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

    def pattern(self, chords, kick=True, hats=True, roll=False, keys="piano"):
        """A 4-bar pattern, one chord a bar: drums, the bass (with the kick or the hats), keys: piano, held,
        chips or None."""
        p = self.m.pattern()
        self.drums(p, kick, hats, roll)
        if kick or hats:
            self.bass(p, chords)
        if keys == "piano":
            self.piano(p, chords)
        elif keys == "held":
            self.piano(p, chords, held=True)
        elif keys == "chips":
            self.chips(p, chords)
        return p
