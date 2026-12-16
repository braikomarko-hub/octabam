# MASHUP for Octatrack (MKII, OS 1.40C)

Performance repeats and effects on the trig keys: the Digitakt's MASHUP (ClaidArremer/digitakt-mashup)
moved to the Octatrack. By Robbie. GPL-2.0-or-later.

## Use

**FUNC + UP / DOWN** to the trig mode **MASHUP** (it takes DELAY CONTROL's place in the list). The
trig keys stop playing their tracks and become MASHUP's; the sequencer runs on underneath. Hold keys:
everything starts on the next 16th as you hear it, and the live mix comes back on the 16th after you
let go. With the sequencer stopped, both happen at once (MASHUP still works on what comes in through
THRU or the inputs).

| key | | key | |
|---|---|---|---|
| 1 | **SCRAMBLE**: a random 16th of the last bar at every 16th | 9 | repeat the last **1/2 bar** |
| 2 | **SCRAMBLE 1/8**: the same with 8ths | 10 | **1/4** |
| 3 | **SCRAMBLE + REV**: 16ths, about a third backwards | 11 | **1/8** |
| 4 | **SCRAMBLE MIX**: 16ths and 8ths, about a third backwards | 12 | **1/16** |
| 5 | **ACCEL**: each pass 0.84 of the last, down to 5 ms (alone: from a 1/4) | 13 | **1/32** |
| 6 | **DECEL**: each pass 1.19 of the last, up to 4x, ending where the slice ends | 14 | **1/8 triplet** |
| 7 | **ROLL**: a beat each of 1/4, 1/8, 1/16, then 1/32 | 15 | **HALF-TIME**: each half bar at half speed from its start; with a repeat, the repeat at half speed |
| 8 | **BACKSPIN**: backwards at 3x, slowing to a stop in a beat | 16 | **FLUX**: the mix backwards from the moment you press; with a repeat, the repeat backwards |

Combinations: two length keys alternate pass by pass; ACCEL + DECEL is BOUNCE (shorter to a buzz, back
out to the length, again); ACCEL / DECEL with a length or ROLL start from it; SCRAMBLE + a length
scrambles slices of that length; BACKSPIN + HALF-TIME is SLOW SPIN (1.5x over two beats); BACKSPIN +
FLUX is TAPE START; FLUX + HALF-TIME plays backwards at half speed. Several held: BACKSPIN wins, then
the SCRAMBLEs, the repeats (with ROLL, ACCEL and DECEL), FLUX, HALF-TIME.

The panel (bottom right) names what the held keys play (or, when nothing plays yet, the held keys'
names) and shows the sixteen keys, held ones filled. The trig LEDs by family: the scrambles green,
ACCEL / DECEL / ROLL / BACKSPIN yellow, the lengths red (brighter as they get shorter), HALF-TIME and
FLUX yellow; held keys bright.

## What it hears, and where it plays

- The ring is the **live main mix after MOCKTRON** (MAIN's read-back), 11.9 s of 16-bit stereo, always
  recording. MASHUP's sound goes to the **main outputs only**, blended in as MOCKTRON writes each sample:
  nothing goes through MOCKTRON twice, and the CUE bus is untouched (the headphones hear MASHUP only
  through their MAIN share).
- USB audio, STEM REC / SHAMPLE and the track recorders (SRC3 MAIN) hear MAIN as the outputs have it,
  MASHUP included (build 29): after taking the live samples for the ring, `mu_main_out` writes MAIN
  back into the read-back as core 0 blended it (the block sent two frames before, its share ramped
  the same way). `mu_frame` runs in STEM REC's frame hook (after SHAMPLE's, `patches/stems-mashup.patch`),
  before the recorders (frame_isr) and USB (audio_frame_shim) read MAIN. Emulator: matched the DSP's
  output to 1 LSB over a 1/8 repeat.
- DELAY CONTROL is gone while MASHUP holds its place (the DELAY effect itself is untouched).

## How

- `mashup.c` (ColdFire, DRAM unit): `mu_frame` runs once a frame (16 samples) from STEM REC's frame hook
  (build 29, `patches/stems-mashup.patch`; builds 26 to 28 ran it in the frame transfer's state 7). The
  transfer's state 7 sends the block to core 0 every frame (`patches/usb-mashup.patch`, octabam's USB
  module with IN off). It writes MAIN's 16 samples from the read-back
  (`0x80005e60`) into the ring (`mu_ring`, a 2 MiB DramRegion), renders the voices and writes the block
  to SRAM `0x80007880`: halfword 0 the share g (0..$7fff), then 16 x (L, R), 16 bits each.
- Core 0 reads it at its bank + `$320` in MOCKTRON's first hook (P:$2d5, `mk_mainQ`), blending each
  sample as MOCKTRON writes it: `out = live + g (in - live)`, g ramped a sample at a time (`MUG`, `MUD`
  in both channel blocks). The live sample goes back into the block's place, and MOCKTRON's second hook
  (P:$2ee, after the pack) packs those again over MAIN's read-back (`jsr $55a`), so the ring keeps the
  live mix; `mu_main_out` then writes MAIN as it sounds for the recorders, and USB reads `mu_out` (builds
  29 and 30, above). (Build 26 blended at P:$2ee, after the pack: too late for the
  first left sample of each frame, which went out live, a ring at 2,756 Hz on the left.)
  g ramps over 4 frames (64 samples) in and out; voices crossfade over 64 samples.
- The 16ths: the master step (`0x800065b4`) is published 952 samples before its sound reaches the ring
  (measured: a kick on step 1, `dbg_bar` against its onset; SHAMPLE measured the same 952). The block
  built in a frame sounds beside ring time `wp + 32` (measured: a repeated kick landed exactly 1/8 after
  the original, 11,024 samples). Stopped, the 16ths run from the press at the tempo (`0x8000181c`).
- Keys: stock's DELAY CONTROL key path (`0x400502c8`) calls `mu_key(key, down)`; the LED pass
  (`0x40044392`) `mu_leds`; the panel (`0x400451ee`) `mu_panel`; the title's 1:n is skipped
  (`0x40035fe2`); the name `DELAY CTRL` reads `MASHUP` (a poke).

Emulator (build 26, the STEMS fixture with a kick on step 1, `--main-level 64`): 1/8 held after a kick
repeated it every 11,024 samples (11,024 = 1/8 at 120), the ring kept the live mix; 1/8 + PITCH UP
brought each pass's kick earlier; HALF-TIME from the bar played the kick at half speed; SCRAMBLE 1/2
replayed the half bar with the kick; BACKSPIN, FLUX and REV played it backwards; the panel showed
`SCRAMBLE 1/8` with keys 1, 5 and 11 held.

Build 28: the Digitakt 0.8's SCRAMBLE MIX, ACCEL, DECEL and BOUNCE; HALF-TIME on key 15, REV's place, with FLUX taking REV's combinations; PITCH gone. Emulator: ACCEL passes x 0.84 (11,024, 9,258, 7,775), DECEL x 1.19 (13,134, 15,647, 18,641).

Build 30: USB reads `mu_out`, MASHUP's copy of the frame (MAIN as it sounds, CUE as is), not the read-back itself: on the unit, build 29's rewrite of the read-back didn't reach USB (likely ch6 landing after STEM REC's hook there). `patches/usb-mashup-out.patch`.
