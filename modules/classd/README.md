# `classd` — CLASS D

A class-D VCA: the track goes through a pulse-width modulator whose carrier is a note.

A class-D amplifier turns its input into pulses (a comparator against a triangle), sets their height, and
filters them back into audio; its carrier is far above hearing. Bring the carrier down to a note and the
"amplifier" adds pulses and sidebands that follow that note, more of them the louder the input. That is
the idea of ATOV's cDVCA Eurorack module, which this effect is written after. Nothing of ATOV's was read
but the product page (https://atov.de/products/cdvca): no schematic, no manual, no measurement. The
behaviour is re-derived from the principle; it is not a model of their circuit.

On the unit: an insert for FX1 or FX2. At its defaults (FREQ 127) it does nothing but pass the track.
Turn FREQ down and the track is chopped at that note; DRIV pushes it into the flat clipping of a stage
whose pulses cannot get wider than the cycle; OSC lets the carrier's own square wave through, so the
effect can also be a drone or a voice (LEVL, with an LFO or locks, is then its envelope).

## Knobs

| page | slot | name | range | what it does |
|---|---|---|---|---|
| 1 | 0 | LEVL | 0–127 | the VCA: the pulses' height. 127 = unity, 0 = silence |
| 1 | 1 | DRIV | 0–127 | gain into the modulator, 0 dB to +24 dB. Past full scale the signal is clipped flat |
| 1 | 2 | FREQ | 0–127 | the carrier's note, MIDI numbers: 69 = 440 Hz, 60 = a C, a semitone a step, 0 = 8 Hz. 127 = out of hearing: the stage gives back its input and the effect is a plain VCA with DRIV's clipping |
| 1 | 3 | TONE | 0–127 | the filter after the modulator, one pole: 0 dark, 127 open |
| 1 | 4 | OSC | 0–127 | the idle carrier: 0 = none (silence in, silence out), 127 = a full square wave at FREQ under the signal |
| 1 | 5 | MIX | 0–127 | dry to wet; 0 is exactly the dry track |

With the carrier in the audio range the wet signal is much louder than the dry one (the pulses are full
height however quiet the input: only their width follows it). LEVL, TONE or MIX bring it back.

## How it works

`classd.asm` is generated from `classd.tmpl.asm` and the constants in `manifest.py`
(`generate_asm.py`); `classd_ref.py` holds the idea in floating point (`ClassD`) and the assembly in
integers (`fixed()`), and `tools/verify/verify_classd.py` holds the assembly to both.

Per block, from the knob words: the carrier's phase step `inc` (a loop of `128 - FREQ` multiplies by a
semitone down from the step above note 127, so there is no table), the comparator's gain `Kq =
(1/64)/inc` by division (held just under 1 below 344 Hz), and the five other values.

Per sample: the phase steps and wraps; `tri = 2|ph| - 1`. Per channel: `xd` is the input times DRIV,
limited. Two comparators, `c1 = limit(K (xd - tri))` and `c2 = -limit(K (-xd - tri))`, each the part of
the sample `xd` spends above the triangle (above its mirror image for `c2`) when the triangle is
straight over the sample, which is what keeps the pulse edges from aliasing. Their half sum is the
three-level pulse train of a filterless ("BD") class-D stage: its mean over a carrier cycle is `xd`, and
on silence `c1 = -c2` exactly, so it is exactly 0. Their half difference is the idle square of a
two-level stage; OSC adds it back. The sum never passes full scale. LEVL scales it, a one-pole filter
follows, MIX crossfades with the dry sample.

A three-level stage has nothing around the carrier itself: its products sit around twice the carrier
(2 fc ± the input's frequencies) and higher even multiples. With OSC up, the odd multiples come back.

FREQ steps in semitones: the fraction an LFO puts in the knob word is not used.

## Open

- Never run on a unit.
- The carrier is one phase for both channels and is never reset: a note's attack meets it wherever it is.
- FREQ could take the track's own note (the cDVCA tracks 1 V/oct); an insert does not know it. Locks on
  FREQ do it by hand.
