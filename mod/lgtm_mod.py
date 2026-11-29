#!/usr/bin/env python3
"""LGTM (MOD mix): happy hardcore as a ProTracker module, 170 BPM, D major, 4 channels, within the Boozedrome MOD
limits. Made without the iGPU: the vocals are SoulX-Singer SVS on the CPU (SVS_BACKEND=cpu, code/svs.py, the
house-diva voice), our notes and words, a note a syllable; the rest is rave.py's kit.

lgtm_mod.py   writes out/lgtm_mod.mod and .mp3
              (first the vocals: stems/lgtm3_{verse,pre,chorus}.wav, not in git; see VOCALS below)

The song: a maintainer at two at night, a stranger's first pull request red for a week, then green: "L G T M,
looks good to me, four little letters set it free". The words are the LGTM gag's (code/gag.py, 29 November).
"""
import os
import sys
import wave

import numpy as np
from scipy import signal

import mod
import rave
from rave import LEAD_BASE, HOOVER_BASE

HERE = os.path.dirname(os.path.abspath(__file__))
STEMS = os.path.join(HERE, "stems")
# how the vocals were sung (svs.py sing house-diva stems/lgtm3_NAME.wav --bpm 170, SVS_BACKEND=cpu): two bars a line,
# a note a syllable ("=": the word's next syllable), mostly eighths, a held note and air at each line's end, the
# letters L G T M on quarter notes. v1 sang a word a quarter note with long holds ("everything but the lyrics
# landed": how they are sung); v2 a bar a line in sixteenths ("way too rushed")
VOCALS = {
    "chorus": ("A4 - - - A4 - - - B4 - - - A4 - - - F#4 - A4 - A4 - E4 - - - - - . . . .|"
               "D5 - - - C#5 - B4 - A4 - B4 - B4 - - - A4 - - - B4 - - - - - - - . . . .|"
               "F#4 - A4 A4 A4 - - - B4 - - - A4 - - - F#4 - E4 - - - - - - - . . . . . .|"
               "A4 - - - A4 - - - B4 - - - D5 - - - C#5 - B4 - A4 - B4 - - - - - . . . .",
               "l g t m looks good to me|four little = letters = set it free|every = = check is green tonight =|"
               "l g t m she got it right"),
    "verse": ("F#4 - F#4 - F#4 - - - E4 - D4 - E4 - F#4 - - - - - - - - - . . . . . . . .|"
              "D4 - D4 - E4 - - - D4 - D4 - E4 - - - F#4 - - - E4 - - - - - - - . . . .|"
              "A4 - A4 - F#4 - - - F#4 - E4 - D4 - E4 - F#4 - - - - - - - - - - - . . . .|"
              "E4 - E4 - E4 - - - F#4 - - - E4 - E4 - F#4 - - - A4 - - - - - - - - - . .",
              "seven = days of failing = builds|one red cross on her first pee are|a flaky = runner = timing = out|"
              "she pushed it twice and got this far"),
    "pre": ("G4 - G4 - A4 - B4 - - - - - A4 - G4 - F#4 - - - E4 - - - - - - - . . . .|"
            "E4 - F#4 - G4 - - - A4 - B4 - - - C#5 - A4 - - - - - - - - - - - . . . .",
            "at two at night I pull her branch|run the tests and hold my breath"),
}
VOX_NOTE = "F-2"   # the vocals' rate: 11 084 Hz, so eight bars (125 kB) fit a sample (at most 131 070 bytes)


def read(path):
    with wave.open(path) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float).reshape(-1, w.getnchannels()).mean(1)
    return x / 32768, sr


m = mod.Module("lgtm")
VERSE, PRE, CHORUS = ["Bm", "G", "D", "A"], ["G", "A", "G", "A"], ["D", "A", "Bm", "G"]
K = rave.Kit(m, ["D", "A", "Bm", "G"], kick_drive=6.0, bass_volume=64, bass_decay=.14)   # v4 "not yet a banger":
# 3-4 dB quieter and 4.5 dB less sub than the C6 module (its kick drive 9)

# the vocals at VOX_NOTE's rate (that note keeps their pitch and tempo; v1's 8 287 Hz dulled the words), one gain
# for all, a high-pass at 120 Hz
VOX_RATE = mod.PAL / mod.PERIODS[mod.note_index(VOX_NOTE)]
def glue(x, sr):
    """The voice into the band's room (v3: "the lyrics are too separated from the rest"): band-limited like the 8-bit
    band, compressed, a little saturated, a dotted-eighth echo and the reverb of code/room.py baked in."""
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "code"))
    import engine
    import room
    x = signal.sosfilt(signal.butter(2, [160, 5000], btype="band", fs=sr, output="sos"), x)
    env = np.sqrt(signal.sosfilt(signal.butter(1, 12, fs=sr, output="sos"), x ** 2) + 1e-12)
    thr = .3 * env.max()
    x = x * np.where(env > thr, (env / thr) ** (1 / 3 - 1), 1.0)          # 3:1 above the threshold
    x = np.tanh(2.0 * x / np.abs(x).max()) / np.tanh(2.0)
    d = int(.75 * 60 / 170 * sr)                                       # a dotted eighth at 170 BPM
    echo = np.zeros_like(x)
    for k, g in ((1, .3), (2, .15)):
        echo[k * d:] += g * x[:-k * d]
    echo = signal.sosfilt(signal.butter(1, 2500, fs=sr, output="sos"), echo)
    ir = room.impulse_response(rt60=1.4).mean(1)
    ir = signal.resample_poly(ir, sr, engine.SR)
    wet = signal.fftconvolve(x + echo, ir)[:len(x)]
    return x + echo + .35 * wet / (np.abs(wet).max() + 1e-9) * np.abs(x).max()


