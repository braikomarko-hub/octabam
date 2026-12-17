"""MASHBUS -- the master bus of payload A: MASHUP on the tracks you choose, then FET76, then VCA160, on MAIN.

Derived from Robbie's MASHUP and MOCKTRON (GPL-2.0-or-later): MASHUP's ring and voices on the ColdFire, its
block to core 0 each frame through the USB module's state-7 transfer; the DSP half at P:$2d5 (MOCKTRON's place,
straight after core 0 mixes MAIN, before the recorders' pack and the cue mix) replaces only the chosen tracks'
share of MAIN with MASHUP's sound, then runs MaMarko's FET76 and VCA160 on MAIN, so the master track's two
effects move to the bus and track 8 plays again. Code written by Claude (Anthropic).
"""
import pathlib
import runpy

from remix.schema import (Category, Claims, Detour, DramRegion, DspHook, DspRange, DspSection, Evidence, Gate, Kind,
                          Level, Linked, Module, Poke, YBase)

H = bytes.fromhex

ROOT = pathlib.Path(__file__).resolve().parents[2]
_FET = runpy.run_path(str(ROOT / "modules/fet76/manifest.py"), run_name="mashbus_fet76")
_VCA = runpy.run_path(str(ROOT / "modules/vca160/manifest.py"), run_name="mashbus_vca160")

MODULE = Module(
    name="mashbus", key="MASHBUS", kind=Kind.HYBRID,
    category=Category.BUS, author="MaMarko", author_url="https://github.com/braikomarko-hub",
    evidence=(Evidence(Level.EMULATOR, ref="verify_mashbus",
                       note="code by Claude (Anthropic); under the port: MAIN a frame late against the stems, "
                            "MASHUP on chosen tracks, FET76 and VCA160 against their fixed-point models"),),
    doc="The master bus: MASHUP on the tracks you choose, then FET76 and VCA160 on MAIN; [MIX] twice for its page.",
    linked=(Linked("msb", "modules/mashbus/mashbus_unit.s", cpu="5475", dram=True),),
    detours=(
        Detour(0x400502C8, H("2f022f084eb9400404b0"), "msb", "mu_keyd",
               "the trig keys in DELAY CONTROL: MASHUP's", pad_to=10),
        Detour(0x40044392, H("240f068200000024"), "msb", "mu_ledd",
               "the trig LEDs in DELAY CONTROL: MASHUP's colours", pad_to=8),
        Detour(0x400451EE, H("42a748780007"), "msb", "mu_paneld",
               "the trig mode panel in DELAY CONTROL: what the held keys play, the keys"),
        Detour(0x40035FE2, H("2039460d1708"), target=0x4003601A,
               note="the trig mode title's right-hand 1:n (DELAY CONTROL's): none"),
        Detour(0x4007D468, H("4ab9460e7424"), "msb", "msb_mix",
               "the MIXER toggle: MIXER up opens the bus page, the page closes"),
    ),
    pokes=(Poke(0x400B5381, b"DELAY CTRL\0", b"MASHUP\0\0\0\0\0", "the trig mode's name"),),
    dram_regions=(DramRegion("mu_ring", 524288 * 4),),
    dsp=DspSection(
        asm="modules/mashbus/mashbus.asm",
        priority=19,
        payloads=frozenset({"A"}),
        ybase=YBase.NEVER,
        ptable=_FET["PTABLE"],
        ptable2=_VCA["PTABLE"],
        hooks=(DspHook({"A": 0x2D5}, (0x60F000, 0x000206), "msb_main",
                       "core 0, MAIN mixed, before the recorders' pack and the cue mix: the frame out, "
                       "the last frame's result in"),
               DspHook({"A": 0x35D}, (0x60F000, 0x000207), "msb_heavy",
                       "core 0, after the cue mix: the frame taken out through MASHUP, FET76 and VCA160"),),
    ),
    claims=Claims(dsp_ranges=(
        DspRange("x", 0x7D00, 0x100, "MASHBUS: the frame out and the result, its state, FET76's and VCA160's blocks, "
                                    "in stock's unreferenced X:$7a92-$7fff (no DMA in its 8K block)"),
        DspRange("y", 0x0C00, 0x88, "MASHBUS: the frame's MAIN gains (16 x 8) and a sample's chosen ones"),),
        sram=((0x100F85F0, 16, "MASHBUS: the bus settings and the tracks, kept over a power-off"),)),
    gates=(Gate("tools/verify/verify_mashbus.py", stage="image", venv=True, project=True),),
    requires=("USB", "STEM REC"),
    conflicts=(("MOCKTRON", "MASHBUS takes MOCKTRON's place on MAIN: two master stages at P:$2d5"),
               ("MASHUP", "MASHBUS carries its own MASHUP (Robbie's, rebuilt for the chosen tracks)")),
)
