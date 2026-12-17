# `mashbus` — MASHBUS

The master bus: MASHUP on the tracks you choose, the others playing on, then FET76 and VCA160 on MAIN.
With the two effects on the bus, track 8 no longer has to be the master track: all eight tracks play.

Author: MaMarko (Marko Brajković, [braikomarko-hub](https://github.com/braikomarko-hub)): the idea, the
listening and the tests on the unit. **The code was written by Claude (Anthropic).**
MASHUP's keys, voices, LEDs and panel are Robbie's ([ClaidArremer](https://github.com/ClaidArremer),
octatrack-mashup, GPL-2.0-or-later), unchanged; the page's window code follows his MOCKTRON. FET76 and
VCA160 are MaMarko's modules, their DSP code used as it ships.

## Use

**MASHUP** is a trig mode in DELAY CONTROL's place: FUNC + DOWN to the list, MASHUP. The trig keys play
its effects while held, quantised to the 16ths, and the sequencer runs on underneath.

| key | | key | |
|---|---|---|---|
| 1 | SCRAMBLE | 9 | repeat the last 1/2 bar |
| 2 | SCRAMBLE 1/8 | 10 | 1/4 |
| 3 | SCRAMBLE + REV | 11 | 1/8 |
| 4 | SCRAMBLE MIX | 12 | 1/16 |
| 5 | ACCEL | 13 | 1/32 |
| 6 | DECEL | 14 | 1/8 triplet |
| 7 | ROLL | 15 | HALF-TIME |
| 8 | BACKSPIN | 16 | FLUX (backwards) |

Combinations are Robbie's (`modules/mashup/README.md`).

**The page:** [MIX] opens the MIXER, [MIX] again the bus page, [MIX] or NO closes it.

- **YES** switches between FET76 and VCA160.
- **TRACK 1–8** puts that track in or out of MASHUP. The row MASH shows the chosen tracks, filled. A
  track left out plays on live while the others repeat, scramble or spin.
- **The six knobs** set the effect shown; FUNC + turn moves by 8.

| page | A | B | C | D | E | F |
|---|---|---|---|---|---|---|
| FET76 | INPT | OUTP | ATK | REL | RATI | MIX |
| VCA160 | THRS | RATI | OUT | MIX | KNEE | |

Each knob does what it does on the effect (`modules/fet76/README.md`, `modules/vca160/README.md`). A
stage is off while its MIX is 0 and costs nothing. FET76's REV stays LN; VCA160's KEY is off (its own
signal). The settings and the chosen tracks are kept over a power-off.

## What changes on MAIN

- **MAIN is one frame late** (16 samples, 0.36 ms), with the bus idle too: the outputs, MAIN's read-back
  (the recorders, USB) and the cue's MAIN share. In a STEM REC take, `MAIN.wav` sits 16 samples after the
  track files.
- **MASTER TRACK:** with it on, MASHUP plays nothing (the trig keys do nothing in its mode). FET76 and
  VCA160 stay on MAIN.
- **MASHUP's sound** goes through FET76 and VCA160 and reaches everything MAIN reaches, the headphones'
  MAIN share included.
- **Inputs** played straight to MAIN (the mixer's DIR) are never in MASHUP; a THRU track is.
- **USB audio IN must stay OFF** (the remixes pin it): MASHUP's block uses the transfer USB IN would use.

## How it works

**The ring (ColdFire, `mashbus.c`).** MASHUP keeps 11.9 s in a ring and renders its voices from it, as
Robbie's does. The ring takes the chosen tracks, each after its fader, as core 0 mixes them: the
read-back half the DSP mixes (`STEM_REC.md` 18.5) times each slot's MAIN gain from STEM REC's mirror
(`stems_gstate`). The sum is formed a frame ahead and goes into the ring beside MAIN's frame, so
Robbie's timings hold (a 1/8 repeat lands 11,024 samples after its kick at 120 BPM).

**The block.** Each frame the ColdFire sends core 0 the share g, 16 samples, the tracks, the stages,
the knobs and a mark, through the USB module's state-7 transfer (`mashbus.asm`'s header has the layout).

**The bus (core 0, `mashbus.asm`, two hooks).** It runs a frame behind, so that nothing it writes can
be late for ESAI's DMA:

1. **P:$2d5**, just after core 0 has mixed MAIN, before the cue mix: this frame's MAIN goes into the bus's
   input buffer and last frame's result goes into the ring, in MAIN's place. The tracks' MAIN gains are
   copied while MASHUP sounds. This part is short, so the cue mix runs when it always did.
2. **P:$35d**, after the cue mix: the input buffer goes through MASHUP, `out = live + g (M − B)` for each
   sample, B the chosen tracks' share of MAIN formed as the mixdown forms MAIN (so the other tracks and the
   inputs stay exact); then through FET76's frame code and VCA160's. The result waits for the next frame.

A stage's state is set up the first time it turns on; its knobs are read every frame.

**Cost.** Idle: about 20 cycles a sample. With MASHUP and both stages: about 750 cycles a sample on
core 0 (the core of tracks 5–8's effects), of which FET76 and VCA160 are what they cost on a track.

**Memory.** X:$7d00..$7dff and Y:$c00..$c87 on core 0, 16 bytes of battery RAM at `0x100f85f0`, and
about 1,140 words of P plus FET76's and VCA160's tables (209 words).

## Gate

`tools/verify/verify_mashbus.py` under the port, on an eight-track fixture (`stems_fixture.build8`):

- **idle:** MAIN one frame late against the sum of the eight stems, at other track levels; the cue's
  MAIN share at every place of the frame;
- **mash:** MASHUP's block held: the chosen tracks gone and M in their place, the others exact; no
  tracks; half a share; all tracks;
- **stages:** FET76 and VCA160 on the bus against their fixed-point models, bit for bit, over stepped
  levels; the cue with both on;
- **keys:** FUNC + DOWN to MASHUP, track 1 chosen, 1/8 held after its kick: the kick every 11,024
  samples from its own place, a frame late;
- **page:** [MIX] twice opens it, TRACK keys, the knobs, YES and NO; the settings in battery RAM.

`modules/mashbus/gen.py --check`: `mashbus.asm` is what the template, FET76 and VCA160 make.
