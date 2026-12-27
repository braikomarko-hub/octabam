# `acidkits` -- aCiDmAsH with KITS

`acidmash` with Sam's KITS in CLYPS' place: one Kit per song, the song changes with the pattern. Everything else is `acidmash`'s.

- **OCTA303** with **OCTA303 SEAM** (the hybrid voice: filter, FM, VCA and output on the DSP), **DEVILISH** and **DISTORX** (FX1).
- **MORPH**, **ONEHANDFILL** ([PAGE] alone holds FILL) with **FILLER** (which tracks play FILL, per pattern).
- **MASHBUS**: Robbie's MASHUP (a trig mode in DELAY CONTROL's place, FUNC + DOWN: beat repeats, scrambles, half time, rolls, backspin and flux, quantised to the 16ths) with MaMarko's LP DOWN and HP BUILD on the trig keys 1 and 3 on the tracks you choose, the others playing on; then Robbie's MOCKTRON on MAIN (LOW CUT, LOW, HIGH, DRIVE, GAIN, SAFETY). [MIX] twice: MOCKTRON's page; YES there: the tracks page (TRACK 1-8 in or out of MASHUP).
- **KITS** (255 Kits per project, each pattern plays its Kit; LOAD KIT on [PART], SAVE KIT on [FUNC] + [PART]; a project without Kits imports its Parts as Kits 1-4 of each bank) with **DIRECT JUMP KYOTI** ([PTN] + [YES]) and **BATCH BUGFIXES**. A track still sounding when the pattern changes keeps its old Kit's sound until its next trig: KITS stages the new Kit in a Part slot no sounding track uses.
- The stock **FILTER** (FX1 and FX2), **DARK REV** and **DELAY**: their DSP words stay stock.
- **ATOMIZER** (FX2, one per group of tracks), **loaded on demand** (DLPUMP, DLCOPY) in the shared window: with FILTER and DARK REV kept it no longer fits payload A's donor run beside MASHBUS. Two homes: +$1000 of T8's FX2 slot, then the top of T4's (0x3F820). With a DARK REV on T8's FX2 the code goes to T4's block, and it moves when a DARK REV arrives on the track that holds it (DARK REV's guard). An AtoMizer on the track that holds the code stays dry.
- **LOAD METER**, **USB** (MAIN out, MIDI), **STEM REC** (MASHUP's frame hook and gain mirror), **FRAME GUARD**, **DELAY REST**, **PART SRAM**.
- Sam's recorder and Part fixes, as octabam has them: **PART SWITCH FIX** (a pattern change to another Part keeps its audio trigs), **REC CS1 SKIP** (less ColdFire time per recording track) and **RECORDER LOOP FIX** (no click at the seam of a track that loops its own recorder, such as T7 resampling MAIN).
- Sam's ColdFire savings and fixes since: **SAMPLE ADVANCE**, **SLIDE REST**, **LOCK SKIP**, **SCENE REST**, **FRAME LOOPS**, **LFO REST**, **LFO RELOAD**, **TIMER FIX**, **CLOCK FIX**. **BRAIN** for the settings.

MASHUP comes from github.com/ClaidArremer (octatrack-mashup, build 38): its patches to USB's transfer to core 0 (`modules/usb/usbaudio_in.s`) and to STEM REC's frame hook (`modules/stems`) stay, so USB audio IN stays OFF. MASHBUS is `modules/mashbus`. MAIN is a frame (0.36 ms) late.
