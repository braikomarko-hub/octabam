"""MOCKTRON -- a master stage on MAIN, after the DOCtron IMC (without its compressor). By Robbie.

LOW CUT (12 dB/oct, OFF or 20..300 Hz), LOW (a shelf at 100 Hz, +-12 dB), HIGH (a shelf at 8 kHz,
+-12 dB), DRIVE (transformer-style saturation, level-matched), GAIN (+-12 dB) and SAFETY (a soft
clipper to a ceiling, -12..0 dB, with a light). The DSP half (mocktron.asm, from gen.py) runs on
payload A at P:$2d5, straight after core 0 mixes MAIN, before the recorders' pack and the cue mix
(GESTALT's place). The ColdFire half (mocktron.c, hooks.s) keeps the settings in battery-backed RAM,
draws the page ([MIX] again from the MIXER) and feeds the DSP through halfwords $37..$3f of the level
page; SAFETY's light comes back in MAIN's read-back.
"""
from remix.schema import (Category, Claims, Detour, DspHook, DspRange, DspSection, Kind, Linked, Module,
                          Evidence, Level, YBase)

H = bytes.fromhex

MODULE = Module(
    name="mocktron", key="MOCKTRON", kind=Kind.HYBRID,
    category=Category.BUS, author="Robbie", author_url="https://github.com/ClaidArremer",
    evidence=(Evidence(Level.EMULATOR),),
    doc="A master stage on MAIN: LOW CUT, LOW and HIGH shelves, DRIVE, GAIN and SAFETY (a soft clipper "
        "with a light); [MIX] again from the MIXER for its page.",
    linked=(Linked("mk", "modules/mocktron/mocktron_unit.s", cpu="5475", dram=True),),
    detours=(
        Detour(0x4000D2E6, H("207980003c10"), "mk", "mk_fw",
               "the frame builder, fetching the level page for its last stock halfwords: MOCKTRON's message into $37..$3f"),
        Detour(0x4007D468, H("4ab9460e7424"), "mk", "mk_mix",
               "the MIXER toggle: MIXER up opens MOCKTRON, MOCKTRON closes"),
    ),
    dsp=DspSection(
        asm="modules/mocktron/mocktron.asm",
        priority=19,
        payloads=frozenset({"A"}),
        ybase=YBase.NEVER,
        hooks=(DspHook({"A": 0x2D5}, (0x60F000, 0x000206), "mk_mainQ",
                       "core 0, MAIN mixed, before the recorders' pack: the master stage"),
               DspHook({"A": 0x2EE}, (0x61F000, 0x000203), "mk_pubQ",
                       "core 0, after the MAIN pack: SAFETY's light in MAIN's longs 23..25"),),
    ),
    claims=Claims(dsp_ranges=(DspRange("y", 0x0C00, 0x80,
                                       "MOCKTRON's two channel blocks: coefficients, filter state, parameters"),),
                  sram=((0x100F85F0, 16, "MOCKTRON: its six settings, kept over a power-off"),)),
)
