#!/usr/bin/env python3
"""LGTM (MOD mix): happy hardcore as a ProTracker module, 170 BPM, D major, 4 channels, within the Boozedrome MOD
limits. Made without the iGPU: the vocals are SoulX-Singer SVS on the CPU (SVS_BACKEND=cpu, code/svs.py, the
house-diva voice, 28 s of singing in 6.5 minutes), our notes and words; the rest is rave.py's kit.

lgtm_mod.py   writes out/lgtm_mod.mod and .mp3
              (first the vocals: stems/lgtm_{verse,pre,chorus}.wav, not in git; see VOCALS below)

The song: a maintainer at two at night, a stranger's first pull request red for a week, then green: "L G T M,
looks good to me, four little letters set it free". The words are the LGTM gag's (code/gag.py, 29 November).
"""
import os
import wave

import numpy as np
from scipy import signal

import mod
import rave
from rave import LEAD_BASE, HOOVER_BASE

HERE = os.path.dirname(os.path.abspath(__file__))
STEMS = os.path.join(HERE, "stems")
C2_RATE = mod.PAL / 428
# how the vocals were sung (svs.py sing house-diva OUT --bpm 170, SVS_BACKEND=cpu): two bars a line, sixteenths
VOCALS = {
    "verse": ("D4 - - - D4 - - - D4 - - - F#4 - - - E4 - - - - - - - - - - - . . . .|D4 - - - D4 - - - F#4 - - - "
              "F#4 - - - A4 - - - G4 - - - F#4 - - - E4 - - -|D4 - - - D4 - - - D4 - - - F#4 - - - E4 - - - - - - - "
              "- - - - . . . .|F#4 - - - E4 - - - D4 - - - E4 - - - F#4 - - - A4 - - - A4 - - - A4 - - -",
              "seven days of failing builds|one red cross on her first pee are|a flaky runner timing out|"
              "she pushed it twice and got this far"),
    "pre": ("G4 - - - G4 - - - A4 - - - B4 - - - A4 - - - G4 - - - F#4 - - - E4 - - -|E4 - - - F#4 - - - G4 - - - "
            "A4 - - - B4 - - - C#5 - - - A4 - - - - - - -",
            "at two at night I pull her branch|run the tests and hold my breath"),
    "chorus": ("F#4 - - - F#4 - - - E4 - - - D4 - - - - - - - E4 - - - - - - - . . . .|A4 - - - A4 - A4 - B4 - - - "
               "A4 - - - F#4 - - - - - - - E4 - - - . . . .|F#4 - - - F#4 - - - A4 - - - B4 - - - - - - - A4 - - - "
               "- - - - . . . .|A4 - - - F#4 - - - E4 - - - D4 - - - - - - - - - - - - - - - . . . .",
               "looks good to me +|four little letters set it free +|every check is green tonight|she got it right"),
}


def read(path):
    with wave.open(path) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float).reshape(-1, w.getnchannels()).mean(1)
    return x / 32768, sr


m = mod.Module("lgtm")
VERSE, PRE, CHORUS = ["Bm", "G", "D", "A"], ["G", "A", "G", "A"], ["D", "A", "Bm", "G"]
K = rave.Kit(m, ["D", "A", "Bm", "G"])

# the vocals at 8 287 Hz (C-2 keeps their pitch and tempo), one gain for all three, a high-pass at 120 Hz
_raw = {}
for k in VOCALS:
    x, sr = read(os.path.join(STEMS, f"lgtm_{k}.wav"))
    x = signal.sosfilt(signal.butter(2, 120, btype="high", fs=sr, output="sos"), x)
    _raw[k] = signal.resample(x, int(round(len(x) * C2_RATE / sr)))
_peak = max(np.abs(x).max() for x in _raw.values())
VOX = {k: m.sample(mod.int8(x / _peak, .97), name=f"lgtm {k}") for k, x in _raw.items()}

