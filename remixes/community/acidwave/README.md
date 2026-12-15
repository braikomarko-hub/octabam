# `acidwave`

**aCiDwAvE** is [aCiDtRacK](../acidtrack/README.md) with **WAVE** added: MaMarko's live acid rig, where a Part
can hold an [OCTA-303](../../../docs/site/usage/octa303.md) beside a WAVE, the 4-voice wavetable machine.

## What is in it

| | |
|---|---|
| Machines | **WAVE** (WAVE CF): a 4-voice wavetable machine on the ColdFire, chords from the CHROMATIC keys, no sample. |
| | OCTA-303 with **OCTA303 SEAM**: the voice's filter, FM, VCA, Muffler, distortion and output stage run on the DSP, the sequencing and the oscillator on the ColdFire. Two playing voices leave the ColdFire room for the rest of the image. |
| On the 303 | **DEVILISH**: the Devil Fish's twelve knobs (overdrive, filter FM, Muffler, filter tracking, slide time, accent sweep). |
| Effects (FX1 and FX2) | **DISTORX** (BOSS SD-1, Pro Co RAT, Turbo RAT), **VCA160** (the dbx 160, side-chain KEY from any track through KEYBUS), **MODULATION**, **DEVILISH**. |
| Effects (FX2) | **FET76** (the UREI 1176LN limiter, for the master after VCA160), **VERBERATION** (ROOM, PLATE, HALL and 80S, with a desk-style gate), stock **DELAY**. |
| Live | **MORPH** (track + UP/DOWN morphs the scene by itself), **KITS**, **TRACK PATTERNS**. |
| Hands | **ONEHANDFILL**: hold **[PAGE]** alone to play FILL, let go to stop it (in TRACKS or QUICK MUTE mode, GRID RECORDING off), as **[UP]** + **[PAGE]**. |
| Other | **LOAD METER**, USB audio out of the MASTER pair, **BRAIN** (FX presets from the card, REMIX SWITCH). |
| Lighter frames | **DELAY REST** (a track whose stock DELAY is silent skips the delay's ring transfers), **PART SRAM** (the recorder calls read the Part from SRAM, not CS1), **FRAME GUARD** (a late frame interrupt waits out the window where the DSP's exchange stalls at START). Less ColdFire time every frame, nothing on the panel changes. |

VERBERATION takes the place of the three stock reverbs: a Part saved with PLATE REV, SPRING REV or DARK REV opens on
VERBERATION in PLATE, ROOM or HALL mode (VERB PARTS). The other stock effects are left out to make room for the DSP code.

## Use

- A Part holds at most two machines of any kind: two OCTA-303s, two WAVEs, or one of each. A third shows
  MACHINE LIMIT and the track stays FLEX.
- WAVE runs entirely on the ColdFire: with two hybrid OCTA-303s the ColdFire has room, with WAVE in their place it
  has less. Watch CFIRE on the LOAD METER.
- dEVILish goes on the OCTA-303 track's FX1 or FX2.
- For the master: VCA160 then FET76, with VCA160's KEY on the kick's track for pumping.

```bash
make image REMIX=acidwave BUILD=1
```
