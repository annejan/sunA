#!/usr/bin/env python3
"""Sloperator (MOD mix): early 90s Dutch rave hardcore as a ProTracker module, 134 BPM, F minor, 4 channels, under
the 500 kB of the Boozedrome MOD compo (4 channels, ProTracker 2.3D, at most 500 kB and 3 minutes).

sloperator_mod.py   writes out/sloperator_mod.mod and .mp3

The vocals: Sloperator (code/renders/ace/gags/sloperator: our words, ACE-Step) rendered again from the same audio
codes with the XL SFT DiT in BF16 (the user: "the XL has good vocals, but the music sits very echoic in the
background"), the voice split off with BS-RoFormer (cleaner than Mel-Band: 22 dB less band between the words;
run in 20 s pieces with num_overlap=1, or the GPU resets) and kept in stems/ (not in git). 4-bar phrases at 8 287 Hz
(trigger on C-2): half the bytes of 16 574 Hz, and the dull top of an Amiga sample.

v1 was "slap: no drums" (a break and a bass). Now:
  channel 1: a hard kick made here (mod.gabber_kick) on every beat, kick+clap on 2 and 4, open hats on the offbeats
             (mixed samples: one channel plays them all); only where ACE-Step's band is silent (v5)
  channel 2: ACE-Step's own band (the SFT render, split off) as two 2-bar loops: one for the verses, one for the
             choruses (v3)
  channel 3: the hoover's 3-3-2 riff (intro, riff section, outro), hoover stabs (bridge, build)
  channel 4: the vocals
The harmony stays on F: ACE-Step's chords are its own, a pedal does not clash.
"""
import os

import numpy as np

import mod
import st_index

HERE = os.path.dirname(os.path.abspath(__file__))
STEM = os.path.join(HERE, "stems", "sloperator_xl_vocals.wav")
BPM = 133.944              # measured on ACE-Step's band (asked for 136: v3's loops and our drums drifted apart)
BAND_OFF, VOX_OFF = .102, .132   # the first downbeat in each stem (s): the band's kick; the vocals 30 ms later
R = mod.C3_RATE
C2_RATE = mod.PAL / 428                                # 8 287 Hz

m = mod.Module("sloperator mod mix")
kick = mod.gabber_kick()
clap, _ = st_index.load("ST-34/claps")
ohat, _ = st_index.load("ST-83/albanhihatopen")
KICK = m.sample(kick, name="kick", volume=64)
KICKCLAP = m.sample(mod.mix(kick, clap[:len(clap)]), name="kick+clap", volume=64)
OHAT = m.sample(ohat, name="open hat", volume=36)
# v3: the band under the vocals is ACE-Step's own (the drier SFT render of the same codes, split off with Mel-Band
# RoFormer, stems/sloperator_sft_band.wav): two 2-bar loops, sampled the 1991 way. It follows the vocals' chords by
# itself (v2: "it'll do, but still not really nice": our band on an F pedal against ACE-Step's own harmony)
BAND = os.path.join(HERE, "stems", "sloperator_sft_band.wav")
BAR = 240 / BPM


def cut(wav, start, end, peak=None, shift=0.0, highpass=120):
    """A piece of a stem from bar `start` to bar `end` on ACE-Step's own timeline (both may be fractions: the cuts
    sit in the quiet between lines, v5 cut the rap mid-line), `shift` seconds later (the vocals: 30 ms)."""
    rate, BARS = C2_RATE, end - start
    return mod.phrases(wav, BPM, bars_each=BARS, count=1, tail_bars=0, rate=rate, highpass=highpass,
                       offset=BAND_OFF + start * BAR + shift, gain_ref=peak)[0]


BED = {k: m.sample(cut(BAND, b, b + 2, highpass=25), name=f"ace band {k}", volume=56)
       for k, b in (("verse", 8), ("bridge", 60), ("chorus", 68))}
