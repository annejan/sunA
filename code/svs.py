#!/usr/bin/env python3
"""Our notes sung directly by SoulX-Singer SVS (score control), in the voice of a human-sounding reference.

The route the user liked (29 November: "dit klinkt wel goed"): we write the melody and the words as in every song
script (token lines: one token a sixteenth, "-" holds, "." rests; words one per note, "+" carries a word over the
next note); an ACE-Step a cappella take gives the voice (the voice menu, renders/ace/takes/menu: house-diva,
eurodance-diva, soul-man, crooner, ...); SoulX-Singer sings our score in that voice. No Lem, no conversion: Whisper
heard every word of Keep Alive's chorus. Singer D as the reference was "rather robotic" (the output takes the
reference's sound and delivery).

svs.py ref TAKE.wav NAME [--seconds 10]      a reference from an a cappella take (words via Whisper, phonemes from
                                              CMUdict, each word's pitch from its f0): renders/svs/refs/NAME.wav/.json
svs.py sing NAME OUT.wav --bpm 118 --lines "Bb4 - - - A4 ...|..." --words "keep alive + I'm still here|..."

    import svs
    y, sr = svs.sing("house-diva", [(line, words), ...], bpm=118)      # mono, 24 kHz

Needs: audio.cpp's source build with soulx_singer (~/Projects/audiocpp-src/build), the SVS GGUF
(~/Projects/audiocpp-models/SoulX-Singer-GGUF), CMUdict (~/Projects/audiocpp-models/SoulX-Singer-source/cmudict.dict,
cmusphinx, BSD). The GPU: about 2 s of compute a second of singing; it ran clean on 17 s (unlike BS-RoFormer).
"""
import json
import os
import subprocess
import sys
import tempfile
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REFS = os.path.join(HERE, "renders", "svs", "refs")
CLI = os.path.expanduser("~/Projects/audiocpp-src/build/bin/audiocpp_cli")
MODEL = os.path.expanduser("~/Projects/audiocpp-models/SoulX-Singer-GGUF/soulx-singer-q8_0.gguf")
CMUDICT = os.path.expanduser("~/Projects/audiocpp-models/SoulX-Singer-source/cmudict.dict")
LOCK = os.path.join(HERE, "renders", ".gpu.lock")
BACKEND = os.environ.get("SVS_BACKEND", "vulkan")    # SVS_BACKEND=cpu: no iGPU
SR = 24000
NAMES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
_CMU = None


def cmu(word):
    """A word's ARPAbet phonemes in SoulX's form ("en_N-AH1-TH-IH0-NG"), or None."""
    global _CMU
    if _CMU is None:
        _CMU = {}
        for line in open(CMUDICT, encoding="utf-8"):
            w, *ph = line.split("#")[0].split()
            if "(" not in w:
                _CMU.setdefault(w, ph)
    w = word.lower().strip(".,!?\"")
    ph = _CMU.get(w) or _CMU.get(w.replace("'", ""))
    return "en_" + "-".join(ph) if ph else None


def syllables(phonemes):
    """ARPAbet phonemes split into syllables: each vowel (a digit) with the consonants before it; between two vowels
    the last consonant opens the next syllable, the rest close the one before; a word's last consonants close it."""
    vowels = [i for i, p in enumerate(phonemes) if p[-1].isdigit()]
    if len(vowels) < 2:
        return [phonemes]
    cuts = [0] + [max(vowels[k] - 1, vowels[k - 1] + 1) if vowels[k] - vowels[k - 1] > 1 else vowels[k]
                  for k in range(1, len(vowels))] + [len(phonemes)]
    return [phonemes[a:b] for a, b in zip(cuts, cuts[1:])]


def phoneme_of(w):
    """A note's phonemes in SoulX's form: a word ("seven") or one syllable of it ("seven~1~2": the second of two)."""
    if w and "~" in w:
        word, i, n = w.split("~")
        syl = syllables(cmu(word)[3:].split("-"))
        if len(syl) != int(n):
            raise SystemExit(f"{word!r} has {len(syl)} syllables in CMUdict ({syl}), the score gives it {n}")
        return "en_" + "-".join(syl[int(i)])
    return cmu(w) if w else "<SP>"


def midi_of(tok):
    pc, i = NAMES[tok[0]], 1
    if tok[i] in "#b":
        pc += 1 if tok[i] == "#" else -1
        i += 1
    return 12 * (int(tok[i:]) + 1) + pc


