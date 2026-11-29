#!/usr/bin/env python3
"""A ProTracker module (M.K., 4 channels, 31 samples, 64-row patterns) written from Python, and its render.

    import mod
    m = mod.Module("rave 91")
    kick = m.sample("ST-01/BassDrum1")                  # a raw 8-bit sample from the ST-XX pack (~/Music/st-xx)
    p = m.pattern()
    p.put(0, 0, "C-2", kick)                            # row, channel, note, sample, effect (e.g. "C40")
    m.order = [p.index]
    m.write("out/song.mod"); mod.render("out/song.mod", "out/song.wav")

The samples are the ST-XX disks (Amiga Soundtracker instrument disks, 1987-1991, on Aminet; not in this repository).
Half are raw signed 8-bit PCM, half IFF 8SVX files (st_index.load reads both). st_index.py indexes the pack: the
pitch of every sample, its kind, its loop; tune=True plays a sample's notes in tune. render() plays the module with
libopenmpt through ffmpeg.
"""
import os
import struct
import subprocess

import numpy as np

PACK = os.path.expanduser(os.environ.get("ST_PACK", "~/Music/st-xx"))
NAMES = ["C-", "C#", "D-", "D#", "E-", "F-", "F#", "G-", "G#", "A-", "A#", "B-"]
# ProTracker's periods, finetune 0, from C-1 to B-3
PERIODS = [856, 808, 762, 720, 678, 640, 604, 570, 538, 508, 480, 453,
           428, 404, 381, 360, 339, 320, 302, 285, 269, 254, 240, 226,
           214, 202, 190, 180, 170, 160, 151, 143, 135, 127, 120, 113]
PAL = 7093789.2 / 2          # the Amiga's PAL clock: a period of 428 plays 8287 Hz (C-2)


def note_index(note):
    """"C-2" -> 12 (C-1 is 0, B-3 is 35)."""
    return NAMES.index(note[:2]) + 12 * (int(note[2]) - 1)


def note_name(i):
    return f"{NAMES[i % 12]}{i // 12 + 1}"


class Sample:
    def __init__(self, data, name, volume=64, finetune=0, loop=None):
        self.data = np.asarray(data, dtype=np.int8)[:131070]
        if len(self.data) % 2:
            self.data = self.data[:-1]
        self.name, self.volume, self.finetune, self.loop = name[:22], volume, finetune, loop
        self.index = 0             # 1..31, set by Module.sample()
        self.st = 0                # semitones added to every note written for it (tune=True: from st_index)


class Pattern:
    def __init__(self, index):
        self.index = index
        self.cells = [[(0, 0, 0, 0) for _ in range(4)] for _ in range(64)]

    def put(self, row, ch, note=None, sample=None, effect=None):
        """A cell. note: "C-2" (or None: no new note); sample: a Sample (or None); effect: "C40", "F06", "900"."""
        if note and sample and sample.st:
            note = note_name(note_index(note) + sample.st)
        period = PERIODS[note_index(note)] if note else 0
        s = sample.index if sample else 0
        e, p = (int(effect[0], 16), int(effect[1:], 16)) if effect else (0, 0)
        old = self.cells[row][ch]
        if not note and not sample and old != (0, 0, 0, 0):       # an effect added to a cell that has a note
            self.cells[row][ch] = (old[0], old[1], e, p)
            return
        self.cells[row][ch] = (period, s, e, p)

    def bytes(self):
        out = bytearray()
        for row in self.cells:
            for period, s, e, p in row:
                out += bytes([(s & 0xF0) | (period >> 8), period & 0xFF, ((s & 0x0F) << 4) | e, p])
        return bytes(out)