_raw = {}
for k in VOCALS:
    x, sr = read(os.path.join(STEMS, f"lgtm3_{k}.wav"))
    x = glue(x, sr)
    _raw[k] = signal.resample(x, int(round(len(x) * VOX_RATE / sr)))
_peak = max(np.abs(x).max() for x in _raw.values())
VOX = {k: m.sample(mod.int8(x / _peak, .97), name=f"lgtm {k}", volume=52) for k, x in _raw.items()}   # was 64

# an intro riff on the chorus chords, and the chorus tune for the instruments (the sung line an octave up)
RIFF = ["F#5 . A5 . D6 . A5 . F#5 . A5 . D6 . E6 .", "E5 . A5 . C#6 . A5 . E5 . A5 . C#6 . E6 .",
        "F#5 . B5 . D6 . B5 . F#5 . B5 . D6 . F#6 .", "G5 . B5 . D6 . B5 . G5 . B5 . D6 . B5 ."]
TUNE = [" ".join(ln.split()[h:h + 16]) for ln in VOCALS["chorus"][0].split("|") for h in (0, 16)]   # 8 bars


def section(chords, vox=None, lead=None, **kw):
    """A 4-bar pattern; vox: a vocal sample at row 0; lead: (token bars, sample, base, up) on channel 4."""
    p = K.pattern(chords, **kw)
    if vox:
        p.put(0, 3, VOX_NOTE, vox)
        for r in range(64):                           # the piano stabs share the voice's register: quieter under it
            if p.cells[r][2][1] == K.piano_smp[chords[r // 16]].index and not p.cells[r][2][2]:
                p.put(r, 2, None, None, "C1C")
    if lead:
        K.line(p, *lead[:3], up=lead[3], step=1)
    return p


INTRO = section(CHORUS, kick=False, keys=None, lead=(RIFF, K.pluck, LEAD_BASE, 0))
INTRO.put(0, 0, None, None, "F06")
INTRO.put(1, 0, None, None, "FAA")                    # 170 BPM
INTRO2 = section(CHORUS, keys="held", lead=(RIFF, K.pluck, LEAD_BASE, 0))
VERSE_A = section(VERSE, VOX["verse"])
VERSE_B = section(VERSE)                              # the verse's second four bars play on from VERSE_A
PRE_P = section(PRE, VOX["pre"], keys="held")
CHORUS_A = section(CHORUS, VOX["chorus"])
CHORUS_B = section(CHORUS)
for r in range(64):                                   # the chorus's second half: the piano quieter under it as well
    if CHORUS_B.cells[r][2][1] and not CHORUS_B.cells[r][2][2]:
        CHORUS_B.put(r, 2, None, None, "C1C")
DROP_A = section(CHORUS, lead=(TUNE[:4], K.lead, LEAD_BASE, 12))
DROP_B = section(CHORUS, lead=(TUNE[4:], K.lead, LEAD_BASE, 12), roll=True)
BREAK = section(CHORUS, kick=False, hats=False, keys="chips", lead=(RIFF, K.pluck, LEAD_BASE, 0))
LOOKS = section(CHORUS, kick=False, keys="held", roll=True)          # "L G T M, looks good to me", twice
for r in (0, 32):
    LOOKS.put(r, 3, VOX_NOTE, VOX["chorus"])
    LOOKS.put(r + 30, 3, None, None, "C00")
HOOV_A = section(CHORUS, lead=(TUNE[:4], K.hoover, HOOVER_BASE, 0))
HOOV_B = section(CHORUS, lead=(TUNE[4:], K.hoover, HOOVER_BASE, 0), roll=True)
OUTRO = section(CHORUS, keys="held", lead=(RIFF, K.pluck, LEAD_BASE, 0))
END = m.pattern()                                     # the last hit on D, "L G T M, looks good to me" over the chord
END.put(0, 0, "C-3", K.kickclap)
END.put(0, 1, rave.note(38, rave.BASS_BASE), K.bass_smp)
for r in (0, 16):
    END.put(r, 2, "C-3", K.piano_smp["D"])
END.put(0, 3, VOX_NOTE, VOX["chorus"])
END.put(30, 3, None, None, "C00")
END.put(31, 0, None, None, "D00")

m.order = [p.index for p in [INTRO, INTRO2, VERSE_A, VERSE_B, PRE_P, CHORUS_A, CHORUS_B, DROP_A, DROP_B, BREAK, LOOKS,
                              PRE_P, CHORUS_A, CHORUS_B, HOOV_A, HOOV_B, OUTRO, END]]

if __name__ == "__main__":
    m.write("out/lgtm_mod.mod")
    print(mod.render("out/lgtm_mod.mod", "out/lgtm_mod.mp3"))
    print(f"{os.path.getsize('out/lgtm_mod.mod') // 1024} kB")