def score(lines, bpm, lead=0.0):
    """[(seconds, midi or 0, word or None, type)] from (token line, words) pairs, `lead` seconds of rest first.
    type: 1 a rest, 2 a word's first note, 3 a word's next note ("+")."""
    step = 60 / bpm / 4
    out = [(lead, 0, None, 1)] if lead else []
    for line, words in lines:
        toks, ws, wi, cur, k = line.split(), words.split(), 0, None, 0
        while k < len(toks):
            n = 1
            while k + n < len(toks) and toks[k + n] == "-":
                n += 1
            if toks[k] == ".":
                m = 1
                while k + m < len(toks) and toks[k + m] == ".":
                    m += 1
                out.append((m * step, 0, None, 1))
                k += m
                continue
            w = ws[wi]
            wi += 1
            if w != "=" and wi < len(ws) and ws[wi] == "=":     # "seven =": the word's syllables on the next notes
                n_syl = 1 + next((j for j, x in enumerate(ws[wi:]) if x != "="), len(ws) - wi)
                syl, cur = 0, w
                w = f"{w}~0~{n_syl}"
            elif w == "=":
                syl += 1
                w = f"{cur}~{syl}~{n_syl}"
            if w == "+":
                out.append((n * step, midi_of(toks[k]), cur, 3))
            else:
                cur = w if "~" not in w else cur
                out.append((n * step, midi_of(toks[k]), w, 2))
            k += n
    return out


def metadata(notes, f0=None, name="seg"):
    """SoulX's metadata (one segment) from score() notes; f0 at 50 frames a second, or zeros (score control)."""
    for _, _, w, _ in notes:
        if w and not cmu(w.split("~")[0]):
            raise SystemExit(f"not in CMUdict: {w!r} (spell it as it sounds)")
    total = sum(d for d, _, _, _ in notes)
    f0 = f0 if f0 is not None else np.zeros(int(total * 50))
    return [{"index": name, "language": "English", "time": [0, round(total * 1000)],
             "duration": " ".join(f"{d:.3f}" for d, _, _, _ in notes),
             "text": " ".join(w.split("~")[0] if w else "<SP>" for _, _, w, _ in notes),
             "phoneme": " ".join(phoneme_of(w) for _, _, w, _ in notes),
             "note_pitch": " ".join(str(m) for _, m, _, _ in notes),
             "note_type": " ".join(str(t) for _, _, _, t in notes),
             "f0": " ".join(f"{v:.1f}" for v in f0)}]


def _read(path):
    with wave.open(path) as w:
        sr, ch = w.getframerate(), w.getnchannels()
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float).reshape(-1, ch).mean(1) / 32768
    return x, sr


def _write(path, y, sr=SR):
    with wave.open(path, "wb") as o:
        o.setnchannels(1)
        o.setsampwidth(2)
        o.setframerate(sr)
        o.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())


def make_ref(take, name, seconds=10.0):
    """A reference from an a cappella take whose words Whisper can hear: renders/svs/refs/<name>.wav and .json.
    Each word one note at the median of its f0; the gaps as rests; cut at a gap after about `seconds`."""
    import pyworld as pw
    from faster_whisper import WhisperModel
    from scipy import signal
    x, sr = _read(take)
    y = signal.resample_poly(x, SR, sr)
    m = WhisperModel("base.en", device="cpu", compute_type="int8")
    segs, _ = m.transcribe(signal.resample_poly(y, 2, 3).astype(np.float32), language="en", word_timestamps=True,
                           condition_on_previous_text=False, temperature=0.0)
    words = [(w.start, w.end, w.word.strip()) for s in segs for w in s.words]
    f0, t = pw.harvest(np.ascontiguousarray(y), SR, f0_floor=70, f0_ceil=1000, frame_period=20)
    notes, pos, kept = [], 0.0, []
    for a, b, w in words:
        if not cmu(w):
            continue
        if b > seconds and kept:
            break
        if a - pos > .08:
            notes.append((a - pos, 0, None, 1))
        sel = (t >= a) & (t < b) & (f0 > 0)
        pitch = int(round(69 + 12 * np.log2(np.median(f0[sel]) / 440))) if sel.any() else 0
        notes.append((b - a, pitch, w, 2))
        kept.append(w)
        pos = b
    notes.append((.1, 0, None, 1))
    end = pos + .1
    os.makedirs(REFS, exist_ok=True)
    base = os.path.join(REFS, name)
    json.dump(metadata(notes, f0[:int(end * 50)], name), open(base + ".json", "w"))
    z = y[:int((end + .05) * SR)]
    _write(base + ".wav", z / (np.abs(z).max() + 1e-9) * .9)
    return base, " ".join(kept)