hv = mod.hoover()
HOOVER = m.sample(hv, name="hoover", volume=46, loop=(int(.3 * R) // 2 * 2, (len(hv) - int(.3 * R)) // 2 * 2))

# the vocals, each from quiet to quiet (bars on ACE-Step's timeline; found from the stem's level): the hook, the rap's
# first two lines as one sample (7.75 to 16.4: it runs on over two patterns), the bridge, the last chorus
PARTS = {"hook": (0, .95), "verse": (7.75, 16.4), "bridge": (60, 64.5), "chorus": (68, 74.5)}
_all = {k: cut(STEM, a, b, peak=1.0, shift=VOX_OFF - BAND_OFF) for k, (a, b) in PARTS.items()}
_peak = max(np.abs(x.astype(float)).max() for x in _all.values()) / 127
VOX = {k: m.sample(np.clip(np.round(x.astype(float) / _peak), -128, 127).astype(np.int8), name=f"slop {k}")
       for k, x in _all.items()}

RIFF = [(0, 0), (3, 0), (6, 12), (8, 0), (11, 7), (14, 12)]          # the 3-3-2 riff: (row, semitones)


def up(note, st):
    return mod.note_name(mod.note_index(note) + st)


def drums(p, kick=True, clap=True, hats=True, kickroll=False):
    for bar in range(4):
        r0 = bar * 16
        for b in range(4):
            if kick:
                p.put(r0 + 4 * b, 0, "C-3", KICKCLAP if clap and b % 2 else KICK)
            if hats:
                p.put(r0 + 4 * b + 2, 0, "C-3", OHAT)
    if kickroll:                                       # the build's last bar: kicks on the eighths, then sixteenths
        for r in list(range(48, 56, 2)) + list(range(56, 64)):
            p.put(r, 0, "C-3", KICK)


def bed(p, which):
    for bar in (0, 2):
        p.put(bar * 16, 1, "C-2", BED[which])           # 8 287 Hz loops: C-2 keeps pitch and tempo


def riff(p):
    for bar in range(4):
        for k, st in RIFF:
            p.put(bar * 16 + k, 2, up("F-2", st), HOOVER)
        p.put(bar * 16 + 15, 2, None, None, "230" if bar % 2 else "C00")


def hits(p):
    """The hoover as stabs on the beats of the bridge and the build (the orchestra hit was "really lame")."""
    for bar in range(4):
        for k in (0, 6, 12):
            p.put(bar * 16 + k, 2, "F-2" if k else "F-3", HOOVER)
        p.put(bar * 16 + 15, 2, None, None, "C00")


def section(vox=None, kick=True, clap=True, hats=True, band=None, part=None, kickroll=False):
    p = m.pattern()
    drums(p, kick, clap, hats, kickroll)
    if band:
        bed(p, band)
    else:
        p.put(1, 1, None, None, "C00")
    if part == "riff":
        riff(p)
    elif part == "hits":
        hits(p)
    else:
        p.put(1, 2, None, None, "C00")
    if vox:
        smp, row = vox if isinstance(vox, tuple) else (vox, 0)
        p.put(row, 3, "C-2", smp)                      # the phrases are at 8 287 Hz: C-2 keeps pitch and tempo
    return p


INTRO = section(VOX["hook"], clap=False, hats=False, part="riff")
INTRO.put(0, 1, None, None, "F06")
INTRO.put(1, 1, None, None, "F86")                    # 134 BPM, ACE-Step's 133.94
RIFFS = section(part="riff")
TO_VERSE = section((VOX["verse"], 60), part="riff")   # the rap starts a quarter bar early, on row 60
VERSE = [section(kick=False, clap=False, hats=False, band="verse") for _ in range(2)]   # the rap runs on
CHORUS = [section(VOX["chorus"] if i == 0 else None, kick=False, clap=False, hats=False, band="chorus")
          for i in range(2)]
# the bridge over ACE-Step's own band from the same bars (v7 had only hoover stabs there: "halfway it suddenly goes to
# the slop slop with only background music, not really nice")
BRIDGE = section(VOX["bridge"], kick=False, clap=False, hats=False, band="bridge")
BUILD = section(clap=False, part="hits", kickroll=True)
OUTRO = section(VOX["hook"], part="riff")
OUTRO.put(63, 0, None, None, "D00")

m.order = [p.index for p in [INTRO, TO_VERSE, *VERSE, RIFFS, *CHORUS, BRIDGE, BUILD, *CHORUS, RIFFS, OUTRO]]

if __name__ == "__main__":
    m.write("out/sloperator_mod.mod")
    print(mod.render("out/sloperator_mod.mod", "out/sloperator_mod.mp3"))
    print(f"{os.path.getsize('out/sloperator_mod.mod') // 1024} kB")
