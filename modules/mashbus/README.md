# `mashbus` — MASHBUS

The master bus: MASHUP and six effects of MaMarko's on the tracks you choose, the others playing on,
then MOCKTRON on MAIN.

Author: MaMarko (Marko Brajković, [braikomarko-hub](https://github.com/braikomarko-hub)): the idea, the
listening and the tests on the unit; the six effects (LP DOWN, HP BUILD, WAH, GATE, ECO, CRUSH), chosen for
a live acid techno set. **The code was written by Claude (Anthropic).**
MASHUP's keys, voices, LEDs and panel and MOCKTRON's chain, page and settings are Robbie's
([ClaidArremer](https://github.com/ClaidArremer), octatrack-mashup, GPL-2.0-or-later): MASHUP unchanged,
MOCKTRON's ColdFire code in `mocktron_page.c` with the changes its header lists, its DSP code appended
from `modules/mocktron/mocktron.asm` by `gen.py`.

## Use

**MASHUP** is a trig mode in DELAY CONTROL's place: FUNC + DOWN to the list, MASHUP. The trig keys play
its effects while held, quantised to the 16ths, and the sequencer runs on underneath.

| key | | key | |
|---|---|---|---|
| 1 | **LP DOWN** | 9 | repeat the last 1/2 bar |
| 2 | SCRAMBLE 1/8 | 10 | 1/4 |
| 3 | **HP BUILD** | 11 | 1/8 |
| 4 | SCRAMBLE MIX | 12 | 1/16 |
| 5 | **WAH** | 13 | **ECO** |
| 6 | **GATE** | 14 | **CRUSH** |
| 7 | ROLL | 15 | HALF-TIME |
| 8 | BACKSPIN | 16 | FLUX (backwards) |

The keys in bold are the six; they replace Robbie's SCRAMBLE, SCRAMBLE + REV, ACCEL, DECEL, 1/32 and
1/8 triplet, and the combinations those took part in. The other combinations are Robbie's
(`modules/mashup/README.md`).

**The six** sound on the chosen tracks only, while held, alone or with any other key (a repeat through
LP DOWN, GATE over WAH):

| key | effect | sound |
|---|---|---|
| 1 | LP DOWN | a resonant low pass (12 dB/oct, Q 1.6) closing over two bars, from 16 kHz to 300 Hz; open again on release |
| 3 | HP BUILD | a resonant high pass (12 dB/oct) rising over two bars, from 20 Hz to 1.5 kHz: the build-up |
| 5 | WAH | a resonant band pass (Q 2.5) sweeping 250 Hz to 2.5 kHz and back each 1/8, on the beat |
| 6 | GATE | the chosen tracks cut each 16th: the first half of each sounds |
| 13 | ECO | an echo 3/16 late, 0.6 back, after the Lexicon PCM42: each repeat darker and rounder, the time wobbling a little; the tracks go in while held, the tail plays out. Held a bar: HOLD, the echo going round unchanged until let go |
| 14 | CRUSH | one sample in four, 7 bits |

The filters are modelled on a DJ mixer's. Like the Allen & Heath Xone:92's, they are 2-pole state variable
filters with resonance, so a sweep keeps its loudness. HP BUILD stops at 1.5 kHz, as the Union Orbit's
channel HPF does, and eases its Q below 120 Hz so the bass does not swell. They come in and go out over 1.5 ms. Another of them pressed or let go while some sound: those go out
over 1.5 ms and the new set comes in over the next 1.5 ms, so nothing clicks. The LEDs: the filters green, GATE and CRUSH red, ECO yellow.

**The pages:** [MIX] opens the MIXER, [MIX] again MOCKTRON's page, [MIX] or NO closes it. NO in the
MIXER closes the MIXER, as on a stock unit.

- **MOCKTRON** is Robbie's master stage (`modules/mocktron/README.md`): LOW CUT, LOW, HIGH, DRIVE, GAIN and
  SAFETY on knobs A–F, the VU meter and SAFETY's light. Its settings are kept over a power-off.
- **YES** on MOCKTRON's page opens the tracks page. **TRACK 1–8** puts that track in or out of MASHUP: a
  box filled is a track MASHUP takes. A track left out plays on live while the others repeat, scramble, spin or
  go through the six. YES goes back to MOCKTRON, NO closes. The tracks are kept over a power-off.

## What changes on MAIN

- **MAIN is one frame late** (16 samples, 0.36 ms), with the bus idle too: the outputs, MAIN's read-back
  (the recorders, USB) and the cue's MAIN share. In a STEM REC take, `MAIN.wav` sits 16 samples after the
  track files.
- **MASTER TRACK:** with it on, MASHUP plays nothing (the trig keys do nothing in its mode). MOCKTRON stays
  on MAIN.
- **MASHUP's sound** goes through MOCKTRON and reaches everything MAIN reaches: the outputs, the recorders,
  USB and the headphones' MAIN share.
- **Inputs** played straight to MAIN (the mixer's DIR) are never in MASHUP; a THRU track is.
- **USB audio IN must stay OFF** (the remixes pin it): MASHUP's block uses the transfer USB IN would use.

## How it works

**The ring (ColdFire, `mashbus.c`).** MASHUP keeps 11.9 s in a ring and renders its voices from it, as
Robbie's does. The ring takes the chosen tracks, each after its fader, as core 0 mixes them: the
read-back half the DSP mixes (`STEM_REC.md` 18.5) times each slot's MAIN gain from STEM REC's mirror
(`stems_gstate`). The sum is formed a frame ahead and goes into the ring beside MAIN's frame, so
Robbie's timings hold (a 1/8 repeat lands 11,024 samples after its kick at 120 BPM).

**The six.** On core 0, for each sample, S = B + g (M - B) is what the chosen tracks play now (live or
MASHUP's) and T = F(S): CRUSH, an eighth (the resonances' headroom), LP DOWN, HP BUILD, WAH, GATE's
gain, eight times (`fx.tmpl.asm`, written twice by `gen.py`, L and R). MAIN = live + g (M - B) + h (T - S)
+ ECO, h the six's share. The ColdFire sends h, the flags and each filter's coefficients once a frame (its
place in the sweep, from Q15 tables) and GATE's gain from the 16ths; core 0 moves h and GATE's gain a
step a sample. ECO is a delay line on the ColdFire (`msb_echo`, 512 KiB, 3 s: 3/16 fits down to 30 BPM)
fed with the chosen tracks while its key is held. Its return goes through a 2.5 kHz low pass, a 150 Hz
high pass and a soft limit, and its time wobbles ±0.6 ms at 0.5 Hz. HOLD closes its input and sends the
line round as it is. Its wet sound, at 0.8, comes in the block and core 0 adds it.

**The block.** Each frame the ColdFire sends core 0 the share g, 16 samples, the tracks, the six's words and a mark,
through the USB module's state-7 transfer (`mashbus.asm`'s header has the layout). MOCKTRON's settings go
as MOCKTRON sends them: a message in the level page, from the frame builder.

**The bus (core 0, `mashbus.asm`, three hooks).** It runs a frame behind, so that nothing it writes can
be late for ESAI's DMA:

1. **P:$2d5**, just after core 0 has mixed MAIN, before the cue mix: this frame's MAIN goes into the bus's
   input buffer and last frame's result goes into the ring, in MAIN's place. The tracks' MAIN gains are
   copied while MASHUP sounds. This part is short, so the cue mix runs when it always did.
2. **P:$35d**, after the cue mix: the input buffer goes through MASHUP, `out = live + g (M − B)` for each
   sample, B the chosen tracks' share of MAIN formed as the mixdown forms MAIN (so the other tracks and the
   inputs stay exact); then each sample through MOCKTRON's chain; then MOCKTRON's message. The result waits
   for the next frame.
3. **P:$2ee**, after MAIN's pack: SAFETY's light into MAIN's read-back, as MOCKTRON sends it.

**Cost.** MOCKTRON costs what it costs as its own module. MASHUP and all six together add 400 to 650
cycles a sample on core 0 (the core of tracks 5–8's effects) while they sound, and about 20 when idle.

**Memory.** X:$7d00..$7dff and Y:$c00..$c7f on core 0 (MOCKTRON's two blocks; a sample's chosen gains sit
in words of them MOCKTRON never uses), 19 bytes of battery RAM (MOCKTRON's settings at `0x100f85f0`, the
tracks at `0x100f8600`), 1589 words of P, and 512 KiB of DRAM for ECO (`msb_echo`) beside MASHUP's ring.

## Gate

`tools/verify/verify_mashbus.py` under the port, on an eight-track fixture (`stems_fixture.build8`):

- **idle:** MAIN one frame late against the sum of the eight stems, at other track levels; the cue's
  MAIN share at every place of the frame;
- **mash:** MASHUP's block held: the chosen tracks gone and M in their place, the others exact; no
  tracks; half a share; all tracks;
- **mocktron:** GAIN 33 clicks down: MAIN a frame late is the stems' sum at −6.2 dB; the cue with it;
- **six:** the six's words held, tracks 2–8 chosen: GATE shut leaves track 1; CRUSH on the 256 grid and
  each value held 4 samples; LP DOWN, HP BUILD and WAH within a few LSB of a model of their filters
  (the state variable filters with the coefficients the ColdFire sends); ECO's
  words added to MAIN; core 0 with MASHUP and all six well inside its frame (LOAD METER);
- **eco:** ECO held across track 1's kick: nothing back before 3/16, the kick at 3/16, quieter at 6/16;
- **hold:** ECO held 3.2 s: HOLD after a bar, MAIN minus the stems repeating exactly at HOLD's delay; let
  go, the tail dies away to nothing;
- **fxkeys:** LP DOWN held, WAH added, both let go: the ColdFire's share, flags and sweep each time;
- **keys:** FUNC + DOWN to MASHUP, track 1 chosen, 1/8 held after its kick: the kick every 11,024
  samples from its own place, a frame late;
- **page:** NO in the MIXER opens nothing; [MIX] twice opens MOCKTRON, YES the tracks, TRACK keys, YES
  back, NO and [MIX] close; the tracks in battery RAM.

The gate measures how the port frames each ESAI record on the host it runs on, and aligns the words before
comparing them (`docs/contributing/TRAPS.md#trap-esai-record-framing`).

`modules/mashbus/gen.py --check`: `mashbus.asm` is what the template and MOCKTRON's code make.
