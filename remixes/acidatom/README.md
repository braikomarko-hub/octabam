# aCiDaToM

aCiDhYb (ACIDV103) with AtoMizer in place of MU-SHRM: the same hybrid OCTA303 (`OCTA303 SEAM`: the voice's FM,
filter, VCA, MUFF, DIST and output on the DSP), dEVILish, MORPH, KITS, TRACK PATTERNS, DISTORX, VCA160 (KEY through
KEYBUS), FET76, LOAD METER, USB AUDIO OUT (MASTER) and BRAIN; DELAY, and DARK REV the one reverb. MaMarko's choice
(26 Nov 2026): one remix with MU-SHRM, one with AtoMizer, switched from the card with REMIX SWITCH.

- **AtoMizer** (FX2 only, one instance per core: the unit does not enforce it) with **RSPD** on SETUP F: the REP
  modes' repeats at 1X, 1/2 or 1/4 of the capture's speed at the same pitch, or reversed (`modules/atomizer`).
- **Stock FILTER is out** for the room (MaMarko: not used); a part saved with FILTER on a slot plays that slot
  through NONE. MU-SHRM is not in this remix; a part saved with it under aCiDhYb plays that slot through NONE too.
- Ids as aCiDhYb's for the effects both carry (VCA160 0x1b and DISTORX 0x06 pinned; FET76 0x1d, DEVILISH 0x10);
  AtoMizer takes 0x1e.

## Placement

AtoMizer (1,758 words) and DISTORX share the largest harvested run; FET76 takes the first, VCA160 and OCTA303 SEAM
the fourth. The order comes from the priorities: AtoMizer 17 (before DISTORX's 18), VCA160 30 (after FET76's 28,
before OCTA303 SEAM's 32). VCA160 moved from 26 to 30 for this (29 Nov 2026), which moves it in aCiDhYb too: an
aCiDhYb built after that is laid out differently from ACIDV103 (the same code, other addresses).

## Where it has run

- ACIDATOM1 (29 Nov 2026): not yet on a unit. Under the port: verify_set on a fresh project, verify_octa303_ui,
  the play gate; in dsp_host: verify_dirty_state, verify_atomizer (AtoMizer bit-exact against its model, every RSPD
  on every repeating FBMD, free and synced, on both payloads), and before RSPD sambanks/main's widened verify_ident
  (Yves Rosius's DSP_AUDIT savings: 94 of 94 settings identical).
- AtoMizer itself ran a lot on the author's MKI in the aCiDtRacK images before ACIDV91 (loaded on demand;
  MaMarko, 29 Nov 2026). New on a unit here: RSPD (only forms with a stock site), the DSP_AUDIT savings, the
  placement in a harvested run.
- RSPD changed slot 11's count (V1's 0..127 to 4 values): a part saved with AtoMizer before it wants
  `tools/hw/ot_project.py stamp-defaults <project> acidatom` before play (trap-part-layout), or a new project.

## Cost

`interlock_scan` (sambanks/main's model of the chip, not the unit): AtoMizer at every knob's maximum in PDTN, REP, 565 cycles a
sample at 1X, 668 with the stretch; MU-SHRM, which it replaces, read 393..488. The unit's LOAD METER is the
measurement.
