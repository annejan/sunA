#!/usr/bin/env python3
"""Flash The C Six (MOD mix): digital hardcore as a ProTracker module, 174 BPM, F minor, 4 channels, within the
Boozedrome MOD limits (4 channels, ProTracker 2.3D, at most 500 kB and 3 minutes). Made on the CPU only (the GPU was
busy with Blender).

flash_the_c6_mod.py   writes out/flash_the_c6_mod.mod and .mp3

The vocals are the song's own (code/flash_the_c6.py: Piper voices through WORLD, all on the CPU), rendered alone
(SOLO=vox GLITCH=0) into stems/flash_c6_vox.wav (not in git) and cut into 2-bar phrases at 8 287 Hz. The song is on
our own grid, so the bars are exact (bar 1.379 s). The band:
  channel 1: a gabber kick made here (mod.gabber_kick, driven harder), a distorted clap on 2 and 4 mixed into it
  channel 2: ST-66/19-JUNGLELOOP from the pack, one bar at 174 BPM (C-3, finetune +4), with stutters (9xx, E9x)
  channel 3: noise guitar (a saw power chord into tanh, made here), a siren, a one-cycle chip square (arpeggios)
  channel 4: the vocals
"""
import os

import numpy as np
from scipy import signal

import mod
import st_index

HERE = os.path.dirname(os.path.abspath(__file__))
STEM = os.path.join(HERE, "stems", "flash_c6_vox.wav")
BPM = 174
R = mod.C3_RATE
C2_RATE = mod.PAL / 428


def guitar(seconds=1.2):
    """A noise guitar: a C power chord (C3, G3, C4) of detuned saws, driven into tanh, a little filtered; C3 on C-3."""
    t = np.arange(int(seconds * R)) / R
    y = np.zeros(len(t))
    for hz, a in ((130.81, 1.0), (196.0, .8), (261.63, .6)):
        for det in (-.006, .006):
            y += a * (2 * ((hz * (1 + det) * t) % 1) - 1)
    y = np.tanh(4 * y / 3)
    y = signal.sosfilt(signal.butter(2, 5000, fs=R, output="sos"), y)
    return mod.int8(y * np.minimum(t / .003, 1), .9)


def siren(seconds=2.0):
    """A siren: a sine wailing between 700 and 1300 Hz twice a second."""
    t = np.arange(int(seconds * R)) / R
    f = 1000 + 300 * np.sin(2 * np.pi * 2 * t)
    return mod.int8(np.sin(2 * np.pi * np.cumsum(f) / R), .7)


def chip(cycles=16):
    """A square wave, 64 samples a cycle (about C4 on C-3; finetune +2 brings it in tune), looped: the tracker chip."""
    one = np.where(np.arange(64) < 32, 1.0, -1.0)
    return mod.int8(np.tile(one, cycles), .6)


