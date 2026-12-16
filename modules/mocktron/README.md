# MOCKTRON for Octatrack

A master stage on MAIN, after the DOCtron IMC without its compressor: LOW CUT, LOW, HIGH, DRIVE, GAIN
and SAFETY, on one page ([MIX] twice). By Robbie.

- `gen.py`: the design (every number below), the DSP code (`mocktron.asm`) and the ColdFire's tables
  (`mk_tables.h`: each knob's words, the EQ screen's curves in half dB, and a cosine table for the dials and the VU meter). `generate.py` runs it and builds the
  ColdFire unit (`mocktron_unit.s`) from `mocktron.c` and `hooks.s`.
- The chain, per sample, at a quarter of full scale (12 dB of headroom) until GAIN: LO CUT (two
  one-pole high-passes), LOW and HIGH (first-order shelves), every filter a one-pole low-pass
  s += k (x - s) with its state kept to 48 bits, stable for any k in (0, 1) (build 20's biquads ran
  away on the unit as LO CUT came in, though neither emulator showed it), DRIVE
  (z = G v + b clamped to +-1, z - z^3/3, a level-matching gain, a 10 Hz DC blocker), GAIN, SAFETY
  (unchanged below the ceiling - 3 dB, a quadratic knee to the ceiling above).
- Hooks: payload A P:$2d5 (GESTALT's), and P:$2ee to publish the light. The ColdFire sends one of four
  messages a frame in halfwords $37..$3f of the level page (gen.py's header has the format).
- `test/run.py` runs the code on the dsp56300 emulator (gestalt's `gs_host`) against a float
  reference: -74 dB (DRIVE at 127) to -129 dB across 16 settings (LO CUT about -85 dB: its k is sent x 32, the DSP divides (x - s) by 32 first; build 21 sent k itself, and the unit went silent while k was below 2^-7). `test/forms.py`: every form has a
  stock site.
- Cost: 476 words of P (SPRING REV's), 128 words of Y ($c00..$c7f).
- Each message carries the low byte of its eight halfwords' sum in its header; the DSP drops one that doesn't match.
- The page (build 24): dials at x 21/48/75, y 17/40, a 26 x 12 screen under each (name, or the value for 36 ticks after a turn; a bar of the value); OUT VU at (91,13)-(119,35), EQ at (91,37)-(119,58).
- Build 26: `mk_pubQ` (P:$2ee, after the pack) also blends MASHUP's block (x:$207 + $320) into MAIN's ring words, the outputs only: `out = live + g (in - live)`, g from Y:$C70 (`MUG`). See `modules/mashup/README.md`.
- Build 27: the MASHUP blend moved into `mk_mainQ`'s loop (each sample as it is written: P:$2ee was too late for the first left sample); `mk_pubQ` packs the live samples kept in the block again over the MAIN pack.
