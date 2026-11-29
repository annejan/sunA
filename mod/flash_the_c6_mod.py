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
ProTracker 2 effects for the glitches: E93 stutters, a 7xy tremolo gate, a 0xy robot voice, 4xy panic wobble, Axy
fades, a 2xx tape stop (no EEx freezes: v4's two read as silences), and a boot loop of shrinking retriggers before "Told you.".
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

# the vocals: (first bar on the song's grid, bars), from the stem's level map and the NPU Whisper
PARTS = {"shout": (32, 2), "all": (40, 2), "warning": (48, 2), "terrace": (50, 2), "do_not": (52, 2),
         "readout": (56, 2), "hold_boot": (58, 2), "reset": (62, 2), "crash": (65, 3), "grievance": (72, 2),
         "name": (76, 2), "call": (80, 2), "do_not_2": (88, 2), "fine": (92, 2), "room": (116, 2),
         "666": (39, 1), "told": (127, 1)}   # "Told you." at bar 127.26 (the NPU Whisper)
QUIET = {"count": (95, 1)}   # the count-in, -36 dB in the stem: brought up on its own, played softer
_cut = {k: mod.phrases(STEM, BPM, bars_each=n, count=1, start_bar=b, tail_bars=0, rate=C2_RATE, gain_ref=1.0)[0]
        for k, (b, n) in {**PARTS, **QUIET}.items()}


def _norm(keys):
    peak = max(np.abs(_cut[k].astype(float)).max() for k in keys) / 127
    return {k: np.clip(np.round(_cut[k].astype(float) / peak), -128, 127).astype(np.int8) for k in keys}


VOX = {k: m.sample(x, name=f"c6 {k}") for k, x in _norm(PARTS).items()}
VOX["count"] = m.sample(_norm(QUIET)["count"], name="c6 count", volume=40)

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


def section(*vox, kick=True, half=False, brk=True, part=None, roll=False, stutter=False, fast=False):
    """A 4-bar pattern; vox: samples (played at row 0, and again at row 32 when 2 bars long) or (sample, row)."""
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
    for v in vox:
        for smp, row in ([v] if isinstance(v, tuple) else [(v, 0), (v, 32)]):
            p.put(row, 3, "C-2", smp)                  # 8 287 Hz phrases: C-2 keeps pitch and tempo
    return p


INTRO = section()
INTRO.put(0, 3, None, None, "F06")
INTRO.put(1, 3, None, None, "FAE")                    # 174 BPM
INTRO2 = section(part="siren")
BAND = section((VOX["shout"], 32), part="riff")       # the first shout as a teaser
BAND2 = section((VOX["count"], 48), part="chip")      # "one one five two": the count-in
RIOT_A = section(VOX["shout"], part="riff")
RIOT_A2 = section(VOX["all"], part="riff", roll=True)
AUTH = section((VOX["warning"], 0), (VOX["terrace"], 32), half=True, part="siren")
AUTH2 = section((VOX["do_not"], 0), (VOX["terrace"], 32), half=True, part="siren")
FLASH = section((VOX["readout"], 0), (VOX["hold_boot"], 32), kick=False, part="chip")
FLASH2 = section((VOX["reset"], 32), kick=False, part="chip", fast=True)
# the crash: "Guru Meditation error, Core Zero panicked" (bars 65-66.6) and the panics (67-68), from the bar after the
# section starts, as in the song (v1 cut bars 64-66: a silent bar, then the sentence cut in two)
CRASH = section((VOX["crash"], 16), kick=False, part="siren", stutter=True)
RIOT_B = section(VOX["grievance"], part="riff")
NAME = section(VOX["name"], part="riff")
CALL = section(VOX["call"], half=True)
CAVE = section((VOX["do_not_2"], 0), (VOX["terrace"], 32), half=True, part="siren")
CAVE2 = section((VOX["fine"], 0), (VOX["count"], 48), half=True)      # "Fine. Flash the C six." The count-in.
RIOT_C = section(VOX["shout"], part="chip")
RIOT_C3 = section(VOX["all"], part="chip", fast=True, roll=True)
ROOM = section(VOX["room"], kick=False, part="chip")  # the room without the kick (v4 without the break too: a silence)
FINAL = section(VOX["all"], part="riff")
FINAL2 = section(VOX["all"], part="chip", fast=True, roll=True)

# ProTracker 2 effects (they cost no sample space; the module is near the 500 kB limit)
for r in range(56, 64):
    RIOT_A2.put(r, 3, None, None, "E93")              # the shout stutters before the authority
for r in range(0, 64, 2):
    RIOT_B.put(r, 2, None, None, "7C6")               # the guitar gated by a fast tremolo under the grievances
    NAME.put(r, 2, None, None, "7C6")
for r in range(32, 64):
    FLASH2.put(r, 3, None, None, "007")               # "Hard resetting via RTS pin": the computer's voice robotic
for r in range(48, 64):
    CRASH.put(r, 3, None, None, "4AF")                # the panics wobble
for r in range(16, 64):
    CRASH.put(r, 2, None, None, "A02")                # the siren fades out of the crash
for r in range(48, 64):
    RIOT_C3.put(r, 1, None, None, "204")              # the break tape-stops under the roll
# the 666 (the song's hook, bars 39, 47, 79, 103, 111: Six! Six! Six!, crushed to 16, 8 and 5 bits) in the last bar
# of every riot (v4 had none: "there is no more 666"); in RIOT_A2 the stutter then hammers the last Six
for p_ in (RIOT_A, RIOT_A2, NAME, RIOT_C, RIOT_C3, FINAL):
    p_.put(48, 3, "C-2", VOX["666"])

# the boot loop (the song's bars 124-127, made in its glitch pass): the riot's last shout retriggers on ever shorter
# loops, the break and the kick with it; a cut; "Told you." dry; a gabber roll throws it into the outro, so the
# authority's last word leads into the end instead of standing after it
BOOT = m.pattern()
for r in (0, 8, 16, 20, 24, 26, 28, 30, 32, 33, 34, 35, 36, 37, 38, 39):
    BOOT.put(r, 3, "C-2", VOX["all"])
    BOOT.put(r, 1, "C-3", BREAK)
    BOOT.put(r, 0, "C-3", KICK, f"C{max(8, 64 - (r * 3) // 2):02X}")
BOOT.put(0, 2, "F-3", CHIP, "037")
for r in range(4, 40, 4):                              # the chip slides down as the loop shrinks
    BOOT.put(r, 2, None, None, "202")
BOOT.put(40, 0, None, None, "C00")
for r in range(40, 48):
    BOOT.put(r, 1, None, None, "20C")                  # the break tape-stops into "Told you." (v4: a silence there)
BOOT.put(40, 2, None, None, "C00")
BOOT.put(40, 3, "C-2", VOX["told"])                   # "Told you." on row 48 (beat 3 of its bar)
for r in (56, 58, 60, 61, 62, 63):
    BOOT.put(r, 0, "C-3", KICK, f"C{24 + 5 * (r - 56):02X}")

OUTRO = section(part="riff")                          # the band slams back, then thins to the drums for the DJ
OUTRO2 = section()
END = m.pattern()                                     # one last hit with the chord, cut after three quarters
END.put(0, 0, "C-3", KICK)
END.put(0, 1, None, None, "C00")
END.put(0, 2, "F-2", GTR)
END.put(12, 2, None, None, "C00")
END.put(15, 0, None, None, "D00")

m.order = [p.index for p in [INTRO, INTRO2, BAND, BAND2, RIOT_A, RIOT_A2, AUTH, AUTH2, FLASH, FLASH2, CRASH, RIOT_B,
                              NAME, CALL, CAVE, CAVE2, RIOT_C, RIOT_C3, ROOM, FINAL, FINAL2, BOOT,
                              OUTRO, OUTRO2, END]]

if __name__ == "__main__":
    m.write("out/flash_the_c6_mod.mod")
    print(mod.render("out/flash_the_c6_mod.mod", "out/flash_the_c6_mod.mp3"))
    print(f"{os.path.getsize('out/flash_the_c6_mod.mod') // 1024} kB")
