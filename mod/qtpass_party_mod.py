#!/usr/bin/env python3
"""QtPass 2.0, the party (MOD mix): the happy 90s rave of the QtPass 2.0 film (../qtpass-world-v2/audio.py) as a
ProTracker module, 144 BPM, B minor and D, 4 channels, within the Boozedrome MOD limits. Made on the CPU only.

qtpass_party_mod.py   writes out/qtpass_party_mod.mod and .mp3

The film song's own notes: its vi IV I V (Bm G D A), the piano riff, the anthem, the third phrase that climbs to the
seventh, the pause menu's chords and the rave piano's stab rhythm. No vocals (v1 had the film's vocoder robot; the user:
"without the singing, with more music, it is better"). The last drop goes a tone higher, as the
film's third drop does. The sounds are rave.py's kit (made there, except the M1 piano, ST-44, and the open hat, ST-61):
  channel 1: a round rave kick (mod.gabber_kick, driven softly) with a clap on 2 and 4, an open hat on the offbeats
  channel 2: the offbeat bass, a filtered saw
  channel 3: M1 piano chords on the stab rhythm, or the chip square's arpeggios (the "crickets" of Flash The C Six)
  channel 4: the lead: a pluck for the riff, a looped detuned saw for the anthem, a hoover
"""
import os

import mod
import rave
from rave import LEAD_BASE, HOOVER_BASE, BASS_BASE, note, midi

CHORDS = ["Bm", "G", "D", "A", "C#m", "E", "B", "Gmaj7", "A6", "F#m7", "Bm7"]
m = mod.Module("qtpass 2.0 party")
K = rave.Kit(m, CHORDS)
KICK, KICKCLAP, HAT, LEAD, PLUCK, HOOVER = K.kick, K.kickclap, K.hat, K.lead, K.pluck, K.hoover
BASS, PIANO = K.bass_smp, K.piano_smp
line = K.line


# ---- the film song's notes
P = ["Bm", "G", "D", "A"]
UP = {"Bm": "C#m", "G": "A", "D": "E", "A": "B"}            # a tone higher
RIFF = ["D6 . . B5 . . F#5 . B5 . . C#6 . . D6 .", "B5 . . G5 . . D5 . G5 . . A5 . . B5 .",
        "A5 . . F#5 . . D5 . F#5 . . G5 . . A5 .", "C#6 . . A5 . . E5 . A5 . . B5 . . C#6 ."]
ANTHEM = ["F#5 - - D5 F#5 - A5 -", "G5 - - - - - D5 E5", "F#5 - - D5 F#5 - A5 -", "E5 - - - C#5 - E5 -",
          "F#5 - - D5 F#5 - B5 -", "D6 - - - B5 - A5 G5", "A5 - - - F#5 - D5 -", "E5 - - - - - . ."]
THIRD = ["B5 - - G5 B5 - D6 -", "F#6 - - D6 F#6 - D6 E6", "E6 - - - - - F#6 G6"]
MENU = [("Gmaj7", "F#5 . . D5 . . B4 . . . A4 . B4 . D5 ."), ("A6", "E5 . . C#5 . . A4 . . . F#4 . A4 . C#5 ."),
        ("F#m7", "C#5 . . A4 . . F#4 . . . E4 . F#4 . A4 ."), ("Bm7", "D5 . . . A4 . . . F#5 . . . E5 . . .")]


def pattern(kick=True, hats=True, roll=False, chords=P, up=0, keys="piano"):
    return K.pattern(chords, kick, hats, roll, keys)


Pu = [UP[c] for c in P]
INTRO = pattern(kick=False, keys=None)
INTRO.put(0, 3, None, None, "F06")
line(INTRO, RIFF, PLUCK, LEAD_BASE, step=1)
INTRO.put(1, 3, None, None, "F90")                    # 144 BPM
INTRO2 = pattern(keys="held")
line(INTRO2, RIFF, PLUCK, LEAD_BASE, step=1)
GROOVE = pattern()
line(GROOVE, RIFF, PLUCK, LEAD_BASE, step=1)
TEASE = pattern(keys="chips")                         # the anthem teased, plucked, over the crickets
line(TEASE, ANTHEM[:4], PLUCK, LEAD_BASE)
DROP_A = pattern()
line(DROP_A, ANTHEM[:4], LEAD, LEAD_BASE)
DROP_B = pattern()
line(DROP_B, ANTHEM[4:], LEAD, LEAD_BASE)
BREAK = pattern(kick=False, hats=False, keys="chips")
line(BREAK, RIFF, PLUCK, LEAD_BASE, step=1)
BUILD = pattern(kick=False, keys="held", roll=True)
line(BUILD, RIFF, PLUCK, LEAD_BASE, step=1)
for r in range(48, 64):
    BUILD.put(r, 1, None, None, "C00")
HOOV_A = pattern()
line(HOOV_A, ANTHEM[:4], HOOVER, HOOVER_BASE, up=-12)
HOOV_B = pattern(roll=True)
line(HOOV_B, ANTHEM[4:], HOOVER, HOOVER_BASE, up=-12)
MENUP = m.pattern()                                    # the pause menu: piano and the chip melody, a shuffle
for bar, (c, mel) in enumerate(MENU):
    MENUP.put(bar * 16, 2, "C-3", PIANO[c])
    MENUP.put(bar * 16 + 8, 2, "C-3", PIANO[c])
    for k in (0, 6, 8, 14):
        MENUP.put(bar * 16 + k, 0, "C-3", KICK if k in (0, 8) else HAT)
line(MENUP, [mel for _, mel in MENU], PLUCK, LEAD_BASE, step=1)
RISE = pattern(kick=False, roll=True, keys="chips")
line(RISE, ANTHEM[4:], PLUCK, LEAD_BASE)
for r in range(32, 64, 2):
    RISE.put(r, 2, None, None, "E92")                  # the crickets tremble faster into the drop
LAST_A = pattern(chords=Pu, up=2)
line(LAST_A, ANTHEM[:4], LEAD, LEAD_BASE, up=2)
LAST_B = pattern(chords=Pu, up=2)
line(LAST_B, ANTHEM[4:], LEAD, LEAD_BASE, up=2)
LAST_C = pattern(chords=Pu, up=2, keys="chips", roll=True)  # the third phrase, a bar's breath on vi first
line(LAST_C, ["C#6 - - - - - - -"] + THIRD, LEAD, LEAD_BASE, up=2)
END = m.pattern()                                      # the seventh resolves: one last hit of everything on E
END.put(0, 0, "C-3", KICKCLAP)
END.put(0, 1, note(40, BASS_BASE), BASS)
END.put(0, 2, "C-3", PIANO["E"])
END.put(0, 3, note(midi("E6"), LEAD_BASE), LEAD)
for r in range(4, 32, 2):
    END.put(r, 3, None, None, "A02")
END.put(31, 0, None, None, "D00")

m.order = [p.index for p in [INTRO, INTRO2, GROOVE, TEASE, DROP_A, DROP_B, DROP_A, DROP_B, BREAK, BUILD, HOOV_A,
                              HOOV_B, MENUP, RISE, LAST_A, LAST_B, LAST_A, LAST_C, END]]

if __name__ == "__main__":
    m.write("out/qtpass_party_mod.mod")
    print(mod.render("out/qtpass_party_mod.mod", "out/qtpass_party_mod.mp3"))
    print(f"{os.path.getsize('out/qtpass_party_mod.mod') // 1024} kB")