m = mod.Module("flash the c six mod")
kick = mod.gabber_kick(drive=9.0)
clap, _ = st_index.load("ST-34/claps")
clap = np.tanh(3 * clap.astype(float) / 128) * 127
KICK = m.sample(kick, name="gabber", volume=64)
KICKCLAP = m.sample(mod.mix(kick, clap), name="gabber+clap", volume=64)
BREAK = m.sample("ST-66/19-JUNGLELOOP", volume=44)
BREAK.finetune = 4                                    # half a semitone up: one bar at 174 BPM on C-3
g = guitar()
GTR = m.sample(g, name="noise guitar", volume=40, loop=(int(.2 * R) // 2 * 2, (len(g) - int(.2 * R)) // 2 * 2))
s = siren()
SIREN = m.sample(s, name="siren", volume=30, loop=(0, len(s) // 2 * 2))
CHIP = m.sample(chip(), name="chip square", volume=34, loop=(0, 64 * 16))
CHIP.finetune = 2

# the vocals: (first bar on the song's grid, bars)
PARTS = {"shout": (32, 2), "all": (40, 2), "authority": (48, 2), "terrace": (52, 2), "readout": (56, 2),
         "crash": (65, 3), "grievance": (72, 2), "told": (127, 1)}   # "Told you." at bar 127.26 (the NPU Whisper)
_all = {k: mod.phrases(STEM, BPM, bars_each=n, count=1, start_bar=b, tail_bars=0, rate=C2_RATE, gain_ref=1.0)[0]
        for k, (b, n) in PARTS.items()}
_peak = max(np.abs(x.astype(float)).max() for x in _all.values()) / 127
VOX = {k: m.sample(np.clip(np.round(x.astype(float) / _peak), -128, 127).astype(np.int8), name=f"c6 {k}")
       for k, x in _all.items()}

RIFF = ["F-2", "F-2", "G#2", "F-2", "A#2", "F-2", "C-3", "A#2"]      # eighths, one bar; F minor


def drums(p, kick=True, half=False, roll=False):
    for bar in range(4):
        for b in range(4):
            if kick and (not half or b % 2 == 0):
                p.put(bar * 16 + 4 * b, 0, "C-3", KICKCLAP if b % 2 and not half else KICK)
    if roll:                                           # the last bar: the gabber on every row
        for r in range(48, 64):
            p.put(r, 0, "C-3", KICK, f"C{16 + 3 * (r - 48):02X}")


def jungle(p, stutter=False):
    for bar in range(4):
        p.put(bar * 16, 1, "C-3", BREAK)
    if stutter:                                        # the crash: the break retriggers every 3 ticks, offsets jump
        for r, off in ((32, "908"), (40, "910"), (44, "904"), (48, "918"), (52, "908"), (56, "920")):
            p.put(r, 1, "C-3", BREAK, off)
        for r in range(56, 64):
            p.put(r, 1, None, None, "E93")


def riff(p):
    for bar in range(4):
        for k, n in enumerate(RIFF):
            p.put(bar * 16 + 2 * k, 2, n, GTR)


def chips(p, fast=False):
    """The chip square as arpeggios on F minor (037) and Db (047), a note an eighth (sixteenths when fast)."""
    step = 1 if fast else 2
    for r in range(0, 64, step):
        arp = "037" if (r // 16) % 2 == 0 else "047"
        root = "F-3" if arp == "037" else "C#3"
        p.put(r, 2, root, CHIP, "0" + arp[1:])


def section(vox=None, kick=True, half=False, brk=True, part=None, roll=False, stutter=False, fast=False):
    p = m.pattern()
    drums(p, kick, half, roll)
    if brk:
        jungle(p, stutter)
    if part == "riff":
        riff(p)
    elif part == "siren":
        p.put(0, 2, "C-3", SIREN)
    elif part == "chip":
        chips(p, fast)
    else:
        p.put(1, 2, None, None, "C00")
    if vox:
        smp, row = vox if isinstance(vox, tuple) else (vox, 0)
        p.put(row, 3, "C-2", smp)                      # 8 287 Hz phrases: C-2 keeps pitch and tempo
    return p


INTRO = section(brk=True)
INTRO.put(0, 3, None, None, "F06")
INTRO.put(1, 3, None, None, "FAE")                    # 174 BPM
BAND = section(part="riff")
BAND.put(32, 3, "C-2", VOX["shout"])                  # the first shout as a teaser
RIOT_A = section(VOX["shout"], part="riff")
RIOT_A2 = section(VOX["all"], part="riff", roll=True)
AUTH = section(VOX["authority"], half=True, part="siren")
TERRACE = section(VOX["terrace"], brk=False)
FLASH = section(VOX["readout"], kick=False, part="chip", fast=True)
# the crash: "Guru Meditation error, Core Zero panicked" (bars 65-66.6) and the panics (67-68), from the bar after the
# section starts, as in the song (v1 cut bars 64-66: a silent bar, then the sentence cut in two)
CRASH = section((VOX["crash"], 16), kick=False, part="siren", stutter=True)
RIOT_B = section(VOX["grievance"], part="riff")
FINAL = section(VOX["all"], part="chip", roll=True)
# the end (v1's was "crooked": it cut bar 126, the collapsing boot loop, not "Told you."): one last hit on the one,
# the guitar's chord cut after three quarters, then "Told you." alone, and two bars after the hit the song ends
END = m.pattern()
END.put(0, 0, "C-3", KICK)
END.put(0, 1, None, None, "C00")
END.put(0, 2, "F-2", GTR)
END.put(12, 2, None, None, "C00")
END.put(16, 3, "C-2", VOX["told"])
END.put(31, 0, None, None, "D00")

m.order = [p.index for p in [INTRO, INTRO, BAND, RIOT_A, RIOT_A2, AUTH, TERRACE, FLASH, CRASH, RIOT_B, RIOT_A,
                              RIOT_A2, FINAL, END]]

if __name__ == "__main__":
    m.write("out/flash_the_c6_mod.mod")
    print(mod.render("out/flash_the_c6_mod.mod", "out/flash_the_c6_mod.mp3"))
    print(f"{os.path.getsize('out/flash_the_c6_mod.mod') // 1024} kB")
