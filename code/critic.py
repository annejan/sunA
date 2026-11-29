#!/usr/bin/env python3
"""A second reader for our lyrics: a large language model on the NPU (FastFlowLM) checks rhyme, meter, story and
singability before the user hears a take. The user's notes on lyrics so far: "rijmelarij van lik m'n vestje"
(doggerel) and "het verhaal is nog niet echt cohesive" (Lego Op De Vloer, 21 November).

critic.py LYRICS.txt [--genre "Dutch children's song"] [--lang nl] [--model qwen3.6-moe:35b-a3b]

Needs a FastFlowLM server: flm serve qwen3.6-moe:35b-a3b --asr 1 --port 52627 (the 35B needs the NPU to itself:
with another flm server running it fails with "DRM_IOCTL_AMDXDNA_CREATE_HWCTX ... Invalid argument").
"""
import json
import os
import re
import subprocess
import sys

URL = os.environ.get("CRITIC_URL", "http://127.0.0.1:52627/v1/chat/completions")
MODEL = os.environ.get("CRITIC_MODEL", "qwen3.6-moe:35b-a3b")
SYSTEM = """You are a strict lyrics editor for songs that will be sung by an AI singer. Judge the lyrics you get, in
the language they are written in. Be concrete and short. Report:
1. Meter: the syllable count of every line, and the lines that break the pattern of their section.
2. Rhyme: the rhyme scheme per section; forced rhymes, weak rhymes (the same word), and doggerel (cheap, sing-song
   rhymes that sound like a nursery joke when the song is not one).
3. Story: does every verse follow from the one before, is there a clear chain of cause and effect, does the end pay
   off the beginning? Name each break.
4. Singability: words that are hard to sing or easy to mishear (short words on long notes, consonant clusters,
   homophones), and lines that are too long to sing in one breath.
5. The three best fixes, each as the old line and a rewritten line that keeps the meter and the rhyme.
End with a score from 1 to 10."""


def ask(lyrics, genre="", lang="", model=MODEL, max_tokens=1500):
    msg = (f"Genre: {genre}\nLanguage: {lang}\n\n" if genre or lang else "") + "Lyrics:\n" + lyrics
    body = json.dumps({"model": model, "max_tokens": max_tokens, "temperature": .3,
                       "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": msg}]})
    r = subprocess.run(["curl", "-s", "-m", "900", URL, "-H", "Content-Type: application/json", "-d", body],
                       capture_output=True, text=True)
    try:
        text = json.loads(r.stdout)["choices"][0]["message"]["content"]
    except (ValueError, KeyError):
        raise SystemExit(f"no answer from {URL} ({r.stdout[:200]}): start it with: flm serve {model} --asr 1 "
                         f"--port 52627")
    return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("lyrics")
    ap.add_argument("--genre", default="")
    ap.add_argument("--lang", default="")
    ap.add_argument("--model", default=MODEL)
    a = ap.parse_args()
    print(ask(open(a.lyrics, encoding="utf-8").read(), a.genre, a.lang, a.model))