# an intro riff on the chorus chords, and the chorus tune for the instruments (the sung line an octave up)
RIFF = ["F#5 . A5 . D6 . A5 . F#5 . A5 . D6 . E6 .", "E5 . A5 . C#6 . A5 . E5 . A5 . C#6 . E6 .",
        "F#5 . B5 . D6 . B5 . F#5 . B5 . D6 . F#6 .", "G5 . B5 . D6 . B5 . G5 . B5 . D6 . B5 ."]
_tune = [b for ln in VOCALS["chorus"][0].split("|") for b in (" ".join(ln.split()[:16]), " ".join(ln.split()[16:]))]
TUNE_A, TUNE_B = _tune[:4], _tune[4:]


def section(chords, vox=None, lead=None, **kw):
    """A 4-bar pattern; vox: a vocal sample at row 0; lead: (token bars, sample, base, up) on channel 4."""
    p = K.pattern(chords, **kw)
    if vox:
        p.put(0, 3, "C-2", vox)
    if lead:
        K.line(p, *lead[:3], up=lead[3], step=1)
    return p


INTRO = section(CHORUS, kick=False, keys=None, lead=(RIFF, K.pluck, LEAD_BASE, 0))
INTRO.put(0, 0, None, None, "F06")
INTRO.put(1, 0, None, None, "FAA")                    # 170 BPM
INTRO2 = section(CHORUS, keys="held", lead=(RIFF, K.pluck, LEAD_BASE, 0))
VERSE_A = section(VERSE, VOX["verse"])
VERSE_B = section(VERSE)                              # the verse's second half plays on from VERSE_A
PRE_P = section(PRE, VOX["pre"], keys="chips", roll=True)
CHORUS_A = section(CHORUS, VOX["chorus"])
CHORUS_B = section(CHORUS)
DROP_A = section(CHORUS, lead=(TUNE_A, K.lead, LEAD_BASE, 12))
DROP_B = section(CHORUS, lead=(TUNE_B, K.lead, LEAD_BASE, 12))
BREAK = section(CHORUS, kick=False, hats=False, keys="chips", lead=(RIFF, K.pluck, LEAD_BASE, 0))
LOOKS = section(CHORUS, kick=False, keys="held", roll=True)          # "looks good to me", twice, cut before "four"
for r in (0, 32):
    LOOKS.put(r, 3, "C-2", VOX["chorus"])
    LOOKS.put(r + 30, 3, None, None, "C00")
CHORUS_A2 = section(CHORUS, VOX["chorus"], keys="chips")
CHORUS_B2 = section(CHORUS, keys="chips")
HOOV_A = section(CHORUS, lead=(TUNE_A, K.hoover, HOOVER_BASE, 0))
HOOV_B = section(CHORUS, lead=(TUNE_B, K.hoover, HOOVER_BASE, 0), roll=True)
OUTRO = section(CHORUS, keys="held", lead=(RIFF, K.pluck, LEAD_BASE, 0))
END = m.pattern()                                     # the last hit on D, "looks good to me" over the ringing chord
END.put(0, 0, "C-3", K.kickclap)
END.put(0, 1, rave.note(38, rave.BASS_BASE), K.bass_smp)
END.put(0, 2, "C-3", K.piano_smp["D"])
END.put(0, 3, "C-2", VOX["chorus"])
END.put(30, 3, None, None, "C00")
END.put(31, 0, None, None, "D00")

m.order = [p.index for p in [INTRO, INTRO2, VERSE_A, VERSE_B, PRE_P, CHORUS_A, CHORUS_B, DROP_A, DROP_B, BREAK, LOOKS,
                              PRE_P, CHORUS_A2, CHORUS_B2, HOOV_A, HOOV_B, OUTRO, END]]

if __name__ == "__main__":
    m.write("out/lgtm_mod.mod")
    print(mod.render("out/lgtm_mod.mod", "out/lgtm_mod.mp3"))
    print(f"{os.path.getsize('out/lgtm_mod.mod') // 1024} kB")
