# `acidmash` -- aCiDmAsH

MaMarko's acid rig with MASHBUS, the master bus (MASHUP on the tracks you choose, then MOCKTRON on MAIN), and Zac Kyoti's CLYPS.

- **OCTA303** with **OCTA303 SEAM** (the hybrid voice: filter, FM, VCA and output on the DSP), **DEVILISH** and **DISTORX** (FX1).
- **MORPH**, **ONEHANDFILL** ([PAGE] alone holds FILL) with **FILLER** (which tracks play FILL, per pattern).
- **MASHBUS**: Robbie's MASHUP (a trig mode in DELAY CONTROL's place, FUNC + DOWN: beat repeats, scrambles, half time, rolls, backspin and flux, quantised to the 16ths) with MaMarko's six on the trig keys 1, 3, 5, 6, 13, 14 (LP DOWN, HP BUILD, WAH, GATE, ECO, CRUSH) on the tracks you choose, the others playing on; then Robbie's MOCKTRON on MAIN (LOW CUT, LOW, HIGH, DRIVE, GAIN, SAFETY). [MIX] twice: MOCKTRON's page; YES there: the tracks page (TRACK 1-8 in or out of MASHUP).
- **CLYPS** (Zac Kyoti's clip launcher, [PTN] + [BANK]) with **DIRECT JUMP KYOTI** ([PTN] + [YES]) and **BATCH BUGFIXES**. CLYPS refuses KITS and TRACK PATTERNS, which this remix does not have. [TRACK] + [YES] / [NO] are CLYPS' temp saves.
- The stock **FILTER** (FX1 and FX2), **DARK REV** and **DELAY**: their DSP words stay stock.
- **ATOMIZER** (FX2, one per group of tracks), **loaded on demand** (DLPUMP, DLCOPY) in the shared window: with FILTER and DARK REV kept it no longer fits payload A's donor run beside MASHBUS. Two homes: +$1000 of T8's FX2 slot, then the top of T4's (0x3F820). With a DARK REV on T8's FX2 the code goes to T4's block, and it moves when a DARK REV arrives on the track that holds it (DARK REV's guard). An AtoMizer on the track that holds the code stays dry.
- **LOAD METER**, **USB** (MAIN out, MIDI), **STEM REC** (MASHUP's frame hook and gain mirror), **FRAME GUARD**, **DELAY REST**, **PART SRAM**.
- Sam's recorder and Part fixes, as octabam has them: **PART SWITCH FIX** (a pattern change to another Part keeps its audio trigs), **REC CS1 SKIP** (less ColdFire time per recording track) and **RECORDER LOOP FIX** (no click at the seam of a track that loops its own recorder, such as T7 resampling MAIN).

MASHUP comes from github.com/ClaidArremer (octatrack-mashup, build 38): its patches to USB's transfer to core 0 (`modules/usb/usbaudio_in.s`) and to STEM REC's frame hook (`modules/stems`) stay, so USB audio IN stays OFF. MASHBUS is `modules/mashbus`. MAIN is a frame (0.36 ms) late.