def sing(ref, lines, bpm, lead=0.0, seed=2026):
    """Our score (score() lines) sung in the reference's voice: (mono audio, 24000)."""
    base = os.path.join(REFS, ref)
    with tempfile.TemporaryDirectory() as d:
        tgt, out = os.path.join(d, "target.json"), os.path.join(d, "out.wav")
        json.dump(metadata(score(lines, bpm, lead), None, "target"), open(tgt, "w"))
        r = subprocess.run(["flock", LOCK, CLI, "--task", "gen", "--family", "soulx_singer", "--model", MODEL,
                            "--backend", BACKEND, "--threads", "8", "--voice-ref", base + ".wav",
                            "--request-option", f"reference_metadata_file={base}.json",
                            "--request-option", f"target_metadata_file={tgt}", "--request-option", "control=score",
                            "--request-option", f"seed={seed}", "--out", out], capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(f"SoulX SVS failed: {r.stderr[-400:]}")
        return _read(out)


def render_notes(ref, notes, sr_out, seed=2026, max_chunk=16.0, min_gap=.5, level=.12):
    """A whole part on the song's timeline: notes as ds.Part keeps them, [(t, midi, seconds, word or "+")], sung in
    pieces (cut at gaps of at least min_gap s, at most about max_chunk s: long inputs are risky on this GPU), each
    placed at its time; the sung stretches brought to `level` RMS (like ds.Part.render). Mono at sr_out."""
    from scipy import signal
    ns = sorted(notes)
    chunks, cur = [], []
    for n in ns:
        if cur:
            end = cur[-1][0] + cur[-1][2]
            if n[0] - end >= min_gap and end - cur[0][0] >= max_chunk:
                chunks.append(cur)
                cur = []
        cur.append(n)
    if cur:
        chunks.append(cur)
    total = max(t + d for t, _, d, _ in ns) + 1.0
    y = np.zeros(int(total * sr_out))
    for ch in chunks:
        t0, cursor, sc, word = ch[0][0], ch[0][0], [], None
        for t, m, d, w in ch:
            if t - cursor > .005:
                sc.append((t - cursor, 0, None, 1))
            d = d - max(0.0, cursor - t)
            if w == "+":
                sc.append((d, m, word, 3))
            else:
                word = w
                sc.append((d, m, w, 2))
            cursor = t + d
        sc.append((.15, 0, None, 1))
        base = os.path.join(REFS, ref)
        with tempfile.TemporaryDirectory() as tmp:
            tgt, out = os.path.join(tmp, "t.json"), os.path.join(tmp, "o.wav")
            json.dump(metadata(sc, None, "chunk"), open(tgt, "w"))
            r = subprocess.run(["flock", LOCK, CLI, "--task", "gen", "--family", "soulx_singer", "--model", MODEL,
                                "--backend", BACKEND, "--threads", "8", "--voice-ref", base + ".wav",
                                "--request-option", f"reference_metadata_file={base}.json",
                                "--request-option", f"target_metadata_file={tgt}",
                                "--request-option", "control=score", "--request-option", f"seed={seed}",
                                "--out", out], capture_output=True, text=True)
            if r.returncode:
                raise RuntimeError(f"SoulX SVS failed at {t0:.1f} s: {r.stderr[-300:]}")
            z, sr = _read(out)
        z = signal.resample_poly(z, sr_out, sr)
        i = int(t0 * sr_out)
        y[i:i + len(z)] += z[:len(y) - i]
        print(f"svs {ref} seed {seed}: {t0:6.1f}-{cursor:6.1f} s", flush=True)
    env = np.sqrt(np.convolve(y ** 2, np.ones(2048) / 2048, "same"))
    sung = env > .1 * env.max()
    rms = np.sqrt(np.mean(y[sung] ** 2)) if sung.any() else 1.0
    return y * (level / (rms + 1e-9))


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["ref", "sing"])
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--seconds", type=float, default=10.0)
    ap.add_argument("--bpm", type=float)
    ap.add_argument("--lines")
    ap.add_argument("--words")
    ap.add_argument("--lead", type=float, default=0.0)
    ap.add_argument("--seed", type=int, default=2026)
    a = ap.parse_args()
    if a.cmd == "ref":
        base, heard = make_ref(a.a, a.b, a.seconds)
        print(base + ".wav:", heard)
    else:
        y, sr = sing(a.a, list(zip(a.lines.split("|"), a.words.split("|"))), a.bpm, a.lead, a.seed)
        _write(a.b, y / (np.abs(y).max() + 1e-9) * .9, sr)
        print(a.b, round(len(y) / sr, 2), "s")
