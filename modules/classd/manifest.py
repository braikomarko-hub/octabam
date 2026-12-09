"""CLASS D -- a class-D VCA: the track goes through a pulse-width modulator whose carrier can come down
into the audio range.

After the idea of ATOV's cDVCA Eurorack module (2025): a VCA built as a class-D amplifier -- the input is
turned into a pulse train by a comparator against a triangle, the pulses' height is the VCA, a filter turns
them back into audio -- whose carrier, ultrasonic in an amplifier, can be lowered to a note, so the "VCA"
adds sidebands that follow a pitch. Nothing of ATOV's was read but the product page; no schematic, no
firmware, no measurement: the behaviour is re-derived from the principle (modules/classd/README.md).

  * FREQ is the carrier's note (MIDI numbering: 69 = 440 Hz, a semitone a step, from 8 Hz), and at 127
    the carrier is out of hearing;
  * DRIV is gain into the modulator, 0 .. +24 dB: past full scale the pulse is 100 % wide and the signal
    is clipped flat, the "clipping without overdriving anything" of a class-D stage;
  * LEVL is the VCA: the pulses' height;
  * OSC lets the idle carrier through: a two-level class-D stage with no input puts out a square wave at
    its carrier. At 0 the stage is the three-level ("BD", filterless) kind, silent on silence; at 127
    it is the two-level kind and the effect is a square-wave voice with LEVL as its level;
  * TONE is the filter after the modulator, one pole;
  * MIX, dry to wet.
The comparators are band-limited: each puts out the fraction of the sample the input spends above the
triangle (exact for a triangle that is straight over the sample), flattened to +-1; below 344 Hz the
edge is held to 1/64 of the swing a sample. FREQ 127 is the carrier out of hearing, as in an amplifier:
the stage gives back its input, clipped by DRIV, and the effect is a plain VCA.
"""
import math as _m

from remix.schema import (BusRole, Category, DspSection, Formatter, Gate, Harness, Kind, MenuEntry,
                          Module, Param, Evidence, Level, YBase)

FS = 44100.0


def _q(v):
    i = round(v * (1 << 23))
    i = max(-(1 << 23), min((1 << 23) - 1, i))
    return i & 0xFFFFFF


F0 = 440.0 * 2.0 ** (-69 / 12)                # MIDI note 0, 8.1758 Hz
SEMI = 2.0 ** (-1 / 12)                       # a semitone down
INC127 = 2.0 * F0 * 2.0 ** (127 / 12) / FS    # the phase step at note 127 (the phase runs -1..1 a cycle)
KCAP = 64.0                                   # the comparator's steepest edge: 1/64 of the swing a sample
DRIVE_MAX = 16.0                              # DRIV 127: +24 dB
TONE_G0, TONE_G1 = 0.004, 0.98                # TONE: g = G0 + G1 w^2 (28 Hz .. open)

CONST = {
    "STRETCH": 1.0 / 127.0,                   # knob/128 -> knob/127
    "D15": (DRIVE_MAX - 1) / DRIVE_MAX,
    "D1": 1.0 / DRIVE_MAX,
    "INCTOP": INC127 / SEMI,                  # one loop pass above note 127
    "SEMI": SEMI,
    "KNUM": 1.0 / KCAP,                       # Kq = (1/64) / inc, the comparator's gain / 64
    "TG1": TONE_G1,
    "TG0": TONE_G0,
}
CONSTQ = {k: _q(v) for k, v in CONST.items()}

_P = Formatter.PLAIN

MODULE = Module(
    name="classd",
    key="CLASS D",
    kind=Kind.DSP_EFFECT,
    category=Category.TRACK, author="MaMarko", author_url="https://github.com/braikomarko-hub",
    evidence=(Evidence(Level.EMULATOR, ref="verify_classd",
        note="bit-exact against its fixed-point model (verify_classd, dsp_host); never on a unit"),),
    doc="A class-D VCA after the idea of ATOV's cDVCA: the track through a pulse-width modulator whose carrier is a note.",
    menu=MenuEntry(
        fx2_id=0x1e,                  # preferred, not a stock id: the remix may move it (registry.assign_ids)
        donor_desc=0x400d58b8,        # DARK REV: 12 active slots
        abbr=b"CLSD",
        fullname=b"CLASS D",
        build_tag=False,
    ),
    params=(
        Param(b"LEVL", 127, 128, active=True, formatter=_P,
              doc="the VCA: the pulses' height, 0 = silence, 127 = unity"),
        Param(b"DRIV", 0, 128, active=True, formatter=_P,
              doc="gain into the modulator, 0 .. +24 dB; past full scale the signal clips flat"),
        Param(b"FREQ", 127, 128, active=True, formatter=_P,
              doc="the carrier's note, MIDI numbers (69 = 440 Hz); 127 = out of hearing, a plain VCA"),
        Param(b"TONE", 127, 128, active=True, formatter=_P,
              doc="the filter after the modulator, one pole: 0 dark .. 127 open"),
        Param(b"OSC", 0, 128, active=True, formatter=_P,
              doc="the idle carrier: 0 = none (silent on silence), 127 = a square wave at FREQ"),
        Param(b"MIX", 127, 128, active=True, formatter=_P,
              doc="dry/wet"),
        Param(b"", 0), Param(b"", 0), Param(b"", 0), Param(b"", 0), Param(b"", 0), Param(b"", 0),
    ),
    dsp=DspSection(
        asm="modules/classd/classd.asm",
        priority=31,                  # after VCA160 (30)
        bus_role=BusRole.NONE,
        ybase=YBase.NEVER,
        r7_latch_slot=None,
        gate_label=None,
    ),
    harness=Harness(layout_char=None, is_server=False),
    gates=(Gate("tools/verify/verify_classd.py", remix_arg=False),),
    dear={"LEVL": 127, "DRIV": 60, "FREQ": 57, "TONE": 100, "OSC": 0, "MIX": 127},
)
