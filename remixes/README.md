# Remixes

A remix is a named selection of modules; `make image REMIX=<name> BUILD=<n>` builds it into a card-flashable image from your own OS 1.40C. Each remix is a directory here: `remix.py` is the selection, `README.md` says what is in it and how to flash it. This index is rendered from the selections (`make docs`).

- What to install first (the Xcode Command Line Tools, Homebrew, Python 3.10+, `cmake`, `uv`) and every step to a flashed unit: [BUILDING.md](../docs/guide/BUILDING.md).
- Composing your own: [COMPOSING.md](../docs/guide/COMPOSING.md).
- The remixes that carry one module for its gates: [test/](test/README.md).
- Contributors' own selections: [community/](community/README.md).

## The delay and reverb bus

| remix | contains |
|---|---|
| [`octabam-bus`](octabam-bus/README.md) | CORE + the extra ColdFire modules of octabam + the delay and reverb bus (BusDelay on T1's FX2, BusVerb on T5's FX2, SEND on every other track's FX2, the stock DELAY on T8) + SPECTRUM, CHARACTER and MODULATION on FX1. |

## Firmware mods on the stock effects

| remix | contains |
|---|---|
| [`acidatom`](acidatom/README.md) | aCiDaToM: aCiDhYb with AtoMizer (the Red Panda Particle's granular delay, FX2; RSPD: the repeats at 1X, 1/2 or 1/4 at the same pitch, or reversed) in place of MU-SHRM and stock FILTER: the hybrid OCTA303 + dEVILish + MORPH + KITS + TRACK PATTERNS + DISTORX + VCA160 (side-chain KEY through KEYBUS) + FET76 + LOAD METER + USB AUDIO OUT MASTER + BRAIN; DELAY, DARK REV the one reverb. |
| [`acidhyb`](acidhyb/README.md) | aCiDhYb: the hybrid OCTA303 (FM, filter, VCA, MUFF, DIST and output on the DSP) + dEVILish + MORPH (track + UP/DOWN: the scene morph by itself) + KITS + TRACK PATTERNS + MU-SHRM (the Mu-Tron III's photocell on two dirty Sherman-style filters, KEY from any track, GATE) + DISTORX (BOSS SD-1 + Pro Co RAT + Turbo RAT) + VCA160 (the dbx 160, side-chain KEY from any track through KEYBUS) + FET76 (the UREI 1176LN limiter, for the master after VCA160) + LOAD METER + USB AUDIO OUT MASTER + BRAIN (FX presets from the card; switch remixes from the card); DARK REV the one reverb. |
| [`acidsaw`](acidsaw/README.md) | aCiDsAw: aCiDhYb with SAWWW and CLASS D (a class-D VCA insert whose carrier is a note). SAWWW (a super saw machine: seven detuned saws a note, chords, on the DSP at the source) on the machine list after OCTA-303. the hybrid OCTA303 (FM, filter, VCA, MUFF, DIST and output on the DSP) + dEVILish + MORPH (track + UP/DOWN: the scene morph by itself) + KITS + TRACK PATTERNS + MU-SHRM (the Mu-Tron III's photocell on two dirty Sherman-style filters, KEY from any track, GATE) + DISTORX (BOSS SD-1 + Pro Co RAT + Turbo RAT) + VCA160 (the dbx 160, side-chain KEY from any track through KEYBUS) + FET76 (the UREI 1176LN limiter, for the master after VCA160) + LOAD METER + USB AUDIO OUT MASTER + BRAIN (FX presets from the card; switch remixes from the card); DARK REV the one reverb. |
| [`octabam`](octabam/README.md) | The core ColdFire modules, SCOPE and TUNER, every other ColdFire module that fits, all 14 stock effects, and SPECTRUM, CHARACTER and MODULATION, loaded on demand, with COMPRESSOR's side-chain. |
| [`octabam-verbs`](octabam-verbs/README.md) | octabam with VERBERATION and its PLATE, ROOM and HALL rows in place of PLATE REV, SPRING REV and DARK REV: the core ColdFire modules and every other ColdFire module that fits, the 11 other stock effects, and SPECTRUM, CHARACTER, MODULATION, SHATTER and COMPRESSOR's side-chain loaded on demand, with VIBRATO, TRANSIENT and RESONATOR resident in the reverbs' words. |

Never share a built image: it contains Elektron's OS.
