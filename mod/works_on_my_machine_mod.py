#!/usr/bin/env python3
"""Works On My Machine (MOD mix): big beat as a ProTracker module, 132 BPM, E minor, 4 channels, within the
Boozedrome MOD limits.

  Stable Audio 3 Small (Stability AI Community License; on the CPU, about realtime): the breaks and the one-shots
      (crash, air horn, crowd, riser, scratch, horn stab), stems/womm_sa3/, made by the prompts in SA3_PROMPTS
  The vocals (v2): shouted, as a big beat record samples them: a gospel preacher designed in words for Qwen3-TTS
      VoiceDesign (code/voice.py, qwen:, seed 42), and Maya1's angry man for "Ship it!" (CAST maya_angry). Picked
      by ear from a seven-voice audition over the drop ("de dominee is eigenlijk wel de grappigste", "de ship it van
      5 pakt het best"). v1 had a sung diva (SoulX SVS sung again by YingMusic-Singer-Plus): "klinkt nog erg matig".

works_on_my_machine_mod.py   writes out/works_on_my_machine_mod.mod and .mp3
                              (first the stems: stems/womm_preach_*.wav and stems/womm_sa3/, not in git; see VOCALS)

The song: the oldest excuse in software, as a big beat slogan. Friday at five the build goes red; it passed on my
laptop; can't reproduce, close the ticket, won't fix; ship it.
  channel 1: the break (SA3), chopped with 9xx sample offsets on a grid of sixteenths
  channel 2: an acid bass made here (a saw through a resonant filter, three brightnesses, accents, slides)
  channel 3: the vocals
  channel 4: the one-shots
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
SA3 = os.path.join(STEMS, "womm_sa3")
BPM = 132
SIX = 60 / BPM / 4                       # a sixteenth, in seconds (a row at speed 6)

# the vocals: voice.tts(text, voice) for each line, written as stems/womm_preach_<key>.wav (22.05 kHz)
PREACHER = ("qwen:Male, middle-aged, powerful gravelly voice. A fiery gospel preacher shouting to the congregation, "
            "ecstatic and booming.#42")
VOCALS = {"intro": (PREACHER, "Brothers and sisters!"),
          "hook": (PREACHER, "It works on my machine!"),
          "answer": (PREACHER, "Then ship it on Friday!"),
          "verse1": (PREACHER, "Friday at five, and the build went red!"),
          "verse2": (PREACHER, "It passed on my laptop! That's all I said!"),
          "cant": (PREACHER, "Can't reproduce."),
          "close": (PREACHER, "Close the ticket."),
          "wont": (PREACHER, "Won't fix."),
          "ship": ("maya_angry", "<excited> Ship it!")}
SA3_PROMPTS = {   # small-music (the breaks, 8 s, seeds 1-4) and small-sfx; the first test's sounds kept their names
    "break3": "Big beat breakbeat drum loop, fat compressed funk drum break, heavy kick and snare, 132 BPM, drums "
              "only, no bass, no melody (seed 3)",
    "crash2": "Crash cymbal hit, one shot, bright, long decay",
    "airhorn2": "Air horn blast, sound system, three short blasts",
    "crowd2": "Huge festival crowd cheering and screaming, rave",
    "riser2": "Rising synth sweep and white noise riser, building tension, four seconds",
    "scratch": "Vinyl turntable scratch, DJ scratching, one shot",
    "horn": "Brass section stab, big band horn hit, one shot, short",
}


def read(path):
    with wave.open(path) as w:
        sr, ch = w.getframerate(), w.getnchannels()
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float).reshape(-1, ch).mean(1)
    return x / 32768, sr


def at(x, sr, rate):
    """x resampled from sr to rate (Hz, any float)."""
    fr = Fraction(rate / sr).limit_denominator(2000)
    return signal.resample_poly(x, fr.numerator, fr.denominator)


def fade(x, a=.002, b=.01, rate=C3_RATE):
    x = x.copy()
    na, nb = max(1, int(a * rate)), max(1, int(b * rate))
    x[:na] *= np.linspace(0, 1, na)
    x[-nb:] *= np.linspace(1, 0, nb)
    return x


def f0(x, sr):
    """The fundamental (Hz) of the loudest stretch, from the autocorrelation (60 Hz .. 1 kHz)."""
    i = int(np.argmax(np.convolve(np.abs(x), np.ones(2048), "same")))
    seg = x[max(0, i - 4096):i + 4096]
    seg = seg - seg.mean()
    ac = np.correlate(seg, seg, "full")[len(seg) - 1:]
    lo, hi = int(sr / 1000), int(sr / 60)
    return sr / (lo + int(np.argmax(ac[lo:hi])))


def tuned(x, sr, target_midi_class=4, seconds=None):
    """A pitched one-shot at the rate where, triggered on C-3, its fundamental is an E (or target pitch class)."""
    f = f0(x, sr)
    m = 69 + 12 * np.log2(f / 440)
    tgt = m + ((target_midi_class - m + 6) % 12 - 6)                    # the nearest E
    rate = C3_RATE * 2 ** ((m - tgt) / 12)
    y = at(x[:int(seconds * sr)] if seconds else x, sr, rate)
    return fade(y)


# ---------------------------------------------------------------- the break: 2 bars, a sixteenth = 1792 bytes
SLICE = 1792                              # 7 x 256: a 9xx offset of 7k starts the k-th sixteenth exactly
FINETUNE = -7                             # C-3 at finetune -7 is period 225: 15 764 Hz, a sixteenth 0.11368 s (0.04 %)


def break_loop(name, bars=2):
    """The SA3 break cut at its downbeat (the beat whose low band hits hardest, kick on 1), two bars stretched to
    32 slices of 1792 bytes; and which sixteenths carry the snare (for rolls)."""
    x, sr = read(os.path.join(SA3, name + ".wav"))
    beat = 4 * SIX
    low = signal.sosfilt(signal.butter(4, 120, "low", fs=sr, output="sos"), x)
    mid = signal.sosfilt(signal.butter(4, [1500, 5000], "band", fs=sr, output="sos"), x)
    n = int(len(x) / sr / beat) - 1
    hit = lambda y, k: np.sum(y[int(k * beat * sr):int((k * beat + .05) * sr)] ** 2)
    kicks = [hit(low, k) for k in range(n)]
    phase = int(np.argmax([sum(kicks[k::4]) for k in range(4)]))
    start = phase * beat
    if start + bars * 4 * beat > len(x) / sr:
        start -= 4 * beat
    seg = x[int(start * sr):int((start + bars * 4 * beat) * sr)]
    y = signal.resample(seg, bars * 16 * SLICE)
    y = np.tanh(2.5 * y / np.abs(y).max()) / np.tanh(2.5)              # crushed, as a big beat break is
    srank = sorted(range(bars * 16 - 2), key=lambda k: -np.sum(
        mid[int((start + k * SIX) * sr):int((start + k * SIX + .04) * sr)] ** 2))
    return fade(y, .001, .004), srank[0]


# ---------------------------------------------------------------- the acid bass, made here
ACID_BASE = 36                            # the sample's saw is C2 (65.4 Hz) at C-3: note E-2 plays E1


def acid(cut, peak, res, decay, drive, seconds=.42):
    """A TB-303-like note: a saw through a resonant two-pole lowpass whose cutoff falls from `peak` to `cut` (Hz,
    at C-3; lower notes play it slower and darker), the amplitude decaying; driven into tanh."""
    sr = C3_RATE
    t = np.arange(int(seconds * sr)) / sr
    f = 440 * 2 ** ((ACID_BASE + 12 - 69) / 12) / 2
    ph = (t * f) % 1
    saw = 2 * ph - 1
    fc = cut + (peak - cut) * np.exp(-t / decay)
    q = 1 - res
    lp = bp = 0.0
    out = np.zeros(len(t))
    for i in range(len(t)):                # a Chamberlin state-variable filter, cutoff per sample
        g = 2 * np.sin(np.pi * min(fc[i], sr / 6) / sr)
        hp = saw[i] - lp - q * bp
        bp += g * hp
        lp += g * bp
        out[i] = lp
    amp = np.minimum(1, t / .003) * np.exp(-t / .22)
    y = np.tanh(drive * out * amp / (np.abs(out).max() + 1e-9))
    return fade(y, .001, .02)


def acid_line(p, ch, bars, smp, bright=None, vol=48, acc=64):
    """Bars of acid (tokens a sixteenth: "E1" a note, "E1!" accented (the brighter sample, louder), "~A1" a slide
    into A1 (3xx, no new attack), "-" hold, "." a rest (C00)."""
    names = ["C-", "C#", "D-", "D#", "E-", "F-", "F#", "G-", "G#", "A-", "A#", "B-"]
    PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
    row = 0
    for bar in bars:
        for tok in bar.split():
            if tok == ".":
                p.put(row, ch, None, None, "C00")
            elif tok != "-":
                accent, slide = tok.endswith("!"), tok.startswith("~")
                t = tok.strip("!~")
                m = 12 * (int(t[-1]) + 1) + PC[t[0]] + (1 if "#" in t else 0)
                i = m - ACID_BASE + 24                            # C-3 plays ACID_BASE
                nm = names[i % 12] + str(i // 12 + 1)
                if slide:
                    p.put(row, ch, nm, None, "340")
                else:
                    p.put(row, ch, nm, (bright or smp) if accent else smp, f"C{acc if accent else vol:02X}")
            row += 1


# ---------------------------------------------------------------- the module
m = mod.Module("works on my machine")
BRK, SN = break_loop("break3")
BREAK = m.sample(mod.int8(BRK, .99), volume=64, name="sa3 big beat break")
BREAK.finetune = FINETUNE
SNARE = m.sample(mod.int8(fade(BRK[SN * SLICE:(SN + 2) * SLICE], .001, .03), .99), volume=52, name="sa3 snare")
SNARE.finetune = FINETUNE                 # the slice with the most 1.5-5 kHz: the snare, for the roll
ACID_LO = m.sample(mod.int8(acid(260, 900, .55, .07, 1.6)), volume=48, name="acid lo")
ACID_MID = m.sample(mod.int8(acid(320, 1900, .8, .09, 2.2)), volume=48, name="acid mid")
ACID_HI = m.sample(mod.int8(acid(420, 3400, .9, .12, 3.2)), volume=48, name="acid hi")


def one_shot(name, seconds, rate=C3_RATE, vol=48, tune=False, gain=.98):
    x, sr = read(os.path.join(SA3, name + ".wav"))
    if tune:
        y = tuned(x, sr, seconds=seconds)
    else:
        y = fade(at(x[:int(seconds * sr)], sr, rate), .001, .05, rate)
    return m.sample(mod.int8(y, gain), volume=vol, name="sa3 " + name)


CRASH = one_shot("crash2", 1.4, vol=56)
HORN = one_shot("airhorn2", 1.6, vol=54, tune=True)                   # tuned to E
CROWD = one_shot("crowd2", 2.2, rate=PAL / 428, vol=36)                # C-2 rate: half the bytes
RISER = one_shot("riser2", 3.6, rate=PAL / 428, vol=50)
SCRATCH = one_shot("scratch", .7, vol=54)
STAB = one_shot("horn", .45, vol=54, tune=True)


# ---------------------------------------------------------------- the vocals
VOX_RATE = PAL / 254                      # 13 964 Hz: triggered on A-2
VOX_NOTE = "A-2"


def shout(x, sr):
    """A shouted line into a big beat record: band-limited, driven into tanh, a dotted-eighth echo (as auditioned)."""
    x = signal.sosfilt(signal.butter(2, [150, 6500], btype="band", fs=sr, output="sos"), x)
    x = np.tanh(2.0 * x / np.abs(x).max()) / np.tanh(2.0)
    d = int(3 * SIX * sr)
    y = np.zeros(len(x) + 2 * d)
    for k, g in ((0, 1.0), (1, .22), (2, .10)):
        y[k * d:k * d + len(x)] += g * x
    return y


def vox(k, tail=.35):
    """A line as a sample: the shout, its echo cut `tail` seconds after the voice ends."""
    x, sr = read(os.path.join(STEMS, f"womm_preach_{k}.wav"))
    y = shout(x, sr)[:int((len(x) / sr + tail) * sr)]
    y = fade(at(y, sr, VOX_RATE), .002, .12, VOX_RATE)
    return m.sample(mod.int8(y, .98), volume=64, name=VOCALS[k][1].replace("<excited> ", "")[:22].lower())


INTRO_V, HOOK, ANS, VERSE1, VERSE2 = (vox(k) for k in ("intro", "hook", "answer", "verse1", "verse2"))
CANT, CLOSE, WONT, SHIP = (vox(k) for k in ("cant", "close", "wont", "ship"))


# ---------------------------------------------------------------- the parts
STRAIGHT = list(range(32))


def beat(p, slices, bars=4):
    """The break: one slice index (0..31) a sixteenth, or None to let the last one run. A new trigger only where
    the slice does not follow on (or at each bar's start, against drift)."""
    prev = None
    for r in range(16 * bars):
        s = slices[r % len(slices)]
        if s is None:
            prev = None if prev is None else prev + 1
            continue
        if prev is None or s != prev + 1 or r % 16 == 0:
            p.put(r, 0, "C-3", BREAK, f"9{7 * s:02X}" if s else None)
        prev = s


def chop(pattern):
    """A bar written as sixteenths of slice numbers ("0 1 2 3 4 4 6 7 ..." or "." to run on)."""
    return [None if t == "." else int(t) for t in pattern.split()]


# the break's 2-bar loop as written, and variations; SN: the snare slice
B_STRAIGHT = STRAIGHT
B_FILL = STRAIGHT[:16] + list(range(16, 24)) + [SN, SN, SN + 1, SN, SN, SN, SN, SN]
B_CHOP = STRAIGHT[:8] + [0, 1, 2, 3] + [12, 13, 14, 15] + list(range(16, 24)) + [SN, SN + 1, 0, 1, SN, SN + 1, SN, SN]

R1 = "E1 E1 E2! E1 . E1 G1 E1 ~A1 E1 E2! E1 D2 . B1 G1"
R2 = "E1 E1 E2! E1 . E1 G1 E1 ~B1 A1 G1 E1 D2! . E2 ~G2"
R3 = "E1 . E1 E2! . E1 G1 ~A1 B1 . B1 D2! . E2 D2 B1"
RIFF = [R1, R2, R1, R3]
SPARSE = ["E1 - - - . . . . E1 - - - . . . .", "E1 - - - . . . . G1 - - - . . . .",
          "E1 - - - . . . . A1 - - - . . . .", "B1 - - - . . . . D2 - - - ~E2 - - -"]


def section(acid_smp=ACID_LO, bright=ACID_MID, breaks=B_STRAIGHT, riff=RIFF, voc=(), fx=(), last=None, acid_vol=44,
            brk=True):
    """A pattern: four bars of break and acid, vocals at (row, sample), one-shots at (row, sample)."""
    p = m.pattern()
    if brk:
        beat(p, breaks if last is None else (breaks * 2)[:48] + last)
    acid_line(p, 1, riff, acid_smp, bright, vol=acid_vol, acc=min(64, acid_vol + 14))
    for r, s in voc:
        p.put(r, 2, VOX_NOTE, s)
    for r, s in fx:
        p.put(r, 3, "C-2" if s in (CROWD, RISER) else "C-3", s)    # the crowd and the riser were made at C-2's rate
    return p


INTRO = section(brk=False, riff=SPARSE, voc=[(8, INTRO_V), (40, HOOK)], fx=[(0, CROWD), (32, RISER)])
INTRO.put(0, 0, None, None, "F06")
INTRO.put(1, 0, None, None, f"F{BPM:02X}")
A1 = section(voc=[(0, HOOK), (32, HOOK)], fx=[(0, CRASH), (24, STAB), (56, STAB)])
A2 = section(acid_smp=ACID_MID, bright=ACID_HI, voc=[(0, ANS), (32, ANS)], fx=[(14, SCRATCH), (46, SCRATCH)],
             last=B_FILL[16:])
VERSE_A = section(breaks=B_CHOP, voc=[(0, VERSE1), (32, VERSE2)], fx=[(0, CRASH)])
VERSE_B = section(breaks=B_CHOP, acid_smp=ACID_MID, bright=ACID_HI, voc=[(0, VERSE1), (32, VERSE2)],
                  fx=[(24, STAB), (56, STAB)], last=B_FILL[16:])
HOOK_A = section(acid_smp=ACID_MID, bright=ACID_HI, voc=[(0, HOOK), (32, ANS)], fx=[(0, CRASH), (30, SCRATCH)])
DOWN = section(brk=False, riff=SPARSE, voc=[(0, CANT), (16, CANT), (32, CLOSE), (48, WONT)], fx=[(0, CROWD)])
BUILD = section(brk=False, acid_smp=ACID_MID, bright=ACID_HI, riff=[R1, R1, R1, R1], voc=[(32, SHIP), (40, SHIP), (48, SHIP), (56, SHIP)],
                fx=[(0, RISER)])
for r in range(0, 32, 2):                 # the roll: the snare on eighths, rising; sixteenths; then every 3 ticks
    BUILD.put(r, 0, "C-3", SNARE, f"C{16 + r:02X}")
for r in range(32, 48):
    BUILD.put(r, 0, "C-3", SNARE, f"C{48 + (r - 32) // 2:02X}")
for r in range(48, 64):
    BUILD.put(r, 0, "C-3", SNARE, "E93")       # E93: the snare again every 3 ticks (at its own volume)
for r in (0, 2, 4, 6):                    # "it, it, it, it works on my machine": the hook's first eighth, stuttered
    BUILD.put(r, 2, VOX_NOTE, HOOK, f"C{36 + 4 * r:02X}")
BUILD.put(8, 2, VOX_NOTE, HOOK)
DROP_A = section(acid_smp=ACID_HI, bright=ACID_HI, voc=[(0, HOOK), (32, HOOK), (56, SHIP)],
                 fx=[(0, HORN), (14, STAB), (30, STAB), (32, CRASH), (46, STAB), (62, SCRATCH)], acid_vol=60)
DROP_B = section(acid_smp=ACID_HI, bright=ACID_HI, breaks=B_CHOP, voc=[(0, ANS), (24, SHIP), (32, ANS), (56, SHIP)],
                 fx=[(0, CRASH), (14, STAB), (30, SCRATCH), (46, STAB), (56, SCRATCH)], acid_vol=60)
DROP_C = section(acid_smp=ACID_HI, bright=ACID_HI, voc=[(0, HOOK), (32, SHIP), (40, SHIP), (48, SHIP), (56, SHIP)],
                 fx=[(0, CRASH), (14, STAB), (30, STAB), (32, HORN)],
                 acid_vol=60, last=B_FILL[16:])
DROP_D = section(acid_smp=ACID_HI, bright=ACID_HI, voc=[(0, ANS), (32, HOOK)],
                 fx=[(0, CRASH), (14, STAB), (30, STAB), (46, STAB), (56, CROWD)],
                 acid_vol=60)
END = m.pattern()                          # the last hit: crash, the acid's E, "Won't fix.", the air horn, the crowd
END.put(0, 0, "C-3", BREAK)
END.put(4, 0, None, None, "C00")
END.put(0, 1, "E-2", ACID_HI, "C40")
END.put(0, 2, VOX_NOTE, WONT)
END.put(18, 2, "C-2", CROWD)
END.put(0, 3, "C-3", CRASH)
END.put(16, 3, "C-3", HORN)
END.put(31, 0, None, None, "D00")

m.order = [p.index for p in [INTRO, A1, A2, VERSE_A, VERSE_B, HOOK_A, DOWN, BUILD, DROP_A, DROP_B, DROP_C,
                              DROP_D, END]]

if __name__ == "__main__":
    os.makedirs(os.path.join(HERE, "out"), exist_ok=True)
    out = os.path.join(HERE, "out", "works_on_my_machine_mod.mod")
    m.write(out)
    print(mod.render(out, out[:-4] + ".mp3"))
    print(f"{os.path.getsize(out)} bytes, {len(m.samples)} samples, longest "
          f"{max(len(s.data) for s in m.samples)} bytes, snare slice {SN}")