class Module:
    def __init__(self, title):
        self.title = title[:20]
        self.samples = []
        self.patterns = []
        self.order = []

    def sample(self, path, volume=64, loop=None, start=0, end=None, gain=1.0, name=None, tune=False):
        """A sample from the pack (a path under PACK; an IFF 8SVX file's BODY, not its header), or a numpy int8
        array. loop: (start, length) in bytes, True for the whole sample, or "auto" for the 8SVX header's loop;
        start/end trim it (bytes); gain scales it (clipped). tune: the written notes sound as written, by the
        index (st_index.csv: a transpose added to every note, and the finetune)."""
        row = None
        if isinstance(path, str):
            import st_index
            data, info = st_index.load(path)
            row = st_index.lookup(path)
            name = name or os.path.basename(path)
            if loop == "auto":
                loop = (info["loop_start"], info["loop_len"]) if info["loop_len"] else None
        else:
            data = path
        data = data[start:end]
        if gain != 1.0:
            data = np.clip(np.round(data.astype(float) * gain), -128, 127).astype(np.int8)
        if loop is True:
            loop = (0, len(data) - len(data) % 2)
        s = Sample(data, name or "sample", volume, loop=loop)
        if tune and row and row.get("transpose") not in (None, ""):
            s.st, s.finetune = int(row["transpose"]), int(row["finetune"])
        self.samples.append(s)
        s.index = len(self.samples)
        assert s.index <= 31, "31 samples at most"
        return s

    def pattern(self):
        p = Pattern(len(self.patterns))
        self.patterns.append(p)
        return p

    def write(self, path):
        out = bytearray(self.title.encode("ascii", "replace").ljust(20, b"\0"))
        for i in range(31):
            if i < len(self.samples):
                s = self.samples[i]
                ls, ll = (s.loop[0] // 2, max(1, s.loop[1] // 2)) if s.loop else (0, 1)
                out += s.name.encode("ascii", "replace").ljust(22, b"\0")
                out += struct.pack(">HBBHH", len(s.data) // 2, s.finetune & 0x0F, s.volume, ls, ll)
            else:
                out += b"\0" * 22 + struct.pack(">HBBHH", 0, 0, 0, 0, 1)
        out += bytes([len(self.order), 127])
        out += bytes(self.order + [0] * (128 - len(self.order)))
        out += b"M.K."
        for p in self.patterns:
            out += p.bytes()
        for s in self.samples:
            out += s.data.tobytes()
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(out)
        return path


def render(src, dst, seconds=None, bitrate="256k", rate=None):
    """The module played by libopenmpt (ffmpeg), as WAV or MP3 (by the extension); bitrate: the MP3's ("320k"),
    rate: the output sample rate (default libopenmpt's 48 kHz; 44100 for a CD)."""
    cmd = ["ffmpeg", "-loglevel", "error", "-y", "-i", src]
    if seconds:
        cmd += ["-t", str(seconds)]
    if rate:
        cmd += ["-ar", str(rate)]
    if dst.endswith(".mp3"):
        cmd += ["-b:a", bitrate]
    subprocess.run(cmd + [dst], check=True)
    return dst


def pitch(path, rate=PAL / 428):
    """The fundamental of a sample played at C-2 (8287 Hz), in semitones above C (0..11.99), and its Hz; from the
    autocorrelation of its loudest stretch. For tuning a melodic sample: play it that many semitones lower."""
    x = np.fromfile(os.path.join(PACK, path), dtype=np.int8).astype(float)
    i = int(np.argmax(np.convolve(np.abs(x), np.ones(512), "same")))
    seg = x[max(0, i - 1024):i + 1024]
    seg = seg - seg.mean()
    ac = np.correlate(seg, seg, "full")[len(seg) - 1:]
    lo, hi = int(rate / 1000), int(rate / 40)         # 40 Hz .. 1 kHz
    lag = lo + int(np.argmax(ac[lo:hi]))
    f = rate / lag
    semis = 12 * np.log2(f / 16.3516) % 12           # above C
    return semis, f


# ---------------------------------------------------------------- making samples
C3_RATE = PAL / 214           # a sample plays at 16 574 Hz on C-3: make samples at this rate, trigger them on C-3


def int8(x, peak=.98):
    """float audio -> a signed 8-bit sample at `peak` of full scale (with a little dither)."""
    x = np.asarray(x, dtype=float)
    x = x / (np.abs(x).max() + 1e-9) * peak * 127
    return np.clip(np.round(x + np.random.default_rng(1).uniform(-.5, .5, len(x))), -128, 127).astype(np.int8)


def mix(*samples, peak=.97):
    """Samples summed into one (a kick and a clap on one channel)."""
    n = max(len(s) for s in samples)
    y = np.zeros(n)
    for s in samples:
        y[:len(s)] += np.asarray(s, dtype=float)
    return int8(y, peak)


def stack(path, notes, seconds=.9, peak=.95):
    """A sample from the pack played at several notes at once (MIDI) as one sample to trigger on C-3: a real
    chord on one channel. Its pitch comes from the index (st_index.csv, f0 at C-2)."""
    import st_index
    x, _ = st_index.load(path)
    f0 = float(st_index.lookup(path)["f0"])
    x = x.astype(float)
    t = np.arange(int(seconds * C3_RATE))
    y = np.zeros(len(t))
    for m in notes:
        step = 440 * 2 ** ((m - 69) / 12) / (f0 * 2)          # on C-3 the sample runs twice as fast as on C-2
        idx = t * step
        ok = idx < len(x) - 1
        i = idx[ok].astype(int)
        fr = idx[ok] - i
        y[:ok.sum()] += x[i] * (1 - fr) + x[i + 1] * fr
    return int8(y, peak)


def phrases(wav, bpm, bars_each=2, count=4, tail_bars=.5, highpass=120, start_bar=0, gain_ref=None, rate=None,
            offset=0.0):
    """A vocal stem (WAV on the beat grid) cut into `count` phrases of `bars_each` bars from `start_bar`, at
    16 574 Hz: triggered on C-3 each keeps its pitch and tempo. One gain for all, so they keep their balance
    (gain_ref: a peak to share with other calls on the same stem). rate: another sample rate, e.g. PAL / 428
    (8 287 Hz: trigger on C-2; half the bytes, an Amiga's dull top). offset: seconds from the file's start to its
    first downbeat (measure it: an ACE-Step master is not always on 0, nor at the tempo it was asked for)."""
    rate = rate or C3_RATE
    import wave
    from scipy import signal
    if not os.path.exists(wav):
        name = os.path.basename(wav).split("_")[0].replace("-", "_")
        bars = os.path.basename(wav).split("-preview")[1].split("-solovox")[0] if "-preview" in wav else "a-b"
        raise SystemExit(f"{wav} is not there (renders/scratch is cleaned up): render the stem again in code/ with "
                         f"SOLO=vox PREVIEW={bars} .venv/bin/python {name}.py")
    with wave.open(wav) as w:
        sr, ch, n = w.getframerate(), w.getnchannels(), w.getnframes()
        x = np.frombuffer(w.readframes(n), "<i2").astype(float).reshape(-1, ch).mean(1) / 32768
    up, down = int(round(rate * 2)), sr * 2
    g = np.gcd(up, down)
    y = signal.resample_poly(x, up // g, down // g)
    y = signal.sosfilt(signal.butter(2, highpass, "high", fs=rate, output="sos"), y)
    bar = 240 / bpm
    out = []
    for k in range(count):
        a = int((offset + (start_bar + bars_each * k) * bar) * rate)
        b = int((offset + (start_bar + bars_each * (k + 1) + (tail_bars if k == count - 1 else 0)) * bar) * rate)
        seg = y[max(a, 0):b].copy()
        if a < 0:                                        # before the file's start: silence
            seg = np.concatenate([np.zeros(-a), seg])
        f = int(.01 * rate)
        seg[:f] *= np.linspace(0, 1, f)
        seg[-f:] *= np.linspace(1, 0, f)
        out.append(seg)
    peak = gain_ref or max(np.abs(s).max() for s in out)
    return [(s / peak * 127 * .98).round().clip(-128, 127).astype(np.int8) for s in out]


def gabber_kick(seconds=.32, drive=4.0):
    """A hardcore kick made here: a sine sweeping from 170 Hz down to 50, driven hard into tanh, and a click; for
    C-3. The 1991-93 sound before the full gabber distortion."""
    R = C3_RATE
    t = np.arange(int(seconds * R)) / R
    f = 50 + 120 * np.exp(-t / .025)
    body = np.sin(2 * np.pi * np.cumsum(f) / R) * np.exp(-t / .16)
    click = np.random.default_rng(7).standard_normal(len(t)) * np.exp(-t / .0015) * .6
    return int8(np.tanh(drive * (body + click)), .97)


def hoover(seconds=1.6, hz=261.63):
    """A hoover made here: three detuned saws and a sub saw an octave down, scooping up two semitones in 60 ms,
    a little filtered; C (C4) on C-3. Loop it over its body: loop=(0.3 s, the rest)."""
    from scipy import signal
    R = C3_RATE
    t = np.arange(int(seconds * R)) / R
    scoop = 2 ** (-2 / 12 * np.exp(-t / .03))
    y = np.zeros(len(t))
    for det, a in ((-.012, .6), (0, 1.0), (.013, .6), (-.5, .7)):        # .5: the sub, an octave down
        f = hz * (1 + det) * scoop if det > -.4 else hz / 2 * scoop
        ph = np.cumsum(f / R)
        y += a * (2 * (ph % 1) - 1)
    y = signal.sosfilt(signal.butter(2, 5500, fs=R, output="sos"), y)
    return int8(y * np.minimum(t / .004, 1), .9)


def beat_near(wav, t, bpm, window=6.0, lo=40, hi=120):
    """The time (s) of the kick beat nearest to t in a stem with drums: the phase of its kick onsets folded on the
    beat, in a window around t. A generated song (ACE-Step) drifts a little from the tempo it was asked for: align
    each cut on its own instead of trusting one offset for the whole song."""
    import wave
    from scipy import signal
    with wave.open(wav) as w:
        sr, ch = w.getframerate(), w.getnchannels()
        w.setpos(max(0, int((t - window / 2) * sr)))
        t0 = max(0.0, t - window / 2)
        x = np.frombuffer(w.readframes(int(window * sr)), "<i2").astype(float).reshape(-1, ch).mean(1)
    b = signal.sosfilt(signal.butter(4, [lo, hi], btype="band", fs=sr, output="sos"), x)
    h = sr // 1000
    v = np.log(np.sqrt(np.add.reduceat(b ** 2, np.arange(0, len(b) - h, h)) / h) + 1e-6)
    o = np.maximum(np.diff(v), 0)
    P = 60 / bpm
    tt = t0 + np.arange(len(o)) / 1000
    ph = (np.angle(np.sum(o * np.exp(2j * np.pi * tt / P))) / (2 * np.pi) * P) % P
    k = np.round((t - ph) / P)
    return float(ph + k * P)
