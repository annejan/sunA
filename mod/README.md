# MOD music

ProTracker modules (M.K., 4 channels, 31 samples) written from Python, with the ST-XX sample disks (the Amiga
Soundtracker instrument disks, 1987-1991, from Aminet) in `~/Music/st-xx` (`ST_PACK` to move it). The samples are
not in this repository; the modules (`out/`, not in git) carry them.

| File | What |
|---|---|
| `mod.py` | the writer: `Module`, `sample()`, `pattern()`, `put(row, ch, note, sample, effect)`, `write()`, and `render()` (libopenmpt through ffmpeg, to WAV or MP3) |
| `st_index.py`, `st_index.csv` | the index of all 10 646 samples: kind, pitch (note at C-2 and how sure), tonal or noisy, percussive or held, length, loudness, the 8SVX header's rate and loop, and the transpose and finetune that put it in tune |
| `floppy_hardcore.py` | early rave (1991), 134 BPM, A minor: break, bass, M1 piano arpeggios, orchestra hits |
| `minor_disk.py` | an Amiga demo tune, 125 BPM, A minor: drums on one channel, bass, arpeggio chords, a lead with vibrato; a B part, fills, the theme an octave up (a half-length copy of the sample: notes end at B-3), a last chord |
| `can_you_tell_mod.py` | Can You Tell? as eurodance MOD (136 BPM, C minor): our own chorus vocals (Lem in the Qwen diva) as 8-bit phrases, a kick+clap sample, stacked M1 piano chords |
| `rhythm_of_the_badge_mod.py` | The Rhythm Of The Badge as MOD (134 BPM, E minor): our diva, a hoover made here as a sample playing the song's 3-3-2 riff with an octave dive (2xx), piano chords |
| `sloperator_mod.py` | Sloperator (ACE-Step) as MOD for the Boozedrome limits (4 channels, PT2.3D, at most 500 kB and 3 min): the XL vocals and ACE-Step's own SFT band, split off (stems/, not in git), as samples cut from quiet to quiet; our kick (gabber_kick) and hoover only where ACE-Step's band is silent |
| `flash_the_c6_mod.py` | Flash The C Six as MOD (174 BPM, F minor, 2:14, 491 kB, made on the CPU only): the song's Piper shouts (17 phrases, the 666 hook in the last bar of every riot), a driven gabber kick, ST-66's jungle loop with stutters, a noise guitar, a siren and a one-cycle chip square for arpeggios (all made here), ProTracker 2 effects as glitches (E93, 7xy, 0xy, 4xy, Axy, 2xx; no EEx freezes: they read as silences), and a boot loop of shrinking retriggers into "Told you." and a gabber roll into the outro (v3: "Told you." alone after the end felt unconnected) |
| `qtpass_party_mod.py` | QtPass 2.0, the party (MOD mix): the happy rave of the QtPass 2.0 film (../qtpass-world-v2/audio.py) at 144 BPM in B minor and D (2:03, 224 kB, CPU only; its kit is now rave.py): its riff, anthem, third phrase, pause menu and stab rhythm, no vocals (v1's vocoder robot out: "without the singing, with more music, it is better"); a looped detuned-saw lead, a hoover drop, the chip crickets; the last drop a tone higher |
| `rave.py` | a happy-rave kit (from qtpass_party_mod.py): `Kit(m, chords).pattern(chords)` and `.line()`. `style="rave"` (QtPass): a round kick with clap, ST-61's open hat, an offbeat bass, M1 piano chords, a looped detuned-saw lead and a pluck, a hoover, the chip square's arpeggios. `style="hardcore"` (LGTM v6): the kick equally loud on all four beats (one tanh curve for kick, kick+clap and kick+crash; `mod.mix` had turned the kick down 4.4 dB under the clap), an open hat made here (ST-61 is a low thump) inside one offbeat bass sample a chord on its low root (G1 to F#2), the kick on channel 2 and the bass on channel 1, a snare roll for `roll=True` |
| `lgtm_mod.py` | LGTM as MOD (happy hardcore, 170 BPM, D major, 1:39, 426 kB, made without the iGPU): SoulX SVS vocals sung on the CPU, two bars a line, a note a syllable, mostly eighths, a held note and air at each line's end, "L G T M" on quarter notes (v1, a word a quarter note: "everything but the lyrics landed"; v2, a bar a line in sixteenths: "way too rushed"), at 11 084 Hz (F-2: eight bars fit one sample), glued into the band (v3: "too separated from the rest"): band-limited to 160-5000 Hz, 3:1 compression, saturation, a dotted-eighth echo and room.py's reverb baked into the samples, volume 52; the piano quieter under the voice, no chip arpeggios under it; rave.py's kit, a hoover drop. v6, from a measured diagnosis (five lenses, each checked by a skeptic): rave.py's hardcore kit, a snare-roll build before each chorus, kick+crash on the downbeats, the sung "L G T M" at the start of each drop half, chips in the second halves, the verse on held chords so the chorus lifts, no outro after the last hook, each vocal's click removed, the first "L" replaced by line 4's on-grid one; -14.4 dB RMS (C6: -15.9). v7, from a second review: the bass+hat samples on A-3 (27.9 kHz) so the hat reaches 12 kHz (at C-3 it stopped at 7.5 kHz: offbeats +1.7 dB over the kick click above 5 kHz, now +8.6), the drops open on the lead, the hoover drop before a last chorus whose hook the supersaw doubles an octave up (the brightest section, last); 1:28, 463 kB |
| `lgtm_versions/` (in out/) | every LGTM render kept: v5, v6, v7 |
| `works_on_my_machine_mod.py` | Works On My Machine (big beat, 132 BPM, E minor, 1:31, 491 kB, 30 November): the first MOD with Stable Audio 3 Small (the break and the one-shots: crash, air horn, crowd, riser, scratch, horn stab; on the CPU, about realtime). The vocals (v2) are shouted, as big beat samples them: a gospel preacher designed in words for Qwen3-TTS VoiceDesign, and Maya1's angry man for "Ship it!", picked by ear from a seven-voice audition over the drop; at 14 kHz (A-2), tanh-driven, a dotted-eighth echo. v1 (womm_versions/) had a sung diva, SoulX SVS sung again by YingMusic-Singer-Plus: "klinkt nog erg matig". The break is stretched so a sixteenth is 1792 bytes (9xx offsets land on the grid; finetune -7 on C-3), tanh-crushed; an acid bass made here (a saw through a resonant state-variable filter, three brightnesses, accents, 3xx slides); a snare roll from the break's snare slice, a stuttered "it, it, it works" and four "Ship it!"s over the roll |
| `womm_versions/` (in out/) | every Works On My Machine render kept |
| `jos_mod.py` | Jos, Ruim Je Step Op (Dutch children's carnival song with cartoon violence, 140 BPM, D major with the carnival's C, 1:50, 480 kB, 30 November): ACE-Step's vocals (gag.py, seed 1, CFG 7; Whisper heard every word) split off with Mel-Band RoFormer, at 6 593 Hz (G#1) so the whole story fits under 500 kB, each take cut at its quietest points and triggered up to a beat early for the pickups (the song written on one timeline of rows, then cut into patterns); our oompah band on ACE-Step's chords (chroma of its band and voice, averaged over the three verses, choruses and two bridges): a tuba made here on 1 and 3, a musette accordion (three reeds a note, +-12 cents) on 2 and 4 and the chorus offbeats, stomping drums; Stable Audio 3 slapstick at the story's moments (wheels, crash, splat on the cake, slide whistle, boing on "op z'n kop", bonk, party horn) |
| `jos_versions/` (in out/) | every Jos render kept |
| `break_test.py`, `bass_test.py` | auditions: breaks and basses from the pack |

```sh
../code/.venv/bin/python st_index.py build                              # about 2 seconds, 16 processes
../code/.venv/bin/python st_index.py find --cat piano --tonal --max 10    # the clearest pianos first
../code/.venv/bin/python st_index.py find --cat bass --note C --min-conf 40
../code/.venv/bin/python st_index.py show "ST-44/m1piano8'"
../code/.venv/bin/python floppy_hardcore.py                              # out/floppy_hardcore.mod and .mp3
```

- `m.sample(path, tune=True)`: the notes you write sound as written (the index's transpose and finetune). Without
  it a sample plays at its own pitch: the M1 piano on ST-44 sounds F# at C-2, so every chord came out a tritone off.
- Half the pack is IFF 8SVX (a header, then the audio): `st_index.load` reads both kinds, so no header plays as a
  click. `loop="auto"` takes the 8SVX header's loop.
- `rate` is the 8SVX header's sample rate (IFF files only; raw files have no header). `bandwidth` is measured for
  every sample: Hz below which 99 % of its energy lies, played at C-2 (at most 4143); `find --min-bw 3000` keeps the
  bright ones. `render(..., bitrate="320k", rate=44100)` sets the MP3's bitrate and the output rate.
- Making samples (`mod.py`): `int8()`, `mix()` (two sounds on one channel), `stack(path, notes)` (a chord from one
  pack sample, at the index's pitch), `phrases(wav, bpm)` (a rendered vocal stem cut into 2-bar phrases at 16 574 Hz:
  triggered on C-3 they keep pitch and tempo; render the stem with `SOLO=vox PREVIEW=a-b` in code/).
- An ACE-Step song is not on the tempo it was asked for, nor on its own grid (Sloperator: asked 136, measured 133.94
  BPM; the first downbeat 102 ms in, drifting): measure it before cutting it into a module, and do not lay our drums
  over its band (v4: "the rhythms go over each other, without coherence").
- A looped sample (`loop="auto"`) rings until something stops it: a pattern without that part needs `C00` (volume 0)
  on its channel, or its last note hangs on (Minor Disk v1, "a tone hangs from 1:32").
- Drums (kick, snare, hat, cymbal, tom, perc, break) get no tuning: their pitch is not a note.
- The categories are a guess: the name first (English, German and Dutch names of the time), then the sound.
- Tempo: speed 6 (`F06`) and the BPM (`F86` is 134). A break plays one bar when its length matches: break004 at B-2
  is one bar at 134 BPM. `9xx` starts a sample xx*256 bytes in (chops, snare rolls); `0xy` is the arpeggio chord.
