"""MASHUP -- performance repeats and effects on the trig keys, the Digitakt's MASHUP for the Octatrack. By Robbie.

A trig mode in DELAY CONTROL's place (FUNC + UP / DOWN): the ColdFire keeps 11.9 s of the live main mix
in a ring (MAIN's read-back), and held trig keys play it back quantised to the 16ths as they sound:
SCRAMBLE, SCRAMBLE 1/8, SCRAMBLE + REV, SCRAMBLE MIX, ACCEL, DECEL, ROLL, BACKSPIN on the top row;
1/2 .. 1/32 and 1/8T repeats, HALF-TIME and FLUX on the bottom. The block goes to core 0 every frame through
the frame transfer's state 7 (the USB module's, IN off; patches/usb-mashup.patch) and MOCKTRON's DSP
code blends it into MAIN's outputs after the recorders' pack (mocktron.asm, mk_pubQ).
"""
from remix.schema import (Category, Detour, DramRegion, Evidence, Kind, Level, Linked, Module, Poke)

H = bytes.fromhex

MODULE = Module(
    name="mashup", key="MASHUP", kind=Kind.CF_PATCH,
    category=Category.UTILITIES, author="Robbie", author_url="https://github.com/ClaidArremer",
    evidence=(Evidence(Level.EMULATOR),),
    doc="MASHUP: a trig mode (DELAY CONTROL's place) of performance repeats, scrambles, accel / decel, half time, "
        "rolls, backspin and flux on the main outputs, quantised to the 16ths.",
    linked=(Linked("mu", "modules/mashup/mashup_unit.s", cpu="5475", dram=True),),
    detours=(
        Detour(0x400502C8, H("2f022f084eb9400404b0"), "mu", "mu_keyd",
               "the trig keys in DELAY CONTROL: MASHUP's", pad_to=10),
        Detour(0x40044392, H("240f068200000024"), "mu", "mu_ledd",
               "the trig LEDs in DELAY CONTROL: MASHUP's colours", pad_to=8),
        Detour(0x400451EE, H("42a748780007"), "mu", "mu_paneld",
               "the trig mode panel in DELAY CONTROL: what the held keys play, the keys"),
        Detour(0x40035FE2, H("2039460d1708"), target=0x4003601A,
               note="the trig mode title's right-hand 1:n (DELAY CONTROL's): none"),
    ),
    pokes=(Poke(0x400B5381, b"DELAY CTRL\0", b"MASHUP\0\0\0\0\0", "the trig mode's name"),),
    dram_regions=(DramRegion("mu_ring", 524288 * 4),),
    requires=("MOCKTRON", "USB"),
)
