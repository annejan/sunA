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
K = rave.Kit(m, ["D", "A", "Bm", "G"], style="hardcore", kick_drive=6.0, bass_volume=64, bass_decay=.14,
             piano_volume=56, lead_volume=58, hoover_volume=56)
# v5 (kick drive 6, a fuller bass) fixed the loudness; v6 the rest of a measured diagnosis (five lenses, each
# checked by a skeptic): equal kicks on all four beats, a real hat, sub under every chord, a build into each chorus,
# the hook in the drops, the piano and the leads up to the kick, no outro after the last hook, no click per vocal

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
    x[:int(.01 * sr)] = 0                             # SVS starts each take with a 5 ms burst: a click on every trigger
    x[int(.01 * sr):int(.015 * sr)] *= np.linspace(0, 1, int(.015 * sr) - int(.01 * sr))
    if k == "chorus":   # the first "L" fades in 54 ms late: line 4's "L" (the same A4, on the grid) in its place
        row = 6 * 2.5 / 170 * sr
        n, a0, f, c = int(4 * row - .06 * sr), int(96 * row), int(.005 * sr), int(.02 * sr)
        old, new = x[:n].copy(), x[a0:a0 + n].copy()
        new *= np.sqrt(np.mean(old[n // 3:] ** 2) / np.mean(new[n // 3:] ** 2))
        new[:f] *= np.linspace(0, 1, f)
        new[-c:] = new[-c:] * np.linspace(1, 0, c) + old[-c:] * np.linspace(0, 1, c)
        x[:n] = new
    x = glue(x, sr)
    _raw[k] = signal.resample(x, int(round(len(x) * VOX_RATE / sr)))
_peak = max(np.abs(x).max() for x in _raw.values())
VOX = {k: m.sample(mod.int8(x / _peak, .97), name=f"lgtm {k}", volume=64) for k, x in _raw.items()}   # v4: 52

# an intro riff on the chorus chords, and the chorus tune for the instruments (the sung line an octave up)
RIFF = ["F#5 . A5 . D6 . A5 . F#5 . A5 . D6 . E6 .", "E5 . A5 . C#6 . A5 . E5 . A5 . C#6 . E6 .",
        "F#5 . B5 . D6 . B5 . F#5 . B5 . D6 . F#6 .", "G5 . B5 . D6 . B5 . G5 . B5 . D6 . B5 ."]
TUNE = [" ".join(ln.split()[h:h + 16]) for ln in VOCALS["chorus"][0].split("|") for h in (0, 16)]   # 8 bars


def section(chords, vox=None, lead=None, hit=False, **kw):
    """A 4-bar pattern; vox: a vocal sample at row 0; lead: (token bars, sample, base, up) on channel 4, from the bar
    after the vocal when both are given; hit: the kick with a crash on the first downbeat."""
    p = K.pattern(chords, **kw)
    if hit:
        p.put(0, K.kick_ch, "C-3", K.kickcrash)
    if vox:
        p.put(0, 3, VOX_NOTE, vox)
        duck(p, chords, range(64) if not lead else range(16))
    if lead:
        bars, smp, base, up = lead
        K.line(p, [""] + bars[1:] if vox else bars, smp, base, up=up, step=1)
        if vox:
            p.put(15, 3, None, None, "C00")           # "L G T M" alone, then the lead takes the tune on
    return p


def duck(p, chords, rows):
    """The piano stabs share the voice's register: quieter under it (C20)."""
    for r in rows:
        if p.cells[r][2][1] == K.piano_smp[chords[r // 16]].index and not p.cells[r][2][2]:
            p.put(r, 2, None, None, "C20")


INTRO = section(CHORUS, kick=False, keys=None, lead=(RIFF, K.pluck, LEAD_BASE, 0))
INTRO.put(0, 0, None, None, "F06")
INTRO.put(1, 0, None, None, "FAA")                    # 170 BPM
INTRO2 = section(CHORUS, keys="held", lead=(RIFF, K.pluck, LEAD_BASE, 0), roll=True)
VERSE_A = section(VERSE, VOX["verse"], keys="held")   # held chords: the chorus's stabs then lift it (v6 measured
VERSE_B = section(VERSE, keys="held")                 # verse = chorus = drop); the second four bars play on
duck(VERSE_B, VERSE, range(64))
PRE_P = section(PRE, VOX["pre"], keys="held", roll=True)              # the build: the last bar a snare roll
for r in range(48, 64):
    PRE_P.cells[r][K.bass_ch] = (0, 0, 0, 0)          # no bass under the roll
PRE_P.put(48, K.bass_ch, None, None, "C00")
CHORUS_A = section(CHORUS, VOX["chorus"], hit=True)
CHORUS_B = section(CHORUS)
duck(CHORUS_B, CHORUS, range(64))
# the drops: the sung title on the first bar, then the tune on the lead (v5: a quiet lead alone, the hook gone)
DROP_A = section(CHORUS, lead=(TUNE[:4], K.lead, LEAD_BASE, 12), hit=True)      # the lead on the downbeat
DROP_B = section(CHORUS, VOX["chorus"], lead=(TUNE[4:], K.lead, LEAD_BASE, 12), keys="chips")   # no roll into
#                                                                                     the break
BREAK = section(CHORUS, kick=False, hats=False, keys="chips", lead=(RIFF, K.pluck, LEAD_BASE, 0))
LOOKS = section(CHORUS, keys="held", roll=True)       # "L G T M, looks good to me", twice: the build to chorus 2
for r in (0, 32):
    LOOKS.put(r, 3, VOX_NOTE, VOX["chorus"])
    LOOKS.put(r + 30, 3, None, None, "C00")
HOOV_A = section(CHORUS, lead=(TUNE[:4], K.hoover, HOOVER_BASE, 0), hit=True)   # LOOKS sang the title twice
HOOV_B = section(CHORUS, VOX["chorus"], lead=(TUNE[4:], K.hoover, HOOVER_BASE, 0), keys="chips", roll=True)
# the last chorus tops the song: the supersaw doubles the sung hook an octave up on channel 3, under the words (C1C:
# at C2C the words blurred)
FINAL_A = section(CHORUS, VOX["chorus"], keys=None, hit=True)
FINAL_B = section(CHORUS, keys=None)
K.line(FINAL_A, TUNE[:4], K.lead, LEAD_BASE, up=12, step=1, ch=2)
K.line(FINAL_B, TUNE[4:], K.lead, LEAD_BASE, up=12, step=1, ch=2)
for fp in (FINAL_A, FINAL_B):
    for r in range(64):
        if fp.cells[r][2][1] == K.lead.index:
            fp.put(r, 2, None, None, "C1C")
END = m.pattern()                                     # the last hit on D, "L G T M, looks good to me" over the chord
END.put(0, K.kick_ch, "C-3", K.kickcrash)
END.put(0, K.bass_ch, K.bass_note, K.bass_hat["D"])
for r in (0, 16):
    END.put(r, 2, "C-3", K.piano_smp["D"])
END.put(0, 3, VOX_NOTE, VOX["chorus"])
END.put(30, 3, None, None, "C00")
END.put(31, 2, None, None, "D00")

# no outro after the last hook (v5 ran 20 s past it)
m.order = [p.index for p in [INTRO, INTRO2, VERSE_A, VERSE_B, PRE_P, CHORUS_A, CHORUS_B, DROP_A, DROP_B, BREAK, LOOKS,
                              HOOV_A, HOOV_B, FINAL_A, FINAL_B, END]]

if __name__ == "__main__":
    m.write("out/lgtm_mod.mod")
    print(mod.render("out/lgtm_mod.mod", "out/lgtm_mod.mp3"))
    print(f"{os.path.getsize('out/lgtm_mod.mod') // 1024} kB")
