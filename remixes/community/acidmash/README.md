# `acidmash` -- aCiDmAsH

MaMarko's acid rig with MASHBUS, the master bus: MASHUP on the tracks you choose, then MOCKTRON on MAIN.

- **OCTA303** with **OCTA303 SEAM** (the hybrid voice: filter, FM, VCA and output on the DSP), **DEVILISH** and **DISTORX** (FX1).
- **MORPH**, **ONEHANDFILL** ([PAGE] alone holds FILL) with **FILLER** (which tracks play FILL, per pattern).
- **MASHBUS**: Robbie's MASHUP (a trig mode in DELAY CONTROL's place, FUNC + DOWN: beat repeats, scrambles, half time, rolls, backspin and flux, quantised to the 16ths) with MaMarko's six on the trig keys 1, 3, 5, 6, 13, 14 (LP DOWN, HP BUILD, WAH, GATE, ECO, CRUSH) on the tracks you choose, the others playing on; then Robbie's MOCKTRON on MAIN (LOW CUT, LOW, HIGH, DRIVE, GAIN, SAFETY). [MIX] twice: MOCKTRON's page; YES there: the tracks page (TRACK 1-8 in or out of MASHUP).
- **ATOMIZER** (FX2, one per group of tracks) and the stock **DELAY**: the only stock effect.
- **LOAD METER**, **USB** (MAIN out, MIDI), **STEM REC** (MASHUP's frame hook and gain mirror), **FRAME GUARD**, **DELAY REST**, **PART SRAM**.

MASHUP comes from github.com/ClaidArremer (octatrack-mashup, build 38): its patches to USB's transfer to core 0 (`modules/usb/usbaudio_in.s`) and to STEM REC's frame hook (`modules/stems`) stay, so USB audio IN stays OFF. MASHBUS is `modules/mashbus`. MAIN is a frame (0.36 ms) late.
