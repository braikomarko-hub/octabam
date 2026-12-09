# `sawww` — SAWWW

A super saw machine: a row of the track's machine list.

A FLEX track chosen as SAWWW plays up to three notes of seven detuned saws each, the sound of the Roland JP-8000's
Super Saw as Adam Szabo measured it (*How to Emulate the Super Saw*, KTH 2010). Its filter follows the note and it has no envelope of
its own: the track's AMP page shapes each note, and its FX and LFOs act on it as on any track. It needs no sample.
The idea and the name are MaMarko's; the code was written by Claude.

## Knobs

| page | slot | name | range | what it does |
|---|---|---|---|---|
| PLAYBACK | A | TUNE | C1–C5 | the note, a semitone a step; 64 = C3. An LFO or a slide moves it smoothly |
| PLAYBACK | B | DETN | 0–127 | how far the six side saws are detuned: gentle up to half, wide in the last quarter |
| PLAYBACK | C | MIX | 0–127 | the side saws' level against the centre saw's |
| PLAYBACK | D | CHRD | 16 chords | MONO OCT 5TH MAJ MIN SUS2 SUS4 DIM AUG MAJ7 MIN7 PWR MAJ1 MIN1 SUB OCT2: up to three notes, seven saws each |
| PLAYBACK | E | FILT | 0–127 | the filter's frequency, from the chord's lowest note. FTYP HP: in semitones, 64 = on the note, and what is below goes. LP: 0 = on the note, 127 = five octaves above it (never past 6.5 kHz), and what is above goes |
| PLAYBACK | F | SPRD | 0–127 | one knob that opens the sound and lifts it: the side saws go from where DETN has them to their widest, and the pitch rises to a fifth above at the top |
| SETUP | A | GLID | 0–127 | each note slides from the one before; 0 = off, 127 = about 1.5 s |
| SETUP | B | OCT | −2…+2 | octaves |
| SETUP | C | VIB | 0–127 | vibrato depth, to a semitone each way |
| SETUP | D | VSPD | 0–127 | vibrato speed, to 25 Hz |
| SETUP | E | PENV | −64…+63 | each note starts up to two octaves above (+) or below (−) and falls to its pitch in about a tenth of a second |
| SETUP | F | FTYP | HP, LP | the filter: high-pass or low-pass (2-pole, no resonance knob) |

LFO SETUP names the track's destinations TUNE DETN MIX CHRD FILT SPRD. A SAWWW track made before these knobs has
them at 0: set OCT to 0 and PENV to 0 (their middles); one made while the sixth knob was FINE has SPRD at 64: set it to 0.

## Using it

- Choose SAWWW on the track's machine list or in SRC SETUP. The track is stored as FLEX with a signature, so a
  project opened on a stock OS plays it as an empty FLEX track.
- A new SAWWW track gets a finite AMP HOLD and RELEASE, so a note ends. With AMP ATTACK above 0, a note trigged
  while the one before still sounds starts from silence: keep ATTACK at 0 for legato lines.
- A Part holds two machines of any kind (OCTA-303, SAWWW).
- The saws never restart: a chord's beating is different at every note.

## How it works

The voice runs on the DSP, at the track's source, before AMP, FX1 and FX2. Its code is the tail of OCTA303 SEAM's
`o3h.asm` (`tools/supersaw/gen_ssaw.py`), so the module requires OCTA303 SEAM. Once a frame the ColdFire
(`sawww.s`, `sw_render`) writes a record with the note (TUNE with SPRD, OCT, GLID, PENV and the vibrato worked in, `sw_pitch`), the
four other knob words and the filter's type in the track's source slot; the DSP reads
the notes' steps, the detune curve, the gains and the chord from its tables and runs the saws, their mix and a
2-pole high-pass. The record's format is in `gen_ssaw.py`.

`sawww.s` is WAVE CF's machine scaffold (the list row, SRC SETUP, the signature `'S','W',1`, the Part validator,
the page clone, the render call), which is OCTA303's, copied by `tools/supersaw/make_scaffold.py`. Beside OCTA303
the machines share their sites through HOOKS (`machine_rows`, `chrom_pitch`).

`tools/supersaw/README.md` has the benches: the DSP voice against its integer model, and `test_sawww_cf.py`, the
record `sw_render` writes.

## Open

- The cost on a unit: one note is about 142 DSP cycles a sample by the model, a three-note chord 223.
- MIX moves in 64 steps.
